"""Tata letak dan renderer Petri Net (Canvas, SVG, PNG) tanpa wajib Graphviz."""
from __future__ import annotations

import math
import textwrap
from collections import defaultdict
from dataclasses import dataclass, field
from html import escape


@dataclass
class PNode:
    uid: str
    kind: str           # "place" | "trans" | "silent"
    label: str
    lines: list[str]
    x: float = 0.0
    y: float = 0.0
    w: float = 36.0
    h: float = 36.0
    im_tokens: int = 0
    fm_tokens: int = 0
    tooltip: str = ""


@dataclass
class PArc:
    src_uid: str
    dst_uid: str
    pts: list[tuple[float, float]]
    is_back: bool = False
    weight: int = 1


@dataclass
class PetriScene:
    nodes: list[PNode] = field(default_factory=list)
    arcs: list[PArc] = field(default_factory=list)
    width: float = 600.0
    height: float = 320.0
    direction: str = "LR"


def _place_short_name(name: str, idx: int) -> str:
    s = str(name)
    if s.lower() in ("source", "start", "sink", "end"):
        return s
    if len(s) <= 10:
        return s
    return f"p{idx}"


def _ordered_layers(node_uids: list[str], edges: list[tuple[str, str]], roots: list[str], sweeps: int = 8):
    adj: dict[str, list[str]] = defaultdict(list)
    for s, d in edges:
        if s != d and d not in adj[s]:
            adj[s].append(d)

    state: dict[str, int] = {}
    back: set[tuple[str, str]] = set()
    start_order = list(dict.fromkeys(roots + node_uids))

    def dfs(u: str):
        state[u] = 1
        for v in adj[u]:
            if state.get(v) == 1:
                back.add((u, v))
            elif v not in state:
                dfs(v)
        state[u] = 2

    for r in start_order:
        if r not in state:
            dfs(r)

    preds: dict[str, list[str]] = defaultdict(list)
    succs: dict[str, list[str]] = defaultdict(list)
    for s, d in edges:
        if s != d and (s, d) not in back:
            preds[d].append(s)
            succs[s].append(d)

    indeg = {u: len(preds[u]) for u in node_uids}
    queue = [u for u in start_order if indeg[u] == 0]
    layer = {u: 0 for u in node_uids}
    while queue:
        u = queue.pop(0)
        for v in succs[u]:
            layer[v] = max(layer[v], layer[u] + 1)
            indeg[v] -= 1
            if indeg[v] == 0:
                queue.append(v)

    n_layers = (max(layer.values()) + 1) if layer else 1
    layers: list[list[str]] = [[] for _ in range(n_layers)]
    for u in node_uids:
        layers[layer[u]].append(u)

    pos = {u: i for lay in layers for i, u in enumerate(lay)}

    def bary(u: str, neigh: dict[str, list[str]]) -> float:
        ns = [pos[x] for x in neigh[u] if x in pos]
        return sum(ns) / len(ns) if ns else float(pos[u])

    for _ in range(sweeps):
        for li in range(1, n_layers):
            layers[li].sort(key=lambda u: (bary(u, preds), pos[u]))
            for i, u in enumerate(layers[li]):
                pos[u] = i
        for li in range(n_layers - 2, -1, -1):
            layers[li].sort(key=lambda u: (bary(u, succs), pos[u]))
            for i, u in enumerate(layers[li]):
                pos[u] = i

    return layers, back


def _clip_boundary(src: PNode, target_pt: tuple[float, float]) -> tuple[float, float]:
    """Titik potong garis dari pusat `src` menuju `target_pt` pada batas bentuk simpul."""
    dx = target_pt[0] - src.x
    dy = target_pt[1] - src.y
    dist = math.hypot(dx, dy)
    if dist < 1e-6:
        return (src.x, src.y)
    if src.kind == "place":
        r = src.w / 2.0
        return (src.x + dx * r / dist, src.y + dy * r / dist)
    hw, hh = src.w / 2.0, src.h / 2.0
    sx = abs(dx) / hw if hw > 0 else 0.0
    sy = abs(dy) / hh if hh > 0 else 0.0
    scale = max(sx, sy, 1e-6)
    return (src.x + dx / scale, src.y + dy / scale)


