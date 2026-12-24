# Actor inputs

The [Edinburgh Open Data Scraper Actor](https://apify.com/benthepythondev/edinburgh-open-data-scraper) reads two optional input keys. Values outside the limits are clamped by the Actor before the request is sent.

| Key | Type | Default | Limit or behavior |
| --- | --- | --- | --- |
| `query` | string | `""` | Client-side filter over top-level `name`, `title`, `notes`, `description` and `id` on each returned row. It is applied after the CKAN page is fetched and never reaches the upstream API. A non-empty value matching none of the fetched rows fails the run with `Edinburgh Open Data returned no matching records. Check the input filters and try again.` Send `query: ""` and filter locally. |
| `maxResults` | integer | `3` | Clamped to 1 through 1000 in the Actor and sent as CKAN `rows`. SmartDublin returned all 938 catalogue rows for `rows=1000` on 2026-12-24, so 1000 covers the whole current catalogue. The schema maximum is 1000. No offset input exists. |

## Request mapping

- Endpoint: `GET https://data.smartdublin.ie/api/3/action/package_search?rows=<maxResults>`. The README says Edinburgh Open Data; the live build 1.0.1 (`Mmt99zQXNWIyBKv1w`) calls SmartDublin.
- The Actor sends a descriptive user agent (`benthepythondev Apify Actor/1.0`) and retries HTTP 408, 425, 429, 500, 502, 503 and 504 plus transport errors up to 4 attempts with a 90 second request timeout and 2, 4 and 6 second waits.
- Rows come from `result.results`. Each row is normalized with the field map in [output-fields.md](output-fields.md).
- Only two keys are read. Extra input keys are ignored.
- `query` is compared case-insensitively against the rendered `name`, `title`, `notes`, `description` and `id` of each fetched row. Since `query` runs after `rows=<maxResults>` limits the fetch, the filter only sees the first `maxResults` catalogue rows in portal order.
- Source constant: every row gets `source: "Edinburgh Open Data"` and an ISO 8601 UTC `scraped_at` timestamp.

## Cost and pricing history

| Period | Model | Free-plan event price |
| --- | --- | --- |
| `2026-07-28T11:59:28Z` to `2026-10-19T00:00:00Z` | `PAY_PER_EVENT` | `$0.00005` Actor Start (512 MB) plus `$0.0025` per result; Bronze `$0.00225`, Silver `$0.002125`, Gold `$0.002`, Platinum `$0.001875`, Diamond `$0.00175` |
| Since `2026-10-19T00:00:00Z` | `FREE` | No event charge; only normal Apify platform usage |

Live Store pricing on 2026-12-24 returns `pricingModel: FREE` as the latest entry in `pricingInfos`. The live page Pricing section reads "Pay per usage: This Actor is paid per platform usage. The Actor is free to use, and you only pay for the Apify platform usage." The README still shows the superseded `$0.0025` per-result text.

`maxTotalChargeUsd` is a URL query parameter, never a body field. The bundled CLI defaults it to the legacy ceiling `maxResults * $0.0025 + $0.00005`:

| `maxResults` | Legacy ceiling | Current FREE event charge |
| --- | --- | --- |
| 3 | `$0.00755` | `$0` |
| 5 | `$0.01255` | `$0` |
| 10 | `$0.02505` | `$0` |
| 100 | `$0.25005` | `$0` |
| 938 | `$2.34505` | `$0` |
| 1000 | `$2.50005` | `$0` |

The ceiling only protects against a return to pay-per-event pricing. On the current FREE record the event charge is `$0`.

## Observed run behavior (2026-12-24, build 1.0.1)

| Input | Result | Notes |
| --- | --- | --- |
| `{"query":"","maxResults":2}` | HTTP 201, 2 rows, about 3.5 seconds | Run `OmvoiuAbXdApqwj7H`; rows `dublin-public-cycle-parking-facilities` and `dublin-economic-monitor` |
| `{"query":"cycle","maxResults":5}` | HTTP 201, 2 rows, about 4.2 seconds | Run `U2JLD7TMawKmMFHNv`; matches only the first 5 catalogue rows then filters client-side |
| `{"query":"cycle","maxResults":5}` with CLI | 2 rows | CLI sends `query: ""` and filters locally |
| `{"query":"zzzzqqqnoresult9988","maxResults":3}` | HTTP 400, run `FAILED` | Run `585o6QmAmEqWRTyHR`; log: `Edinburgh Open Data returned no matching records. Check the input filters and try again.`; empty dataset, no sentinel row |

## Direct API call

The synchronous endpoint returns dataset rows directly:

```bash
curl -sS -X POST \
  "https://api.apify.com/v2/acts/benthepythondev~edinburgh-open-data-scraper/run-sync-get-dataset-items?timeout=300&maxTotalChargeUsd=0.01255" \
  -H "Authorization: Bearer $APIFY_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"query":"","maxResults":5}'
```

## Errors and empty results

- An upstream failure after retries raises `Edinburgh Open Data did not return a usable response after retries.` and produces no rows.
- A non-empty `query` matching no fetched row raises `Edinburgh Open Data returned no matching records. Check the input filters and try again.` The dataset is empty and the run is marked `FAILED` (the synchronous endpoint answers HTTP 400 with `{"error":{"type":"run-failed",...}}`).
- A successful upstream call whose rows are all dropped by the client filter raises the same empty-result error.
- The Actor does not push a `no_results` sentinel row. Treat a failed run and an empty dataset as the same "nothing matched" outcome.
- Under current FREE pricing a failed run bills no event charge, only platform usage.
