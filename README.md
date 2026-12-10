 <div align="center">

# 📘 Machine Learning Essentials -· PDF Chatbot

### A book-grounded RAG chatbot that reads text, tables, figures and formulas, and admits when the book has no answer

![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-REST%20API-009688?logo=fastapi&logoColor=white)
![Gemini](https://img.shields.io/badge/Google%20Gemini-free%20tier-4285F4?logo=google&logoColor=white)
![PyMuPDF](https://img.shields.io/badge/PDF-PyMuPDF-red)
![LLM](https://img.shields.io/badge/LLM-Google%20Gemini-8E75B2?logo=googlegemini&logoColor=white)
![Search](https://img.shields.io/badge/search-NumPy%20%2B%20BM25-013243?logo=numpy&logoColor=white)
![Tests](https://img.shields.io/badge/unit%20tests-20%20passing-brightgreen)
![Evaluation](https://img.shields.io/badge/evaluation-28%2F28%20%C2%B7%2012%2F12-brightgreen)
![Docker](https://img.shields.io/badge/Docker-ready-2496ED?logo=docker&logoColor=white)

[Overview](#overview) •
[API](#api) •
[Architecture](#architecture) •
[Quick start](#quick-start) •
[Design choices](#design-choices) •
[Evaluation](#evaluation) •
[Limitations](#limitations) •
[Documentation](#documentation)

</div>

---

<a id="overview"></a>
## 📌 Overview

A **Python + FastAPI** chatbot that answers questions from **one source only**: the 48-page
textbook *Machine Learning Essentials* (9 chapters + appendix, 15 tables, 18 figures).
It was built for the NidusLab AI/ML internship task. Every answer:

- 📍 **cites its sources**: section, PDF page, and table or figure label, taken from the index and never made up by the model;
- 📊 **reads tables and figures**: tables stay whole as Markdown, and figures are searchable through checked text descriptions;
- 🧮 **does the maths in Python** with the book's own formulas and shows the working;
- 🚫 **says "I don't know"** when the book has no answer, and **corrects false premises** instead of agreeing with them.

Real answers from the evaluation run:

| Challenge | Question | Bot's answer (short) | Source returned |
|---|---|---|---|
| 📊 **Tables** | Which algorithms are slow to scale to big data? | k-nearest neighbours and kernel SVM | Table A.1.1, p.47 |
| 🖼️ **Figures** | Loan tree: income above 40k, debt ratio 0.5. Approve? | **Rejected**: income > 40k → debt ratio 0.5 > 0.45 → Reject | Figure 7.1.1, p.33 |
| 🧮 **Calculations** | House-price model: 70 m², 5 years old. Price? | 40 + 2.1 × 70 − 1.5 × 5 = **179.5** thousand dollars (calculated in Python) | §3.2, p.16 |
| 🔁 **Worked example, new numbers** | Medical test, but 10% of people have the disease? | 950 of 1,400 positives are true ≈ **68%** | §2.2, p.11 |
| ⚠️ **False premise** | Lasso handles correlated features well, so it's best, right? | No: lasso keeps one and drops the others; ridge handles them well | Table 3.5.1, p.18 |
| 🚫 **Not in the book** | What default learning rate does XGBoost use? | *I don't know. The book does not cover this.* | none |

<p align="center">
  <img src="docs/images/figure_7_1_1_loan_tree.png" alt="Figure 7.1.1: loan decision tree from the book" width="640">
  <br>
  <em>Figure 7.1.1, rendered from the PDF by <code>scripts/describe_figures.py</code>. The chatbot answers the loan question by walking this tree through its saved text description.</em>
</p>

## ✨ Highlights

| | Feature | How |
|---|---|---|
| 📄 | **Book-only answers** | The model sees only retrieved excerpts and must set `answerable: false` if the answer is not there |
| 📊 | **Tables read row by row** | All 15 tables are cleaned and stored as Markdown, one table per chunk |
| 🖼️ | **Figures understood** | All 18 figures have saved text descriptions (axes, values, decision-tree rules) |
| 🧮 | **Exact maths** | The LLM writes an expression; Python calculates it with a safe `ast` evaluator |
| 🔎 | **Hybrid search** | Gemini embeddings + BM25 keywords, merged with Reciprocal Rank Fusion |
| 📌 | **Trustworthy citations** | Section, page and table/figure label come from our own metadata, never from the LLM |
| 🌐 | **API + web page** | `POST /ask`, Swagger docs at `/docs`, and a small chat page at `/` |

<a id="api"></a>
## 💬 API

```http
POST /ask
Content-Type: application/json

{"question": "Loan tree: income above 40k, debt ratio 0.5. Approve?"}
```

```json
{
  "answer": "According to Figure 7.1.1, the loan is rejected: since the income is above 40k, the tree checks if the debt ratio is above 0.45, and a debt ratio of 0.5 leads to rejection.",
  "sources": [{"section": "7.1 Decision Trees", "page": 33, "type": "figure", "label": "Figure 7.1.1"}]
}
```

A calculation answer also shows its working:

```text
Q: House-price model: 70 m², 5 years old. Price?
A: The predicted price of the house is 179.5 thousand dollars, calculated as
   40 + 2.1 * 70 - 1.5 * 5 according to the fitted model in Section 3.2.

   Working (calculated in Python):
     40 + 2.1 * 70 - 1.5 * 5 = 179.5
```

| Endpoint | Purpose |
|---|---|
| `POST /ask` | Ask a question → `answer` + `sources` |
| `GET /health` | Is the index loaded and the API key set? |
| `GET /docs` | Interactive Swagger docs |
| `GET /` | Chat web page |

<a id="architecture"></a>
## 🏗️ Architecture

```mermaid
flowchart LR
    subgraph Build["Build once: python -m scripts.build_index"]
        PDF[PDF] --> EX["extract.py<br/>text · tables · formulas"]
        FD["figure_descriptions.json<br/>(18 figures)"] --> CH
        EX --> CH["chunker.py<br/>150 chunks"]
        CH --> EMB["Gemini embeddings"]
        EMB --> IDX[("index/<br/>chunks.json<br/>vectors.npy")]
    end

    subgraph Ask["Every question: POST /ask"]
        Q[Question] --> S["Hybrid search<br/>vectors + BM25 → RRF<br/>top 6 chunks"]
        IDX --> S
        S --> L["Gemini LLM<br/>JSON answer"]
        L --> C["calculator.py<br/>safe maths"]
        C --> A["Answer + sources"]
        L -- "not in excerpts" --> R["I don't know<br/>sources: []"]
    end
```

More detail: [ARCHITECTURE.md](ARCHITECTURE.md).

<a id="quick-start"></a>
## 🚀 Quick start

**Needs:** Python 3.10+ and a free Gemini API key from <https://aistudio.google.com/apikey>.

### Windows (PowerShell)

```powershell
python -m venv venv
venv\Scripts\activate
python -m pip install -r requirements.txt

copy .env.example .env          # then open .env and set GEMINI_API_KEY=...

python -m scripts.build_index   # PDF -> chunks -> embeddings (about 1 minute)
python -m uvicorn app.main:app --reload
```

> **Windows tip:** use `python -m ...` for every command (`python -m pip`, `python -m uvicorn`,
> `python -m pytest`). If Smart App Control blocks `pip.exe` or `uvicorn.exe`, this way still
> works. The project does not use FAISS, because Smart App Control blocks its DLL; vector
> search is plain numpy instead.

### macOS / Linux

```bash
python3 -m venv venv && source venv/bin/activate
python -m pip install -r requirements.txt
cp .env.example .env            # then set GEMINI_API_KEY=...
python -m scripts.build_index
python -m uvicorn app.main:app --reload
```

### Then open

| URL | What |
|---|---|
| <http://127.0.0.1:8000/> | Chat web page |
| <http://127.0.0.1:8000/docs> | Interactive API docs (Swagger) |
| <http://127.0.0.1:8000/health> | Is the index loaded and the key set? |

### Docker (optional)

```bash
docker build -t ml-chatbot .
docker run -p 8000:8000 --env-file .env ml-chatbot
```

### Useful commands

| Command | Purpose |
|---|---|
| `python -m pytest -q` | 20 unit tests (no API key needed) |
| `python -m scripts.run_tests` | Run the 28 evaluation questions → `tests/results.json` |
| `python -m scripts.run_tests --extra` | Run 12 harder extra questions → `tests/extra_results.json` |
| `python -m scripts.run_tests 3 7` | Re-run only some questions |
| `python -m scripts.build_index --dump` | Print all chunks, no API call |

## ⚙️ Configuration (`.env`)

| Variable | Default | Notes |
|---|---|---|
| `GEMINI_API_KEY` | – | Required |
| `LLM_MODEL` | `gemini-3.5-flash-lite` | Fast, enough free-tier quota |
| `LLM_FALLBACK_MODEL` | `gemini-3.1-flash-lite` | Used on 404 / 429 / 503 |
| `EMBED_MODEL` | `gemini-embedding-001` | 768 dimensions |
| `PDF_PATH` | `data/Machine_Learning_Essentials.pdf` | |
| `TOP_K` | `6` | Chunks given to the LLM |

<a id="design-choices"></a>
## 🧠 Design choices

<details open>
<summary><b>📊 Tables: clean them, keep each table whole</b></summary>

PyMuPDF's `find_tables()` finds all 15 tables, but the raw output is messy: a wrapped cell
becomes an extra row, and some headers split into extra columns (`"Scales" | "to"`).
`clean_table()` in `app/extract.py` merges these back, then each table is stored as a
**Markdown table with its caption, as one chunk**, so rows and columns are never separated.

```
| Algorithm | Interpretability | Needs scaling | Scales to big data | Best suited for |
| k-nearest neighbours | medium | yes | slow | small, low-dimensional data |
| Kernel SVM | low | yes | slow | medium-sized, high-dimensional data |
```
</details>

<details open>
<summary><b>🖼️ Figures: describe once, search as text</b></summary>

The figures are vector drawings, so there is no image file and the labels inside them
("Approve", axis values) are scattered on the page.

1. `scripts/describe_figures.py` finds each `Figure X.Y.Z.` caption, crops the area above it
   and renders it to PNG (`data/figures/`).
2. A vision model describes each PNG: chart type, axes, every number and label, and every
   decision-tree split as an IF/THEN rule. The descriptions were checked by hand.
3. They are saved in `data/figure_descriptions.json`, so the app needs **no vision model at
   run time**. Each figure chunk = caption + description.
</details>

<details>
<summary><b>🧮 Maths: the LLM never does arithmetic</b></summary>

The LLM finds the formula in the book, substitutes the user's numbers and returns a Python
expression such as `40 + 2.1*70 - 1.5*5`. `app/calculator.py` parses it with `ast`
(only numbers, `+ - * / **`, `exp`, `log`, `sqrt`, never `eval`) and the result plus the
working is added to the answer. Multi-step calculations can reuse earlier results.
</details>

<details>
<summary><b>🙅 Refusals and false premises</b></summary>

- The prompt allows only facts from the excerpts. If the answer is not there, the model sets
  `answerable: false` and the API returns a fixed "I don't know" sentence with `sources: []`.
- A false premise ("lasso handles correlated features well, right?") is corrected with what
  the book really says.
- A worked example with new numbers (the medical test at 10 % instead of 1 %) counts as
  answerable: the model redoes the book's steps.
- The model writes its evidence and reasoning before the answer, and never starts with a bare
  "Yes"/"No" (the small model mixed these up in testing, see the test report).
</details>

<details>
<summary><b>✂️ Chunking</b></summary>

- A table, a figure or a worked example is always **one whole chunk**.
- Text: paragraphs of the same section grouped up to about 1,200 characters
  (about 250-300 tokens). A new section starts a new chunk, and cuts happen only between paragraphs.
- A formula stays with the paragraphs before and after it.

The book is written as short, self-contained definitions, so small chunks give precise
page and section citations, and 6 of them fit easily in the prompt.
</details>

<details>
<summary><b>🔎 Search</b></summary>

Vector search (meaning) and BM25 (exact words like "ridge", "k-NN") are merged with
Reciprocal Rank Fusion. If a question names a table or figure ("Table 3.5.1"), that chunk is
always included. With 150 chunks a numpy dot product is instant, so no vector database is needed.
</details>

<details>
<summary><b>🛡️ Error handling</b></summary>

| Problem | Response |
|---|---|
| Empty, blank, missing or > 1000-character question | `422` with a message |
| Index not built / PDF unreadable | `503` "Chatbot is not ready: ..." |
| Gemini error (bad key, quota, network) | `502`; temporary errors are retried, waiting as long as the API asks |
| Main model overloaded, retired or out of quota | automatic switch to the fallback model |
| Invalid JSON from the model | one automatic retry |
| Invalid calculation | answer still returned with "(Could not calculate: ...)" |
</details>

<a id="evaluation"></a>
## 📈 Evaluation

Every answer was checked by hand against the expected answer and the expected page/label.
Full details, every answer and the mistakes found: **[TEST_REPORT.md](TEST_REPORT.md)**.

| Category | Main set | Extra (harder) set |
|---|:---:|:---:|
| Text | 5 / 5 | 1 / 1 |
| Tables | 6 / 6 | 2 / 2 |
| Figures | 6 / 6 | 3 / 3 |
| Calculations | 6 / 6 | 5 / 5 |
| Not in the book | 5 / 5 | 1 / 1 |
| **Total** | **28 / 28** | **12 / 12** |

These are the scores after fixing what testing found. Earlier runs had real mistakes, such as
a wrong "Yes", a wrong "I don't know", and broken calculation placeholders. The report explains
each one and why it happened (prompt, LLM or code).

<a id="limitations"></a>
## ⚠️ Limitations

- **Figure answers depend on the saved descriptions.** A detail that is not in a description
  cannot be answered, and values read from plots are approximate.
- **Formulas lose their layout in extraction** (`sigmoid(z) = 1 1 + e−z`). The tests passed,
  but partly because the LLM already knows these formulas.
- **Extraction rules are tuned to this book** (heading font size, caption format, skipped
  contents pages). Another PDF would need changes.
- **Free-tier limits.** Few requests per minute; the stronger `gemini-3.5-flash` allows only
  about 20 requests per day, so the lighter model is the default.
- **Answers vary slightly between runs**, even at temperature 0.
- Only the top 6 chunks are used, so a question that needs many parts of the book may get a
  partial answer.

## 📁 Project structure

```text
├── app/
│   ├── main.py          FastAPI app: /ask, /health, / (web page)
│   ├── rag.py           question → answer pipeline and prompt
│   ├── index.py         embeddings (numpy) + BM25 hybrid search
│   ├── extract.py       PDF → text, tables, formulas, worked examples
│   ├── chunker.py       elements → chunks
│   ├── llm.py           Gemini wrapper: embeddings, JSON answers, retries, fallback
│   ├── calculator.py    safe arithmetic
│   └── config.py        settings from .env
├── scripts/
│   ├── build_index.py       build the index (--dump to inspect chunks)
│   ├── describe_figures.py  render and describe figures
│   └── run_tests.py         run the evaluation questions
├── data/
│   ├── Machine_Learning_Essentials.pdf
│   ├── figure_descriptions.json
│   └── figures/             rendered figure PNGs (not in git, made by describe_figures.py)
├── docs/images/         images used in this README
├── tests/               unit tests, evaluation questions and results
├── static/index.html    chat page
├── ARCHITECTURE.md · TEST_REPORT.md · AI_USAGE.md
└── Dockerfile · requirements.txt · .env.example
```

<a id="documentation"></a>
## 📑 Documentation

| Document | Contents |
|---|---|
| [ARCHITECTURE.md](ARCHITECTURE.md) | How the PDF becomes chunks and how a question becomes an answer, with a code map |
| [TEST_REPORT.md](TEST_REPORT.md) | All 40 evaluation questions, the scores, and the real mistakes found and fixed |
| [AI_USAGE.md](AI_USAGE.md) | Which AI tools were used, for what, and what was checked by hand |

---

<div align="center">

Built with Python · FastAPI · PyMuPDF · FAISS · Google Gemini

### 👩‍💻 Author

**Asma Akther**
Computer Science & Engineering student, AIUB

[![GitHub](https://img.shields.io/badge/GitHub-asmaakther5058-181717?logo=github)](https://github.com/asmaakther5058)

</div>
