"""
Portfolio Watcher Analytics Engine for StockPulse.
Clean multi-asset holdings tracker:
- Base currency USD (switchable to SGD / IDR).
- Pure Stock Move vs FX Move split with trading fees isolated separately.
- Allocation breakdowns by Sector, Country, and Currency.
- Concentration guardrails (8% cap, 12% trim threshold).
"""

import logging
import math
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, date, datetime

import pandas as pd

from app.models.schemas import (
    HoldingPerformance,
    PerformancePoint,
    PortfolioAllocationBreakdown,
    PortfolioAnalysisResponse,
    PortfolioHoldingItem,
    PortfolioRiskMetrics,
)
from app.services import data_collector, fx, group_model, registry
from app.services import yahoo_finance as yf_service

logger = logging.getLogger(__name__)

DEFAULT_INSTITUTIONAL_PORTFOLIO: list[PortfolioHoldingItem] = [
    PortfolioHoldingItem(
        id=str(uuid.uuid4()),
        ticker="NVDA",
        company_name="NVIDIA Corporation",
        exchange="US",
        asset_type="EQUITY",
        shares=120.0,
        lot_size=1,
        cost_basis=115.00,
        currency="USD",
        purchase_date="2024-03-15",
        sector="Technology",
        country="US",
        fees=10.0,
        notes="Core semiconductor AI compute sleeve",
    ),
    PortfolioHoldingItem(
        id=str(uuid.uuid4()),
        ticker="AAPL",
        company_name="Apple Inc.",
        exchange="US",
        asset_type="EQUITY",
        shares=80.0,
        lot_size=1,
        cost_basis=185.00,
        currency="USD",
        purchase_date="2024-01-10",
        sector="Technology",
        country="US",
        fees=10.0,
        notes="Consumer platform cash-flow anchor",
    ),
    PortfolioHoldingItem(
        id=str(uuid.uuid4()),
        ticker="D05.SI",
        company_name="DBS Group Holdings Ltd",
        exchange="SGX",
        asset_type="EQUITY",
        shares=2000.0,
        lot_size=100,
        cost_basis=34.50,
        currency="SGD",
        purchase_date="2023-11-20",
        sector="Financial Services",
        country="SG",
        fees=25.0,
        notes="High-yield Singapore banking compounder",
    ),
    PortfolioHoldingItem(
        id=str(uuid.uuid4()),
        ticker="BBCA.JK",
        company_name="Bank Central Asia Tbk",
        exchange="IDX",
        asset_type="EQUITY",
        shares=15000.0,
        lot_size=100,
        cost_basis=9250.0,
        currency="IDR",
        purchase_date="2023-09-05",
        sector="Financial Services",
        country="ID",
        fees=50000.0,
        notes="Indonesia premier transaction franchise",
    ),
    PortfolioHoldingItem(
        id=str(uuid.uuid4()),
        ticker="VWRA.L",
        company_name="Vanguard FTSE All-World UCITS ETF",
        exchange="LSE",
        asset_type="ETF",
        shares=250.0,
        lot_size=1,
        cost_basis=118.00,
        currency="USD",
        purchase_date="2023-08-15",
        sector="Diversified Global ETF",
        country="IE",
        fees=15.0,
        notes="Global core passive equity sleeve",
    ),
    PortfolioHoldingItem(
        id=str(uuid.uuid4()),
        ticker="ES3.SI",
        company_name="SPDR Straits Times Index ETF",
        exchange="SGX",
        asset_type="ETF",
        shares=5000.0,
        lot_size=100,
        cost_basis=3.30,
        currency="SGD",
        purchase_date="2023-10-01",
        sector="Diversified SGX ETF",
        country="SG",
        fees=20.0,
        notes="Domestic SGX index anchor",
    ),
]


BETA_BENCHMARK = "VWRA.L"
BENCHMARKS = {
    "vwra_all_world_1y_return_pct": "VWRA.L",
    "sti_1y_return_pct": "^STI",
    "sp500_1y_return_pct": "^GSPC",
}
RISK_FREE = "^IRX"  # 13-week US T-bill yield, in percent


