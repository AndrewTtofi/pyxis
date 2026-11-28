"""Which language model answers Ask Pyxis, and how to call it.

Two kinds of provider:

- `anthropic`: Claude through the `anthropic` SDK (native tool use).
- `openai_compatible`: any server that speaks the OpenAI Chat Completions API with `tools` /
  `tool_calls` (OpenAI, Gemini, Mistral, Groq, OpenRouter, Azure OpenAI, and local servers such as
  Ollama, LM Studio, vLLM and llama.cpp). Called over plain `httpx`, no extra SDK.

Settings (docs/assistant-api.md): `ASSISTANT_ENGINE=llm` (`claude` is the older name for
`llm` + `anthropic`), `LLM_PROVIDER`, `LLM_MODEL`, `LLM_API_KEY`, `LLM_BASE_URL`, `LLM_TIMEOUT_S`.
`resolve()` returns None when the model can't be used (rules engine, unknown provider, missing
key or URL): the router then answers with the rules engine, so the demo never depends on a model.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Any, Literal

from app.config import Settings

log = logging.getLogger(__name__)

Kind = Literal["anthropic", "openai_compatible"]


@dataclass(frozen=True)
class Preset:
    kind: Kind
    label: str  # shown in the app ("Answers by AI (Gemini)")
    base_url: str  # "" = must be set with LLM_BASE_URL
    model: str  # default LLM_MODEL
    key_env: str  # settings field used when LLM_API_KEY is empty; "" = no key needed (local)
    local: bool = False


PRESETS: dict[str, Preset] = {
    "anthropic": Preset("anthropic", "Claude", "", "claude-opus-5-5", "anthropic_api_key"),
    "openai": Preset(
        "openai_compatible", "OpenAI", "https://api.openai.com/v1", "gpt-4.1-mini", "openai_api_key"
    ),
    "gemini": Preset(
        "openai_compatible",
        "Gemini",
        "https://generativelanguage.googleapis.com/v1beta/openai",
        "gemini-2.5-flash",
        "gemini_api_key",
    ),
    "mistral": Preset(
        "openai_compatible",
        "Mistral",
        "https://api.mistral.ai/v1",
        "mistral-small-latest",
        "mistral_api_key",
    ),
    "groq": Preset(
        "openai_compatible",
        "Groq",
        "https://api.groq.com/openai/v1",
        "llama-3.3-70b-versatile",
        "groq_api_key",
    ),
    "openrouter": Preset(
        "openai_compatible",
        "OpenRouter",
        "https://openrouter.ai/api/v1",
        "openai/gpt-4.1-mini",
        "openrouter_api_key",
    ),
    # https://<resource>.openai.azure.com/openai/v1 ; LLM_MODEL = the deployment name
    "azure_openai": Preset("openai_compatible", "Azure OpenAI", "", "", "azure_openai_api_key"),
    # Local servers: no key, no data leaves the machine.
    "ollama": Preset(
        "openai_compatible", "Ollama", "http://localhost:11434/v1", "llama3.1", "", local=True
    ),
    "lmstudio": Preset(
        "openai_compatible", "LM Studio", "http://localhost:1234/v1", "", "", local=True
    ),
    # vLLM's default port is 8000, the same as this API: run it with --port 8001 (or set
    # LLM_BASE_URL) when both run on one machine.
    "vllm": Preset("openai_compatible", "vLLM", "http://localhost:8000/v1", "", "", local=True),
    "llamacpp": Preset(
        "openai_compatible", "llama.cpp", "http://localhost:8080/v1", "", "", local=True
    ),
    # Any other OpenAI-compatible server: LLM_BASE_URL is required; LLM_MODEL and the key optional.
    "custom": Preset("openai_compatible", "AI model", "", "", "", local=True),
}
ALIASES = {
    "claude": "anthropic",
    "google": "gemini",
    "azure": "azure_openai",
    "lm_studio": "lmstudio",
    "llama.cpp": "llamacpp",
    "llama_cpp": "llamacpp",
    "openai_compatible": "custom",
}
# Local servers ignore the model name or serve one model; send something non-empty.
LOCAL_MODEL_FALLBACK = "local-model"


@dataclass(frozen=True)
class LLMConfig:
    provider: str
    kind: Kind
    label: str
    model: str
    api_key: str
    base_url: str
    timeout_s: float
    local: bool


def engine_setting(s: Settings) -> str:
    """'rules' or 'llm' from ASSISTANT_ENGINE ('claude' is the older name for llm + anthropic)."""
    value = s.assistant_engine.strip().lower()
    return "llm" if value in ("llm", "claude") else "rules"


def provider_name(s: Settings) -> str:
    if s.assistant_engine.strip().lower() == "claude":
        return "anthropic"
    raw = s.llm_provider.strip().lower() or "anthropic"
    return ALIASES.get(raw, raw)


def resolve(s: Settings) -> LLMConfig | None:
    """The model to use for this turn, or None for the rules engine."""
    if engine_setting(s) != "llm":
        return None
    name = provider_name(s)
    preset = PRESETS.get(name)
    if preset is None:
        log.warning("Unknown LLM_PROVIDER %r: using the rules engine", name)
        return None
    key = s.llm_api_key.strip() or (getattr(s, preset.key_env, "") if preset.key_env else "")
    if preset.key_env and not key:
        return None  # hosted provider without a key: rules engine
    base_url = (s.llm_base_url.strip() or preset.base_url).rstrip("/")
    if preset.kind == "openai_compatible" and not base_url:
        log.warning("LLM_PROVIDER=%s needs LLM_BASE_URL: using the rules engine", name)
        return None
    model = s.llm_model.strip()
    if not model and name == "anthropic":
        model = s.assistant_model.strip()  # the older setting, Claude only
    model = model or preset.model or (LOCAL_MODEL_FALLBACK if preset.local else "")
    if not model:
        log.warning("LLM_PROVIDER=%s needs LLM_MODEL: using the rules engine", name)
        return None
    return LLMConfig(
        provider=name,
        kind=preset.kind,
        label=preset.label,
        model=model,
        api_key=key,
        base_url=base_url,
        timeout_s=s.llm_timeout_s,
        local=preset.local,
    )


# ---- OpenAI-compatible tool schema -------------------------------------------------------------
def _strip(schema: Any, key: str) -> Any:
    if isinstance(schema, dict):
        return {k: _strip(v, key) for k, v in schema.items() if k != key}
    if isinstance(schema, list):
        return [_strip(v, key) for v in schema]
    return schema


def openai_tools(specs: list[dict[str, Any]], provider: str) -> list[dict[str, Any]]:
    """Anthropic tool specs as Chat Completions `tools`. Gemini's compatibility layer rejects
    `additionalProperties`, so it is dropped there (the tool code validates its arguments anyway)."""
    out = []
    for t in specs:
        params = t["input_schema"]
        if provider == "gemini":
            params = _strip(params, "additionalProperties")
        out.append(
            {
                "type": "function",
                "function": {
                    "name": t["name"],
                    "description": t["description"],
                    "parameters": params,
                },
            }
        )
    return out


def openai_headers(cfg: LLMConfig) -> dict[str, str]:
    headers = {"Content-Type": "application/json"}
    if cfg.api_key:
        if cfg.provider == "azure_openai":
            headers["api-key"] = cfg.api_key
        else:
            headers["Authorization"] = f"Bearer {cfg.api_key}"
    if cfg.provider == "openrouter":
        headers["X-Title"] = "Pyxis"
    return headers


# finish_reason -> the stop reasons the dashboards already use (Anthropic's names).
STOP_REASONS = {
    "stop": "end_turn",
    "tool_calls": "tool_use",
    "function_call": "tool_use",
    "length": "max_tokens",
    "content_filter": "refusal",
}


@dataclass
class Usage:
    """Token counts in the shape `metrics.llm_call` reads (Anthropic's attribute names)."""

    input_tokens: int = 0
    output_tokens: int = 0
    cache_read_input_tokens: int = 0
    cache_creation_input_tokens: int = 0


def openai_usage(body: dict[str, Any]) -> Usage | None:
    u = body.get("usage")
    if not isinstance(u, dict):
        return None
    prompt = int(u.get("prompt_tokens") or 0)
    details = u.get("prompt_tokens_details") or {}
    cached = int(details.get("cached_tokens") or 0) if isinstance(details, dict) else 0
    return Usage(
        input_tokens=max(0, prompt - cached),
        output_tokens=int(u.get("completion_tokens") or 0),
        cache_read_input_tokens=cached,
    )
