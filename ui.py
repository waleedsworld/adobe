"""Terminal-aware console output helpers.

A tiny, dependency-free toolkit that makes the pipeline behave well in every
terminal it can land in:

* **Color that knows when to shut up.** ANSI styling is emitted only when the
  stream is a real TTY *and* the environment allows it. ``NO_COLOR`` (see
  https://no-color.org), ``TERM=dumb``, a ``--no-color`` flag, or piping the
  output to a file/pager all disable color automatically. ``FORCE_COLOR`` (or
  ``CLICOLOR_FORCE``) forces it back on for CI logs that understand ANSI.

* **Width that never guesses wrong.** :func:`term_width` prefers the real
  terminal size, falls back to the ``COLUMNS`` env var, and finally to a sane
  default — so nothing explodes when there is no TTY (cron, CI, pipes) or the
  window is only a few columns wide.

* **Wrapping and rules that respect narrow windows.** Headings, rules and
  wrapped paragraphs all clamp themselves to the available width, down to a
  1-column terminal, without throwing.

Everything degrades to plain ``print`` when in doubt, so output stays readable
whether a human is watching or a machine is capturing it.
"""

from __future__ import annotations

import os
import shutil
import sys
import textwrap

# --- Color support ----------------------------------------------------------

# Explicit override set by a CLI flag (e.g. ``--no-color`` / ``--color``).
# ``None`` means "decide automatically from the environment and the stream".
_color_override: bool | None = None

_ANSI = {
    "reset": "\033[0m",
    "bold": "\033[1m",
    "dim": "\033[2m",
    "red": "\033[31m",
    "green": "\033[32m",
    "yellow": "\033[33m",
    "blue": "\033[34m",
    "magenta": "\033[35m",
    "cyan": "\033[36m",
}


def _truthy(value: str | None) -> bool:
    return bool(value) and value.strip().lower() not in {"0", "false", "no", ""}


def set_color(enabled: bool | None) -> None:
    """Force color on (``True``), off (``False``), or auto (``None``)."""
    global _color_override
    _color_override = enabled


def color_enabled(stream=None) -> bool:
    """Return whether ANSI color should be written to ``stream``.

    Order of precedence: an explicit override, then ``NO_COLOR``, then the
    forcing env vars, then whether the stream is an interactive TTY on a
    terminal that understands color.
    """
    if _color_override is not None:
        return _color_override
    # NO_COLOR wins over everything but an explicit opt-in override above.
    if os.environ.get("NO_COLOR") is not None:
        return False
    if _truthy(os.environ.get("FORCE_COLOR")) or _truthy(
        os.environ.get("CLICOLOR_FORCE")
    ):
        return True
    if os.environ.get("TERM", "").lower() == "dumb":
        return False
    stream = stream if stream is not None else sys.stdout
    try:
        if not stream.isatty():
            return False
    except Exception:
        return False
    # Legacy Windows consoles need a modern terminal (Windows Terminal, VS Code,
    # or ANSICON) to render ANSI; assume no unless one is signalled.
    if os.name == "nt":
        return _truthy(os.environ.get("WT_SESSION")) or _truthy(
            os.environ.get("ANSICON")
        ) or "TERM" in os.environ
    return True


def style(text: str, *names: str, stream=None) -> str:
    """Wrap ``text`` in the named ANSI styles when color is enabled."""
    if not names or not color_enabled(stream):
        return text
    codes = "".join(_ANSI.get(n, "") for n in names)
    if not codes:
        return text
    return f"{codes}{text}{_ANSI['reset']}"


# --- Width & layout ---------------------------------------------------------

_MIN_WIDTH = 1
_DEFAULT_WIDTH = 80


def term_width(default: int = _DEFAULT_WIDTH, stream=None) -> int:
    """Best-effort current terminal width, always ``>= 1``.

    Re-reads on every call so a live window resize is picked up immediately.
    Never raises: falls back through ``COLUMNS`` to ``default`` when there is
    no attached terminal.
    """
    # An explicit COLUMNS env var takes priority (tests, ``COLUMNS=40 cmd``).
    env_cols = os.environ.get("COLUMNS")
    if env_cols:
        try:
            return max(_MIN_WIDTH, int(env_cols))
        except (TypeError, ValueError):
            pass
    try:
        size = shutil.get_terminal_size(fallback=(default, 24))
        return max(_MIN_WIDTH, size.columns)
    except Exception:
        return max(_MIN_WIDTH, default)


def rule(char: str = "-", width: int | None = None, stream=None) -> str:
    """A horizontal rule that fits the current (or given) width."""
    w = width if width is not None else term_width(stream=stream)
    char = char[:1] or "-"
    return char * max(_MIN_WIDTH, w)


def wrap(text: str, width: int | None = None, indent: str = "") -> str:
    """Wrap ``text`` to the terminal width, safe on very narrow windows."""
    w = width if width is not None else term_width()
    w = max(_MIN_WIDTH, w - len(indent))
    if w <= 1:  # nothing sensible to wrap to; return as-is to avoid churn
        return indent + text
    lines = textwrap.wrap(text, width=w) or [""]
    return "\n".join(indent + line for line in lines)


# --- Semantic message helpers ----------------------------------------------


def _emit(text: str, stream, newline: bool) -> None:
    try:
        stream.write(text + ("\n" if newline else ""))
        stream.flush()
    except BrokenPipeError:  # reader (e.g. ``| head``) went away — exit quietly
        try:
            stream.close()
        finally:
            os._exit(0)
    except Exception:
        # Last-ditch: never let logging crash the pipeline.
        try:
            print(text)
        except Exception:
            pass


def heading(text: str, stream=None) -> None:
    stream = stream if stream is not None else sys.stdout
    _emit(style(text, "bold", "cyan", stream=stream), stream, True)
    _emit(style(rule("=", stream=stream), "dim", stream=stream), stream, True)


def info(text: str, stream=None) -> None:
    stream = stream if stream is not None else sys.stdout
    _emit(text, stream, True)


def success(text: str, stream=None) -> None:
    stream = stream if stream is not None else sys.stdout
    _emit(style("[ok] ", "green", "bold", stream=stream) + text, stream, True)


def warn(text: str, stream=None) -> None:
    stream = stream if stream is not None else sys.stderr
    _emit(
        style("[warn] ", "yellow", "bold", stream=stream) + text, stream, True
    )


def error(text: str, stream=None) -> None:
    stream = stream if stream is not None else sys.stderr
    _emit(style("[error] ", "red", "bold", stream=stream) + text, stream, True)


def kv(key: str, value: str, gutter: int = 14, stream=None) -> None:
    """Print an aligned ``key: value`` row that wraps gracefully."""
    stream = stream if stream is not None else sys.stdout
    w = term_width(stream=stream)
    label = f"{key}:".ljust(gutter)
    if w <= gutter + 4:  # too narrow to align — stack instead
        _emit(style(label.rstrip(), "bold", stream=stream), stream, True)
        _emit(wrap(str(value), width=w, indent="  "), stream, True)
        return
    wrapped = wrap(str(value), width=w - gutter, indent="").split("\n")
    _emit(style(label, "bold", stream=stream) + wrapped[0], stream, True)
    for cont in wrapped[1:]:
        _emit(" " * gutter + cont, stream, True)
