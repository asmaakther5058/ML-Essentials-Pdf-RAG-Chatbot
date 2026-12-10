# How I used AI

## Tools I used

| Tool | What I used it for |
|---|---|
| Claude (Anthropic, Claude Code) | Explaining the task to me in Bangla, designing the pipeline, writing most of the code, writing the figure descriptions, drafting the docs and the test questions |
| Google Gemini API (free tier) | Inside the project: embeddings (`gemini-embedding-001`) and answering (`gemini-3.5-flash-lite`, fallback `gemini-3.1-flash-lite`) |
| VS Code | Running the project on my Windows laptop and editing files |

## Which parts the AI mostly wrote

Honestly, Claude wrote most of the first version:

- `app/extract.py` (PDF reading, table cleaning, figure areas), `app/chunker.py`,
  `app/index.py` (vector + BM25 hybrid search), `app/rag.py` (prompt and JSON answer
  format), `app/calculator.py`, `app/main.py`, the scripts and the unit tests.
- `data/figure_descriptions.json`: Claude looked at each rendered figure PNG
  (`python -m scripts.describe_figures --render`) and wrote the descriptions. They
  were checked against the book page by page.
- First drafts of README.md, ARCHITECTURE.md and TEST_REPORT.md, and the list of test questions.

## Which parts I wrote or changed myself

- I read the task, gave the reference book to Claude and guided the work step by step in Bangla.
- I set up the project on my own Windows laptop (Python 3.11, VS Code) and ran the index build and the API myself.
- I found that my laptop blocked `pip.exe`, `uvicorn.exe` and the FAISS library (Windows Smart App Control). I reported the errors, and we switched to `python -m ...` commands and a NumPy search instead of FAISS.
- After the first test run (27/28), I asked to fix the wrong answer on question #3 (dropout) instead of accepting it. After the prompt change the score became 28/28.
- I tested Mr. X's four questions in the browser and checked the answers against the book pages.
- I asked for the README to be rewritten in a more professional style and reviewed it.

## One AI idea I did not accept, and why

After the first test run, the AI kept the dropout mistake (#3) as a known limitation, because the bigger Gemini model that answered it correctly only allows 20 calls a day on the free plan. I did not accept leaving it wrong. I asked for a fix, and a prompt change (do not start with "Yes/No", read the book sentence first, then answer in a full sentence) fixed it with the small model.

## One mistake the AI made, and how I found it

**FAISS did not run on my laptop.** The AI chose FAISS for vector search, and it worked in the cloud tests. When I ran the project on my own Windows laptop, it crashed with "DLL load failed ... An Application Control policy has blocked this file". I found it by running `python -m scripts.build_index` myself. Because the book is small (about 100 chunks), we replaced FAISS with a simple NumPy cosine search, and the search results stayed the same.

Other real mistakes the AI made while building the project:

- **Figure 3.3.1 detected twice.** The first caption pattern `Figure X.Y.Z` also matched the
  sentence "Figure 3.3.1 illustrates both failures..." in the normal text, so the figure was
  rendered twice. Found by looking at the list printed by `describe_figures --render`
  (19 figures instead of 18). Fixed by requiring a full stop after the number (`Figure 3.3.1.`).
- **Figures under the wrong section.** LaTeX printed Figure 3.4.1 at the top of page 18,
  after the heading "3.5 Regularisation", so the chunk said section 3.5. Found by reading
  the `--dump` output. Fixed by taking the section from the figure/table number.
- **Worked examples swallowed the next paragraphs.** The first chunker kept a worked
  example "open" until the next heading, so definitions after it were glued into the
  example chunk. Found in the `--dump` output; fixed by making the example exactly the
  title block plus its body block.

