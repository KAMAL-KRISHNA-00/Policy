"""Extract and cache structured clauses one PDF page at a time."""
import argparse
import hashlib
import json
from collections import Counter, defaultdict
from pathlib import Path

from pydantic import RootModel, model_validator
from pypdf import PdfReader

from backend.providers import ask_structured
from backend.schemas import Clause, ClauseTopic
from backend.store import get_collection

EXAMPLES = '''Examples:
Page: "Claims must be submitted within 30 days of discharge."
Clause: {"topic":"claim_deadline","quote":"Claims must be submitted within 30 days of discharge.","plain_summary":"Submit the claim within 30 days after discharge.","value":30,"unit":"days","condition":"after discharge","applies_to":"insured"}
Page: "The insured pays a 15 percent co-payment for outpatient treatment."
Clause: {"topic":"co_payment","quote":"The insured pays a 15 percent co-payment for outpatient treatment.","plain_summary":"The insured pays 15 percent for outpatient treatment.","value":15,"unit":"percent","condition":"outpatient treatment","applies_to":"insured"}
Page: "Attach itemized bills and the discharge summary."
Clause: {"topic":"documents_required","quote":"Attach itemized bills and the discharge summary.","plain_summary":"Submit itemized bills and a discharge summary.","value":null,"unit":null,"condition":null,"applies_to":"insured"}
'''
INSTRUCTIONS = "Extract all material clauses from this single page. Use null if absent, never guess. Quotes must be exact excerpts of at most 40 words. Return a JSON array. " + EXAMPLES


class ClauseDraft(Clause):
    """LLM fields; source, page and ID are assigned by code after validation."""
    clause_id: str = ""
    source: str = ""
    page: int = 1
    doc_type: str = "policy"


class ClauseList(RootModel[list[ClauseDraft]]):
    @model_validator(mode="before")
    @classmethod
    def accept_one_clause(cls, value):
        # Some model responses contain one clause object instead of a one-item array.
        return [value] if isinstance(value, dict) else value


def _doc_type(pdf: Path, root: Path, requested: str) -> str:
    if requested != "auto":
        return requested
    relative = pdf.parent.relative_to(root)
    return relative.parts[0] if relative.parts else "policy"


def extract_folder(folder: str | Path, doc_type: str = "auto") -> list[Clause]:
    root = Path(folder).resolve()
    if not root.is_dir():
        raise NotADirectoryError(root)
    cache_path = root / "clauses.jsonl"
    existing = [json.loads(line) for line in cache_path.read_text(encoding="utf-8").splitlines() if line.strip()] if cache_path.exists() else []
    seen = {(row["source"], row["page"], row["page_hash"]) for row in existing}
    output = list(existing)
    collection = get_collection("clauses")
    added: list[Clause] = []
    for pdf in sorted(root.rglob("*.pdf")):
        path = pdf.resolve()
        if root not in path.parents:
            continue
        source = str(pdf.relative_to(root))
        for page_no, page in enumerate(PdfReader(str(path)).pages, 1):
            text = (page.extract_text() or "").strip()
            page_hash = hashlib.sha256(text.encode("utf-8")).hexdigest()
            if (source, page_no, page_hash) in seen:
                continue
            prompt = f"{INSTRUCTIONS}\nDocument: {source}; page: {page_no}\n<page>\n{text}\n</page>"
            result = ask_structured(ClauseList, prompt, temperature=0)
            valid = []
            for index, draft in enumerate(result.root):
                if not draft.quote or draft.quote not in text:
                    continue
                clause = Clause.model_validate({**draft.model_dump(), "clause_id": f"{pdf.stem}-p{page_no}-c{index}",
                    "source": source, "page": page_no, "doc_type": _doc_type(pdf, root, doc_type)})
                valid.append(clause)
                added.append(clause)
            output.append({"source": source, "page": page_no, "page_hash": page_hash,
                           "clauses": [item.model_dump() for item in valid]})
            seen.add((source, page_no, page_hash))
    if added:
        with cache_path.open("w", encoding="utf-8") as stream:
            for row in output:
                stream.write(json.dumps(row, ensure_ascii=False) + "\n")
        collection.add(
            ids=[clause.clause_id for clause in added],
            documents=[clause.plain_summary for clause in added],
            metadatas=[{key: ("" if value is None else value) for key, value in clause.model_dump().items()
                        if key != "plain_summary"} for clause in added],
        )
    elif not cache_path.exists():
        cache_path.write_text("", encoding="utf-8")
    return added


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("folder")
    parser.add_argument("--doc-type", default="auto")
    args = parser.parse_args()
    added = extract_folder(args.folder, args.doc_type)
    counts = Counter((clause.source, clause.topic) for clause in added)
    print("Document | Topic | New clauses")
    for (source, topic), count in sorted(counts.items()):
        print(f"{source} | {topic} | {count}")
    print(f"New clauses extracted: {len(added)}")


if __name__ == "__main__":
    main()
