from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent
REPO_ROOT = BACKEND_DIR.parent
RESEARCH_DIR = REPO_ROOT / "research"
FORECAST_DIR = REPO_ROOT / "forecasts"
REGISTRY_FILE = FORECAST_DIR / "registry.jsonl"
RESOLUTIONS_FILE = FORECAST_DIR / "resolutions.jsonl"
DATA_DIR = REPO_ROOT / "data"                     # gitignored working data
HTTP_CACHE_DIR = DATA_DIR / "http_cache"
PUBLIC_DATA_DIR = REPO_ROOT / "frontend" / "public" / "data"
