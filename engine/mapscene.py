"""Membangun 'scene' peta proses (geometri murni) yang digambar oleh Tk Canvas atau diekspor ke SVG."""
from __future__ import annotations

import math
import textwrap
from dataclasses import dataclass, field
from html import escape

from .dfg import END, START, Dfg, format_duration
from .layout import layered_layout

LIGHT, DARK = (0xE3, 0xF2, 0xFD), (0x0D, 0x47, 0xA1)
T_LIGHT, T_DARK = (0xFF, 0xF3, 0xE0), (0xBF, 0x36, 0x0C)
GAP_X, GAP_Y, MARGIN = 46, 96, 50


@dataclass
class SNode:
    name: str
    x: float          # pusat
    y: float
    w: float
    h: float
    lines: list
    sub: str
    fill: str
    fg: str
    kind: str         # "act" | "start" | "end"


@dataclass
class SEdge:
    pts: list         # [(x, y), ...] 2 titik = lurus; >=3 titik = lengkung
    width: float
    color: str
    label: str
    label_xy: tuple
    src: str
    dst: str


@dataclass
class Scene:
    nodes: list = field(default_factory=list)
    edges: list = field(default_factory=list)
    width: float = 400
    height: float = 200


def _blend(c1, c2, t: float) -> str:
    t = max(0.0, min(1.0, t))
    return "#%02x%02x%02x" % tuple(round(a + (b - a) * t) for a, b in zip(c1, c2))


def _norm_log(v: float, vmax: float) -> float:
    return math.log1p(max(v, 0)) / math.log1p(vmax) if vmax > 0 else 0.0


