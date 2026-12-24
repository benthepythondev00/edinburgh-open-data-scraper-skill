"""Offline tests for the Edinburgh Open Data Scraper agent skill package."""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKILL_DIR = ROOT / "skills" / "edinburgh-open-data-scraper"
SKILL_MD = SKILL_DIR / "SKILL.md"
SCRIPT = SKILL_DIR / "scripts" / "query_edinburgh_open_data.py"
ACTOR_URL = "https://apify.com/benthepythondev/edinburgh-open-data-scraper"

sys.path.insert(0, str(SKILL_DIR / "scripts"))
sys.path.insert(0, str(ROOT / "scripts"))
import query_edinburgh_open_data as q  # noqa: E402
import generate_snapshot as snap  # noqa: E402

FIELDS = {
    "id", "organization_id", "tags_id", "resources_id", "name",
    "organization_name", "tags_name", "resources_name", "title",
    "organization_title", "url", "resources_url", "description",
    "resources_description", "source", "scraped_at",
}


class FrontmatterTests(unittest.TestCase):
    def setUp(self):
        self.text = SKILL_MD.read_text(encoding="utf-8")
        m = re.match(r"^---\n(.*?)\n---\n(.*)$", self.text, re.S)
        self.assertIsNotNone(m, "SKILL.md must start with YAML frontmatter")
        self.meta = {}
        for line in m.group(1).splitlines():
            key, _, value = line.partition(":")
            self.meta[key.strip()] = value.strip()
        self.body = m.group(2)

    def test_name_format(self):
        self.assertEqual(self.meta.get("name"), "edinburgh-open-data-scraper")
        self.assertRegex(self.meta["name"], r"^[a-z0-9]+(-[a-z0-9]+)*$")
        self.assertLessEqual(len(self.meta["name"]), 64)

    def test_description(self):
        desc = self.meta.get("description", "")
        self.assertTrue(20 <= len(desc) <= 1024, len(desc))
        self.assertNotIn(": ", desc, "unquoted YAML plain scalar cannot contain ': '")
        for word in ("Edinburgh Open Data", "SmartDublin", "Apify Actor", "CKAN"):
            self.assertIn(word, desc)
        self.assertIn("not an Edinburgh endpoint", desc)

    def test_frontmatter_is_yaml_safe(self):
        front = self.text.split("---\n", 2)[1]
        for line in front.splitlines():
            if not line.strip():
                continue
            value = line.split(":", 1)[1].strip()
            if value.startswith(("'", '"')):
                continue
            self.assertNotIn(": ", value, f"frontmatter needs quoting: {line[:80]}")

    def test_license(self):
        self.assertEqual(self.meta.get("license"), "MIT")

    def test_progressive_disclosure(self):
        self.assertLess(len(self.text.splitlines()), 220)
        for ref in ("references/actor-inputs.md", "references/output-fields.md",
                    "references/smartdublin-ckan.md", "examples/real-sample-output.json",
                    "examples/input-cycle.json", "examples/input-catalogue.json"):
            self.assertIn(ref, self.body)

    def test_public_prose_hygiene(self):
        for path in [
            SKILL_MD, ROOT / "README.md", ROOT / "llms.txt",
            SKILL_DIR / "references" / "actor-inputs.md",
            SKILL_DIR / "references" / "output-fields.md",
            SKILL_DIR / "references" / "smartdublin-ckan.md",
            SKILL_DIR / "examples" / "input-cycle.json",
            SKILL_DIR / "examples" / "input-catalogue.json",
        ]:
            text = path.read_text(encoding="utf-8")
            self.assertNotIn("\u2014", text, f"em dash in {path.name}")
            self.assertNotIn("\u2013", text, f"en dash in {path.name}")
            lower = text.lower()
            for bad in ("github.io", "stripe.com", "gumroad", "rapidapi", "paypal.com",
                        "api.market", "whop.com"):
                self.assertNotIn(bad, lower, f"{bad} in {path.name}")

    def test_attribution_and_cost(self):
        self.assertIn(ACTOR_URL, self.text)
        self.assertIn("FREE", self.text)
        self.assertIn("0.0025", self.text)
        self.assertIn("maxTotalChargeUsd", self.text)
        self.assertIn("maxResults", self.text)
        self.assertIn("2026-10-19", self.text)

    def test_documented_source_mismatch(self):
        refs = (SKILL_DIR / "references" / "actor-inputs.md").read_text(encoding="utf-8")
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        llms = (ROOT / "llms.txt").read_text(encoding="utf-8")
        for text in (self.body, refs, readme, llms):
            self.assertIn("SmartDublin", text)
            self.assertIn("Edinburgh Open Data", text)
            self.assertIn("938", text)
        for text in (self.body, refs, readme):
            self.assertIn("data.smartdublin.ie", text)
            self.assertIn("no matching records", text)
        self.assertIn("package_search", refs)

    def test_documented_field_traps(self):
        refs = (SKILL_DIR / "references" / "output-fields.md").read_text(encoding="utf-8")
        for needle in ("organization.description", "resources.0.url", "tags.0.name",
                       "resources.0.description", "no_results", "license_title"):
            self.assertIn(needle, refs)
        self.assertIn("organization.description", self.body)
        self.assertIn("notes", self.body)
        self.assertIn("no_results", self.body)


