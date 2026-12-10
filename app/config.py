"""All settings in one place. Values come from environment variables (or a .env file)."""
import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

ROOT = Path(__file__).resolve().parent.parent

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
# gemini-3.5-flash-lite: fast and enough free-tier quota for testing and a demo.
# gemini-3.5-flash reasons better (see TEST_REPORT.md) but the free tier allows only
# about 20 requests per day, so it is not the default.
LLM_MODEL = os.getenv("LLM_MODEL", "gemini-3.5-flash-lite")
# Used when the main model is overloaded (503), retired (404) or out of quota (429).
LLM_FALLBACK_MODEL = os.getenv("LLM_FALLBACK_MODEL", "gemini-3.1-flash-lite")
EMBED_MODEL = os.getenv("EMBED_MODEL", "gemini-embedding-001")
EMBED_DIM = 768

PDF_PATH = ROOT / os.getenv("PDF_PATH", "data/Machine_Learning_Essentials.pdf")
FIGURE_DESCRIPTIONS = ROOT / "data" / "figure_descriptions.json"
INDEX_DIR = ROOT / "index"          # built files: chunks.json + faiss.index

TOP_K = int(os.getenv("TOP_K", "6"))

# Chunking: about 1,200 characters (roughly 250-300 tokens).
# Tables, figures, formulas and worked examples are never cut, even if longer.
CHUNK_CHARS = 1200
