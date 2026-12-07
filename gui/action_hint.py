import math


def build_action_hint(result) -> str:
    recommendation = result.recommendation
    if recommendation is None:
        return "—"

    price = recommendation.current_price
    if price is None or not math.isfinite(price):
        return "—"

    verdict = recommendation.verdict
    if verdict == "NEUTRAL":
        return "بدون اقدام؛ منتظر سیگنال"
    if verdict in {"SELL", "STRONG_SELL"}:
        return "اجتناب از خرید؛ بررسی خروج"
    if verdict not in {"BUY", "STRONG_BUY"}:
        return "—"

    entry_low = recommendation.entry_low
    entry_high = recommendation.entry_high
    if (
        entry_low is None
        or entry_high is None
        or not math.isfinite(entry_low)
        or not math.isfinite(entry_high)
    ):
        return "—"
    if price < entry_low:
        return "پایین‌تر از محدوده؛ احتیاط"
    if price > entry_high:
        return "بالاتر از محدوده؛ منتظر عقب‌نشینی"
    return "در محدوده‌ی خرید"