class ScriptTests(unittest.TestCase):
    def args(self, **over):
        base = dict(
            max_results=10, scan_all=False, query="", organization="", tag="",
            dataset_name="", max_charge_usd=None, timeout=300, token=None,
            dry_run=True, output=None,
        )
        base.update(over)
        return argparse.Namespace(**base)

    def test_payload_and_validation(self):
        self.assertEqual(q.build_payload(self.args()), {"query": "", "maxResults": 10})
        self.assertEqual(q.build_payload(self.args(max_results=1))["maxResults"], 1)
        self.assertEqual(q.build_payload(self.args(max_results=1000))["maxResults"], 1000)
        self.assertEqual(q.build_payload(self.args(query="cycle", max_results=5)),
                         {"query": "", "maxResults": 5})
        self.assertEqual(q.build_payload(self.args(scan_all=True, max_results=3)),
                         {"query": "", "maxResults": 1000})
        with self.assertRaises(ValueError):
            q.build_payload(self.args(max_results=0))
        with self.assertRaises(ValueError):
            q.build_payload(self.args(max_results=1001))

    def test_cost_cap(self):
        self.assertEqual(q.legacy_estimate({"maxResults": 5}), 0.01255)
        self.assertEqual(q.legacy_estimate({"maxResults": 938}), 2.34505)
        self.assertEqual(q.cost_cap({"maxResults": 10}, None), 0.02505)
        self.assertEqual(q.cost_cap({"maxResults": 1}, None), 0.00255)
        self.assertEqual(q.cost_cap({"maxResults": 1000}, None), 2.50005)
        self.assertEqual(q.cost_cap({"maxResults": 10}, 0.25), 0.25)
        with self.assertRaises(ValueError):
            q.cost_cap({"maxResults": 10}, 0)
        with self.assertRaises(ValueError):
            q.cost_cap({"maxResults": 10}, -1)

    def test_dry_run_cli(self):
        proc = subprocess.run(
            [sys.executable, str(SCRIPT), "--max-results", "5", "--dry-run"],
            capture_output=True, text=True, check=True,
        )
        out = json.loads(proc.stdout)
        self.assertTrue(out["dry_run"])
        self.assertEqual(out["body"], {"query": "", "maxResults": 5})
        self.assertEqual(out["live_pricing_model"], "FREE")
        self.assertEqual(out["current_event_charge_usd"], 0.0)
        self.assertEqual(out["legacy_ppe_estimate_usd"], 0.01255)
        self.assertEqual(out["max_total_charge_usd"], 0.01255)
        self.assertNotIn("APIFY_TOKEN=", proc.stdout)
        self.assertNotIn("Bearer ey", proc.stdout)
        self.assertIn("data.smartdublin.ie", out["note"])
        self.assertIn("FREE", out["note"])

        proc = subprocess.run(
            [sys.executable, str(SCRIPT), "--max-results", "3", "--query", "cycle",
             "--organization", "dublin-city-council", "--tag", "transport",
             "--dataset-name", "cycle", "--dry-run"],
            capture_output=True, text=True, check=True,
        )
        out = json.loads(proc.stdout)
        self.assertEqual(out["body"], {"query": "", "maxResults": 3})
        self.assertEqual(out["max_total_charge_usd"], 0.00755)
        self.assertEqual(out["local_filters"], {
            "query": "cycle",
            "organization": "dublin-city-council",
            "tag": "transport",
            "dataset_name": "cycle",
        })

        proc = subprocess.run(
            [sys.executable, str(SCRIPT), "--scan-all", "--query", "cycle", "--dry-run"],
            capture_output=True, text=True, check=True,
        )
        out = json.loads(proc.stdout)
        self.assertEqual(out["body"], {"query": "", "maxResults": 1000})
        self.assertEqual(out["max_total_charge_usd"], 2.50005)
        self.assertEqual(out["local_filters"]["query"], "cycle")

    def test_invalid_max_results_cli(self):
        for bad in ("0", "1001"):
            proc = subprocess.run(
                [sys.executable, str(SCRIPT), "--max-results", bad, "--dry-run"],
                capture_output=True, text=True,
            )
            self.assertEqual(proc.returncode, 2)
            self.assertIn("between 1 and 1000", proc.stderr)

    def test_missing_token_exits_2(self):
        env = {k: v for k, v in os.environ.items() if k != "APIFY_TOKEN"}
        proc = subprocess.run(
            [sys.executable, str(SCRIPT), "--max-results", "1"],
            capture_output=True, text=True, env=env,
        )
        self.assertEqual(proc.returncode, 2)
        self.assertIn("APIFY_TOKEN", proc.stderr)

    def test_local_filters(self):
        rows = [
            {"id": "eb3c5fcb", "name": "dublin-public-cycle-parking-facilities",
             "title": "Dublin Public Cycle Parking Facilities",
             "organization_name": "dublin-city-council",
             "organization_title": "Dublin City Council",
             "description": "The authority responsible for local government in the city of Dublin",
             "tags_name": "Bicycle stand", "resources_name": "dublin-public-cycle-parking-facilities",
             "resources_description": "Public cycle parking infrastructure across Dublin City."},
            {"id": "4997223b", "name": "dublin-economic-monitor",
             "title": "Dublin Economic Monitor DCC",
             "organization_name": "dublin-city-council",
             "organization_title": "Dublin City Council",
             "description": "The authority responsible for local government in the city of Dublin",
             "tags_name": "Business", "resources_name": "Data ESRI KBC Dublin current conditions",
             "resources_description": "Consumer sentiment in Dublin"},
            {"id": "aaaa1111", "name": "regional-weather",
             "title": "Regional Weather Observations",
             "organization_name": "met-eireann", "organization_title": "Met Eireann",
             "description": None, "tags_name": "Weather", "resources_name": None,
             "resources_description": None},
        ]
        self.assertEqual(len(q.local_filters(rows, query="cycle")), 1)
        self.assertEqual(q.local_filters(rows, query="cycle")[0]["name"],
                         "dublin-public-cycle-parking-facilities")
        self.assertEqual(len(q.local_filters(rows, query="dublin")), 2)
        self.assertEqual(len(q.local_filters(rows, query="weather")), 1)
        self.assertEqual(len(q.local_filters(rows, organization="dublin-city-council")), 2)
        self.assertEqual(len(q.local_filters(rows, organization="Dublin City Council")), 2)
        self.assertEqual(len(q.local_filters(rows, organization="met eireann")), 1)
        self.assertEqual(len(q.local_filters(rows, tag="business")), 1)
        self.assertEqual(len(q.local_filters(rows, tag="bicycle")), 1)
        self.assertEqual(len(q.local_filters(rows, dataset_name="dublin-economic")), 1)
        self.assertEqual(len(q.local_filters(rows, dataset_name="4997223b")), 1)
        self.assertEqual(len(q.local_filters(rows, dataset_name="eb3c5fcb")), 1)
        self.assertEqual(
            len(q.local_filters(rows, query="dublin", tag="business")), 1
        )
        self.assertEqual(q.local_filters(rows, query="nonexistent"), [])


