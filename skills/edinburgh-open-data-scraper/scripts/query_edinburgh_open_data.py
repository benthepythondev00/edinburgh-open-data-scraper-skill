#!/usr/bin/env python3
"""Run the Edinburgh Open Data Scraper Apify Actor from the command line.

Standard library only. Prints dataset rows as JSON. Use --dry-run to see the
exact request, live pricing state and charge cap without making a call. The
Actor's live build reads data.smartdublin.ie, so rows describe the SmartDublin
CKAN catalogue even though every row carries source "Edinburgh Open Data".

The query input is always sent empty and local filters (--query,
--organization, --tag, --dataset-name) run after the paid Actor call. Use
--scan-all to fetch up to 1000 rows (the whole current SmartDublin catalogue)
and filter the full page locally.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request

ACTOR = "benthepythondev~edinburgh-open-data-scraper"
API_BASE = "https://api.apify.com/v2"
# Live Store pricing checked 2026-12-24: FREE since 2026-10-19 (only Apify
# platform usage). The earlier PAY_PER_EVENT schedule is superseded, but the
# CLI still computes a conservative maxTotalChargeUsd cap from that rate so a
# price revert cannot bill more than expected, and the Actor README still
# shows the old per-result price.
LIVE_PRICING_MODEL = "FREE"
LIVE_PRICING_SINCE = "2026-10-19"
PRICE_PER_RESULT_USD = 0.0025
START_PRICE_USD = 0.00005
MAX_RESULTS_LIMIT = 1000


def build_payload(args: argparse.Namespace) -> dict:
    max_results = MAX_RESULTS_LIMIT if args.scan_all else args.max_results
    if not 1 <= max_results <= MAX_RESULTS_LIMIT:
        raise ValueError(
            f"--max-results must be between 1 and {MAX_RESULTS_LIMIT} "
            "(the Actor clamps maxResults to 1 through 1000)"
        )
    # query stays empty: the Actor filters only the fetched page client-side and
    # fails the run when a non-empty query matches none of those rows.
    return {"query": "", "maxResults": max_results}


def legacy_estimate(payload: dict) -> float:
    return round(payload["maxResults"] * PRICE_PER_RESULT_USD + START_PRICE_USD, 5)


def cost_cap(payload: dict, max_charge_usd: float | None) -> float:
    if max_charge_usd is not None:
        if max_charge_usd <= 0:
            raise ValueError("--max-charge-usd must be greater than 0")
        return round(max_charge_usd, 5)
    return round(max(START_PRICE_USD, legacy_estimate(payload)), 5)


def _contains(value, needle: str) -> bool:
    if value is None:
        return False
    if isinstance(value, list):
        return any(needle in str(item).lower() for item in value)
    return needle in str(value).lower()


def local_filters(rows: list, query: str = "", organization: str = "",
                  tag: str = "", dataset_name: str = "") -> list:
    q = (query or "").strip().lower()
    org = (organization or "").strip().lower()
    tg = (tag or "").strip().lower()
    dn = (dataset_name or "").strip().lower()
    kept = []
    for row in rows:
        if q:
            haystack = " ".join(
                str(row.get(field) or "")
                for field in (
                    "title", "name", "organization_name", "organization_title",
                    "description", "resources_name", "resources_description",
                    "tags_name", "id",
                )
            )
            if q not in haystack.lower():
                continue
        if org and not (_contains(row.get("organization_name"), org)
                        or _contains(row.get("organization_title"), org)):
            continue
        if tg and not _contains(row.get("tags_name"), tg):
            continue
        if dn and not (_contains(row.get("name"), dn) or _contains(row.get("id"), dn)):
            continue
        kept.append(row)
    return kept


def run_request(payload: dict, cap: float, timeout: int, token: str,
                base: str = API_BASE) -> list:
    query = urllib.parse.urlencode({"timeout": timeout, "maxTotalChargeUsd": cap})
    url = f"{base}/acts/{ACTOR}/run-sync-get-dataset-items?{query}"
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        method="POST",
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
            "User-Agent": "edinburgh-open-data-scraper-skill/1.0",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout + 30) as resp:
            body = resp.read().decode("utf-8")
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", "replace")[:600]
        raise RuntimeError(f"Apify API HTTP {exc.code}: {detail}") from exc
    except urllib.error.URLError as exc:
        raise RuntimeError(f"Apify API request failed: {exc.reason}") from exc
    data = json.loads(body) if body.strip() else []
    if not isinstance(data, list):
        raise RuntimeError(f"unexpected Apify response: {body[:400]}")
    return data


def parse_args(argv: list[str]) -> argparse.Namespace:
    p = argparse.ArgumentParser(
        description="Run the Edinburgh Open Data Scraper Apify Actor and print JSON rows.",
        epilog=(
            "Live pricing checked 2026-12-24 is FREE (since 2026-10-19): only Apify "
            "platform usage applies. The Actor's live build reads data.smartdublin.ie, "
            "so rows describe the SmartDublin CKAN catalogue. query is sent empty and "
            "filtered locally so the Actor never fails on a client-side filter miss. A "
            "run with zero rows fails without pushing a row."
        ),
    )
    p.add_argument("--max-results", type=int, default=10,
                   help="Maximum catalogue rows to request (1-1000, default 10).")
    p.add_argument("--scan-all", action="store_true",
                   help="Fetch up to 1000 rows (the whole current SmartDublin catalogue) and filter locally.")
    p.add_argument("--query", default="",
                   help="Local filter: keep rows whose title, name, organization, descriptions, tag or resource name contains this text.")
    p.add_argument("--organization", default="",
                   help="Local filter: keep rows whose organization slug or title contains this text, e.g. 'dublin-city-council'.")
    p.add_argument("--tag", default="",
                   help="Local filter: keep rows whose returned first tag contains this text, e.g. 'transport'.")
    p.add_argument("--dataset-name", default="",
                   help="Local filter: keep rows whose dataset slug or CKAN UUID contains this text.")
    p.add_argument("--max-charge-usd", type=float,
                   help="Explicit maxTotalChargeUsd cap. Default is maxResults * $0.0025 + $0.00005 (legacy ceiling).")
    p.add_argument("--timeout", type=int, default=300,
                   help="Apify run timeout in seconds (default 300).")
    p.add_argument("--token", default=None,
                   help="Apify API token. Defaults to the APIFY_TOKEN environment variable.")
    p.add_argument("--dry-run", action="store_true",
                   help="Print the request body, pricing state and cap without calling Apify.")
    p.add_argument("--output", default=None,
                   help="Write the returned JSON rows to this file.")
    return p.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(sys.argv[1:] if argv is None else argv)
    try:
        payload = build_payload(args)
        cap = cost_cap(payload, args.max_charge_usd)
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    if args.dry_run:
        print(json.dumps({
            "dry_run": True,
            "actor": ACTOR,
            "body": payload,
            "live_pricing_model": LIVE_PRICING_MODEL,
            "live_pricing_since": LIVE_PRICING_SINCE,
            "current_event_charge_usd": 0.0,
            "legacy_ppe_estimate_usd": legacy_estimate(payload),
            "max_total_charge_usd": cap,
            "local_filters": {
                "query": (args.query or "").strip(),
                "organization": (args.organization or "").strip(),
                "tag": (args.tag or "").strip(),
                "dataset_name": (args.dataset_name or "").strip(),
            },
            "note": (
                "Live Store pricing checked 2026-12-24 is FREE since 2026-10-19: only "
                "Apify platform usage applies and no per-result event is charged. The "
                "earlier PAY_PER_EVENT price (2026-07-28: $0.0025 per result plus "
                "$0.00005 start on the Free plan) is superseded; the Actor README still "
                "shows it. maxTotalChargeUsd uses that legacy ceiling so a price revert "
                "cannot bill more than expected. query is sent empty because the Actor "
                "filters only the first maxResults rows client-side and fails the run "
                "when none match. The live build reads data.smartdublin.ie, so rows "
                "describe SmartDublin datasets with source Edinburgh Open Data. A run "
                "with zero rows fails without pushing a row."
            ),
        }, indent=2))
        return 0

    token = args.token or os.environ.get("APIFY_TOKEN")
    if not token:
        print("error: set APIFY_TOKEN or pass --token", file=sys.stderr)
        return 2
    try:
        rows = run_request(payload, cap, args.timeout, token)
    except RuntimeError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    rows = local_filters(rows, args.query, args.organization, args.tag, args.dataset_name)
    text = json.dumps(rows, indent=2, ensure_ascii=False)
    if args.output:
        with open(args.output, "w", encoding="utf-8") as fh:
            fh.write(text + "\n")
        print(f"wrote {len(rows)} rows to {args.output}", file=sys.stderr)
    else:
        print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
