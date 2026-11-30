"""Placement intelligence report: HTML + PDF (PyMuPDF Story). All user-derived text is HTML-escaped."""
import html, datetime
from ..config import settings


def _e(x) -> str:
    return html.escape(str(x))


def _bar(pct: float, color: str = "#2f5bff") -> str:
    return f'<div style="background:#e8ecf7;width:160px;height:8px;"><div style="background:{color};width:{max(0,min(100,pct))*1.6:.0f}px;height:8px;"></div></div>'


def render_html(ctx, state: dict) -> str:
    r = state["results"]
    job = ctx.job
    rs, mt, sk, rc, d = r.get("reasoning", {}), r.get("matching", {}), r.get("skills", {}), r.get("research", {}), r.get("data", {})
    demo = any(x.get("is_demo") for x in ctx.store.find("documents", {"is_demo": True}, limit=1))
    h = ["<h1>Placement Intelligence Report</h1>",
         f"<p><b>Role:</b> {_e(job['title'])} &nbsp; <b>Generated:</b> {datetime.datetime.now():%Y-%m-%d %H:%M} &nbsp; <b>Run:</b> {_e(ctx.run_id)}</p>"]
    if demo:
        h.append("<p style='color:#b45309'><b>Note:</b> this workspace contains synthetic demo resumes. Names and details are fictional.</p>")
    h.append("<p><i>AI-assisted decision support. A human reviewer is responsible for every shortlist and communication. No candidate is rejected by this report.</i></p>")
    h.append("<h2>1. Cohort summary</h2>")
    h.append(f"<p>Documents: {d.get('documents')} &middot; Unique profiles: {d.get('profiles')} &middot; Average completeness: {int(d.get('avg_completeness', 0)*100)}% "
             f"&middot; Incomplete: {len(d.get('incomplete', []))} &middot; Flagged: {len(d.get('inconsistent', []))} &middot; Duplicates excluded: {len(d.get('duplicates', []))}</p>")
    if mt:
        b = mt["bands"]
        h.append(f"<p>Score bands &mdash; strong (70+): {b['strong']} &middot; potential (50-69): {b['potential']} &middot; developing (&lt;50): {b['developing']}. "
                 f"Weights: {', '.join(f'{_e(k)} {int(v*100)}%' for k, v in mt['weights'].items())}. Semantic engine: {_e(mt['embedder'])}.</p>")
    h.append("<h2>2. Recommended shortlist (for human review)</h2>")
    h.append(f"<p>Strategy: <b>{_e(rs.get('chosen_label'))}</b>. {_e(rs.get('rationale'))}</p>")
    h.append("<table border='1' cellpadding='4' cellspacing='0' width='100%'><tr><th>#</th><th>Candidate</th><th>Score</th><th>Conf.</th><th>Strengths</th><th>Gaps / uncertainty</th></tr>")
    for i, c in enumerate(rs.get("shortlist", []), 1):
        h.append(f"<tr><td>{i}</td><td>{_e(c['name'])}</td><td>{c['score']}</td><td>{c['confidence']}</td>"
                 f"<td>{_e('; '.join(c['strengths'][:3]))}</td><td>{_e('; '.join((c['gaps'] + c['uncertainty'])[:3]))}</td></tr>")
    h.append("</table>")
    h.append("<h2>3. Skill gap analytics</h2><table cellpadding='3'>")
    for g in sk.get("cohort_gaps", []):
        h.append(f"<tr><td width='110'>{_e(g['skill'])}</td><td>{_bar(g['pct_missing'], '#7c3aed')}</td><td>{g['pct_missing']}% missing ({_e(g['severity'])})</td></tr>")
    h.append("</table>")
    h.append("<h2>4. Recommended training</h2>")
    for t in sk.get("training", {}).get("cohort", []):
        h.append(f"<p><b>{_e(t['title'])}</b> ({t['weeks']} weeks, {_e(t['format'])}) &mdash; {_e(t['reason'])}<br/>Steps: {_e(' / '.join(t['steps']))}</p>")
    if not sk.get("training", {}).get("cohort"):
        h.append("<p>No required skill is missing for more than 40% of the cohort. Individual learning paths are available per candidate.</p>")
    h.append("<h2>5. Alternatives considered</h2><table border='1' cellpadding='4' cellspacing='0' width='100%'><tr><th>Strategy</th><th>Avg score</th><th>Evidence</th><th>Completeness</th><th>Composite</th></tr>")
    for s in rs.get("scenarios", []):
        h.append(f"<tr><td>{_e(s['label'])}{' (chosen)' if s['id'] == rs.get('chosen') else ''}</td><td>{s['avg_score']}</td><td>{s['avg_evidence_ratio']}</td><td>{s['avg_completeness']}</td><td>{s['composite']}</td></tr>")
    h.append("</table><h2>6. Fairness and quality checks</h2>")
    qa = r.get("qa")
    if qa:
        h.append("<ul>" + "".join(f"<li>[{_e(c['status'])}] {_e(c['name'])}: {_e(c['detail'])}</li>" for c in qa["checks"]) + "</ul>")
    h.append("<h2>7. Sources and assumptions</h2><ul>")
    for x in rc.get("references", [])[:6]:
        h.append(f"<li>{_e(x['source'])} ({_e(x['date'])}, {_e(x['verification'])})</li>")
    for a in rc.get("assumptions", []) + sk.get("assumptions", []):
        h.append(f"<li><i>Assumption:</i> {_e(a)}</li>")
    h.append("</ul>")
    return "".join(h)


def _pdf(html_body: str, path):
    import pymupdf
    css = "body{font-family:sans-serif;font-size:9pt;color:#0b1b3a} h1{color:#0b1b3a;font-size:18pt} h2{color:#2f5bff;font-size:12pt} th{background:#e8ecf7}"
    story = pymupdf.Story(html=f"<body>{html_body}</body>", user_css=css)
    mediabox = pymupdf.paper_rect("a4")
    where = mediabox + (36, 36, -36, -36)
    writer = pymupdf.DocumentWriter(str(path))
    more = 1
    while more:
        dev = writer.begin_page(mediabox)
        more, _ = story.place(where)
        story.draw(dev)
        writer.end_page()
    writer.close()


def build_report(ctx, state: dict) -> dict:
    existing = ctx.store.find_one("reports", {"run_id": ctx.run_id})
    if existing:
        return existing  # idempotent per run
    body = render_html(ctx, state)
    rid = ctx.store.insert("reports", {"run_id": ctx.run_id, "title": f"Placement Intelligence Report - {ctx.job['title']}", "files": {}})["id"]
    hp, pp = settings.report_dir / f"{rid}.html", settings.report_dir / f"{rid}.pdf"
    hp.write_text(f"<!doctype html><meta charset='utf-8'><title>Placement Report</title><body style='font-family:sans-serif;max-width:900px;margin:2rem auto'>{body}</body>", encoding="utf-8")
    pdf_ok = True
    try:
        _pdf(body, pp)
    except Exception as e:  # PDF is best-effort; HTML is always available
        pdf_ok = False
        ctx.bus.emit(ctx.run_id, "error", "automation", f"PDF rendering failed, HTML report kept: {e}", level="warn")
    return ctx.store.update("reports", rid, {"files": {"html": str(hp), **({"pdf": str(pp)} if pdf_ok else {})}})
