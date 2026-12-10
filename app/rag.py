"""Question -> answer pipeline.

1. Search: find the best chunks for the question.
2. Ask the LLM with ONLY those chunks. The LLM must reply in JSON:
     {"answerable": true/false,
      "answer": "... text, may contain [[c1]] where a calculated number goes ...",
      "calculations": [{"id": "c1", "expression": "40 + 2.1*70 - 1.5*5"}],
      "used_chunks": ["C3", "C7"]}
3. Python calculates every expression (the LLM never does arithmetic).
4. Sources are built from the chunks the LLM said it used, so section/page/label
   always come from our own data, never from the LLM's memory.
"""
import logging
import re

from app import calculator, llm
from app.index import Retriever

log = logging.getLogger(__name__)

NOT_IN_BOOK = "I don't know. The book \"Machine Learning Essentials\" does not cover this."

SYSTEM_PROMPT = """You answer questions about ONE book, "Machine Learning Essentials".
You get numbered excerpts (C1, C2, ...) from the book. They are your ONLY source.

Rules:
1. Use only facts written in the excerpts. Never use your own general knowledge,
   even if you are sure it is true. If the excerpts do not contain the answer,
   set "answerable" to false.
2. If the question assumes something false, say clearly what the book really says
   (this IS answerable, because the book answers it).
3. Tables are given as Markdown. Read the correct row and column carefully.
4. Figures are given as text descriptions. Follow them exactly (for a decision
   tree, walk the splits one by one and say which branch you take and why).
5. CALCULATIONS: never do arithmetic yourself. Use the formula or model from the
   excerpts, put the user's numbers in it, and write it as a plain Python
   expression in "calculations" (numbers and + - * / ** ( ) exp log sqrt only).
   In "answer", write [[c1]], [[c2]] ... where each result should appear, and show
   the formula with the numbers substituted. For a multi-step calculation you may
   use the result of an earlier step by writing its id, e.g. "1 / (1 + exp(-c1))".
   Every [[id]] MUST have a matching entry in "calculations". Never use [[...]] for
   words (Approve, Reject) or for numbers copied straight from the book: write those
   directly in the text.
   Mention units exactly as the book defines them (e.g. price in $1000s).
6. WORKED EXAMPLES: if the question repeats a worked example or exercise from the
   excerpts but with different numbers, it IS answerable: redo the same steps as the
   worked example with the new numbers (using "calculations" for the arithmetic).
7. THINK FIRST: before "answer", fill "evidence" with the exact sentence(s) you rely
   on, and "reasoning" with 1-3 short steps. For a yes/no question, do NOT start the
   answer with "Yes" or "No" (small models mix them up). Instead start with a full
   sentence that states the fact about the thing asked, e.g. "Dropout is not used when
   the network makes predictions; ..." or "The loan is rejected: ...".
8. Keep the answer short and clear (2-6 sentences). Name the table or figure you used.
   Never write the excerpt ids (C1, C2 ...) in "answer"; the user cannot see them.
9. "used_chunks" = ids of the excerpts you actually used for the answer.

Reply with JSON only:
{"evidence": "...", "reasoning": "...", "answerable": true, "answer": "...", "calculations": [{"id": "c1", "expression": "..."}], "used_chunks": ["C1"]}"""


def _format_context(chunks: list[dict]) -> str:
    parts = []
    for i, c in enumerate(chunks, start=1):
        label = f" | {c['label']}" if c["label"] else ""
        parts.append(f"[C{i}] (section {c['section']} | page {c['page']} | {c['type']}{label})\n{c['text']}")
    return "\n\n".join(parts)


