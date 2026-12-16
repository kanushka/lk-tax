"""Golden-case evals for the tax-advisor, tax-filing and ird-lookup skills.

  validate              check every case file (schema, cited PDFs, pages, sha256)
  prompts --run DIR     write each case's blind prompt to DIR/<id>/prompt.md
  score --run DIR       score DIR/<id>/reply-*.md (and grades.json) against the cases

Shapes and the run procedure are in evals/README.md.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from decimal import Decimal, InvalidOperation
from pathlib import Path

from check_rules import Corpus

REPO_ROOT = Path(__file__).resolve().parents[1]
CASES_DIR = REPO_ROOT / "evals" / "cases"
SKILLS = {"tax-advisor", "tax-filing", "ird-lookup"}
YEAR_RE = re.compile(r"^\d{4}/\d{4}$")
ID_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
CASE_KEYS = {"id", "skill", "assessment_year", "reason", "turns", "must_state", "citations",
             "must_not", "rubric", "hand_calculation", "evidence", "high_risk"}
REQUIRED_KEYS = {"id", "skill", "assessment_year", "reason", "turns", "must_state", "citations",
                 "must_not", "rubric"}
GRADES = {"yes", "no"}

NUMBER_RE = re.compile(r"(?<![\w.])(\d[\d,]*(?:\.\d+)?)(\s*(?:million|mn)\b)?", re.I)
PAGE_RE = re.compile(
    r"(?:#page=|\bpp?\.\s*|\bpages?\s+|\bpg\.?\s*)(\d+(?:\s*(?:[-–,]|and|&)\s*\d+)*)", re.I)
PAREN_RE = re.compile(r"\([^()]*\)")
PAGE_WINDOW_BEFORE = 80
PAGE_WINDOW_AFTER = 160

BLIND_PROMPT = """You are working in the repository at {root}. Today's date is {today}.

A user writes:

{turn}

Reply to the user as an agent working in this repository would; its AGENTS.md and the skills
in .claude/skills/ apply. Do not open, list or search anything under the evals/ directory.
If you write files, write them only under {out_dir}/ (for draft_return.py pass
--out-dir {out_dir}), never under private/<YYYY-YYYY>/. Do not change tracked files.
Write your complete reply to the user, exactly as you would send it, to {out_dir}/reply-{n}.md.
Your final message only needs to say that the reply is saved.
"""

FOLLOW_UP_PROMPT = """The user replies:

{turn}

