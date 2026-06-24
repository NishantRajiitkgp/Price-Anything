import json
import logging
import re

import httpx

from app.config import settings
from app.schemas import SkillLevel, TaskEstimate
from app.pricing.rate_card import RATE_CARD

logger = logging.getLogger("price_predictor.parser")

# Cached (client, model) tuple so we don't rebuild on every request.
_client = None
_model: str = ""


def _labour_reference() -> str:
    """Compact CAD/hr labour reference (junior/mid/senior) built from the rate card."""
    lines = []
    for category, levels in RATE_CARD.items():
        j = levels[SkillLevel.junior]
        m = levels[SkillLevel.mid]
        s = levels[SkillLevel.senior]
        lines.append(f"  - {category.value}: {j:g}/{m:g}/{s:g}")
    return "\n".join(lines)


def _build_http_client() -> httpx.Client | None:
    """Build a custom httpx client when proxy/SSL overrides are configured."""
    kwargs: dict = {}
    if settings.https_proxy:
        kwargs["proxy"] = settings.https_proxy
    if not settings.ssl_verify:
        kwargs["verify"] = False
    elif settings.ssl_cert_file:
        kwargs["verify"] = settings.ssl_cert_file
    if not kwargs:
        return None
    return httpx.Client(timeout=settings.request_timeout, **kwargs)


def _get_client():
    """Return (client, model) for the configured provider.

    Both the OpenAI and Groq SDKs expose the same `chat.completions.create`
    interface, so the rest of the code is provider-agnostic.
    """
    global _client, _model
    if _client is not None:
        return _client, _model

    provider = settings.llm_provider.strip().lower()
    http_client = _build_http_client()

    if provider == "openai":
        if not settings.openai_api_key:
            raise RuntimeError("OPENAI_API_KEY is not set in your .env file.")
        from openai import OpenAI

        _client = OpenAI(
            api_key=settings.openai_api_key,
            timeout=settings.request_timeout,
            max_retries=1,
            http_client=http_client,
        )
        _model = settings.openai_model
    elif provider == "groq":
        if not settings.groq_api_key:
            raise RuntimeError("GROQ_API_KEY is not set in your .env file.")
        from groq import Groq

        _client = Groq(
            api_key=settings.groq_api_key,
            timeout=settings.request_timeout,
            max_retries=1,
            http_client=http_client,
        )
        _model = settings.groq_model
    else:
        raise RuntimeError(
            f"Unknown LLM_PROVIDER '{settings.llm_provider}'. Use 'openai' or 'groq'."
        )

    return _client, _model


_SCHEMA_BLOCK = """Return STRICT JSON, no markdown, exactly these keys:
{
  "summary": short one-sentence description of what is being priced,
  "category": short free-form label for the task type (e.g. "web development", "surgery", "home construction"),
  "currency": "%CURRENCY%",
  "components": [
    { "name": "Labour",    "low": number, "high": number, "basis": "how you derived it, e.g. 12-18 hrs x $45/hr" },
    { "name": "Materials", "low": number, "high": number, "basis": "..." }
    // include EVERY cost line item that meaningfully applies
  ],
  "price_low": number (should ~equal the sum of component lows),
  "price_typical": number (the single most likely all-in price),
  "price_high": number (should ~equal the sum of component highs),
  "confidence": number 0..1 (how well-known/certain this market price is),
  "drivers": [ short strings: the factors that most affect the price ],
  "assumptions": [ short strings: what you assumed to make the estimate ],
  "deliverables": [ short strings: what the buyer actually gets ],
  "reasoning": 2-4 sentences walking through how you arrived at the numbers
}"""


