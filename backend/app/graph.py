import logging
import operator
from difflib import SequenceMatcher
from typing import Annotated, TypedDict

from langgraph.graph import END, START, StateGraph

from app.db import SessionLocal
from app.diff import PreparedDiff, prepare_diff
from app.github import get_installation_token, list_pull_files
from app.indexer import LANGUAGES, index_repository
from app.models import CodeChunk, Repository
from app.reviewer import Agent, Finding, SearchFunction, review_diff
from app.search import find_related_code, search_new_code

logger = logging.getLogger(__name__)

AGENTS: list[Agent] = ["security", "correctness", "testing"]
CODE_EXTENSIONS = tuple(LANGUAGES)
SEVERITY_ORDER = {"high": 0, "medium": 1, "low": 2}
NEARBY_LINES = 3  # two agents often point at lines next to each other for the same problem
SIMILAR_TITLE = 0.6
SMALL_PR_LINES = 5  # fewer added lines of code than this: the related code is enough, no search tool


class AgentFinding(Finding):
    agent: Agent


class ReviewState(TypedDict):
    # input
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

    added_code_lines = sum(
        line.startswith("+")
        for file in files
        if file["filename"] in diff.included and file["filename"].endswith(CODE_EXTENSIONS)
        for line in file.get("patch", "").splitlines()
    )
    return {"diff": diff, "related": related, "can_search": added_code_lines >= SMALL_PR_LINES}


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


def choose_agents(state: ReviewState) -> list[str]:
    diff = state["diff"]
    if not diff.included:  # every file was skipped (lockfiles, images...), nothing to review
        return ["merge_results"]

    agents = ["security", "correctness"]
    # docs or config only: no code, so nothing to test
    if any(path.endswith(CODE_EXTENSIONS) for path in diff.included):
        agents.append("testing")
    return agents


def make_search(repository_id: int, related: list[CodeChunk]) -> SearchFunction:
    # one per agent: remembers what the agent has already seen, so results are always new code
    seen_ids = {chunk.id for chunk in related}

    async def search(query: str) -> list[CodeChunk]:
        # like the rest of rag, a failed search must not fail the review. the agent just gets nothing
        try:
            async with SessionLocal() as db:  # own session: the agents search in parallel
                chunks = await search_new_code(db, repository_id, query, seen_ids)
        except Exception:
            logger.exception("search_codebase failed for %r", query)
            return []
        seen_ids.update(chunk.id for chunk in chunks)
        return chunks

    return search


async def run_agent(agent: Agent, state: ReviewState) -> dict:
    search = make_search(state["repository_id"], state["related"]) if state["can_search"] else None
    findings, tokens = await review_diff(
        agent, state["pr_title"], state["diff"].text, state["related"], search
    )
    logger.info("%s agent: %d findings, %d tokens", agent, len(findings), tokens)
    return {
        "findings": [AgentFinding(agent=agent, **f.model_dump()) for f in findings],
        "tokens": tokens,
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
        if not any(is_duplicate(finding, kept) for kept in merged):
            merged.append(finding)
    return {"merged": merged}


def is_duplicate(a: AgentFinding, b: AgentFinding) -> bool:
    if a.file != b.file:
        return False
    # a missing test is a different problem from the bug itself, even on the same line
    if (a.agent == "testing") != (b.agent == "testing"):
        return False
    # agents word the same problem very differently, so the same line counts as the same problem
    if a.line == b.line:
        return True
    return (
        abs(a.line - b.line) <= NEARBY_LINES
        and SequenceMatcher(None, a.title.lower(), b.title.lower()).ratio() >= SIMILAR_TITLE
    )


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
