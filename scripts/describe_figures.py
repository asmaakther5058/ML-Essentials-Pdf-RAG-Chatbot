"""Turn every figure into searchable text.

The figures in the book are vector drawings, not image files. So we:
  1. find each "Figure X.Y.Z" caption,
  2. take the drawing area above the caption and render it to a PNG
     (saved in data/figures/ so you can look at it yourself),
  3. ask a vision model (Gemini) to describe it, with all numbers, labels and rules,
  4. save everything to data/figure_descriptions.json (this file is committed,
     so the chatbot runs without a vision model).

    python -m scripts.describe_figures             # render + describe (needs key)
    python -m scripts.describe_figures --render    # only render PNGs, no API calls
Existing descriptions are kept; delete an entry to re-describe that figure.
"""
import json
import sys

import pymupdf

from app import config, llm
from app.extract import find_figures

PROMPT = """This is {label} from a machine learning textbook. Caption: "{caption}".
Describe it so a student who cannot see it can answer questions from it.
Include: the type of chart/diagram, axis names and ranges, every label, number and
legend entry you can read, and the main message. For a decision tree, write every
split as an IF/THEN rule with the exact threshold and the leaf result. For a network
diagram, list the layers and the number of nodes in each. Write plain text, no Markdown.
Do not add facts that are not visible in the image."""


def main():
    out_dir = config.ROOT / "data" / "figures"
    out_dir.mkdir(parents=True, exist_ok=True)
    saved = {}
    if config.FIGURE_DESCRIPTIONS.exists():
        saved = json.loads(config.FIGURE_DESCRIPTIONS.read_text(encoding="utf-8"))

    doc = pymupdf.open(config.PDF_PATH)
    for fig in find_figures(doc):
        page = doc[fig["page"] - 1]
        png = page.get_pixmap(clip=pymupdf.Rect(fig["bbox"]), dpi=200).tobytes("png")
        (out_dir / f"{fig['label'].replace(' ', '_')}.png").write_bytes(png)
        print(f"{fig['label']} (p{fig['page']}): {fig['caption'][:60]}")
        if "--render" in sys.argv or fig["label"] in saved:
            continue
        text = llm.describe_image(png, PROMPT.format(**fig))
        saved[fig["label"]] = {"page": fig["page"], "caption": fig["caption"],
                               "description": text, "described_by": config.LLM_MODEL}
        config.FIGURE_DESCRIPTIONS.write_text(json.dumps(saved, indent=1, ensure_ascii=False),
                                              encoding="utf-8")
    print(f"{len(saved)} descriptions in {config.FIGURE_DESCRIPTIONS}")


if __name__ == "__main__":
    main()
