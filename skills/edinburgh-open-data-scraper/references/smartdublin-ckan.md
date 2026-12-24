# SmartDublin CKAN API notes

The live build 1.0.1 of the Actor reads SmartDublin at `https://data.smartdublin.ie/`. SmartDublin runs CKAN; the catalogue API is public and needs no key, login or cookie. Despite the Actor name and `source` label, no Edinburgh endpoint is called.

## Catalogue search endpoint

`GET https://data.smartdublin.ie/api/3/action/package_search`

- `rows` sets the page size. The Actor sends `maxResults` here. `rows=1000` returned all 938 catalogue rows on 2026-12-24; `rows=100`, `rows=5` and `rows=1` also answered HTTP 200.
- `start` skips rows for paging. The Actor does not expose it; call the endpoint directly for pages past the first `maxResults`.
- `q` is the server-side full-text search. The Actor does not send it. `q=cycle&rows=2` returned `count: 66` on 2026-12-24. Use `q` directly when you need a true catalogue search instead of the Actor's first-page client filter.
- The response envelope is `{"success": true, "result": {"count": 938, "results": [...], "facets": {...}, "search_facets": {...}}}`. `result.count` is the full match count, not the page size.
- The single-package endpoint is `https://data.smartdublin.ie/api/3/action/package_show?id=<name-or-uuid>`. `id=dublin-public-cycle-parking-facilities` and `id=dublin-economic-monitor` both answered HTTP 200. It returns full `notes`, all `tags`, all `resources` and licence fields the Actor drops.

## Dataset and resource URLs

- Dataset page: `https://data.smartdublin.ie/dataset/<name>`. The cycle parking dataset page answered HTTP 200 on 2026-12-24.
- Resource URLs are returned as `resources_url` (first resource) and resource names as `resources_name`. They point to CSV, GeoJSON, WMS, ZIP or download endpoints under `data.smartdublin.ie` or the publishing organization's site.
- `url` is the CKAN package URL field, which is often an external landing page such as `https://www.dublineconomy.ie/` rather than a CKAN URL.

## Licences and reuse

CKAN packages carry `license_id`, `license_title` and `license_url`; the Actor drops all three. The sampled cycle parking dataset carried `license_id: cc-by`, `license_title: Creative Commons Attribution`, `license_url: http://www.opendefinition.org/licenses/cc-by`. `package_show` exposes the same fields.

Read the licence on `package_show` before redistributing rows. Keep the dataset link and attribution, and check the publisher's own notice for datasets that point to an external source.

## Scope limits

- The Actor returns catalogue metadata only. It does not download or parse dataset observations.
- `description` is the organization description; `notes` (the dataset description) is never returned.
- Only the first tag and first resource are returned. A dataset with many tags or resources loses the rest.
- The Actor returns the first `maxResults` rows (up to 1000) in portal order and has no offset or server-side search input. For a true search or a full paged sweep, call CKAN directly with `q` and `start`.
- The `source` field is the constant `Edinburgh Open Data` on every row. Identify the real publisher from `organization_name`, `name` and `resources_url`.
- Upstream records change and disappear. Keep `id` and `name` and re-check on a schedule when reconciling a stored copy.

## Monitoring recipe

Save an Apify Task with `{"query":"","maxResults":1000}` and run it on a schedule. Diff `name`, `title`, `organization_name`, `tags_name` and `resources_url` between runs, and keep `id` as the stable key. That run covers the whole 938-dataset catalogue as of 2026-12-24. Under FREE pricing the event charge is `$0`; only platform usage applies.
