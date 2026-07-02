"""Shared pytest fixtures and helpers for the Stock Studio test suite.

The whole suite is written to run on the *light* dependency path
(``requests``, ``Pillow``, ``python-dotenv``, ``pytest``) with no live API
keys, no network access and no heavyweight ML dependencies (``torch`` /
RealESRGAN / ``paramiko``). Anything that would touch the network or a real
key is stubbed here or in the individual tests.
"""

import io
import os
import sys

import pytest
from PIL import Image

# Make the project root importable regardless of where pytest is invoked from.
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)


@pytest.fixture(autouse=True)
def _clean_pipeline_env(monkeypatch):
    """Give every test a clean, deterministic environment.

    Clears the env vars the pipeline reads so a developer's real ``.env`` or
    exported secrets can never leak into (or break) a test run.
    """
    for var in (
        "RAPIDAPI_KEY",
        "RAPIDAPI_HOST",
        "NOTIFY_WEBHOOK_URL",
        "ADOBE_SFTP_USER",
        "ADOBE_SFTP_PASSWORD",
        "ADOBE_SFTP_HOST",
        "ADOBE_SFTP_PORT",
        "PROMPT_BACKEND",
        "OPENAI_API_KEY",
        "MODEL_SCALE",
    ):
        monkeypatch.delenv(var, raising=False)
    yield


@pytest.fixture(autouse=True)
def _isolated_cwd(tmp_path, monkeypatch):
    """Run each test in its own temp working directory.

    Several modules write into ``output/``, ``bk/`` and ``results/`` relative
    to the current directory; isolating the cwd keeps the real repo clean and
    lets tests assert on freshly-created files.
    """
    monkeypatch.chdir(tmp_path)
    return tmp_path


def make_grid_png_bytes(size=(64, 64), color=(10, 120, 200)):
    """Return PNG bytes for a simple solid image, for use as a fake download."""
    img = Image.new("RGB", size, color)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


class FakeResponse:
    """Minimal stand-in for a ``requests.Response`` object."""

    def __init__(self, *, status_code=200, json_data=None, content=b""):
        self.status_code = status_code
        self._json = json_data
        self.content = content
        self.text = ""

    def json(self):
        if self._json is None:
            raise ValueError("No JSON payload")
        return self._json
