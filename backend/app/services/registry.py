"""Instrument registry (D5): the one home for what an instrument is.

Ticker, listing market, listing currency, type (stock, ETF, index), board lot, tick rule and sector.
Every other module (universes, security master, tick sizes) reads from here; pages only display it.

Tick rules and their sources:
- SGX_SECURITIES  SGX-ST Regulatory Notice 8.5.2 (version from 15 Jul 2026), SGD-quoted stocks, REITs,
                  business trusts: below 0.20 -> 0.001; 0.20 to 0.995 -> 0.005; 1.00 and above -> 0.01.
                  https://rulebook.sgx.com/node/9047
- SGX_ETF         Same notice: ETFs trade at "$0.01 or $0.001 as determined by SGX-ST", so it is per product
                  and not derived here (None).
- IDX_EQUITY      IDX fraksi harga, see app.services.idx_rules.get_idx_tick_size.
- US_DECIMAL      Reg NMS Rule 612: below $1.00 -> $0.0001. From $1.00 the amended rule (SEC 34-101070) sets
                  $0.01 or $0.005 by each stock's spread tier, so it is not guessed (None).
- None            London listings and indexes: no rule recorded yet.

Adding a name means adding one row below, in a reviewed change.
"""

from dataclasses import asdict, dataclass
from typing import Literal

from app.services.idx_rules import get_idx_tick_size

Market = Literal["US", "SGX", "IDX", "LSE"]
InstrumentType = Literal["stock", "etf", "index"]


@dataclass(frozen=True)
class Instrument:
    ticker: str
    name: str
    market: Market
    currency: str
    type: InstrumentType
    lot_size: int | None
    tick_rule: str | None
    sector: str
    isin: str | None = None
    cik: str | None = None

    def to_dict(self) -> dict:
        return asdict(self)


def _i(*args) -> Instrument:
    return Instrument(*args)