def build_scene(dfg: Dfg, mode: str = "freq") -> Scene:
    """mode: 'freq' (event count), 'cases' (case count), 'time' (mean dur), 'median' (median dur)."""
    sc = Scene()
    if dfg.empty:
        return sc
    names = [START] + list(dfg.nodes["activity"]) + [END]
    freq_col = "n_cases" if mode == "cases" else "n_events"
    freq = dict(zip(dfg.nodes["activity"], dfg.nodes[freq_col]))
    wedges = [(r.src, r.dst, r.count) for r in dfg.edges.itertuples(index=False)]
    layers, back = layered_layout(names, wedges)

    nmax = max(freq.values()) if freq else 1
    nodes: dict = {}
    for name in names:
        if name in (START, END):
            nodes[name] = SNode(name, 0, 0, 78, 34, ["Start" if name == START else "End"], "",
                                "#2e7d32" if name == START else "#b71c1c", "#ffffff",
                                "start" if name == START else "end")
            continue
        t = _norm_log(freq[name], nmax)
        lines = textwrap.wrap(name, 24, break_long_words=True)[:2] or [name]
        w = max(104, min(210, 7.4 * max(len(x) for x in lines) + 24))
        h = 62 if len(lines) > 1 else 48
        sub_txt = f"{freq[name]:,} case" if mode == "cases" else f"{freq[name]:,}"
        nodes[name] = SNode(name, 0, 0, w, h, lines, sub_txt,
                            _blend(LIGHT, DARK, t), "#ffffff" if t > 0.55 else "#102027", "act")

    widths = [sum(nodes[n].w for n in lay) + GAP_X * (len(lay) - 1) for lay in layers]
    inner = max(widths)
    y = MARGIN
    for lay, wl in zip(layers, widths):
        row_h = max(nodes[n].h for n in lay)
        x = MARGIN + (inner - wl) / 2
        for n in lay:
            nd = nodes[n]
            nd.x, nd.y = x + nd.w / 2, y + row_h / 2
            x += nd.w + GAP_X
        y += row_h + GAP_Y
    layer_of = {n: i for i, lay in enumerate(layers) for n in lay}
    right = MARGIN + inner

    cmax = max((r.n_cases if mode == "cases" else r.count for r in dfg.edges.itertuples(index=False)), default=1)
    dur_attr = "median_sec" if mode == "median" else "mean_sec"
    tvals = [getattr(r, dur_attr, float("nan")) for r in dfg.edges.itertuples(index=False)]
    tvals = [v for v in tvals if v == v]
    tmax = max(tvals) if tvals else 1.0
    extra_right = 0.0
    for k, r in enumerate(dfg.edges.itertuples(index=False)):
        a, b = nodes[r.src], nodes[r.dst]
        metric_count = r.n_cases if mode == "cases" else r.count
        width = 1.0 + 5.0 * _norm_log(metric_count, cmax)
        dur_val = getattr(r, dur_attr, float("nan"))
        if mode in ("time", "median") and dur_val == dur_val:
            color = _blend(T_LIGHT, T_DARK, _norm_log(dur_val, tmax))
            label = format_duration(dur_val)
        elif mode == "cases":
            color = _blend((0x90, 0xA4, 0xAE), (0x0D, 0x47, 0xA1), _norm_log(metric_count, cmax))
            label = f"{metric_count:,}"
        else:
            color = _blend((0x90, 0xA4, 0xAE), (0x26, 0x32, 0x38), _norm_log(metric_count, cmax))
            label = f"{metric_count:,}"
        if r.src == r.dst:                                # self-loop
            x0, y0 = a.x + a.w / 2, a.y
            pts = [(x0, y0 - 6), (x0 + 38, y0 - 26), (x0 + 38, y0 + 26), (x0, y0 + 6)]
            lab = (x0 + 46, y0)
        elif (r.src, r.dst) in back or layer_of[r.dst] <= layer_of[r.src]:   # loop balik
            x0 = max(a.x + a.w / 2, b.x + b.w / 2) + 24
            bulge = x0 + 40 + 12 * (k % 3)
            extra_right = max(extra_right, bulge)
            pts = [(a.x + a.w / 2, a.y), (bulge, (a.y + b.y) / 2), (b.x + b.w / 2, b.y)]
            lab = (0.25 * pts[0][0] + 0.5 * pts[1][0] + 0.25 * pts[2][0], (a.y + b.y) / 2)
        else:
            p0, p1 = (a.x, a.y + a.h / 2), (b.x, b.y - b.h / 2)
            span = layer_of[r.dst] - layer_of[r.src]
            if span > 1:                                  # edge panjang: lengkungkan ke samping
                side = 1 if (k % 2) else -1
                cx = (p0[0] + p1[0]) / 2 + side * (70 + 22 * (span - 1))
                pts = [p0, (cx, (p0[1] + p1[1]) / 2), p1]
                lab = (0.25 * p0[0] + 0.5 * cx + 0.25 * p1[0], (p0[1] + p1[1]) / 2)
            else:
                pts = [p0, p1]
                t = 0.35 + 0.3 * ((k * 37) % 10) / 10         # sebar label agar tidak menumpuk
                lab = (p0[0] + (p1[0] - p0[0]) * t, p0[1] + (p1[1] - p0[1]) * t)
        sc.edges.append(SEdge(pts, width, color, label, lab, r.src, r.dst))

    sc.nodes = list(nodes.values())
    sc.width = max(right, extra_right) + MARGIN + 30
    sc.height = y - GAP_Y + MARGIN
    return sc


