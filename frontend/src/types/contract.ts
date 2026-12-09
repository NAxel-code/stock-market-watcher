/**
 * Contract tests (rebuild rule 5): every field a page type reads must exist in the API's own model, generated
 * from FastAPI's OpenAPI schema into api.gen.ts. When the API renames or drops a field, `tsc` fails here and
 * names the field, instead of a page quietly showing blanks.
 *
 * Regenerate after changing a backend model: `python -m scripts.gen_api_types` from backend/.
 */
import type * as Api from './api.gen'
import type * as Ui from './stock'

/** `true` when every key of the page type exists in the API type, otherwise the missing key names. */
type Covered<UI, API> = [Exclude<keyof UI, keyof API>] extends [never] ? true : Exclude<keyof UI, keyof API>

/** Compiles only when `Covered` is `true`; otherwise tsc reports the missing field names. */
const covers = <UI, API>(ok: Covered<UI, API>) => ok

export const contract = {
  quote: covers<Ui.StockQuote, Api.StockQuoteResponse>(true),
  history: covers<Ui.StockHistory, Api.StockHistoryResponse>(true),
  historyPoint: covers<Ui.HistoryPoint, Api.HistoryPoint>(true),
  search: covers<Ui.StockSearchResult, Api.StockSearchResult>(true),
  fxRate: covers<Ui.FXRateItem, Api.FXRateItem>(true),
  fxRates: covers<Ui.FXRatesResponse, Api.FXRatesResponse>(true),
  marketIndex: covers<Ui.MarketIndex, Api.MarketIndex>(true),
  topMover: covers<Ui.TopMover, Api.TopMover>(true),
  marketSummary: covers<Ui.MarketSummary, Api.MarketSummaryResponse>(true),
  session: covers<Ui.MarketSessionInfo, Api.MarketSessionInfo>(true),
  marketStatus: covers<Ui.MarketStatusResponse, Api.MarketStatusResponse>(true),
  instrument: covers<Ui.MarketInstrument, Api.MarketInstrument>(true),
  yieldPoint: covers<Ui.YieldCurvePoint, Api.YieldCurvePoint>(true),
  unusualMover: covers<Ui.UnusualMover, Api.UnusualMover>(true),
  marketsOverview: covers<Ui.MarketsOverviewResponse, Api.MarketsOverviewResponse>(true),
  holding: covers<Ui.PortfolioHoldingItem, Api.PortfolioHoldingItem>(true),
  holdingPerformance: covers<Ui.HoldingPerformance, Api.HoldingPerformance>(true),
  allocation: covers<Ui.PortfolioAllocationBreakdown, Api.PortfolioAllocationBreakdown>(true),
  risk: covers<Ui.PortfolioRiskMetrics, Api.PortfolioRiskMetrics>(true),
  portfolio: covers<Ui.PortfolioAnalysisResponse, Api.PortfolioAnalysisResponse>(true),
  user: covers<Ui.AuthUserProfile, Api.AuthUserProfile>(true),
  token: covers<Ui.AuthTokenResponse, Api.AuthTokenResponse>(true),
  watchlist: covers<Ui.WatchlistStateResponse, Api.WatchlistStateResponse>(true),
  layerRow: covers<Ui.LayerStockRow, Api.LayerStockRow>(true),
  movers: covers<Ui.MoversResponse, Api.MoversResponse>(true),
  sector: covers<Ui.SectorRow, Api.SectorRow>(true),
  sectors: covers<Ui.SectorsResponse, Api.SectorsResponse>(true),
  screener: covers<Ui.ScreenerResponse, Api.ScreenerResponse>(true),
  backtestTrade: covers<Ui.BacktestTradeRecord, Api.BacktestTradeRecord>(true),
  backtest: covers<Ui.BacktestResponse, Api.BacktestResponse>(true),
  desk: covers<Ui.StockDeskResponse, Api.AnalysisDeskResponse>(true),
  correlation: covers<Ui.WatchlistCorrelationResponse, Api.WatchlistCorrelationResponse>(true),
  quarter: covers<Ui.CompanyQuarter, Api.CompanyQuarter>(true),
  results: covers<Ui.StockResults, Api.StockResultsResponse>(true),
  newsItem: covers<Ui.StockNewsItem, Api.StockNewsItem>(true),
  news: covers<Ui.StockNews, Api.StockNewsResponse>(true),
  filing: covers<Ui.StockFiling, Api.StockFiling>(true),
  filings: covers<Ui.StockFilings, Api.StockFilingsResponse>(true),
  sleeve: covers<Ui.PortfolioSleeve, Api.PortfolioSleeve>(true),
  performancePoint: covers<Ui.PerformancePoint, Api.PerformancePoint>(true),
  calendarEvent: covers<Ui.CalendarEvent, Api.CalendarEvent>(true),
  quarterTracker: covers<Ui.QuarterTracker, Api.QuarterTracker>(true),
  calendar: covers<Ui.CalendarEventsResponse, Api.CalendarEventsResponse>(true),
  newsArticle: covers<Ui.NewsArticle, Api.NewsArticle>(true),
  unavailableFeed: covers<Ui.UnavailableFeed, Api.UnavailableFeed>(true),
  newsFeed: covers<Ui.NewsFeedResponse, Api.NewsFeedResponse>(true),
  treasuryPoint: covers<Ui.TreasuryPoint, Api.TreasuryPoint>(true),
  treasury: covers<Ui.TreasuryCurve, Api.TreasuryCurve>(true),
  sora: covers<Ui.MasSora, Api.MasSora>(true),
  cpi: covers<Ui.CpiRow, Api.CpiRow>(true),
  centralBank: covers<Ui.CentralBankRow, Api.CentralBankRow>(true),
  macroFx: covers<Ui.MacroFxRow, Api.MacroFxRow>(true),
  commodity: covers<Ui.CommodityRow, Api.CommodityRow>(true),
  macro: covers<Ui.MacroIntelligenceResponse, Api.MacroResponse>(true),
}
