"""CPU budget: Vercel counts every CPU second, so work that gives the same answer is done once (CPU1, CPU3)."""

import ssl

import httpx
import pytest

from app.services import company_data, intelligence
from app.services.providers.finnhub import FinnhubProvider


@pytest.fixture
def tls_contexts(monkeypatch) -> list:
    """The `verify` value of every outgoing call; the network itself is refused."""
    seen: list = []

    def refuse(*_args, verify=True, **_kwargs):
        seen.append(verify)
        raise httpx.ConnectError("no network in tests")

    monkeypatch.setattr(httpx, "Client", refuse)
    monkeypatch.setattr(httpx, "get", refuse)
    return seen


def test_every_outgoing_call_shares_one_tls_context(tls_contexts, monkeypatch) -> None:
    """CPU1: a new context parses the whole CA bundle (0.7 s of CPU); news opened one per feed, 15 s in all."""
    monkeypatch.setattr(company_data.settings, "sec_user_agent", "TetraHedge test")
    company_data._cik_cache.clear()
    company_data._filings_cache.clear()

    intelligence._fetch_us_treasury_curve()
    intelligence._fetch_mas_sora_live()
    intelligence._fetch_bi_rate()
    intelligence._fetch_world_bank_cpi()
    intelligence._fetch_fed_target_upper()
    with pytest.raises(httpx.ConnectError):
        intelligence._parse_rss_feed("https://example.test/rss", "Example", "US")
    FinnhubProvider(api_key="test").get_quote("AAPL")
    company_data.filings("AAPL")  # CIK known: the submissions call
    with pytest.raises(httpx.ConnectError):
        company_data._cik_for("ZZZZ")  # CIK unknown: the ticker-list call

    assert len(tls_contexts) == 9
    assert all(isinstance(v, ssl.SSLContext) for v in tls_contexts), tls_contexts
    assert len({id(v) for v in tls_contexts}) == 1
    assert tls_contexts[0].verify_mode == ssl.CERT_REQUIRED and tls_contexts[0].check_hostname
