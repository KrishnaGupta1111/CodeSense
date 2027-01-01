"""Scores saved results against the answer keys in cases.py. From backend/: python -m evals.score baseline"""
import argparse
import json

from evals.cases import Bug, Case
from evals.run import MODES, RESULTS, SETS, apply_edits, read_sample_app

NEAR = 5  # lines. a missing check is often reported at the top of the function instead of the exact line


def line_of(text: str, source: str) -> int:
    lines = [number for number, line in enumerate(source.splitlines(), start=1) if text in line]
    if len(lines) != 1:
        raise ValueError(f"{text!r} is on {len(lines)} lines, it must be on exactly one")
    return lines[0]


def is_match(finding: dict, bug: Bug, after: dict[str, str]) -> bool:
    text = f"{finding['title']} {finding['explanation']}".lower()
    return (
        finding["agent"] != "testing"
        and finding["file"] == bug.file
        and abs(finding["line"] - line_of(bug.at, after[bug.file])) <= NEAR
        and any(word in text for word in bug.words)
    )


def is_missing_test(finding: dict, case: Case, after: dict[str, str]) -> bool:
    if finding["agent"] != "testing" or case.untested is None:
        return False
    file, at = case.untested
    return finding["file"] == file and finding["line"] >= line_of(at, after[file]) - NEAR


def score(reviews: list[dict], before: dict[str, str]) -> dict:
    cases = {case.name: case for cases in SETS.values() for case in cases}
    total = {"diff": 0, "repo": 0}
    found = {"diff": 0, "repo": 0}
    right = wrong = tests_needed = tests_found = 0
    missed_bugs, false_alarms, lost_bugs = [], [], []

    for review in reviews:
        case = cases[review["case"]]
        after = apply_edits(case, before)
        kept = [f for f in review["findings"] if f["kept"]]

        for bug in case.bugs:
            total[bug.needs] += 1
            if any(is_match(f, bug, after) for f in kept):
                found[bug.needs] += 1
            else:
                missed_bugs.append(f"{case.name}: {bug.at}")
                # an agent did find it, but merge_results dropped it as a duplicate of something else
                if any(is_match(f, bug, after) for f in review["findings"]):
                    lost_bugs.append(f"{case.name}: {bug.at}")

        if case.untested:
            tests_needed += 1
            tests_found += any(is_missing_test(f, case, after) for f in kept)

        for f in kept:
            if is_missing_test(f, case, after) or any(is_match(f, bug, after) for bug in case.bugs):
                right += 1
            else:
                wrong += 1
                false_alarms.append(f"{case.name}: [{f['agent']}] {f['file']}:{f['line']} {f['title']}")

    return {
        "reviews": len(reviews),
        "found": found,
        "total": total,
        "tests": (tests_found, tests_needed),
        "right": right,
        "wrong": wrong,
        "tokens": sum(r["tokens"] for r in reviews) // max(len(reviews), 1),
        "missed_bugs": missed_bugs,
        "false_alarms": false_alarms,
        "lost_bugs": lost_bugs,
    }


def percent(part: int, whole: int) -> str:
    return f"{100 * part / whole:.0f}% ({part}/{whole})" if whole else "-"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("name")
    parser.add_argument("--set", choices=SETS, default="main")
    parser.add_argument("--details", action="store_true", help="list the missed bugs and false alarms")
    args = parser.parse_args()

    saved = json.loads((RESULTS / f"{args.name}.json").read_text(encoding="utf-8"))
    before = read_sample_app()
    names = {case.name for case in SETS[args.set]}
    print(f"model: {saved['model']}\n")
    print("| Mode | Bugs found | visible in the diff | needs other code | Missing tests found | Precision | Tokens per PR |")
    print("|---|---|---|---|---|---|---|")
    scores = {}
    for mode in MODES:
        reviews = [r for r in saved["reviews"] if r["mode"] == mode and r["case"] in names]
        if not reviews:
            continue
        s = scores[mode] = score(reviews, before)
        found, total = s["found"], s["total"]
        print(
            f"| {mode} | {percent(sum(found.values()), sum(total.values()))} | {percent(found['diff'], total['diff'])} "
            f"| {percent(found['repo'], total['repo'])} | {percent(*s['tests'])} "
            f"| {percent(s['right'], s['right'] + s['wrong'])} | {s['tokens']:,} |"
        )

    if args.details:
        for mode, s in scores.items():
            for title in ("missed_bugs", "lost_bugs", "false_alarms"):
                print(f"\n{mode}, {title.replace('_', ' ')}:")
                print("\n".join(f"  {line}" for line in s[title]) or "  none")


if __name__ == "__main__":
    main()
