import json
from pathlib import Path

from pypdf import PdfReader

ROOT = Path(__file__).parents[1] / "samples"

def test_generated_pdfs_and_gold_pages():
    for path in ROOT.glob("*.pdf"):
        assert all((page.extract_text() or "").strip() for page in PdfReader(path).pages)
    for line in (ROOT / "gold_conflicts.jsonl").read_text().splitlines():
        item = json.loads(line)
        for side in ("a", "b"):
            reader = PdfReader(ROOT / item[f"doc_{side}"])
            text = reader.pages[item[f"page_{side}"] - 1].extract_text().lower()
            assert item["topic"].lower() in text
