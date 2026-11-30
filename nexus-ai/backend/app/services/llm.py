"""LLM provider abstraction. Real Claude calls when ANTHROPIC_API_KEY is set; otherwise 'demo' mode where
callers use their deterministic (rule-based) logic and label their output accordingly."""
import json, re, logging
from typing import Optional
from ..config import settings

log = logging.getLogger("nexus.llm")


class LLMError(Exception):
    pass


class LLM:
    @property
    def available(self) -> bool:
        return bool(settings.anthropic_api_key)

    @property
    def mode(self) -> str:
        return "llm" if self.available else "demo"

    def _client(self):
        import anthropic
        return anthropic.Anthropic(api_key=settings.anthropic_api_key)

    def complete(self, system: str, user: str, max_tokens: int = 1000) -> str:
        if not self.available:
            raise LLMError("LLM not configured (demo mode)")
        try:
            resp = self._client().messages.create(
                model=settings.claude_model, max_tokens=max_tokens, system=system,
                messages=[{"role": "user", "content": user}])
            return "".join(b.text for b in resp.content if getattr(b, "type", "") == "text").strip()
        except Exception as e:  # network / auth / quota
            log.warning("LLM call failed: %s", e)
            raise LLMError(str(e))

    def complete_json(self, system: str, user: str, max_tokens: int = 1000) -> dict:
        text = self.complete(system + "\nRespond with a single valid JSON object only. No prose, no code fences.", user, max_tokens)
        text = re.sub(r"^```(?:json)?|```$", "", text.strip(), flags=re.M).strip()
        try:
            return json.loads(text)
        except json.JSONDecodeError as e:
            raise LLMError(f"LLM returned invalid JSON: {e}")


llm = LLM()
