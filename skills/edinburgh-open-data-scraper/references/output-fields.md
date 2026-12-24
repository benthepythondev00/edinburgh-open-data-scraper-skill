# Output fields

Every dataset from the SmartDublin CKAN catalogue is one JSON object in the default dataset. String values are cleaned of HTML tags, HTML entities and extra whitespace; missing values are `null`. The live build 1.0.1 reads `data.smartdublin.ie` and still sets `source` to `Edinburgh Open Data`.

| Field | Type | CKAN source path | Notes |
| --- | --- | --- | --- |
| `id` | string | `id` | CKAN package UUID |
| `organization_id` | string or null | `organization.id` | Organization UUID |
| `tags_id` | string or null | `tags.0.id` | First tag UUID only |
| `resources_id` | string or null | `resources.0.id` | First resource UUID only |
| `name` | string | `name` | Dataset slug, e.g. `dublin-economic-monitor` |
| `organization_name` | string or null | `organization.name` | Organization slug, e.g. `dublin-city-council` |
| `tags_name` | string or null | `tags.0.name` | First tag display name, e.g. `Business` |
| `resources_name` | string or null | `resources.0.name` | First resource name |
| `title` | string | `title` | Dataset title |
| `organization_title` | string or null | `organization.title` | Organization display name, e.g. `Dublin City Council` |
| `url` | string or null | `url` | CKAN package URL, often an external landing page |
| `resources_url` | string or null | `resources.0.url` | First resource URL (CSV, GeoJSON, WMS, download and so on) |
| `description` | string or null | `organization.description` | Organization description, not dataset notes |
| `resources_description` | string or null | `resources.0.description` | First resource description |
| `source` | string | constant | Always `Edinburgh Open Data` regardless of upstream |
| `scraped_at` | string | generated | ISO 8601 UTC timestamp for the run |

## Cleaning rules

The Actor's `clean()` helper runs on every value: it unescapes HTML entities, strips tags when both `<` and `>` are present (using `lxml.html`), replaces non-breaking spaces and collapses whitespace. Values that are dicts, lists, booleans or numbers pass through unchanged. A row is kept only when at least one field besides `source` and `scraped_at` is non-empty.

## Fields the Actor does not return

The CKAN `package_search` result for each dataset also contains `notes` (dataset description), `tags` (all tags), `resources` (all resources with format, mimetype, size and URLs), `license_id`, `license_title`, `license_url`, `metadata_created`, `metadata_modified`, `groups`, `num_resources`, `num_tags`, `update_frequency`, `year_updated`, `version`, `author`, `maintainer` and `state`. The Actor maps only the 16 fields in the table and drops the rest, so a dataset with 12 resources returns only the first resource's name and URL, and the licence is never included.

The `query` input is checked against `notes` but `notes` is not part of the output. Read it with `package_show`.

## Empty results

A run with zero matching rows fails and pushes no row. There is no `no_results` sentinel object. A failure to read the response also pushes no row. Check the run status and log before treating an empty dataset as a successful zero-match search.

## Sample rows

[../examples/real-sample-output.json](../examples/real-sample-output.json) contains two rows from live run `OmvoiuAbXdApqwj7H` on 2026-12-24 with `{"query":"","maxResults":2}`: `Dublin Public Cycle Parking Facilities` (`dublin-public-cycle-parking-facilities`, `dublin-city-council`, first tag `Bicycle stand`) and `Dublin Economic Monitor DCC` (`dublin-economic-monitor`, `dublin-city-council`, first tag `Business`, first resource `Data ESRI KBC Dublin current conditions`, resource URL ending `esri-kbc-dublin-current-conditions.csv`).
