"""Unit tests for configuration handling (``config.py``)."""

import importlib

import pytest


def _fresh_config(monkeypatch, **env):
    """Import a fresh copy of config with the given env vars set."""
    for key, value in env.items():
        monkeypatch.setenv(key, value)
    import config

    return importlib.reload(config)


def test_require_raises_when_missing(monkeypatch):
    config = _fresh_config(monkeypatch)
    with pytest.raises(RuntimeError) as exc:
        config._require("RAPIDAPI_KEY")
    assert "RAPIDAPI_KEY" in str(exc.value)


def test_require_returns_value_when_present(monkeypatch):
    config = _fresh_config(monkeypatch, RAPIDAPI_KEY="abc123")
    assert config._require("RAPIDAPI_KEY") == "abc123"


def test_rapidapi_headers_include_key_and_host(monkeypatch):
    config = _fresh_config(monkeypatch, RAPIDAPI_KEY="secret-key")
    headers = config.rapidapi_headers()
    assert headers["X-RapidAPI-Key"] == "secret-key"
    assert headers["X-RapidAPI-Host"] == config.RAPIDAPI_HOST
    # No JSON content-type unless explicitly requested.
    assert "content-type" not in headers


def test_rapidapi_headers_json_body_flag(monkeypatch):
    config = _fresh_config(monkeypatch, RAPIDAPI_KEY="secret-key")
    headers = config.rapidapi_headers(json_body=True)
    assert headers["content-type"] == "application/json"


def test_rapidapi_headers_fail_loudly_without_key(monkeypatch):
    config = _fresh_config(monkeypatch)
    with pytest.raises(RuntimeError):
        config.rapidapi_headers()


def test_default_host_and_scale(monkeypatch):
    config = _fresh_config(monkeypatch)
    assert config.RAPIDAPI_HOST == "midjourney-experience.p.rapidapi.com"
    assert config.MODEL_SCALE == "2"
