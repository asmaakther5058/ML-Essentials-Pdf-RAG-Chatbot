"""Fast tests that need no API key: calculator, calculation filling, sources, API errors.
Run with:  pytest -q
"""
import pytest
from fastapi.testclient import TestClient

from app import calculator, llm, main, rag


# ---------- calculator ----------
def test_house_price_formula():
    # Mr. X's question: 40 + 2.1 x 70 - 1.5 x 5 = 179.5 (thousand dollars)
    assert calculator.calculate("40 + 2.1 * 70 - 1.5 * 5") == pytest.approx(179.5)


def test_unicode_operators():
    assert calculator.calculate("40 + 2.1 × 70 − 1.5 × 5") == pytest.approx(179.5)


def test_sigmoid():
    assert calculator.calculate("1 / (1 + exp(-0))") == pytest.approx(0.5)


@pytest.mark.parametrize("bad", ["__import__('os')", "open('x')", "2 +", "1/0", "a * 2"])
def test_unsafe_or_broken_expressions_are_rejected(bad):
    with pytest.raises(calculator.CalculationError):
        calculator.calculate(bad)


def test_placeholders_are_filled_and_chained():
    answer, working = rag._run_calculations(
        "z = [[c1]], p = [[c2]]",
        [{"id": "c1", "expression": "2 * 0.5 - 1"}, {"id": "c2", "expression": "1 / (1 + exp(-c1))"}])
    assert answer == "z = 0, p = 0.5"
    assert len(working) == 2


def test_bare_ids_and_plain_numbers():
    # found in the real test run (question 32 and 33)
    answer, working = rag._run_calculations(
        "prediction [[c1]], residual 345 - c1 = [[c2]], error [[c3]]",
        [{"id": "c1", "expression": "40 + 2.1 * 120 - 1.5 * 4"},
         {"id": "c2", "expression": "345 - c1"},
         {"id": "c3", "expression": "0.70"}])
    assert answer == "prediction 286, residual 345 - 286 = 59, error 0.7"
    assert working == ["40 + 2.1 * 120 - 1.5 * 4 = 286", "345 - 286 = 59"]


def test_expression_inside_placeholder_is_calculated():
    answer, _ = rag._run_calculations("confidence [[5 / 7 * 100]]%", [])
    assert answer == "confidence 71.43%"


def test_retry_waits_as_long_as_the_api_asks():
    from app import llm
    assert llm._wait_seconds(Exception("429 ... Please retry in 51.9s."), 0) == 52.9
    assert llm._wait_seconds(Exception("network down"), 1) == 8


# ---------- sources ----------
CHUNKS = [
    {"section": "3.5 Regularisation", "page": 18, "type": "table", "label": "Table 3.5.1", "text": "..."},
    {"section": "7.1 Decision Trees", "page": 33, "type": "figure", "label": "Figure 7.1.1", "text": "..."},
]


def test_sources_only_from_real_chunks():
    sources = rag._to_sources(CHUNKS, ["C2", "C9", "nonsense"])
    assert sources == [{"section": "7.1 Decision Trees", "page": 33, "type": "figure", "label": "Figure 7.1.1"}]


# ---------- API (LLM and search replaced with fakes) ----------
class FakeBot:
    def __init__(self, error=None):
        self.error = error

    def ask(self, question):
        if self.error:
            raise self.error
        return {"answer": "ok", "sources": [{"section": "1.1 Intro", "page": 3, "type": "text", "label": ""}]}


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setattr(main, "_bot", FakeBot())
    return TestClient(main.app)


def test_ask_ok(client):
    r = client.post("/ask", json={"question": "What is ML?"})
    assert r.status_code == 200
    assert r.json()["sources"][0]["page"] == 3


@pytest.mark.parametrize("body", [{"question": ""}, {"question": "   "}, {}, {"question": "x" * 1001}])
def test_bad_input_returns_422(client, body):
    assert client.post("/ask", json=body).status_code == 422


def test_llm_error_returns_502(monkeypatch):
    monkeypatch.setattr(main, "_bot", FakeBot(error=llm.LLMError("quota exceeded")))
    r = TestClient(main.app).post("/ask", json={"question": "hi"})
    assert r.status_code == 502


def test_missing_index_returns_503(monkeypatch):
    monkeypatch.setattr(main, "_bot", None)

    def broken():
        raise FileNotFoundError("Index not found")
    monkeypatch.setattr(main, "ChatBot", broken)
    r = TestClient(main.app).post("/ask", json={"question": "hi"})
    assert r.status_code == 503
