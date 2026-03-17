from __future__ import annotations

import asyncio
import json
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterable

import httpx
import yaml

PROVIDER_LABELS = {
    "gemini": "Gemini",
    "openai": "OpenAI",
    "alibaba": "Alibaba",
}
PROVIDER_ALIASES = {
    "bailian": "alibaba",
}
DEFAULT_CONFIG_PATH = Path(__file__).resolve().parent / "config.yaml"


@dataclass(frozen=True)
class ProviderConfig:
    key: str
    type: str
    provider: str
    model: str
    enabled: bool = True
    env_var: str | None = None


@dataclass
class LLMResponse:
    provider: str
    model: str
    content: str
    input_tokens: int = 0
    output_tokens: int = 0


def _canonical_provider(provider: str) -> str:
    return PROVIDER_ALIASES.get(provider, provider)


def _content_to_text(content: Any) -> str:
    if isinstance(content, str):
        return content
    if isinstance(content, dict):
        return _content_to_text(content.get("text") or content.get("content") or "")
    if isinstance(content, list):
        return "\n".join(
            part
            for part in (_content_to_text(item) for item in content)
            if part.strip()
        )
    return str(content or "")


def _normalize_openai_messages(
    messages: Iterable[dict[str, Any]],
    system_prompt: str,
) -> list[dict[str, str]]:
    normalized: list[dict[str, str]] = []
    if system_prompt.strip():
        normalized.append({"role": "system", "content": system_prompt.strip()})

    for message in messages:
        role = str(message.get("role") or "user")
        if role not in {"system", "user", "assistant"}:
            role = "user"
        content = _content_to_text(message.get("content", "")).strip()
        if content:
            normalized.append({"role": role, "content": content})

    if not normalized:
        normalized.append({"role": "user", "content": "Continue."})
    return normalized


def _normalize_gemini_contents(messages: Iterable[dict[str, Any]]) -> list[dict[str, Any]]:
    contents: list[dict[str, Any]] = []
    for message in messages:
        role = "model" if message.get("role") == "assistant" else "user"
        content = _content_to_text(message.get("content", "")).strip()
        if content:
            contents.append({"role": role, "parts": [{"text": content}]})

    if not contents:
        contents.append({"role": "user", "parts": [{"text": "Continue."}]})
    return contents


def _flatten_messages_for_cli(messages: Iterable[dict[str, Any]], system_prompt: str) -> str:
    lines: list[str] = []
    if system_prompt.strip():
        lines.append(f"System:\n{system_prompt.strip()}")
    for message in messages:
        role = str(message.get("role") or "user").capitalize()
        content = _content_to_text(message.get("content", "")).strip()
        if content:
            lines.append(f"{role}:\n{content}")
    return "\n\n".join(lines).strip() or "Continue."


def _read_json(path: Path) -> dict[str, Any] | None:
    if not path.exists():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None


def _extract_nested_str(data: dict[str, Any], *path: str) -> str | None:
    current: Any = data
    for key in path:
        if not isinstance(current, dict):
            return None
        current = current.get(key)
    return current.strip() if isinstance(current, str) and current.strip() else None


def _read_token_file(path: Path) -> str | None:
    if not path.exists():
        return None
    try:
        raw = path.read_text(encoding="utf-8").strip()
    except OSError:
        return None
    if not raw:
        return None
    try:
        parsed = json.loads(raw)
    except json.JSONDecodeError:
        return raw

    for candidate in (
        parsed.get("access_token"),
        parsed.get("token"),
        parsed.get("api_key"),
    ):
        if isinstance(candidate, str) and candidate.strip():
            return candidate.strip()
    return None


def _looks_like_openai_api_key(value: str) -> bool:
    return value.startswith(("sk-", "sess-"))


def _resolve_gemini_credentials() -> dict[str, str]:
    """CLI mode - no credentials needed, Gemini CLI handles auth."""
    # Gemini CLI manages its own authentication
    return {}


def _resolve_codex_credentials() -> dict[str, Any]:
    api_key = os.getenv("OPENAI_API_KEY", "").strip()
    if api_key:
        return {"api_key": api_key}

    config_paths = (
        Path.home() / ".config" / "codex" / "config.json",
        Path.home() / ".codex" / "auth.json",
    )
    for path in config_paths:
        data = _read_json(path)
        if not data:
            continue

        direct_api_keys = [
            _extract_nested_str(data, "OPENAI_API_KEY"),
            _extract_nested_str(data, "api_key"),
            _extract_nested_str(data, "auth", "api_key"),
            _extract_nested_str(data, "auth", "OPENAI_API_KEY"),
            _extract_nested_str(data, "credentials", "api_key"),
        ]
        for candidate in direct_api_keys:
            if candidate:
                return {"api_key": candidate, "config_path": path}

        maybe_api_keys = [
            _extract_nested_str(data, "token"),
            _extract_nested_str(data, "access_token"),
        ]
        for candidate in maybe_api_keys:
            if candidate and _looks_like_openai_api_key(candidate):
                return {"api_key": candidate, "config_path": path}

        oauth_token = (
            _extract_nested_str(data, "tokens", "access_token")
            or _extract_nested_str(data, "oauth", "access_token")
            or _extract_nested_str(data, "auth", "access_token")
            or _extract_nested_str(data, "access_token")
            or _extract_nested_str(data, "token")
        )
        if oauth_token:
            return {"oauth_token": oauth_token, "config_path": path}

    raise RuntimeError(
        "Codex credentials not found. Set OPENAI_API_KEY or authenticate Codex CLI."
    )


