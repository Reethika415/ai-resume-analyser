"""Web UI for the AI Resume Analyser, using only ``http.server``.

Run with ``python app.py`` and open http://127.0.0.1:8000 — paste a resume
and a job description, and the page shows the transparent score breakdown,
matched/missing skill chips and improvement suggestions.  No JavaScript or
CSS frameworks are used; styling is inline CSS and the form is a plain
HTML POST, which keeps the whole stack easy to explain.
"""

from __future__ import annotations

import html
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs

from analyser.analyse import AnalysisReport, analyse
from analyser.storage import save_analysis

_CSS = """
:root { color-scheme: light; }
* { box-sizing: border-box; }
body { margin: 0; font-family: "Segoe UI", system-ui, -apple-system, sans-serif;
       background: linear-gradient(160deg, #0f2040 0%, #17365d 45%, #1d5c63 100%);
       color: #16233a; min-height: 100vh; }
.wrap { max-width: 1080px; margin: 0 auto; padding: 40px 20px 56px; }
header { color: #fff; text-align: center; margin-bottom: 28px; }
header h1 { margin: 0 0 8px; font-size: 2.4rem; letter-spacing: .5px; }
header p { margin: 0; opacity: .88; font-size: 1.05rem; }
.card { background: #fff; border-radius: 16px; padding: 28px;
        box-shadow: 0 18px 45px rgba(0,0,0,.28); }
.grid { display: grid; grid-template-columns: 1fr 1fr; gap: 20px; }
@media (max-width: 760px) { .grid { grid-template-columns: 1fr; } }
label { display: block; font-weight: 600; margin-bottom: 8px; color: #17365d; }
textarea { width: 100%; min-height: 260px; resize: vertical; padding: 14px;
           border: 1.5px solid #c9d4e6; border-radius: 10px; font: inherit;
           font-size: .95rem; line-height: 1.45; background: #f8fafd; }
textarea:focus { outline: none; border-color: #1d5c63; background: #fff;
                 box-shadow: 0 0 0 3px rgba(29,92,99,.18); }
button { margin-top: 22px; width: 100%; padding: 15px; border: 0; cursor: pointer;
         border-radius: 10px; font-size: 1.05rem; font-weight: 700; color: #fff;
         background: linear-gradient(90deg, #17365d, #1d5c63); }
button:hover { filter: brightness(1.12); }
.result { margin-top: 26px; }
.score-row { display: flex; flex-wrap: wrap; gap: 18px; align-items: center; }
.score { font-size: 3.4rem; font-weight: 800; color: #17365d; line-height: 1; }
.score small { font-size: 1.1rem; color: #5a6b86; font-weight: 600; }
.bars { flex: 1; min-width: 260px; }
.bar-label { display: flex; justify-content: space-between; font-size: .92rem;
             color: #33465f; margin: 8px 0 4px; }
.bar { height: 10px; background: #e3eaf4; border-radius: 99px; overflow: hidden; }
.bar > div { height: 100%; border-radius: 99px;
             background: linear-gradient(90deg, #2b6cb0, #1d9e8f); }
h2 { color: #17365d; margin: 26px 0 10px; font-size: 1.15rem; }
.chips { display: flex; flex-wrap: wrap; gap: 8px; }
.chip { padding: 5px 12px; border-radius: 99px; font-size: .88rem; font-weight: 600; }
.chip.matched { background: #e2f4ea; color: #14663a; border: 1px solid #9fd8b4; }
.chip.missing { background: #fdecec; color: #9b2226; border: 1px solid #f3b3b3; }
.chip.extra { background: #e8eef7; color: #33465f; border: 1px solid #c2d2e8; }
ul.suggestions { margin: 0; padding-left: 20px; line-height: 1.55; color: #2b3c55; }
.error { background: #fdecec; border: 1px solid #f3b3b3; color: #9b2226;
         padding: 14px 18px; border-radius: 10px; margin-top: 20px; font-weight: 600; }
footer { color: rgba(255,255,255,.75); text-align: center; margin-top: 26px;
         font-size: .9rem; }
"""