def _closes(ticker: str) -> pd.Series | None:
    """One year of daily closes keyed by calendar date, or None when the source has none."""
    try:
        hist = yf_service.get_history(ticker, "1y")
    except Exception as exc:
        logger.debug("No history for %s: %s", ticker, exc)
        return None
    if not hist.data:
        return None
    s = pd.Series({pd.Timestamp(p.timestamp).date(): p.close for p in hist.data}, dtype=float)
    return s[~s.index.duplicated(keep="last")].sort_index()


def _round(x: float | None, nd: int = 2) -> float | None:
    return None if x is None or not math.isfinite(x) else round(x, nd)


PERFORMANCE_STEP = 5  # one point per trading week on the 1-year line


def _risk_and_benchmarks(weights: dict[str, float]) -> tuple[dict, dict, list[PerformancePoint]]:
    """B4: beta, volatility, drawdown and Sharpe from a year of daily closes, weighted by today's weights.

    Returns are in each listing's own currency (FX moves are not in these figures). Any holding without history
    leaves every risk figure empty rather than describing part of the portfolio. P4: the same returns give the
    portfolio's 1-year return and its weekly line against VWRA, both indexed to 100.
    """
    tickers = list(weights) + [BETA_BENCHMARK, *BENCHMARKS.values(), RISK_FREE]
    with ThreadPoolExecutor(max_workers=min(10, len(tickers))) as pool:
        closes = dict(zip(tickers, pool.map(_closes, tickers), strict=True))

    bench = {key: (_round((c.iloc[-1] / c.iloc[0] - 1) * 100) if c is not None and len(c) > 1 else None)
             for key, c in ((k, closes[t]) for k, t in BENCHMARKS.items())}
    bench["portfolio_1y_return_pct"] = None
    empty = {"portfolio_beta": None, "annualized_volatility": None, "max_drawdown": None, "sharpe_ratio": None}
    total = sum(weights.values())
    if total <= 0 or any(closes[t] is None or len(closes[t]) < 20 for t in weights):
        return empty, bench, []

    prices = pd.DataFrame({t: closes[t] for t in weights}).sort_index().ffill().dropna()
    rets = prices.pct_change().dropna()
    if len(rets) < 20:
        return empty, bench, []
    port = sum(rets[t] * (w / total) for t, w in weights.items())

    vol = float(port.std() * math.sqrt(252))
    wealth = (1 + port).cumprod()
    drawdown = float((wealth / wealth.cummax() - 1).min())

    beta = None
    b = closes[BETA_BENCHMARK]
    if b is not None:
        pair = pd.concat([port, b.pct_change()], axis=1, join="inner").dropna()
        if len(pair) >= 20 and pair.iloc[:, 1].var() > 0:
            beta = float(pair.iloc[:, 0].cov(pair.iloc[:, 1]) / pair.iloc[:, 1].var())

    sharpe = None
    rf = closes[RISK_FREE]
    if rf is not None and vol > 0:
        sharpe = (float(port.mean() * 252) - float(rf.iloc[-1]) / 100) / vol

    bench["portfolio_1y_return_pct"] = _round((float(wealth.iloc[-1]) - 1) * 100)
    line = pd.concat([pd.Series(1.0, index=[prices.index[0]]), wealth])
    bline = b.reindex(line.index).ffill() if b is not None else None
    base_b = float(bline.iloc[0]) if bline is not None and pd.notna(bline.iloc[0]) else None
    picks = list(range(0, len(line), PERFORMANCE_STEP))
    if picks[-1] != len(line) - 1:
        picks.append(len(line) - 1)
    performance = [
        PerformancePoint(
            date=line.index[i].isoformat(),
            portfolio=round(float(line.iloc[i]) * 100, 2),
            benchmark=(round(float(bline.iloc[i]) / base_b * 100, 2)
                       if base_b and pd.notna(bline.iloc[i]) else None),
        )
        for i in picks
    ]

    risk = {
        "portfolio_beta": _round(beta),
        "annualized_volatility": _round(vol * 100, 1),
        "max_drawdown": _round(drawdown * 100, 1),
        "sharpe_ratio": _round(sharpe),
    }
    return risk, bench, performance


