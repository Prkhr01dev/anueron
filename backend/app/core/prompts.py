from dataclasses import dataclass

from app.core.config import REPO_ROOT


@dataclass(frozen=True)
class Prompt:
    version: str
    """Saved with every result. A changed prompt is a new file with a new version."""
    text: str


def read_prompt(version: str) -> Prompt:
    path = REPO_ROOT / "backend" / "prompts" / f"{version}.md"
    return Prompt(version, path.read_text(encoding="utf-8"))