_PAGE = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>AI Resume Analyser</title>
<style>{css}</style>
</head>
<body>
<div class="wrap">
  <header>
    <h1>AI Resume Analyser</h1>
    <p>Paste your resume and a job description to see a transparent,
       explainable match score — no black box.</p>
  </header>
  <main class="card">
    <form method="post" action="/">
      <div class="grid">
        <div>
          <label for="resume">Your resume (plain text)</label>
          <textarea id="resume" name="resume" required
            placeholder="Paste your resume text here...">{resume}</textarea>
        </div>
        <div>
          <label for="jd">Job description</label>
          <textarea id="jd" name="jd" required
            placeholder="Paste the job description here...">{jd}</textarea>
        </div>
      </div>
      <button type="submit">Analyse match</button>
    </form>
    {result}
  </main>
  <footer>Score = skill coverage (60) + TF-IDF text similarity (25)
          + completeness (15). Built with Python standard library only.</footer>
</div>
</body>
</html>
"""


def _chips(skills: list[str], css_class: str) -> str:
    if not skills:
        return '<p class="chips">None</p>'
    chips = "".join(
        f'<span class="chip {css_class}">{html.escape(skill)}</span>'
        for skill in skills
    )
    return f'<div class="chips">{chips}</div>'


def _bar(label: str, points: float, maximum: float) -> str:
    percent = 0.0 if maximum == 0 else 100.0 * points / maximum
    return (
        f'<div class="bar-label"><span>{label}</span>'
        f"<span>{points:.1f} / {maximum:.0f}</span></div>"
        f'<div class="bar"><div style="width:{percent:.1f}%"></div></div>'
    )


def render_result(report: AnalysisReport) -> str:
    """Render an analysis report as an HTML fragment."""
    breakdown = report.score_breakdown
    suggestions = "".join(
        f"<li>{html.escape(suggestion)}</li>" for suggestion in report.suggestions
    )
    return f"""
<section class="result">
  <div class="score-row">
    <div class="score">{report.score:.1f}<small> / 100</small></div>
    <div class="bars">
      {_bar("Skill coverage", breakdown["skill_coverage"], 60)}
      {_bar("Text similarity (TF-IDF)", breakdown["text_similarity"], 25)}
      {_bar("Completeness", breakdown["completeness"], 15)}
    </div>
  </div>
  <h2>Matched skills ({len(report.matched_skills)})</h2>
  {_chips(report.matched_skills, "matched")}
  <h2>Missing skills ({len(report.missing_skills)})</h2>
  {_chips(report.missing_skills, "missing")}
  <h2>Extra skills on your resume ({len(report.extra_skills)})</h2>
  {_chips(report.extra_skills, "extra")}
  <h2>Suggestions</h2>
  <ul class="suggestions">{suggestions}</ul>
</section>
"""


def render_page(resume: str = "", jd: str = "", result_html: str = "") -> bytes:
    """Render the full page, escaping any user-supplied text."""
    page = _PAGE.format(
        css=_CSS,
        resume=html.escape(resume),
        jd=html.escape(jd),
        result=result_html,
    )
    return page.encode("utf-8")


class Handler(BaseHTTPRequestHandler):
    """Handle GET (form) and POST (analyse) requests."""

    def _send_html(self, body: bytes, status: int = 200) -> None:
        self.send_response(status)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:  # noqa: N802 - http.server naming
        self._send_html(render_page())

    def do_POST(self) -> None:  # noqa: N802 - http.server naming
        length = int(self.headers.get("Content-Length", 0))
        form = parse_qs(self.rfile.read(length).decode("utf-8", errors="replace"))
        resume = form.get("resume", [""])[0]
        jd = form.get("jd", [""])[0]
        try:
            report = analyse(resume, jd)
        except ValueError as exc:
            error = f'<div class="error">{html.escape(str(exc))}</div>'
            self._send_html(render_page(resume, jd, error), status=400)
            return
        save_analysis(report.to_dict())  # optional; no-op unless configured
        self._send_html(render_page(resume, jd, render_result(report)))

    def log_message(self, format: str, *args: object) -> None:
        """Keep the console quiet; the CLI is the place for verbose output."""


def main() -> None:
    """Start the web server on 127.0.0.1:$PORT (default 8000)."""
    port = int(os.environ.get("PORT", "8000"))
    server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    print(f"AI Resume Analyser running at http://127.0.0.1:{port}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
