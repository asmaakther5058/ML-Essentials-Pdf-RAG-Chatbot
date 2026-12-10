# Architecture

Two flows: **building the index** (done once) and **answering a question** (every `/ask` call).

## 1. PDF → chunks → index (`python -m scripts.build_index`)

```
Machine_Learning_Essentials.pdf
        │
        ▼
 app/extract.py ─────────────────────────────────────────────────────────────
   PyMuPDF reads every page as text blocks (with position and font size)
   • skip running headers / page numbers and the table of contents (pages 3-4)
   • font size ≥ 13  → heading  → sets the current section ("3.5 Regularisation")
   • "Table X.Y.Z."  → caption  → find_tables() gives rows/columns
                                  → clean_table() fixes wrapped cells
                                  → saved as a Markdown table
   • "Figure X.Y.Z." → caption  → + saved description from
                                    data/figure_descriptions.json
   • "Worked Example:" + next block → one "example" element
   • line with "=" or an equation number (2.3.1) → "formula" element
   • everything else → "text" element
   Every element keeps: type, text, PDF page (1-48), section, label
        │
        ▼
 app/chunker.py ─────────────────────────────────────────────────────────────
   • table / figure / worked example → always exactly one chunk (never cut)
   • text paragraphs of the same section → grouped up to ~1,200 characters
   • a formula is glued to the paragraph before and after it
   Result: 150 chunks (111 text, 15 table, 18 figure, 6 formula)
        │
        ▼
 app/index.py ───────────────────────────────────────────────────────────────
   • Gemini embeddings (gemini-embedding-001, 768 numbers per chunk)
   • stored in a FAISS index  → index/faiss.index
   • chunk texts + metadata   → index/chunks.json
```

## 2. Question → answer (`POST /ask`)

```
{"question": "..."}
        │
        ▼
 app/main.py      check input (empty / too long → 422), load index (missing → 503)
        │
        ▼
 app/index.py     HYBRID SEARCH
                  ├─ vector search: embed the question → FAISS top 12
                  ├─ keyword search: BM25 top 12 (exact words like "ridge", "k-NN")
                  ├─ merge with Reciprocal Rank Fusion → best 6 chunks
                  └─ if the question names "Table 3.5.1" / "Figure 7.1.1", add that chunk
        │
        ▼
 app/rag.py       ask Gemini (temperature 0) with ONLY those 6 chunks, numbered C1..C6
                  Gemini must reply in JSON:
                  { "answerable": true/false,
                    "answer": "Price = [[c1]] thousand dollars ...",
                    "calculations": [{"id": "c1", "expression": "40 + 2.1*70 - 1.5*5"}],
                    "used_chunks": ["C2"] }
        │
        ├─ answerable = false → "I don't know. The book ... does not cover this."  sources = []
        │
        ├─ app/calculator.py  Python evaluates every expression safely (ast, no eval)
        │                     and puts the numbers into [[c1]] → adds "Working:" lines
        │
        └─ sources are built from the chunks listed in used_chunks
           (section, page, type, label come from OUR metadata, not from the LLM)
        │
        ▼
{"answer": "...", "sources": [{"section": "...", "page": 16, "type": "formula", "label": ""}]}
```

Errors: LLM / network / quota problem → HTTP 502 with a clear message.
