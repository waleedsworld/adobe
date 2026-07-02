"""Unit tests for the webhook notifier (``notifications.py``)."""

import importlib

from conftest import FakeResponse


def _reload_notifications(monkeypatch, webhook=None):
    if webhook is not None:
        monkeypatch.setenv("NOTIFY_WEBHOOK_URL", webhook)
    import config
    import notifications

    importlib.reload(config)
    return importlib.reload(notifications)


def test_post_is_noop_without_webhook(monkeypatch, capsys):
    notifications = _reload_notifications(monkeypatch)

    called = {"hit": False}

    def _should_not_post(*a, **k):  # pragma: no cover - must not run
        called["hit"] = True

    monkeypatch.setattr(notifications.requests, "post", _should_not_post)

    notifications.post("hello")
    assert called["hit"] is False
    assert "no webhook configured" in capsys.readouterr().out


def test_post_sends_to_webhook(monkeypatch):
    notifications = _reload_notifications(
        monkeypatch, webhook="http://hook.example/notify"
    )

    sent = {}

    def fake_post(url, data=None, timeout=None):
        sent["url"] = url
        sent["data"] = data
        resp = FakeResponse(status_code=200)
        resp.text = "ok"
        return resp

    monkeypatch.setattr(notifications.requests, "post", fake_post)

    notifications.post("progress update")
    assert sent["url"] == "http://hook.example/notify"
    assert sent["data"] == "progress update"


def test_post_swallows_request_errors(monkeypatch):
    notifications = _reload_notifications(
        monkeypatch, webhook="http://hook.example/notify"
    )

    def boom(*a, **k):
        raise notifications.requests.RequestException("network down")

    monkeypatch.setattr(notifications.requests, "post", boom)
    # Must not raise — notifications are fire-and-forget.
    notifications.post("progress update")
