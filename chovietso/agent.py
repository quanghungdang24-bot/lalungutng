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

def execute_pipeline(
    data_dir=None,
    out_dir=None,
    include_replay=False,
    completed_label="COMPLETED",
    cancelled_label="CANCELLED",
    compare_year="2025",
):
    t0 = time.time()
    src_dir = data_dir or os.path.join(BASE_DIR, "database", "raw")
    target_out = out_dir or get_default_out_dir()
    schema_path = os.path.join(BASE_DIR, "config", "schema_mapping.json")
    year_str = str(compare_year or "2025").strip()

    prep = run_data_prep(
        src_dir,
        target_out,
        schema_path,
        include_replay=include_replay,
        completed_label=completed_label,
        cancelled_label=cancelled_label,
    )
    if not prep["reconciliation"]["balanced"]:
        raise RuntimeError("Chốt kiểm tra 1 thất bại: Số dòng đầu vào không khớp sạch + cách ly + lặp.")

    eda = compute_eda(prep["clean"], year_prefix=f"{year_str}-")
    kpis = compute_kpis(prep["clean"], src_dir, year_prefix=f"{year_str}-")
    q3_q4 = analyze_q3_q4(prep["clean"], compare_year=year_str)

    return {
        "status": "SUCCESS",
        "compare_year": year_str,
        "elapsed_ms": round((time.time() - t0) * 1000, 2),
        "reconciliation": prep["reconciliation"],
        "eda": eda,
        "kpis": kpis,
        "q3_q4_breakdown": q3_q4,
        "checkpoints": [
            {"skill": "Skill 1 · Chuẩn bị & chống nhân bản", "cp": "CP1"},
            {"skill": "Skill 2 · EDA", "cp": "CP2"},
            {"skill": "Skill 3 · KPI", "cp": "CP3"},
            {"skill": "Skill 4 · Chẩn đoán", "cp": "CP4"}
        ]
    }
