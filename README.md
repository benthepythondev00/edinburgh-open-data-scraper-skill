# Edinburgh Open Data Scraper: Agent Skill (SKILL.md) for coding agents

Edinburgh Open Data Scraper is an Apify Actor that reads the public SmartDublin CKAN catalogue (`data.smartdublin.ie`) through the `package_search` endpoint and returns one structured row per dataset with dataset ID, slug, title, organization, first tag, first resource URL and description, source and timestamp. This repository packages it as a portable agent skill (`skills/edinburgh-open-data-scraper/SKILL.md`) so Claude Code, Cursor, Codex, Gemini CLI and other agents that load Agent Skills can inspect the catalogue and build dataset inventories without writing CKAN client code.

**Read the data source warning first:** the live Actor build 1.0.1 calls `data.smartdublin.ie`, so rows describe Dublin City Council and Irish regional datasets even though the title and `source` field say Edinburgh. The skill documents this mismatch and tells agents to check `organization_name` and `name` before treating rows as Edinburgh data. If the Actor is re-pointed later, the fields and inputs stay the same.

The skill teaches an agent when to use the Actor, which two input keys it reads, why the `query` input fails on a miss, what a run costs today, and what was verified on the live build. The bundled Python script uses only the standard library, prints JSON rows, filters results locally by text, organization, tag or dataset slug, can scan the whole catalogue in one run, and can write rows to a file.

## Install

```bash
npx skills add benthepythondev00/edinburgh-open-data-scraper-skill --skill edinburgh-open-data-scraper -y
```

Requires an Apify API token in `APIFY_TOKEN` for live runs. A dry run needs no token.

## Quick start

```bash
export APIFY_TOKEN=...
python3 skills/edinburgh-open-data-scraper/scripts/query_edinburgh_open_data.py \
  --max-results 10 --query dublin
```

Preview the exact request, pricing state and charge cap without spending:

```bash
python3 skills/edinburgh-open-data-scraper/scripts/query_edinburgh_open_data.py \
  --max-results 10 --query dublin --dry-run
```

Search the whole current catalogue locally (up to 1000 rows) and filter:

```bash
python3 skills/edinburgh-open-data-scraper/scripts/query_edinburgh_open_data.py \
  --scan-all --organization dublin-city-council --tag transport
```

Pricing checked on the live Store record on 2026-12-24 is FREE since `2026-10-19T00:00:00Z`: no per-result or start event is charged, only normal Apify platform usage. The earlier `PAY_PER_EVENT` schedule from `2026-07-28` (`$0.0025` per result plus `$0.00005` start on the Free plan, lower on paid plans) is superseded, though the Actor README still repeats that old price. The bundled CLI sets `maxTotalChargeUsd` to the legacy ceiling (`maxResults * $0.0025 + $0.00005`) as a no-cost guard in case pay-per-event pricing returns. A run with zero rows fails and pushes no row.

## What is inside

