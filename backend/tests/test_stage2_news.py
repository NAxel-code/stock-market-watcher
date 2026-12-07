"""P10: headlines come without the publisher's name tacked on (it is already in `source`)."""

from unittest.mock import MagicMock, patch

from app.services import intelligence

RSS = """<?xml version="1.0"?><rss><channel>
<item><title>DBS posts record profit - The Business Times</title><link>https://x/1</link>
<pubDate>Tue, 08 Dec 2026 01:00:00 GMT</pubDate><source url="https://bt">The Business Times</source></item>
<item><title>STI ends higher | CNA</title><link>https://x/2</link><pubDate>Tue, 08 Dec 2026 02:00:00 GMT</pubDate></item>
<item><title>Banks - a sector view - Reuters</title><link>https://x/3</link>
<pubDate>Tue, 08 Dec 2026 03:00:00 GMT</pubDate><source>Reuters</source></item>
</channel></rss>"""


def test_publisher_name_is_stripped_from_titles() -> None:
    client = MagicMock()
    client.__enter__.return_value.get.return_value = MagicMock(status_code=200, content=RSS.encode(), text=RSS)
    with patch("app.services.intelligence.httpx.Client", return_value=client):
        items = intelligence._parse_rss_feed("https://feed", "CNA", "MARKETS", "SGX")
    assert [i["title"] for i in items] == ["DBS posts record profit", "STI ends higher", "Banks - a sector view"]
    assert [i["source"] for i in items] == ["The Business Times", "CNA", "Reuters"]
