#!/usr/bin/env python3
"""
content-decay — find pages bleeding search traffic, and fix them by enriching.

Feed it a Google Search Console **compare export** (Performance → set a
Compare date range → Pages tab → Export CSV) and it flags every page whose
clicks/impressions are decaying, ranks them by lost traffic, and — unlike
every "content pruning" tool — recommends how to ENRICH each page.
Deleting and noindexing content you already earned rankings with is how you
teach Google your site is shrinking. Decay is a signal to invest, not cut.

Also accepts two single-period exports via --current/--previous.

Zero dependencies. Standard library only.

Usage:
    python3 content_decay.py gsc-compare-pages.csv
    python3 content_decay.py gsc-compare-pages.csv --min-clicks 10 --json
    python3 content_decay.py --current now.csv --previous before.csv

MIT License. https://github.com/seoprocheck/content-decay
"""
from __future__ import annotations

import argparse
import csv
import json
import sys

__version__ = "1.0.0"


# ---------------------------------------------------------------------------
# CSV parsing — tolerant of GSC's varying header wording
# ---------------------------------------------------------------------------
def _norm(s: str) -> str:
    return s.strip().lower().replace("﻿", "")


def _find_col(headers: list[str], *needles: str) -> int | None:
    """Return index of the first header containing ALL needles."""
    for i, h in enumerate(headers):
        hn = _norm(h)
        if all(n in hn for n in needles):
            return i
    return None


def parse_compare_csv(path: str) -> list[dict]:
    """Parse a GSC compare export: one key column + Last/Previous metric pairs."""
    with open(path, encoding="utf-8-sig", newline="") as fh:
        rows = list(csv.reader(fh))
    if not rows:
        raise SystemExit(f"error: {path} is empty")
    headers = rows[0]

    key_i = _find_col(headers, "page")
    if key_i is None:
        key_i = _find_col(headers, "quer")  # queries export works too
    if key_i is None:
        key_i = 0

    cl_cur = _find_col(headers, "last", "click") or _find_col(headers, "current", "click")
    cl_prev = _find_col(headers, "previous", "click") or _find_col(headers, "prior", "click")
    im_cur = _find_col(headers, "last", "impression") or _find_col(headers, "current", "impression")
    im_prev = _find_col(headers, "previous", "impression") or _find_col(headers, "prior", "impression")

    if cl_cur is None or cl_prev is None:
        raise SystemExit(
            "error: this doesn't look like a COMPARE export (need 'Last … Clicks' and "
            "'Previous … Clicks' columns).\nIn GSC: Performance → Date: Compare → "
            "Pages tab → Export. Or pass two single exports with --current/--previous."
        )

    out = []
    for r in rows[1:]:
        if len(r) <= key_i or not r[key_i].strip():
            continue
        def num(i):
            if i is None or i >= len(r):
                return 0.0
            try:
                return float(r[i].replace(",", "").replace("%", "") or 0)
            except ValueError:
                return 0.0
        out.append({
            "key": r[key_i].strip(),
            "clicks_now": num(cl_cur), "clicks_before": num(cl_prev),
            "impr_now": num(im_cur), "impr_before": num(im_prev),
        })
    return out


def parse_single_csv(path: str) -> dict[str, dict]:
    """Parse a single-period export into {page: {clicks, impressions}}."""
    with open(path, encoding="utf-8-sig", newline="") as fh:
        rows = list(csv.reader(fh))
    headers = rows[0]
    key_i = _find_col(headers, "page") or _find_col(headers, "quer") or 0
    cl_i = _find_col(headers, "click")
    im_i = _find_col(headers, "impression")
    out = {}
    for r in rows[1:]:
        if len(r) <= key_i or not r[key_i].strip():
            continue
        def num(i):
            if i is None or i >= len(r):
                return 0.0
            try:
                return float(r[i].replace(",", "") or 0)
            except ValueError:
                return 0.0
        out[r[key_i].strip()] = {"clicks": num(cl_i), "impr": num(im_i)}
    return out


def merge_two(cur: dict, prev: dict) -> list[dict]:
    keys = set(cur) | set(prev)
    return [{
        "key": k,
        "clicks_now": cur.get(k, {}).get("clicks", 0.0),
        "clicks_before": prev.get(k, {}).get("clicks", 0.0),
        "impr_now": cur.get(k, {}).get("impr", 0.0),
        "impr_before": prev.get(k, {}).get("impr", 0.0),
    } for k in keys]


