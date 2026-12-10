"""Small wrapper around the Gemini API (free tier): one function for embeddings,
one function for a JSON answer. Everything else in the project only calls these two,
so switching to another provider means changing only this file."""
import json
import re
import time

import numpy as np

from app import config


class LLMError(RuntimeError):
    """Raised when the LLM / embedding API cannot be used (no key, network, quota...)."""


_client = None
last_model_used = None   # which model answered the last question (shown in test results)


def _get_client():
    global _client
    if _client is None:
        if not config.GEMINI_API_KEY:
            raise LLMError("GEMINI_API_KEY is not set. Copy .env.example to .env and add your key.")
        from google import genai
        _client = genai.Client(api_key=config.GEMINI_API_KEY)
    return _client


def _wait_seconds(exc, attempt: int) -> float:
    """How long to wait before trying again. On a 429 (free-tier quota) Gemini says
    "Please retry in 51.9s", so we wait that long instead of a fixed 2s / 8s."""
    m = re.search(r"retry in ([\d.]+)s", str(exc))
    if m:
        return min(float(m.group(1)) + 1, 90)
    return 2 * (attempt + 1) ** 2   # 2s, 8s, 18s ...


def _retry(func, attempts=5):
    """Call func(); on a temporary error (rate limit, network) wait and try again."""
    for i in range(attempts):
        try:
            return func()
        except LLMError:
            raise
        except Exception as exc:
            code = getattr(exc, "code", None)
            permanent = isinstance(code, int) and 400 <= code < 500 and code != 429
            if permanent or i == attempts - 1:   # bad key / bad request: retrying won't help
                raise LLMError(f"LLM API error: {exc}") from exc
            time.sleep(_wait_seconds(exc, i))


def embed(texts: list[str], is_query: bool = False) -> np.ndarray:
    """Turn texts into normalised vectors (so inner product = cosine similarity)."""
    from google.genai import types
    client = _get_client()
    task = "RETRIEVAL_QUERY" if is_query else "RETRIEVAL_DOCUMENT"
    vectors = []
    for start in range(0, len(texts), 50):          # the API takes up to 100 per call
        batch = texts[start:start + 50]
        result = _retry(lambda: client.models.embed_content(
            model=config.EMBED_MODEL,
            contents=batch,
            config=types.EmbedContentConfig(task_type=task,
                                            output_dimensionality=config.EMBED_DIM),
        ))
        vectors.extend(e.values for e in result.embeddings)
    arr = np.array(vectors, dtype="float32")
    arr /= np.linalg.norm(arr, axis=1, keepdims=True) + 1e-10
    return arr


def generate_json(system_prompt: str, user_prompt: str) -> dict:
    """Ask the LLM and get back a parsed JSON object.
    If the main model is overloaded (503), no longer available (404) or out of quota (429),
    use the fallback model."""
    from google.genai import types
    client = _get_client()

    def call(model):
        global last_model_used
        last_model_used = model
        return client.models.generate_content(
            model=model,
            contents=user_prompt,
            config=types.GenerateContentConfig(
                system_instruction=system_prompt,
                temperature=0,
                response_mime_type="application/json",
            ),
        )

    def ask_once():
        try:
            response = _retry(lambda: call(config.LLM_MODEL), attempts=2)
        except LLMError as exc:
            if not any(code in str(exc) for code in ("503", "404", "429")) \
                    or config.LLM_FALLBACK_MODEL in ("", config.LLM_MODEL):
                raise
            response = _retry(lambda: call(config.LLM_FALLBACK_MODEL))
        return (response.text or "").strip()

    text = ask_once()
    for attempt in range(2):
        try:
            return json.loads(text)
        except json.JSONDecodeError as exc:
            if attempt == 1:
                raise LLMError(f"LLM did not return valid JSON: {text[:200]}") from exc
            text = ask_once()   # broken JSON is rare and random: one more try usually works


def describe_image(png_bytes: bytes, prompt: str) -> str:
    """Used only by scripts/describe_figures.py to describe a figure image."""
    from google.genai import types
    client = _get_client()
    response = _retry(lambda: client.models.generate_content(
        model=config.LLM_MODEL,
        contents=[types.Part.from_bytes(data=png_bytes, mime_type="image/png"), prompt],
        config=types.GenerateContentConfig(temperature=0),
    ))
    return (response.text or "").strip()
