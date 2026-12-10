"""Build the search index:  PDF -> elements -> chunks -> embeddings -> FAISS.

    python -m scripts.build_index           # full build (needs GEMINI_API_KEY)
    python -m scripts.build_index --dump    # only print the chunks, no API calls
    python -m scripts.build_index --keyword-only   # no embeddings: BM25 search only
"""
import sys

from app import config
from app.chunker import make_chunks
from app.extract import PDFReadError, extract_elements
from app.index import build_index


def main():
    try:
        elements = extract_elements(config.PDF_PATH)
    except PDFReadError as exc:
        sys.exit(f"ERROR: {exc}")
    chunks = make_chunks(elements)

    counts = {}
    for c in chunks:
        counts[c["type"]] = counts.get(c["type"], 0) + 1
    print(f"{len(elements)} elements -> {len(chunks)} chunks {counts}")

    if "--dump" in sys.argv:
        for c in chunks:
            print(f"\n=== {c['id']} | p{c['page']} | {c['section']} | {c['type']} | {c['label']} "
                  f"| {len(c['text'])} chars\n{c['text']}")
        return
    build_index(chunks, with_embeddings="--keyword-only" not in sys.argv)
    print(f"Index saved in {config.INDEX_DIR}")


if __name__ == "__main__":
    main()
