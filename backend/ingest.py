"""Read PDFs page by page and add only unseen text chunks to Chroma."""
import argparse
import hashlib
import warnings
from pathlib import Path

from langchain_text_splitters import RecursiveCharacterTextSplitter
from pypdf import PdfReader

from backend.config import CHUNK_OVERLAP, CHUNK_SIZE
from backend.store import get_collection


def _doc_type(pdf: Path, root: Path, requested: str) -> str:
    if requested != "auto":
        return requested
    try:
        parent = pdf.parent.relative_to(root)
        return parent.parts[0] if parent.parts else "policy"
    except ValueError:
        return "policy"


def ingest_folder(folder: str | Path, doc_type: str = "auto", collection=None) -> dict:
    """Ingest PDFs only under folder; return newly added chunk counts by file."""
    root = Path(folder).resolve()
    if not root.is_dir():
        raise NotADirectoryError(root)
    collection = collection or get_collection("documents")
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=CHUNK_SIZE, chunk_overlap=CHUNK_OVERLAP
    )
    counts = {}
    batch = {"ids": [], "documents": [], "metadatas": []}

    def flush():
        if batch["ids"]:
            collection.add(**batch)
            for key in batch:
                batch[key].clear()

    for pdf in sorted(root.rglob("*.pdf")):
        # Resolve and verify each candidate remains inside the user-supplied root.
        resolved = pdf.resolve()
        if root not in resolved.parents:
            continue
        added = 0
        title = pdf.stem
        kind = _doc_type(pdf, root, doc_type)
        for page_number, page in enumerate(PdfReader(str(resolved)).pages, 1):
            text = (page.extract_text() or "").strip()
            if not text:
                warnings.warn(f"{pdf.name} page {page_number} has no text; possibly scanned")
                continue
            for index, chunk in enumerate(splitter.split_text(text)):
                digest = hashlib.sha256(pdf.name.encode()).hexdigest()[:12]
                chunk_id = f"{digest}-p{page_number}-c{index}"
                if collection.get(ids=[chunk_id], include=[]) ["ids"]:
                    continue
                batch["ids"].append(chunk_id)
                batch["documents"].append(chunk)
                batch["metadatas"].append({"source": str(pdf), "page": page_number,
                    "doc_type": kind, "doc_title": title, "chunk_id": chunk_id})
                added += 1
                if len(batch["ids"]) == 50:
                    flush()
        counts[pdf.name] = added
        flush()
    return counts


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("folder", help="Folder to scan for PDFs")
    parser.add_argument("--doc-type", default="auto")
    args = parser.parse_args()
    for filename, count in ingest_folder(args.folder, args.doc_type).items():
        print(f"{filename}: {count} chunks indexed")


if __name__ == "__main__":
    main()
