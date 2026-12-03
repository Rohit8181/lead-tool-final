"""check_final_rule.py - labels (outdated/modern) par FINAL lead rule ki accuracy napta hai.
   Use: python check_final_rule.py <results.csv> <labels.csv> [min_score] [--not-mobile-only] [--box-only]"""
import csv, re, sys
import merge_and_publish as m

def norm(u):
    return re.sub(r"^www\.", "", re.sub(r"^https?://", "", u.strip().lower())).rstrip("/")

res, lab = sys.argv[1], sys.argv[2]
nums = [a for a in sys.argv[3:] if not a.startswith("--")]
min_score = int(nums[0]) if nums else 65
nmo, box = "--not-mobile-only" in sys.argv, "--box-only" in sys.argv
labels = {}
with open(lab, newline="", encoding="utf-8-sig") as f:
    for r in csv.DictReader(f):
        labels[norm(r["url"])] = (r["label"].strip().lower(), r.get("note", ""))
tp = fn = fp = tn = fail = 0
rows = []
tiers = {}
with open(res, newline="", encoding="utf-8") as f:
    for r in csv.DictReader(f):
        k = norm(r["url"])
        if k not in labels:
            continue
        truth, note = labels[k]
        if r.get("status") not in m.GOOD:
            fail += 1; rows.append((r["url"], truth, "khuli nahi / rok di gayi", r.get("error", ""))); continue
        tier, why = m.decide_lead(r, min_score, box, nmo)
        info = (f"score {r.get('outdated_score')}, mobile-friendly: {'Yes' if str(r.get('mobile_responsive')).lower()=='true' else 'No'}, "
                f"box: {r.get('box_style')}, AI: {'haan' if m._f(r.get('confidence'))>=0.85 else 'nahi'}")
        if truth == "outdated":
            if tier: tp += 1; tiers[tier] = tiers.get(tier, 0) + 1
            else: fn += 1; rows.append((r["url"], truth, "CHHOOTI (lead nahi bani) - " + info, r.get("strong_signals", "")))
        else:
            if tier: fp += 1; rows.append((r["url"], truth, f"GALAT LEAD ({tier}: {why}) - " + info, r.get("strong_signals", "")))
            else: tn += 1
print("=" * 62)
print("FINAL RULE: HOT / HIGH / MEDIUM (merge_and_publish.py wala)")
print(f"Purani sites jo lead bani  : {tp} / {tp + fn}   {tiers}")
print(f"Modern sites jo galat lead : {fp} / {fp + tn}")
print(f"Khuli nahi / rok di gayi   : {fail}")
print("=" * 62)
for u, t, w, s in rows:
    print(f" - {u} [asli: {t}] -> {w}")
    if s: print(f"     signals: {s}")
