const toggleBtn = document.getElementById("themeToggle");
toggleBtn.addEventListener("click", () => {
  const html = document.documentElement;
  const current = html.getAttribute("data-theme");
  html.setAttribute("data-theme", current === "light" ? "dark" : "light");
});

async function runAgent(mode) {
  const statusBox = document.getElementById("statusBox");
  statusBox.textContent = "⏳ Agent đang chạy 4 Skills (Chuẩn hóa -> EDA -> KPI -> Chẩn đoán)...";

  const formData = new FormData();
  formData.append("mode", mode);

  if (mode === "upload") {
    const files = document.getElementById("csvFiles").files;
    if (!files.length) {
      statusBox.textContent = "⚠️ Vui lòng chọn ít nhất 1 tệp CSV trước khi bấm tải lên.";
      return;
    }
    for (const f of files) formData.append("files", f);
  }

  try {
    const res = await fetch("/api/run", { method: "POST", body: formData });
    const data = await res.json();
    if (!res.ok || data.error) {
      statusBox.textContent = "❌ Chốt kiểm tra dừng Agent: " + (data.error || "Lỗi hệ thống");
      return;
    }
    statusBox.textContent = `✅ Hoàn tất trong ${data.elapsed_ms} ms! Đã qua các chốt kiểm tra.`;
    renderResults(data);
  } catch (err) {
    statusBox.textContent = "❌ Lỗi kết nối máy chủ: " + err.message;
  }
}

function renderResults(data) {
  document.getElementById("gateSection").style.display = "block";
  document.getElementById("kpiSection").style.display = "block";
  document.getElementById("diagSection").style.display = "block";

  const rec = data.reconciliation;
  document.getElementById("reconcileSummary").innerHTML = `
    <p><strong>Đối soát dòng:</strong> Tổng đầu vào = <b>${rec.raw_rows.toLocaleString()}</b> |
    Sạch (<code>clean.csv</code>) = <b>${rec.clean_rows.toLocaleString()}</b> |
    Cách ly (<code>quarantine.csv</code>) = <b>${rec.quarantine_rows.toLocaleString()}</b> |
    Bản lặp (<code>duplicates.csv</code>) = <b>${rec.duplicate_rows.toLocaleString()}</b> |
    Khớp 100%: <b>${rec.balanced ? "ĐẠT" : "LỆCH"}</b></p>
  `;

  const k = data.kpis;
  const e = data.eda;
  document.getElementById("kpiCards").innerHTML = `
    <div class="kpi-box"><small>Tổng doanh thu (COMPLETED)</small><strong>${Number(k.total_revenue).toLocaleString()} đ</strong></div>
    <div class="kpi-box"><small>Tổng lợi nhuận gộp</small><strong>${Number(k.total_gross_profit).toLocaleString()} đ</strong></div>
    <div class="kpi-box"><small>Biên lợi nhuận gộp</small><strong>${(k.gross_margin * 100).toFixed(2)}%</strong></div>
    <div class="kpi-box"><small>Giá trị đơn hoàn tất TB (AOV)</small><strong>${Number(k.aov).toLocaleString()} đ</strong></div>
    <div class="kpi-box"><small>Hoàn thành chỉ tiêu 2025</small><strong>${(k.target_achievement * 100).toFixed(2)}%</strong></div>
    <div class="kpi-box"><small>Tỷ lệ hủy đơn (CANCELLED)</small><strong>${(k.cancel_rate * 100).toFixed(2)}%</strong></div>
    <div class="kpi-box"><small>Trung vị doanh thu (Median)</small><strong>${Number(e.median || 0).toLocaleString()} đ</strong></div>
    <div class="kpi-box"><small>Độ lệch chuẩn (Std ddof=1)</small><strong>${Number(e.std_sample_ddof1 || 0).toLocaleString()} đ</strong></div>
  `;

  let rowsHtml = `<table><tr><th>Chiều phân tích</th><th>Nhóm</th><th>Doanh thu Q3</th><th>Doanh thu Q4</th><th>Chênh lệch (Q4-Q3)</th><th>Tỷ lệ hủy Q4</th></tr>`;
  for (const item of data.q3_q4_breakdown) {
    rowsHtml += `<tr>
      <td>${item.dimension}</td><td>${item.group}</td>
      <td>${Number(item.rev_q3).toLocaleString()} đ</td>
      <td>${Number(item.rev_q4).toLocaleString()} đ</td>
      <td>${Number(item.rev_diff).toLocaleString()} đ</td>
      <td>${(item.cancel_q4 * 100).toFixed(2)}%</td>
    </tr>`;
  }
  rowsHtml += `</table>`;
  document.getElementById("q3q4Table").innerHTML = rowsHtml;
}