class GeminiClient:
    """Gemini client using CLI only (no API)."""

    def __init__(self, model: str, credentials: dict[str, str]):
        self.model = model
        # Credentials not used for CLI, but kept for compatibility

    def _flatten_messages(self, messages: list[dict[str, Any]], system_prompt: str) -> str:
        """Convert messages to a single prompt string."""
        parts = []
        if system_prompt.strip():
            parts.append(f"System: {system_prompt.strip()}")
        for msg in messages:
            role = msg.get("role", "user")
            content = msg.get("content", "")
            parts.append(f"{role.capitalize()}: {content}")
        return "\n\n".join(parts)

    async def chat(
        self,
        messages: list[dict[str, Any]],
        system_prompt: str = "",
        temperature: float = 0.7,
    ) -> LLMResponse:
        prompt = self._flatten_messages(messages, system_prompt)
        
        try:
            proc = await asyncio.create_subprocess_exec(
                "gemini",
                "-m",
                self.model,
                "-p",
                prompt,
                "--output-format",
                "text",
                "--approval-mode",
                "plan",
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
                cwd="/tmp",
            )
        except FileNotFoundError as exc:
            raise RuntimeError("Gemini CLI is not installed or not available in PATH.") from exc

        try:
            stdout, stderr = await asyncio.wait_for(
                proc.communicate(),
                timeout=120.0,
            )
        except asyncio.TimeoutError as exc:
            proc.kill()
            await proc.wait()
            raise RuntimeError("Gemini CLI timed out after 120 seconds") from exc
        if proc.returncode != 0:
            error = stderr.decode("utf-8", errors="replace").strip()
            raise RuntimeError(error or "Gemini CLI request failed.")

        content = stdout.decode("utf-8", errors="replace").strip()
        
        # CLI doesn't provide token counts
        return LLMResponse(
            provider="gemini",
            model=self.model,
            content=content,
            input_tokens=0,
            output_tokens=0,
        )


