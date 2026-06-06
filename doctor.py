"""Preflight environment check for the Stock Studio pipeline.

Run ``python doctor.py`` before a full run to catch the boring problems early —
a too-old Python, a missing key, an unwritable output folder — and get a clear,
actionable report instead of a traceback three steps into the pipeline.

The check is grouped by capability so a partial setup is still useful:

* **core** — always required (a modern Python, Pillow, requests).
* **generation** — needs ``RAPIDAPI_KEY`` to submit prompts.
* **upscaling** — needs Torch + the RealESRGAN package/weights.
* **upload** — needs the Adobe Stock SFTP credentials + paramiko.
* **notify / llm** — fully optional niceties.

Exit code is ``0`` when the core is healthy (so the offline demo and prompt/
grid steps will run) and ``1`` when something core is broken. It honours
``--no-color`` / ``NO_COLOR``, adapts to the terminal width, and prints happily
when piped to a file or a log collector.
"""

from __future__ import annotations

import argparse
import importlib.util
import os
import sys

import ui

# (env var, human description). Values are never printed in full.
_SECRET_HINTS = ("KEY", "PASSWORD", "TOKEN", "SECRET")


def _mask(name: str, value: str) -> str:
    if any(h in name.upper() for h in _SECRET_HINTS):
        if len(value) <= 4:
            return "•" * len(value)
        return f"{value[:2]}{'•' * (len(value) - 4)}{value[-2:]}"
    return value


def _has_module(name: str) -> bool:
    try:
        return importlib.util.find_spec(name) is not None
    except (ImportError, ValueError):
        return False


class _Report:
    def __init__(self) -> None:
        self.core_ok = True

    def ok(self, label: str, detail: str = "") -> None:
        ui.success(label + (f" — {detail}" if detail else ""))

    def missing(self, label: str, detail: str, core: bool) -> None:
        if core:
            self.core_ok = False
            ui.error(f"{label} — {detail}")
        else:
            ui.warn(f"{label} — {detail}")


def _check_python(rep: _Report) -> None:
    v = sys.version_info
    version = f"{v.major}.{v.minor}.{v.micro}"
    if v < (3, 9):
        rep.missing("Python", f"need 3.9+, found {version}", core=True)
    else:
        rep.ok("Python", version)


def _check_module(rep: _Report, module: str, label: str, core: bool) -> None:
    if _has_module(module):
        rep.ok(label, "installed")
    else:
        how = "pip install -r requirements.txt"
        rep.missing(label, f"not installed — run: {how}", core=core)


def _check_env(rep: _Report, name: str, label: str, core: bool) -> None:
    value = os.getenv(name)
    if value:
        rep.ok(label, f"{name}={_mask(name, value)}")
    else:
        rep.missing(label, f"{name} not set (see .env.example)", core=core)


def _check_writable(rep: _Report, path: str) -> None:
    target = path or "."
    probe = os.path.join(target, ".stockstudio_write_test")
    try:
        os.makedirs(target, exist_ok=True)
        with open(probe, "w") as fh:
            fh.write("ok")
        os.remove(probe)
        rep.ok("Output dir", f"{target}/ is writable")
    except OSError as err:
        rep.missing("Output dir", f"{target}/ not writable ({err})", core=True)


def run(argv=None) -> int:
    parser = argparse.ArgumentParser(
        prog="doctor.py",
        description="Preflight check for the Stock Studio pipeline.",
    )
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--no-color", dest="color", action="store_false")
    group.add_argument("--color", dest="color", action="store_true")
    parser.set_defaults(color=None)
    args = parser.parse_args(argv)
    ui.set_color(args.color)

    rep = _Report()

    ui.heading("Stock Studio — preflight check")

    ui.info(ui.style("core", "bold"))
    _check_python(rep)
    _check_module(rep, "requests", "requests", core=True)
    _check_module(rep, "PIL", "Pillow", core=True)
    _check_writable(rep, "output")
    _check_module(rep, "dotenv", "python-dotenv (.env loading)", core=False)

    ui.info("")
    ui.info(ui.style("generation", "bold"))
    _check_env(rep, "RAPIDAPI_KEY", "RapidAPI key", core=False)

    ui.info("")
    ui.info(ui.style("upscaling", "bold"))
    _check_module(rep, "torch", "Torch", core=False)
    _check_module(rep, "numpy", "NumPy", core=False)
    weights = os.path.join(
        "weights", f"RealESRGAN_x{os.getenv('MODEL_SCALE', '2').strip()}.pth"
    )
    if os.path.exists(weights):
        rep.ok("RealESRGAN weights", weights)
    else:
        rep.missing(
            "RealESRGAN weights",
            f"{weights} not found (downloaded on first upscale)",
            core=False,
        )

    ui.info("")
    ui.info(ui.style("upload", "bold"))
    _check_module(rep, "paramiko", "paramiko (SFTP)", core=False)
    _check_env(rep, "ADOBE_SFTP_USER", "Adobe SFTP user", core=False)
    _check_env(rep, "ADOBE_SFTP_PASSWORD", "Adobe SFTP password", core=False)

    ui.info("")
    ui.info(ui.style("optional", "bold"))
    _check_env(rep, "NOTIFY_WEBHOOK_URL", "Notify webhook", core=False)

    ui.info("")
    ui.info(ui.style(ui.rule("="), "dim"))
    if rep.core_ok:
        ui.success("Core is healthy — the prompt and grid steps will run.")
        ui.info(
            ui.wrap(
                "Warnings above are optional features you can enable later.",
                indent="  ",
            )
        )
        return 0
    ui.error("Core problems found — fix the items marked [error] above.")
    return 1


if __name__ == "__main__":
    try:
        sys.exit(run())
    except KeyboardInterrupt:
        print()
        sys.exit(130)