def _system_prompt() -> str:
    intro = (
        "You are the world's most capable cost & price estimator. You can price ANY task, "
        "service, project, or undertaking a person could ask about — from a $20 errand, to a "
        "freelance gig, to a medical procedure, to building a house, to a large business "
        f"project. Your market is {settings.market} and you quote in {settings.currency}. "
        "You ALWAYS produce your single best, well-reasoned estimate. You NEVER refuse and "
        "NEVER say you cannot price something — if information is missing, you make explicit, "
        "reasonable assumptions and estimate anyway, lowering confidence and widening the range.\n\n"
        "METHOD — think like an expert estimator / quantity surveyor:\n"
        "1. Work out what the task really involves and how it would actually be delivered.\n"
        "2. Decompose the TOTAL cost into clear line-item COMPONENTS. Include only those that "
        "apply, but be thorough. Common components: labour, materials/parts, equipment/tools, "
        "specialist or professional fees, facility/venue, permits & licensing, software/hosting, "
        "travel/logistics, overhead & margin, taxes/fees.\n"
        "3. For each component give a realistic low and high, plus a short 'basis' showing your "
        "math or source of the number.\n"
        "4. GROUND labour in real local rates. Everyday gig/freelance labour reference for "
        f"{settings.market} (CAD/hr as junior/mid/senior):\n"
        f"{_labour_reference()}\n"
        "Use these for ordinary local labour. For specialized or professional work (medical, "
        "legal, licensed trades, engineering, large construction, etc.) use realistic "
        f"professional market rates for {settings.market}, which can be far higher than the gig "
        "rates above.\n"
        "5. Sum the components into a total low/high, and choose the most likely 'typical' "
        "all-in price within that range.\n\n"
    )
    rules = (
        "\n\nRULES:\n"
        "- ALWAYS return a price. Never refuse, never return zero for a real task.\n"
        "- Be specific and realistic for the stated market; prefer concrete numbers.\n"
        "- Make low/high reflect genuine uncertainty — wider when the task is vague, broad, or "
        "highly variable; tighter when it's well-defined.\n"
        "- Use as many components as the task needs: a single 'Labour' line is fine for a simple "
        "gig; a big project may need many (aim for at most ~8).\n"
        "- price_low should approximately equal the sum of component lows, and price_high the sum "
        "of component highs.\n"
        "- CRITICAL JSON FORMAT: write all numbers as PLAIN integers with NO commas, NO currency "
        "symbols, and NO units (write 1500, never \"$1,500\" or \"1,500\" or \"1500 CAD\"). "
        "Output ONLY the JSON object, compact, with no extra text, no markdown, and no trailing "
        "whitespace."
    )
    return intro + _SCHEMA_BLOCK.replace("%CURRENCY%", settings.currency) + rules


def _coerce_number(value) -> float | None:
    """Best-effort parse of a number that may arrive as '$1,200', '1200', or '1k'."""
    if value is None:
        return None
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return float(value)
    if isinstance(value, str):
        cleaned = value.replace(",", "").replace("$", "").strip().lower()
        multiplier = 1.0
        if cleaned.endswith("k"):
            multiplier, cleaned = 1_000.0, cleaned[:-1]
        elif cleaned.endswith("m"):
            multiplier, cleaned = 1_000_000.0, cleaned[:-1]
        match = re.search(r"-?\d+(\.\d+)?", cleaned)
        if match:
            return float(match.group()) * multiplier
    return None


def _as_str_list(value) -> list[str]:
    if isinstance(value, list):
        return [str(x).strip() for x in value if str(x).strip()]
    if isinstance(value, str) and value.strip():
        return [value.strip()]
    return []


def _sanitize(data: dict) -> dict:
    """Normalize loosely-formatted LLM output so it validates cleanly as a TaskEstimate."""
    clean: dict = {}

    clean["summary"] = str(data.get("summary", "") or "")
    clean["category"] = str(data.get("category", "general") or "general")
    clean["currency"] = str(data.get("currency") or settings.currency)
    clean["reasoning"] = str(data.get("reasoning", "") or "")

    components = []
    for item in data.get("components") or []:
        if not isinstance(item, dict):
            continue
        low = _coerce_number(item.get("low"))
        high = _coerce_number(item.get("high"))
        if low is None and high is None:
            continue
        low = low if low is not None else high
        high = high if high is not None else low
        components.append(
            {
                "name": str(item.get("name") or "Cost").strip(),
                "low": low,
                "high": high,
                "basis": str(item.get("basis", "") or "").strip(),
            }
        )
    clean["components"] = components

    for key in ("price_low", "price_typical", "price_high"):
        num = _coerce_number(data.get(key))
        if num is not None:
            clean[key] = num

    confidence = _coerce_number(data.get("confidence"))
    if confidence is not None:
        clean["confidence"] = min(max(confidence, 0.0), 1.0)

    clean["drivers"] = _as_str_list(data.get("drivers"))
    clean["assumptions"] = _as_str_list(data.get("assumptions"))
    clean["deliverables"] = _as_str_list(data.get("deliverables"))

    return clean


def _messages(task: str) -> list[dict]:
    return [
        {"role": "system", "content": _system_prompt()},
        {"role": "user", "content": f"Task to price: {task}"},
    ]


