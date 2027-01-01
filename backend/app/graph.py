import logging
import operator
import re
from datetime import datetime, timezone
from typing import Annotated, TypedDict

from langgraph.graph import END, START, StateGraph
from sqlalchemy import update

from app.db import SessionLocal
from app.diff import PreparedDiff, prepare_diff
from app.github import get_installation_token, list_pull_files
from app.indexer import LANGUAGES, index_repository
from app.models import AgentRun, CodeChunk, Repository
from app.reviewer import Agent, Finding, SearchFunction, review_diff
from app.search import find_related_code, search_new_code

logger = logging.getLogger(__name__)

AGENTS: list[Agent] = ["security", "correctness", "testing"]
CODE_EXTENSIONS = tuple(LANGUAGES)
SEVERITY_ORDER = {"high": 0, "medium": 1, "low": 2}
NEARBY_LINES = 3  # two agents often point at lines next to each other for the same problem
# share of words two findings must have in common to be the same problem. measured on our evals: 41 of 42 real duplicates
# are at 45% or more, different problems at most at 44%. listing a bug twice is better than losing one
SAME_PROBLEM = 0.45
FILLER_WORDS = set("the and for this that with not from can are its which into has have does but when any all will was".split())
SMALL_PR_LINES = 5  # fewer added lines of code than this: the related code is enough, no search tool


class AgentFinding(Finding):
    agent: Agent


class ReviewState(TypedDict):
    # input
    review_id: int
    repository_id: int
    repo_full_name: str
    installation_id: int
    pr_number: int
    pr_title: str
    # set by prepare_context
    diff: PreparedDiff
    related: list[CodeChunk]
    can_search: bool
    # every agent adds to these. operator.add joins the lists (and sums the tokens) instead of overwriting
    findings: Annotated[list[AgentFinding], operator.add]
    tokens: Annotated[int, operator.add]
    # set by merge_results
    merged: list[AgentFinding]


async def prepare_context(state: ReviewState) -> dict:
    # diff + rag run once here and are shared by all agents
    owner, name = state["repo_full_name"].split("/")
    token = await get_installation_token(state["installation_id"])
    files = await list_pull_files(token, owner, name, state["pr_number"])
    diff = prepare_diff(files)

    related = []
    if diff.included:
        related = await get_related_code(state["repository_id"], files, diff, state["pr_title"])
        logger.info(
            "%s#%s: %d related chunks: %s",
            state["repo_full_name"],
            state["pr_number"],
            len(related),
            ", ".join(f"{chunk.file_path}:{chunk.symbol_name}" for chunk in related),
        )

    for agent in AGENTS:
        if agent not in agents_for(diff):
            await save_run(state["review_id"], agent, status="skipped")

    return {"diff": diff, "related": related, "can_search": needs_search(files, diff)}


def needs_search(files: list[dict], diff: PreparedDiff) -> bool:
    added_code_lines = sum(
        line.startswith("+")
        for file in files
        if file["filename"] in diff.included and file["filename"].endswith(CODE_EXTENSIONS)
        for line in file.get("patch", "").splitlines()
    )
    return added_code_lines >= SMALL_PR_LINES


async def get_related_code(repository_id: int, files: list[dict], diff: PreparedDiff, pr_title: str) -> list[CodeChunk]:
    # rag makes reviews better but must never break them, so on any error we review the diff only.
    # it gets its own db session, so a failure here can't leave another session broken
    try:
        async with SessionLocal() as db:
            repository = await db.get(Repository, repository_id)
            await index_repository(db, repository)  # skipped if the default branch didn't move
            return await find_related_code(db, repository_id, files, diff, pr_title)
    except Exception:
        logger.exception("could not get related code, reviewing the diff only")
        return []


def agents_for(diff: PreparedDiff) -> list[Agent]:
    if not diff.included:  # every file was skipped (lockfiles, images...), nothing to review
        return []

    agents: list[Agent] = ["security", "correctness"]
    # docs or config only: no code, so nothing to test
    if any(path.endswith(CODE_EXTENSIONS) for path in diff.included):
        agents.append("testing")
    return agents


def choose_agents(state: ReviewState) -> list[str]:
    return agents_for(state["diff"]) or ["merge_results"]


async def save_run(review_id: int, agent: Agent, **values):
    # only for the dashboard and evals, so a failed save is logged and the review goes on.
    # own session: the agents run in parallel
    try:
        async with SessionLocal() as db:
            await db.execute(
                update(AgentRun).where(AgentRun.review_id == review_id, AgentRun.agent == agent).values(**values)
            )
            await db.commit()
    except Exception:
        logger.exception("could not save what the %s agent did", agent)