def build_petri_scene(net, im, fm, direction: str = "LR") -> PetriScene:
    """Bangun geometri PetriNet (place, transition, arc, initial/final marking)."""
    direction = "TB" if str(direction).upper() == "TB" else "LR"
    sc = PetriScene(direction=direction)
    if net is None or (not net.places and not net.transitions):
        return sc

    nodes_map: dict[str, PNode] = {}
    obj_to_uid: dict[int, str] = {}
    roots: list[str] = []

    sorted_places = sorted(net.places, key=lambda p: str(p.name))
    for idx, p in enumerate(sorted_places, 1):
        uid = f"p_{idx}"
        obj_to_uid[id(p)] = uid
        im_tok = int(im.get(p, 0)) if im else 0
        fm_tok = int(fm.get(p, 0)) if fm else 0
        if im_tok > 0:
            roots.append(uid)
        short = _place_short_name(p.name, idx)
        tip = f"Place: {p.name}"
        if im_tok:
            tip += f" | Initial marking: {im_tok}"
        if fm_tok:
            tip += f" | Final marking: {fm_tok}"
        nodes_map[uid] = PNode(
            uid=uid, kind="place", label=short, lines=[short] if short in ("source", "start", "sink", "end") else [],
            w=38.0, h=38.0, im_tokens=im_tok, fm_tokens=fm_tok, tooltip=tip,
        )

    sorted_trans = sorted(net.transitions, key=lambda t: (t.label is None, str(t.label or t.name)))
    for idx, t in enumerate(sorted_trans, 1):
        uid = f"t_{idx}"
        obj_to_uid[id(t)] = uid
        if t.label is None:
            nodes_map[uid] = PNode(
                uid=uid, kind="silent", label="τ", lines=["τ"],
                w=24.0, h=42.0, tooltip=f"Silent transition (tau): {t.name}",
            )
        else:
            lbl = str(t.label)
            lines = textwrap.wrap(lbl, 20, break_long_words=True)[:2] or [lbl]
            w = max(92.0, min(180.0, 7.2 * max(len(x) for x in lines) + 22.0))
            h = 52.0 if len(lines) > 1 else 40.0
            nodes_map[uid] = PNode(
                uid=uid, kind="trans", label=lbl, lines=lines,
                w=w, h=h, tooltip=f"Transition: {lbl}",
            )

    raw_edges: list[tuple[str, str, int]] = []
    for a in net.arcs:
        su = obj_to_uid.get(id(a.source))
        du = obj_to_uid.get(id(a.target))
        if su and du:
            raw_edges.append((su, du, int(getattr(a, "weight", 1) or 1)))

    node_uids = list(nodes_map.keys())
    layers, back = _ordered_layers(node_uids, [(s, d) for s, d, _ in raw_edges], roots)
    layer_of = {u: li for li, lay in enumerate(layers) for u in lay}

    margin = 54.0
    gap_layer = 56.0
    gap_item = 34.0

    if direction == "LR":
        x = margin
        max_col_h = 0.0
        col_heights = [sum(nodes_map[u].h for u in lay) + gap_item * max(0, len(lay) - 1) for lay in layers]
        inner_h = max(col_heights, default=120.0)
        for lay, ch in zip(layers, col_heights):
            col_w = max((nodes_map[u].w for u in lay), default=40.0)
            y = margin + (inner_h - ch) / 2.0
            for u in lay:
                nd = nodes_map[u]
                nd.x = x + col_w / 2.0
                nd.y = y + nd.h / 2.0
                y += nd.h + gap_item
            max_col_h = max(max_col_h, ch)
            x += col_w + gap_layer
        base_w = x - gap_layer + margin
        base_h = max_col_h + 2 * margin
    else:
        y = margin
        row_widths = [sum(nodes_map[u].w for u in lay) + gap_item * max(0, len(lay) - 1) for lay in layers]
        inner_w = max(row_widths, default=200.0)
        for lay, rw in zip(layers, row_widths):
            row_h = max((nodes_map[u].h for u in lay), default=40.0)
            x = margin + (inner_w - rw) / 2.0
            for u in lay:
                nd = nodes_map[u]
                nd.x = x + nd.w / 2.0
                nd.y = y + row_h / 2.0
                x += nd.w + gap_item
            y += row_h + gap_layer
        base_w = inner_w + 2 * margin
        base_h = y - gap_layer + margin

    extra_x = 0.0
    extra_y = 0.0
    min_y_shift = 0.0
    min_x_shift = 0.0

    temp_arcs: list[PArc] = []
    for k, (su, du, w) in enumerate(raw_edges):
        a, b = nodes_map[su], nodes_map[du]
        is_back = (su, du) in back or layer_of[du] <= layer_of[su]
        if is_back:
            if direction == "LR":
                top_y = min(a.y - a.h / 2.0, b.y - b.h / 2.0) - 28.0 - 14.0 * (k % 3)
                ctrl = ((a.x + b.x) / 2.0, top_y)
                min_y_shift = min(min_y_shift, top_y - 24.0)
            else:
                right_x = max(a.x + a.w / 2.0, b.x + b.w / 2.0) + 34.0 + 14.0 * (k % 3)
                ctrl = (right_x, (a.y + b.y) / 2.0)
                extra_x = max(extra_x, right_x + 28.0)
            p0 = _clip_boundary(a, ctrl)
            p1 = _clip_boundary(b, ctrl)
            pts = [p0, ctrl, p1]
        else:
            span = layer_of[du] - layer_of[su]
            if span > 1:
                side = 1 if (k % 2 == 0) else -1
                if direction == "LR":
                    cy = (a.y + b.y) / 2.0 + side * (46.0 + 16.0 * (span - 1))
                    ctrl = ((a.x + b.x) / 2.0, cy)
                    extra_y = max(extra_y, cy + 28.0)
                    min_y_shift = min(min_y_shift, cy - 28.0)
                else:
                    cx = (a.x + b.x) / 2.0 + side * (54.0 + 18.0 * (span - 1))
                    ctrl = (cx, (a.y + b.y) / 2.0)
                    extra_x = max(extra_x, cx + 28.0)
                    min_x_shift = min(min_x_shift, cx - 28.0)
                p0 = _clip_boundary(a, ctrl)
                p1 = _clip_boundary(b, ctrl)
                pts = [p0, ctrl, p1]
            else:
                p0 = _clip_boundary(a, (b.x, b.y))
                p1 = _clip_boundary(b, (a.x, a.y))
                pts = [p0, p1]
        temp_arcs.append(PArc(su, du, pts, is_back=is_back, weight=w))

    # Geser bila ada lengkungan atas/kiri yang melewati margin
    dx_shift = max(0.0, 24.0 - min_x_shift) if min_x_shift < 24.0 else 0.0
    dy_shift = max(0.0, 24.0 - min_y_shift) if min_y_shift < 24.0 else 0.0
    if dx_shift or dy_shift:
        for nd in nodes_map.values():
            nd.x += dx_shift
            nd.y += dy_shift
        for arc in temp_arcs:
            arc.pts = [(px + dx_shift, py + dy_shift) for px, py in arc.pts]

    sc.nodes = list(nodes_map.values())
    sc.arcs = temp_arcs
    sc.width = max(base_w + dx_shift, extra_x + dx_shift, 420.0)
    sc.height = max(base_h + dy_shift, extra_y + dy_shift, 240.0)
    return sc


