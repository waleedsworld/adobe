"""Unit tests for the Adobe Stock uploader (``upload.py``).

These require ``paramiko``, which is only installed on the *full* dependency
path. On the light path the whole module is skipped cleanly.
"""

import importlib

import pytest

pytest.importorskip("paramiko")

import upload  # noqa: E402


def test_cache_roundtrip(tmp_path):
    path = str(tmp_path / "cache.pkl")
    # Missing cache file -> empty set.
    assert upload._load_cache(path) == set()

    upload._save_cache(path, {"a.png", "b.png"})
    assert upload._load_cache(path) == {"a.png", "b.png"}


def test_upload_requires_credentials(monkeypatch):
    config = importlib.import_module("config")
    importlib.reload(config)
    importlib.reload(upload)
    # No ADOBE_SFTP_USER / PASSWORD in env (cleared by the autouse fixture).
    with pytest.raises(RuntimeError) as exc:
        upload.upload_results()
    assert "ADOBE_SFTP" in str(exc.value)
