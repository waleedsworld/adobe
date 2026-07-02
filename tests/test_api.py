"""Unit tests for the RapidAPI Midjourney client (``api.py``)."""

import requests

import api
from conftest import FakeResponse


def _set_key(monkeypatch):
    # api -> config.rapidapi_headers() requires a key to build headers.
    monkeypatch.setenv("RAPIDAPI_KEY", "test-key")


def test_get_task_id_parses_response(monkeypatch):
    _set_key(monkeypatch)
    captured = {}

    def fake_post(url, json=None, headers=None, timeout=None):
        captured["url"] = url
        captured["json"] = json
        return FakeResponse(json_data={"taskId": "task-42"})

    monkeypatch.setattr(api.requests, "post", fake_post)

    task_id = api.get_task_id("a lovely prompt")
    assert task_id == "task-42"
    assert captured["url"].endswith("/imagine")
    assert captured["json"] == {"prompt": "a lovely prompt"}


def test_get_image_url_returns_url(monkeypatch):
    _set_key(monkeypatch)
    monkeypatch.setattr(
        api.requests,
        "get",
        lambda *a, **k: FakeResponse(
            json_data={"imageUrl": "http://img/final.png"}
        ),
    )
    assert api.get_image_url("task-1") == "http://img/final.png"


def test_get_image_url_missing_key_returns_none(monkeypatch):
    _set_key(monkeypatch)
    # Response with no imageUrl -> .get() yields None, not a KeyError.
    monkeypatch.setattr(
        api.requests, "get", lambda *a, **k: FakeResponse(json_data={})
    )
    assert api.get_image_url("task-1") is None


def test_get_image_url_timeout_returns_none(monkeypatch):
    _set_key(monkeypatch)

    def boom(*a, **k):
        raise requests.exceptions.Timeout()

    monkeypatch.setattr(api.requests, "get", boom)
    assert api.get_image_url("task-1") is None


def test_get_image_url_bad_json_returns_none(monkeypatch):
    _set_key(monkeypatch)
    # FakeResponse with no json_data raises ValueError from .json().
    monkeypatch.setattr(
        api.requests, "get", lambda *a, **k: FakeResponse(json_data=None)
    )
    assert api.get_image_url("task-1") is None


def test_fetchtask_returns_id_on_success(monkeypatch):
    _set_key(monkeypatch)
    monkeypatch.setattr(api, "get_task_id", lambda q: "task-ok")
    assert api.fetchtask("prompt") == "task-ok"


def test_fetchtask_gives_up_and_returns_empty(monkeypatch):
    _set_key(monkeypatch)

    def always_fail(_q):
        raise RuntimeError("api down")

    monkeypatch.setattr(api, "get_task_id", always_fail)
    # Avoid the real backoff sleeps between retries.
    monkeypatch.setattr(api.time, "sleep", lambda *_a, **_k: None)

    assert api.fetchtask("prompt") == []
