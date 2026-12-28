import io
import logging
import tarfile
from dataclasses import dataclass
from datetime import datetime, timezone

import tree_sitter_javascript
import tree_sitter_python
import tree_sitter_typescript
from langchain_google_genai import GoogleGenerativeAIEmbeddings
from sqlalchemy import delete
from sqlalchemy.ext.asyncio import AsyncSession
from tree_sitter import Language, Node, Parser

from app.config import settings
from app.diff import GENERATED_DIRS, MINIFIED_SUFFIXES
from app.github import download_repo_archive, get_branch_sha, get_installation_token
from app.models import EMBEDDING_DIMENSIONS, CodeChunk, Repository

logger = logging.getLogger(__name__)

PYTHON = Language(tree_sitter_python.language())
JAVASCRIPT = Language(tree_sitter_javascript.language())
TYPESCRIPT = Language(tree_sitter_typescript.language_typescript())
TSX = Language(tree_sitter_typescript.language_tsx())

# file extension -> (language name, tree-sitter grammar)
LANGUAGES = {
    ".py": ("python", PYTHON),
    ".js": ("javascript", JAVASCRIPT),
    ".jsx": ("javascript", JAVASCRIPT),
    ".ts": ("typescript", TYPESCRIPT),
    ".tsx": ("typescript", TSX),
}

FUNCTION_NODES = {"function_definition", "function_declaration", "generator_function_declaration", "method_definition"}
CLASS_NODES = {"class_definition", "class_declaration", "abstract_class_declaration"}

MAX_FILE_BYTES = 200_000  # bigger files are almost always generated or data
MAX_CLASS_LINES = 150  # a bigger class is split into its methods
MAX_CHUNK_CHARS = 12_000  # about 3k tokens, keeps one huge function from flooding the prompt later


@dataclass
class Chunk:
    file_path: str
    symbol_name: str
    symbol_type: str  # function | class | method | module
    language: str
    start_line: int
    end_line: int
    content: str


def read_source_files(archive: bytes) -> list[tuple[str, bytes]]:
    # read straight from memory, nothing from the repo is written to disk or run
    files = []
    with tarfile.open(fileobj=io.BytesIO(archive), mode="r:gz") as tar:
        for member in tar.getmembers():
            if not member.isfile() or member.size > MAX_FILE_BYTES:
                continue

            # github puts everything inside a top folder like "owner-repo-abc123/"
            path = member.name.split("/", 1)[-1]
            folders = path.split("/")[:-1]
            if not path.endswith(tuple(LANGUAGES)) or path.endswith(MINIFIED_SUFFIXES):
                continue
            if any(folder in GENERATED_DIRS for folder in folders):
                continue

            files.append((path, tar.extractfile(member).read()))
    return files


def symbol_of(node: Node) -> tuple[str, str] | None:
    # returns ("function" or "class", name) if this node is a named function or class
    if node.type == "decorated_definition":  # python @decorator above a def or class
        return symbol_of(node.child_by_field_name("definition"))

    if node.type in FUNCTION_NODES or node.type in CLASS_NODES:
        name = node.child_by_field_name("name")
        if name is None:
            return None
        return ("class" if node.type in CLASS_NODES else "function"), name.text.decode()

    # const handler = () => {...} or const handler = function () {...}
    if node.type == "variable_declarator":
        value = node.child_by_field_name("value")
        if value is not None and value.type in ("arrow_function", "function_expression"):
            return "function", node.child_by_field_name("name").text.decode()

    return None


def chunk_file(path: str, source: bytes) -> list[Chunk]:
    extension = "." + path.rsplit(".", 1)[-1]
    language, grammar = LANGUAGES[extension]
    tree = Parser(grammar).parse(source)
    chunks = []

    def add(node: Node, symbol_type: str, name: str):
        chunks.append(
            Chunk(
                file_path=path,
                symbol_name=name,
                symbol_type=symbol_type,
                language=language,
                start_line=node.start_point.row + 1,
                end_line=node.end_point.row + 1,
                content=source[node.start_byte : node.end_byte].decode("utf-8", errors="replace")[:MAX_CHUNK_CHARS],
            )
        )

    def walk(node: Node, class_name: str | None):
        for child in node.children:
            symbol = symbol_of(child)
            if symbol is None:
                walk(child, class_name)  # look inside exports, if blocks, class bodies...
                continue

            kind, name = symbol
            if kind == "class":
                lines = child.end_point.row - child.start_point.row + 1
                if lines <= MAX_CLASS_LINES:
                    add(child, "class", name)
                else:
                    walk(child, class_name=name)
            elif class_name:
                add(child, "method", f"{class_name}.{name}")
            else:
                add(child, "function", name)

    walk(tree.root_node, class_name=None)

    # a file with no functions or classes (config, routes, scripts) is kept as one piece
    text = source.decode("utf-8", errors="replace")
    if not chunks and text.strip():
        lines = text.count("\n") + 1
        chunks.append(Chunk(path, path.rsplit("/", 1)[-1], "module", language, 1, lines, text[:MAX_CHUNK_CHARS]))
    return chunks


def embedding_model() -> GoogleGenerativeAIEmbeddings:
    return GoogleGenerativeAIEmbeddings(model=settings.gemini_embedding_model, api_key=settings.gemini_api_key)


async def embed_chunks(chunks: list[Chunk]) -> list[list[float]]:
    # the path helps too, "auth/session.py" already says a lot about the code inside
    texts = [f"{chunk.file_path}\n{chunk.content}" for chunk in chunks]
    return await embedding_model().aembed_documents(
        texts, task_type="RETRIEVAL_DOCUMENT", output_dimensionality=EMBEDDING_DIMENSIONS
    )


async def index_repository(db: AsyncSession, repository: Repository):
    owner, name = repository.full_name.split("/")
    token = await get_installation_token(repository.installation_id)
    sha = await get_branch_sha(token, owner, name, repository.default_branch)

    if repository.index_status == "ready" and repository.indexed_commit_sha == sha:
        logger.info("%s is already indexed at %s", repository.full_name, sha[:7])
        return

    repository.index_status = "indexing"
    await db.commit()

    try:
        archive = await download_repo_archive(token, owner, name, sha)
        chunks = [chunk for path, source in read_source_files(archive) for chunk in chunk_file(path, source)]
        vectors = await embed_chunks(chunks) if chunks else []
    except Exception:
        repository.index_status = "failed"
        await db.commit()
        raise

    await save_chunks(db, repository, chunks, vectors, sha)
    logger.info("indexed %s at %s: %d chunks", repository.full_name, sha[:7], len(chunks))


async def save_chunks(
    db: AsyncSession, repository: Repository, chunks: list[Chunk], vectors: list[list[float]], sha: str
):
    # swap the old chunks for the new ones in one transaction
    await db.execute(delete(CodeChunk).where(CodeChunk.repository_id == repository.id))
    for chunk, vector in zip(chunks, vectors):
        db.add(
            CodeChunk(
                repository_id=repository.id,
                file_path=chunk.file_path,
                symbol_name=chunk.symbol_name,
                symbol_type=chunk.symbol_type,
                language=chunk.language,
                start_line=chunk.start_line,
                end_line=chunk.end_line,
                content=chunk.content,
                embedding=vector,
            )
        )
    repository.indexed_commit_sha = sha
    repository.index_status = "ready"
    repository.indexed_at = datetime.now(timezone.utc)
    await db.commit()
