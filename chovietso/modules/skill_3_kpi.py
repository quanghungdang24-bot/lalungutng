import csv, os

def compute_kpis(clean_rows, data_dir, year_prefix="2025-"):
    rows_period = [r for r in clean_rows if r["month"].startswith(year_prefix)]
    comp = [r for r in rows_period if r["status"] == "COMPLETED"]
    canc = [r for r in rows_period if r["status"] == "CANCELLED"]

    tot_rev = sum(r["revenue"] for r in rows_period)
    tot_gp = sum(r["gross_profit"] for r in rows_period)
    margin = (tot_gp / tot_rev) if tot_rev > 0 else 0
    aov = (tot_rev / len(comp)) if comp else 0
    cancel_rate = (len(canc) / len(rows_period)) if rows_period else 0

    tot_target = 0.0
    tpath = os.path.join(data_dir, "targets.csv")
    if os.path.exists(tpath):
        with open(tpath, "r", encoding="utf-8-sig") as f:
            for r in csv.DictReader(f):
                if str(r.get("month", "")).startswith(year_prefix):
                    tot_target += float(r["revenue_target"])

    target_ach = (tot_rev / tot_target) if tot_target > 0 else 0
    return {
        "total_revenue": tot_rev,
        "total_gross_profit": tot_gp,
        "gross_margin": margin,
        "aov": round(aov, 2),
        "target_achievement": target_ach,
        "cancel_rate": cancel_rate
    }
