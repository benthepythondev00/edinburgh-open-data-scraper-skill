#!/usr/bin/env python3
"""Fetch the public Apify Store metadata and write or check data/actor.json."""
from __future__ import annotations

import argparse
import datetime as dt
import json
import pathlib
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "actor.json"
API_URL = "https://api.apify.com/v2/acts/benthepythondev~edinburgh-open-data-scraper"
ACTOR_URL = "https://apify.com/benthepythondev/edinburgh-open-data-scraper"
PLANS = ("FREE", "BRONZE", "SILVER", "GOLD", "PLATINUM", "DIAMOND")


def parse_ts(value: str | None) -> dt.datetime | None:
    if not value:
        return None
    return dt.datetime.fromisoformat(value.replace("Z", "+00:00"))


def select_pricing(pricing_infos: list, now: dt.datetime | None = None) -> dict:
    """Pick the newest pricing record already in effect (or the newest overall)."""
    now = now or dt.datetime.now(dt.timezone.utc)
    entries = [p for p in pricing_infos or [] if isinstance(p, dict)]
    if not entries:
        return {}
    dated = sorted(
        entries,
        key=lambda p: parse_ts(p.get("startedAt")) or parse_ts(p.get("createdAt")) or dt.datetime.min.replace(tzinfo=dt.timezone.utc),
    )
    active = [p for p in dated if (parse_ts(p.get("startedAt")) or now) <= now]
    return (active or dated)[-1]


def event_tiers(ev: dict) -> dict:
    tiers = {}
    raw = ev.get("eventTieredPricingUsd") or {}
    for plan in PLANS:
        if plan in raw and raw[plan].get("tieredEventPriceUsd") is not None:
            tiers[plan] = raw[plan]["tieredEventPriceUsd"]
    return tiers


def fetch_actor() -> dict:
    req = urllib.request.Request(
        API_URL,
        headers={"User-Agent": "edinburgh-open-data-scraper-skill/1.0", "X-IE-Probe": "1"},
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        data = json.load(resp)["data"]

    effective = select_pricing(data.get("pricingInfos") or [])
    model = effective.get("pricingModel") or "UNKNOWN"
    events = []
    if model == "PAY_PER_EVENT":
        charge_events = (effective.get("pricingPerEvent") or {}).get("actorChargeEvents") or {}
        for name in sorted(charge_events):
            ev = charge_events[name]
            tiers = event_tiers(ev)
            events.append({
                "event": name,
                "price_usd": tiers.get("FREE"),
                "title": ev.get("eventTitle"),
                "tiers_usd": tiers,
            })

    stats = data.get("stats") or {}
    return {
        "actor": "benthepythondev/edinburgh-open-data-scraper",
        "actor_id": data.get("id"),
        "name": data.get("name"),
        "title": data.get("title"),
        "description": data.get("description"),
        "categories": data.get("categories") or [],
        "store_url": ACTOR_URL,
        "markdown_url": ACTOR_URL + ".md",
        "mcp_url": "https://mcp.apify.com/?tools=benthepythondev/edinburgh-open-data-scraper",
        "pricing_model": model,
        "pricing_effective_since": effective.get("startedAt"),
        "pricing_events": events,
        "stats": {
            "total_runs": stats.get("totalRuns"),
            "total_users": stats.get("totalUsers"),
            "total_users_30_days": stats.get("totalUsers30Days"),
        },
        "generated_from": API_URL,
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--write", action="store_true")
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    snapshot = fetch_actor()
    text = json.dumps(snapshot, indent=2, ensure_ascii=False) + "\n"
    if args.check:
        if not OUT.is_file():
            print("missing data/actor.json")
            return 1
        current = json.loads(OUT.read_text(encoding="utf-8"))
        keys = (
            "actor", "actor_id", "name", "title", "description", "categories",
            "store_url", "markdown_url", "mcp_url", "pricing_model",
            "pricing_effective_since", "pricing_events",
        )
        for key in keys:
            if current.get(key) != snapshot[key]:
                print(f"drift in {key}: committed={current.get(key)!r} live={snapshot[key]!r}")
                return 1
        prices = {e["event"]: e["price_usd"] for e in snapshot["pricing_events"]}
        print(
            f"ok: {snapshot['title']} matches the committed snapshot "
            f"({snapshot['actor_id']}, pricing {snapshot['pricing_model']}, events {prices})"
        )
        return 0
    if args.write:
        OUT.parent.mkdir(parents=True, exist_ok=True)
        OUT.write_text(text, encoding="utf-8")
        print(f"wrote {OUT}")
        return 0
    print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
