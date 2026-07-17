"""Fire-and-forget status pings to an optional webhook."""

import requests

from config import NOTIFY_WEBHOOK_URL


def post(data):
    """POST ``data`` to the configured webhook. No-op if none is set."""
    if not NOTIFY_WEBHOOK_URL:
        print(f"[notify] (no webhook configured) {data}")
        return

    try:
        response = requests.post(NOTIFY_WEBHOOK_URL, data=data, timeout=15)
        if response.status_code == 200:
            print("Response:")
            print(response.text)
        else:
            print(f"Request failed with status code {response.status_code}")
    except requests.RequestException as err:
        print(f"[notify] failed to send notification: {err}")


if __name__ == "__main__":
    post("hello from the pipeline")
