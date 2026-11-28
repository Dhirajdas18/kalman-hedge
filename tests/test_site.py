import json
import re
from pathlib import Path

from kh.site import build_html


def test_site_builds():
    d = {"book": json.loads(Path("docs/data/book.json").read_text()),
         "kalman": json.loads(Path("docs/data/kalman.json").read_text()),
         "ratios": json.loads(Path("docs/data/ratios.json").read_text()),
         "two": json.loads(Path("docs/data/two.json").read_text()),
         "costs": json.loads(Path("docs/data/costs.json").read_text()),
         "checks": json.loads(Path("docs/data/checks.json").read_text())}
    html = build_html(d)
    assert "Hedge lab" in html and "The book to hedge" in html
    assert not re.search(r"\$[a-z_]+\b", html.split("<script")[0])
    assert "What the Kalman filter sees" in html and "$kpath" not in html and "$dweek" not in html
    assert "Every hedge ratio, before costs" in html and "$methods" not in html
    assert "second hedge" in html and "$two" not in html and "$bankneg" not in html
    assert "After costs" in html and "$costs" not in html
    assert "The later years, read once" in html and "$checks" not in html
    for cid in ("c-ratios", "c-bank", "c-costs", "c-checks"):
        assert f'id="{cid}" class="sim-chart' in html
    assert 'id="kh-charts" type="application/json"' in html
    assert "$cum" not in html and ("quant" + "-lab") not in html.lower()
