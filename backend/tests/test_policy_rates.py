"""D3: BI-Rate and SORA are live, or entered by hand with source and date, or not connected with a reason."""

from unittest.mock import MagicMock, patch

from app.services import intelligence

BI_PAGE = """<table><thead><tr><th>No</th><th>Tanggal</th><th>BI-Rate</th></tr></thead><tbody>
<tr class="table-body-om"><td scope="row" class="text-center">1 </td>
<td class="text-center">18 November 2026</td> <td class="text-center">6,00 %</td></tr>
<tr><td>2 </td><td class="text-center">21 Oktober 2026</td><td class="text-center">5,75 %</td></tr></tbody></table>"""


def _client_returning(resp: MagicMock) -> MagicMock:
    client = MagicMock()
    client.__enter__.return_value.get.return_value = resp
    return client


def test_bi_rate_is_read_from_the_latest_row_of_bis_table() -> None:
    resp = MagicMock(status_code=200, text=BI_PAGE)
    with patch("app.services.intelligence.httpx.Client", return_value=_client_returning(resp)):
        bi = intelligence._fetch_bi_rate()
    assert (bi["value_pct"], bi["as_of"], bi["status"]) == (6.0, "2026-11-18", "connected")


def test_bi_rate_falls_back_to_the_hand_entered_rate_labelled_manual() -> None:
    resp = MagicMock(status_code=403, text="")
    with patch("app.services.intelligence.httpx.Client", return_value=_client_returning(resp)):
        bi = intelligence._fetch_bi_rate()
    assert bi["status"] == "manual" and "by hand" in bi["source"] and "403" in bi["reason"]
    assert bi["as_of"] == "2026-11-18" and bi["source_url"].startswith("https://www.bi.go.id/")


def test_sora_is_not_connected_with_a_reason_when_mas_serves_its_maintenance_page() -> None:
    resp = MagicMock(status_code=200, headers={"content-type": "text/html"})
    with patch("app.services.intelligence.httpx.Client", return_value=_client_returning(resp)):
        mas = intelligence._fetch_mas_sora()
    assert mas["sora_pct"] is None and "maintenance" in mas["reason"]
    row = intelligence._central_banks(("SGX",), None, mas, None)[0]
    assert row["status"] == "not_connected" and row["value_pct"] is None and row["reason"] == mas["reason"]


def test_bi_row_carries_status_and_reason() -> None:
    bi = {"value_pct": 6.0, "as_of": "2026-11-18", "source": "Bank Indonesia (entered by hand)",
          "status": "manual", "reason": "BI-Rate page request failed: ConnectTimeout"}
    row = intelligence._central_banks(("IDX",), None, None, bi)[0]
    assert (row["value_pct"], row["status"], row["as_of"]) == (6.0, "manual", "2026-11-18")
