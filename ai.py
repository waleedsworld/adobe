"""Prompt engine.

The pipeline feeds a plain category (e.g. ``"architecture"``) to :func:`ai`
and expects back a fully-formed, generation-ready prompt. This module turns a
bare topic into a rich, varied Midjourney-style prompt without needing any
external LLM key — so the pipeline runs out of the box.

If you *do* want an LLM to write prompts for you, set ``PROMPT_BACKEND=llm`` and
point ``OPENAI_API_KEY`` / ``OPENAI_BASE_URL`` at any OpenAI-compatible
endpoint; the local template engine is used as a safe fallback.

Two prompt *variants* ship in the box (an A/B toggle):

* **Variant A** — cinematic, photoreal stock imagery (the historical default).
* **Variant B** — clean editorial / commercial art-direction: flat-lay, negative
  space, muted palettes; a different look for the same topic.

Pick one with ``ai(category, variant="b")`` or, on the command line, with
``python3 ai.py --variant b``. The default stays ``"a"`` so nothing that already
imports :func:`ai` changes behaviour.
"""

import argparse
import json
import os
import random

# Default variant used when a caller does not specify one, overridable via the
# PROMPT_VARIANT environment variable so the whole pipeline can be flipped a->b
# without editing code.
DEFAULT_VARIANT = os.getenv("PROMPT_VARIANT", "a").lower()

# --- Variant A: cinematic photoreal stock -----------------------------------
# Photographic / rendering flavour that reads well as stock imagery.
STYLES = [
    "cinematic lighting, ultra detailed, 8k",
    "soft natural light, shallow depth of field, photorealistic",
    "studio lighting, high dynamic range, crisp focus",
    "golden hour, volumetric light, award-winning photography",
    "clean minimal composition, professional stock photo",
    "dramatic rim light, rich colour grading, hyper detailed",
]

MOODS = [
    "vibrant",
    "serene",
    "bold",
    "elegant",
    "futuristic",
    "warm and inviting",
]

# Midjourney tail parameters — 16:9 suits stock libraries nicely.
PARAMS = "--ar 16:9 --v 6 --style raw --quality 2"

# --- Variant B: editorial / commercial art-direction ------------------------
# A deliberately different aesthetic for the same topic: flatter light, lots of
# negative space, muted designer palettes — reads as premium editorial stock.
STYLES_B = [
    "flat lay, top-down composition, soft diffused light",
    "minimalist editorial, generous negative space, matte finish",
    "muted pastel palette, gentle gradients, subtle grain",
    "clean product photography, seamless backdrop, soft shadows",
    "modern magazine spread, balanced whitespace, refined typography-friendly",
    "airy high-key lighting, understated colour, calm and premium",
]

MOODS_B = [
    "minimal",
    "refined",
    "understated",
    "contemporary",
    "polished",
    "quietly luxurious",
]

# Editorial libraries often prefer a tighter 3:2 crop with a softer stylize.
PARAMS_B = "--ar 3:2 --v 6 --style raw --stylize 250"

# Registry so callers/CLI can enumerate what is available.
VARIANTS = {
    "a": {"label": "cinematic photoreal", "styles": STYLES, "moods": MOODS,
          "params": PARAMS},
    "b": {"label": "editorial minimal", "styles": STYLES_B, "moods": MOODS_B,
          "params": PARAMS_B},
}


def _normalise_variant(variant) -> str:
    """Return a known variant key, defaulting safely to ``"a"``."""
    key = str(variant or DEFAULT_VARIANT).lower()
    return key if key in VARIANTS else "a"


def _template_prompt(category: str, variant: str = "a") -> str:
    """Deterministically-seeded but varied prompt for a category.

    Seeding on the category *and* variant means the same topic yields a stable
    prompt per variant, but variant B reads distinctly from variant A.
    """
    spec = VARIANTS[_normalise_variant(variant)]
    rng = random.Random(f"{spec['label']}:{category.lower()}")
    mood = rng.choice(spec["moods"])
    style = rng.choice(spec["styles"])
    return (
        f"{mood} {category.strip()}, {style}, "
        f"no watermark, no text, high resolution {spec['params']}"
    )


