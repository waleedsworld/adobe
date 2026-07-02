"""Smoke / end-to-end test for the pipeline orchestrator (``main.py``).

Exercises the real ``main.run()`` control flow — prompt building, task
submission, image collection and grid chopping — with only the two
*external* seams stubbed:

  * the RapidAPI network calls (``get_task_id`` / ``get_image_url`` and the
    image download), and
  * the heavyweight RealESRGAN upscaling stage (``upscale``), which needs
    ``torch`` and is out of scope for the light test path.

Nothing about the orchestration itself is mocked, so this catches wiring
regressions across ``ai`` -> ``api`` -> ``grid`` -> upscale.
"""

import os
import sys
import types

import pytest

from conftest import FakeResponse, make_grid_png_bytes


@pytest.fixture
def main_module(monkeypatch):
    """Import ``main`` with the torch-dependent ``upscale`` stage stubbed."""
    # Stand in for upscale.py so importing main never needs torch/numpy.
    fake_upscale = types.ModuleType("upscale")
    calls = []
    fake_upscale.process_folder = lambda folder: calls.append(folder)
    monkeypatch.setitem(sys.modules, "upscale", fake_upscale)

    # Ensure a clean import of main against the stub.
    monkeypatch.delitem(sys.modules, "main", raising=False)
    import main

    main._test_upscale_calls = calls  # expose for assertions
    return main


def test_build_prompts_creates_one_prompt_per_category(main_module):
    cats = ["business", "finance", "cars"]
    prompts = main_module.build_prompts(cats)
    assert len(prompts) == 3
    assert all("--ar 16:9" in p for p in prompts)


def test_submit_prompts_collects_task_ids(main_module, monkeypatch):
    monkeypatch.setattr(main_module.time, "sleep", lambda *_a, **_k: None)
    monkeypatch.setattr(
        main_module, "get_task_id", lambda prompt: f"task-for-{prompt[:4]}"
    )
    ids = main_module.submit_prompts(["alpha prompt", "beta prompt"])
    assert ids == ["task-for-alph", "task-for-beta"]


def test_collect_images_skips_none(main_module, monkeypatch):
    mapping = {"t1": "http://img/1.png", "t2": None, "t3": "http://img/3.png"}
    monkeypatch.setattr(main_module, "get_image_url", lambda tid: mapping[tid])
    images = main_module.collect_images(["t1", "t2", "t3"])
    assert images == ["http://img/1.png", "http://img/3.png"]


def test_full_run_end_to_end(main_module, monkeypatch):
    """Drive main.run() over three categories with all seams stubbed."""
    monkeypatch.setattr(main_module, "CATEGORIES", ["business", "cars"])
    monkeypatch.setattr(main_module.time, "sleep", lambda *_a, **_k: None)

    # Fake the two API seams.
    monkeypatch.setattr(
        main_module, "get_task_id", lambda prompt: "task-xyz"
    )
    monkeypatch.setattr(
        main_module, "get_image_url", lambda tid: "http://img/grid.png"
    )

    # Fake the grid image download (grid.py uses requests.get).
    import grid

    png = make_grid_png_bytes(size=(100, 80))
    monkeypatch.setattr(
        grid.requests, "get", lambda *a, **k: FakeResponse(content=png)
    )

    main_module.run()

    # Two categories -> two grids chopped -> output/1 and output/2 each with
    # four quadrants.
    for n in ("1", "2"):
        out = os.path.join("output", n, "processed_images")
        assert sorted(os.listdir(out)) == [
            f"chopped_image_{i}.png" for i in range(1, 5)
        ]

    # The upscale stage was invoked exactly once, on the output folder.
    assert main_module._test_upscale_calls == ["output"]
