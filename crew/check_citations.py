"""Verify action-plan [file, page] citations appear in conflicts.json."""
import json
import re
import sys
from pathlib import Path


def available_citations(path: Path) -> set[tuple[str, int]]:
    rows = json.loads(path.read_text(encoding="utf-8"))
    citations = set()
    for row in rows:
        for source, page in ((row.get("source_a"), row.get("page_a")),
                             (row.get("source_b"), row.get("page_b"))):
            if source and page is not None:
                citations.add((Path(source).name, int(page)))
    return citations


def main():
    plan = Path(sys.argv[1] if len(sys.argv) > 1 else "action_plan.md")
    conflicts = Path(sys.argv[2] if len(sys.argv) > 2 else "../conflicts.json")
    if not plan.exists() or not conflicts.exists():
        print("Cannot check citations: action_plan.md or conflicts.json is missing.")
        raise SystemExit(2)
    expected = available_citations(conflicts)
    found = re.findall(r"\[([^\],]+),\s*(\d+)\]", plan.read_text(encoding="utf-8"))
    invalid = [(name.strip(), int(page)) for name, page in found if (Path(name.strip()).name, int(page)) not in expected]
    if invalid:
        print(f"FAIL: {len(invalid)} citation(s) absent from conflicts.json: {invalid}")
        raise SystemExit(1)
    print(f"PASS: checked {len(found)} citation(s); all appear in conflicts.json.")


if __name__ == "__main__":
    main()
