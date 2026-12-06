"""Static SVG charts for P01, standard library only.

Charts are views of the summary and rows; the CSV and summary JSON are the table view.
Layout uses log10, so coordinates may differ in the last digit across platforms; charts are
not part of the reproducibility hash. Palette: reference categorical slots 1-5, validated
for light and dark surfaces (slots 1-3 all-pairs for scatter, 1-5 adjacent for lines).
"""
import math
import os
from xml.sax.saxutils import escape

STYLE = """<style>
.viz{--surface:#ffffff;--ink:#191919;--ink2:#666666;--grid:#e7e7e7;--axis:#c2c2c2;--c1:#257de0;--c2:#f47230;--c3:#00b894;--c4:#f2a600;--c5:#ee7fac}
@media (prefers-color-scheme: dark){.viz{--surface:#191919;--ink:#efefef;--ink2:#9c9c9c;--grid:#303030;--axis:#474747;--c1:#338ced;--c2:#e76624;--c3:#00a888;--c4:#d28e05;--c5:#e24d8b}}
.viz text{font-family:system-ui,-apple-system,"Segoe UI",sans-serif;fill:var(--ink2);font-size:11px}
.viz .title{fill:var(--ink);font-size:15px;font-weight:600}
.viz .sub{font-size:12px}
.viz .head{fill:var(--ink);font-size:12px;font-weight:600}
.viz .tick{font-variant-numeric:tabular-nums}
.viz .grid{stroke:var(--grid);stroke-width:1}
.viz .axis{stroke:var(--axis);stroke-width:1}
.viz .line{fill:none;stroke-width:2;stroke-linejoin:round;stroke-linecap:round}
.viz .hit{fill:transparent}
</style>"""
SERIES = ["var(--c1)", "var(--c2)", "var(--c3)", "var(--c4)", "var(--c5)"]
SUPERSCRIPT = str.maketrans("-0123456789", "⁻⁰¹²³⁴⁵⁶⁷⁸⁹")


def size_label(n):
    for unit, shift in (("GiB", 30), ("MiB", 20), ("KiB", 10)):
        if n >= 1 << shift and n % (1 << shift) == 0:
            return "%d %s" % (n >> shift, unit)
    return "%d B" % n


def _num(x):
    return ("%.1f" % x).rstrip("0").rstrip(".")


class Svg:
    def __init__(self, width, height, title, subtitle_lines):
        self.w, self.h = width, height
        self.parts = ['<rect width="%d" height="%d" fill="var(--surface)"/>' % (width, height),
                      '<text class="title" x="24" y="30">%s</text>' % escape(title)]
        for i, line in enumerate(subtitle_lines):
            self.parts.append('<text class="sub" x="24" y="%d">%s</text>' % (50 + 16 * i, escape(line)))

    def add(self, s):
        self.parts.append(s)

    def text(self, x, y, s, cls="", anchor="start", rotate=None):
        transform = ' transform="rotate(%d %s %s)"' % (rotate, _num(x), _num(y)) if rotate else ""
        self.add('<text%s x="%s" y="%s" text-anchor="%s"%s>%s</text>' % (
            ' class="%s"' % cls if cls else "", _num(x), _num(y), anchor, transform, escape(s)))

    def line(self, x1, y1, x2, y2, cls):
        self.add('<line class="%s" x1="%s" y1="%s" x2="%s" y2="%s"/>' % (cls, _num(x1), _num(y1), _num(x2), _num(y2)))

    def dot(self, x, y, color, filled, tip):
        if filled:
            mark = '<circle cx="%s" cy="%s" r="4.5" fill="%s" stroke="var(--surface)" stroke-width="2"/>' % (_num(x), _num(y), color)
        else:
            mark = '<circle cx="%s" cy="%s" r="3.5" fill="var(--surface)" stroke="%s" stroke-width="1.5"/>' % (_num(x), _num(y), color)
        self.add('<g>%s<circle class="hit" cx="%s" cy="%s" r="10"><title>%s</title></circle></g>' % (mark, _num(x), _num(y), escape(tip)))

    def legend(self, x, y, entries):
        for label, color, filled in entries:
            self.dot(x + 5, y - 4, color, filled, label)
            self.text(x + 15, y, label)
            x += 24 + 6.5 * len(label)

    def render(self, desc):
        return ('<svg xmlns="http://www.w3.org/2000/svg" class="viz" width="%d" height="%d" viewBox="0 0 %d %d" role="img">'
                '<title>%s</title>%s%s</svg>\n') % (self.w, self.h, self.w, self.h, escape(desc), STYLE, "".join(self.parts))


