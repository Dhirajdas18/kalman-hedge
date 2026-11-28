"""The hedge lab: one static page built from the committed derived data (docs/data)."""

import datetime
import json
import re
from pathlib import Path
from string import Template

from kh import plots

FONT = 'system-ui, -apple-system, "Segoe UI", Roboto, sans-serif'
ICON = (
    "data:image/svg+xml,%3Csvg xmlns=%22http://www.w3.org/2000/svg%22 viewBox=%220 0 16 16%22%3E"
    "%3Cpath d=%22M1 8h3l1-4 2 8 2-6 1 2h5%22 fill=%22none%22"
    " stroke=%22%232a78d6%22 stroke-width=%221.8%22 stroke-linejoin=%22round%22/%3E"
    "%3C/svg%3E"
)
HERE = Path(__file__).parent
LAB = (HERE / "lab.html").read_text(encoding="utf-8")
CHARTS = (HERE / "charts.js").read_text(encoding="utf-8")
PAGE = Template((HERE / "page.html").read_text(encoding="utf-8"))
REPO = "https://github.com/Dhirajdas18/kalman-hedge"


def lab_section(d: dict) -> str:
    b = d["book"]
    fill = {"$cum": json.dumps(dict(list(b["cum"].items())[::5]), separators=(",", ":")),
            "$beta": f"{b['book']['beta']:.2f}", "$corr": f"{b['book']['corr']:.3f}"}
    for k, p in (("book", b["book"]), ("nifty", b["nifty"])):
        fill[f"${k}_annual"] = f"{100 * p['annual']:+.1f}%"
        fill[f"${k}_vol"] = f"{100 * p['vol']:.1f}%"
        fill[f"${k}_worst"] = f"{100 * p['worst_month']:.1f}%"
    k = d["kalman"]["lake"]
    fill["$kpath"] = json.dumps(k["path"], separators=(",", ":"))
    fill["$delta"] = f"{k['delta']:.3g}"
    fill["$dweek"] = f"{k['delta_week']:.3g}"
    fill["$methods"] = json.dumps(d["ratios"]["methods"], separators=(",", ":"))
    t = d["two"]
    fill["$two"] = json.dumps(t["methods"], separators=(",", ":"))
    fill["$bankmean"] = f"{t['bank_mean']:.2f}"
    fill["$bankneg"] = f"{100 * t['bank_negative']:.0f}%"
    fill["$costs"] = json.dumps(d["costs"]["main"], separators=(",", ":"))
    fill["$checks"] = json.dumps(d["checks"].get("checks", {}), separators=(",", ":"))
    lab = LAB
    for k, v in fill.items():
        lab = lab.replace(k, v)
    return lab + charts_js(d)


def charts_js(d: dict) -> str:
    """The results charts (charts.js), drawn in the browser from the saved numbers."""
    data = {"ratios": d["ratios"]["methods"], "bank": d["two"]["bank"], "costs": d["costs"]["main"],
            "checks": d["checks"].get("checks", {})}
    return ('<script id="kh-charts" type="application/json">' + json.dumps(data) + "</script>\n"
            "<script>\n" + CHARTS + "</script>")


def method_section(_: dict) -> str:
    return """<ul class="plain">
<li>The book: every month-end, the 20 stocks of that month’s top 200 with the strongest 12-month
momentum (skipping the last month), held in equal amounts until the next month-end.</li>
<li>Index returns from NSE’s daily index closes; a futures position is modelled as the index return
plus its dividends minus the cash rate.</li>
<li>What to use: short NIFTY futures at the Blume beta, set monthly. It halved the book’s worst
month in 2015-2019 and cost about 2 points of return a year (NIFTY’s return over cash given up,
plus about half a percent of trading costs); no Kalman version passed the test fixed in advance,
and Bank NIFTY added nothing.</li>
<li>Book returns are price returns (no stock dividends in the archive); NIFTY’s dividends are
included in the futures leg; Bank NIFTY’s are not.</li>
</ul>"""


SECTIONS = [
    ("Hedge lab", "The book being hedged and how each hedge ratio does. Research only, not "
     "investment advice.", lab_section),
    ("Method and caveats", "How the numbers are built.", method_section),
]


def _slug(title: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")


def build_html(d: dict) -> str:
    parts, nav = [], []
    for title, blurb, make in SECTIONS:
        sid = _slug(title)
        nav.append(f'<li><a href="#{sid}">{title}</a></li>')
        parts.append(f'<section id="{sid}">\n<h2>{title}</h2>\n<p>{blurb}</p>\n{make(d)}\n'
                     "</section>")
    dk, s = plots.DARK, plots.SERIES
    return PAGE.substitute(
        updated=datetime.date.today().strftime("%d %b %Y").lstrip("0"),
        icon=ICON, font=FONT, repo=REPO,
        surface=plots.SURFACE, text=plots.TEXT, text2=plots.TEXT_2, grid=plots.GRID,
        accent=s[0], accent2=s[1], green=s[2], violet=s[6], muted=plots.MUTED,
        d_surface=dk[plots.SURFACE], d_text=dk[plots.TEXT], d_text2=dk[plots.TEXT_2],
        d_grid=dk[plots.GRID], d_accent=dk[s[0]], d_accent2=dk[s[1]], d_green=dk[s[2]],
        d_violet=dk[s[6]], d_muted="#6b6a64",
        nav="\n".join(nav), sections="\n".join(parts),
    )
