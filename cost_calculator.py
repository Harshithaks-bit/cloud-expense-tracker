"""Approximate on-demand Linux prices (USD/hour). Values are estimates for demonstration."""
HOURS_PER_MONTH = 730

PRICES = {
    "t3.nano": 0.0052, "t3.micro": 0.0104, "t3.small": 0.0208, "t3.medium": 0.0416,
    "t3.large": 0.0832, "t3.xlarge": 0.1664, "t3.2xlarge": 0.3328,
}
ORDER = list(PRICES.keys())  # smallest -> largest

def hourly(t):
    return PRICES.get(t, 0.0416)

def monthly(t, state="running"):
    return round(hourly(t) * HOURS_PER_MONTH, 2) if state == "running" else 0.0

def smaller(t):
    i = ORDER.index(t) if t in ORDER else 3
    return ORDER[max(i - 1, 0)]

def larger(t):
    i = ORDER.index(t) if t in ORDER else 3
    return ORDER[min(i + 1, len(ORDER) - 1)]

def savings(old_t, new_t):
    """Positive = saving, negative = extra cost (monthly)."""
    return round(monthly(old_t) - monthly(new_t), 2)
