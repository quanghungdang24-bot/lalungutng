def analyze_q3_q4(clean_rows, compare_year="2025"):
    q3_months = {f"{compare_year}-07", f"{compare_year}-08", f"{compare_year}-09"}
    q4_months = {f"{compare_year}-10", f"{compare_year}-11", f"{compare_year}-12"}
    results = []

    for dim_label, col in [("Vùng miền", "region"), ("Kênh bán", "channel"), ("Nhóm hàng", "category")]:
        groups = sorted({r[col] for r in clean_rows})
        for g in groups:
            r3 = [r for r in clean_rows if r["month"] in q3_months and r[col] == g]
            r4 = [r for r in clean_rows if r["month"] in q4_months and r[col] == g]
            rev3 = sum(x["revenue"] for x in r3)
            rev4 = sum(x["revenue"] for x in r4)
            c4 = sum(1 for x in r4 if x["status"] == "CANCELLED") / len(r4) if r4 else 0
            results.append({
                "dimension": dim_label, "group": g,
                "rev_q3": rev3, "rev_q4": rev4,
                "rev_diff": rev4 - rev3, "cancel_q4": c4
            })
    return results
