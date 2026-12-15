"""Compare extracted clauses and ask a quote-grounded conflict judge."""
import argparse
import json
from collections import defaultdict
from itertools import combinations
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, Field, model_validator

from backend.config import MAX_PAIRS_PER_TOPIC
from backend.providers import ask_structured
from backend.schemas import Clause

SAFETY_TEXT = "Possible conflict. Confirm with your insurer or a qualified professional. This is not legal advice."
DAY_FACTORS = {"days": 1, "months": 30, "years": 365}


class Conflict(BaseModel):
    is_conflict: bool
    type: Literal["limit_mismatch", "deadline_mismatch", "eligibility_mismatch",
                  "exclusion_vs_coverage", "procedure_mismatch"]
    severity: Literal["high", "medium", "low"]
    confidence: Literal["low", "medium", "high"]
    clause_a_id: str
    clause_b_id: str
    explanation: str
    why_it_matters_for_claim: str
    precedence_note: str | None = None

    @model_validator(mode="after")
    def short_explanation(self):
        if len(self.explanation.split()) > 60:
            raise ValueError("explanation must be at most 60 words")
        return self


def comparable_value(clause: Clause) -> float | None:
    """Convert comparable time values to days; leave other units unchanged."""
    if clause.value is None or clause.unit is None:
        return None
    return clause.value * DAY_FACTORS.get(clause.unit, 1)


def numeric_candidate(a: Clause, b: Clause) -> bool:
    if a.value is None or b.value is None or a.unit is None or b.unit is None:
        return False
    if a.unit == b.unit:
        return a.value != b.value
    if a.unit in DAY_FACTORS and b.unit in DAY_FACTORS:
        return comparable_value(a) != comparable_value(b)
    return False


def load_clauses(path: Path) -> list[Clause]:
    clauses = []
    for line in path.read_text(encoding="utf-8").splitlines():
        row = json.loads(line)
        if "clauses" in row:
            clauses.extend(Clause.model_validate(item) for item in row["clauses"])
        else:
            clauses.append(Clause.model_validate(row))
    return clauses


def find_conflicts(clauses: list[Clause], judge=ask_structured) -> list[dict]:
    groups = defaultdict(list)
    for clause in clauses:
        groups[clause.topic].append(clause)
    results, seen = [], set()
    for topic, group in groups.items():
        candidates = []
        for a, b in combinations(group, 2):
            if a.source == b.source:
                continue
            pair_key = tuple(sorted((a.clause_id, b.clause_id)))
            if pair_key in seen:
                continue
            seen.add(pair_key)
            candidates.append((a, b, numeric_candidate(a, b)))
        for a, b, is_numeric in candidates[:MAX_PAIRS_PER_TOPIC]:
            # Judge input intentionally contains only source labels and verbatim quotes.
            prompt = ("Determine whether these clauses conflict. Return the required Conflict JSON. "
                      "Only the quoted text and source labels are evidence. Never infer which document prevails.\n"
                      f"A source: {a.source}\nA quote: {a.quote}\n"
                      f"B source: {b.source}\nB quote: {b.quote}")
            result = judge(Conflict, prompt, temperature=0)
            if result.clause_a_id != a.clause_id or result.clause_b_id != b.clause_id:
                result = result.model_copy(update={"clause_a_id": a.clause_id, "clause_b_id": b.clause_id})
            if result.precedence_note and not any(
                phrase in (a.quote + " " + b.quote).lower()
                for phrase in ("prevails", "takes precedence", "supersedes", "overrides")
            ):
                result = result.model_copy(update={"precedence_note": None})
            if result.is_conflict:
                results.append({**result.model_dump(), "numeric_candidate": is_numeric,
                                "needs_human_review": result.confidence == "low",
                                "source_a": a.source, "page_a": a.page,
                                "source_b": b.source, "page_b": b.page})
    return results


def compare_gold(conflicts: list[dict], gold_path: Path) -> tuple[list, list, list]:
    gold = [json.loads(line) for line in gold_path.read_text(encoding="utf-8").splitlines() if line.strip()]
    def key(row):
        return frozenset(((Path(row.get("source_a", row.get("doc_a", ""))).name, row.get("page_a")),
                          (Path(row.get("source_b", row.get("doc_b", ""))).name, row.get("page_b"))))
    found_keys = {key(row) for row in conflicts}
    gold_keys = {key(row) for row in gold}
    return ([row for row in gold if key(row) in found_keys],
            [row for row in gold if key(row) not in found_keys],
            [row for row in conflicts if key(row) not in gold_keys])


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--run", action="store_true")
    parser.add_argument("--clauses", default="samples/clauses.jsonl")
    parser.add_argument("--gold", default="samples/gold_conflicts.jsonl")
    args = parser.parse_args()
    if not args.run:
        parser.error("use --run to judge candidate pairs")
    clauses = load_clauses(Path(args.clauses))
    conflicts = find_conflicts(clauses)
    Path("conflicts.json").write_text(json.dumps(conflicts, indent=2), encoding="utf-8")
    try:
        from rich.console import Console
        from rich.table import Table
        table = Table(title="Possible clause conflicts")
        for col in ("id", "type", "severity", "document A page vs document B page", "explanation"):
            table.add_column(col)
        for i, row in enumerate(conflicts, 1):
            review = " [needs human review]" if row["needs_human_review"] else ""
            table.add_row(str(i), row["type"], row["severity"],
                          f'{row["source_a"]} p.{row["page_a"]} vs {row["source_b"]} p.{row["page_b"]}',
                          row["explanation"] + review)
        Console().print(table)
    except ImportError:
        for row in conflicts:
            print(row)
    print(SAFETY_TEXT)
    found, missed, extra = compare_gold(conflicts, Path(args.gold))
    print("found:", json.dumps(found, ensure_ascii=False))
    print("missed:", json.dumps(missed, ensure_ascii=False))
    print("extra:", json.dumps(extra, ensure_ascii=False))


if __name__ == "__main__":
    main()
