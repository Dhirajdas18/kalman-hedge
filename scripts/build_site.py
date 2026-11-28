"""Build site/index.html from the committed derived data in docs/data."""

import json
from pathlib import Path

from kh.site import build_html


def main() -> None:
    d = {"book": json.loads(Path("docs/data/book.json").read_text()),
         "kalman": json.loads(Path("docs/data/kalman.json").read_text()),
         "ratios": json.loads(Path("docs/data/ratios.json").read_text()),
         "two": json.loads(Path("docs/data/two.json").read_text()),
         "costs": json.loads(Path("docs/data/costs.json").read_text()),
         "checks": json.loads(Path("docs/data/checks.json").read_text())}
    out = Path("site/index.html")
    out.parent.mkdir(exist_ok=True)
    out.write_text(build_html(d), encoding="utf-8")
    print(f"{out} ({out.stat().st_size / 1e3:.0f} kB)")


if __name__ == "__main__":
    main()
