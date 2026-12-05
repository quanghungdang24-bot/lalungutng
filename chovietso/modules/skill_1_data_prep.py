import csv, json, os, re
from decimal import Decimal, ROUND_HALF_UP, InvalidOperation
from datetime import datetime

REQUIRED_COLS = [
    "record_id", "record_date", "zone_id", "product_id", "buyer_id",
    "channel", "quantity", "unit_price", "unit_cost", "discount_rate",
    "status", "delivery_days"
]

def parse_date_strict(val):
    if not val:
        return None
    s = val.strip()
    for fmt, pat in [("%Y-%m-%d", r"^\d{4}-\d{2}-\d{2}$"), ("%d/%m/%Y", r"^\d{2}/\d{2}/\d{4}$")]:
        if re.match(pat, s):
            try:
                return datetime.strptime(s, fmt).strftime("%Y-%m-%d")
            except ValueError:
                return None
    return None

def parse_decimal(val):
    if val is None:
        return None
    s = str(val).strip().replace(",", "")
    if not s or s.lower() in {"na", "nan", "null", "none"}:
        return None
    try:
        d = Decimal(s)
        return d if d.is_finite() else None
    except InvalidOperation:
        return None

def run_data_prep(data_dir, output_dir, schema_path, include_replay=False, completed_label="COMPLETED", cancelled_label="CANCELLED"):
    with open(schema_path, "r", encoding="utf-8-sig") as f:
        schema = json.load(f)

    def read_lookup(fname, key_col):
        keys = set()
        rows = {}
        fpath = os.path.join(data_dir, fname)
        if not os.path.exists(fpath):
            raise FileNotFoundError(f"Thiếu bảng danh mục bắt buộc: {fname}")
        with open(fpath, "r", encoding="utf-8-sig", newline="") as f:
            for r in csv.DictReader(f):
                k = r[key_col].strip().upper()
                keys.add(k)
                rows[k] = r
        return keys, rows

    valid_zones, units_map = read_lookup("units.csv", "zone_id")
    valid_products, items_map = read_lookup("items.csv", "product_id")
    valid_buyers, parties_map = read_lookup("parties.csv", "buyer_id")

    sources = [("source_A.csv", schema["source_A.csv"]), ("source_B.csv", schema["source_B.csv"])]
    if include_replay and os.path.exists(os.path.join(data_dir, "replay_batch.csv")):
        sources.append(("replay_batch.csv", schema["source_A.csv"]))

    raw_rows = []
    for fname, col_map in sources:
        fpath = os.path.join(data_dir, fname)
        if not os.path.exists(fpath):
            raise FileNotFoundError(f"Không tìm thấy tệp dữ liệu nguồn: {fname}")
        with open(fpath, "r", encoding="utf-8-sig", newline="") as f:
            reader = csv.DictReader(f)
            mapped_headers = {col_map.get(h, h) for h in (reader.fieldnames or [])}
            missing = [c for c in REQUIRED_COLS if c not in mapped_headers]
            if missing:
                raise ValueError(f"Tệp {fname} thiếu cột bắt buộc: {', '.join(missing)}")

            for idx, r in enumerate(reader, start=1):
                item = {col_map[k]: (v or "") for k, v in r.items() if k in col_map}
                item["source_file"] = fname
                item["source_row"] = idx
                raw_rows.append(item)

    seen = {}
    deduped = []
    duplicates = []
    conflict_ids = set()

    for r in raw_rows:
        rid = r["record_id"].strip().upper()
        norm_sig = (
            parse_date_strict(r["record_date"]),
            r["zone_id"].strip().upper(),
            r["product_id"].strip().upper(),
            r["buyer_id"].strip().upper(),
            r["channel"].strip().upper(),
            parse_decimal(r["quantity"]),
            parse_decimal(r["unit_price"]),
            parse_decimal(r["unit_cost"]),
            parse_decimal(r["discount_rate"]),
            r["status"].strip().upper(),
            parse_decimal(r["delivery_days"]),
        )
        if rid and rid in seen:
            if seen[rid] != norm_sig:
                conflict_ids.add(rid)
            dup = dict(r)
            dup["reason"] = "DUPLICATE_RECORD_ID"
            duplicates.append(dup)
        else:
            if rid:
                seen[rid] = norm_sig
            deduped.append(r)

    c_label = (completed_label or "COMPLETED").strip().upper()
    x_label = (cancelled_label or "CANCELLED").strip().upper()
    valid_statuses = {"COMPLETED", "CANCELLED", "RETURNED", c_label, x_label}

    clean = []
    quarantine = []
    for r in deduped:
        reasons = []
        rid = r["record_id"].strip().upper()
        zid = r["zone_id"].strip().upper()
        pid = r["product_id"].strip().upper()
        bid = r["buyer_id"].strip().upper()
        ch = r["channel"].strip().upper()
        st = r["status"].strip().upper()
        dt = parse_date_strict(r["record_date"])
        qty = parse_decimal(r["quantity"])
        price = parse_decimal(r["unit_price"])
        cost = parse_decimal(r["unit_cost"])
        disc = parse_decimal(r["discount_rate"])
        deliv = parse_decimal(r["delivery_days"])

        if not rid: reasons.append("MISSING_RECORD_ID")
        if rid in conflict_ids: reasons.append("CONFLICTING_DUPLICATE_ID")
        if not dt: reasons.append("INVALID_DATE")
        if zid not in valid_zones: reasons.append("INVALID_ZONE_ID")
        if pid not in valid_products: reasons.append("INVALID_PRODUCT_ID")
        if bid not in valid_buyers: reasons.append("INVALID_BUYER_ID")
        if ch not in {"APP", "WEB", "SOCIAL"}: reasons.append("INVALID_CHANNEL")
        if st not in valid_statuses: reasons.append("INVALID_STATUS")
        if qty is None or qty != int(qty) or qty <= 0: reasons.append("INVALID_QUANTITY")
        if price is None or price < 0: reasons.append("INVALID_UNIT_PRICE")
        if cost is None or cost < 0: reasons.append("INVALID_UNIT_COST")
        if disc is None or disc < 0 or disc > 1: reasons.append("INVALID_DISCOUNT_RATE")
        if deliv is None or deliv != int(deliv) or deliv < 0: reasons.append("INVALID_DELIVERY_DAYS")

        if reasons:
            q = dict(r)
            q["reason"] = ";".join(reasons)
            quarantine.append(q)
        else:
            q_int = int(qty)
            norm_status = "COMPLETED" if st == c_label else ("CANCELLED" if st == x_label else st)
            if norm_status == "COMPLETED":
                rev = int((Decimal(q_int) * price * (Decimal(1) - disc)).quantize(Decimal("1"), rounding=ROUND_HALF_UP))
                c_val = int((Decimal(q_int) * cost).quantize(Decimal("1"), rounding=ROUND_HALF_UP))
            else:
                rev, c_val = 0, 0
            clean.append({
                "record_id": rid, "record_date": dt, "month": dt[:7],
                "zone_id": zid, "region": units_map[zid]["region"],
                "product_id": pid, "category": items_map[pid]["category"],
                "buyer_id": bid, "segment": parties_map[bid]["segment"],
                "channel": ch, "quantity": q_int,
                "unit_price": str(price), "unit_cost": str(cost),
                "discount_rate": str(disc), "status": norm_status,
                "delivery_days": int(deliv),
                "revenue": rev, "gross_cost": c_val, "gross_profit": rev - c_val,
                "source_file": r["source_file"], "source_row": r["source_row"]
            })

    os.makedirs(output_dir, exist_ok=True)
    def save_csv(fname, rows):
        if not rows:
            return
        with open(os.path.join(output_dir, fname), "w", encoding="utf-8-sig", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
            w.writeheader()
            w.writerows(rows)

    save_csv("clean.csv", clean)
    save_csv("quarantine.csv", quarantine)
    save_csv("duplicates.csv", duplicates)

    return {
        "clean": clean,
        "reconciliation": {
            "raw_rows": len(raw_rows),
            "clean_rows": len(clean),
            "quarantine_rows": len(quarantine),
            "duplicate_rows": len(duplicates),
            "balanced": len(raw_rows) == (len(clean) + len(quarantine) + len(duplicates))
        }
    }