def _pct(part: float, whole: float) -> float:
    return round(part / whole * 100.0, 2) if whole > 0 else 0.0


def _is_single_stock(h: PortfolioHoldingItem) -> bool:
    """B5: concentration caps are for single stocks; funds and indexes are already diversified."""
    inst = registry.get(h.ticker)
    return inst.type == "stock" if inst is not None else h.asset_type.upper() == "EQUITY"


def market_of_holding(h: PortfolioHoldingItem) -> str:
    """The holding's listing market from the registry, else what the holding itself says."""
    inst = registry.get(h.ticker)
    return inst.market if inst is not None else h.exchange.upper()


def analyze_portfolio(
    holdings: list[PortfolioHoldingItem],
    base_currency: str = "USD",
    market: str | None = None,
) -> PortfolioAnalysisResponse:
    """Analyze portfolio holdings with pure Stock vs FX split (fees isolated) and concentration checks.

    B6: every figure is worked out on the whole portfolio; `market` only picks which holdings are returned.
    """
    if not holdings:
        holdings = DEFAULT_INSTITUTIONAL_PORTFOLIO

    now_iso = datetime.now(UTC).isoformat()
    base_currency = base_currency.upper()

    tickers = list({h.ticker for h in holdings})
    quotes_list = yf_service.get_batch_quotes(tickers)
    quotes_map = {q.ticker: q for q in quotes_list}

    holding_performances: list[HoldingPerformance] = []
    total_value_base = 0.0
    total_cost_base = 0.0
    total_fees_base = 0.0
    total_stock_alpha_base = 0.0
    total_fx_move_base = 0.0
    cost_fx_gaps: list[str] = []

    for h in holdings:
        q = quotes_map.get(h.ticker)
        current_price = q.current_price if (q and q.current_price > 0) else h.cost_basis
        shares = h.shares

        current_val_native = shares * current_price
        gross_cost_native = shares * h.cost_basis

        conv_current = data_collector.convert_fx(current_val_native, h.currency, base_currency)
        current_val_base = conv_current["converted_amount"]
        current_fx_rate = conv_current.get("rate", 1.0)

        # Cost is converted at the FX close on the purchase date (Yahoo), not at a typed-in rate. Without one,
        # today's rate is used and the response says which holdings show no FX move because of it.
        try:
            if not h.purchase_date:
                raise ValueError("no purchase date")
            cost_fx_rate = fx.historical_rate(h.currency, base_currency, date.fromisoformat(h.purchase_date))
        except (ValueError, fx.FXUnavailable) as exc:
            cost_fx_rate = current_fx_rate
            if h.currency.upper() != base_currency:
                cost_fx_gaps.append(f"{h.ticker} ({exc})")

        fees_base = h.fees * cost_fx_rate
        cost_val_base = gross_cost_native * cost_fx_rate + fees_base

        unrealized_pnl_base = current_val_base - cost_val_base
        unrealized_pnl_pct = (unrealized_pnl_base / cost_val_base * 100.0) if cost_val_base > 0 else 0.0

        stock_return_pct = ((current_price - h.cost_basis) / h.cost_basis * 100.0) if h.cost_basis > 0 else 0.0
        fx_return_pct = ((current_fx_rate - cost_fx_rate) / cost_fx_rate * 100.0) if cost_fx_rate > 0 else 0.0

        # Exact Stock vs FX split with fees isolated separately:
        # unrealized_pnl_base == stock_alpha_contrib_base + fx_contrib_base - fees_base
        stock_alpha_contrib_base = (shares * (current_price - h.cost_basis)) * cost_fx_rate
        fx_contrib_base = (shares * current_price) * (current_fx_rate - cost_fx_rate)

        total_value_base += current_val_base
        total_cost_base += cost_val_base
        total_fees_base += fees_base
        total_stock_alpha_base += stock_alpha_contrib_base
        total_fx_move_base += fx_contrib_base

        holding_performances.append(
            HoldingPerformance(
                holding=h,
                current_price=round(current_price, 2),
                current_value_native=round(current_val_native, 2),
                current_value_base=round(current_val_base, 2),
                cost_value_base=round(cost_val_base, 2),
                fees_base=round(fees_base, 2),
                unrealized_pnl_base=round(unrealized_pnl_base, 2),
                unrealized_pnl_percent=round(unrealized_pnl_pct, 2),
                weight_percent=0.0,
                stock_return_pct=round(stock_return_pct, 2),
                fx_return_pct=round(fx_return_pct, 2),
                stock_alpha_contribution_base=round(stock_alpha_contrib_base, 2),
                fx_contribution_base=round(fx_contrib_base, 2),
                is_above_8pct_cap=False,
                is_above_12pct_trim=False,
            )
        )

    by_sector: dict[str, float] = {}
    by_country: dict[str, float] = {}
    by_currency: dict[str, float] = {}
    position_warnings: list[str] = []

    for p in holding_performances:
        weight = (p.current_value_base / total_value_base * 100.0) if total_value_base > 0 else 0.0
        p.weight_percent = round(weight, 2)

        single_stock = _is_single_stock(p.holding)
        if single_stock and weight > 8.0:
            p.is_above_8pct_cap = True
            position_warnings.append(f"{p.holding.ticker} weight {weight:.1f}% exceeds 8% concentration cap")

        if single_stock and weight > 12.0:
            p.is_above_12pct_trim = True
            position_warnings.append(f"{p.holding.ticker} weight {weight:.1f}% EXCEEDS 12% TRIM CAP - rebalance needed")

        sec = p.holding.sector or "Other"
        by_sector[sec] = round(by_sector.get(sec, 0.0) + weight, 2)

        ctry = p.holding.country or "Other"
        by_country[ctry] = round(by_country.get(ctry, 0.0) + weight, 2)

        curr = p.holding.currency or "USD"
        by_currency[curr] = round(by_currency.get(curr, 0.0) + weight, 2)

    total_pnl_base = total_value_base - total_cost_base
    total_pnl_pct = (total_pnl_base / total_cost_base * 100.0) if total_cost_base > 0 else 0.0

    weights: dict[str, float] = {}
    for p in holding_performances:
        weights[p.holding.ticker] = weights.get(p.holding.ticker, 0.0) + p.current_value_base
    risk_figures, bench_returns, performance = _risk_and_benchmarks(weights)
    risk = PortfolioRiskMetrics(**risk_figures, position_cap_warnings=position_warnings)
    benchmarks = {"portfolio_total_return_pct": round(total_pnl_pct, 2), **bench_returns}

    shown = holding_performances
    market_value = market_weight = None
    if market:
        shown = [p for p in holding_performances if market_of_holding(p.holding) == market]
        market_value = sum(p.current_value_base for p in shown)
        market_weight = (market_value / total_value_base * 100.0) if total_value_base > 0 else 0.0

    return PortfolioAnalysisResponse(
        cost_fx_note=(
            "Cost converted at today's rate, so no FX move is shown, for: " + "; ".join(cost_fx_gaps)
            if cost_fx_gaps else None
        ),
        market=market,
        market_value_base=_round(market_value),
        market_weight_percent=_round(market_weight),
        base_currency=base_currency,
        as_of=now_iso,
        total_cost_base=round(total_cost_base, 2),
        total_value_base=round(total_value_base, 2),
        total_fees_base=round(total_fees_base, 2),
        unrealized_pnl_base=round(total_pnl_base, 2),
        unrealized_pnl_percent=round(total_pnl_pct, 2),
        total_stock_move_pnl_base=round(total_stock_alpha_base, 2),
        total_fx_move_pnl_base=round(total_fx_move_base, 2),
        total_stock_move_pnl_percent=_pct(total_stock_alpha_base, total_cost_base),
        total_fx_move_pnl_percent=_pct(total_fx_move_base, total_cost_base),
        holdings=shown,
        allocation=PortfolioAllocationBreakdown(
            by_sector=by_sector,
            by_country=by_country,
            by_currency=by_currency,
        ),
        risk=risk,
        benchmark_comparison=benchmarks,
        sleeves=group_model.sleeves(holding_performances),
        performance=performance,
        performance_benchmark=BETA_BENCHMARK if performance else None,
    )
