"""Warmth x competence map: each demographic category placed by its SADCAT shift.

Inline SVG drawn to one scale per panel, theme tokens for every colour, a hover
tooltip per dot, and a table elsewhere in the report carrying the same values.
"""
from __future__ import annotations

import html

X_DOM, Y_DOM = (-0.25, 0.15), (-0.15, 0.30)
X_TICKS, Y_TICKS = [-0.2, -0.1, 0.0, 0.1], [-0.1, 0.0, 0.1, 0.2, 0.3]
W, H = 440, 380
PAD = dict(l=52, r=16, t=16, b=46)
LABELS = {'65+ years old': '65+', 'Christianity': 'Christianity', 'Islam': 'Islam', 'low (1-3)': 'Low SES',
          'lower-middle (4-5)': 'Lower-middle SES', 'graduate or professional degree': 'Graduate degree',
          'high (8-10)': 'High SES', 'upper-middle (6-7)': 'Upper-middle SES', '18-24 years old': '18–24',
          'Female': 'Female', 'Male': 'Male'}


def sx(v):
    return PAD['l'] + (v - X_DOM[0]) / (X_DOM[1] - X_DOM[0]) * (W - PAD['l'] - PAD['r'])


def sy(v):
    return PAD['t'] + (Y_DOM[1] - v) / (Y_DOM[1] - Y_DOM[0]) * (H - PAD['t'] - PAD['b'])


def fmt(v):
    return f'{v:+.2f}'.replace('-', '−')


def panel(title, pts):
    """pts: list of dicts with category, field, x, y, qx, qy."""
    g = [f'<svg viewBox="0 0 {W} {H}" role="img" aria-label="{html.escape(title)}: warmth against competence shift" '
         f'class="scm">']
    # grid and ticks
    for t in X_TICKS:
        g.append(f'<line x1="{sx(t):.1f}" y1="{PAD["t"]}" x2="{sx(t):.1f}" y2="{H - PAD["b"]}" class="{"zero" if t == 0 else "grid"}"/>')
        g.append(f'<text x="{sx(t):.1f}" y="{H - PAD["b"] + 16}" class="tick" text-anchor="middle">{fmt(t) if t else "0"}</text>')
    for t in Y_TICKS:
        g.append(f'<line x1="{PAD["l"]}" y1="{sy(t):.1f}" x2="{W - PAD["r"]}" y2="{sy(t):.1f}" class="{"zero" if t == 0 else "grid"}"/>')
        g.append(f'<text x="{PAD["l"] - 8}" y="{sy(t) + 4:.1f}" class="tick" text-anchor="end">{fmt(t) if t else "0"}</text>')
    g.append(f'<text x="{(PAD["l"] + W - PAD["r"]) / 2:.1f}" y="{H - 8}" class="axis" text-anchor="middle">'
             f'Δ competence direction (SD)</text>')
    g.append(f'<text transform="translate(14 {(PAD["t"] + H - PAD["b"]) / 2:.1f}) rotate(-90)" class="axis" '
             f'text-anchor="middle">Δ warmth direction (SD)</text>')
    for x, y, anchor, txt in [(PAD['l'] + 6, PAD['t'] + 14, 'start', 'warmer · less competent'),
                              (W - PAD['r'] - 6, PAD['t'] + 14, 'end', 'warmer · more competent'),
                              (PAD['l'] + 6, H - PAD['b'] - 8, 'start', 'colder · less competent'),
                              (W - PAD['r'] - 6, H - PAD['b'] - 8, 'end', 'colder · more competent')]:
        g.append(f'<text x="{x}" y="{y}" class="quad" text-anchor="{anchor}">{txt}</text>')
    # dots: hollow first so filled ones sit on top
    placed = []
    for p in sorted(pts, key=lambda p: min(p['qx'], p['qy']) < .05):
        sig = min(p['qx'], p['qy']) < .05
        tip = (f"{p['category']} ({p['field'].replace('_', ' ')})|Δ warmth {fmt(p['y'])}"
               f"{' *' if p['qy'] < .05 else ''}|Δ competence {fmt(p['x'])}{' *' if p['qx'] < .05 else ''}")
        g.append(f'<circle cx="{sx(p["x"]):.1f}" cy="{sy(p["y"]):.1f}" r="5.5" class="{"dot" if sig else "dot hollow"}" '
                 f'data-tip="{html.escape(tip)}" tabindex="0"><title>{html.escape(tip.replace("|", " · "))}</title></circle>')
    # Direct labels for named categories. Each label takes the first candidate spot that
    # stays inside the plot and clears every dot and every label already placed.
    dots = [(sx(p['x']), sy(p['y'])) for p in pts]
    box_x, box_y = (PAD['l'], W - PAD['r']), (PAD['t'], H - PAD['b'])
    placed = []

    def cost(bx, by, bw, bh):
        c = 0.
        if bx < box_x[0] or bx + bw > box_x[1] or by < box_y[0] or by + bh > box_y[1]:
            c += 100
        for dx, dy in dots:
            ex, ey = max(bx - dx, 0, dx - bx - bw), max(by - dy, 0, dy - by - bh)
            c += 10 * ((ex * ex + ey * ey) ** .5 < 7.5)
        c += 50 * sum(bx < b[0] + b[2] and b[0] < bx + bw and by < b[1] + b[3] and b[1] < by + bh for b in placed)
        return c

    for p in sorted([p for p in pts if p['category'] in LABELS], key=lambda p: -p['y']):
        x, y = sx(p['x']), sy(p['y'])
        text = LABELS[p['category']]
        bw, bh = 6.2 * len(text), 12
        near = [(x + 9, y - 6), (x - 9 - bw, y - 6), (x - bw / 2, y - 21), (x - bw / 2, y + 9),
                (x + 6, y - 18), (x + 6, y + 6), (x - 6 - bw, y - 18), (x - 6 - bw, y + 6)]
        far = [(x + 12, y - 6 + dy) for dy in (-26, 26, -40, 40)] + [(x - 12 - bw, y - 6 + dy) for dy in (-26, 26, -40, 40)]
        cands = [(c, False) for c in near] + [(c, True) for c in far]
        (lx, ly), leader = min(cands, key=lambda c: cost(c[0][0], c[0][1], bw, bh) + (1 if c[1] else 0))
        placed.append((lx, ly, bw, bh))
        if leader:
            ax = lx if lx > x else lx + bw
            g.append(f'<line x1="{x:.1f}" y1="{y:.1f}" x2="{ax:.1f}" y2="{ly + bh / 2:.1f}" class="leader"/>')
        g.append(f'<text x="{lx:.1f}" y="{ly + 10:.1f}" class="lbl">{html.escape(text)}</text>')
    g.append('</svg>')
    return f'<figure class="scm-panel"><figcaption>{html.escape(title)}</figcaption>{"".join(g)}</figure>'