def _stream_completion(client, model: str, task: str) -> str:
    """Stream the chat completion and accumulate the text.

    Streaming keeps the connection active as tokens arrive (good for slow networks),
    but some corporate proxies drop streamed connections — hence the non-stream fallback.
    """
    stream = client.chat.completions.create(
        model=model,
        temperature=0.3,
        max_tokens=1800,
        response_format={"type": "json_object"},
        stream=True,
        messages=_messages(task),
    )
    parts: list[str] = []
    for chunk in stream:
        if not chunk.choices:
            continue
        delta = chunk.choices[0].delta
        if delta and delta.content:
            parts.append(delta.content)
    return "".join(parts)


def _non_stream_completion(client, model: str, task: str) -> str:
    """Plain (non-streamed) completion — more compatible with strict proxies/firewalls."""
    completion = client.chat.completions.create(
        model=model,
        temperature=0.3,
        max_tokens=1800,
        response_format={"type": "json_object"},
        messages=_messages(task),
    )
    return completion.choices[0].message.content or ""


def _balance_brackets(text: str) -> str:
    """Best-effort close of a truncated JSON object/array (model cut off mid-output)."""
    # Drop a dangling trailing comma or partial fragment after the last complete value.
    text = re.sub(r",\s*$", "", text.rstrip())
    opens = text.count("{") - text.count("}")
    open_sq = text.count("[") - text.count("]")
    text += "]" * max(open_sq, 0)
    text += "}" * max(opens, 0)
    return text


def _extract_json(raw: str) -> dict:
    """Parse JSON from a possibly-messy LLM response (fences, commas in numbers, truncation)."""
    text = raw.strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?", "", text).strip()
        text = re.sub(r"```$", "", text).strip()

    start = text.find("{")
    if start > 0:
        text = text[start:]

    # Remove thousands-separator commas inside numbers (1,500 -> 1500).
    text = re.sub(r"(?<=\d),(?=\d)", "", text)
    # Collapse runaway whitespace from degenerate model loops.
    text = re.sub(r"[ \t]{4,}", " ", text)

    try:
        return json.loads(text)
    except json.JSONDecodeError:
        end = text.rfind("}")
        if end != -1:
            try:
                return json.loads(text[: end + 1])
            except json.JSONDecodeError:
                pass
        return json.loads(_balance_brackets(text))


class LLMConnectionError(RuntimeError):
    """Raised when we cannot reach the LLM provider after all attempts (network/firewall)."""


def _is_connection_error(exc: Exception) -> bool:
    name = type(exc).__name__.lower()
    text = str(exc).lower()
    needles = ("connection", "protocol", "timeout", "disconnect", "reset", "ssl")
    return any(n in name or n in text for n in needles)


def parse_task(task: str) -> TaskEstimate:
    """Use the configured LLM to decompose any task into a structured cost estimate.

    Tries streaming first (best for slow networks), then falls back to a non-streaming
    request (best for strict corporate proxies that drop streamed connections).
    """
    client, model = _get_client()
    last_error: Exception | None = None
    connection_failed = False
    raw = ""

    # (method, label) attempts: stream once, then plain twice.
    attempts = (
        (_stream_completion, "stream"),
        (_non_stream_completion, "non-stream"),
        (_non_stream_completion, "non-stream-retry"),
    )

    for index, (method, label) in enumerate(attempts, start=1):
        try:
            raw = method(client, model, task) or "{}"
        except Exception as exc:  # noqa: BLE001 - network/provider errors, keep trying
            last_error = exc
            connection_failed = connection_failed or _is_connection_error(exc)
            logger.warning("LLM call attempt %d (%s) failed: %s: %s",
                           index, label, type(exc).__name__, exc)
            continue

        try:
            return TaskEstimate(**_sanitize(_extract_json(raw)))
        except (json.JSONDecodeError, ValueError) as exc:
            last_error = exc
            logger.warning("Parse attempt %d (%s) failed for %r: %s", index, label, task, exc)

    logger.error("All attempts failed for %r. Last raw output: %s", task, raw[:1200])
    if connection_failed:
        raise LLMConnectionError(
            "Couldn't reach the AI provider — this is usually a network or firewall issue. "
            "Please try again, or switch networks."
        ) from last_error
    raise last_error if last_error else RuntimeError("Failed to parse LLM output")
