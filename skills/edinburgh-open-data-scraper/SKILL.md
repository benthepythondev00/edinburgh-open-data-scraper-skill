---
name: edinburgh-open-data-scraper
description: Query the SmartDublin CKAN open-data catalogue through the Edinburgh Open Data Scraper Apify Actor and return structured dataset metadata rows with dataset ID, slug, title, organization, first tag, first resource URL and description, source and timestamp. Read the data source warning first. The live build queries data.smartdublin.ie (Dublin City Council and Irish regional datasets), not an Edinburgh endpoint, even though the source field reads Edinburgh Open Data. Use for SmartDublin catalogue inventories, Dublin open-data discovery, metadata exports, CKAN dataset ID lookups and scheduled dataset monitoring.
license: MIT
---

# Edinburgh Open Data Scraper

## What this skill does

Edinburgh Open Data Scraper reads the public SmartDublin CKAN catalogue through the [Edinburgh Open Data Scraper Apify Actor](https://apify.com/benthepythondev/edinburgh-open-data-scraper) and returns one flat row per dataset: `id`, `organization_id`, `tags_id`, `resources_id`, `name`, `organization_name`, `tags_name`, `resources_name`, `title`, `organization_title`, `url`, `resources_url`, `description`, `resources_description`, `source` and `scraped_at`.

**Data source warning (checked 2026-12-24):** the live Actor build 1.0.1 requests `https://data.smartdublin.ie/api/3/action/package_search`, so returned rows describe Dublin City Council and Irish regional datasets while every row carries `source: "Edinburgh Open Data"`. The Actor name, README and source label say Edinburgh; the upstream endpoint and the rows are SmartDublin. Check `organization_name` and `name` on every row before presenting results as Edinburgh data. If the Actor is re-pointed later, the inputs and fields stay the same; re-check the row values.

Use it when a task needs SmartDublin dataset metadata: dataset titles, slugs, owning organizations, first tag, first resource link, organization description, first resource description and stable CKAN IDs. It returns catalogue metadata only, not the observations inside a dataset.

## Output fields

| Field | Type | Meaning | Example |
| --- | --- | --- | --- |
| `id` | string | CKAN package UUID | `eb3c5fcb-5df4-4993-bf3a-c07afea32397` |
| `organization_id` | string or null | Organization UUID | `6f614fbd-3e03-4494-a3d8-e7cf27ee5662` |
| `tags_id` | string or null | First tag UUID | `36fd32df-a576-4171-8dee-cf6c8cc4cb15` |
| `resources_id` | string or null | First resource UUID | `ed21ae1e-2512-41bc-8160-7e4a204e4bd9` |
| `name` | string | Dataset slug | `dublin-economic-monitor` |
| `organization_name` | string or null | Organization slug | `dublin-city-council` |
| `tags_name` | string or null | First tag display name | `Business` |
| `resources_name` | string or null | First resource name | `Data ESRI KBC Dublin current conditions` |
| `title` | string | Dataset title | `Dublin Economic Monitor DCC` |
| `organization_title` | string or null | Organization title | `Dublin City Council` |
| `url` | string or null | CKAN package URL, often an external landing page | `https://www.dublineconomy.ie/` |
| `resources_url` | string or null | First resource URL | `https://data.smartdublin.ie/...csv` |
| `description` | string or null | Organization description, not dataset notes | `The authority responsible for local government in the city of Dublin` |
| `resources_description` | string or null | First resource description | `Consumer sentiment in Dublin` |
| `source` | string | Constant `Edinburgh Open Data` | `Edinburgh Open Data` |
| `scraped_at` | string | ISO 8601 UTC extraction timestamp | `2026-12-24T02:06:15.597042+00:00` |

Full source paths, null rules and dropped fields are in [references/output-fields.md](references/output-fields.md).

## Setup

1. Get an Apify API token from [Apify Console](https://console.apify.com/account/integrations) and export it as `APIFY_TOKEN`, or sign in with the Apify CLI (`apify login`).
2. Install this skill:

```bash
npx skills add benthepythondev00/edinburgh-open-data-scraper-skill --skill edinburgh-open-data-scraper -y
```

3. Or connect to the Actor directly through the Apify MCP server:

`https://mcp.apify.com/?tools=benthepythondev/edinburgh-open-data-scraper`

## Cost rule

Checked against the live Apify Store pricing record on 2026-12-24: the Actor is **FREE** to use (`pricingModel: FREE` since `2026-10-19T00:00:00Z`). No per-result or start event is charged; you pay only for normal Apify platform usage, which is included in the Apify plan usage and gets cheaper on higher plans.

Pricing history and documents disagree with the live state, so do not quote the README price:

- `2026-07-28` to `2026-10-19`: `PAY_PER_EVENT`, `$0.00005` Actor Start plus `$0.0025` per saved result on the Free plan (`$0.00225` Bronze, `$0.002125` Silver, `$0.002` Gold, `$0.001875` Platinum, `$0.00175` Diamond). The Actor README still repeats this old rate.
- Since `2026-10-19`: `FREE`. The live Actor page Pricing section reads "Pay per usage: This Actor is paid per platform usage. The Actor is free to use, and you only pay for the Apify platform usage."

The bundled CLI sets `maxTotalChargeUsd` to the legacy per-result ceiling (`maxResults * $0.0025 + $0.00005`, so `$0.01255` for 5 rows and `$2.50005` for 1,000 rows). That is only a ceiling: under current FREE pricing the event charge is `$0`, and the cap protects you if pay-per-event pricing returns. Re-check the Actor page before a large run. A zero-match run fails after fetching and pushes no row; it is currently free apart from platform usage.

## Verified limits and traps

Checked on 2026-12-24 against live build 1.0.1 (`Mmt99zQXNWIyBKv1w`), the live Store record, four live Actor runs and the SmartDublin API:

1. **The live build scrapes SmartDublin, not Edinburgh.** The source sends `GET https://data.smartdublin.ie/api/3/action/package_search?rows=<maxResults>`, and live rows read `Dublin Public Cycle Parking Facilities` / `dublin-city-council` with `source: "Edinburgh Open Data"`. Do not report these rows as Edinburgh data.
2. **`query` is a client-side filter over one page, not an upstream search.** The Actor fetches the first `maxResults` catalogue rows, then filters them on `name`, `title`, `notes`, `description` and `id`. It never sends `q` to CKAN. A query that matches none of the fetched rows fails the run (HTTP 400, `Edinburgh Open Data returned no matching records. Check the input filters and try again.`) and pushes no row. Send `query: ""` and filter locally, or use `--scan-all` in the bundled CLI.
3. **`description` is the organization description.** The Actor maps `description` from `organization.description` and `resources_description` from `resources.0.description`. The dataset `notes` text is used only inside the `query` filter and is never returned. Fetch `package_show` for dataset notes.
4. **Only the first tag and first resource are kept.** `tags_id`, `tags_name`, `resources_id`, `resources_name`, `resources_url` and `resources_description` all come from index `0`. A dataset with 12 resources returns only the first one.
5. **`maxResults` runs 1 to 1000, default 3.** The schema allows 1 to 1000; the Actor clamps values into that range. On 2026-12-24 SmartDublin returned all 938 catalogue rows for `rows=1000`, so a 1000-row run covers the current whole catalogue. There is no offset input; for more than 1000 rows or server-side search, call CKAN directly with `start` and `q` (see [references/smartdublin-ckan.md](references/smartdublin-ckan.md)).
6. **Empty results fail.** Zero matching rows raises a runtime error, marks the run `FAILED` and leaves an empty dataset. There is no `no_results` sentinel row.
7. **HTML and whitespace are cleaned.** Strings pass through `html.unescape`, tag stripping for `text/html` fragments and whitespace collapse. Missing values are `null`, never guessed; rows with only `source` and `scraped_at` are dropped.
8. **`url` and `resources_url` differ.** `url` is the CKAN package URL (often an external publisher page); `resources_url` is the first resource link (CSV, GeoJSON, WMS, ZIP and so on). Resource format is not returned.
9. **Retries cover transient failures only.** Up to 4 attempts on HTTP 408, 425, 429, 500, 502, 503 and 504 plus transport errors, with a 90 second request timeout and 2, 4 and 6 second waits. A failed response after retries raises `Edinburgh Open Data did not return a usable response after retries.`
10. **Licences are not returned.** CKAN exposes `license_id` and `license_title` on each package (the sampled cycle dataset was `cc-by`, `Creative Commons Attribution`), but the Actor drops them. Read the licence with `package_show` or the dataset page before redistributing rows.
11. **The `source` field is a constant.** Every row says `Edinburgh Open Data` regardless of the actual upstream endpoint. Use `organization_name`, `name` and `resources_url` to identify the real publisher.
12. **The README contradicts the live pricing and source.** The live README says Edinburgh Open Data and repeats `$0.0025` per result. Trust the live Store pricing record and the returned rows over the README prose.

## Quick start with the bundled script

The script uses only the Python standard library.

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

Search the whole current catalogue locally (fetches up to 1000 rows) and filter:

```bash
python3 skills/edinburgh-open-data-scraper/scripts/query_edinburgh_open_data.py \
  --scan-all --organization dublin-city-council --tag transport
```

The CLI always sends `query: ""` to the Actor and applies `--query`, `--organization`, `--tag` and `--dataset-name` locally, so it never triggers the empty-run failure. Other flags: `--max-results` (1 to 1000, default 10), `--max-charge-usd`, `--timeout` (default 300), `--token`, `--output`, `--dry-run`. Run `--help` for the full list.

`--query` searches title, name, organization, descriptions, tag and resource name. `--organization` matches `organization_name` or `organization_title`. `--tag` matches the returned first tag only. `--dataset-name` matches `name` or `id`. Local filters inspect rows the Actor returned and do not narrow the upstream request.

## Actor inputs

The Actor reads two optional keys (see [references/actor-inputs.md](references/actor-inputs.md)):

| Key | Type | Default | Notes |
| --- | --- | --- | --- |
| `query` | string | `""` | Client-side case-insensitive filter over `name`, `title`, `notes`, `description` and `id` on the fetched page only. Empty string is safest; non-matching values fail the run. |
| `maxResults` | integer | `3` | Clamped to 1 through 1000. Sent as CKAN `rows` and caps rows written. No offset. |

Direct synchronous API example:

```bash
curl -sS -X POST \
  "https://api.apify.com/v2/acts/benthepythondev~edinburgh-open-data-scraper/run-sync-get-dataset-items?timeout=300&maxTotalChargeUsd=0.01255" \
  -H "Authorization: Bearer $APIFY_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"query":"","maxResults":5}'
```

`maxTotalChargeUsd` goes in the URL query string, never in the JSON body.

## Workflow

1. Decide whether SmartDublin metadata is actually what the task needs. If the task asks for Edinburgh datasets, do not use this Actor while the live build points at `data.smartdublin.ie`; report the mismatch.
2. State the live pricing state and keep a charge cap. Under FREE pricing there is no per-result event charge.
3. Send `query: ""` and a `maxResults` of at most 1000. Use `--scan-all` when the filter must cover the full catalogue (938 datasets on 2026-12-24).
4. Filter locally by title, organization, tag or dataset slug. Inspect `organization_name` and `name` to confirm the publisher.
5. Keep `id` (UUID) and `name` (slug) for deduplication and CKAN `package_show` lookups. For full tag, resource and licence lists, call `https://data.smartdublin.ie/api/3/action/package_show?id=<name>`.
6. For monitoring, save an Apify Task with `{"query":"","maxResults":1000}` and diff `name`, `title`, `organization_name` and `resources_url` between runs.

## References

- [references/actor-inputs.md](references/actor-inputs.md): input keys, CKAN request mapping, retries, pricing history, live run table and error behavior.
- [references/output-fields.md](references/output-fields.md): all 16 fields with CKAN source paths, null and cleaning rules, omitted fields and sample rows.
- [references/smartdublin-ckan.md](references/smartdublin-ckan.md): SmartDublin CKAN endpoints, search and paging parameters, dataset and resource URLs, licence fields, monitoring recipe and scope limits.
- [examples/input-cycle.json](examples/input-cycle.json): Actor input with a verified client-side query.
- [examples/input-catalogue.json](examples/input-catalogue.json): small catalogue request.
- [examples/real-sample-output.json](examples/real-sample-output.json): two rows returned by live run `OmvoiuAbXdApqwj7H` on 2026-12-24.

## Attribution

Built by Ben ([benthepythondev on Apify](https://apify.com/benthepythondev)). Live Actor, pricing and input schema: [Edinburgh Open Data Scraper on Apify](https://apify.com/benthepythondev/edinburgh-open-data-scraper). Related Apify Actors: [Dublin Open Data Scraper](https://apify.com/benthepythondev/dublin-open-data-scraper), [Ireland Open Data Scraper](https://apify.com/benthepythondev/ireland-open-data-scraper), [UK Data.gov Datasets Scraper](https://apify.com/benthepythondev/uk-data-gov-datasets-scraper), [Brussels Open Data Scraper](https://apify.com/benthepythondev/brussels-open-data-scraper).
