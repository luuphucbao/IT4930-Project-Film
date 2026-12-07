# ==============================================================================
# Phân hệ  : P03 — EDA & Box Office Statistical Analytics
# Tệp      : src/03_eda_analytics/extra/e7_build_explorer.py
# Phụ trách: Nguyễn Văn Phú Thái (20235214)
# Mô tả    : Nhúng dữ liệu tham số mô hình từ explorer_model.json vào mẫu giao diện HTML/JS
#            để xuất tệp ứng dụng offline p03_whatif_explorer.html phục vụ trình bày.
# ==============================================================================
"""
EXTRA 7 — Công cụ "What-if" tương tác cho buổi bảo vệ (1 file HTML, chạy offline)

Đọc extra/outputs/explorer_model.json (do e4 tạo) và nhúng vào p03_whatif_explorer.html.
Người dùng chọn budget, thể loại, mùa, MPAA, thời lượng → trang tính dự báo trung vị, khoảng 80%,
P(lỗ), P(lãi thật), P(ROI ≥ 5) bằng đúng công thức của e4 (phần dư ngoài mẫu cục bộ theo budget).
Mở bằng cách nhấp đúp file HTML.
"""
from extra_config import EXTRA_DIR, EXTRA_OUT

TEMPLATE = r"""<!doctype html>
<html lang="vi">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>P03 What-if Explorer</title>
<style>
:root{--bg:#F7F7F5;--surface:#FFFFFF;--ink:#1F2937;--muted:#6B7280;--line:#E5E7EB;
--navy:#102C57;--gold:#B8901F;--red:#B42828;--blue:#2F6DB5;--slate:#9AA3B2;--accent:#102C57}
@media (prefers-color-scheme: dark){:root:not([data-theme="light"]){--bg:#0F141B;--surface:#171E27;--ink:#E5E7EB;
--muted:#9CA3AF;--line:#2A3441;--navy:#7FA6E0;--gold:#E2BE55;--red:#F07A7A;--blue:#6FA3E8;--slate:#5B6676;--accent:#7FA6E0}}
:root[data-theme="dark"]{--bg:#0F141B;--surface:#171E27;--ink:#E5E7EB;--muted:#9CA3AF;--line:#2A3441;
--navy:#7FA6E0;--gold:#E2BE55;--red:#F07A7A;--blue:#6FA3E8;--slate:#5B6676;--accent:#7FA6E0}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--ink);font:15px/1.5 system-ui,-apple-system,"Segoe UI",Roboto,sans-serif}
main{max-width:1180px;margin:0 auto;padding:24px 16px 40px}
h1{font-size:22px;margin:0 0 4px}
.sub{color:var(--muted);margin:0 0 20px;font-size:14px}
.grid{display:grid;grid-template-columns:320px 1fr;gap:20px}
@media (max-width:860px){.grid{grid-template-columns:1fr}}
.card{background:var(--surface);border:1px solid var(--line);border-radius:12px;padding:18px}
label{display:block;font-weight:600;font-size:13px;margin:14px 0 6px}
label:first-child{margin-top:0}
.val{float:right;font-weight:600;color:var(--accent);font-variant-numeric:tabular-nums}
input[type=range]{width:100%;accent-color:var(--accent)}
select{width:100%;padding:8px 10px;border-radius:8px;border:1px solid var(--line);background:var(--surface);color:var(--ink);font:inherit}
.presets{display:flex;flex-wrap:wrap;gap:6px;margin-top:16px}
.presets button{border:1px solid var(--line);background:transparent;color:var(--ink);border-radius:999px;padding:5px 10px;font:inherit;font-size:12px;cursor:pointer}
.presets button:hover,.presets button:focus-visible{border-color:var(--accent);outline:none}
.tiles{display:grid;grid-template-columns:repeat(5,1fr);gap:10px;margin-bottom:16px}
@media (max-width:860px){.tiles{grid-template-columns:repeat(2,1fr)}}
.tile{background:var(--surface);border:1px solid var(--line);border-radius:12px;padding:12px}
.tile .k{font-size:12px;color:var(--muted);display:flex;align-items:center;gap:6px}
.tile .v{font-size:24px;font-weight:700;margin-top:4px}
.tile .h{font-size:12px;color:var(--muted)}
.dot{width:9px;height:9px;border-radius:50%;display:inline-block}
.chart{position:relative}
svg{width:100%;height:auto;display:block}
.tip{position:absolute;pointer-events:none;background:var(--surface);border:1px solid var(--line);border-radius:8px;
padding:6px 9px;font-size:12px;box-shadow:0 4px 14px rgba(0,0,0,.12);display:none;white-space:nowrap}
.legend{display:flex;flex-wrap:wrap;gap:14px;font-size:12px;color:var(--muted);margin:6px 0 0}
.legend span{display:inline-flex;align-items:center;gap:6px}
.sw{width:12px;height:12px;border-radius:3px;display:inline-block}
.ln{width:14px;height:0;border-top:3px solid;display:inline-block}
.note{font-size:12.5px;color:var(--muted);margin-top:14px}
.note b{color:var(--ink)}
</style>
</head>
<body>
<main>
<h1>P03 What-if Explorer — dự báo doanh thu trước khi ra rạp</h1>
<p class="sub">Mô hình OLS tiền phát hành trên 2,451 phim 1980–2001 (USD giá 2001). Khoảng dự báo lấy từ sai số ngoài mẫu (5-fold) của các phim có budget gần giống.</p>
<div class="grid">
  <section class="card" aria-label="Thiết lập phim">
    <label for="budget">Budget <span class="val" id="budgetVal"></span></label>
    <input id="budget" type="range" min="0" max="1000" step="1">
    <label for="genre">Thể loại chính</label><select id="genre"></select>
    <label for="season">Mùa phát hành</label><select id="season"></select>
    <label for="mpaa">Phân loại MPAA</label><select id="mpaa"></select>
    <label for="runtime">Thời lượng <span class="val" id="runtimeVal"></span></label>
    <input id="runtime" type="range" min="75" max="180" step="1">
    <div class="presets" id="presets" aria-label="Kịch bản mẫu"></div>
  </section>
  <section>
    <div class="tiles" aria-live="polite">
      <div class="tile"><div class="k"><span class="dot" style="background:var(--navy)"></span>Dự báo trung vị</div><div class="v" id="tMed"></div><div class="h" id="tMult"></div></div>
      <div class="tile"><div class="k">Khoảng 80%</div><div class="v" id="tInt" style="font-size:18px"></div><div class="h" id="tWidth"></div></div>
      <div class="tile"><div class="k"><span class="dot" style="background:var(--red)"></span>P(lỗ trên giấy)</div><div class="v" id="tLoss"></div><div class="h">doanh thu &lt; budget</div></div>
      <div class="tile"><div class="k"><span class="dot" style="background:var(--blue)"></span>P(lãi thật)</div><div class="v" id="tReal"></div><div class="h">doanh thu ≥ 2.5 × budget</div></div>
      <div class="tile"><div class="k">P(ROI ≥ 5)</div><div class="v" id="tHit"></div><div class="h">doanh thu ≥ 6 × budget</div></div>
    </div>
    <div class="card chart" id="chartBox">
      <svg id="chart" role="img" aria-label="Phân phối doanh thu dự báo"></svg>
      <div class="tip" id="tip"></div>
      <div class="legend">
        <span><i class="sw" style="background:var(--red)"></i>dưới budget (lỗ)</span>
        <span><i class="sw" style="background:var(--slate)"></i>lãi trên giấy, chưa hòa vốn thật</span>
        <span><i class="sw" style="background:var(--blue)"></i>≥ 2.5 × budget (lãi thật)</span>
        <span><i class="ln" style="border-color:var(--navy);border-top-style:dashed"></i>trung vị</span>
      </div>
    </div>
    <p class="note"><b>Cách đọc:</b> mỗi cột là tỷ lệ kết cục có thể xảy ra cho phim bạn chọn. Ngay cả khi biết đủ mọi thông tin trước khi ra rạp, khoảng 80% vẫn rộng hàng chục lần — đây là ý nghĩa định lượng của câu “Nobody knows anything”. Mô hình chỉ mô tả liên hệ trong dữ liệu 1980–2001, không phải quan hệ nhân quả; ngưỡng 2.5 × budget là quy tắc kinh nghiệm của ngành. Độ phủ của khoảng 80% khi kiểm tra ngoài mẫu: <span id="cover"></span>.</p>
  </section>
</div>
</main>
<script>
const M = __MODEL_JSON__;
const PRESETS = [
  ["Horror $10M, R, tháng 10", 10e6, "Horror", "Other", "R", 92],
  ["Comedy $30M, PG-13, hè", 30e6, "Comedy", "Summer", "PG-13", 100],
  ["Action $80M, PG-13, hè", 80e6, "Action", "Summer", "PG-13", 125],
  ["Drama $25M, R, mùa lễ", 25e6, "Drama", "Holiday", "R", 120],
  ["Animation $60M, G, hè", 60e6, "Animation", "Summer", "G", 85],
  ["Crime $35M, R, tháng 9", 35e6, "Crime", "Other", "R", 110]];
const LABELS = {Summer:"Hè (T5–7)", Holiday:"Lễ (T11–12)", Other:"Ngoài mùa cao điểm"};
const BMIN = Math.log(0.5e6), BMAX = Math.log(200e6);
const $ = id => document.getElementById(id);
const money = v => v >= 1e9 ? "$" + (v / 1e9).toFixed(2) + "B" : v >= 1e7 ? "$" + Math.round(v / 1e6) + "M"
  : v >= 1e6 ? "$" + (v / 1e6).toFixed(1) + "M" : "$" + Math.round(v / 1e3) + "K";
const pct = v => Math.round(v * 100) + "%";

function fill(id, values, def) {
  const s = $(id);
  values.forEach(v => { const o = document.createElement("option"); o.value = v; o.textContent = LABELS[v] || v; s.appendChild(o); });
  s.value = def;
}
fill("genre", M.levels.genre_grp, "Comedy");
fill("season", ["Summer", "Holiday", "Other"], "Summer");
fill("mpaa", ["G", "PG", "PG-13", "R", "Other"], "PG-13");

const budgetToSlider = b => Math.round((Math.log(b) - BMIN) / (BMAX - BMIN) * 1000);
const sliderToBudget = v => Math.exp(BMIN + (BMAX - BMIN) * v / 1000);
$("budget").value = budgetToSlider(30e6);
$("runtime").value = 105;

function quantile(sorted, q) {
  const pos = (sorted.length - 1) * q, lo = Math.floor(pos), hi = Math.ceil(pos);
  return sorted[lo] + (sorted[hi] - sorted[lo]) * (pos - lo);
}
function localResiduals(lb, skip = -1) {
  const d = M.log_budget.map((x, i) => [i === skip ? Infinity : Math.abs(x - lb), M.residuals[i]]);
  let sel = d.filter(p => p[0] <= M.local_half_width).map(p => p[1]);
  if (sel.length < M.min_local) { d.sort((a, b) => a[0] - b[0]); sel = d.slice(0, M.min_local).map(p => p[1]); }
  return sel;
}
function predict(s) {
  let p = M.coef.const + M.coef.log_budget * Math.log(s.budget) + M.coef.year * M.year + M.coef.runtime_min * s.runtime;
  for (const [col, val] of [["genre_grp", s.genre], ["season", s.season], ["mpaa", s.mpaa]]) {
    const k = col + "[" + val + "]";
    if (k in M.coef) p += M.coef[k];
  }
  return p;
}
function coverage() {
  let hit = 0, n = 0;
  for (let i = 0; i < M.residuals.length; i += 5) {
    const r = localResiduals(M.log_budget[i], i).sort((a, b) => a - b);
    if (M.residuals[i] >= quantile(r, 0.1) && M.residuals[i] <= quantile(r, 0.9)) hit++;
    n++;
  }
  return hit / n;
}

const css = name => getComputedStyle(document.documentElement).getPropertyValue(name).trim();
const NS = "http://www.w3.org/2000/svg";
function el(tag, attrs, parent) {
  const e = document.createElementNS(NS, tag);
  for (const k in attrs) e.setAttribute(k, attrs[k]);
  parent.appendChild(e);
  return e;
}

function render() {
  const s = { budget: sliderToBudget(+$("budget").value), genre: $("genre").value, season: $("season").value,
              mpaa: $("mpaa").value, runtime: +$("runtime").value };
  $("budgetVal").textContent = money(s.budget);
  $("runtimeVal").textContent = s.runtime + " phút";
  const pred = predict(s);
  const draws = localResiduals(Math.log(s.budget)).map(r => Math.exp(pred + r)).sort((a, b) => a - b);
  const med = quantile(draws, 0.5), p10 = quantile(draws, 0.1), p90 = quantile(draws, 0.9);
  const share = f => draws.filter(f).length / draws.length;
  $("tMed").textContent = money(med);
  $("tMult").textContent = "= " + (med / s.budget).toFixed(2) + " × budget";
  $("tInt").textContent = money(p10) + " – " + money(p90);
  $("tWidth").textContent = "rộng " + Math.round(p90 / p10) + " lần · " + draws.length + " phim tương tự";
  $("tLoss").textContent = pct(share(d => d < s.budget));
  $("tReal").textContent = pct(share(d => d >= 2.5 * s.budget));
  $("tHit").textContent = pct(share(d => d >= 6 * s.budget));
  drawChart(draws, s.budget, med);
}

function drawChart(draws, budget, med) {
  const svg = $("chart");
  svg.innerHTML = "";
  const W = Math.max(320, Math.round($("chartBox").clientWidth - 36)), H = W < 520 ? 250 : 330;
  const L = 44, R = 10, T = 16, B = 36;
  svg.setAttribute("viewBox", `0 0 ${W} ${H}`);
  const lo = Math.log10(Math.min(draws[0], budget) / 1.3), hi = Math.log10(Math.max(draws[draws.length - 1], 6 * budget) * 1.3);
  const nb = 30, step = (hi - lo) / nb;
  const counts = new Array(nb).fill(0);
  draws.forEach(d => counts[Math.min(nb - 1, Math.floor((Math.log10(d) - lo) / step))]++);
  const maxC = Math.max(...counts);
  const x = v => L + (v - lo) / (hi - lo) * (W - L - R);
  const y = c => H - B - c / maxC * (H - T - B);
  const grid = css("--line"), ink = css("--muted");
  for (let k = 0; k <= 4; k++) {
    const c = maxC * k / 4, yy = y(c);
    el("line", { x1: L, x2: W - R, y1: yy, y2: yy, stroke: grid, "stroke-width": 1 }, svg);
    const t = el("text", { x: L - 8, y: yy + 4, "text-anchor": "end", "font-size": 11, fill: ink }, svg);
    t.textContent = Math.round(c / draws.length * 100) + "%";
  }
  for (let e = Math.ceil(lo); e <= Math.floor(hi); e++) {
    const t = el("text", { x: x(e), y: H - B + 18, "text-anchor": "middle", "font-size": 12, fill: ink }, svg);
    t.textContent = money(Math.pow(10, e));
  }
  const tip = $("tip"), box = $("chartBox");
  counts.forEach((c, i) => {
    const a = lo + i * step, b = a + step, mid = Math.pow(10, (a + b) / 2);
    const color = mid < budget ? css("--red") : mid < 2.5 * budget ? css("--slate") : css("--blue");
    const x0 = x(a) + 1, w = Math.max(1, x(b) - x(a) - 2);
    if (c > 0) el("rect", { x: x0, y: y(c), width: w, height: H - B - y(c), rx: 3, fill: color }, svg);
    const hitbox = el("rect", { x: x(a), y: T, width: x(b) - x(a), height: H - T - B, fill: "transparent" }, svg);
    hitbox.addEventListener("mousemove", ev => {
      const r = box.getBoundingClientRect();
      tip.style.display = "block";
      tip.innerHTML = money(Math.pow(10, a)) + " – " + money(Math.pow(10, b)) + "<br><b>" +
        (c / draws.length * 100).toFixed(1) + "%</b> kết cục (" + c + " phim)";
      tip.style.left = Math.min(ev.clientX - r.left + 12, r.width - 170) + "px";
      tip.style.top = (ev.clientY - r.top - 10) + "px";
    });
    hitbox.addEventListener("mouseleave", () => { tip.style.display = "none"; });
  });
  const vline = (v, color, dash, label, dy, left) => {
    const xv = x(Math.log10(v));
    el("line", { x1: xv, x2: xv, y1: T, y2: H - B, stroke: color, "stroke-width": 2, "stroke-dasharray": dash }, svg);
    const t = el("text", { x: xv + (left ? -5 : 5), y: T + 12 + dy, "font-size": 12, fill: css("--ink"),
                           "text-anchor": left ? "end" : "start", stroke: css("--surface"), "stroke-width": 4,
                           "paint-order": "stroke", "stroke-linejoin": "round" }, svg);
    t.textContent = label;
  };
  vline(budget, css("--red"), "", "budget " + money(budget), 0, med > budget);
  vline(2.5 * budget, css("--gold"), "", "2.5 × budget", 18, false);
  vline(med, css("--navy"), "6 4", "trung vị " + money(med), 36, med < budget);
  el("line", { x1: L, x2: W - R, y1: H - B, y2: H - B, stroke: ink, "stroke-width": 1 }, svg);
}

["budget", "genre", "season", "mpaa", "runtime"].forEach(id => $(id).addEventListener("input", render));
PRESETS.forEach(p => {
  const b = document.createElement("button");
  b.type = "button";
  b.textContent = p[0];
  b.addEventListener("click", () => {
    $("budget").value = budgetToSlider(p[1]); $("genre").value = p[2]; $("season").value = p[3];
    $("mpaa").value = p[4]; $("runtime").value = p[5]; render();
  });
  $("presets").appendChild(b);
});
$("cover").textContent = pct(coverage());
matchMedia("(prefers-color-scheme: dark)").addEventListener("change", render);
let lastWidth = 0, resizeTimer;
new ResizeObserver(entries => {
  const w = Math.round(entries[0].contentRect.width);
  if (w !== lastWidth) { lastWidth = w; clearTimeout(resizeTimer); resizeTimer = setTimeout(render, 80); }
}).observe($("chartBox"));
render();
</script>
</body>
</html>
"""


# Đọc JSON mô hình dự báo từ e4, nhúng vào mẫu HTML tĩnh và ghi ra tệp p03_whatif_explorer.html.
def main():
    model = (EXTRA_OUT / "explorer_model.json").read_text(encoding="utf-8")
    out = EXTRA_DIR / "p03_whatif_explorer.html"
    out.write_text(TEMPLATE.replace("__MODEL_JSON__", model), encoding="utf-8")
    print(f"[saved] {out.name} ({out.stat().st_size / 1024:.0f} KB)")


if __name__ == "__main__":
    main()
