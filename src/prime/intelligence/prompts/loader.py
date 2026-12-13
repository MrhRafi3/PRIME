"""Loads PRIME's configurable external English-only system prompt securely."""

from __future__ import annotations

from pathlib import Path

from prime.config.settings import LanguageMode

DEFAULT_PROMPT_PATH = Path(__file__).resolve().parent / "system_prompt.md"


def load_system_prompt(
    *,
    prompt_path: Path | None = None,
    language_mode: LanguageMode = LanguageMode.ENGLISH,
    notes: tuple[str, ...] = (),
) -> str:
    """Load system prompt from markdown file and append bounded runtime guidance."""
    _ = language_mode
    target = prompt_path or DEFAULT_PROMPT_PATH
    base_text = target.read_text(encoding="utf-8").strip()

    parts = [base_text, "Active language: English only (en)."]
    if notes:
        joined = "; ".join(n.strip() for n in notes if n.strip())
        if joined:
            parts.append(f"Relevant local user notes: {joined}")
    return "\n\n".join(parts)