def _quad_pts(p0, p1, p2, steps: int = 16) -> list[tuple[float, float]]:
    pts = []
    for i in range(steps + 1):
        t = i / steps
        mt = 1.0 - t
        x = mt * mt * p0[0] + 2 * mt * t * p1[0] + t * t * p2[0]
        y = mt * mt * p0[1] + 2 * mt * t * p1[1] + t * t * p2[1]
        pts.append((x, y))
    return pts


def _load_font(size: int, bold: bool = False):
    from PIL import ImageFont

    candidates = (
        ("segoeuib.ttf", "arialbd.ttf", "DejaVuSans-Bold.ttf")
        if bold else
        ("segoeui.ttf", "arial.ttf", "DejaVuSans.ttf")
    )
    for name in candidates:
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    return ImageFont.load_default()


def _draw_arrowhead(draw, p_from: tuple[float, float], p_to: tuple[float, float], color: str, size: float = 10.0):
    dx = p_to[0] - p_from[0]
    dy = p_to[1] - p_from[1]
    ang = math.atan2(dy, dx)
    a1 = ang + math.radians(152)
    a2 = ang - math.radians(152)
    p1 = (p_to[0] + size * math.cos(a1), p_to[1] + size * math.sin(a1))
    p2 = (p_to[0] + size * math.cos(a2), p_to[1] + size * math.sin(a2))
    draw.polygon([p_to, p1, p2], fill=color)


