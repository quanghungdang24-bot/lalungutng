from agent import execute_pipeline

if __name__ == "__main__":
    print("=== KIỂM THỬ AGENT CHỢ VIỆT SỐ ===")
    res = execute_pipeline(include_replay=False)
    print("Đối soát:", res["reconciliation"])
    print("KPI:", res["kpis"])