_INSTRUMENTS: tuple[Instrument, ...] = (
    # US stocks
    _i('AAPL', 'Apple Inc.', 'US', 'USD', 'stock', 1, 'US_DECIMAL', 'Technology', 'US0378331005', '0000320193'),
    _i('NVDA', 'NVIDIA Corporation', 'US', 'USD', 'stock', 1, 'US_DECIMAL', 'Technology', 'US67066G1040', '0001045810'),
    _i('MSFT', 'Microsoft Corporation', 'US', 'USD', 'stock', 1, 'US_DECIMAL', 'Technology', 'US5949181045', '0000789019'),
    _i('AMD', 'Advanced Micro Devices', 'US', 'USD', 'stock', 1, 'US_DECIMAL', 'Technology'),
    _i('GOOGL', 'Alphabet Inc. (Class A)', 'US', 'USD', 'stock', 1, 'US_DECIMAL', 'Communication', 'US02079K3059', '0001652044'),
    _i('META', 'Meta Platforms, Inc.', 'US', 'USD', 'stock', 1, 'US_DECIMAL', 'Communication', 'US30303M1027', '0001326801'),
    _i('NFLX', 'Netflix', 'US', 'USD', 'stock', 1, 'US_DECIMAL', 'Communication'),
    _i('DIS', 'Walt Disney', 'US', 'USD', 'stock', 1, 'US_DECIMAL', 'Communication'),
    _i('AMZN', 'Amazon.com, Inc.', 'US', 'USD', 'stock', 1, 'US_DECIMAL', 'Consumer Cyclical', 'US0231351067', '0001018724'),
    _i('TSLA', 'Tesla, Inc.', 'US', 'USD', 'stock', 1, 'US_DECIMAL', 'Consumer Cyclical', 'US88160R1014', '0001318605'),
    _i('WMT', 'Walmart', 'US', 'USD', 'stock', 1, 'US_DECIMAL', 'Consumer Defensive'),
    _i('JPM', 'JPMorgan Chase & Co.', 'US', 'USD', 'stock', 1, 'US_DECIMAL', 'Financials', 'US46625H1005', '0000019617'),
    _i('V', 'Visa', 'US', 'USD', 'stock', 1, 'US_DECIMAL', 'Financials'),
    _i('XOM', 'Exxon Mobil', 'US', 'USD', 'stock', 1, 'US_DECIMAL', 'Energy'),
    _i('JNJ', 'Johnson & Johnson', 'US', 'USD', 'stock', 1, 'US_DECIMAL', 'Healthcare'),
    _i('LLY', 'Eli Lilly', 'US', 'USD', 'stock', 1, 'US_DECIMAL', 'Healthcare'),
    # SGX stocks
    _i('D05.SI', 'DBS Group Holdings Ltd', 'SGX', 'SGD', 'stock', 100, 'SGX_SECURITIES', 'Financials', 'SG1L01001701', None),
    _i('O39.SI', 'Oversea-Chinese Banking Corporation', 'SGX', 'SGD', 'stock', 100, 'SGX_SECURITIES', 'Financials', 'SG1S04926220', None),
    _i('U11.SI', 'United Overseas Bank Ltd', 'SGX', 'SGD', 'stock', 100, 'SGX_SECURITIES', 'Financials', 'SG1M31001969', None),
    _i('S68.SI', 'Singapore Exchange', 'SGX', 'SGD', 'stock', 100, 'SGX_SECURITIES', 'Financials'),
    _i('Z74.SI', 'Singapore Telecommunications Ltd', 'SGX', 'SGD', 'stock', 100, 'SGX_SECURITIES', 'Communication', 'SG1T75931496', None),
    _i('C6L.SI', 'Singapore Airlines Ltd', 'SGX', 'SGD', 'stock', 100, 'SGX_SECURITIES', 'Industrials', 'SG1V61937297', None),
    _i('BN4.SI', 'Keppel Corporation Ltd', 'SGX', 'SGD', 'stock', 100, 'SGX_SECURITIES', 'Industrials', 'SG1U68934629', None),
    _i('S63.SI', 'ST Engineering', 'SGX', 'SGD', 'stock', 100, 'SGX_SECURITIES', 'Industrials'),
    _i('C38U.SI', 'CapitaLand Integrated Commercial Trust', 'SGX', 'SGD', 'stock', 100, 'SGX_SECURITIES', 'Real Estate'),
    _i('A17U.SI', 'CapitaLand Ascendas REIT', 'SGX', 'SGD', 'stock', 100, 'SGX_SECURITIES', 'Real Estate'),
    _i('9CI.SI', 'CapitaLand Investment', 'SGX', 'SGD', 'stock', 100, 'SGX_SECURITIES', 'Real Estate'),
    _i('F34.SI', 'Wilmar International', 'SGX', 'SGD', 'stock', 100, 'SGX_SECURITIES', 'Consumer Defensive'),
    _i('Y92.SI', 'Thai Beverage', 'SGX', 'SGD', 'stock', 100, 'SGX_SECURITIES', 'Consumer Defensive'),
    _i('G13.SI', 'Genting Singapore', 'SGX', 'SGD', 'stock', 100, 'SGX_SECURITIES', 'Consumer Cyclical'),
    # SGX stocks added for D7 (rest of the STI names). H78, J36 and D01 are quoted in USD on SGX.
    _i('C07.SI', 'Jardine Matheson Southeast Asia Limited', 'SGX', 'SGD', 'stock', 100, 'SGX_SECURITIES', 'Industrials'),
    _i('H78.SI', 'Hongkong Land Holdings Limited', 'SGX', 'USD', 'stock', 100, 'SGX_SECURITIES', 'Real Estate'),
    _i('J36.SI', 'Jardine Matheson Holdings Limited', 'SGX', 'USD', 'stock', 100, 'SGX_SECURITIES', 'Industrials'),
    _i('U96.SI', 'Sembcorp Industries Ltd', 'SGX', 'SGD', 'stock', 100, 'SGX_SECURITIES', 'Utilities'),
    _i('V03.SI', 'Venture Corporation Limited', 'SGX', 'SGD', 'stock', 100, 'SGX_SECURITIES', 'Technology'),
    _i('M44U.SI', 'Mapletree Logistics Trust', 'SGX', 'SGD', 'stock', 100, 'SGX_SECURITIES', 'Real Estate'),
    _i('ME8U.SI', 'Mapletree Industrial Trust', 'SGX', 'SGD', 'stock', 100, 'SGX_SECURITIES', 'Real Estate'),
    _i('N2IU.SI', 'Mapletree Pan Asia Commercial Trust', 'SGX', 'SGD', 'stock', 100, 'SGX_SECURITIES', 'Real Estate'),
    _i('BUOU.SI', 'Frasers Logistics & Commercial Trust', 'SGX', 'SGD', 'stock', 100, 'SGX_SECURITIES', 'Real Estate'),
    _i('J69U.SI', 'Frasers Centrepoint Trust', 'SGX', 'SGD', 'stock', 100, 'SGX_SECURITIES', 'Real Estate'),
    _i('U14.SI', 'UOL Group Limited', 'SGX', 'SGD', 'stock', 100, 'SGX_SECURITIES', 'Real Estate'),
    _i('C09.SI', 'City Developments Limited', 'SGX', 'SGD', 'stock', 100, 'SGX_SECURITIES', 'Real Estate'),
    _i('D01.SI', 'DFI Retail Group Holdings Limited', 'SGX', 'USD', 'stock', 100, 'SGX_SECURITIES', 'Consumer Defensive'),
    _i('5E2.SI', 'Seatrium Limited', 'SGX', 'SGD', 'stock', 100, 'SGX_SECURITIES', 'Energy'),
    _i('AJBU.SI', 'Keppel DC REIT', 'SGX', 'SGD', 'stock', 100, 'SGX_SECURITIES', 'Real Estate'),
    _i('S58.SI', 'SATS Ltd.', 'SGX', 'SGD', 'stock', 100, 'SGX_SECURITIES', 'Industrials'),
    # IDX stocks
    _i('BBCA.JK', 'PT Bank Central Asia Tbk', 'IDX', 'IDR', 'stock', 100, 'IDX_EQUITY', 'Financials', 'ID1000109507', None),
    _i('BBRI.JK', 'PT Bank Rakyat Indonesia (Persero) Tbk', 'IDX', 'IDR', 'stock', 100, 'IDX_EQUITY', 'Financials', 'ID1000118201', None),
    _i('BMRI.JK', 'PT Bank Mandiri (Persero) Tbk', 'IDX', 'IDR', 'stock', 100, 'IDX_EQUITY', 'Financials', 'ID1000095003', None),
    _i('BBNI.JK', 'Bank Negara Indonesia', 'IDX', 'IDR', 'stock', 100, 'IDX_EQUITY', 'Financials'),
    _i('TLKM.JK', 'PT Telkom Indonesia (Persero) Tbk', 'IDX', 'IDR', 'stock', 100, 'IDX_EQUITY', 'Communication', 'ID1000129000', None),
    _i('ASII.JK', 'PT Astra International Tbk', 'IDX', 'IDR', 'stock', 100, 'IDX_EQUITY', 'Industrials', 'ID1000122807', None),
    _i('GOTO.JK', 'PT GoTo Gojek Tokopedia Tbk', 'IDX', 'IDR', 'stock', 100, 'IDX_EQUITY', 'Technology', 'ID1000169709', None),
    _i('ADRO.JK', 'Alamtri Resources Indonesia', 'IDX', 'IDR', 'stock', 100, 'IDX_EQUITY', 'Energy'),
    _i('PTBA.JK', 'Bukit Asam', 'IDX', 'IDR', 'stock', 100, 'IDX_EQUITY', 'Energy'),
    _i('BUMI.JK', 'Bumi Resources', 'IDX', 'IDR', 'stock', 100, 'IDX_EQUITY', 'Energy'),
    _i('PGAS.JK', 'Perusahaan Gas Negara', 'IDX', 'IDR', 'stock', 100, 'IDX_EQUITY', 'Utilities'),
    _i('ANTM.JK', 'Aneka Tambang', 'IDX', 'IDR', 'stock', 100, 'IDX_EQUITY', 'Basic Materials'),
    _i('ICBP.JK', 'Indofood CBP', 'IDX', 'IDR', 'stock', 100, 'IDX_EQUITY', 'Consumer Defensive'),
    _i('INDF.JK', 'Indofood Sukses Makmur', 'IDX', 'IDR', 'stock', 100, 'IDX_EQUITY', 'Consumer Defensive'),
    _i('AMRT.JK', 'Sumber Alfaria Trijaya', 'IDX', 'IDR', 'stock', 100, 'IDX_EQUITY', 'Consumer Defensive'),
    _i('UNVR.JK', 'Unilever Indonesia', 'IDX', 'IDR', 'stock', 100, 'IDX_EQUITY', 'Consumer Defensive'),
    # ETFs held or quoted by the app
    _i('ES3.SI', 'State Street SPDR Straits Times Index ETF', 'SGX', 'SGD', 'etf', 100, 'SGX_ETF', 'Fund'),
    _i('VWRA.L', 'Vanguard FTSE All-World UCITS ETF USD Accumulation', 'LSE', 'USD', 'etf', 1, None, 'Fund'),
    _i('CSPX.L', 'iShares Core S&P 500 UCITS ETF USD (Acc)', 'LSE', 'USD', 'etf', 1, None, 'Fund'),
    _i('VOO', 'Vanguard S&P 500 ETF', 'US', 'USD', 'etf', 1, 'US_DECIMAL', 'Fund'),
    _i('QQQ', 'Invesco QQQ Trust', 'US', 'USD', 'etf', 1, 'US_DECIMAL', 'Fund'),
    _i('EIDO', 'iShares MSCI Indonesia ETF', 'US', 'USD', 'etf', 1, 'US_DECIMAL', 'Fund'),
    # Benchmark indexes (not tradable: no lot size or tick)
    _i('^GSPC', 'S&P 500', 'US', 'USD', 'index', None, None, 'Index'),
    _i('^IXIC', 'NASDAQ Composite', 'US', 'USD', 'index', None, None, 'Index'),
    _i('^DJI', 'Dow Jones Industrial Average', 'US', 'USD', 'index', None, None, 'Index'),
    _i('^STI', 'Straits Times Index', 'SGX', 'SGD', 'index', None, None, 'Index'),
    _i('^JKSE', 'IDX Composite (IHSG)', 'IDX', 'IDR', 'index', None, None, 'Index'),
)

_BY_TICKER: dict[str, Instrument] = {i.ticker: i for i in _INSTRUMENTS}


def all_instruments() -> tuple[Instrument, ...]:
    return _INSTRUMENTS


def get(ticker: str) -> Instrument | None:
    return _BY_TICKER.get((ticker or "").strip().upper())


def _sgx_securities_tick(price: float) -> float:
    if price < 0.20:
        return 0.001
    if price < 1.00:
        return 0.005
    return 0.01


def tick_size(ticker: str, price: float) -> float | None:
    """Minimum price step for `ticker` at `price`; None when the rule is unknown or set per product."""
    inst = get(ticker)
    if inst is None or price <= 0:
        return None
    if inst.tick_rule == "SGX_SECURITIES":
        return _sgx_securities_tick(price)
    if inst.tick_rule == "IDX_EQUITY":
        return get_idx_tick_size(price)
    if inst.tick_rule == "US_DECIMAL" and price < 1.00:
        return 0.0001
    return None
