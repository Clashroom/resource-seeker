from __future__ import annotations

import json
import re
from typing import Any

import httpx

from app.db import get_llm_provider_raw


class LLMError(RuntimeError):
    """Raised when an LLM call fails or returns invalid output."""


class UnifiedLLMClient:
    """Async client supporting OpenAI, Gemini, Anthropic, Ollama, and OpenAI-compatible APIs."""

    def __init__(self, config: dict[str, Any]):
        self.config = config
        self.provider_type = config.get("provider_type", "openai")
        self.base_url = (config.get("base_url") or "").rstrip("/")
        self.api_key = config.get("api_key") or ""
        self.model = config.get("model") or ""
        self.temperature = float(config.get("temperature", 0.2))
        self.max_tokens = int(config.get("max_tokens", 2048))

    @classmethod
    def from_active(cls, provider_id: int | None = None) -> "UnifiedLLMClient":
        cfg = get_llm_provider_raw(provider_id)
        if not cfg:
            raise LLMError("No active LLM provider configured. Add one in the LLM Providers tab.")
        return cls(cfg)

    async def chat(self, system_prompt: str, user_prompt: str, json_mode: bool = False) -> str:
        ptype = self.provider_type
        if ptype in ("openai", "openai_compatible"):
            return await self._call_openai_compat(system_prompt, user_prompt, json_mode)
        if ptype == "gemini":
            return await self._call_gemini(system_prompt, user_prompt, json_mode)
        if ptype == "anthropic":
            return await self._call_anthropic(system_prompt, user_prompt)
        if ptype == "ollama":
            return await self._call_ollama(system_prompt, user_prompt, json_mode)
        raise LLMError(f"Unsupported provider type: {ptype}")

    async def generate_json(self, system_prompt: str, user_prompt: str) -> Any:
        raw = await self.chat(system_prompt, user_prompt, json_mode=True)
        return parse_json_response(raw)

    async def test_connection(self) -> str:
        reply = await self.chat(
            "You are a connectivity test.",
            "Reply with the exact word: PONG",
            json_mode=False,
        )
        return reply.strip()[:120]

    async def _call_openai_compat(self, system_prompt: str, user_prompt: str, json_mode: bool) -> str:
        base = self.base_url or "https://api.openai.com/v1"
        if not base.endswith("/v1") and "/v1/" not in base and self.provider_type == "openai":
            base = f"{base}/v1"
        url = f"{base}/chat/completions"
        headers: dict[str, str] = {"Content-Type": "application/json"}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"

        payload: dict[str, Any] = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            "temperature": self.temperature,
            "max_tokens": self.max_tokens,
        }
        if json_mode and self.provider_type == "openai":
            payload["response_format"] = {"type": "json_object"}

        async with httpx.AsyncClient(timeout=90.0) as client:
            resp = await client.post(url, headers=headers, json=payload)
            if resp.status_code >= 400:
                raise LLMError(f"OpenAI/Compat error {resp.status_code}: {resp.text[:400]}")
            data = resp.json()
        try:
            return data["choices"][0]["message"]["content"]
        except (KeyError, IndexError, TypeError) as exc:
            raise LLMError(f"Unexpected OpenAI response format: {data}") from exc

    async def _call_gemini(self, system_prompt: str, user_prompt: str, json_mode: bool) -> str:
        if not self.api_key:
            raise LLMError("Gemini API key is required.")
        base = self.base_url or "https://generativelanguage.googleapis.com/v1beta"
        url = f"{base}/models/{self.model}:generateContent?key={self.api_key}"
        gen_cfg: dict[str, Any] = {
            "temperature": self.temperature,
            "maxOutputTokens": self.max_tokens,
        }
        if json_mode:
            gen_cfg["responseMimeType"] = "application/json"

        payload: dict[str, Any] = {
            "system_instruction": {"parts": [{"text": system_prompt}]},
            "contents": [{"role": "user", "parts": [{"text": user_prompt}]}],
            "generationConfig": gen_cfg,
        }
        async with httpx.AsyncClient(timeout=90.0) as client:
            resp = await client.post(url, json=payload)
            if resp.status_code >= 400:
                raise LLMError(f"Gemini error {resp.status_code}: {resp.text[:400]}")
            data = resp.json()
        try:
            return data["candidates"][0]["content"]["parts"][0]["text"]
        except (KeyError, IndexError, TypeError) as exc:
            raise LLMError(f"Unexpected Gemini response format: {data}") from exc

    async def _call_anthropic(self, system_prompt: str, user_prompt: str) -> str:
        if not self.api_key:
            raise LLMError("Anthropic API key is required.")
        base = self.base_url or "https://api.anthropic.com/v1"
        url = f"{base}/messages"
        headers = {
            "x-api-key": self.api_key,
            "anthropic-version": "2023-06-01",
            "content-type": "application/json",
        }
        payload = {
            "model": self.model,
            "system": system_prompt,
            "max_tokens": self.max_tokens,
            "temperature": self.temperature,
            "messages": [{"role": "user", "content": user_prompt}],
        }
        async with httpx.AsyncClient(timeout=90.0) as client:
            resp = await client.post(url, headers=headers, json=payload)
            if resp.status_code >= 400:
                raise LLMError(f"Anthropic error {resp.status_code}: {resp.text[:400]}")
            data = resp.json()
        try:
            return "".join(block.get("text", "") for block in data["content"] if block.get("type") == "text")
        except (KeyError, TypeError) as exc:
            raise LLMError(f"Unexpected Anthropic response format: {data}") from exc

    async def _call_ollama(self, system_prompt: str, user_prompt: str, json_mode: bool) -> str:
        base = self.base_url or "http://localhost:11434"
        url = f"{base}/api/chat"
        payload: dict[str, Any] = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            "stream": False,
            "options": {"temperature": self.temperature},
        }
        if json_mode:
            payload["format"] = "json"
        async with httpx.AsyncClient(timeout=120.0) as client:
            resp = await client.post(url, json=payload)
            if resp.status_code >= 400:
                raise LLMError(f"Ollama error {resp.status_code}: {resp.text[:400]}")
            data = resp.json()
        try:
            return data["message"]["content"]
        except (KeyError, TypeError) as exc:
            raise LLMError(f"Unexpected Ollama response format: {data}") from exc


async def discover_ollama_models(base_url: str = "http://localhost:11434") -> list[str]:
    url = f"{base_url.rstrip('/')}/api/tags"
    async with httpx.AsyncClient(timeout=10.0) as client:
        resp = await client.get(url)
        resp.raise_for_status()
        data = resp.json()
    return [m["name"] for m in data.get("models", []) if "name" in m]


def parse_json_response(text: str) -> Any:
    cleaned = text.strip()
    fence_match = re.search(r"```(?:json)?\s*([\s\S]*?)```", cleaned)
    if fence_match:
        cleaned = fence_match.group(1).strip()
    try:
        return json.loads(cleaned)
    except json.JSONDecodeError:
        start = cleaned.find("{")
        end = cleaned.rfind("}")
        if start != -1 and end > start:
            return json.loads(cleaned[start : end + 1])
        start_arr = cleaned.find("[")
        end_arr = cleaned.rfind("]")
        if start_arr != -1 and end_arr > start_arr:
            return json.loads(cleaned[start_arr : end_arr + 1])
        raise LLMError(f"Could not parse JSON from LLM output: {text[:300]}")
