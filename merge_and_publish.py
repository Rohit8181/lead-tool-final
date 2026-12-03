#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
merge_and_publish.py
====================
Saare computers (shards) ka result jodta hai, LEAD ka faisla karta hai aur final files banata hai.

LEAD ka rule (purani + mobile-friendly nahi + box style, jaisa aapne bataya):
  HOT LEAD       : outdated score >= min_score (65)        YA   box style + mobile-friendly NAHI
  HIGH PRIORITY  : mobile-friendly NAHI aur kam se kam 2 purane signal
                   YA  AI vision ne design purana mana (visual >= 20/30 aur modern-quality kami >= 8/15)
  MEDIUM PRIORITY: mobile-friendly NAHI aur score >= 25      (code se pakki purani nahi, par mobile par toot-ti hai)
  Filters (optional): --box-only, --not-mobile-only

Banne wali files:
   final_all_results.csv        ab tak check hui saari sites (resume ke liye)
   final_hot_leads.csv          is list ki leads (Sheet me jaati hain)
   final_hot_leads_all_time.csv ab tak ki saari leads
   final_not_hot.csv            check hui par lead nahi (Sheet se hatane ke liye)
   final_errors.csv             jo sites khuli nahi / rok di gayi (wajah ke saath)
"""
import argparse, csv, glob, os, sys
from collections import Counter
import urls_io

FIELDS = ["url", "final_url", "status", "outdated_score", "classification", "lead_priority",
          "visual_ui_score", "mobile_score", "content_ux_score", "technology_score", "performance_score",
          "modern_design_quality_score", "overall_design_judgment_score", "box_style_score", "box_style",
          "mobile_responsive", "estimated_design_era", "content_width_px", "content_width_pct_of_screen",
          "side_margins_px", "strong_signals_count", "strong_signals", "top_reasons", "confidence", "error"]
HOT_FIELDS = ["url", "outdated_score", "classification", "lead_priority", "box_style", "box_style_score",
              "mobile_responsive", "content_width_px", "content_width_pct_of_screen", "side_margins_px",
              "strong_signals", "estimated_design_era", "top_reasons", "confidence", "lead_reason"]
GOOD = ("SUCCESS", "PARTIAL")
RANK = {"HOT LEAD": 0, "HIGH PRIORITY": 1, "MEDIUM PRIORITY": 2}


def _f(v, default=0.0):
    try:
        return float(v)
    except (TypeError, ValueError):
        return default


def decide_lead(row, min_score=65, box_only=False, not_mobile_only=False):
    """(tier, reason) ya (None, '') agar lead nahi."""
    if row.get("status") not in GOOD:
        return None, ""
    if row.get("outdated_score") in (None, ""):
        return None, ""
    score = int(_f(row.get("outdated_score")))
    not_mobile = str(row.get("mobile_responsive")).strip().lower() == "false"
    boxed = str(row.get("box_style")).strip().lower() == "true"
    n = int(_f(row.get("strong_signals_count")))
    ai = _f(row.get("confidence")) >= 0.85            # AI vision ne dekha
    tier = reason = None
    if score >= min_score:
        tier, reason = "HOT LEAD", f"outdated score {score} (>= {min_score})"
    elif not_mobile and boxed:
        tier, reason = "HOT LEAD", "box style + mobile-friendly nahi"
    elif not_mobile and n >= 2:
        tier, reason = "HIGH PRIORITY", f"mobile-friendly nahi + {n} purane signal"
    elif ai and (_f(row.get("visual_ui_score")) >= 20 and _f(row.get("modern_design_quality_score")) >= 8):
        tier, reason = "HIGH PRIORITY", (f"AI vision: design purana (visual {int(_f(row.get('visual_ui_score')))}/30, "
                                         f"modern-quality kami {int(_f(row.get('modern_design_quality_score')))}/15)")
    elif ai and score >= 55:
        tier, reason = "HIGH PRIORITY", f"AI vision ne purani mani (score {score})"
    elif not_mobile and score >= 25:
        tier, reason = "MEDIUM PRIORITY", f"mobile-friendly nahi (score {score})"
    if tier is None:
        return None, ""
    if not_mobile_only and not not_mobile:
        return None, ""
    if box_only and not boxed:
        return None, ""
    return tier, reason


def read_csv(path):
    if not os.path.exists(path):
        return []
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def write_csv(path, fields, rows):
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--shards", default="shards", help="folder jisme shard-*/shard_results.csv hain")
    ap.add_argument("--prev", default="final_all_results.csv")
    ap.add_argument("--list", help="is run ki websites file (final_hot_leads.csv is list tak limit hoti hai)")
    ap.add_argument("--min-score", type=int, default=65)
    ap.add_argument("--box-only", action="store_true")
    ap.add_argument("--not-mobile-only", action="store_true")
    ap.add_argument("--prefix", default="final_")
    a = ap.parse_args()

    merged = {r["url"]: r for r in read_csv(a.prev) if r.get("url")}
    new_rows = 0
    for p in sorted(glob.glob(os.path.join(a.shards, "**", "*results.csv"), recursive=True)):
        for r in read_csv(p):
            u = r.get("url")
            if not u:
                continue
            old = merged.get(u)
            if old and old.get("status") in GOOD and r.get("status") not in GOOD:
                continue                                # purana achha result na bigade
            merged[u] = r
            new_rows += 1

    allrows = list(merged.values())
    write_csv(a.prefix + "all_results.csv", FIELDS, allrows)

    leads = []
    for r in allrows:
        tier, why = decide_lead(r, a.min_score, a.box_only, a.not_mobile_only)
        if tier:
            leads.append(dict(r, lead_priority=tier, lead_reason=why))
    leads.sort(key=lambda r: (RANK[r["lead_priority"]], -int(_f(r["outdated_score"]))))
    write_csv(a.prefix + "hot_leads_all_time.csv", HOT_FIELDS, leads)
    lead_urls = {r["url"] for r in leads}
    write_csv(a.prefix + "not_hot.csv", ["url"],
              [{"url": r["url"]} for r in allrows if r.get("status") in GOOD and r["url"] not in lead_urls])

    scope = None
    if a.list and os.path.exists(a.list):
        scope = {urls_io.normalize_url(u) for u in urls_io.read_urls(a.list)}
    hot = [r for r in leads if scope is None or r["url"] in scope]
    write_csv(a.prefix + "hot_leads.csv", HOT_FIELDS, hot)
    in_scope = [r for r in allrows if scope is None or r["url"] in scope]
    bad = [r for r in in_scope if r.get("status") not in GOOD]
    write_csv(a.prefix + "errors.csv", ["url", "status", "reason"],
              [{"url": r["url"], "status": r.get("status"), "reason": r.get("error", "")} for r in bad])

    ok = [r for r in in_scope if r.get("status") in GOOD]
    nm = sum(1 for r in ok if str(r.get("mobile_responsive")).lower() == "false")
    bx = sum(1 for r in ok if str(r.get("box_style")).lower() == "true")
    ai = sum(1 for r in ok if _f(r.get("confidence")) >= 0.85)
    tiers = Counter(r["lead_priority"] for r in hot)
    print("=" * 64)
    print(f"Is list ki kul sites           : {len(scope) if scope is not None else len(in_scope)}")
    print(f"Browser me khul kar check hui  : {len(ok)}")
    print(f"Khuli nahi / rok di gayi       : {len(bad)}   (wajah: final_errors.csv)")
    if bad:
        top = Counter((r.get('error') or '?').split(':')[0][:40] for r in bad).most_common(4)
        print("   sabse zyada wajah           : " + "; ".join(f"{k} x{v}" for k, v in top))
    print(f"Mobile-friendly NAHI           : {nm}")
    print(f"Box style                      : {bx}")
    print(f"AI vision se dekhi gayi        : {ai}")
    print("-" * 64)
    print(f"LEADS                          : {len(hot)}   (HOT {tiers['HOT LEAD']} | HIGH {tiers['HIGH PRIORITY']} | MEDIUM {tiers['MEDIUM PRIORITY']})")
    print(f"Ab tak ki kul leads            : {len(leads)}")
    print("=" * 64)


if __name__ == "__main__":
    main()
