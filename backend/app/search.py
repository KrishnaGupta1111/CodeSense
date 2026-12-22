import keyword
import re

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.diff import PreparedDiff, changed_old_lines, estimate_tokens
from app.indexer import embedding_model
from app.models import EMBEDDING_DIMENSIONS, CodeChunk

RRF_K = 60  # the usual value from the rrf paper, stops rank 1 from completely outweighing ranks 2 and 3
CANDIDATES = 20  # results taken from each search before merging

# related code added to the review prompt, on top of the diff's own budget
CONTEXT_TOKEN_BUDGET = 8_000
MAX_CONTEXT_CHUNKS = 10

# what one search_codebase call from an agent can add
SEARCH_TOKEN_BUDGET = 3_000
MAX_SEARCH_CHUNKS = 5

IDENTIFIER = re.compile(r"[A-Za-z_][A-Za-z0-9_]{2,}")
# words found in almost any code, searching for them finds nothing useful
COMMON_WORDS = {word.lower() for word in keyword.kwlist} | {
    "self", "cls", "const", "let", "var", "function", "return", "async", "await", "export", "default",
    "new", "this", "undefined", "typeof", "interface", "type", "string", "number",
}


def code_words(text: str, limit: int = 30) -> list[str]:
    words = []
    for word in IDENTIFIER.findall(text):
        if word.lower() not in COMMON_WORDS and word not in words:
            words.append(word)
            if len(words) == limit:
                break
    return words


async def keyword_search(db: AsyncSession, repository_id: int, words: list[str], limit: int) -> list[CodeChunk]:
    # "delete_user or require_admin": postgres matches each name as a whole, not its parts scattered around
    query = func.websearch_to_tsquery("simple", " or ".join(words))
    result = await db.scalars(
        select(CodeChunk)
        .where(CodeChunk.repository_id == repository_id, CodeChunk.content_tsv.op("@@")(query))
        .order_by(func.ts_rank(CodeChunk.content_tsv, query).desc())
        .limit(limit)
    )
    return list(result)


async def vector_search(db: AsyncSession, repository_id: int, text: str, limit: int) -> list[CodeChunk]:
    vector = await embedding_model().aembed_query(
        text, task_type="CODE_RETRIEVAL_QUERY", output_dimensionality=EMBEDDING_DIMENSIONS
    )
    result = await db.scalars(
        select(CodeChunk)
        .where(CodeChunk.repository_id == repository_id)
        .order_by(CodeChunk.embedding.cosine_distance(vector))
        .limit(limit)
    )
    return list(result)


def rrf_merge(*ranked_lists: list[CodeChunk]) -> list[CodeChunk]:
    # each list gives a chunk 1 / (60 + rank) points. we use ranks, not the raw scores,
    # because keyword and vector scores are on different scales
    scores = {}
    chunks = {}
    for ranked in ranked_lists:
        for rank, chunk in enumerate(ranked, start=1):
            scores[chunk.id] = scores.get(chunk.id, 0) + 1 / (RRF_K + rank)
            chunks[chunk.id] = chunk

    best = sorted(scores, key=lambda chunk_id: scores[chunk_id], reverse=True)
    return [chunks[chunk_id] for chunk_id in best]


async def search_code(db: AsyncSession, repository_id: int, query: str, limit: int = 5) -> list[CodeChunk]:
    # hybrid search: keywords find exact names, vectors find code that does similar things
    words = code_words(query)
    keyword_hits = await keyword_search(db, repository_id, words, CANDIDATES) if words else []
    vector_hits = await vector_search(db, repository_id, query, CANDIDATES)
    return rrf_merge(keyword_hits, vector_hits)[:limit]


async def search_new_code(
    db: AsyncSession, repository_id: int, query: str, seen_ids: set[int]
) -> list[CodeChunk]:
    # the agent's search tool: only chunks it doesn't have yet, so a search never repeats context
    picked = []
    used_tokens = 0
    for chunk in await search_code(db, repository_id, query, limit=MAX_SEARCH_CHUNKS * 2):
        if chunk.id in seen_ids:
            continue
        cost = estimate_tokens(chunk.content)
        if used_tokens + cost > SEARCH_TOKEN_BUDGET:
            continue
        picked.append(chunk)
        used_tokens += cost
        if len(picked) == MAX_SEARCH_CHUNKS:
            break
    return picked


async def find_related_code(
    db: AsyncSession, repository_id: int, files: list[dict], diff: PreparedDiff, pr_title: str
) -> list[CodeChunk]:
    reviewed = [file for file in files if file["filename"] in diff.included]
    added = "\n".join(line[1:] for file in reviewed for line in file["patch"].splitlines() if line.startswith("+"))

    # 1. indexed functions this pr changes. we don't send their old version, but we look for their callers
    changed = []
    for file in reviewed:
        lines = changed_old_lines(file["patch"])
        path = file.get("previous_filename", file["filename"])
        file_chunks = await db.scalars(
            select(CodeChunk).where(CodeChunk.repository_id == repository_id, CodeChunk.file_path == path)
        )
        changed += [chunk for chunk in file_chunks if any(chunk.start_line <= n <= chunk.end_line for n in lines)]

    # 2. definitions of the functions and classes the new code uses
    definitions = []
    names = code_words(added, limit=100)
    if names:
        result = await db.scalars(
            select(CodeChunk)
            .where(
                CodeChunk.repository_id == repository_id,
                func.split_part(CodeChunk.symbol_name, ".", -1).in_(names),  # "Store.save" matches save()
            )
            .limit(5)
        )
        definitions = list(result)

    # 3. code that calls the changed functions
    changed_names = list({chunk.symbol_name.split(".")[-1] for chunk in changed})
    callers = await keyword_search(db, repository_id, changed_names, limit=10) if changed_names else []

    # 4. fill the rest with hybrid search over the pr title and the added code
    similar = await search_code(db, repository_id, f"{pr_title}\n{added}"[:6000], limit=10)

    # most precise first, until the budget is used up
    picked = []
    skip = {chunk.id for chunk in changed}
    used_tokens = 0
    for chunk in definitions + callers + similar:
        if chunk.id in skip:
            continue
        cost = estimate_tokens(chunk.content)
        if used_tokens + cost > CONTEXT_TOKEN_BUDGET:
            continue
        picked.append(chunk)
        skip.add(chunk.id)
        used_tokens += cost
        if len(picked) == MAX_CONTEXT_CHUNKS:
            break
    return picked
