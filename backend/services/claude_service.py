import time
import structlog
from anthropic import AsyncAnthropic
from tenacity import retry, stop_after_attempt, wait_exponential
from config import settings

log = structlog.get_logger()

client = AsyncAnthropic(api_key=settings.anthropic_api_key)

MODEL = "claude-haiku-4-5-20251001"
TIMEOUT_SECONDS = 30


@retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=2, max=10))
async def ask_claude(
    system_prompt: str,
    user_message: str,
    max_tokens: int = 2048,
    temperature: float = 0.3,
) -> str:
    start = time.monotonic()
    try:
        response = await client.messages.create(
            model=MODEL,
            max_tokens=max_tokens,
            temperature=temperature,
            system=system_prompt,
            messages=[{"role": "user", "content": user_message}],
            timeout=TIMEOUT_SECONDS,
        )
        elapsed = int((time.monotonic() - start) * 1000)
        log.info("claude_response", model=MODEL, duration_ms=elapsed, tokens=response.usage.output_tokens)
        return response.content[0].text
    except Exception as e:
        log.error("claude_error", error=str(e))
        raise


async def ask_claude_json(
    system_prompt: str,
    user_message: str,
    max_tokens: int = 2048,
) -> dict:
    import json
    import re

    raw = await ask_claude(system_prompt, user_message, max_tokens)

    # Extract JSON block if wrapped in markdown
    match = re.search(r"```(?:json)?\s*([\s\S]*?)```", raw)
    if match:
        raw = match.group(1).strip()

    try:
        return json.loads(raw)
    except json.JSONDecodeError as e:
        log.error("claude_json_parse_error", raw=raw[:500], error=str(e))
        raise ValueError(f"Claude n'a pas retourné un JSON valide: {e}") from e
