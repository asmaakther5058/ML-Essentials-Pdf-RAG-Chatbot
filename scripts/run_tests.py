"""Run every question in tests/test_questions.json through the chatbot and save the
answers to tests/results.json, so they can be checked by hand for TEST_REPORT.md.

    python -m scripts.run_tests            # all questions
    python -m scripts.run_tests 3 7        # only questions 3 and 7
    python -m scripts.run_tests --extra    # the 12 harder extra questions (ids 29-40)
"""
import json
import sys
import time

from app import config, llm
from app.rag import ChatBot

EXTRA = "--extra" in sys.argv
QUESTIONS = config.ROOT / "tests" / ("extra_questions.json" if EXTRA else "test_questions.json")
RESULTS = config.ROOT / "tests" / ("extra_results.json" if EXTRA else "results.json")


def main():
    questions = json.loads(QUESTIONS.read_text(encoding="utf-8"))
    only = {int(x) for x in sys.argv[1:] if x.isdigit()}
    old = {r["id"]: r for r in json.loads(RESULTS.read_text())} if RESULTS.exists() else {}
    bot = ChatBot()
    for q in questions:
        if only and q["id"] not in only:
            continue
        try:
            result = bot.ask(q["question"])
        except llm.LLMError as exc:
            result = {"answer": f"ERROR: {exc}", "sources": []}
        old[q["id"]] = {**q, "bot_answer": result["answer"], "bot_sources": result["sources"],
                      "model": llm.last_model_used}
        print(f"\n#{q['id']} [{q['category']}] ({llm.last_model_used}) {q['question']}\n-> {result['answer']}")
        print("   sources:", [s["label"] or f"{s['type']} p{s['page']}" for s in result["sources"]])
        print("   expected:", q["expected"])
        time.sleep(4)   # stay under the free-tier rate limit
    RESULTS.write_text(json.dumps([old[k] for k in sorted(old)], indent=1, ensure_ascii=False),
                       encoding="utf-8")
    print(f"\nSaved to {RESULTS}")


if __name__ == "__main__":
    main()
