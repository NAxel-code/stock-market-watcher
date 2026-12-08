"""The Group model (P4): the five sleeves and their target weights, kept here and nowhere else.

A holding sits in the sleeve named on it (`sleeve`); without one, its instrument type decides: single stocks go
to Conviction, funds and indexes to Core. Trend, Trading lab and Dry powder hold only holdings tagged to them.
"""

from typing import get_args

from app.models.schemas import HoldingPerformance, PortfolioHoldingItem, PortfolioSleeve, SleeveKey
from app.services import registry

# (key, name, target weight %); targets add up to 100
SLEEVES: tuple[tuple[SleeveKey, str, float], ...] = (
    ("core", "Core (UCITS index ETFs)", 50.0),
    ("conviction", "Conviction (5-8 stocks)", 20.0),
    ("trend", "Trend (10-month MA ETFs)", 15.0),
    ("trading_lab", "Trading lab", 5.0),
    ("dry_powder", "Dry powder (cash, T-bills)", 10.0),
)
# A sleeve more than this many points off its target is flagged for rebalancing.
REBALANCE_BAND_PTS = 5.0

assert {k for k, _, _ in SLEEVES} == set(get_args(SleeveKey))
assert sum(t for _, _, t in SLEEVES) == 100.0


def sleeve_of(h: PortfolioHoldingItem) -> SleeveKey:
    if h.sleeve:
        return h.sleeve
    inst = registry.get(h.ticker)
    is_stock = inst.type == "stock" if inst is not None else h.asset_type.upper() == "EQUITY"
    return "conviction" if is_stock else "core"


def sleeves(performances: list[HoldingPerformance]) -> list[PortfolioSleeve]:
    """Each sleeve's weight in the whole portfolio against its target, from the holdings' weights."""
    out = []
    for key, name, target in SLEEVES:
        members = [p for p in performances if sleeve_of(p.holding) == key]
        weight = round(sum(p.weight_percent for p in members), 2)
        gap = round(weight - target, 2)
        out.append(PortfolioSleeve(key=key, name=name, target_percent=target, weight_percent=weight,
                                   gap_points=gap, rebalance=abs(gap) > REBALANCE_BAND_PTS,
                                   tickers=[p.holding.ticker for p in members]))
    return out
