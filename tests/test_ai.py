"""Unit tests for the prompt engine (``ai.py``)."""

import ai as ai_mod
from ai import PARAMS, ai


def test_template_prompt_contains_category_and_params():
    prompt = ai("architecture")
    assert "architecture" in prompt
    assert PARAMS in prompt
    assert "no watermark" in prompt
    assert "no text" in prompt


def test_prompt_is_deterministic_for_same_category():
    # The template engine seeds its RNG from the category, so repeated calls
    # must produce identical prompts — important for reproducible runs.
    assert ai("finance") == ai("finance")


def test_different_categories_produce_different_prompts():
    assert ai("cars") != ai("weddings")


def test_category_is_stripped():
    prompt = ai("  smart home  ")
    # No leading/trailing whitespace bleed from the raw category.
    assert "smart home" in prompt
    assert "  smart home" not in prompt


def test_uses_a_known_style_and_mood():
    prompt = ai("agriculture")
    assert any(style in prompt for style in ai_mod.STYLES)
    assert any(mood in prompt for mood in ai_mod.MOODS)


def test_llm_backend_falls_back_to_template_on_error(monkeypatch):
    # With the LLM backend selected but the client raising, ai() must not
    # crash — it should transparently fall back to the local template.
    monkeypatch.setenv("PROMPT_BACKEND", "llm")
    monkeypatch.setenv("OPENAI_API_KEY", "sk-not-real")

    def _boom(_category):
        raise RuntimeError("no network in tests")

    monkeypatch.setattr(ai_mod, "_llm_prompt", _boom)

    prompt = ai("IOT")
    assert "IOT" in prompt
    assert PARAMS in prompt


def test_llm_backend_not_used_without_key(monkeypatch):
    # PROMPT_BACKEND=llm but no key -> stay on the template path, never call
    # the LLM helper.
    monkeypatch.setenv("PROMPT_BACKEND", "llm")

    def _should_not_run(_category):  # pragma: no cover - must not be reached
        raise AssertionError("_llm_prompt should not be called without a key")

    monkeypatch.setattr(ai_mod, "_llm_prompt", _should_not_run)
    assert ai("time") == ai("time")
