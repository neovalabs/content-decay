<h1 align="center">content-decay</h1>

<p align="center">
  <strong>Find pages that are losing Google clicks, from a Search Console export.</strong>
</p>

<p align="center">
  <img alt="Python 3.8+" src="https://img.shields.io/badge/python-3.8%2B-blue">
  <img alt="Zero dependencies" src="https://img.shields.io/badge/dependencies-0-brightgreen">
  <img alt="License: MIT" src="https://img.shields.io/badge/license-MIT-black">
</p>

---

It reads a Search Console compare export, lists every page whose clicks fell more than 10%, sorts them by clicks lost, and suggests what to update on each. The suggestions are about improving pages, not deleting or noindexing them.

No API keys. You need Python and the CSV.

## Input

1. Search Console, **Performance**
2. Date filter, **Compare**, for example *last 3 months vs previous period*
3. **Export**, **CSV**, then use the `Pages.csv` file from the download

The column names need to say "Last" or "Current" and "Previous" or "Prior". A custom date comparison with dates as column names won't be read.

## Usage

```bash
python3 content_decay.py gsc-compare-pages.csv
python3 content_decay.py gsc-compare-pages.csv --min-clicks 10 --top 30
python3 content_decay.py gsc-compare-pages.csv --json          # JSON output
python3 content_decay.py --current now.csv --previous before.csv   # two single exports
```

| Flag | Default | What it does |
|---|---|---|
| `--min-clicks` | 5 | Skips pages with fewer clicks than this in the previous period |
| `--top` | 15 | Pages shown in the text report |
| `--json` | off | JSON output |
| `--current`, `--previous` | | Two single-period exports instead of a compare export |
| `--version` | | Prints the version |

The exit code is 1 when any page has decayed.

To try it on the bundled sample:

```bash
python3 content_decay.py fixtures/sample-compare-pages.csv
```

One of the pages in that report:

```
  [SEVERE  ] https://example.com/best-olive-oil/
    clicks 450→120 (-73.3%) · impressions -6.2% · lost ≈330 clicks · score 53.2
    impressions held, clicks fell: look at the snippet and the SERP
    → Rewrite the title and meta description for the queries the page still ranks for, and check its structured data.
```

## Severity and diagnosis

Severity is **severe** at 60% or more of clicks lost, **moderate** at 30% or more, and **early** above 10%.

| Pattern | Diagnosis | Suggestion |
|---|---|---|
| Impressions down less than 10%, clicks down more than 25% | Look at the snippet and the SERP | Rewrite the title and meta description, check structured data |
| Impressions down 40% or more | The page ranks lower or for fewer queries | Update the content with new data and sections, add internal links |
| Anything else | Clicks and impressions are both slipping | Add original data, examples or tables, update old parts, add internal links |

It also works on the **Queries** export.

## Limits

- The diagnosis uses clicks and impressions only. It doesn't read position, and it doesn't check seasonality, AI Overviews or other SERP changes, any of which can cause the same pattern.
- The Search Console interface exports up to 1,000 rows. With two single exports, a page missing from one is counted as zero there.
- Changing a page's date without updating the content won't fix anything.

## License

MIT license. Made by [Neova Labs](https://neovalabs.net), first published by [SEO ProCheck](https://seoprocheck.com).
