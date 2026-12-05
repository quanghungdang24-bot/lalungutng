let authToken = localStorage.getItem("cvs_token") || "";
let currentUser = JSON.parse(localStorage.getItem("cvs_user") || "null");

function initAuthUI() {
  const badge = document.getElementById("userBadge");
  const logoutBtn = document.getElementById("logoutBtn");
  if (authToken && currentUser) {
    badge.textContent = `Xin chào, ${currentUser.username} (${currentUser.role})`;
    logoutBtn.style.display = "inline-block";
  } else {
    badge.textContent = "Chưa đăng nhập";
    logoutBtn.style.display = "none";
  }
}

function toggleTheme() {
  const html = document.documentElement;
  html.setAttribute("data-theme", html.getAttribute("data-theme") === "light" ? "dark" : "light");
}

function setActiveToc(el) {
  document.querySelectorAll(".toc-link").forEach(a => a.classList.remove("active"));
  el.classList.add("active");
}

function openAuthModal(tab = "login") {
  switchAuthTab(tab);
  document.getElementById("authModal").classList.add("open");
}

function closeAuthModal() {
  document.getElementById("authModal").classList.remove("open");
  document.getElementById("authMsg").textContent = "";
}

function switchAuthTab(tab) {
  const isLogin = tab === "login";
  document.getElementById("tabLogin").classList.toggle("active", isLogin);
  document.getElementById("tabRegister").classList.toggle("active", !isLogin);
  document.getElementById("loginForm").style.display = isLogin ? "block" : "none";
  document.getElementById("registerForm").style.display = isLogin ? "none" : "block";
}

async function submitAuth(action) {
  const msgEl = document.getElementById("authMsg");
  msgEl.textContent = "Đang xử lý...";
  const payload = action === "login"
    ? {
        username: document.getElementById("loginUser").value,
        password: document.getElementById("loginPass").value
      }
    : {
        full_name: document.getElementById("regName").value,
        username: document.getElementById("regUser").value,
        password: document.getElementById("regPass").value
      };

  try {
    const res = await fetch(`/api/${action}`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload)
    });
    const data = await res.json();
    if (!res.ok || data.error) {
      msgEl.textContent = "❌ " + (data.error || "Thao tác thất bại");
      return;
    }
    authToken = data.token;
    currentUser = { username: data.username, role: data.role, full_name: data.full_name };
    localStorage.setItem("cvs_token", authToken);
    localStorage.setItem("cvs_user", JSON.stringify(currentUser));
    initAuthUI();
    msgEl.textContent = "✅ Thành công!";
    setTimeout(closeAuthModal, 500);
  } catch (err) {
    msgEl.textContent = "❌ Lỗi kết nối: " + err.message;
  }
}

function logoutUser() {
  authToken = "";
  currentUser = null;
  localStorage.removeItem("cvs_token");
  localStorage.removeItem("cvs_user");
  initAuthUI();
}

function onFilesSelected() {
  const files = document.getElementById("csvInput").files;
  document.getElementById("selectedFileLabel").textContent =
    files.length ? `Đã chọn ${files.length} tệp` : "Đang dùng bộ dữ liệu Chợ Việt Số mặc định";
}

function onBundleSelected() {
  const files = document.getElementById("standardBundleInput").files;
  if (files.length) {
    document.getElementById("selectedFileLabel").textContent = `Đã nạp bộ chuẩn: ${files.length} tệp`;
  }
}

function useSampleData() {
  document.getElementById("csvInput").value = "";
  document.getElementById("selectedFileLabel").textContent = "Đang sử dụng dữ liệu mẫu giả lập Đề 04";
}

