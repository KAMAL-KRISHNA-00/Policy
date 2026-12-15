"""Command line interface for asking questions about ingested PDFs."""
import argparse

from backend.retrieval import answer, retrieve


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("question")
    parser.add_argument("--debug", action="store_true")
    parser.add_argument("--doc-type", action="append", dest="doc_types")
    parser.add_argument("--source")
    args = parser.parse_args()
    if args.debug:
        for hit in retrieve(args.question, doc_types=args.doc_types, source=args.source):
            print(f"distance={hit.distance:.4f} [{hit.source}, {hit.page}] ({hit.doc_type})\n{hit.text}\n")
    result = answer(args.question, doc_types=args.doc_types, source=args.source)
    print(result.answer)
    for citation in result.citations:
        print(f"[{citation.file}, {citation.page}]")


if __name__ == "__main__":
    main()
