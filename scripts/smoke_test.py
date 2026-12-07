"""Six-ticker smoke test (rebuild plan, working rule 4).

Opens the stock page for AAPL, NVDA, D05.SI, ES3.SI, BBCA.JK and GOTO.JK and checks four things:
  1. the right company name (as the API reports it),
  2. a currency symbol that matches the listing,
  3. no other company's text,
  4. no console errors.

Run against a local or staging deployment:
    python scripts/smoke_test.py --base-url http://localhost:3000 --api-url http://localhost:8000
Exits non-zero if any check fails.

For a Vercel preview behind Deployment Protection, set VERCEL_AUTOMATION_BYPASS_SECRET;
it is sent as the x-vercel-protection-bypass header on every request.
"""

import argparse
import json
import os
import sys
import urllib.request

from playwright.sync_api import sync_playwright

TICKERS = ["AAPL", "NVDA", "D05.SI", "ES3.SI", "BBCA.JK", "GOTO.JK"]


def listing_symbol(ticker: str) -> str:
    if ticker.endswith(".JK"):
        return "Rp"
    if ticker.endswith(".SI"):
        return "S$"
    return "$"


BYPASS_HEADERS = (
    {"x-vercel-protection-bypass": os.environ["VERCEL_AUTOMATION_BYPASS_SECRET"]}
    if os.environ.get("VERCEL_AUTOMATION_BYPASS_SECRET")
    else {}
)


def company_name(api_url: str, ticker: str) -> str:
    req = urllib.request.Request(f"{api_url}/api/v1/stocks/{ticker}/quote", headers=BYPASS_HEADERS)
    with urllib.request.urlopen(req, timeout=20) as resp:
        body, final_url, status = resp.read(), resp.geturl(), resp.status
    try:
        return json.loads(body)["company_name"]
    except ValueError:
        sys.exit(
            f"{req.full_url} did not return JSON: HTTP {status} from {final_url.split('?')[0]} "
            f"(got {body[:60]!r}). "
            "If this is a protected Vercel preview, set VERCEL_AUTOMATION_BYPASS_SECRET."
        )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--base-url", default="http://localhost:3000")
    parser.add_argument("--api-url", default="http://localhost:8000")
    parser.add_argument("--channel", default=None, help="Use an installed browser instead of Playwright's, e.g. msedge or chrome")
    args = parser.parse_args()

    names = {t: company_name(args.api_url, t) for t in TICKERS}
    failures: list[str] = []

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True, channel=args.channel)
        context = browser.new_context(viewport={"width": 1440, "height": 900}, extra_http_headers=BYPASS_HEADERS)
        # Show prices in each listing's own currency so the symbol check is meaningful.
        context.add_init_script(
            "localStorage.setItem('stockpulse-ui-store', JSON.stringify({state: {displayCurrency: 'NATIVE'}, version: 0}))"
        )

        for ticker in TICKERS:
            page = context.new_page()
            errors: list[str] = []
            page.on("console", lambda msg, errs=errors: errs.append(msg.text) if msg.type == "error" else None)
            page.on("pageerror", lambda exc, errs=errors: errs.append(str(exc)))
            # The console only says "status of 500"; record which request it was.
            page.on(
                "response",
                lambda r, errs=errors: errs.append(f"HTTP {r.status} {r.request.method} {r.url.split('?')[0]}")
                if r.status >= 400
                else None,
            )

            page.goto(f"{args.base_url}/stocks/{ticker}", wait_until="networkidle")
            page.wait_for_timeout(1500)
            text = page.inner_text("main") if page.locator("main").count() else page.inner_text("body")

            checks = {
                f"company name '{names[ticker]}'": names[ticker] in text,
                f"currency symbol '{listing_symbol(ticker)}'": listing_symbol(ticker) in text,
            }
            for other, other_name in names.items():
                if other != ticker:
                    checks[f"no text from {other} ('{other_name}')"] = other_name not in text
            checks["no console errors"] = not errors

            for label, ok in checks.items():
                print(f"  [{'OK' if ok else 'FAIL'}] {ticker}: {label}")
                if not ok:
                    failures.append(f"{ticker}: {label}")
            if errors:
                for err in errors[:12]:
                    print(f"         console: {err[:200]}")
            page.close()

        browser.close()

    print(f"\n{len(failures)} failure(s)" if failures else "\nAll smoke checks passed")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
