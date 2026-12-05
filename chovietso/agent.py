import os, time
from modules.skill_1_data_prep import run_data_prep
from modules.skill_2_eda import compute_eda
from modules.skill_3_kpi import compute_kpis
from modules.skill_4_diagnosis import analyze_q3_q4

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

def get_default_out_dir():
    if os.environ.get("VERCEL"):
        return "/tmp/chovietso_output"
    return os.path.join(BASE_DIR, "database", "output")

def execute_pipeline(data_dir=None, out_dir=None, include_replay=False):
    t0 = time.time()
    src_dir = data_dir or os.path.join(BASE_DIR, "database", "raw")
    target_out = out_dir or get_default_out_dir()
    schema_path = os.path.join(BASE_DIR, "config", "schema_mapping.json")

    prep = run_data_prep(src_dir, target_out, schema_path, include_replay=include_replay)
    if not prep["reconciliation"]["balanced"]:
        raise RuntimeError("Chốt kiểm tra 1 thất bại: Số dòng đầu vào không khớp sạch + cách ly + lặp.")

    eda = compute_eda(prep["clean"])
    kpis = compute_kpis(prep["clean"], src_dir)
    q3_q4 = analyze_q3_q4(prep["clean"])

    return {
        "status": "SUCCESS",
        "elapsed_ms": round((time.time() - t0) * 1000, 2),
        "reconciliation": prep["reconciliation"],
        "eda": eda,
        "kpis": kpis,
        "q3_q4_breakdown": q3_q4
    }