def petri_to_svg(sc: PetriScene, title: str = "Model Petri Net") -> str:
    """Ekspor PetriScene ke format SVG mandiri."""
    out = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{sc.width:.0f}" height="{sc.height:.0f}" '
        f'viewBox="0 0 {sc.width:.0f} {sc.height:.0f}" font-family="Segoe UI, Arial, sans-serif">',
        f"<title>{escape(title)}</title>",
        '<defs>'
        '<marker id="pn_ar" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" '
        'orient="auto-start-reverse"><path d="M0,0 L10,5 L0,10 z" fill="#455a64"/></marker>'
        '<marker id="pn_ar_back" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" '
        'orient="auto-start-reverse"><path d="M0,0 L10,5 L0,10 z" fill="#78909c"/></marker>'
        '</defs>',
        '<rect width="100%" height="100%" fill="#ffffff"/>',
    ]
    for a in sc.arcs:
        p = a.pts
        stroke = "#78909c" if a.is_back else "#455a64"
        dash = ' stroke-dasharray="5,3"' if a.is_back else ""
        mk = "url(#pn_ar_back)" if a.is_back else "url(#pn_ar)"
        if len(p) == 2:
            d = f"M{p[0][0]:.1f},{p[0][1]:.1f} L{p[1][0]:.1f},{p[1][1]:.1f}"
        else:
            d = f"M{p[0][0]:.1f},{p[0][1]:.1f} Q{p[1][0]:.1f},{p[1][1]:.1f} {p[2][0]:.1f},{p[2][1]:.1f}"
        out.append(f'<path d="{d}" fill="none" stroke="{stroke}" stroke-width="1.6"{dash} marker-end="{mk}"/>')

    for n in sc.nodes:
        if n.kind == "place":
            r = n.w / 2.0
            if n.im_tokens > 0:
                stroke, fill = "#2e7d32", "#e8f5e9"
            elif n.fm_tokens > 0:
                stroke, fill = "#c62828", "#ffebee"
            else:
                stroke, fill = "#455a64", "#ffffff"
            out.append(f'<circle cx="{n.x:.1f}" cy="{n.y:.1f}" r="{r:.1f}" fill="{fill}" stroke="{stroke}" stroke-width="2"/>')
            if n.fm_tokens > 0:
                out.append(f'<circle cx="{n.x:.1f}" cy="{n.y:.1f}" r="{r - 4.5:.1f}" fill="none" stroke="{stroke}" stroke-width="1.5"/>')
            if n.im_tokens == 1:
                out.append(f'<circle cx="{n.x:.1f}" cy="{n.y:.1f}" r="5.5" fill="#2e7d32"/>')
            elif n.im_tokens > 1:
                out.append(f'<text x="{n.x:.1f}" y="{n.y + 4:.1f}" font-size="11" font-weight="bold" '
                           f'text-anchor="middle" fill="#1b5e20">{n.im_tokens}</text>')
            if n.lines:
                out.append(f'<text x="{n.x:.1f}" y="{n.y + r + 13:.1f}" font-size="10" text-anchor="middle" '
                           f'fill="#37474f">{escape(n.lines[0])}</text>')
        elif n.kind == "silent":
            x, y = n.x - n.w / 2.0, n.y - n.h / 2.0
            out.append(f'<rect x="{x:.1f}" y="{y:.1f}" width="{n.w:.1f}" height="{n.h:.1f}" rx="3" '
                       f'fill="#263238" stroke="#102027" stroke-width="1.2"/>')
            out.append(f'<text x="{n.x:.1f}" y="{n.y + 4:.1f}" font-size="11" font-weight="bold" '
                       f'text-anchor="middle" fill="#ffffff">τ</text>')
        else:
            x, y = n.x - n.w / 2.0, n.y - n.h / 2.0
            out.append(f'<rect x="{x:.1f}" y="{y:.1f}" width="{n.w:.1f}" height="{n.h:.1f}" rx="5" '
                       f'fill="#e3f2fd" stroke="#1565c0" stroke-width="1.5"/>')
            top = n.y - (len(n.lines) - 1) * 7.5
            for i, txt in enumerate(n.lines):
                out.append(f'<text x="{n.x:.1f}" y="{top + i * 15 + 4:.1f}" font-size="11" '
                           f'text-anchor="middle" fill="#102027">{escape(txt)}</text>')
    out.append("</svg>")
    return "\n".join(out)


