from agent import execute_pipeline

if __name__ == "__main__":
    print("=== CHẠY KIỂM THỬ AGENT CHỢ VIỆT SỐ (PYTHON) ===")
    res1 = execute_pipeline(include_replay=False)
    print("Lần 1 (Dữ liệu lịch sử):", res1["reconciliation"], res1["kpis"])
    res2 = execute_pipeline(include_replay=True)
    print("Lần 2 (Gồm Replay Batch):", res2["reconciliation"])
