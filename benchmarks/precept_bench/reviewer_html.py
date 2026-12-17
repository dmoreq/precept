"""Generate offline single-file HTML review studio for Phase D labeling and 200 real-world cases."""

from __future__ import annotations

import argparse
import csv
import html
import json
from pathlib import Path
from typing import Any

import yaml

from precept_bench.config import OUT_DIR


def build_reviewer_html(
    sheet_csv: Path = OUT_DIR / "labeling" / "sheet.csv",
    real_cases_yaml: Path = OUT_DIR / "labeling" / "real_cases_candidates.yaml",
    out_html: Path = OUT_DIR / "labeling" / "reviewer.html",
) -> Path:
    """Build self-contained offline reviewer.html with keyboard shortcuts and CSV/YAML export."""
    phase_d_rows: list[dict[str, str]] = []
    if sheet_csv.is_file():
        with sheet_csv.open("r", encoding="utf-8", newline="") as f:
            phase_d_rows = list(csv.DictReader(f))

    real_cases: list[dict[str, Any]] = []
    if real_cases_yaml.is_file():
        raw = yaml.safe_load(real_cases_yaml.read_text(encoding="utf-8")) or {}
        real_cases = list(raw.get("cases", []))

    payload_d = json.dumps(phase_d_rows, ensure_ascii=False).replace("</", "<\\/")
    payload_r = json.dumps(real_cases, ensure_ascii=False).replace("</", "<\\/")

    doc = f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Precept Benchmark Review Studio</title>