class OpenAIClient:
    BASE_URL = "https://api.openai.com/v1/chat/completions"

    def __init__(self, model: str, credentials: dict[str, Any]):
        self.model = model
        self.api_key = credentials.get("api_key")
        self.oauth_token = credentials.get("oauth_token")
        self.config_path = credentials.get("config_path")

    async def chat(
        self,
        messages: list[dict[str, Any]],
        system_prompt: str = "",
        temperature: float = 0.7,
    ) -> LLMResponse:
        if self.api_key:
            return await self._chat_api(messages, system_prompt, temperature)
        return await self._chat_cli(messages, system_prompt)

    async def _chat_api(
        self,
        messages: list[dict[str, Any]],
        system_prompt: str,
        temperature: float,
    ) -> LLMResponse:
        async with httpx.AsyncClient(timeout=90.0) as client:
            response = await client.post(
                self.BASE_URL,
                headers={
                    "Authorization": f"Bearer {self.api_key}",
                    "Content-Type": "application/json",
                },
                json={
                    "model": self.model,
                    "messages": _normalize_openai_messages(messages, system_prompt),
                    "temperature": temperature,
                },
            )
            response.raise_for_status()
            data = response.json()

        choice = data.get("choices", [{}])[0]
        content = _content_to_text(choice.get("message", {}).get("content", "")).strip()
        usage = data.get("usage", {})

        return LLMResponse(
            provider="openai",
            model=self.model,
            content=content,
            input_tokens=usage.get("prompt_tokens", 0) or 0,
            output_tokens=usage.get("completion_tokens", 0) or 0,
        )

    async def _chat_cli(
        self,
        messages: list[dict[str, Any]],
        system_prompt: str,
    ) -> LLMResponse:
        prompt = _flatten_messages_for_cli(messages, system_prompt)
        try:
            proc = await asyncio.create_subprocess_exec(
                "codex",
                "exec",
                "-m",
                self.model,
                "--full-auto",
                "--skip-git-repo-check",
                prompt,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
        except FileNotFoundError as exc:
            raise RuntimeError("Codex CLI is not installed or not available in PATH.") from exc

        stdout, stderr = await proc.communicate()
        if proc.returncode != 0:
            error = stderr.decode("utf-8", errors="replace").strip()
            raise RuntimeError(error or "Codex CLI request failed.")

        content = stdout.decode("utf-8", errors="replace").strip()
        return LLMResponse(
            provider="openai",
            model=self.model,
            content=content,
        )


class AlibabaClient:
    BASE_URL = "https://coding-intl.dashscope.aliyuncs.com/apps/anthropic/v1/messages"

    def __init__(self, model: str, api_key: str):
        self.model = model
        self.api_key = api_key

    async def chat(
        self,
        messages: list[dict[str, Any]],
        system_prompt: str = "",
        temperature: float = 0.7,
    ) -> LLMResponse:
        payload: dict[str, Any] = {
            "model": self.model,
            "messages": _normalize_openai_messages(messages, ""),
            "max_tokens": 4096,
            "temperature": temperature,
        }
        if system_prompt.strip():
            payload["system"] = system_prompt.strip()

        async with httpx.AsyncClient(timeout=120.0) as client:
            response = await client.post(
                self.BASE_URL,
                headers={
                    "Authorization": f"Bearer {self.api_key}",
                    "Content-Type": "application/json",
                    "x-api-key": self.api_key,
                },
                json=payload,
            )
            response.raise_for_status()
            data = response.json()

        content = ""
        for block in data.get("content", []):
            if block.get("type") == "text":
                content += block.get("text", "")
        usage = data.get("usage", {})

        return LLMResponse(
            provider="alibaba",
            model=self.model,
            content=content.strip(),
            input_tokens=usage.get("input_tokens", 0) or 0,
            output_tokens=usage.get("output_tokens", 0) or 0,
        )


def load_provider_configs(config_path: str | Path | None = None) -> dict[str, ProviderConfig]:
    path = Path(config_path) if config_path else DEFAULT_CONFIG_PATH
    raw_data: dict[str, Any] = {}
    if path.exists():
        loaded = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
        if isinstance(loaded, dict):
            raw_data = loaded

    providers = raw_data.get("providers", {}) if isinstance(raw_data, dict) else {}
    configs: dict[str, ProviderConfig] = {}
    for key, value in providers.items():
        if not isinstance(value, dict):
            continue
        provider = _canonical_provider(str(value.get("provider") or ""))
        model = str(value.get("model") or key).strip()
        configs[key] = ProviderConfig(
            key=key,
            type=str(value.get("type") or "api_key").strip(),
            provider=provider,
            model=model,
            enabled=bool(value.get("enabled", True)),
            env_var=str(value.get("env_var")).strip() if value.get("env_var") else None,
        )
    return configs


def build_provider_catalog(provider_configs: dict[str, ProviderConfig]) -> dict[str, Any]:
    models_by_provider: dict[str, list[str]] = {provider: [] for provider in PROVIDER_LABELS}
    for config in provider_configs.values():
        if not config.enabled:
            continue
        provider = _canonical_provider(config.provider)
        if provider not in models_by_provider:
            models_by_provider[provider] = []
        if config.model not in models_by_provider[provider]:
            models_by_provider[provider].append(config.model)

    providers = [
        {"value": provider, "label": label}
        for provider, label in PROVIDER_LABELS.items()
        if models_by_provider.get(provider)
    ]
    return {
        "providers": providers,
        "models_by_provider": models_by_provider,
    }


class LLMClientFactory:
    def __init__(self, provider_configs: dict[str, ProviderConfig]):
        self.provider_configs = provider_configs

    def create(self, provider: str, model: str):
        config = self._resolve(provider, model)

        if config.type == "gemini_cli" or config.provider == "gemini":
            return GeminiClient(config.model, _resolve_gemini_credentials())

        if config.type == "codex_cli" or config.provider == "openai":
            return OpenAIClient(config.model, _resolve_codex_credentials())

        if config.provider == "alibaba" or config.type == "api_key":
            env_var = config.env_var or "ALIBABA_API_KEY"
            api_key = os.getenv(env_var, "").strip() or os.getenv("BAILIAN_API_KEY", "").strip()
            if not api_key:
                raise RuntimeError(f"{env_var} is not set.")
            return AlibabaClient(config.model, api_key)

        raise ValueError(f"Unsupported provider: {provider}")

    def _resolve(self, provider: str, model: str) -> ProviderConfig:
        canonical_provider = _canonical_provider(provider)
        for config in self.provider_configs.values():
            if not config.enabled:
                continue
            if config.model == model and _canonical_provider(config.provider) == canonical_provider:
                return config

        for config in self.provider_configs.values():
            if not config.enabled:
                continue
            if config.model == model:
                return config

        raise ValueError(f"Model '{model}' is not enabled for provider '{canonical_provider}'.")


def build_client(
    provider: str,
    model: str,
    provider_configs: dict[str, ProviderConfig] | None = None,
):
    configs = provider_configs if provider_configs is not None else load_provider_configs()
    return LLMClientFactory(configs).create(provider=provider, model=model)
