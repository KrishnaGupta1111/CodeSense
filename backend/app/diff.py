import re
from dataclasses import dataclass, field

# roughly what the diff part of the prompt may cost, the rest of the budget is for instructions and (later) RAG context
DIFF_TOKEN_BUDGET = 20_000

LOCKFILES = {
    "package-lock.json", "yarn.lock", "pnpm-lock.yaml", "poetry.lock", "Pipfile.lock", "uv.lock", "Cargo.lock",
}
BINARY_EXTENSIONS = (
    ".png", ".jpg", ".jpeg", ".gif", ".webp", ".ico", ".svg", ".pdf", ".zip", ".gz",
    ".woff", ".woff2", ".ttf", ".eot", ".mp4", ".mp3", ".exe", ".dll", ".so", ".pyc",
)
MINIFIED_SUFFIXES = (".min.js", ".min.css", ".map")
GENERATED_DIRS = {"node_modules", "dist", "build", ".next", "__pycache__", "vendor", "coverage"}

HUNK_HEADER = re.compile(r"^@@ -\d+(?:,\d+)? \+(\d+)(?:,\d+)? @@")
OLD_HUNK_START = re.compile(r"^@@ -(\d+)(?:,(\d+))?")


@dataclass
class PreparedDiff:
    text: str = ""
    included: list[str] = field(default_factory=list)
    skipped: dict[str, str] = field(default_factory=dict)  # filename -> reason
    over_budget: list[str] = field(default_factory=list)
    diff_lines: dict[str, set[int]] = field(default_factory=dict)  # filename -> lines that can get an inline comment
    tokens: int = 0


def estimate_tokens(text: str) -> int:
    # about 4 characters per token, close enough for a budget
    return len(text) // 4


def skip_reason(file: dict) -> str | None:
    name = file["filename"]
    folders = name.split("/")[:-1]

    if file["status"] == "removed":
        return "deleted"
    if name.split("/")[-1] in LOCKFILES:
        return "lockfile"
    if name.lower().endswith(BINARY_EXTENSIONS):
        return "binary"
    if name.endswith(MINIFIED_SUFFIXES):
        return "minified"
    if any(folder in GENERATED_DIRS for folder in folders):
        return "generated"
    if not file.get("patch"):
        return "no diff (binary or too large)"
    return None


def split_hunks(patch: str) -> list[list[str]]:
    hunks = []
    for line in patch.splitlines():
        if line.startswith("@@"):
            hunks.append([line])
        elif hunks:
            hunks[-1].append(line)
    return hunks


def number_lines(hunk: list[str]) -> list[str]:
    # put the new file's line number in front of each line, so the model can point at exact lines
    match = HUNK_HEADER.match(hunk[0])
    line_no = int(match.group(1)) if match else 0
    out = [hunk[0]]

    for line in hunk[1:]:
        if line.startswith("\\"):  # "\ No newline at end of file"
            continue
        if line.startswith("-"):
            out.append(f"{'':>5} {line}")  # removed lines don't exist in the new file
        else:
            out.append(f"{line_no:>5} {line}")
            line_no += 1
    return out


def new_file_lines(patch: str) -> set[int]:
    # every line of the new file the diff shows (added + unchanged), github only accepts comments on these
    lines = set()
    for hunk in split_hunks(patch):
        match = HUNK_HEADER.match(hunk[0])
        line_no = int(match.group(1)) if match else 0
        for line in hunk[1:]:
            if not line.startswith(("-", "\\")):
                lines.add(line_no)
                line_no += 1
    return lines


def changed_old_lines(patch: str) -> set[float]:
    # where the patch changes the old file (the one we indexed). a removed line is its own number,
    # code added between old lines 12 and 13 is 12.5, so it only counts for a function containing both lines
    changed = set()
    for hunk in split_hunks(patch):
        match = OLD_HUNK_START.match(hunk[0])
        old_line = int(match.group(1)) if match else 0
        if match and match.group(2) == "0":  # "-12,0" means "insert after line 12"
            old_line += 1

        for line in hunk[1:]:
            if line.startswith("\\"):
                continue
            if line.startswith("-"):
                changed.add(old_line)
                old_line += 1
            elif line.startswith("+"):
                changed.add(old_line - 0.5)
            else:
                old_line += 1
    return changed


def format_file(file: dict) -> str | None:
    # keep only hunks that add something, a hunk that only deletes code has nothing to review
    hunks = [h for h in split_hunks(file["patch"]) if any(line.startswith("+") for line in h[1:])]
    if not hunks:
        return None

    body = "\n".join(line for hunk in hunks for line in number_lines(hunk))
    return f"### {file['filename']} ({file['status']})\n```diff\n{body}\n```\n"


def prepare_diff(files: list[dict], token_budget: int = DIFF_TOKEN_BUDGET) -> PreparedDiff:
    result = PreparedDiff()
    blocks = []

    for file in files:
        name = file["filename"]

        reason = skip_reason(file)
        if reason:
            result.skipped[name] = reason
            continue

        block = format_file(file)
        if block is None:
            result.skipped[name] = "only deletions"
            continue

        # a big file may not fit, but a smaller one after it still might
        cost = estimate_tokens(block)
        if result.tokens + cost > token_budget:
            result.over_budget.append(name)
            continue

        blocks.append(block)
        result.included.append(name)
        result.diff_lines[name] = new_file_lines(file["patch"])
        result.tokens += cost

    if result.over_budget:
        blocks.append("Also changed, not shown to save space: " + ", ".join(result.over_budget) + "\n")

    result.text = "\n".join(blocks)
    return result