<style>
  :root {{
    --bg: #f7f5f0; --card: #ffffff; --ink: #1e201d; --muted: #5f635d;
    --line: #dcd8cf; --accent: #2f5d50; --pass: #1f6f43; --fail: #a63429;
  }}
  * {{ box-sizing: border-box; }}
  body {{ margin: 0; font: 14px/1.5 -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif; background: var(--bg); color: var(--ink); }}
  header {{ display: flex; gap: 12px; align-items: center; justify-content: space-between; padding: 12px 20px; border-bottom: 1px solid var(--line); background: var(--card); position: sticky; top: 0; z-index: 10; }}
  .tabs {{ display: flex; gap: 8px; }}
  button {{ border: 1px solid var(--line); background: var(--card); color: var(--ink); padding: 6px 12px; border-radius: 6px; cursor: pointer; font-weight: 600; }}
  button.active {{ background: var(--accent); color: #fff; border-color: var(--accent); }}
  button.pass {{ background: var(--pass); color: #fff; border-color: var(--pass); }}
  button.fail {{ background: var(--fail); color: #fff; border-color: var(--fail); }}
  main {{ max-width: 1060px; margin: 20px auto; padding: 0 16px; }}
  .card {{ background: var(--card); border: 1px solid var(--line); border-radius: 8px; padding: 16px; margin-bottom: 14px; }}
  .meta {{ display: flex; gap: 12px; flex-wrap: wrap; color: var(--muted); font-size: 12px; margin-bottom: 10px; }}
  pre {{ white-space: pre-wrap; word-break: break-word; background: #f3f1eb; padding: 12px; border-radius: 6px; font: 13px/1.45 ui-monospace, SFMono-Regular, Menlo, monospace; margin: 8px 0; max-height: 360px; overflow: auto; }}
  textarea {{ width: 100%; min-height: 110px; font: 13px/1.45 ui-monospace, monospace; padding: 10px; border: 1px solid var(--line); border-radius: 6px; }}
  .bar {{ display: flex; gap: 10px; align-items: center; justify-content: space-between; flex-wrap: wrap; }}
  .hidden {{ display: none; }}
  .kbd {{ border: 1px solid var(--line); padding: 1px 6px; border-radius: 4px; font-size: 11px; background: #f3f1eb; }}
</style>
</head>
<body>
<header>
  <div><strong>Precept Benchmark Studio</strong> <span id="stats" style="color:var(--muted);margin-left:10px;"></span></div>
  <div class="tabs">
    <button id="tabBtnD" class="active" onclick="switchTab('d')">Phase D: Judge Validation ({len(phase_d_rows)})</button>
    <button id="tabBtnR" onclick="switchTab('r')">Real-World Cases ({len(real_cases)})</button>
  </div>
</header>
<main>
  <section id="panelD">
    <div class="card bar">
      <div>
        <button onclick="navD(-1)">Prev <span class="kbd">&larr;</span></button>
        <button onclick="navD(1)">Next <span class="kbd">&rarr;</span></button>
        <span id="dIndex" style="margin-left:8px;"></span>
      </div>
      <div style="display:flex;gap:8px;align-items:center;">
        <button id="btnDPass" onclick="labelD('1')">All Pass <span class="kbd">1</span></button>
        <button id="btnDFail" onclick="labelD('0')">Fail <span class="kbd">0</span></button>
        <button onclick="exportCSV()">Export sheet_labeled.csv</button>
      </div>
    </div>
    <div id="dBody" class="card"></div>
  </section>

  <section id="panelR" class="hidden">
    <div class="card bar">
      <div>
        <button onclick="navR(-1)">Prev <span class="kbd">&larr;</span></button>
        <button onclick="navR(1)">Next <span class="kbd">&rarr;</span></button>
        <span id="rIndex" style="margin-left:8px;"></span>
      </div>
      <div style="display:flex;gap:8px;align-items:center;">
        <button id="btnRApp" onclick="labelR(true)">Approve <span class="kbd">A</span></button>
        <button id="btnRRej" onclick="labelR(false)">Reject <span class="kbd">R</span></button>
        <button onclick="exportYAML()">Export real_cases_approved.yaml</button>
      </div>
    </div>
    <div id="rBody" class="card"></div>
  </section>
</main>
<script>
const rowsD = {payload_d};
const rowsR = {payload_r};
let tab = 'd', idxD = 0, idxR = 0;
const savedD = JSON.parse(localStorage.getItem('precept_phase_d') || '{{}}');
const savedR = JSON.parse(localStorage.getItem('precept_real_cases') || '{{}}');

function esc(s) {{ return String(s ?? '').replace(/[&<>]/g, c => ({{'&':'&amp;','<':'&lt;','>':'&gt;'}}[c])); }}
function switchTab(t) {{
  tab = t;
  document.getElementById('panelD').classList.toggle('hidden', t !== 'd');
  document.getElementById('panelR').classList.toggle('hidden', t !== 'r');
  document.getElementById('tabBtnD').classList.toggle('active', t === 'd');
  document.getElementById('tabBtnR').classList.toggle('active', t === 'r');
  render();
}}
function render() {{
  const dDone = rowsD.filter(r => (savedD[r.sample_id]?.val ?? r.human_all_pass) !== '').length;
  const rApp = rowsR.filter(r => (savedR[r.case_id]?.approved ?? r.approved) !== false).length;
  document.getElementById('stats').textContent = `Phase D: ${{dDone}}/${{rowsD.length}} labeled | Real Cases: ${{rApp}}/${{rowsR.length}} approved`;
  if (tab === 'd' && rowsD.length) {{
    const r = rowsD[idxD];
    const cur = savedD[r.sample_id]?.val ?? r.human_all_pass ?? '';
    document.getElementById('dIndex').textContent = `#${{idxD+1}} / ${{rowsD.length}} (${{r.sample_id}})`;
    document.getElementById('btnDPass').className = cur === '1' ? 'pass' : '';
    document.getElementById('btnDFail').className = cur === '0' ? 'fail' : '';
    document.getElementById('dBody').innerHTML = `
      <div class="meta"><span>Skill: <b>${{esc(r.skill)}}</b></span><span>Case: ${{esc(r.case_id)}}</span><span>Status: <b>${{cur === '1' ? 'PASS' : (cur === '0' ? 'FAIL' : 'UNLABELED')}}</b></span></div>
      <h4>User Prompt</h4><pre>${{esc(r.user_prompt)}}</pre>
      <h4>Candidate Response (Arm Hidden)</h4><pre>${{esc(r.candidate_response)}}</pre>
      <h4>Judge Criteria (All Must Pass = 1)</h4><pre>${{esc(r.judge_criteria)}}</pre>`;
  }}
  if (tab === 'r' && rowsR.length) {{
    const r = rowsR[idxR];
    const st = savedR[r.case_id] || {{}};
    const app = st.approved ?? r.approved ?? true;
    const pr = st.prompt ?? r.prompt;
    const cr = st.criteria ?? (r.judge_criteria || []).join('\\n');
    document.getElementById('rIndex').textContent = `#${{idxR+1}} / ${{rowsR.length}} (${{r.case_id}})`;
    document.getElementById('btnRApp').className = app ? 'pass' : '';
    document.getElementById('btnRRej').className = !app ? 'fail' : '';
    document.getElementById('rBody').innerHTML = `
      <div class="meta"><span>Skill: <b>${{esc(r.skill)}}</b></span><span>ID: ${{esc(r.case_id)}}</span><span>Decision: <b>${{app ? 'APPROVED' : 'REJECTED'}}</b></span></div>
      <h4>Sanitized Prompt (Editable)</h4>
      <textarea onchange="editR('prompt', this.value)">${{esc(pr)}}</textarea>
      <h4>Binary Criteria (1 per line, Editable)</h4>
      <textarea onchange="editR('criteria', this.value)">${{esc(cr)}}</textarea>`;
  }}
}}
function labelD(v) {{
  if (!rowsD.length) return;
  const r = rowsD[idxD];
  savedD[r.sample_id] = {{ val: v }};
  localStorage.setItem('precept_phase_d', JSON.stringify(savedD));
  if (idxD < rowsD.length - 1) idxD++;
  render();
}}
function navD(delta) {{ idxD = Math.max(0, Math.min(rowsD.length - 1, idxD + delta)); render(); }}
function labelR(app) {{
  if (!rowsR.length) return;
  const r = rowsR[idxR];
  savedR[r.case_id] = {{ ...(savedR[r.case_id] || {{}}), approved: app }};
  localStorage.setItem('precept_real_cases', JSON.stringify(savedR));
  if (idxR < rowsR.length - 1) idxR++;
  render();
}}
function editR(field, val) {{
  const r = rowsR[idxR];
  savedR[r.case_id] = {{ ...(savedR[r.case_id] || {{}}), [field]: val }};
  localStorage.setItem('precept_real_cases', JSON.stringify(savedR));
}}
function navR(delta) {{ idxR = Math.max(0, Math.min(rowsR.length - 1, idxR + delta)); render(); }}
function download(name, text, mime) {{
  const a = document.createElement('a');
  a.href = URL.createObjectURL(new Blob([text], {{type: mime}}));
  a.download = name; a.click();
}}
function csvCell(v) {{ return '"' + String(v ?? '').replace(/"/g, '""') + '"'; }}
function exportCSV() {{
  const cols = ['sample_id','skill','case_id','user_prompt','candidate_response','judge_criteria','human_all_pass','notes'];
  const lines = [cols.join(',')];
  for (const r of rowsD) {{
    const val = savedD[r.sample_id]?.val ?? r.human_all_pass ?? '';
    lines.push(cols.map(c => csvCell(c === 'human_all_pass' ? val : r[c])).join(','));
  }}
  download('sheet_labeled.csv', lines.join('\\n'), 'text/csv');
}}
function exportYAML() {{
  const out = rowsR.map(r => {{
    const st = savedR[r.case_id] || {{}};
    const cr = (st.criteria ?? (r.judge_criteria || []).join('\\n')).split('\\n').map(s => s.trim()).filter(Boolean);
    return {{ ...r, prompt: st.prompt ?? r.prompt, judge_criteria: cr, approved: st.approved ?? r.approved ?? true }};
  }});
  download('real_cases_approved.yaml', JSON.stringify({{cases: out}}, null, 2), 'application/x-yaml');
}}
document.addEventListener('keydown', e => {{
  if (e.target.tagName === 'TEXTAREA' || e.target.tagName === 'INPUT') return;
  if (tab === 'd') {{
    if (e.key === '1') labelD('1');
    else if (e.key === '0') labelD('0');
    else if (e.key === 'ArrowRight') navD(1);
    else if (e.key === 'ArrowLeft') navD(-1);
  }} else {{
    if (e.key.toLowerCase() === 'a') labelR(true);
    else if (e.key.toLowerCase() === 'r') labelR(false);
    else if (e.key === 'ArrowRight') navR(1);
    else if (e.key === 'ArrowLeft') navR(-1);
  }}
}});
render();
</script>
</body>
</html>"""

    out_html.parent.mkdir(parents=True, exist_ok=True)
    out_html.write_text(doc, encoding="utf-8")
    return out_html


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Build offline HTML reviewer for Phase D and mined real cases.")
    parser.add_argument("--sheet", type=Path, default=OUT_DIR / "labeling" / "sheet.csv")
    parser.add_argument("--real-cases", type=Path, default=OUT_DIR / "labeling" / "real_cases_candidates.yaml")
    parser.add_argument("--out", type=Path, default=OUT_DIR / "labeling" / "reviewer.html")
    args = parser.parse_args(argv)
    path = build_reviewer_html(args.sheet, args.real_cases, args.out)
    print(f"Built offline HTML reviewer -> {path} ({html.escape(str(path.stat().st_size))} bytes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
