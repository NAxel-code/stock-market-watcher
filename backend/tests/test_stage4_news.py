"""Stage 4 page 5 (News): topic tags match whole words, a feed that does not answer is named, and the feed has a schema."""

from unittest.mock import patch

import pytest

from app.services import intelligence


@pytest.mark.parametrize(
    ("title", "tags"),
    [
        ("Analysts said the main index held", ["MARKETS"]),  # "AI" inside SAID / MAIN is not tech
        ("Corporate bonds rated higher", ["MARKETS"]),  # "RATE" inside CORPORATE / RATED is not macro
        ("Christmas shoppers lift retail stocks", ["MARKETS"]),  # "MAS" inside CHRISTMAS is not Asia
        ("Biotech shares slide", ["MARKETS"]),
        ("Nvidia AI chip demand lifts technology stocks", ["MARKETS", "TECH"]),
        ("Fed holds rates as CPI cools", ["MARKETS", "MACRO"]),
        ("MAS keeps Singapore dollar policy unchanged", ["MARKETS", "ASIA"]),
        ("BI-Rate cut lifts IHSG", ["MARKETS", "MACRO", "ASIA"]),
    ],
)
def test_tags_match_whole_words(title: str, tags: list[str]) -> None:
    assert intelligence._news_tags(title, "MARKETS") == tags


def _item(title: str, market: str = "US", tags: list[str] | None = None) -> dict:
    return {"title": title, "link": f"https://x/{title}", "source": "CNBC", "published_at": "2026-12-08T01:00:00+00:00",
            "published_display": "08 Dec · 09:00 SGT", "tags": tags or ["MARKETS"], "market": market}


def test_lens_uses_tags_only() -> None:
    intelligence._news_cache.clear()
    items = [_item("Biotech shares slide"), _item("Nvidia AI chips", tags=["MARKETS", "TECH"])]
    with patch("app.services.intelligence._parse_rss_feed", side_effect=lambda url, src, tag, m: items if m == "US" else []):
        res = intelligence.get_live_news_feed(lens="TECH", market="US")
    intelligence._news_cache.clear()
    assert [a["title"] for a in res["articles"]] == ["Nvidia AI chips"]


def test_a_feed_that_does_not_answer_is_named() -> None:
    intelligence._news_cache.clear()

    def parse(url: str, src: str, tag: str, market: str):
        if src == "CNBC":
            raise RuntimeError("HTTP 503")
        return [_item(f"{src} headline")]

    with patch("app.services.intelligence._parse_rss_feed", side_effect=parse):
        res = intelligence.get_live_news_feed(market="US")
    intelligence._news_cache.clear()
    assert [a["title"] for a in res["articles"]] == ["Yahoo Finance headline"]
    assert res["unavailable_feeds"] == [{"source": "CNBC", "market": "US", "reason": "HTTP 503"}]


def test_parse_raises_on_a_bad_status() -> None:
    from unittest.mock import MagicMock

    client = MagicMock()
    client.__enter__.return_value.get.return_value = MagicMock(status_code=503, text="")
    with patch("app.services.intelligence.httpx.Client", return_value=client), pytest.raises(RuntimeError, match="HTTP 503"):
        intelligence._parse_rss_feed("https://feed", "CNA", "MARKETS", "SGX")


def test_endpoint_matches_its_schema(client) -> None:
    intelligence._news_cache.clear()
    with patch("app.services.intelligence._parse_rss_feed", return_value=[_item("Fed holds rates", tags=["MARKETS", "MACRO"])]):
        res = client.get("/api/v1/market/news?market=US")
    intelligence._news_cache.clear()
    assert res.status_code == 200 and res.json()["unavailable_feeds"] == []
    schema = client.get("/openapi.json").json()["paths"]["/api/v1/market/news"]["get"]["responses"]["200"]
    assert schema["content"]["application/json"]["schema"]["$ref"].endswith("NewsFeedResponse")
