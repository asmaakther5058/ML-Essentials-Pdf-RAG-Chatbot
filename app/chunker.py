"""Cut the elements into chunks.

Rules:
  * Every table, every figure and every worked example is ONE chunk. They are
    never cut, because the meaning is in the whole thing (rows + columns, all
    splits of a tree, all numbers of an example).
  * Normal text is grouped inside one section, up to about CHUNK_CHARS (1,200)
    characters. We only cut between whole paragraphs, never inside one.
  * A formula is glued to the paragraph before AND after it, so the chunk holds the
    formula together with its explanation.
  * A new section always starts a new chunk. The section heading is put at the top.

Why ~1,200 characters (~250-300 tokens)? The book is short and every paragraph is
a self-contained definition. Small chunks give precise page/section citations,
and 6 of them still fit easily in the LLM prompt. Bigger chunks mixed several
topics and made the search less precise.
"""
import re

from app import config


def _example_type(text: str) -> str:
    # worked examples with arithmetic count as "formula" content
    return "formula" if re.search(r"\d\s*[=+×−\-/]\s*\d|=", text) else "text"


def make_chunks(elements: list[dict]) -> list[dict]:
    chunks: list[dict] = []
    buf: list[dict] = []          # text/formula paragraphs waiting to become one chunk
    glue_next = False             # True right after a formula: the next paragraph joins it

    def flush():
        nonlocal buf
        body = [e for e in buf if e["type"] != "heading"]
        if body:
            has_formula = any(e["type"] == "formula" for e in buf)
            chunks.append({"type": "formula" if has_formula else "text", "label": "",
                           "page": body[0]["page"], "section": buf[0]["section"],
                           "text": "\n".join(e["text"] for e in buf)})
        buf = []

    for el in elements:
        kind = el["type"]
        if kind in ("table", "figure", "example"):
            flush()
            chunk = dict(el)
            if kind == "example":
                chunk["type"] = _example_type(el["text"])
            chunks.append(chunk)
            glue_next = False
            continue
        if kind == "heading":
            flush()
            buf = [el]            # heading goes at the top of the next chunk
            glue_next = False
            continue
        if buf and buf[-1]["section"] != el["section"]:
            flush()
        size = sum(len(e["text"]) for e in buf)
        too_big = size + len(el["text"]) > config.CHUNK_CHARS
        if too_big and buf and kind != "formula" and not glue_next:
            flush()
        buf.append(el)
        glue_next = kind == "formula"
    flush()

    for i, c in enumerate(chunks):
        c["id"] = f"chunk_{i:03d}"
    return chunks
