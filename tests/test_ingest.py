from pathlib import Path

import pytest
from reportlab.pdfgen import canvas

from backend.ingest import ingest_folder


class MemoryCollection:
    def __init__(self):
        self.ids = set()

    def get(self, ids, include):
        return {"ids": [item for item in ids if item in self.ids]}

    def add(self, ids, documents, metadatas):
        self.ids.update(ids)


def test_empty_pdf_page_emits_scanned_warning(tmp_path: Path):
    path = tmp_path / "empty.pdf"
    pdf = canvas.Canvas(str(path))
    pdf.showPage()
    pdf.save()
    with pytest.warns(UserWarning, match="no text; possibly scanned"):
        assert ingest_folder(tmp_path, collection=MemoryCollection()) == {"empty.pdf": 0}
