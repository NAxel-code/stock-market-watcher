"""Stage 4 Portfolio (P4): every figure from /portfolio/analyze, the sleeves from the Group model."""

import sqlite3
from types import SimpleNamespace
from unittest.mock import patch

import numpy as np
import pytest

from app.db.store import PersistenceStore
from app.services import group_model, portfolio_engine
from tests.test_stage2_portfolio import DAYS, _analyze, _fake_history, _holding, _series


def _with_prices(holdings, prices):
    quotes = [SimpleNamespace(ticker=t, current_price=p) for t, p in prices.items()]
    with (
        patch("app.services.portfolio_engine.yf_service.get_batch_quotes", return_value=quotes),
        patch("app.services.portfolio_engine.data_collector.convert_fx",
              side_effect=lambda amount, frm, to: {"converted_amount": amount, "rate": 1.0}),
        patch("app.services.portfolio_engine.yf_service.get_history", side_effect=_fake_history({})),
    ):
        return portfolio_engine.analyze_portfolio(holdings, "USD")


def test_stock_and_fx_moves_are_percent_of_cost_from_the_api() -> None:
    res = _with_prices([_holding("AAA", 10, 100)], {"AAA": 90.0})  # cost 1000, value 900, FX rate 1
    assert res.total_stock_move_pnl_percent == -10.0  # negative stays negative (the page showed "+-10.0%")
    assert res.total_fx_move_pnl_percent == 0.0


def test_sleeves_follow_type_unless_the_holding_names_one() -> None:
    holdings = [
        _holding("AAA", 30, 100),                                              # stock -> conviction, 30%
        _holding("VWRA.L", 50, 100, asset_type="ETF"),                          # fund -> core, 50%
        _holding("CSPX.L", 20, 100, asset_type="ETF").model_copy(update={"sleeve": "trend"}),  # tagged, 20%
    ]
    res = _analyze(holdings, {})
    by = {s.key: s for s in res.sleeves}
    assert [s.key for s in res.sleeves] == ["core", "conviction", "trend", "trading_lab", "dry_powder"]
    assert (by["core"].weight_percent, by["core"].target_percent, by["core"].gap_points) == (50.0, 50.0, 0.0)
    assert (by["conviction"].weight_percent, by["conviction"].gap_points, by["conviction"].rebalance) == (30.0, 10.0, True)
    assert (by["trend"].weight_percent, by["trend"].tickers) == (20.0, ["CSPX.L"])
    assert (by["trading_lab"].gap_points, by["trading_lab"].rebalance) == (-5.0, False)  # inside the 5-point band
    assert (by["dry_powder"].gap_points, by["dry_powder"].rebalance) == (-10.0, True)


def test_sleeves_use_whole_portfolio_weights_on_a_market_tab() -> None:
    holdings = [_holding("AAA", 90, 100), _holding("VWRA.L", 10, 100, asset_type="ETF")]
    whole = _analyze(holdings, {})
    us = _analyze(holdings, {}, market="SGX")
    assert [s.model_dump() for s in us.sleeves] == [s.model_dump() for s in whole.sleeves]


def test_group_model_targets_add_up() -> None:
    assert sum(t for _, _, t in group_model.SLEEVES) == 100.0


def test_performance_line_against_vwra_from_history() -> None:
    bench = {"VWRA.L": _series(1), "^STI": _series(2), "^GSPC": _series(3), "^IRX": np.full(len(DAYS), 4.0)}
    aaa = _series(4)
    res = _analyze([_holding("AAA", 10, 100)], {**bench, "AAA": aaa})
    line = res.performance
    assert res.performance_benchmark == "VWRA.L"
    assert line[0].portfolio == 100.0 and line[0].benchmark == 100.0
    assert line[-1].date == DAYS[-1].date().isoformat()
    assert line[-1].portfolio == pytest.approx(aaa[-1] / aaa[0] * 100, abs=0.01)
    assert line[-1].benchmark == pytest.approx(bench["VWRA.L"][-1] / bench["VWRA.L"][0] * 100, abs=0.01)
    assert 50 <= len(line) <= 52  # weekly points
    assert res.benchmark_comparison["portfolio_1y_return_pct"] == pytest.approx(aaa[-1] / aaa[0] * 100 - 100, abs=0.01)


def test_no_history_means_no_line_and_no_1y_return() -> None:
    res = _analyze([_holding("AAA", 10, 100)], {})
    assert res.performance == [] and res.performance_benchmark is None
    assert res.benchmark_comparison["portfolio_1y_return_pct"] is None


def test_sleeve_is_stored_with_the_holding(tmp_path) -> None:
    store = PersistenceStore(db_path=str(tmp_path / "s.db"))
    h = _holding("CSPX.L", 1, 1, asset_type="ETF").model_copy(update={"sleeve": "trend"}).model_dump()
    store.upsert_portfolio_holding("ws:t", h)
    assert store.list_portfolio_holdings("ws:t")[0]["sleeve"] == "trend"


def test_an_older_database_gets_the_sleeve_column(tmp_path) -> None:
    path = str(tmp_path / "old.db")
    PersistenceStore(db_path=path)
    with sqlite3.connect(path) as conn:
        conn.execute("ALTER TABLE portfolio_holdings DROP COLUMN sleeve")
    PersistenceStore(db_path=path)
    with sqlite3.connect(path) as conn:
        assert "sleeve" in {r[1] for r in conn.execute("PRAGMA table_info(portfolio_holdings)")}