def _run_calculations(answer: str, calculations: list[dict]) -> tuple[str, list[str]]:
    """Compute each expression in Python, put results into the answer text,
    and return the working lines to show the user."""
    results: dict[str, float] = {}
    working = []
    for calc in calculations or []:
        cid = str(calc.get("id", "")).strip()
        expr = str(calc.get("expression", "")).strip()
        if not cid or not expr:
            continue
        # allow using earlier results, e.g. "1 / (1 + exp(-c1))"
        expr_filled = expr
        for prev_id, prev_val in results.items():
            expr_filled = re.sub(rf"\b{re.escape(prev_id)}\b", repr(prev_val), expr_filled)
        value = calculator.calculate(expr_filled)
        results[cid] = value
        if not re.fullmatch(r"[\d.\s]+", expr):    # skip "0.70 = 0.7": nothing was calculated
            shown = expr
            for prev_id, prev_val in results.items():
                if prev_id != cid:
                    shown = re.sub(rf"\b{re.escape(prev_id)}\b", calculator.format_number(prev_val).replace(",", ""), shown)
            working.append(f"{shown} = {calculator.format_number(value)}")

    def fill(match):
        inside = match.group(1).strip()
        if inside in results:
            return calculator.format_number(results[inside])
        try:   # the LLM sometimes puts the expression itself inside: [[5 / 7 * 100]]
            return calculator.format_number(calculator.calculate(inside))
        except calculator.CalculationError:
            return match.group(0)   # unknown placeholder: ask() will retry once

    answer = re.sub(r"\[\[(.+?)\]\]", fill, answer)
    # the LLM sometimes writes a bare id ("345 - c1 = 59"): show the number instead
    for cid, val in results.items():
        answer = re.sub(rf"\b{re.escape(cid)}\b", calculator.format_number(val), answer)
    return answer, working


def _to_sources(chunks: list[dict], used_ids: list[str]) -> list[dict]:
    sources, seen = [], set()
    for cid in used_ids or []:
        m = re.fullmatch(r"C?(\d+)", str(cid).strip(), flags=re.I)
        if not m or not 1 <= int(m.group(1)) <= len(chunks):
            continue  # ignore ids the LLM invented
        c = chunks[int(m.group(1)) - 1]
        key = (c["section"], c["page"], c["type"], c["label"])
        if key not in seen:
            seen.add(key)
            sources.append({"section": c["section"], "page": c["page"],
                            "type": c["type"], "label": c["label"]})
    return sources


class ChatBot:
    def __init__(self):
        self.retriever = Retriever()

    def ask(self, question: str) -> dict:
        chunks = self.retriever.search(question)
        if not chunks:
            return {"answer": NOT_IN_BOOK, "sources": []}

        user_prompt = f"Book excerpts:\n\n{_format_context(chunks)}\n\nQuestion: {question}"
        for attempt in range(2):
            reply = llm.generate_json(SYSTEM_PROMPT, user_prompt)   # may raise LLMError
            if not reply.get("answerable", False):
                return {"answer": NOT_IN_BOOK, "sources": []}
            answer = str(reply.get("answer", "")).strip()
            try:
                answer, working = _run_calculations(answer, reply.get("calculations", []))
            except calculator.CalculationError as exc:
                log.warning("Calculation failed: %s", exc)
                working = [f"(Could not calculate: {exc})"]
            answer = re.sub(r"\s*\(C\d+(?:,\s*C\d+)*\)|\s+in C\d+\b", "", answer)   # "(C1)", "in C1"
            if "[[" not in answer:
                break
            # A placeholder like [[c1]] has no calculation behind it: ask once more.
            log.warning("Unfilled placeholder in answer, retrying: %s", answer)
            user_prompt += ("\n\nYour previous answer contained a [[...]] placeholder with no "
                            "matching calculation. Write words and copied numbers directly.")
        if working:
            answer += "\n\nWorking (calculated in Python):\n" + "\n".join(f"  {w}" for w in working)

        sources = _to_sources(chunks, reply.get("used_chunks", []))
        if not sources:  # LLM forgot to say which chunk: fall back to the top result
            c = chunks[0]
            sources = [{"section": c["section"], "page": c["page"], "type": c["type"], "label": c["label"]}]
        return {"answer": answer, "sources": sources}
