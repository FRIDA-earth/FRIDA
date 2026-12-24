"""
diagrams.py — Draw the stock-and-flow diagram of a (sub-)model as SVG.

The positions come from the <view> element of the Stella/XMILE model file, so the
diagram has the layout the modellers gave it. Nothing is drawn by hand and the
diagram cannot differ from the model. Each symbol links to the entry of its
variable on the same reference page.

It is import-only; it is used by gen_docs.py.
"""
from __future__ import annotations

import glob
import math
import os
import re
import textwrap
import xml.etree.ElementTree as ET
from html import escape

from parse_frida_model import REPO, clean_name, ident, ln, norm

AUX_R = 9
VALVE_R = 9
STOCK_W, STOCK_H = 45, 35
FONT = 10
MARGIN = 14
WRAP = 26
SIDES = ("top", "bottom", "left", "right", "center")


def load_views() -> dict:
    """normalised model name -> stock-and-flow <view> element."""
    files = [os.path.join(REPO, "FRIDA.stmx")] + sorted(
        glob.glob(os.path.join(REPO, "FRIDA_Modules", "*.itmx")))
    views = {}
    for path in files:
        for model in ET.parse(path).getroot().iter():
            if ln(model) != "model" or not model.get("name"):
                continue
            for views_el in (c for c in model if ln(c) == "views"):
                for v in views_el:
                    if ln(v) == "view" and v.get("type", "stock_flow") == "stock_flow":
                        views.setdefault(norm(model.get("name")), v)
    return views


def _f(el, key, default=None):
    v = el.get(key)
    return float(v) if v is not None else default


class _Node:
    def __init__(self, kind, name, el, side):
        self.kind, self.name, self.key = kind, clean_name(name), ident(norm(name))
        self.label = [clean_name(p) for p in re.split(r"\\n|\n", name)]
        if len(self.label) == 1:              # no line breaks in the model file
            self.label = textwrap.wrap(self.label[0], WRAP) or self.label
        self.x, self.y = _f(el, "x"), _f(el, "y")
        self.w, self.h = _f(el, "width"), _f(el, "height")
        if kind == "stock":
            # a stock with an explicit size is positioned by its top left corner,
            # one of the default size by its centre
            if self.w and self.h:
                self.x, self.y = self.x + self.w / 2, self.y + self.h / 2
            else:
                self.w, self.h = STOCK_W, STOCK_H
        elif kind == "alias" and self.w and self.h:
            self.x, self.y = self.x + self.w / 2, self.y + self.h / 2
        side = el.get("label_side", side)
        if side not in SIDES:                 # label placed at a free angle
            a = math.radians(_f(el, "label_angle", 270))
            side = ("right" if math.cos(a) > .7 else "left" if math.cos(a) < -.7
                    else "top" if math.sin(a) > 0 else "bottom")
        self.side = side

    def reach(self, angle):
        """distance from the centre to the outline in the direction of angle"""
        if self.kind == "stock":
            c, s = abs(math.cos(angle)), abs(math.sin(angle))
            return min(self.w / 2 / c if c > 1e-6 else 1e9, self.h / 2 / s if s > 1e-6 else 1e9)
        return AUX_R


def _connector(a, b, theta):
    """SVG path from a to b that leaves a at theta degrees (counter-clockwise)."""
    dx, dy = b.x - a.x, b.y - a.y
    d = math.hypot(dx, dy)
    if d < 1:
        return None
    phi = math.atan2(-dy, dx)
    delta = 0.0 if theta is None else math.radians((theta - math.degrees(phi) + 180) % 360 - 180)
    if abs(delta) < 0.03 or abs(delta) > 3.0:
        p = (a.x + a.reach(phi) * dx / d, a.y + a.reach(phi) * dy / d)
        q = (b.x - b.reach(phi) * dx / d, b.y - b.reach(phi) * dy / d)
        return f"M{p[0]:.1f} {p[1]:.1f}L{q[0]:.1f} {q[1]:.1f}"
    r = d / (2 * math.sin(abs(delta)))
    turn = -1 if delta > 0 else 1             # clockwise if it starts left of the chord
    # centre of the circle, in coordinates with y pointing up
    n = phi + delta + turn * math.pi / 2
    cx, cy = a.x + r * math.cos(n), -a.y + r * math.sin(n)
    t0 = math.atan2(-a.y - cy, a.x - cx)
    span = 2 * abs(delta)
    trim = lambda node, ang: 2 * math.asin(min(.95, node.reach(ang) / (2 * r)))
    s0, s1 = trim(a, phi + delta), span - trim(b, phi - delta)
    if s1 <= s0:
        return None
    pt = lambda s: (cx + r * math.cos(t0 + turn * s), -(cy + r * math.sin(t0 + turn * s)))
    p, q = pt(s0), pt(s1)
    return (f"M{p[0]:.1f} {p[1]:.1f}A{r:.1f} {r:.1f} 0 {int(s1 - s0 > math.pi)} "
            f"{int(turn < 0)} {q[0]:.1f} {q[1]:.1f}")


def _label(node):
    n, lh = len(node.label), FONT * 1.15
    hw, hh = (node.w / 2, node.h / 2) if node.kind == "stock" else (AUX_R, AUX_R)
    x, anchor, y = node.x, "middle", node.y + hh + FONT
    if node.side == "top":
        y = node.y - hh - 4 - (n - 1) * lh
    elif node.side == "center":
        y = node.y - (n - 1) * lh / 2 + FONT * .35
    elif node.side in ("left", "right"):
        y = node.y - (n - 1) * lh / 2 + FONT * .35
        x, anchor = (node.x + hw + 4, "start") if node.side == "right" else (node.x - hw - 4, "end")
    w = max(len(s) for s in node.label) * FONT * .52
    left = x if anchor == "start" else x - w if anchor == "end" else x - w / 2
    spans = "".join(f'<tspan x="{x:.1f}" y="{y + i * lh:.1f}">{escape(s)}</tspan>'
                    for i, s in enumerate(node.label))
    return f'<text text-anchor="{anchor}">{spans}</text>', (left, y - FONT, left + w, y + (n - 1) * lh + 3)