class LogAxis:
    def __init__(self, lo, hi, a, b):
        self.lo, self.hi, self.a, self.b = math.log10(lo), math.log10(hi), a, b

    def __call__(self, v):
        return self.a + (math.log10(v) - self.lo) / (self.hi - self.lo) * (self.b - self.a)


def granularity_fronts(summary, rows, mode="equal_payload", capacity=16 << 30):
    """F1 small multiples: patterns x activities; x overhead, y touched/changed; series = metadata size."""
    fronts = {(g["activity"], g["pattern"]): {(gl, md) for gl, md, _ in g["front"]}
              for g in summary["granularity_fronts"] if g["mode"] == mode and g["capacity_bytes"] == capacity}
    pts = [r for r in rows if r["mode"] == mode and r["capacity_bytes"] == capacity and r["status"] == "accepted"
           and r["engines_per_bank"] == 1 and r["banks"] == 4]
    activities = sorted({r["activity"] for r in pts}, key=lambda a: int(a.split("/")[0]))
    patterns = [("contiguous", "contiguous run, worst offset"), ("random", "random 8 B elements"), ("clustered", "clustered 256 B (held-out)")]
    metas = sorted({r["metadata_bytes_per_block"] for r in pts})
    pw, ph, left, top, gx, gy = 176, 140, 112, 122, 18, 46
    width, height = left + 5 * pw + 4 * gx + 24, top + 3 * ph + 2 * gy + 64
    svg = Svg(width, height, "P01 granularity fronts: %s, %s" % (mode.replace("_", " "), size_label(capacity)),
              ["Each point is one (block size, metadata) design. Lower-left is better on both axes; filled points are nondominated",
               "on overhead, touched bytes per changed byte and dependency references (DC-0). Analytical counts, not measurements."])
    svg.legend(24, 92, [("%d B metadata per block" % m, SERIES[i], True) for i, m in enumerate(metas)] + [("dominated", "var(--ink2)", False)])
    xs_all = [r["overhead"] for r in pts]
    ys_all = [r[p + "_touched_per_changed"] for r in pts for p, _ in patterns]
    xlo, xhi = 10.0 ** math.floor(math.log10(min(xs_all))), 10.0 ** math.ceil(math.log10(max(xs_all)))
    yhi = 10 ** math.ceil(math.log10(max(ys_all)))
    for ci, activity in enumerate(activities):
        x0 = left + ci * (pw + gx)
        svg.text(x0 + pw / 2, top - 10, "activity %d%%" % int(activity.split("/")[0]), "head", "middle")
        for ri, (pattern, label) in enumerate(patterns):
            y0 = top + ri * (ph + gy)
            X, Y = LogAxis(xlo, xhi, x0, x0 + pw), LogAxis(1, yhi, y0 + ph, y0)
            if ci == 0:
                svg.text(left - 62, y0 + ph / 2, label, "head", "middle", rotate=-90)
            for e in [e for e in range(round(math.log10(xlo)) + 1, round(math.log10(xhi))) if e % 2 == 0]:
                svg.line(X(10.0 ** e), y0, X(10.0 ** e), y0 + ph, "grid")
                svg.text(X(10.0 ** e), y0 + ph + 14, ("10%s" % str(e).translate(SUPERSCRIPT)) if e else "1", "tick", "middle")
            for e in range(0, int(math.log10(yhi)) + 1):
                svg.line(x0, Y(10.0 ** e), x0 + pw, Y(10.0 ** e), "axis" if e == 0 else "grid")
                if ci == 0:
                    svg.text(x0 - 6, Y(10.0 ** e) + 4, "%d×" % 10 ** e, "tick", "end")
            front = fronts[(activity, pattern)]
            for r in sorted(pts, key=lambda r: (r["logical_block_bytes"], r["metadata_bytes_per_block"])):
                if r["activity"] != activity:
                    continue
                key = (r["logical_block_bytes"], r["metadata_bytes_per_block"])
                value = r[pattern + "_touched_per_changed"]
                tip = "%s blocks, %d B metadata: overhead %.4g%%, touched/changed %.4g, %s references%s" % (
                    size_label(key[0]), key[1], 100 * r["overhead"], value, r["refs_dc0"], " (nondominated)" if key in front else "")
                svg.dot(X(r["overhead"]), Y(value), SERIES[metas.index(key[1])], key in front, tip)
    bottom = top + 3 * ph + 2 * gy
    svg.text(left + (5 * pw + 4 * gx) / 2, bottom + 36, "capacity overhead = metadata / payload (log)", "", "middle")
    svg.text(20, top + 3 * ph / 2 + gy, "touched bytes per changed byte (log)", "", "middle", rotate=-90)
    return svg.render("P01 granularity fronts small multiples, %s %s" % (mode, size_label(capacity)))


