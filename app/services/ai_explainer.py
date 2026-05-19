from __future__ import annotations

import os
from typing import Optional

from app.core.config import get_settings
from app.models.schemas import AnalysisResult


class ClaudeExplainer:
    """Optional narrative generator; deterministic engine remains authoritative."""

    def __init__(self):
        self.settings = get_settings()

    def explain(self, result: AnalysisResult) -> Optional[str]:
        api_key = os.getenv("ANTHROPIC_API_KEY")
        if not api_key:
            return None
        try:
            from anthropic import Anthropic

            client = Anthropic(api_key=api_key)
            message = client.messages.create(
                model=self.settings.claude_model,
                max_tokens=450,
                temperature=0,
                messages=[
                    {
                        "role": "user",
                        "content": (
                            "Summarize this RID credit analysis for a bank analyst. "
                            "Do not change the decision or invent facts. Explain only "
                            f"the supplied evidence:\n{result.model_dump_json()}"
                        ),
                    }
                ],
            )
            parts = [block.text for block in message.content if getattr(block, "type", "") == "text"]
            return "\n".join(parts).strip() or None
        except Exception:
            return None
