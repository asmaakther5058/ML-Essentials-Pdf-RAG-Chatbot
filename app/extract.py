"""Read the PDF and turn every page into a list of "elements".

An element is one piece of content with its place in the book:
    {"type": "text" | "table" | "figure" | "formula" | "heading",
     "text": "...", "page": 33, "section": "7.1 Decision Trees", "label": "Figure 7.1.1"}

How each kind of content is handled:
  * Text      - PyMuPDF text blocks, in reading order.
  * Headings  - lines like "7.1 Decision Trees" set the current section.
  * Tables    - PyMuPDF find_tables() gives rows and columns; we save the table as a
                Markdown table so the rows/columns stay together. Its caption
                ("Table 3.5.1 ...") gives the label.
  * Figures   - drawn with vector graphics, so there is no text inside them we can read
                reliably. We use the caption + a saved description from
                data/figure_descriptions.json (made by scripts/describe_figures.py).
  * Formulas  - short centred lines with "=" and maths symbols are marked as formulas so
                the chunker keeps them together with their explanation.
"""
import json
import re

import pymupdf

from app import config

TABLE_CAPTION = re.compile(r"^Table\s+([A-Z]?\.?\d+(?:\.\d+)*)\.\s")
FIGURE_CAPTION = re.compile(r"^Figure\s+([A-Z]?\.?\d+(?:\.\d+)*)\.\s")
HEADING = re.compile(r"^(?:(\d+|[A-Z])\.(\d+)|Chapter\s+\d+|Appendix\s+[A-Z])\b[ .:]*\S")
MATH_CHARS = set("=∑Σσθλαβμ∂∇√≈≤≥×·^/−")


class PDFReadError(RuntimeError):
    pass


def open_pdf(path):
    try:
        doc = pymupdf.open(path)
    except Exception as exc:
        raise PDFReadError(f"Cannot open PDF '{path}': {exc}") from exc
    if doc.page_count == 0:
        raise PDFReadError(f"PDF '{path}' has no pages")
    return doc


def _clean(text: str) -> str:
    text = text.replace("­", "").replace("ﬁ", "fi").replace("ﬂ", "fl")
    return re.sub(r"[ \t]+", " ", text).strip()


def _blocks(page):
    """Text blocks of a page as (bbox, text, max font size), top to bottom."""
    out = []
    for b in page.get_text("dict", sort=True)["blocks"]:
        if b.get("type") != 0:
            continue
        lines, size = [], 0.0
        for line in b["lines"]:
            spans = line["spans"]
            lines.append("".join(s["text"] for s in spans))
            size = max([size] + [s["size"] for s in spans])
        text = _clean("\n".join(lines))
        if text:
            out.append((pymupdf.Rect(b["bbox"]), text, size))
    return out


def _inside(rect, area, margin=2):
    return area is not None and pymupdf.Rect(area) + (-margin, -margin, margin, margin) & rect == rect


def find_figures(doc):
    """Find every figure caption and the area of the page that holds the drawing.

    The drawing sits between the caption and the last real paragraph above it.
    Labels inside a figure (axis names, "Approve", "Reject" ...) are short, so we
    take the last text block above the caption that is long (a paragraph,
    a definition box or a table caption) as the upper limit."""
    figures = []
    for page in doc:
        blocks = _blocks(page)
        for i, (rect, text, _) in enumerate(blocks):
            m = FIGURE_CAPTION.match(text)
            if not m:
                continue
            top = page.rect.y0 + 36                       # below the running header
            for prev_rect, prev_text, _ in reversed(blocks[:i]):
                if prev_rect.y1 <= rect.y0 and (len(prev_text) > 120 or TABLE_CAPTION.match(prev_text)):
                    top = max(top, prev_rect.y1)
                    break
            area = pymupdf.Rect(page.rect.x0 + 20, top + 2, page.rect.x1 - 20, rect.y0 - 1)
            figures.append({"label": f"Figure {m.group(1)}", "caption": " ".join(text.split()),
                            "page": page.number + 1, "bbox": tuple(area)})
    return figures