class BundleTests(unittest.TestCase):
    def test_snapshot_contract(self):
        data = json.loads((ROOT / "data" / "actor.json").read_text(encoding="utf-8"))
        self.assertEqual(data["actor"], "benthepythondev/edinburgh-open-data-scraper")
        self.assertEqual(data["store_url"], ACTOR_URL)
        self.assertEqual(data["actor_id"], "A7AcdnPEEIyNuelDL")
        self.assertEqual(data["pricing_model"], "FREE")
        self.assertEqual(data["pricing_effective_since"], "2026-10-19T00:00:00.000Z")
        self.assertEqual(data["pricing_events"], [])

    def test_select_pricing_prefers_effective_record(self):
        import datetime as dt
        infos = [
            {"pricingModel": "PAY_PER_EVENT", "startedAt": "2026-07-28T11:59:28.000Z"},
            {"pricingModel": "FREE", "startedAt": "2026-10-19T00:00:00.000Z"},
            {"pricingModel": "PAY_PER_EVENT", "startedAt": "2027-01-01T00:00:00.000Z"},
        ]
        now = dt.datetime(2026, 12, 24, tzinfo=dt.timezone.utc)
        self.assertEqual(snap.select_pricing(infos, now=now)["pricingModel"], "FREE")
        future_only = [infos[2]]
        self.assertEqual(snap.select_pricing(future_only, now=now)["pricingModel"], "PAY_PER_EVENT")

    def test_sample_output(self):
        rows = json.loads(
            (SKILL_DIR / "examples" / "real-sample-output.json").read_text(encoding="utf-8")
        )
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[0]["name"], "dublin-public-cycle-parking-facilities")
        self.assertEqual(rows[1]["name"], "dublin-economic-monitor")
        for row in rows:
            self.assertEqual(set(row.keys()), FIELDS)
            self.assertEqual(row["organization_name"], "dublin-city-council")
            self.assertEqual(row["organization_title"], "Dublin City Council")
            self.assertEqual(row["source"], "Edinburgh Open Data")
            self.assertEqual(row["description"],
                             "The authority responsible for local government in the city of Dublin")
            self.assertTrue(row["resources_url"].startswith("https://data.smartdublin.ie/"))
            self.assertTrue(row["scraped_at"].endswith("+00:00"))
        self.assertEqual(rows[0]["title"], "Dublin Public Cycle Parking Facilities")
        self.assertEqual(rows[0]["tags_name"], "Bicycle stand")
        self.assertEqual(rows[1]["title"], "Dublin Economic Monitor DCC")
        self.assertEqual(rows[1]["tags_name"], "Business")
        self.assertEqual(rows[1]["resources_name"], "Data ESRI KBC Dublin current conditions")
        self.assertTrue(rows[1]["resources_url"].endswith("esri-kbc-dublin-current-conditions.csv"))

    def test_input_examples(self):
        cycle = json.loads((SKILL_DIR / "examples" / "input-cycle.json").read_text(encoding="utf-8"))
        catalogue = json.loads((SKILL_DIR / "examples" / "input-catalogue.json").read_text(encoding="utf-8"))
        self.assertEqual(cycle, {"query": "cycle", "maxResults": 5})
        self.assertEqual(catalogue, {"query": "", "maxResults": 10})

    def test_docs_install_and_links(self):
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        llms = (ROOT / "llms.txt").read_text(encoding="utf-8")
        for text in (readme, llms):
            self.assertIn("npx skills add benthepythondev00/edinburgh-open-data-scraper-skill", text)
            self.assertIn(ACTOR_URL, text)
            self.assertIn("mcp.apify.com/?tools=benthepythondev/edinburgh-open-data-scraper", text)

    def test_no_prohibited_links_in_bundle(self):
        bad = ("github.io", "stripe.com", "gumroad.com", "rapidapi.com", "paypal.com",
               "api.market", "whop.com")
        for path in ROOT.rglob("*"):
            if not path.is_file() or "tests" in path.parts or path.suffix == ".pyc":
                continue
            text = path.read_text(encoding="utf-8", errors="ignore").lower()
            for needle in bad:
                self.assertNotIn(needle, text, f"{needle} in {path.relative_to(ROOT)}")


if __name__ == "__main__":
    unittest.main()
