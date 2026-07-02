"""Unit tests for the grid chopper (``grid.py``)."""

import os

from PIL import Image

import grid
from conftest import FakeResponse, make_grid_png_bytes


def test_create_next_directory_increments(tmp_path):
    base = str(tmp_path / "output")
    first = grid.create_next_directory(base)
    second = grid.create_next_directory(base)
    assert first.endswith(os.sep + "1")
    assert second.endswith(os.sep + "2")
    assert os.path.isdir(first)
    assert os.path.isdir(second)


def test_chop_saves_four_quadrants(monkeypatch):
    png = make_grid_png_bytes(size=(80, 60))
    monkeypatch.setattr(
        grid.requests, "get", lambda *a, **k: FakeResponse(content=png)
    )

    grid.chop_and_save_images("http://example.com/fake-grid.png")

    out = os.path.join("output", "1", "processed_images")
    saved = sorted(os.listdir(out))
    assert saved == [
        "chopped_image_1.png",
        "chopped_image_2.png",
        "chopped_image_3.png",
        "chopped_image_4.png",
    ]

    # Each quadrant is exactly half width and half height of the grid.
    q = Image.open(os.path.join(out, "chopped_image_1.png"))
    assert q.size == (40, 30)


def test_chop_writes_dated_backups(monkeypatch):
    png = make_grid_png_bytes()
    monkeypatch.setattr(
        grid.requests, "get", lambda *a, **k: FakeResponse(content=png)
    )

    grid.chop_and_save_images("http://example.com/fake-grid.png")

    # bk/<YYYY-MM-DD>/ should hold four *distinct* backup files (regression
    # guard: the original code saved the last crop four times).
    bk_root = "bk"
    dated = os.listdir(bk_root)
    assert len(dated) == 1
    backups = sorted(os.listdir(os.path.join(bk_root, dated[0])))
    assert backups == [
        "backup_image_1.png",
        "backup_image_2.png",
        "backup_image_3.png",
        "backup_image_4.png",
    ]


def test_chop_handles_download_failure(monkeypatch):
    monkeypatch.setattr(
        grid.requests,
        "get",
        lambda *a, **k: FakeResponse(status_code=404, content=b""),
    )

    # A non-200 response must be handled gracefully and write nothing.
    grid.chop_and_save_images("http://example.com/missing.png")
    assert not os.path.exists(os.path.join("output", "1", "processed_images"))
