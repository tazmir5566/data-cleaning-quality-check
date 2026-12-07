"""Shared, dependency-free SVG renderers for the B2B Lead Warriors portfolio (original artwork)."""
from xml.sax.saxutils import escape

NAVY, TEAL, LIGHT, MUTED, PANEL, LINE = "#0A1728", "#45D4C3", "#E8EEF5", "#A9B8CC", "#102238", "#24405F"
FONT = "system-ui, -apple-system, 'Segoe UI', Roboto, Helvetica, Arial, sans-serif"


def _motif(x, y):
    """Original abstract motif: a small network of nodes feeding one teal node (lead data -> clean record)."""
    pts = [(0, 10), (30, 70), (10, 130), (80, 40), (90, 110), (160, 75)]
    edges = [(0, 3), (1, 3), (1, 4), (2, 4), (3, 5), (4, 5)]
    out = []
    for a, b in edges:
        out.append(f'<line x1="{x+pts[a][0]}" y1="{y+pts[a][1]}" x2="{x+pts[b][0]}" y2="{y+pts[b][1]}" stroke="{TEAL}" stroke-opacity="0.45" stroke-width="2"/>')
    for i, (px, py) in enumerate(pts):
        last = i == len(pts) - 1
        out.append(f'<circle cx="{x+px}" cy="{y+py}" r="{12 if last else 6}" fill="{TEAL if last else NAVY}" stroke="{TEAL}" stroke-width="2"/>')
    return "".join(out)


def cover(title, tagline, alt_desc):
    t = escape(title)
    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1280 320" width="1280" height="320" role="img" aria-labelledby="t d">
<title id="t">{t} - B2B Lead Warriors</title>
<desc id="d">{escape(alt_desc)}</desc>
<rect width="1280" height="320" fill="{NAVY}"/>
<rect x="64" y="64" width="6" height="192" fill="{TEAL}"/>
<g font-family="{FONT}">
<text x="92" y="92" font-size="16" letter-spacing="3" fill="{TEAL}" font-weight="600">B2B LEAD WARRIORS</text>
<text x="92" y="160" font-size="46" font-weight="700" fill="{LIGHT}">{t}</text>
<text x="92" y="204" font-size="21" fill="{MUTED}">{escape(tagline)}</text>
<text x="92" y="246" font-size="15" fill="{MUTED}">Demonstration project on synthetic data</text>
</g>
<g transform="translate(1000 80)">{_motif(0, 0)}</g>
</svg>
'''


def sample_output(title, source_note, stats, bars, bars_title):
    """stats: up to 4 (label, value); bars: list of (label, number). Values are real numbers computed by the caller."""
    w, h = 1200, 222 + 16 + 34 * max(len(bars), 1) + 50
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img" aria-labelledby="t d">',
           f'<title id="t">Demo output: {escape(title)}</title>',
           f'<desc id="d">{escape(title)}. Demo output on synthetic data. Key figures: ' + "; ".join(f"{escape(str(l))} {escape(str(v))}" for l, v in stats)
           + ". " + escape(bars_title) + ": " + "; ".join(f"{escape(str(l))} {v}" for l, v in bars) + f'.</desc>',
           f'<rect width="{w}" height="{h}" fill="{NAVY}"/>',
           f'<g font-family="{FONT}">',
           f'<rect x="32" y="24" width="262" height="28" rx="14" fill="none" stroke="{TEAL}"/>',
           f'<text x="48" y="43" font-size="14" font-weight="700" letter-spacing="1" fill="{TEAL}">DEMO OUTPUT · SYNTHETIC</text>',
           f'<text x="308" y="43" font-size="15" fill="{MUTED}">{escape(source_note)}</text>',
           f'<text x="32" y="92" font-size="26" font-weight="700" fill="{LIGHT}">{escape(title)}</text>']
    n = max(len(stats), 1)
    tw = (w - 64 - (n - 1) * 16) / n
    for i, (l, v) in enumerate(stats):
        x = 32 + i * (tw + 16)
        out += [f'<rect x="{x:.0f}" y="112" width="{tw:.0f}" height="78" rx="8" fill="{PANEL}" stroke="{LINE}"/>',
                f'<text x="{x+16:.0f}" y="152" font-size="34" font-weight="700" fill="{TEAL}">{escape(str(v))}</text>',
                f'<text x="{x+16:.0f}" y="177" font-size="14" fill="{MUTED}">{escape(str(l))}</text>']
    y0 = 222
    out.append(f'<text x="32" y="{y0}" font-size="15" font-weight="600" fill="{LIGHT}">{escape(bars_title)}</text>')
    mx = max([b[1] for b in bars] + [1])
    for i, (l, v) in enumerate(bars):
        y = y0 + 16 + i * 34
        bw = 520 * (v / mx)
        out += [f'<text x="32" y="{y+17}" font-size="14" fill="{LIGHT}">{escape(str(l))}</text>',
                f'<rect x="300" y="{y+3}" width="{max(bw, 2):.0f}" height="18" rx="3" fill="{TEAL}"/>',
                f'<text x="{300+max(bw,2)+10:.0f}" y="{y+17}" font-size="14" fill="{LIGHT}">{v}</text>']
    out += [f'<text x="32" y="{h-18}" font-size="13" fill="{MUTED}">Figures are counts produced by this repository\'s code on its own synthetic sample. Not client results.</text>',
            '</g></svg>\n']
    return "\n".join(out)
