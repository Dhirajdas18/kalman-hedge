(() => {
  const D = JSON.parse(document.getElementById("kh-charts").textContent);
  const css = (v) => getComputedStyle(document.documentElement).getPropertyValue(v).trim();
  const REF = "Blume, monthly";
  const pct = (v) => 100 * v;
  const tp = (n, r) => (n === REF ? "reference" : `t ${r.dm_t.toFixed(2)} (p ${r.dm_p.toFixed(3)})`);
  const base = (x, y, extra = {}) => Object.assign({ margin: { l: 56, r: 16, t: 8, b: 72 },
    paper_bgcolor: css("--surface"), plot_bgcolor: css("--surface"), font: { color: css("--text-2"), size: 12 },
    xaxis: Object.assign({ gridcolor: css("--grid") }, x), yaxis: Object.assign({ gridcolor: css("--grid") }, y),
    legend: { orientation: "h", x: 0, y: -0.22, yanchor: "top" } }, extra);
  const cfg = { displaylogo: false, responsive: true };
  // One dot per ratio, reference plan in its own colour; dots need no zero baseline.
  const dots = (M) => {
    const rows = Object.entries(M).filter(([n]) => n !== "none").sort((a, b) => a[1].effectiveness - b[1].effectiveness);
    const traces = [false, true].map((ref) => {
      const r = rows.filter(([n]) => (n === REF) === ref);
      return { type: "scatter", mode: "markers", name: ref ? "Blume monthly (reference)" : "other ratios",
        y: r.map(([n]) => n), x: r.map(([, v]) => pct(v.effectiveness)), customdata: r.map(([n, v]) => tp(n, v)),
        marker: { size: 11, color: css(ref ? "--accent-2" : "--accent") },
        hovertemplate: `%{y}<br>%{x:.1f}% removed<br>%{customdata}<extra></extra>` };
    });
    return [traces, { automargin: true, categoryorder: "array", categoryarray: rows.map(([n]) => n) }];
  };
  function draw() {
    const [rt, ry] = dots(D.ratios);
    Plotly.react("c-ratios", rt, base({ title: "Variance removed before costs", ticksuffix: "%" }, ry), cfg);

    const x = Object.keys(D.bank);
    Plotly.react("c-bank", [
      { x, y: x.map((d) => D.bank[d]), mode: "lines", name: "rolling 252-day Bank NIFTY ratio (every 5th day)", line: { color: css("--accent"), width: 2 },
        hovertemplate: "%{x}: %{y:.2f}<extra></extra>" },
      { x: [x[0], x[x.length - 1]], y: [0, 0], mode: "lines", name: "zero (below: buy Bank NIFTY)",
        line: { color: css("--muted"), dash: "dash", width: 1 }, hoverinfo: "skip" }],
      base({}, { title: "Bank NIFTY short per ₹1 of book" }), cfg);

    const c = Object.entries(D.costs).filter(([n]) => n !== "none");
    Plotly.react("c-costs", [false, true].map((ref) => {
      const r = c.filter(([n]) => (n === REF) === ref);
      return { type: "scatter", mode: "markers", name: ref ? "Blume monthly (reference)" : "other ratios",
        x: r.map(([, v]) => pct(v.cost)), y: r.map(([, v]) => pct(v.effectiveness)),
        text: r.map(([n]) => n), customdata: r.map(([n, v]) => [tp(n, v), v.trades.toFixed(0)]),
        marker: { size: 11, color: css(ref ? "--accent-2" : "--accent") },
        hovertemplate: "%{text}<br>%{y:.1f}% removed, costs %{x:.2f}% a year<br>%{customdata[1]} orders a year, %{customdata[0]}<extra></extra>" };
    }), base({ title: "Cost a year (% of book)", ticksuffix: "%" }, { title: "Variance removed after costs", ticksuffix: "%" }), cfg);

    const P = Object.keys(D.checks), cols = ["--accent", "--green"];
    const names = Object.keys(D.checks[P[0]]).filter((n) => n !== "days" && n !== "none")
      .sort((a, b) => D.checks[P[0]][a].effectiveness - D.checks[P[0]][b].effectiveness);
    Plotly.react("c-checks", P.map((p, i) => ({ type: "scatter", mode: "markers", name: p,
      y: names, x: names.map((n) => pct(D.checks[p][n].effectiveness)), customdata: names.map((n) => tp(n, D.checks[p][n])),
      marker: { size: 11, color: css(cols[i]), symbol: i ? "diamond" : "circle" },
      hovertemplate: `%{y}<br>${p}: %{x:.1f}% removed<br>%{customdata}<extra></extra>` })),
      base({ title: "Variance removed after costs (%)", ticksuffix: "%" }, { automargin: true }), cfg);
  }
  matchMedia("(prefers-color-scheme: dark)").addEventListener("change", draw);
  draw();
})();