# ---------------------------------------------------------------------------
# Decay analysis
# ---------------------------------------------------------------------------
def analyze(rows: list[dict], min_clicks: float) -> list[dict]:
    decayed = []
    for r in rows:
        if r["clicks_before"] < min_clicks:
            continue  # never had meaningful traffic — not decay
        c_delta = r["clicks_now"] - r["clicks_before"]
        c_pct = (c_delta / r["clicks_before"] * 100) if r["clicks_before"] else 0.0
        i_pct = ((r["impr_now"] - r["impr_before"]) / r["impr_before"] * 100) if r["impr_before"] else 0.0
        if c_pct >= -10:  # less than 10% click loss isn't decay
            continue
        # Decay score: weight click loss (what you feel) + impression loss (what's coming)
        score = round(abs(c_pct) * 0.7 + abs(min(i_pct, 0)) * 0.3, 1)
        if c_pct <= -60:
            severity = "severe"
        elif c_pct <= -30:
            severity = "moderate"
        else:
            severity = "early"
        # Diagnosis drives the enrich move
        if i_pct > -10 and c_pct < -25:
            diagnosis = "impressions held, clicks fell → snippet/SERP problem"
            action = ("Rewrite title & meta description against the queries you still rank for; "
                      "add/refresh structured data so the snippet competes again.")
        elif i_pct <= -40:
            diagnosis = "impressions collapsed → relevance/freshness loss"
            action = ("Substantially update the content: new data, new sections covering "
                      "adjacent questions, updated year references; add internal links from "
                      "your strongest related pages.")
        else:
            diagnosis = "gradual slide → content being out-competed"
            action = ("Enrich beyond competitors: add original data/tables/examples/FAQ, "
                      "expand depth, refresh dates, strengthen internal linking. "
                      "Do NOT prune or noindex — this page already earned equity.")
        decayed.append({
            "page": r["key"],
            "clicks": f"{r['clicks_before']:.0f}→{r['clicks_now']:.0f}",
            "clicks_pct": round(c_pct, 1),
            "impressions_pct": round(i_pct, 1),
            "lost_clicks": round(-c_delta, 1),
            "severity": severity,
            "score": score,
            "diagnosis": diagnosis,
            "enrich_action": action,
        })
    decayed.sort(key=lambda d: -d["lost_clicks"])
    return decayed


class C:
    on = sys.stdout.isatty()
    RED = "\033[31m" if on else ""
    YEL = "\033[33m" if on else ""
    GRN = "\033[32m" if on else ""
    DIM = "\033[2m" if on else ""
    BLD = "\033[1m" if on else ""
    RST = "\033[0m" if on else ""


def print_report(decayed: list[dict], total_rows: int, top: int) -> None:
    print(f"\n{C.BLD}Content Decay Report{C.RST}  {C.DIM}{total_rows} pages analyzed{C.RST}")
    print("=" * 74)
    if not decayed:
        print(f"  {C.GRN}✓ no decaying pages above the threshold — traffic is holding{C.RST}\n")
        return
    sev_c = {"severe": C.RED, "moderate": C.YEL, "early": C.DIM}
    for d in decayed[:top]:
        print(f"\n  {sev_c[d['severity']]}[{d['severity'].upper():<8}]{C.RST} {d['page']}")
        print(f"    clicks {d['clicks']} ({d['clicks_pct']}%) · impressions {d['impressions_pct']}% · "
              f"lost ≈{d['lost_clicks']:.0f} clicks · score {d['score']}")
        print(f"    {C.DIM}{d['diagnosis']}{C.RST}")
        print(f"    → {d['enrich_action']}")
    if len(decayed) > top:
        print(f"\n  {C.DIM}… and {len(decayed) - top} more (use --top {len(decayed)} or --json for all){C.RST}")
    lost = sum(d["lost_clicks"] for d in decayed)
    print("\n" + "-" * 74)
    print(f"  {len(decayed)} decaying page(s) · ≈{lost:.0f} clicks lost vs previous period")
    print(f"  {C.BLD}Remedy: enrich, don't prune.{C.RST} Every one of these pages already ranks — "
          f"add substance, don't delete equity.\n")


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="content-decay",
                                description="Find decaying pages in GSC exports and get enrich-first fixes.")
    p.add_argument("compare_csv", nargs="?", help="GSC compare export (Pages or Queries tab)")
    p.add_argument("--current", help="single-period export for the recent window")
    p.add_argument("--previous", help="single-period export for the earlier window")
    p.add_argument("--min-clicks", type=float, default=5,
                   help="ignore pages with fewer clicks than this in the previous period (default 5)")
    p.add_argument("--top", type=int, default=15, help="rows to print (default 15)")
    p.add_argument("--json", action="store_true", help="machine-readable output")
    p.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    args = p.parse_args(argv)

    if args.compare_csv:
        rows = parse_compare_csv(args.compare_csv)
    elif args.current and args.previous:
        rows = merge_two(parse_single_csv(args.current), parse_single_csv(args.previous))
    else:
        p.error("pass a compare export CSV, or both --current and --previous")

    decayed = analyze(rows, args.min_clicks)
    if args.json:
        print(json.dumps({"pages_analyzed": len(rows), "decaying": decayed}, indent=2))
    else:
        print_report(decayed, len(rows), args.top)
    return 1 if decayed else 0


if __name__ == "__main__":
    raise SystemExit(main())