KEEP_HYPHEN = {"long", "high", "low", "well", "self", "non", "multi", "semi"}


def _join(a: str, b: str) -> str:
    """Join two pieces of a cell that was wrapped onto two lines ("exam-" + "ples" -> "examples")."""
    a, b = (a or "").strip(), (b or "").strip()
    if not a or not b:
        return a or b
    if a.endswith("–"):                    # "expectation–" + "maximisation"
        return a + b
    if a.endswith("-") and len(a) > 1 and a[-2].isalpha() and b[0].islower():
        last_word = re.split(r"[\s/]", a[:-1])[-1].lower()
        return a + b if last_word in KEEP_HYPHEN else a[:-1] + b
    return f"{a} {b}"


def clean_table(rows: list[list]) -> list[list[str]]:
    """Fix the usual problems of PDF tables so each real row is ONE row again.

    * A cell that spans two columns comes back as None: copy the cell on its left.
    * A column that is empty except for the header ("Scales" | "to") is merged left.
    * Text wrapped in a cell becomes an extra row whose first cell is empty
      (or whose other cells are all empty): glue it to the row above.
    * Several rows squeezed into one cell with line breaks are split again.
    """
    rows = [[c for c in r] for r in rows if any(c for c in r)]
    for r in rows:                                     # spans
        for j in range(len(r)):
            if r[j] is None:
                r[j] = r[j - 1] if j > 0 else ""
    ncols = len(rows[0])
    for j in range(ncols - 1, 0, -1):                  # header-only columns
        if all(not r[j] for r in rows[1:]) and rows[0][j]:
            rows[0][j - 1] = _join(rows[0][j - 1], rows[0][j])
            for r in rows:
                del r[j]

    out, split_rows = [], set()
    for r in rows:
        counts = [len(c.split("\n")) for c in r]
        if sum(n > 1 for n in counts) >= 2 and len({n for n in counts if n > 1}) == 1:
            n = max(counts)                            # split "A\nB" rows
            for k in range(n):
                new = [c.split("\n")[k] if len(c.split("\n")) == n else (c if k == 0 else (out[-1][i] if out else ""))
                       for i, c in enumerate(r)]
                if k > 0:
                    new[0] = out[-1][0]
                out.append(new)
                split_rows.add(len(out) - 1)
            continue
        r = [c.replace("\n", " ") for c in r]
        is_continuation = out and (not r[0] or not any(r[1:]) or out[-1][0].endswith("-"))
        if is_continuation and (len(out) - 1) not in split_rows:
            out[-1] = [_join(a, b) for a, b in zip(out[-1], r)]
        else:
            out.append(r)
    return out


def table_to_markdown(rows: list[list[str]]) -> str:
    lines = ["| " + " | ".join(rows[0]) + " |", "|" + "---|" * len(rows[0])]
    lines += ["| " + " | ".join(r) + " |" for r in rows[1:]]
    return "\n".join(lines)


EQUATION_NUMBER = re.compile(r"\(\d+\.\d+\.\d+\)\s*$")


def _looks_like_formula(text: str) -> bool:
    """A displayed formula: ends with an equation number like (2.3.1), or is a short
    line with '=' and maths symbols and only a few words."""
    if EQUATION_NUMBER.search(text):
        return True
    words = re.findall(r"[A-Za-z]{4,}", text)
    return len(text) < 160 and "=" in text and any(ch in MATH_CHARS for ch in text) and len(words) <= 6


def _unwrap(text: str) -> str:
    """Join the lines of a paragraph and undo end-of-line hyphenation ("sym-\nmetric")."""
    text = re.sub(r"([a-z])-\n(?=[a-z])", r"\1", text)
    return text.replace("\n", " ")


