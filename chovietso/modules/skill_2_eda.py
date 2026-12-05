import math

def compute_eda(clean_rows, year_prefix="2025-"):
    comp_revs = sorted(r["revenue"] for r in clean_rows if r["status"] == "COMPLETED" and r["month"].startswith(year_prefix))
    n = len(comp_revs)
    if n == 0:
        return {"count": 0}
    mean_val = sum(comp_revs) / n
    median_val = comp_revs[n // 2] if n % 2 == 1 else (comp_revs[n // 2 - 1] + comp_revs[n // 2]) / 2
    var_val = sum((x - mean_val) ** 2 for x in comp_revs) / (n - 1) if n > 1 else 0
    std_val = math.sqrt(var_val)
    p25 = comp_revs[int(0.25 * (n - 1))]
    p75 = comp_revs[int(0.75 * (n - 1))]
    return {
        "count": n,
        "mean": round(mean_val, 2),
        "median": round(median_val, 2),
        "std_sample_ddof1": round(std_val, 2),
        "min": comp_revs[0],
        "max": comp_revs[-1],
        "p25": p25,
        "p75": p75
    }