def make_search(agent: Agent, state: ReviewState) -> SearchFunction:
    # one per agent: remembers what the agent has already seen, so results are always new code
    seen_ids = {chunk.id for chunk in state["related"]}
    searches = []

    async def search(query: str) -> list[CodeChunk]:
        # like the rest of rag, a failed search must not fail the review. the agent just gets nothing
        try:
            async with SessionLocal() as db:  # own session: the agents search in parallel
                chunks = await search_new_code(db, state["repository_id"], query, seen_ids)
        except Exception:
            logger.exception("search_codebase failed for %r", query)
            chunks = []
        seen_ids.update(chunk.id for chunk in chunks)
        searches.append({"query": query, "found": [chunk.symbol_name for chunk in chunks]})
        await save_run(state["review_id"], agent, searches=searches)
        return chunks

    return search


async def run_agent(agent: Agent, state: ReviewState) -> dict:
    review_id = state["review_id"]
    await save_run(review_id, agent, status="running", started_at=datetime.now(timezone.utc))
    search = make_search(agent, state) if state["can_search"] else None
    try:
        findings, input_tokens, output_tokens = await review_diff(
            agent, state["pr_title"], state["diff"].text, state["related"], search
        )
    except Exception:
        await save_run(review_id, agent, status="failed", completed_at=datetime.now(timezone.utc))
        raise  # one failed agent still fails the whole review

    await save_run(
        review_id,
        agent,
        status="completed",
        findings_count=len(findings),
        input_tokens=input_tokens,
        output_tokens=output_tokens,
        completed_at=datetime.now(timezone.utc),
    )
    logger.info("%s agent: %d findings, %d tokens", agent, len(findings), input_tokens + output_tokens)
    return {
        "findings": [AgentFinding(agent=agent, **f.model_dump()) for f in findings],
        "tokens": input_tokens + output_tokens,
    }


async def security(state: ReviewState) -> dict:
    return await run_agent("security", state)


async def correctness(state: ReviewState) -> dict:
    return await run_agent("correctness", state)


async def testing(state: ReviewState) -> dict:
    return await run_agent("testing", state)


def merge_results(state: ReviewState) -> dict:
    # most severe first, so when two agents report the same problem the more severe one is kept.
    # on a tie the agent order decides (e.g. a missing auth check stays with security)
    ordered = sorted(
        state["findings"],
        key=lambda f: (SEVERITY_ORDER[f.severity], AGENTS.index(f.agent), f.file, f.line),
    )
    merged = []
    for finding in ordered:
        if any(is_duplicate(finding, kept) for kept in merged):
            logger.info("dropped as duplicate: %s %s:%d %s", finding.agent, finding.file, finding.line, finding.title)
        else:
            merged.append(finding)
    return {"merged": merged}


def finding_words(finding: AgentFinding) -> set[str]:
    words = re.findall(r"[a-z]{3,}", f"{finding.title} {finding.explanation}".lower())
    return {word[:6] for word in words if word not in FILLER_WORDS}  # so "injection" and "injected" count as the same word


def is_duplicate(a: AgentFinding, b: AgentFinding) -> bool:
    # one agent doesn't report the same problem twice, so two findings of it are two problems
    if a.agent == b.agent or a.file != b.file or abs(a.line - b.line) > NEARBY_LINES:
        return False
    # a missing test is a different problem from the bug itself, even on the same line
    if (a.agent == "testing") != (b.agent == "testing"):
        return False
    words_a, words_b = finding_words(a), finding_words(b)
    shared = len(words_a & words_b) / max(1, min(len(words_a), len(words_b)))
    return shared >= SAME_PROBLEM


def build_graph():
    graph = StateGraph(ReviewState)
    graph.add_node("prepare_context", prepare_context)
    graph.add_node("security", security)
    graph.add_node("correctness", correctness)
    graph.add_node("testing", testing)
    graph.add_node("merge_results", merge_results)

    graph.add_edge(START, "prepare_context")
    # the chosen agents run in parallel, merge_results runs once after all of them finish
    graph.add_conditional_edges("prepare_context", choose_agents, [*AGENTS, "merge_results"])
    for agent in AGENTS:
        graph.add_edge(agent, "merge_results")
    graph.add_edge("merge_results", END)
    return graph.compile()


review_graph = build_graph()