| File | Contents |
| --- | --- |
| [skills/edinburgh-open-data-scraper/SKILL.md](skills/edinburgh-open-data-scraper/SKILL.md) | Skill instructions with YAML frontmatter (`name`, `description`, `license`) and progressive disclosure to references. |
| [skills/edinburgh-open-data-scraper/scripts/query_edinburgh_open_data.py](skills/edinburgh-open-data-scraper/scripts/query_edinburgh_open_data.py) | Standard-library CLI: validates the 1 to 1000 limit, sends `query: ""`, computes the conservative cap, calls the Apify REST API, applies local filters (`--query`, `--organization`, `--tag`, `--dataset-name`) and prints or saves JSON rows. Supports `--scan-all` to fetch up to 1000 rows. |
| [skills/edinburgh-open-data-scraper/references/actor-inputs.md](skills/edinburgh-open-data-scraper/references/actor-inputs.md) | Actor input keys, CKAN request mapping, retries, pricing history, live run table and error behavior. |
| [skills/edinburgh-open-data-scraper/references/output-fields.md](skills/edinburgh-open-data-scraper/references/output-fields.md) | All 16 output fields with CKAN source paths, cleaning rules, dropped fields and empty-run behavior. |
| [skills/edinburgh-open-data-scraper/references/smartdublin-ckan.md](skills/edinburgh-open-data-scraper/references/smartdublin-ckan.md) | SmartDublin CKAN endpoints, `q`/`rows`/`start` parameters, dataset URLs, licence fields, monitoring recipe and scope limits. |
| [skills/edinburgh-open-data-scraper/examples/real-sample-output.json](skills/edinburgh-open-data-scraper/examples/real-sample-output.json) | Two rows returned by live run `OmvoiuAbXdApqwj7H` on 2026-12-24. |
| [scripts/generate_snapshot.py](scripts/generate_snapshot.py) | Refreshes `data/actor.json` from the public Apify Store API and fails on drift with `--check`. |
| [tests/test_skill.py](tests/test_skill.py) | Offline checks for frontmatter, links, script mapping, cost caps, local filters, snapshot consistency and sample rows. |

## Data source and limits

The live Actor build 1.0.1 calls `GET https://data.smartdublin.ie/api/3/action/package_search?rows=<maxResults>`. The endpoint needs no API key and returned `count: 938` on 2026-12-24. Behaviors worth knowing before you rely on a result:

- **Source mismatch:** every row describes a SmartDublin dataset (for example `Dublin Public Cycle Parking Facilities`, `dublin-city-council`) while `source` is the constant `Edinburgh Open Data`. Do not report rows as Edinburgh data while the live build points at SmartDublin.
- **`query` is a client-side filter over one page:** the Actor fetches the first `maxResults` rows, then filters them on `name`, `title`, `notes`, `description` and `id`. It never sends `q` to CKAN. A query that matches none of the fetched rows fails the run with `Edinburgh Open Data returned no matching records. Check the input filters and try again.` Send `query: ""` and filter locally, or use `--scan-all`.
- **`description` is the organization description**, not the dataset `notes`; `notes` is never returned.
- **Only the first tag and first resource are kept.** A dataset with many resources returns only the first resource's name, URL and description.
- **`maxResults` 1 to 1000, default 3.** SmartDublin returned all 938 rows for `rows=1000` on 2026-12-24. There is no offset input; use CKAN `start` and `q` directly for deeper pages or true search.
- **Zero rows fail:** no `no_results` sentinel row is pushed.
- **Licences are dropped:** read `license_id` and `license_title` with `package_show` before redistributing rows.

## Verify locally

```bash
python3 -m unittest discover -s tests -v
python3 scripts/generate_snapshot.py --check
```

The test suite is offline. `generate_snapshot.py --check` calls the public Apify Store API and confirms the committed metadata still matches the live Actor.

## Attribution and live product

Built and maintained by Ben ([benthepythondev on Apify](https://apify.com/benthepythondev)). Run the Actor, read pricing, or connect it through MCP:

- Actor page: https://apify.com/benthepythondev/edinburgh-open-data-scraper
- MCP endpoint: https://mcp.apify.com/?tools=benthepythondev/edinburgh-open-data-scraper
- Markdown twin: https://apify.com/benthepythondev/edinburgh-open-data-scraper.md

Related Apify Actors: [Dublin Open Data Scraper](https://apify.com/benthepythondev/dublin-open-data-scraper), [Ireland Open Data Scraper](https://apify.com/benthepythondev/ireland-open-data-scraper), [UK Data.gov Datasets Scraper](https://apify.com/benthepythondev/uk-data-gov-datasets-scraper), [Brussels Open Data Scraper](https://apify.com/benthepythondev/brussels-open-data-scraper).

## License

MIT for the skill package and scripts. SmartDublin datasets are published by Dublin City Council and Irish regional bodies through CKAN; each dataset carries its own licence (the sampled cycle parking dataset was `cc-by`, Creative Commons Attribution), so read the licence before redistributing records.