def _section_for_label(label: str, sections: dict, fallback: str) -> str:
    """Table 3.5.1 / Figure 3.4.1 belong to section 3.5 / 3.4, even when LaTeX
    printed them on the next page under a newer heading."""
    m = re.search(r"([A-Z0-9]+\.\d+)\.\d+$", label)
    return sections.get(m.group(1), fallback) if m else fallback


def extract_elements(path=None) -> list[dict]:
    doc = open_pdf(path or config.PDF_PATH)
    descriptions = {}
    if config.FIGURE_DESCRIPTIONS.exists():
        descriptions = json.loads(config.FIGURE_DESCRIPTIONS.read_text(encoding="utf-8"))
    figures = find_figures(doc)

    # First pass: collect every section heading ("3.5" -> "3.5 Regularisation")
    sections = {}
    for page in doc:
        for _, text, size in _blocks(page):
            text = " ".join(text.split())
            m = re.match(r"^([A-Z0-9]+\.\d+) ", text)
            if size >= 13 and m:
                sections[m.group(1)] = text

    elements, section, chapter = [], "Front matter", ""

    def add(kind, text, label=""):
        sec = _section_for_label(label, sections, section) if label else section
        elements.append({"type": kind, "text": text, "page": pno, "section": sec, "label": label})

    for page in doc:
        pno = page.number + 1
        if pno in (3, 4):
            continue        # table of contents: only titles and page numbers
        tables = list(page.find_tables())
        table_areas = [pymupdf.Rect(t.bbox) for t in tables]
        fig_areas = [pymupdf.Rect(f["bbox"]) for f in figures if f["page"] == pno]
        blocks = _blocks(page)
        used_tables = set()
        example_title = None

        for rect, text, size in blocks:
            if rect.y1 < 40 or rect.y0 > 680:
                continue                    # running header / page number
            if any(_inside(rect, a) for a in table_areas):
                continue                    # table text is added from find_tables()
            if any(_inside(rect, a) for a in fig_areas):
                continue                    # labels printed inside a figure drawing
            flat = " ".join(text.split())

            if TABLE_CAPTION.match(flat):
                # the nearest table below this caption
                free = [j for j in range(len(tables)) if j not in used_tables]
                markdown = ""
                if free:
                    best = min(free, key=lambda j: abs(table_areas[j].y0 - rect.y1))
                    used_tables.add(best)
                    markdown = table_to_markdown(clean_table(tables[best].extract()))
                add("table", f"{flat}\n{markdown}".strip(), "Table " + TABLE_CAPTION.match(flat).group(1))
                continue

            if FIGURE_CAPTION.match(flat):
                label = "Figure " + FIGURE_CAPTION.match(flat).group(1)
                desc = descriptions.get(label, {}).get("description", "(no description saved yet)")
                add("figure", f"{flat}\nFigure description: {desc}", label)
                continue

            if size >= 13:                  # chapter title, section heading or "Exercises"
                if size >= 40:              # big chapter number, sometimes with the title
                    chapter, _, title = text.partition("\n")
                    title = " ".join(title.split())
                    if not title:
                        continue            # the title comes in the next block
                elif re.match(r"^[A-Z0-9]+\.\d+ ", flat) or flat == "Exercises":
                    title = None
                else:
                    title = flat            # chapter title printed below the big number
                if title is not None and not chapter:
                    section = title         # front matter: title page, Preface
                elif title is not None:
                    name = "Appendix" if chapter.isalpha() else "Chapter"
                    section = f"{name} {chapter}: {title}"
                elif flat == "Exercises":
                    section = f"Exercises (Chapter {chapter})"
                else:
                    section = flat
                add("heading", section)
                continue

            if flat.startswith("Worked Example:"):
                example_title = flat        # the example body is the next block
                continue
            if example_title:
                add("example", f"{example_title}\n{_unwrap(text)}")
                example_title = None
                continue

            add("formula" if _looks_like_formula(text) else "text", _unwrap(text))

        # Tables without a caption are skipped on purpose: in this book the only
        # ones are the table of contents (pages 3-4), which is not useful content.
    return elements
