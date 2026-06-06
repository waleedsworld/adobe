"""Central configuration for the pipeline.

Every secret lives in an environment variable — nothing sensitive is ever
committed to the repo. Copy ``.env.example`` to ``.env`` and fill in your own
values, then load it (``pip install python-dotenv`` and it is picked up
automatically below, or just export the variables in your shell).
"""

import os

# Optional: transparently load a local .env file if python-dotenv is available.
try:  # pragma: no cover - convenience only
    from dotenv import load_dotenv

    load_dotenv()
except Exception:  # dotenv is optional
    pass


def _require(name: str) -> str:
    """Return an env var or raise a helpful error if it is missing."""
    value = os.getenv(name)
    if not value:
        raise RuntimeError(
            f"Missing required environment variable {name!r}. "
            f"See .env.example and set it before running."
        )
    return value


def _env_int(name: str, default: str) -> int:
    """Parse an integer env var, failing with a clear message (not a raw
    ``ValueError`` traceback) when someone sets it to something non-numeric."""
    raw = os.getenv(name, default)
    try:
        return int(str(raw).strip())
    except (TypeError, ValueError):
        raise RuntimeError(
            f"Environment variable {name!r} must be a whole number, "
            f"got {raw!r}. See .env.example."
        )


# --- Image generation (RapidAPI: Midjourney experience) --------------------
RAPIDAPI_KEY = os.getenv("RAPIDAPI_KEY", "")
RAPIDAPI_HOST = os.getenv(
    "RAPIDAPI_HOST", "midjourney-experience.p.rapidapi.com"
)

# --- Adobe Stock contributor SFTP ------------------------------------------
ADOBE_SFTP_HOST = os.getenv("ADOBE_SFTP_HOST", "sftp.contributor.adobestock.com")
ADOBE_SFTP_PORT = _env_int("ADOBE_SFTP_PORT", "22")
ADOBE_SFTP_USER = os.getenv("ADOBE_SFTP_USER", "")
ADOBE_SFTP_PASSWORD = os.getenv("ADOBE_SFTP_PASSWORD", "")

# --- Notifications ----------------------------------------------------------
NOTIFY_WEBHOOK_URL = os.getenv("NOTIFY_WEBHOOK_URL", "")

# --- Upscaling --------------------------------------------------------------
# One of "2", "4", "8". Higher = sharper but slower and heavier on memory.
MODEL_SCALE = os.getenv("MODEL_SCALE", "2").strip()
if MODEL_SCALE not in {"2", "4", "8"}:
    raise RuntimeError(
        f"MODEL_SCALE must be one of 2, 4 or 8, got {MODEL_SCALE!r}. "
        f"See .env.example."
    )


def rapidapi_headers(json_body: bool = False) -> dict:
    """Build the RapidAPI auth headers, failing loudly if the key is unset."""
    headers = {
        "X-RapidAPI-Key": _require("RAPIDAPI_KEY"),
        "X-RapidAPI-Host": RAPIDAPI_HOST,
    }
    if json_body:
        headers["content-type"] = "application/json"
    return headers