def petri_to_png(sc: PetriScene, path: str, scale: float = 2.0) -> None:
    """Render PetriScene ke file PNG resolusi tinggi menggunakan Pillow."""
    from PIL import Image, ImageDraw

    w = max(200, int(math.ceil(sc.width * scale)))
    h = max(120, int(math.ceil(sc.height * scale)))
    img = Image.new("RGB", (w, h), "#ffffff")
    draw = ImageDraw.Draw(img)
    font = _load_font(int(round(11 * scale)), bold=False)
    font_b = _load_font(int(round(11 * scale)), bold=True)
    font_sm = _load_font(int(round(10 * scale)), bold=False)

    for a in sc.arcs:
        color = "#78909c" if a.is_back else "#455a64"
        pts = a.pts if len(a.pts) == 2 else _quad_pts(a.pts[0], a.pts[1], a.pts[2], steps=20)
        spts = [(x * scale, y * scale) for x, y in pts]
        draw.line(spts, fill=color, width=max(1, int(round(1.6 * scale))))
        if len(spts) >= 2:
            _draw_arrowhead(draw, spts[-2], spts[-1], color, size=9.0 * scale)

    for n in sc.nodes:
        cx, cy = n.x * scale, n.y * scale
        if n.kind == "place":
            r = (n.w / 2.0) * scale
            if n.im_tokens > 0:
                stroke, fill = "#2e7d32", "#e8f5e9"
            elif n.fm_tokens > 0:
                stroke, fill = "#c62828", "#ffebee"
            else:
                stroke, fill = "#455a64", "#ffffff"
            draw.ellipse([cx - r, cy - r, cx + r, cy + r], fill=fill, outline=stroke,
                         width=max(1, int(round(2 * scale))))
            if n.fm_tokens > 0:
                r2 = r - 4.5 * scale
                draw.ellipse([cx - r2, cy - r2, cx + r2, cy + r2], outline=stroke,
                             width=max(1, int(round(1.5 * scale))))
            if n.im_tokens == 1:
                rt = 5.5 * scale
                draw.ellipse([cx - rt, cy - rt, cx + rt, cy + rt], fill="#2e7d32")
            elif n.im_tokens > 1:
                draw.text((cx, cy), str(n.im_tokens), fill="#1b5e20", font=font_b, anchor="mm")
            if n.lines:
                draw.text((cx, cy + r + 10 * scale), n.lines[0], fill="#37474f", font=font_sm, anchor="mm")
        elif n.kind == "silent":
            x0, y0 = (n.x - n.w / 2.0) * scale, (n.y - n.h / 2.0) * scale
            x1, y1 = (n.x + n.w / 2.0) * scale, (n.y + n.h / 2.0) * scale
            draw.rounded_rectangle([x0, y0, x1, y1], radius=3 * scale, fill="#263238", outline="#102027",
                                   width=max(1, int(round(1.2 * scale))))
            draw.text((cx, cy), "τ", fill="#ffffff", font=font_b, anchor="mm")
        else:
            x0, y0 = (n.x - n.w / 2.0) * scale, (n.y - n.h / 2.0) * scale
            x1, y1 = (n.x + n.w / 2.0) * scale, (n.y + n.h / 2.0) * scale
            draw.rounded_rectangle([x0, y0, x1, y1], radius=5 * scale, fill="#e3f2fd", outline="#1565c0",
                                   width=max(1, int(round(1.5 * scale))))
            top = n.y - (len(n.lines) - 1) * 7.5
            for i, txt in enumerate(n.lines):
                draw.text((cx, (top + i * 15) * scale), txt, fill="#102027", font=font, anchor="mm")

    img.save(path, format="PNG")