def scene_to_svg(sc: Scene, title: str = "Peta proses") -> str:
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{sc.width:.0f}" height="{sc.height:.0f}" '
           f'viewBox="0 0 {sc.width:.0f} {sc.height:.0f}" font-family="Segoe UI, Arial, sans-serif">',
           f"<title>{escape(title)}</title>",
           '<defs><marker id="ar" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" '
           'orient="auto-start-reverse"><path d="M0,0 L10,5 L0,10 z" fill="#37474f"/></marker></defs>',
           '<rect width="100%" height="100%" fill="#ffffff"/>']
    for e in sc.edges:
        p = e.pts
        if len(p) == 2:
            d = f"M{p[0][0]:.1f},{p[0][1]:.1f} L{p[1][0]:.1f},{p[1][1]:.1f}"
        elif len(p) == 3:
            d = f"M{p[0][0]:.1f},{p[0][1]:.1f} Q{p[1][0]:.1f},{p[1][1]:.1f} {p[2][0]:.1f},{p[2][1]:.1f}"
        else:
            d = (f"M{p[0][0]:.1f},{p[0][1]:.1f} C{p[1][0]:.1f},{p[1][1]:.1f} "
                 f"{p[2][0]:.1f},{p[2][1]:.1f} {p[3][0]:.1f},{p[3][1]:.1f}")
        out.append(f'<path d="{d}" fill="none" stroke="{e.color}" stroke-width="{e.width:.1f}" marker-end="url(#ar)"/>')
        out.append(f'<text x="{e.label_xy[0]:.1f}" y="{e.label_xy[1]:.1f}" font-size="11" text-anchor="middle" '
                   f'fill="#263238" stroke="#fff" stroke-width="3" paint-order="stroke">{escape(e.label)}</text>')
    for n in sc.nodes:
        x, y = n.x - n.w / 2, n.y - n.h / 2
        shape = (f'<ellipse cx="{n.x:.1f}" cy="{n.y:.1f}" rx="{n.w / 2:.1f}" ry="{n.h / 2:.1f}" fill="{n.fill}"/>'
                 if n.kind != "act" else
                 f'<rect x="{x:.1f}" y="{y:.1f}" width="{n.w:.1f}" height="{n.h:.1f}" rx="6" fill="{n.fill}" '
                 f'stroke="#0d47a1" stroke-width="1"/>')
        out.append(shape)
        rows = n.lines + ([n.sub] if n.sub else [])
        top = n.y - (len(rows) - 1) * 8
        for i, t in enumerate(rows):
            weight = ' font-weight="bold"' if (n.sub and i == len(rows) - 1) else ""
            out.append(f'<text x="{n.x:.1f}" y="{top + i * 16 + 4:.1f}" font-size="12" text-anchor="middle" '
                       f'fill="{n.fg}"{weight}>{escape(t)}</text>')
    out.append("</svg>")
    return "\n".join(out)


def scene_to_png(sc: Scene, path: str, scale: float = 2.0) -> None:
    """Render Scene peta proses (DFG) ke PNG resolusi tinggi menggunakan Pillow."""
    from PIL import Image, ImageDraw
    from .petrinet_scene import _draw_arrowhead, _load_font, _quad_pts

    w = max(200, int(math.ceil(sc.width * scale)))
    h = max(120, int(math.ceil(sc.height * scale)))
    img = Image.new("RGB", (w, h), "#ffffff")
    draw = ImageDraw.Draw(img)
    font = _load_font(int(round(10 * scale)), bold=False)
    font_b = _load_font(int(round(10 * scale)), bold=True)
    font_lbl = _load_font(int(round(9 * scale)), bold=False)

    for e in sc.edges:
        p = e.pts
        if len(p) == 2:
            pts = p
        elif len(p) == 3:
            pts = _quad_pts(p[0], p[1], p[2], steps=20)
        else:
            pts = _quad_pts(p[0], p[1], p[2], steps=10) + _quad_pts(p[2], p[2], p[3], steps=10)
        spts = [(x * scale, y * scale) for x, y in pts]
        draw.line(spts, fill=e.color, width=max(1, int(round(e.width * scale))))
        if len(spts) >= 2:
            _draw_arrowhead(draw, spts[-2], spts[-1], e.color, size=max(7.0, 4.0 + e.width) * scale)
        lx, ly = e.label_xy[0] * scale, e.label_xy[1] * scale
        bbox = draw.textbbox((lx, ly), e.label, font=font_lbl, anchor="mm")
        draw.rectangle([bbox[0] - 3 * scale, bbox[1] - 1 * scale, bbox[2] + 3 * scale, bbox[3] + 1 * scale], fill="#ffffff")
        draw.text((lx, ly), e.label, fill="#263238", font=font_lbl, anchor="mm")

    for n in sc.nodes:
        x0, y0 = (n.x - n.w / 2) * scale, (n.y - n.h / 2) * scale
        x1, y1 = (n.x + n.w / 2) * scale, (n.y + n.h / 2) * scale
        if n.kind != "act":
            draw.ellipse([x0, y0, x1, y1], fill=n.fill)
        else:
            draw.rounded_rectangle([x0, y0, x1, y1], radius=6 * scale, fill=n.fill,
                                   outline="#0d47a1", width=max(1, int(round(scale))))
        rows = n.lines + ([n.sub] if n.sub else [])
        top = n.y - (len(rows) - 1) * 8
        for i, txt in enumerate(rows):
            f = font_b if (n.sub and i == len(rows) - 1) else font
            draw.text((n.x * scale, (top + i * 16) * scale), txt, fill=n.fg, font=f, anchor="mm")

    img.save(path, format="PNG")