def stranding(rows, capacities=(4 << 30, 16 << 30), metadata=8):
    """Equal physical capacity: lost payload fraction vs block size, one line per bank count."""
    pts = [r for r in rows if r["mode"] == "equal_physical" and r["engines_per_bank"] == 1 and r["activity"] == "100/100"
           and r["metadata_bytes_per_block"] == metadata]
    blocks = sorted({r["logical_block_bytes"] for r in pts})
    banks = sorted({r["banks"] for r in pts})
    pw, ph, left, top, gx = 380, 260, 70, 132, 120
    width, height = left + 2 * pw + gx + 90, top + ph + 70
    svg = Svg(width, height, "P01 equal physical capacity: payload lost to metadata and stranding (%d B metadata)" % metadata,
              ["Metadata is co-located in each bank and blocks do not span banks, so coarse blocks leave unusable space.",
               "Missing point: a 64 MiB block plus metadata does not fit a 64 MiB bank (rejected, E-BLOCK-EXCEEDS-BANK)."])
    svg.legend(24, 92, [("%d banks" % b, SERIES[i], True) for i, b in enumerate(banks)])
    ymax = 0.5
    for pi, capacity in enumerate(capacities):
        x0 = left + pi * (pw + gx)
        step = pw / (len(blocks) - 1)
        X = {b: x0 + i * step for i, b in enumerate(blocks)}
        Y = lambda v: top + ph - v / ymax * ph
        svg.text(x0, top - 8, "physical capacity %s" % size_label(capacity), "head")
        for v in (0, 0.1, 0.2, 0.3, 0.4, 0.5):
            svg.line(x0, Y(v), x0 + pw, Y(v), "axis" if v == 0 else "grid")
            svg.text(x0 - 6, Y(v) + 4, "%d%%" % round(100 * v), "tick", "end")
        for b in blocks:
            svg.text(X[b], top + ph + 16, size_label(b).replace(" ", " "), "tick", "middle")
        ends = []
        for i, nb in enumerate(banks):
            series = sorted((r["logical_block_bytes"], r["overhead"]) for r in pts
                            if r["capacity_bytes"] == capacity and r["banks"] == nb and r["status"] == "accepted")
            path = " ".join(("M" if j == 0 else "L") + "%s %s" % (_num(X[b]), _num(Y(v))) for j, (b, v) in enumerate(series))
            svg.add('<path class="line" d="%s" stroke="%s"/>' % (path, SERIES[i]))
            for b, v in series:
                svg.dot(X[b], Y(v), SERIES[i], True, "%d banks, %s blocks: %.4g%% of capacity lost" % (nb, size_label(b), 100 * v))
            ends.append((series[-1], nb))
        for (b, v), nb in ends:
            if b == blocks[-1] and v >= 0.03:
                svg.text(X[b] + 10, Y(v) + 4, "%d banks %g%%" % (nb, 100 * v))
        svg.text(x0 + pw / 2, top + ph + 38, "logical block size", "", "middle")
    svg.text(24, top + ph / 2, "lost payload fraction", "", "middle", rotate=-90)
    return svg.render("P01 equal physical stranding by block size and bank count")