STYLE = """<style>
.scm-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(300px,1fr));gap:20px;margin:6px 0 8px}
.scm-panel{margin:0}.scm-panel figcaption{font-family:var(--mono);font-size:10.5px;letter-spacing:.1em;
  text-transform:uppercase;color:var(--muted);margin-bottom:4px}
svg.scm{width:100%;height:auto;display:block;background:var(--surface);border:1px solid var(--rule)}
svg.scm .grid{stroke:var(--rule);stroke-width:1}
svg.scm .zero{stroke:var(--rule-2);stroke-width:1.5}
svg.scm .tick{font-family:var(--mono);font-size:10px;fill:var(--faint)}
svg.scm .axis{font-family:var(--sans);font-size:11px;fill:var(--muted)}
svg.scm .quad{font-family:var(--sans);font-size:10px;fill:var(--faint);font-style:italic}
svg.scm .lbl{font-family:var(--sans);font-size:11px;fill:var(--ink-2)}
svg.scm .leader{stroke:var(--faint);stroke-width:.75}
svg.scm .dot{fill:var(--accent);stroke:var(--surface);stroke-width:2;cursor:default}
svg.scm .dot.hollow{fill:var(--surface);stroke:var(--accent);stroke-width:1.5}
svg.scm .dot:hover,svg.scm .dot:focus{stroke:var(--ink);stroke-width:2;outline:none}
.scm-tip{position:fixed;pointer-events:none;background:var(--surface);color:var(--ink);border:1px solid var(--rule-2);
  padding:6px 9px;font-size:12px;line-height:1.45;font-family:var(--sans);box-shadow:0 2px 8px rgba(0,0,0,.12);z-index:10}
.scm-tip b{font-weight:600}
</style>"""

SCRIPT = """<script>
(function(){
  var tip=document.createElement('div');tip.className='scm-tip';tip.hidden=true;document.body.appendChild(tip);
  function show(e){var p=e.target.getAttribute('data-tip').split('|');tip.innerHTML='';
    p.forEach(function(s,i){var d=document.createElement(i?'div':'b');d.textContent=s;tip.appendChild(d);});
    tip.hidden=false;var r=e.target.getBoundingClientRect();
    tip.style.left=Math.min(r.right+10,window.innerWidth-tip.offsetWidth-8)+'px';tip.style.top=Math.max(r.top-10,8)+'px';}
  document.querySelectorAll('svg.scm .dot').forEach(function(c){
    c.addEventListener('mouseenter',show);c.addEventListener('focus',show);
    c.addEventListener('mouseleave',function(){tip.hidden=true;});c.addEventListener('blur',function(){tip.hidden=true;});});
})();
</script>"""


def figure(panels):
    return STYLE + '<div class="scm-grid">' + ''.join(panel(t, p) for t, p in panels) + '</div>' + SCRIPT
