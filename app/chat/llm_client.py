"""LLM client (OpenRouter, through its OpenAI-compatible API)."""

from openai import OpenAI

from app.config import ConfigurationError, get_env, require_env

DEFAULT_MODEL = "openrouter/free"

_client = None


def _get_client() -> OpenAI:
    global _client
    if _client is None:
        _client = OpenAI(
            base_url="https://openrouter.ai/api/v1",
            api_key=require_env("OPENROUTER_API_KEY"),
        )
    return _client


def generate_answer(prompt: str, max_tokens: int = 2048) -> str:
    """Return the model's answer, or a readable message when it is unavailable."""
    try:
        response = _get_client().chat.completions.create(
            model=get_env("OPENROUTER_MODEL", DEFAULT_MODEL),
            messages=[{"role": "user", "content": prompt}],
            max_tokens=max_tokens,
            temperature=0.2,
        )
    except ConfigurationError as error:
        return (
            f"General questions need an AI model. {error} "
            "Revenue-recovery questions work without it."
        )
    except Exception as error:
        print(f"[LLM] {type(error).__name__}: {error}")
        return "The AI service is not available right now. Please try again shortly."

    answer = response.choices[0].message.content if response.choices else ""
    return answer.strip() if answer else "No answer was generated."