def engine_trade(rows, mode="equal_payload", capacity=16 << 30, block=262144, metadata=32):
    """F2 view: busiest-engine touched bytes vs total engines for one selected design."""
    series_def = [("random", "1/100", "random 8 B, 1%"), ("contiguous", "50/100", "contiguous, 50%"), ("contiguous", "1/100", "contiguous, 1%")]
    pts = [r for r in rows if (r["mode"], r["capacity_bytes"], r["logical_block_bytes"], r["metadata_bytes_per_block"], r["status"])
           == (mode, capacity, block, metadata, "accepted")]
    pw, ph, left, top = 560, 300, 90, 110
    width, height = left + pw + 150, top + ph + 70
    svg = Svg(width, height, "P01 engine trade: %s blocks, %d B metadata, %s %s" % (size_label(block), metadata, mode.replace("_", " "), size_label(capacity)),
              ["Lower bound on bytes the busiest engine touches per epoch, balanced placement. Every engine count is nondominated:",
               "more engines always lower the bound and P01 has no engine cost model, so it cannot pick an engine ratio."])
    svg.legend(24, 92, [(label, SERIES[i], True) for i, (_, _, label) in enumerate(series_def)])
    data = []
    for pattern, activity, label in series_def:
        best = {}
        for r in pts:
            if r["activity"] == activity:
                v = r[pattern + "_critical_lb"]
                best[r["engines"]] = min(best.get(r["engines"], v), v)
        data.append(sorted(best.items()))
    engines = sorted({e for d in data for e, _ in d})
    values = [v for d in data for _, v in d]
    ylo, yhi = 2 ** math.floor(math.log2(min(values))), 2 ** math.ceil(math.log2(max(values)))
    X, Y = LogAxis(engines[0], engines[-1], left, left + pw), LogAxis(ylo, yhi, top + ph, top)
    k = math.floor(math.log2(ylo))
    while 2 ** k <= yhi:
        if k % 4 == 0:
            svg.line(left, Y(2 ** k), left + pw, Y(2 ** k), "grid")
            svg.text(left - 6, Y(2 ** k) + 4, size_label(2 ** k), "tick", "end")
        k += 1
    svg.line(left, top + ph, left + pw, top + ph, "axis")
    for e in engines:
        svg.text(X(e), top + ph + 16, str(e), "tick", "middle")
    for i, ((pattern, activity, label), d) in enumerate(zip(series_def, data)):
        path = " ".join(("M" if j == 0 else "L") + "%s %s" % (_num(X(e)), _num(Y(v))) for j, (e, v) in enumerate(d))
        svg.add('<path class="line" d="%s" stroke="%s"/>' % (path, SERIES[i]))
        for e, v in d:
            svg.dot(X(e), Y(v), SERIES[i], True, "%s: %d engines, busiest engine >= %s B" % (label, e, format(int(v), ",")))
        svg.text(X(d[-1][0]) + 10, Y(d[-1][1]) + 4, label)
    svg.text(left + pw / 2, top + ph + 38, "total engines = banks × engines per bank (log)", "", "middle")
    svg.text(24, top + ph / 2, "busiest-engine touched bytes (log)", "", "middle", rotate=-90)
    return svg.render("P01 engine trade for the selected design")


def write_all(summary, rows, out_dir):
    os.makedirs(out_dir, exist_ok=True)
    charts = {"p01_granularity_fronts_equal_payload_16GiB.svg": granularity_fronts(summary, rows),
              "p01_equal_physical_stranding.svg": stranding(rows),
              "p01_engine_trade_256KiB_32B.svg": engine_trade(rows)}
    for name, text in charts.items():
        with open(os.path.join(out_dir, name), "w", encoding="utf-8", newline="\n") as f:
            f.write(text)
    return sorted(charts)
