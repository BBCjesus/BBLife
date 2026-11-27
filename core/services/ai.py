"""AI integration contract for a later release; V1.0 ships no implementation."""

from typing import Protocol


class AIService(Protocol):
    def summarize_review(self, review_text: str) -> str:
        """Return a concise summary of a review without persisting user data."""
        ...

    def suggest_next_steps(self, context: str) -> list[str]:
        """Suggest next steps from caller-provided context."""
        ...
