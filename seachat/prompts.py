from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class PromptTemplates:
    initial_greeting: str
    rag_system: str
    sql_system: str


def load_prompt_templates(base_dir: str | Path | None = None) -> PromptTemplates:
    base = Path(base_dir or Path(__file__).resolve().parent.parent / "prompts")
    initial_greeting = (base / "initial_greeting.txt").read_text(encoding="utf-8")
    rag_system = (base / "rag_system.txt").read_text(encoding="utf-8")
    sql_system = (base / "sql_system.txt").read_text(encoding="utf-8")
    return PromptTemplates(
        initial_greeting=initial_greeting,
        rag_system=rag_system,
        sql_system=sql_system,
    )