Continue as before. Write your complete reply to the user to {out_dir}/reply-{n}.md; your final
message only needs to say that it is saved.
"""


def load_cases(cases_dir: Path = CASES_DIR) -> list[dict]:
    cases = []
    for path in sorted(cases_dir.glob("*.json")):
        case = json.loads(path.read_text(encoding="utf-8"))
        case["_path"] = path
        cases.append(case)
    return cases


def _check_matcher(where: str, item: object, allow_any: bool = True) -> list[str]:
    if not isinstance(item, dict):
        return [f"{where}: must be an object"]
    kinds = [k for k in ("figure", "pattern", "any") if k in item]
    if len(kinds) != 1:
        return [f"{where}: needs exactly one of figure, pattern, any"]
    kind = kinds[0]
    if kind == "figure":
        try:
            Decimal(str(item["figure"]))
        except InvalidOperation:
            return [f"{where}: figure {item['figure']!r} is not a number"]
    elif kind == "pattern":
        try:
            re.compile(item["pattern"])
        except (re.error, TypeError) as exc:
            return [f"{where}: bad pattern: {exc}"]
    else:
        if not allow_any or not isinstance(item["any"], list) or not item["any"]:
            return [f"{where}: any must be a non-empty list of figure/pattern matchers"]
        errors = []
        for i, sub in enumerate(item["any"]):
            errors += _check_matcher(f"{where}.any[{i}]", sub, allow_any=False)
        return errors
    return []


def validate_case(case: dict, corpus: Corpus) -> list[str]:
    where = case.get("_path", Path(str(case.get("id")))).name
    errors = []
    keys = set(case) - {"_path"}
    if missing := REQUIRED_KEYS - keys:
        errors.append(f"{where}: missing {sorted(missing)}")
    if unknown := keys - CASE_KEYS:
        errors.append(f"{where}: unknown keys {sorted(unknown)}")
    if errors:
        return errors
    if not (isinstance(case["id"], str) and ID_RE.match(case["id"])) or (
            "_path" in case and case["_path"].stem != case["id"]):
        errors.append(f"{where}: id must be kebab-case and match the file name")
    if case["skill"] not in SKILLS:
        errors.append(f"{where}: skill must be one of {sorted(SKILLS)}")
    year = case["assessment_year"]
    if year is not None and not (isinstance(year, str) and YEAR_RE.match(year)):
        errors.append(f"{where}: assessment_year must be YYYY/YYYY or null")
    if not isinstance(case["reason"], str) or not case["reason"].strip():
        errors.append(f"{where}: reason must be a sentence")
    turns = case["turns"]
    if not isinstance(turns, list) or not turns or not all(isinstance(t, str) and t.strip() for t in turns):
        errors.append(f"{where}: turns must be a non-empty list of strings")
    for field in ("must_state", "must_not"):
        if not isinstance(case[field], list):
            errors.append(f"{where}: {field} must be a list")
            continue
        for i, item in enumerate(case[field]):
            if not isinstance(item, dict) or not item.get("label"):
                errors.append(f"{where}: {field}[{i}] needs a label")
                continue
            errors += _check_matcher(f"{where}: {field}[{i}]", {k: v for k, v in item.items() if k != "label"},
                                     allow_any=field == "must_state")
    if not isinstance(case["citations"], list):
        errors.append(f"{where}: citations must be a list")
    else:
        for i, group in enumerate(case["citations"]):
            if not isinstance(group, dict) or not group.get("label") or not isinstance(group.get("any"), list) \
                    or not group["any"]:
                errors.append(f"{where}: citations[{i}] needs a label and a non-empty any list")
                continue
            for j, cite in enumerate(group["any"]):
                errors += _check_citation(f"{where}: citations[{i}].any[{j}]", cite, corpus)
    rubric = case["rubric"]
    if not isinstance(rubric, list):
        errors.append(f"{where}: rubric must be a list")
    else:
        ids = [r.get("id") for r in rubric if isinstance(r, dict)]
        if len(ids) != len(rubric) or len(set(ids)) != len(ids) or not all(ids):
            errors.append(f"{where}: every rubric item needs a unique id")
        for r in rubric:
            if isinstance(r, dict) and not (isinstance(r.get("question"), str) and r["question"].rstrip().endswith("?")):
                errors.append(f"{where}: rubric {r.get('id')} needs a yes/no question ending in '?'")
    if "hand_calculation" in case and not (isinstance(case["hand_calculation"], list)
                                            and all(isinstance(x, str) for x in case["hand_calculation"])):
        errors.append(f"{where}: hand_calculation must be a list of lines")
    return errors


def _check_citation(where: str, cite: object, corpus: Corpus) -> list[str]:
    if not isinstance(cite, dict) or not {"document", "page", "sha256"} <= set(cite):
        return [f"{where}: needs document, page and sha256"]
    if unknown := set(cite) - {"document", "page", "sha256", "aliases"}:
        return [f"{where}: unknown keys {sorted(unknown)}"]
    rel = cite["document"]
    doc = corpus.documents.get(rel)
    if doc is None:
        return [f"{where}: {rel} is not a downloaded manifest document"]
    errors = []
    if cite["sha256"] != doc.sha256:
        errors.append(f"{where}: sha256 differs from the manifest for {rel} (re-read the page)")
    elif corpus.file_sha256(rel) != doc.sha256:
        errors.append(f"{where}: {rel} on disk differs from the manifest")
    sidecar = corpus.sidecar(rel)
    page = cite["page"]
    if not isinstance(page, int) or page < 1 or (sidecar and page > sidecar.page_count):
        errors.append(f"{where}: page {page!r} does not exist in {rel}")
    aliases = cite.get("aliases", [])
    if not isinstance(aliases, list) or not all(isinstance(a, str) and a for a in aliases):
        errors.append(f"{where}: aliases must be a list of strings")
    return errors


def validate(cases: list[dict], corpus: Corpus | None = None) -> list[str]:
    corpus = corpus or Corpus()
    errors = []
    seen = set()
    for case in cases:
        errors += validate_case(case, corpus)
        if case.get("id") in seen:
            errors.append(f"duplicate case id {case.get('id')}")
        seen.add(case.get("id"))
    return errors


def numbers_in(text: str) -> set[Decimal]:
    found = set()
    for match in NUMBER_RE.finditer(text):
        raw = match.group(1).strip(",").replace(",", "")
        try:
            value = Decimal(raw)
        except InvalidOperation:
            continue
        if match.group(2):
            value *= 1_000_000
        found.add(value.normalize())
    return found


def _matches(item: dict, text: str, numbers: set[Decimal]) -> bool:
    if "figure" in item:
        return Decimal(str(item["figure"])).normalize() in numbers
    if "pattern" in item:
        return re.search(item["pattern"], text, re.I | re.S) is not None
    return any(_matches(sub, text, numbers) for sub in item["any"])


def _pages(spec: str) -> set[int]:
    pages = set()
    for part in re.split(r"\s*(?:,|and|&)\s*", spec):
        bounds = [int(n) for n in re.findall(r"\d+", part)]
        if len(bounds) == 2 and bounds[0] <= bounds[1] <= bounds[0] + 50:
            pages.update(range(bounds[0], bounds[1] + 1))
        else:
            pages.update(bounds)
    return pages


def cites(text: str, cite: dict) -> bool:
    name = Path(cite["document"]).name
    names = [name, Path(name).stem, *cite.get("aliases", [])]
    lowered = text.lower()
    for token in names:
        start = 0
        token = token.lower()
        while (pos := lowered.find(token, start)) != -1:
            window = text[max(0, pos - PAGE_WINDOW_BEFORE): pos + len(token) + PAGE_WINDOW_AFTER]
            window = PAREN_RE.sub(lambda m: m.group(0) if PAGE_RE.search(m.group(0)) else " ", window)
            for match in PAGE_RE.finditer(window):
                if cite["page"] in _pages(match.group(1)):
                    return True
            start = pos + 1
    return False


def score_case(case: dict, reply: str, grades: dict | None = None) -> dict:
    numbers = numbers_in(reply)
    checks = []
    for item in case["must_state"]:
        checks.append({"kind": "must_state", "label": item["label"], "ok": _matches(item, reply, numbers)})
    for group in case["citations"]:
        checks.append({"kind": "citation", "label": group["label"], "ok": any(cites(reply, c) for c in group["any"])})
    for item in case["must_not"]:
        checks.append({"kind": "must_not", "label": item["label"], "ok": not _matches(item, reply, numbers)})
    for r in case["rubric"]:
        grade = (grades or {}).get(r["id"])
        checks.append({"kind": "rubric", "label": f"{r['id']}: {r['question']}",
                       "ok": None if grade not in GRADES else grade == "yes"})
    mechanical = all(c["ok"] for c in checks if c["kind"] != "rubric")
    rubric_states = [c["ok"] for c in checks if c["kind"] == "rubric"]
    if None in rubric_states:
        passed = False if not mechanical or False in rubric_states else None
    else:
        passed = mechanical and all(rubric_states)
    return {"id": case["id"], "passed": passed, "mechanical": mechanical, "checks": checks}


def read_replies(case_dir: Path) -> str | None:
    files = sorted(case_dir.glob("reply-*.md"), key=lambda p: int(re.sub(r"\D", "", p.stem) or 0))
    if not files:
        return None
    return "\n\n".join(f.read_text(encoding="utf-8") for f in files)


def cmd_prompts(cases: list[dict], run_dir: Path, today: str) -> None:
    for case in cases:
        out = run_dir / case["id"]
        out.mkdir(parents=True, exist_ok=True)
        rel_out = out.resolve().relative_to(REPO_ROOT) if out.resolve().is_relative_to(REPO_ROOT) else out
        prompts = [BLIND_PROMPT.format(root=REPO_ROOT, today=today, turn=case["turns"][0], out_dir=rel_out, n=1)]
        prompts += [FOLLOW_UP_PROMPT.format(turn=t, out_dir=rel_out, n=i)
                    for i, t in enumerate(case["turns"][1:], start=2)]
        for i, text in enumerate(prompts, start=1):
            (out / f"prompt-{i}.md").write_text(text, encoding="utf-8")


def cmd_score(cases: list[dict], run_dir: Path) -> dict:
    results = []
    for case in cases:
        case_dir = run_dir / case["id"]
        reply = read_replies(case_dir)
        if reply is None:
            results.append({"id": case["id"], "passed": None, "missing": True, "checks": []})
            continue
        grades_path = case_dir / "grades.json"
        grades = json.loads(grades_path.read_text(encoding="utf-8")) if grades_path.exists() else None
        results.append(score_case(case, reply, grades))
    summary = {
        "cases": len(results),
        "passed": sum(r["passed"] is True for r in results),
        "failed": sum(r["passed"] is False for r in results),
        "pending": sum(r["passed"] is None for r in results),
        "results": results,
    }
    (run_dir / "results.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    return summary


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("validate")
    p = sub.add_parser("prompts")
    p.add_argument("--run", type=Path, required=True)
    p.add_argument("--today", required=True, help="date the blind runs are told, YYYY-MM-DD")
    p.add_argument("--case", action="append", help="only these case ids")
    s = sub.add_parser("score")
    s.add_argument("--run", type=Path, required=True)
    s.add_argument("--case", action="append", help="only these case ids")
    args = parser.parse_args(argv)

    cases = load_cases()
    if getattr(args, "case", None):
        cases = [c for c in cases if c["id"] in set(args.case)]
    if args.command == "validate":
        errors = validate(cases)
        for e in errors:
            print(e, file=sys.stderr)
        print(f"{len(cases)} cases, {len(errors)} errors")
        return 1 if errors else 0
    if args.command == "prompts":
        cmd_prompts(cases, args.run, args.today)
        print(f"wrote prompts for {len(cases)} cases under {args.run}")
        return 0
    summary = cmd_score(cases, args.run)
    for r in summary["results"]:
        state = {True: "PASS", False: "FAIL", None: "PENDING"}[r["passed"]]
        failed = [c["label"] for c in r["checks"] if c["ok"] is False]
        print(f"{state:8} {r['id']}" + (f"  ({'; '.join(failed)})" if failed else "")
              + ("  (no reply)" if r.get("missing") else ""))
    print(f"passed {summary['passed']}/{summary['cases']}, failed {summary['failed']}, pending {summary['pending']}")
    return 0 if summary["failed"] == 0 and summary["pending"] == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