def _llm_prompt(category: str, variant: str = "a") -> str:  # pragma: no cover - needs a live key
    """Ask an OpenAI-compatible model to craft the prompt."""
    from openai import OpenAI  # imported lazily so it stays optional

    spec = VARIANTS[_normalise_variant(variant)]
    client = OpenAI(
        api_key=os.environ["OPENAI_API_KEY"],
        base_url=os.getenv("OPENAI_BASE_URL", "https://api.openai.com/v1"),
    )
    resp = client.chat.completions.create(
        model=os.getenv("OPENAI_MODEL", "gpt-4o-mini"),
        messages=[
            {
                "role": "system",
                "content": (
                    "You write concise, vivid Midjourney prompts for stock "
                    f"photography in a {spec['label']} style. "
                    "Reply with the prompt only."
                ),
            },
            {"role": "user", "content": f"Topic: {category}"},
        ],
        temperature=0.9,
    )
    text = resp.choices[0].message.content.strip()
    return f"{text} {spec['params']}"


def ai(category: str, variant: str = None) -> str:
    """Return a generation-ready prompt for ``category``.

    Uses the local template engine by default; opts into an LLM only when
    ``PROMPT_BACKEND=llm`` and a key is present, and falls back gracefully.

    ``variant`` selects the prompt aesthetic — ``"a"`` (cinematic photoreal,
    the default) or ``"b"`` (editorial minimal). When left as ``None`` the
    ``PROMPT_VARIANT`` environment variable (default ``"a"``) decides.
    """
    variant = _normalise_variant(variant)
    if os.getenv("PROMPT_BACKEND") == "llm" and os.getenv("OPENAI_API_KEY"):
        try:
            return _llm_prompt(category, variant)
        except Exception as err:  # never let a flaky API break the run
            print(f"[ai] LLM backend failed ({err}); using template.")
    return _template_prompt(category, variant)


# --- Command-line interface -------------------------------------------------
DEMO_CATEGORIES = ["architecture", "water splash", "AI chatbot"]


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="ai.py",
        description=(
            "Turn plain topics into generation-ready Midjourney prompts. "
            "Offline demo for the Stock Studio pipeline."
        ),
        epilog=(
            "Output modes are mutually exclusive: default is a compact "
            "aligned table; --verbose adds the mood/style breakdown; "
            "--plain prints bare prompts (one per line, pipe-friendly); "
            "--json emits structured records."
        ),
    )
    parser.add_argument(
        "categories",
        nargs="*",
        help="Topics to build prompts for (default: a small demo set).",
    )
    parser.add_argument(
        "-V", "--variant",
        choices=sorted(VARIANTS),
        default=None,
        help="Prompt aesthetic: 'a' cinematic photoreal (default) or "
             "'b' editorial minimal.",
    )
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument(
        "--json", action="store_true",
        help="Emit a JSON array of {category, variant, prompt} records.",
    )
    mode.add_argument(
        "--plain", action="store_true",
        help="Print only the prompts, one per line (no decoration).",
    )
    mode.add_argument(
        "-v", "--verbose", action="store_true",
        help="Verbose: show the chosen mood, style and params per prompt.",
    )
    parser.add_argument(
        "--list-variants", action="store_true",
        help="List the available prompt variants and exit.",
    )
    return parser


def _emit_json(records) -> None:
    print(json.dumps(records, indent=2, ensure_ascii=False))


def _emit_plain(records) -> None:
    for rec in records:
        print(rec["prompt"])


def _emit_verbose(records) -> None:
    for rec in records:
        spec = VARIANTS[rec["variant"]]
        print(f"[{rec['variant']}] {rec['category']}  ({spec['label']})")
        # Re-derive the mood/style actually chosen for transparency.
        rng = random.Random(f"{spec['label']}:{rec['category'].lower()}")
        mood = rng.choice(spec["moods"])
        style = rng.choice(spec["styles"])
        print(f"    mood   : {mood}")
        print(f"    style  : {style}")
        print(f"    params : {spec['params']}")
        print(f"    prompt : {rec['prompt']}")
        print()


def _emit_compact(records) -> None:
    if not records:
        return
    width = max(len(rec["category"]) for rec in records)
    for rec in records:
        label = f"{rec['category']!r}"
        print(f"[{rec['variant']}] {label:>{width + 2}} -> {rec['prompt']}")


def main(argv=None) -> int:
    args = _build_parser().parse_args(argv)

    if args.list_variants:
        for key in sorted(VARIANTS):
            spec = VARIANTS[key]
            marker = " (default)" if key == _normalise_variant(None) else ""
            print(f"{key}: {spec['label']}{marker}")
            print(f"    params: {spec['params']}")
        return 0

    variant = _normalise_variant(args.variant)
    categories = args.categories or DEMO_CATEGORIES
    records = [
        {"category": c, "variant": variant, "prompt": ai(c, variant)}
        for c in categories
    ]

    if args.json:
        _emit_json(records)
    elif args.plain:
        _emit_plain(records)
    elif args.verbose:
        _emit_verbose(records)
    else:
        _emit_compact(records)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