def render(view, link, is_input) -> str | None:
    """SVG of the view. link(name) gives the href of a variable (or None) and
    is_input(name) tells whether the variable comes from another module."""
    side = {"stock": "top", "flow": "bottom", "aux": "bottom", "alias": "bottom"}
    for st in (c for c in view if ln(c) == "style"):
        for c in st:
            if ln(c) in side and c.get("label_side"):
                side[ln(c)] = c.get("label_side")

    nodes, by_name, by_uid, pipes = [], {}, {}, []
    elements = [e for e in view.iter() if ln(e) in side and e.get("x") is not None]
    for el in elements:
        kind = ln(el)
        name = el.get("name")
        if kind == "alias":
            of = next((c for c in el if ln(c) == "of"), None)
            name = (of.text or "").strip().strip('"').replace("_", " ") if of is not None else None
        if not name:
            continue
        nd = _Node(kind, name, el, side[kind])
        nodes.append(nd)
        if kind == "alias":
            by_uid[el.get("uid")] = nd
        else:
            by_name[nd.key] = nd
        if kind == "flow":
            pts = [(_f(p, "x"), _f(p, "y")) for p in el.iter() if ln(p) == "pt"]
            if len(pts) > 1:
                pipes.append(pts)
    if len(nodes) < 2:
        return None

    out, box = [], [1e9, 1e9, -1e9, -1e9]

    def grow(x0, y0, x1, y1):
        box[0], box[1] = min(box[0], x0), min(box[1], y0)
        box[2], box[3] = max(box[2], x1), max(box[3], y1)

    stocks = [n for n in nodes if n.kind == "stock"]
    inside = lambda p: any(abs(p[0] - s.x) <= s.w / 2 + 6 and abs(p[1] - s.y) <= s.h / 2 + 6 for s in stocks)
    for pts in pipes:
        d = "M" + "L".join(f"{x:.1f} {y:.1f}" for x, y in pts)
        out.append(f'<path class="sf-pipe" d="{d}"/><path class="sf-pipe-in" d="{d}" marker-end="url(#sf-flow)"/>')
        for p in (pts[0], pts[-1]):
            grow(p[0] - 10, p[1] - 10, p[0] + 10, p[1] + 10)
            if not inside(p):                 # source or sink outside the model
                out.append(f'<ellipse class="sf-cloud" cx="{p[0]:.1f}" cy="{p[1]:.1f}" rx="11" ry="8"/>')

    def end(el, tag):
        c = next((c for c in el if ln(c) == tag), None)
        if c is None:
            return None
        al = next((x for x in c if ln(x) == "alias"), None)
        if al is not None:
            return by_uid.get(al.get("uid"))
        return by_name.get(ident(norm((c.text or "").strip().strip('"').replace("_", " "))))

    # A connector whose end is not a variable leads to a module. This is the case in
    # the models that only connect sub-models; those are not drawn.
    for el in (e for e in view.iter() if ln(e) == "connector" and len(e)):
        a, b = end(el, "from"), end(el, "to")
        if a is None or b is None:
            return None
        d = _connector(a, b, _f(el, "angle"))
        if d:
            out.append(f'<path class="sf-link" d="{d}" marker-end="url(#sf-arrow)"/>')

    for nd in nodes:
        cls = f"sf-{nd.kind}" + (" sf-input" if is_input(nd.name) else "")
        if nd.kind == "stock":
            shape = f'<rect x="{nd.x - nd.w / 2:.1f}" y="{nd.y - nd.h / 2:.1f}" width="{nd.w:.1f}" height="{nd.h:.1f}"/>'
            grow(nd.x - nd.w / 2, nd.y - nd.h / 2, nd.x + nd.w / 2, nd.y + nd.h / 2)
        else:
            shape = f'<circle cx="{nd.x:.1f}" cy="{nd.y:.1f}" r="{AUX_R}"/>'
            grow(nd.x - AUX_R, nd.y - AUX_R, nd.x + AUX_R, nd.y + AUX_R)
        text, bb = _label(nd)
        grow(*bb)
        href = link(nd.name)
        body = f'<g class="{cls}"><title>{escape(nd.name)}</title>{shape}{text}</g>'
        out.append(f'<a href="{href}">{body}</a>' if href else body)

    x0, y0 = box[0] - MARGIN, box[1] - MARGIN
    w, h = box[2] - x0 + MARGIN, box[3] - y0 + MARGIN
    marker = ('<marker id="{0}" class="{0}" viewBox="0 0 8 8" refX="7" refY="4" markerWidth="{1}" '
              'markerHeight="{1}" orient="auto" markerUnits="userSpaceOnUse"><path d="M0 0L8 4L0 8z"/></marker>')
    return (f'<svg class="sf-diagram" xmlns="http://www.w3.org/2000/svg" viewBox="{x0:.0f} {y0:.0f} {w:.0f} {h:.0f}" '
            f'width="{w:.0f}" height="{h:.0f}" role="img"><defs>{marker.format("sf-arrow", 7)}'
            f'{marker.format("sf-flow", 11)}</defs>{"".join(out)}</svg>')
