from app.config import settings
from app.pricing.rate_card import MIN_JOB_PRICE, MIN_REMOTE_JOB_PRICE
from app.schemas import CostComponent, PredictResponse, TaskEstimate


def _round_price(value: float) -> float:
    """Round to a clean, quote-friendly number that scales with magnitude."""
    value = max(value, 0.0)
    if value < 100:
        return float(round(value / 5) * 5)
    if value < 1_000:
        return float(round(value / 25) * 25)
    if value < 10_000:
        return float(round(value / 100) * 100)
    if value < 100_000:
        return float(round(value / 500) * 500)
    return float(round(value / 5_000) * 5_000)


def _round_component(c: CostComponent) -> CostComponent:
    low, high = sorted((c.low, c.high))
    return CostComponent(name=c.name, low=round(low), high=round(high), basis=c.basis)


def estimate_price(task: str, est: TaskEstimate) -> PredictResponse:
    """Turn the LLM's cost decomposition into a final, deterministic price range.

    The LLM does the intelligent decomposition (line items + reasoning); the engine
    sums and rounds so the math is consistent with the breakdown that's shown.
    """
    components = [c for c in est.components if (c.low or c.high)]

    if components:
        low = sum(min(c.low, c.high) for c in components)
        high = sum(max(c.low, c.high) for c in components)
    else:
        low = est.price_low if est.price_low is not None else (est.price_typical or 0.0)
        high = est.price_high if est.price_high is not None else (est.price_typical or low)

    if high < low:
        low, high = high, low

    if est.price_typical is not None and low <= est.price_typical <= high:
        typical = est.price_typical
    else:
        typical = (low + high) / 2

    # On-site jobs carry a call-out minimum (travel); remote jobs only a token floor.
    floor = MIN_JOB_PRICE if est.onsite else MIN_REMOTE_JOB_PRICE

    low_r = max(_round_price(low), floor)
    high_r = max(_round_price(high), low_r)
    typical_r = min(max(_round_price(typical), low_r), high_r)

    return PredictResponse(
        task=task,
        market=settings.market,
        currency=est.currency or settings.currency,
        category=est.category or "general",
        summary=est.summary,
        price_low=low_r,
        price_typical=typical_r,
        price_high=high_r,
        confidence=est.confidence,
        components=[_round_component(c) for c in components],
        drivers=est.drivers,
        assumptions=est.assumptions,
        deliverables=est.deliverables,
        reasoning=est.reasoning,
    )