async function triggerAgent(mode) {
  const statusEl = document.getElementById("agentStatus");
  if (!authToken) {
    statusEl.textContent = "⚠️ Vui lòng đăng nhập tài khoản (admin hoặc demo) trước khi chạy Agent.";
    openAuthModal("login");
    return;
  }

  statusEl.textContent = "⏳ Đang chạy pipeline 4 Skills...";
  const formData = new FormData();
  formData.append("mode", mode);
  formData.append("completed_label", document.getElementById("completedVal").value);
  formData.append("cancelled_label", document.getElementById("cancelledVal").value);
  formData.append("compare_year", document.getElementById("compareYear").value);

  const primaryFiles = document.getElementById("csvInput").files;
  const bundleFiles = document.getElementById("standardBundleInput").files;
  const chosen = bundleFiles.length ? bundleFiles : primaryFiles;
  if (mode === "upload" && chosen.length) {
    for (const f of chosen) formData.append("files", f);
  }

  try {
    const res = await fetch("/api/run", {
      method: "POST",
      headers: { "Authorization": `Bearer ${authToken}` },
      body: formData
    });
    const data = await res.json();
    if (!res.ok || data.error) {
      statusEl.textContent = "❌ " + (data.error || "Lỗi chạy Agent");
      return;
    }
    statusEl.textContent = `✅ Hoàn tất (${data.elapsed_ms} ms) — Năm ${data.compare_year}`;
    renderResults(data);
  } catch (err) {
    statusEl.textContent = "❌ Lỗi kết nối: " + err.message;
  }
}

function renderResults(data) {
  document.getElementById("resultEmpty").style.display = "none";
  document.getElementById("resultContent").style.display = "block";

  const r = data.reconciliation;
  document.getElementById("reconcileBox").innerHTML =
    `Đối soát dòng: Tổng = <b>${r.raw_rows.toLocaleString()}</b> | Sạch = <b>${r.clean_rows.toLocaleString()}</b> | Cách ly = <b>${r.quarantine_rows.toLocaleString()}</b> | Lặp = <b>${r.duplicate_rows.toLocaleString()}</b>`;

  const k = data.kpis;
  const e = data.eda;
  document.getElementById("kpiGrid").innerHTML = `
    <div class="kpi-box"><small>Tổng doanh thu</small><strong>${Number(k.total_revenue).toLocaleString()} đ</strong></div>
    <div class="kpi-box"><small>Lợi nhuận gộp</small><strong>${Number(k.total_gross_profit).toLocaleString()} đ</strong></div>
    <div class="kpi-box"><small>Biên lợi nhuận</small><strong>${(k.gross_margin * 100).toFixed(2)}%</strong></div>
    <div class="kpi-box"><small>Giá trị đơn hoàn tất TB</small><strong>${Number(k.aov).toLocaleString()} đ</strong></div>
    <div class="kpi-box"><small>Hoàn thành chỉ tiêu</small><strong>${(k.target_achievement * 100).toFixed(2)}%</strong></div>
    <div class="kpi-box"><small>Tỷ lệ hủy đơn</small><strong>${(k.cancel_rate * 100).toFixed(2)}%</strong></div>
    <div class="kpi-box"><small>Trung vị (Median)</small><strong>${Number(e.median || 0).toLocaleString()} đ</strong></div>
    <div class="kpi-box"><small>Độ lệch chuẩn (ddof=1)</small><strong>${Number(e.std_sample_ddof1 || 0).toLocaleString()} đ</strong></div>
  `;

  let html = `<table><tr><th>Chiều</th><th>Nhóm</th><th>Quý III</th><th>Quý IV</th><th>Chênh lệch</th><th>Tỷ lệ hủy Q4</th></tr>`;
  for (const row of data.q3_q4_breakdown) {
    html += `<tr><td>${row.dimension}</td><td>${row.group}</td><td>${Number(row.rev_q3).toLocaleString()} đ</td><td>${Number(row.rev_q4).toLocaleString()} đ</td><td>${Number(row.rev_diff).toLocaleString()} đ</td><td>${(row.cancel_q4 * 100).toFixed(2)}%</td></tr>`;
  }
  html += `</table>`;
  document.getElementById("breakdownTableWrap").innerHTML = html;
}

async function downloadCsv(fname) {
  if (!authToken) {
    openAuthModal("login");
    return;
  }
  const res = await fetch(`/api/download?file=${encodeURIComponent(fname)}`, {
    headers: { "Authorization": `Bearer ${authToken}` }
  });
  if (!res.ok) {
    alert("Không thể tải tệp. Hãy kiểm tra đăng nhập hoặc chạy Agent trước.");
    return;
  }
  const blob = await res.blob();
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = fname;
  a.click();
  URL.revokeObjectURL(url);
}

initAuthUI();
