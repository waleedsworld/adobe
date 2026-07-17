"""Prompt engine.

The pipeline feeds a plain category (e.g. ``"architecture"``) to :func:`ai`
and expects back a fully-formed, generation-ready prompt. This module turns a
bare topic into a rich, varied Midjourney-style prompt without needing any
external LLM key — so the pipeline runs out of the box.

If you *do* want an LLM to write prompts for you, set ``PROMPT_BACKEND=llm`` and
point ``OPENAI_API_KEY`` / ``OPENAI_BASE_URL`` at any OpenAI-compatible
endpoint; the local template engine is used as a safe fallback.
"""

import os
import random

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


def _template_prompt(category: str) -> str:
    """Deterministically-seeded but varied prompt for a category."""
    rng = random.Random(category.lower())
    mood = rng.choice(MOODS)
    style = rng.choice(STYLES)
    return (
        f"{mood} {category.strip()}, {style}, "
        f"no watermark, no text, high resolution {PARAMS}"
    )


def _llm_prompt(category: str) -> str:  # pragma: no cover - needs a live key
    """Ask an OpenAI-compatible model to craft the prompt."""
    from openai import OpenAI  # imported lazily so it stays optional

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
                    "photography. Reply with the prompt only."
                ),
            },
            {"role": "user", "content": f"Topic: {category}"},
        ],
        temperature=0.9,
    )
    text = resp.choices[0].message.content.strip()
    return f"{text} {PARAMS}"


def ai(category: str) -> str:
    """Return a generation-ready prompt for ``category``.

    Uses the local template engine by default; opts into an LLM only when
    ``PROMPT_BACKEND=llm`` and a key is present, and falls back gracefully.
    """
    if os.getenv("PROMPT_BACKEND") == "llm" and os.getenv("OPENAI_API_KEY"):
        try:
            return _llm_prompt(category)
        except Exception as err:  # never let a flaky API break the run
            print(f"[ai] LLM backend failed ({err}); using template.")
    return _template_prompt(category)


if __name__ == "__main__":
    for c in ["architecture", "water splash", "AI chatbot"]:
        print(f"{c!r:>20} -> {ai(c)}")
