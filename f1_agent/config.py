from pathlib import Path

from sqlglot import exp

ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT / "data"
DB_PATH = ROOT / "f1.duckdb"
DICT_PATH = ROOT / "f1_agent" / "data_dictionary.md"

GOOGLE_MODEL = "gemini-3.1-flash-lite"
FALLBACK_MODEL = "openai/gpt-oss-120b"
LLM_ATTEMPTS = 2
LLM_TIMEOUT_S = 15

MAX_ROWS = 1000
TIMEOUT_S = 10
FORBIDDEN = (
    exp.Insert,
    exp.Update,
    exp.Delete,
    exp.Drop,
    exp.Create,
    exp.Alter,
    exp.Command,
)

PREVIEW_ROWS = 20
