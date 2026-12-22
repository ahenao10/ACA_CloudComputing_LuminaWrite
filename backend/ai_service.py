import asyncio
import json
from types import SimpleNamespace
from typing import Any, Dict, List, Optional

from fastapi import HTTPException
from google import genai
from google.genai import types

try:
    from openai import AsyncOpenAI
except ImportError:
    AsyncOpenAI = None  # type: ignore

from config import (
    BASE_DIR,
    FALLBACK_MODEL_NAME,
    GEMINI_API_KEY,
    GROQ_API_KEY,
    GROQ_FALLBACK_MODELS,
    MODEL_NAME,
)

_genai_client: Optional[genai.Client] = None
_groq_client: Optional[Any] = None
_cached_system_prompt: Optional[str] = None


def _get_groq_fallback_client() -> Optional[Any]:
    global _groq_client
    if AsyncOpenAI is None:
        return None
    api_key = GROQ_API_KEY.strip()
    if not api_key:
        return None
    if _groq_client is None:
        _groq_client = AsyncOpenAI(
            api_key=api_key,
            base_url="https://api.groq.com/openai/v1",
        )
    return _groq_client


def _strip_json_fences(raw_text: str) -> str:
    text = raw_text.strip()
    if text.startswith("```"):
        lines = text.splitlines()
        if lines and lines[0].startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].strip() == "```":
            lines = lines[:-1]
        text = "\n".join(lines).strip()
    start = text.find("{")
    end = text.rfind("}")
    if start != -1 and end != -1 and end > start:
        return text[start : end + 1]
    return text


async def _call_groq_fallback(
    model_name: str,
    contents: str,
    config: types.GenerateContentConfig,
):
    client = _get_groq_fallback_client()
    if client is None:
        raise RuntimeError("GROQ_API_KEY is not configured.")

    sys_instr = getattr(config, "system_instruction", None) or ""
    schema_cls = getattr(config, "response_schema", None)
    schema_hint = ""
    if schema_cls is not None and hasattr(schema_cls, "model_json_schema"):
        schema_json = json.dumps(schema_cls.model_json_schema(), ensure_ascii=False)
        schema_hint = (
            "\n\nReturn ONLY a valid JSON object matching this exact JSON Schema (no markdown, no extra text):\n"
            f"{schema_json}"
        )

    messages = []
    full_system = f"{sys_instr}{schema_hint}".strip()
    if full_system:
        messages.append({"role": "system", "content": full_system})
    messages.append({"role": "user", "content": contents})

    kwargs: Dict[str, Any] = {
        "model": model_name,
        "messages": messages,
    }
    temperature = getattr(config, "temperature", None)
    if temperature is not None:
        kwargs["temperature"] = min(float(temperature), 1.0)
    max_tokens = getattr(config, "max_output_tokens", None)
    if max_tokens is not None:
        kwargs["max_tokens"] = max(int(max_tokens), 1200)

    completion = await client.chat.completions.create(**kwargs)
    raw = (completion.choices[0].message.content or "").strip()
    return SimpleNamespace(text=_strip_json_fences(raw))


def get_genai_client() -> genai.Client:
    global _genai_client
    if not GEMINI_API_KEY:
        raise HTTPException(
            status_code=500,
            detail="GEMINI_API_KEY is not configured in environment variables.",
        )
    if _genai_client is None:
        _genai_client = genai.Client(api_key=GEMINI_API_KEY)
    return _genai_client


def load_system_prompt() -> str:
    global _cached_system_prompt
    if _cached_system_prompt is not None:
        return _cached_system_prompt
    prompt_path = BASE_DIR / "prompt.md"
    if not prompt_path.exists():
        raise HTTPException(
            status_code=500,
            detail="System instruction file backend/prompt.md not found.",
        )
    _cached_system_prompt = prompt_path.read_text(encoding="utf-8")
    return _cached_system_prompt


async def generate_with_retry(
    client: genai.Client,
    contents: str,
    config: types.GenerateContentConfig,
):
    """Call AI models in strict fallback order: Gemini standard -> Gemini Lite -> Groq."""
    gemini_standard = [
        MODEL_NAME,
        "gemini-3.8-flash",
        "gemini-3.6-flash",
        "gemini-3.7-flash",
    ]
    gemini_lite = [
        FALLBACK_MODEL_NAME,
        "gemini-3.8-flash-lite",
        "gemini-3.7-flash-lite",
        "gemini-3.6-flash-lite",
    ]

    models_to_try: List[str] = []
    for candidate in (*gemini_standard, *gemini_lite):
        if candidate and candidate not in models_to_try:
            models_to_try.append(candidate)

    last_exc: Optional[Exception] = None
    for model_name in models_to_try:
        effective_config = config
        if "lite" in model_name.lower() and getattr(config, "thinking_config", None) is not None:
            effective_config = config.model_copy(update={"thinking_config": None})

        try:
            return await asyncio.wait_for(
                client.aio.models.generate_content(
                    model=model_name,
                    contents=contents,
                    config=effective_config,
                ),
                timeout=8.0,
            )
        except Exception as exc:
            last_exc = exc
            err_str = str(exc).upper()
            is_timeout = isinstance(exc, asyncio.TimeoutError)
            print(
                f"[Gemini] {model_name} {'timeout (8s)' if is_timeout else 'error'}: {exc} {getattr(exc, 'code', '')}",
                flush=True,
            )

            if not is_timeout and getattr(effective_config, "thinking_config", None) is not None and (
                "THINKING" in err_str or "INVALID_ARGUMENT" in err_str or "400" in err_str
            ):
                try:
                    no_thinking_config = effective_config.model_copy(update={"thinking_config": None})
                    return await asyncio.wait_for(
                        client.aio.models.generate_content(
                            model=model_name,
                            contents=contents,
                            config=no_thinking_config,
                        ),
                        timeout=8.0,
                    )
                except Exception as exc2:
                    last_exc = exc2
                    err_str = str(exc2).upper()
                    print(f"[Gemini] {model_name} (no thinking) error: {exc2}", flush=True)

            is_auth_error = (
                "API_KEY_INVALID" in err_str
                or "PERMISSION_DENIED" in err_str
                or "401" in err_str
                or "403" in err_str
            )
            if is_auth_error:
                break
            await asyncio.sleep(0.05)

    if _get_groq_fallback_client() is not None:
        for model_name in GROQ_FALLBACK_MODELS:
            try:
                return await asyncio.wait_for(
                    _call_groq_fallback(
                        model_name=model_name,
                        contents=contents,
                        config=config,
                    ),
                    timeout=12.0,
                )
            except Exception as exc:
                last_exc = exc
                print(f"[Groq] {model_name} error: {exc}", flush=True)
                await asyncio.sleep(0.05)

    if last_exc:
        raise last_exc
    raise RuntimeError("AI generation failed across all Gemini and Groq models.")
