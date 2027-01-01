"""Runs the review agents on the test pull requests in cases.py. From backend/: python -m evals.run --name baseline"""
import argparse
import asyncio
import difflib
import functools
import hashlib
import json
import logging
from pathlib import Path

from langchain_core.exceptions import ModelRateLimitError
from langchain_core.rate_limiters import InMemoryRateLimiter
from langchain_google_genai import ChatGoogleGenerativeAI
from sqlalchemy import select

from app import reviewer
from app.config import settings
from app.db import SessionLocal, engine
from app.diff import prepare_diff
from app.graph import agents_for, merge_results, needs_search, run_agent
from app.indexer import LANGUAGES, chunk_file, embed_chunks, save_chunks
from app.models import Repository
from app.search import find_related_code
from evals.cases import CASES, Case
from evals.holdout import HOLDOUT

HERE = Path(__file__).parent
SAMPLE_APP = HERE / "sample_app"
RESULTS = HERE / "results"

# diff = only the changes, rag = + related code, search = + the agents can search (what the app really does)
MODES = ["diff", "rag", "search"]
# holdout = not used while writing a change, to check that a better score isn't just made to fit the main set
SETS = {"main": CASES, "holdout": HOLDOUT}
REQUESTS_PER_MINUTE = 12  # the free tier allows 15, retries need some room too


def read_sample_app() -> dict[str, str]:
    paths = sorted(p for p in SAMPLE_APP.rglob("*") if p.is_file() and "__pycache__" not in p.parts)
    return {p.relative_to(SAMPLE_APP).as_posix(): p.read_text(encoding="utf-8") for p in paths}


def apply_edits(case: Case, before: dict[str, str]) -> dict[str, str]:
    after = dict(before)
    for path, old, new in case.edits:
        source = after.get(path, "")
        if old and source.count(old) != 1:
            raise ValueError(f"{case.name}: text to replace must be in {path} exactly once")
        after[path] = source.replace(old, new) if old else source + new
    return after


def changed_files(before: dict[str, str], after: dict[str, str]) -> list[dict]:
    # the same shape as github's "list pull request files"
    files = []
    for path, source in after.items():
        old = before.get(path, "")
        if source == old:
            continue
        diff = list(difflib.unified_diff(old.splitlines(), source.splitlines(), lineterm=""))
        status = "modified" if path in before else "added"
        files.append({"filename": path, "status": status, "patch": "\n".join(diff[2:])})  # without the ---/+++ lines
    return files


async def index_sample_app(source: dict[str, str]) -> int:
    # like index_repository, but from this folder instead of github. skipped if nothing changed
    sha = hashlib.sha1(json.dumps(source).encode()).hexdigest()
    async with SessionLocal() as db:
        repository = await db.scalar(select(Repository).where(Repository.full_name == "evals/sample-app"))
        if repository is None:
            repository = Repository(
                github_repo_id=0, full_name="evals/sample-app", default_branch="main", installation_id=0
            )
            db.add(repository)
            await db.flush()
        if repository.indexed_commit_sha != sha:
            code = {path: text for path, text in source.items() if path.endswith(tuple(LANGUAGES))}
            chunks = [chunk for path, text in code.items() for chunk in chunk_file(path, text.encode())]
            await save_chunks(db, repository, chunks, await embed_chunks(chunks), sha)
            print(f"indexed the sample app: {len(chunks)} chunks")
        return repository.id


async def review(case: Case, mode: str, repository_id: int, before: dict[str, str]) -> dict:
    # the same steps as the graph in app/graph.py, but the files come from here instead of github
    files = changed_files(before, apply_edits(case, before))
    diff = prepare_diff(files)
    related = []
    if mode != "diff":
        async with SessionLocal() as db:
            related = await find_related_code(db, repository_id, files, diff, case.title)

    state = {
        "review_id": 0,  # no such review, so nothing is saved in agent_runs
        "repository_id": repository_id,
        "pr_title": case.title,
        "diff": diff,
        "related": related,
        "can_search": mode == "search" and needs_search(files, diff),
    }
    results = await asyncio.gather(*(run_agent(agent, state) for agent in agents_for(diff)))
    findings = [finding for result in results for finding in result["findings"]]
    merged = merge_results({"findings": findings})["merged"]
    return {
        "case": case.name,
        "mode": mode,
        "tokens": sum(result["tokens"] for result in results),
        "related": [chunk.symbol_name for chunk in related],
        "findings": [{**finding.model_dump(), "kept": any(finding is kept for kept in merged)} for finding in findings],
    }


async def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--name", required=True, help="results are saved in results/<name>.json")
    parser.add_argument("--modes", nargs="+", choices=MODES, default=MODES)
    parser.add_argument("--set", choices=SETS, default="main")
    parser.add_argument("--cases", nargs="+", help="default: all")
    parser.add_argument("--runs", type=int, default=1, help="how often each case is reviewed, the answers vary")
    args = parser.parse_args()
    logging.getLogger("langchain_google_genai").setLevel(logging.ERROR)

    # one limiter shared by all agents
    limiter = InMemoryRateLimiter(requests_per_second=REQUESTS_PER_MINUTE / 60, max_bucket_size=3)
    reviewer.ChatGoogleGenerativeAI = functools.partial(ChatGoogleGenerativeAI, rate_limiter=limiter)

    # saved after every review, so a stopped run continues where it was
    RESULTS.mkdir(exist_ok=True)
    path = RESULTS / f"{args.name}.json"
    saved = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {"model": settings.gemini_model, "reviews": []}
    done = {(r["case"], r["mode"], r["run"]) for r in saved["reviews"]}

    before = read_sample_app()
    repository_id = await index_sample_app(before)
    todo = [
        (case, mode, run)
        for run in range(1, args.runs + 1)
        for case in SETS[args.set]
        for mode in args.modes
        if (case.name, mode, run) not in done and (not args.cases or case.name in args.cases)
    ]
    print(f"{len(todo)} reviews to do, {len(done)} already saved")

    for number, (case, mode, run) in enumerate(todo, start=1):
        try:
            result = await review(case, mode, repository_id, before)
        except ModelRateLimitError:
            print("Gemini's limit is reached. Run the same command again later, it continues from here.")
            break
        except Exception as e:
            print(f"{case.name} ({mode}) failed: {e}. It's tried again next time.")
            continue
        saved["reviews"].append({**result, "run": run})
        path.write_text(json.dumps(saved, indent=1, ensure_ascii=False), encoding="utf-8")
        print(f"{number}/{len(todo)} {case.name} ({mode}): {len(result['findings'])} findings", flush=True)
    await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())
