#!/usr/bin/env python3
"""Isometric architecture diagrams from a JSON spec. Standard library only (`check` also needs Playwright + Chrome).

  iso.py setup                        download the AWS icons once (pinned version, verified hash)
  iso.py icons <term>...              search the AWS icons
  iso.py validate <spec.json>         report errors and warnings
  iso.py build <spec.json> <out.html> validate, then write one self-contained HTML file
  iso.py check <out.html> <shots-dir> [--png <file>]  screenshots + label collision report
  iso.py --version
"""
import base64, hashlib, io, json, math, os, pathlib, re, sys, tarfile, urllib.request
from html import escape

ROOT = pathlib.Path(__file__).resolve().parent.parent
VERSION = "1.1.0"
# AWS's icon terms cover using the icons in diagrams, not republishing the set, so it is fetched instead of bundled.
ICONS_VERSION = "3.3.0"
ICONS_URL = f"https://registry.npmjs.org/aws-icons/-/aws-icons-{ICONS_VERSION}.tgz"
ICONS_SHA512 = "/ukOBw3a0n5cWRLJA75mC2WH/SttpLDfOCe1rgzfTfKaB13PTZp525sp7QDXW2tSH4AIggHzNdk8M8X+YfGKNQ=="
CACHE = pathlib.Path(os.environ.get("XDG_CACHE_HOME") or pathlib.Path.home() / ".cache") / "isometric-architecture"
ICONS = CACHE / f"aws-icons-{ICONS_VERSION}"
U, C, S = 64, math.sqrt(3) / 2, .5          # px per grid unit, cos30, sin30
W, LONG_W = 1.5, 1.2                        # footprint of a piece; a "long" one is LONG_W x length
HEIGHT = {"box": .75, "long": .55, "cylinder": 1.05, "person": .3}
CATS = {  # AWS's own category colours
    "network": ("#8c4fff", "Redes", "Network"), "compute": ("#ed7100", "Cómputo", "Compute"),
    "database": ("#c925d1", "Base de datos", "Database"), "storage": ("#7aa116", "Almacenamiento", "Storage"),
    "security": ("#dd344c", "Seguridad y login", "Security"), "integration": ("#e7157b", "Integración", "Integration"),
    "ai": ("#01a88d", "IA", "AI"), "external": ("#475569", "Externo", "External"),
}
ZONES = {  # fill, stroke, text, dash, slab thickness, label size
    "account": ("#ffffff", "#232f3e", "#172033", "", .35, 40), "network": ("#f5f3ff", "#8c4fff", "#57319e", "", .22, 40),
    "az": ("#ffffff", "#94a3b8", "#475569", "10 8", 0, 30), "private": ("#e6f6f7", "#00a4a6", "#006566", "", 0, 30),
    "public": ("#eff7e6", "#7aa116", "#4b630d", "", 0, 30), "compute": ("#fff3e6", "#ed7100", "#934500", "", 0, 30),
    "purple": ("#f3f0ff", "#c4b5fd", "#4e4865", "", 0, 30), "pink": ("#fdf2f8", "#f9a8d4", "#634354", "", 0, 30),
    "green": ("#f4f9e8", "#bef264", "#4c6028", "", 0, 30), "gray": ("#f4f6f9", "#94a3b8", "#475569", "", 0, 30),
}
_st = 'fill="none" stroke="#fff" stroke-width="7" stroke-linecap="round" stroke-linejoin="round"'
GLYPHS = {
    "deploy": f'<path d="M50 76V26M29 46l21-21 21 21" {_st}/>',
    "phone": f'<path d="M24 56V48a26 26 0 0 1 52 0v8M76 68q0 13-20 13" {_st}/><rect x="17" y="49" width="15" height="23" rx="5" fill="#fff"/><rect x="68" y="49" width="15" height="23" rx="5" fill="#fff"/>',
    "globe": f'<circle cx="50" cy="50" r="28" {_st}/><path d="M22 50h56M50 22q-24 28 0 56M50 22q24 28 0 56" {_st}/>',
    "server": f'<rect x="24" y="24" width="52" height="22" rx="4" {_st}/><rect x="24" y="54" width="52" height="22" rx="4" {_st}/><path d="M35 35h1M35 65h1" {_st}/>',
    "app": f'<rect x="22" y="26" width="56" height="48" rx="5" {_st}/><path d="M22 41h56" {_st}/>',
    "code": f'<path d="M38 32L20 50l18 18M62 32l18 18-18 18" {_st}/>',
    "mail": f'<rect x="21" y="29" width="58" height="42" rx="4" {_st}/><path d="M22 33l28 21 28-21" {_st}/>',
    "building": f'<path d="M28 78V24h44v54M20 78h60M42 38h1M57 38h1M42 52h1M57 52h1M50 78V66" {_st}/>',
    "database": f'<ellipse cx="50" cy="30" rx="26" ry="9" {_st}/><path d="M24 30v40c0 12 52 12 52 0V30M24 50c0 12 52 12 52 0" {_st}/>',
}
TEXT = {
    "es": dict(all="Todo", fit="Ver completo", zin="Acercar", zout="Alejar", full="Pantalla completa", close="Cerrar", prev="Anterior", next="Siguiente", linked="Se conecta con", flows="Recorridos", layers="Categorías"),
    "en": dict(all="All", fit="Fit", zin="Zoom in", zout="Zoom out", full="Full screen", close="Close", prev="Previous", next="Next", linked="Connects to", flows="Flows", layers="Categories"),
}


def P(x, y, z=0): return (x - y) * C * U, (x + y) * S * U - z * U
def pts(ps): return " ".join(f"{a:.1f},{b:.1f}" for a, b in ps)
def shade(h, f): return "#" + "".join(f"{min(255, int(int(h[i:i+2], 16) * f)):02x}" for i in (1, 3, 5))
def rect_poly(x0, y0, x1, y1, z=0): return pts([P(x0, y0, z), P(x1, y0, z), P(x1, y1, z), P(x0, y1, z)])


class Spec:
    def __init__(self, path):
        self.dir = pathlib.Path(path).resolve().parent
        self.raw = json.loads(pathlib.Path(path).read_text(encoding="utf-8"))
        self.errors, self.warnings = [], []
        self.pieces, self.zones, self.edges = {}, {}, {}
        self.syms = {}
        self._load()
        if not self.errors: self._geometry()

    def err(self, m): self.errors.append(m)
    def warn(self, m): self.warnings.append(m)

    def _fields(self, kind, o, need, allow):
        for k in need:
            if k not in o: self.err(f"{kind} {o.get('id', o.get('name', '?'))}: missing '{k}'")
        for k in set(o) - set(need) - set(allow): self.err(f"{kind} {o.get('id', o.get('name', '?'))}: unknown field '{k}'")
        return all(k in o for k in need)

    def _load(self):
        r = self.raw
        self._fields("spec", r, ["title", "pieces", "zones", "edges"], ["subtitle", "lang", "flows"])
        if r.get("lang", "es") not in TEXT: self.err(f"lang: one of {', '.join(TEXT)}")
        seen = set()
        def fresh(i):
            if not re.fullmatch(r"[a-z][a-z0-9-]*", str(i)): self.err(f"id '{i}': use lowercase letters, digits and dashes")
            if i in seen: self.err(f"id '{i}' is used twice")
            seen.add(i)
        for z in r.get("zones", []):
            if not self._fields("zone", z, ["id", "rect"], ["label", "style", "labelX"]): continue
            fresh(z["id"])
            if z.get("style", "gray") not in ZONES: self.err(f"zone {z['id']}: style must be one of {', '.join(ZONES)}")
            x0, y0, x1, y1 = z["rect"]
            if x0 >= x1 or y0 >= y1: self.err(f"zone {z['id']}: rect is [x0, y0, x1, y1] with x0<x1 and y0<y1")
            self.zones[z["id"]] = z
        for p in r.get("pieces", []):
            if not self._fields("piece", p, ["id", "name", "category", "at"], ["icon", "sub", "text", "shape", "length", "color", "zone"]): continue
            fresh(p["id"])
            if p["category"] not in CATS: self.err(f"piece {p['id']}: category must be one of {', '.join(CATS)}"); continue
            p.setdefault("shape", "box"); p.setdefault("color", CATS[p["category"]][0])
            if p["shape"] not in HEIGHT: self.err(f"piece {p['id']}: shape must be one of {', '.join(HEIGHT)}"); continue
            if not re.fullmatch(r"#[0-9a-fA-F]{6}", p["color"]): self.err(f"piece {p['id']}: color must be #rrggbb"); continue
            if p["shape"] != "person": self._icon(p)
            self.pieces[p["id"]] = p
        for e in r.get("edges", []):
            if not self._fields("edge", e, ["from", "to"], ["id", "via", "category"]): continue
            e.setdefault("id", f"{e['from']}-{e['to']}")
            if e["id"] in self.edges: self.err(f"edge '{e['id']}' is used twice: give one an 'id'")
            for k in ("from", "to"):
                if e[k] not in self.pieces and e[k] not in self.zones: self.err(f"edge {e['id']}: '{e[k]}' is not a piece or a zone")
            if e.get("category", "external") not in CATS: self.err(f"edge {e['id']}: unknown category")
            if e["from"] in self.zones and e["to"] in self.zones: self.err(f"edge {e['id']}: one end must be a piece")
            self.edges[e["id"]] = e
        for f in r.get("flows", []):
            if not self._fields("flow", f, ["name", "title", "steps"], ["pieces"]): continue
            for s in f["steps"]:
                if not self._fields(f"flow {f['name']} step", s, ["text"], ["edges", "pieces"]): continue
                for i in s.get("edges", []):
                    if i not in self.edges: self.err(f"flow {f['name']}: unknown edge '{i}'")
                for i in s.get("pieces", []):
                    if i not in self.pieces: self.err(f"flow {f['name']}: unknown piece '{i}'")
            for i in f.get("pieces", []):
                if i not in self.pieces: self.err(f"flow {f['name']}: unknown piece '{i}'")

    def _icon(self, p):
        ref = p.get("icon", "")
        if ref.startswith("glyph:"):
            if ref[6:] not in GLYPHS: self.err(f"piece {p['id']}: glyph must be one of {', '.join(GLYPHS)}")
            return
        f = self.dir / ref[5:] if ref.startswith("file:") else ICONS / f"{ref}.svg"
        if ref and not ref.startswith("file:") and not ICONS.is_dir():
            m = "the AWS icons are not installed; run: iso.py setup"
            if m not in self.errors: self.err(m)
            return
        if not ref or not f.is_file():
            self.err(f"piece {p['id']}: icon '{ref}' not found (search: iso.py icons <term>, or glyph:<name>, or file:<svg>)"); return
        s = f.read_text(encoding="utf-8"); m = re.search(r'viewBox="([\d.\s-]+)"', s)
        if re.search(r"<(script|foreignObject|image|style|iframe|a|animate|set)\b|\son\w+\s*=|javascript:|(href|src)\s*=\s*[\"'](?!#)|url\(\s*[\"']?(?!#)|<!ENTITY", s, re.I):
            self.err(f"piece {p['id']}: icon {f.name} has scripts, styles or external references"); return
        if not m: self.err(f"piece {p['id']}: icon {f.name} has no viewBox"); return
        key = "i-" + re.sub(r"\W", "-", ref)
        if key not in self.syms:
            body = re.sub(r"<title>.*?</title>", "", re.sub(r"^.*?<svg[^>]*>|</svg>\s*$", "", s, flags=re.S), flags=re.S)
            body = re.sub(r'\bid="([^"]+)"', rf'id="{key}-\1"', body); body = re.sub(r"url\(#", f"url(#{key}-", body); body = re.sub(r'href="#', f'href="#{key}-', body)
            full = re.search(r'd="M0 0h(\d+)v\1H0z"', s) is not None  # service icons carry their own coloured square
            self.syms[key] = (m[1], body, full)
        p["_icon"] = key

    # ---- geometry
    def size(self, i):
        p = self.pieces[i]
        return (LONG_W, p.get("length", 5)) if p["shape"] == "long" else (W, W)
    def box(self, i):
        x, y = self.pieces[i]["at"]; w, d = self.size(i); return x, y, x + w, y + d

    def _path(self, e):
        def centre(i):
            x0, y0, x1, y1 = self.box(i); return [(x0 + x1) / 2, (y0 + y1) / 2]
        a, b, via = e["from"], e["to"], [list(v) for v in e.get("via", [])]
        def zone_port(z, q):
            x0, y0, x1, y1 = self.zones[z]["rect"]
            if y0 <= q[1] <= y1 and not x0 < q[0] < x1: return [x0 if q[0] <= x0 else x1, q[1]]
            if x0 <= q[0] <= x1 and not y0 < q[1] < y1: return [q[0], y0 if q[1] <= y0 else y1]
            self.err(f"edge {e['id']}: no straight line from its piece to zone '{z}'; align them or add 'via'"); return list(q)
        pa = centre(a) if a in self.pieces else None
        pb = centre(b) if b in self.pieces else None
        if pa is None: pa = zone_port(a, via[0] if via else pb)
        if pb is None: pb = zone_port(b, via[-1] if via else pa)
        path = [pa, *via, pb]; out = [path[0]]
        for q in path[1:]:
            o = out[-1]
            if abs(o[0] - q[0]) > .01 and abs(o[1] - q[1]) > .01: out.append([q[0], o[1]])
            out.append(q)
        return out

    def _geometry(self):
        ids = list(self.pieces)
        for n, i in enumerate(ids):
            a = self.box(i)
            for j in ids[n+1:]:
                b = self.box(j)
                if a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]: self.err(f"pieces '{i}' and '{j}' overlap")
            z = self.pieces[i].get("zone")
            if z and z not in self.zones: self.err(f"piece {i}: unknown zone '{z}'")
            elif z:
                r = self.zones[z]["rect"]
                if a[0] < r[0] or a[1] < r[1] or a[2] > r[2] or a[3] > r[3]: self.err(f"piece {i} is not inside its zone '{z}'")
        for e in self.edges.values():
            q = e["_path"] = self._path(e)
            for a, b in zip(q, q[1:]):
                lo, hi = [min(a[0], b[0]), min(a[1], b[1])], [max(a[0], b[0]), max(a[1], b[1])]
                for i in ids:
                    if i in (e["from"], e["to"]): continue
                    x0, y0, x1, y1 = self.box(i)
                    if lo[0] < x1 and hi[0] > x0 and lo[1] < y1 and hi[1] > y0: self.warn(f"edge {e['id']} runs under piece '{i}': move it or add 'via'")
            for a, b in zip(q, q[1:]):
                if len(q) > 2 and math.dist(a, b) < .8: self.warn(f"edge {e['id']}: segment {a} to {b} is under 0.8 units and draws a kink; align the pieces")
        self._legibility()
        used = {i for e in self.edges.values() for i in (e["from"], e["to"])}
        shown = used | {i for f in self.raw.get("flows", []) for i in f.get("pieces", []) + [k for s in f["steps"] for k in s.get("pieces", [])]}
        for i in ids:
            if i not in shown: self.warn(f"piece '{i}' has no edge and is in no flow")
        if len(ids) > 30: self.warn(f"{len(ids)} pieces: it builds fine, but the full view gets crowded past about 30 and people will zoom and pan; confirm the user wants one large diagram")
        for f in self.raw.get("flows", []):
            if len(f["steps"]) > 6: self.warn(f"flow {f['name']}: more than 6 steps")

    def _legibility(self):
        """What a reader would notice: hidden arrow heads and zone labels that something covers."""
        def inside(p, poly):
            n = [(b[0]-a[0])*(p[1]-a[1]) - (b[1]-a[1])*(p[0]-a[0]) for a, b in zip(poly, poly[1:] + poly[:1])]
            return all(v > 0 for v in n) or all(v < 0 for v in n)
        for e in self.edges.values():
            q = self._trimmed(e); tip = P(*q[-1])
            for i in self.pieces:
                x0, y0, x1, y1 = self.box(i); h = HEIGHT[self.pieces[i]["shape"]]
                if inside(tip, [P(x0,y0,h), P(x1,y0,h), P(x1,y0), P(x1,y1), P(x0,y1), P(x0,y1,h)]): self.warn(f"edge {e['id']}: its arrow head is hidden behind '{i}'; leave 0.9 units between them")
        names = {}
        for i, p in self.pieces.items():
            x, y = P(*self.box(i)[2:]); x -= 62 if p["shape"] == "long" else 0; w = max(len(p["name"]) * 14.5, len(p.get("sub", "")) * 10) / 2
            names[i] = (x - w, y + 6, x + w, y + (54 if p.get("sub") else 32))
        for i, z in self.zones.items():
            if not z.get("label"): continue
            x0, _, x1, y1 = z["rect"]; fs = ZONES[z.get("style", "gray")][5]; x0 = z.get("labelX", x0 + .25); w = len(z["label"]) * fs * .57 / U; mid = y1 - .22 - fs * .36 / U
            if x0 + w > x1: self.warn(f"zone {i}: its label needs {w + .3:.1f} units of width; widen the zone or shorten the label")
            line = [P(x0 + w * k / 40, v) for k in range(41) for v in (mid, y1 - .22 - fs * .72 / U)]
            for j, (a, b, c, d) in names.items():
                if any(a < px < c and b < py < d for px, py in line): self.warn(f"zone {i}: its label runs into the name of '{j}'; give the zone more room after that piece, or set 'labelX'")
            for e in self.edges.values():
                for a, b in zip(e["_path"], e["_path"][1:]):
                    if min(a[0], b[0]) < x0 + w and max(a[0], b[0]) > x0 and min(a[1], b[1]) < y1 - .1 and max(a[1], b[1]) > y1 - .2 - fs * .75 / U: self.warn(f"zone {i}: edge {e['id']} crosses its label")

    # ---- drawing
    def order(self):
        """Painter's order: a piece is drawn after everything behind it."""
        ids = list(self.pieces); boxes = [self.box(i) for i in ids]; n = len(ids)
        behind = lambda a, b: a[2] <= b[0] or a[3] <= b[1]   # a is behind b
        front, waiting = [[] for _ in ids], [0] * n          # who each piece hides behind, and how many it waits for
        for a in range(n):
            for b in range(n):
                if a != b and behind(boxes[a], boxes[b]) and not behind(boxes[b], boxes[a]): front[a].append(b); waiting[b] += 1
        left, out = sorted(range(n), key=lambda k: (sum(boxes[k]), k)), []
        while left:
            k = next((k for k in left if waiting[k] <= 0), left[0]); left.remove(k); out.append(ids[k])
            for b in front[k]: waiting[b] -= 1
        return out

    def _plane(self, x, y, z, w, inner):
        ox, oy = P(x, y, z); k = w * U / 100
        return f'<g transform="matrix({C*k:.4f} {S*k:.4f} {-C*k:.4f} {S*k:.4f} {ox:.1f} {oy:.1f})">{inner}</g>'

    def _piece(self, i):
        p = self.pieces[i]; x, y, x1, y1 = self.box(i); w, d = self.size(i); c, sh, h = p["color"], p["shape"], HEIGHT[p["shape"]]
        s = f'<polygon points="{rect_poly(x-.08, y-.08, x1+.3, y1+.3)}" fill="#0f172a" opacity=".13"/><polygon class="ring" points="{rect_poly(x-.24, y-.24, x1+.24, y1+.24)}"/>'
        ref = p.get("icon", "")
        if ref.startswith("glyph:"): icon = GLYPHS[ref[6:]]
        elif "_icon" in p:
            use = f'<use href="#{p["_icon"]}" width="100" height="100"/>'
            icon = use if self.syms[p["_icon"]][2] else f'<rect width="100" height="100" fill="#fff"/><g transform="translate(8 8) scale(.84)">{use}</g>'
        if sh in ("box", "long"):
            s += f'<polygon points="{pts([P(x,y1,h),P(x1,y1,h),P(x1,y1),P(x,y1)])}" fill="{shade(c,.78)}"/><polygon points="{pts([P(x1,y,h),P(x1,y1,h),P(x1,y1),P(x1,y)])}" fill="{shade(c,.58)}"/>'
            s += f'<polygon points="{rect_poly(x,y,x1,y1,h)}" fill="{c}" stroke="#fff" stroke-opacity=".55" stroke-width="1.5"/>'
            iw = w - .12; s += self._plane(x + .06, y + (d - iw) / 2, h, iw, icon)
        elif sh == "cylinder":
            cx, cy = P(x + w/2, y + w/2); r = w/2 * U * 1.2247; ry = r * .57735; H = h * U
            s += f'<path d="M{cx-r:.1f} {cy-H:.1f}V{cy:.1f}A{r:.1f} {ry:.1f} 0 0 0 {cx+r:.1f} {cy:.1f}V{cy-H:.1f}Z" fill="url(#g{c[1:]})"/>'
            for k in (.33, .66): s += f'<path d="M{cx-r:.1f} {cy-H*k:.1f}A{r:.1f} {ry:.1f} 0 0 0 {cx+r:.1f} {cy-H*k:.1f}" fill="none" stroke="#fff" stroke-opacity=".5" stroke-width="2"/>'
            s += f'<ellipse cx="{cx:.1f}" cy="{cy-H:.1f}" rx="{r:.1f}" ry="{ry:.1f}" fill="{c}" stroke="#fff" stroke-opacity=".6" stroke-width="1.5"/>' + self._plane(x + .27, y + .27, h, w - .54, icon)
        else:
            for dx, dy, k in ((-.45, .45, .85), (.45, -.45, .85), (0, 0, 1)):
                cx, cy = P(x + w/2 + dx, y + w/2 + dy); f = c if k == 1 else shade(c, 1.45)
                s += f'<path d="M{cx-26*k:.1f} {cy+6:.1f}v{-34*k:.1f}a{26*k:.1f} {24*k:.1f} 0 0 1 {52*k:.1f} 0v{34*k:.1f}a{26*k:.1f} {11*k:.1f} 0 0 1 {-52*k:.1f} 0z" fill="{f}" stroke="#fff" stroke-width="2"/><circle cx="{cx:.1f}" cy="{cy-68*k:.1f}" r="{17*k:.1f}" fill="{f}" stroke="#fff" stroke-width="2"/>'
        name = escape(p["name"] + (f", {p['sub']}" if p.get("sub") else ""), quote=True)
        return f'<g class="node" data-n="{i}" tabindex="0" role="button" aria-label="{name}">{s}</g>'

    def _label(self, i):
        p = self.pieces[i]; x, y, x1, y1 = self.box(i); lx, ly = P(x1, y1)
        if p["shape"] == "long": lx -= 62
        sub = f'<tspan class="sb" x="0" dy="1.2em">{escape(p["sub"])}</tspan>' if p.get("sub") else ""
        return f'<text class="lab" data-n="{i}" transform="translate({lx:.0f} {ly+4:.0f})"><tspan class="nm" x="0" dy=".95em">{escape(p["name"])}</tspan>{sub}</text>'

    def _zone(self, z):
        x0, y0, x1, y1 = z["rect"]; f, st, _, dash, th, _ = ZONES[z.get("style", "gray")]; s = ""
        if th: s = f'<polygon points="{pts([P(x0,y1),P(x1,y1),P(x1,y1,-th),P(x0,y1,-th)])}" fill="{shade(st,1.25)}"/><polygon points="{pts([P(x1,y0),P(x1,y1),P(x1,y1,-th),P(x1,y0,-th)])}" fill="{shade(st,.8)}"/>'
        return s + f'<polygon points="{rect_poly(x0,y0,x1,y1)}" fill="{f}" stroke="{st}" stroke-width="2.5" stroke-dasharray="{dash}"/>'

    def _zlabel(self, z):
        if not z.get("label"): return ""
        x0, _, _, y1 = z["rect"]; _, _, ink, _, _, fs = ZONES[z.get("style", "gray")]; ox, oy = P(z.get("labelX", x0 + .25), y1 - .22)
        return f'<text class="zn" transform="matrix({C:.4f} {S} {-C:.4f} {S} {ox:.1f} {oy:.1f})" font-size="{fs}" fill="{ink}">{escape(z["label"])}</text>'

    def _trimmed(self, e):
        """The path from border to border instead of centre to centre."""
        q = [list(v) for v in e["_path"]]
        def trim(a, b, half, gap):
            k = 0 if abs(b[0] - a[0]) > abs(b[1] - a[1]) else 1
            a[k] += (half[k] + gap) * (1 if b[k] > a[k] else -1)
        half = lambda i: [v / 2 for v in self.size(i)] if i in self.pieces else [0, 0]
        if e["from"] in self.pieces: trim(q[0], q[1], half(e["from"]), .05)
        gap, t = .32, self.pieces.get(e["to"])
        if t and (q[-1][0] - q[-2][0] > .01 or q[-1][1] - q[-2][1] > .01):  # arrives behind the block: stop before it hides the head
            gap = min(HEIGHT[t["shape"]], .85) + .28
        trim(q[-1], q[-2], half(e["to"]), gap)
        return q

    def _edge(self, e):
        q = self._trimmed(e)
        cat = e.get("category") or self.pieces[e["to"] if e["to"] in self.pieces else e["from"]]["category"]; col = CATS[cat][0]
        s = [P(*v) for v in q]; dd = f"M{s[0][0]:.1f} {s[0][1]:.1f}"
        def toward(a, b):
            L = math.dist(a, b) or 1; r = min(22, L / 2); return a[0] + (b[0]-a[0])*r/L, a[1] + (b[1]-a[1])*r/L
        for k in range(1, len(s) - 1):
            a, b = toward(s[k], s[k-1]), toward(s[k], s[k+1]); dd += f"L{a[0]:.1f} {a[1]:.1f}Q{s[k][0]:.1f} {s[k][1]:.1f} {b[0]:.1f} {b[1]:.1f}"
        dd += f"L{s[-1][0]:.1f} {s[-1][1]:.1f}"
        a, b = q[-2], q[-1]; L = math.dist(a, b) or 1; dx, dy = (b[0]-a[0])/L, (b[1]-a[1])/L
        hd = [P(b[0]+dx*.26, b[1]+dy*.26), P(b[0]-dx*.14-dy*.2, b[1]-dy*.14+dx*.2), P(b[0]-dx*.14+dy*.2, b[1]-dy*.14-dx*.2)]
        return f'<g class="edge" data-e="{e["id"]}"><path d="{dd}" class="halo"/><path d="{dd}" class="ln" stroke="{col}"/><polygon points="{pts(hd)}" fill="{col}"/></g>'

    def html(self):
        r, lang = self.raw, self.raw.get("lang", "es"); order = self.order()
        body = "".join(map(self._zone, self.zones.values())) + "".join(map(self._zlabel, self.zones.values())) + "".join(map(self._edge, self.edges.values())) + "".join(map(self._piece, order)) + "".join(map(self._label, order))
        grads = "".join(f'<linearGradient id="g{c[1:]}"><stop offset="0" stop-color="{shade(c,.85)}"/><stop offset=".35" stop-color="{shade(c,1.12)}"/><stop offset="1" stop-color="{shade(c,.55)}"/></linearGradient>' for c in sorted({p["color"] for p in self.pieces.values() if p["shape"] == "cylinder"}))
        syms = "".join(f'<symbol id="{k}" viewBox="{v}">{b}</symbol>' for k, (v, b, _) in self.syms.items())
        flows = []
        for f in r.get("flows", []):
            ends = lambda ids: {i for e in ids for i in (self.edges[e]["from"], self.edges[e]["to"]) if i in self.pieces}
            es = [i for s in f["steps"] for i in s.get("edges", [])]
            flows.append(dict(name=f["name"], title=f["title"], edges=es, nodes=sorted(ends(es) | set(f.get("pieces", [])) | {i for s in f["steps"] for i in s.get("pieces", [])}),
                              steps=[dict(text=s["text"], edges=s.get("edges", []), nodes=sorted(ends(s.get("edges", [])) | set(s.get("pieces", [])))) for s in f["steps"]]))
        # an edge on a zone belongs to every piece that declares that zone
        links, touch = {i: [] for i in self.pieces}, {i: [] for i in self.pieces}
        for e in self.edges.values():
            for a, b in ((e["from"], e["to"]), (e["to"], e["from"])):
                for i in ([a] if a in links else [k for k, p in self.pieces.items() if p.get("zone") == a]):
                    if b != i and b not in links[i]: links[i].append(b)
                    touch[i].append(e["id"])
        names = [p["name"] for p in self.pieces.values()]
        full = {i: p["name"] + (f" · {p['sub']}" if names.count(p["name"]) > 1 and p.get("sub") else "") for i, p in self.pieces.items()}
        data = dict(t=TEXT[lang], flows=flows, cats=[dict(id=c, name=v[1 if lang == "es" else 2], color=v[0]) for c, v in CATS.items() if any(p["category"] == c for p in self.pieces.values())],
                    pieces={i: dict(name=p["name"], sub=p.get("sub", ""), text=p.get("text", ""), cat=p["category"], full=full[i], links=links[i], touch=touch[i]) for i, p in self.pieces.items()},
                    zones={i: z.get("label", i) for i, z in self.zones.items()})
        out = (ROOT / "assets/template.html").read_text(encoding="utf-8")
        for k, v in {"__LANG__": lang, "__TITLE__": escape(r["title"]), "__SUBTITLE__": escape(r.get("subtitle", "")), "__FONT__": base64.b64encode((ROOT / "assets/inter.woff2").read_bytes()).decode(),
                     "__SVG__": f"<defs>{syms}{grads}</defs><g id=\"world\">{body}</g>", "__DATA__": json.dumps(data, ensure_ascii=False).replace("<", "\\u003c")}.items(): out = out.replace(k, v)
        return out


def setup():
    if ICONS.is_dir(): print(f"AWS icons {ICONS_VERSION} already in {ICONS}"); return 0
    print(f"Downloading {ICONS_URL}")
    try:
        with urllib.request.urlopen(ICONS_URL, timeout=60) as res: blob = res.read()
    except OSError as e: print("ERROR   download failed:", e); return 1
    if base64.b64encode(hashlib.sha512(blob).digest()).decode() != ICONS_SHA512: print("ERROR   the download does not match the pinned hash; nothing was installed"); return 1
    tmp = CACHE / f".{ICONS.name}-{os.getpid()}"; tmp.mkdir(parents=True)
    with tarfile.open(fileobj=io.BytesIO(blob)) as tar:
        # resource icons first: where a name is in both folders, the service icon wins
        for folder in ("resource", "architecture-service"):
            for m in tar.getmembers():
                path = pathlib.PurePosixPath(m.name)
                if m.isfile() and path.suffix == ".svg" and path.parent.name == folder: (tmp / path.name).write_bytes(tar.extractfile(m).read())
    tmp.rename(ICONS); print(f"{len(list(ICONS.glob('*.svg')))} icons in {ICONS}"); return 0


def report(s):
    for m in s.errors: print("ERROR  ", m)
    for m in s.warnings: print("WARNING", m)
    print(f"{len(s.pieces)} pieces, {len(s.edges)} edges, {len(s.errors)} errors, {len(s.warnings)} warnings")
    return not s.errors


def check(html, shots, png=None):
    from playwright.sync_api import sync_playwright
    shots = pathlib.Path(shots); shots.mkdir(parents=True, exist_ok=True); bad = 0
    js = """()=>{const R=[...document.querySelectorAll('.lab')].filter(l=>!document.body.classList.contains('tour')||l.classList.contains('on')).flatMap(l=>[...l.children].filter(t=>getComputedStyle(t).display!='none').map(t=>{const q=document.createRange();q.selectNodeContents(t);return{n:l.dataset.n,p:t.className.baseVal,r:q.getBoundingClientRect(),f:parseFloat(getComputedStyle(t).fontSize)*document.querySelector('#d').getScreenCTM().a}}));
      const hit=(a,b)=>Math.min(a.right,b.right)-Math.max(a.left,b.left)>2&&Math.min(a.bottom,b.bottom)-Math.max(a.top,b.top)>3;const o=[];
      R.forEach((a,i)=>R.slice(i+1).forEach(b=>{if(a.n!=b.n&&hit(a.r,b.r))o.push(a.n+' / '+b.n)}));
      const ui=[...document.querySelectorAll('header,aside,nav,.tools,.layers')].filter(e=>e.offsetParent!==null||getComputedStyle(e).position=='fixed').filter(e=>!e.hidden&&getComputedStyle(e).display!='none');
      const u=[];[...document.querySelectorAll(document.body.classList.contains('tour')?'.node.on':'.node')].forEach(n=>ui.forEach(e=>{if(hit(n.getBoundingClientRect(),e.getBoundingClientRect()))u.push(n.dataset.n+' under '+(e.className||e.tagName.toLowerCase()))}));R.forEach(a=>ui.forEach(e=>{if(hit(a.r,e.getBoundingClientRect()))u.push(a.n+' under '+(e.className||e.tagName.toLowerCase()))}));
      ui.forEach((a,i)=>ui.slice(i+1).forEach(b=>{if(hit(a.getBoundingClientRect(),b.getBoundingClientRect()))u.push((a.className||a.tagName)+' over '+(b.className||b.tagName))}));
      return{o:[...new Set(o)],u:[...new Set(u)],min:Math.min(...R.map(a=>a.f))}}"""
    with sync_playwright() as p:
        try: b = p.chromium.launch(channel="chrome")
        except Exception: b = p.chromium.launch()
        for name, w, h in (("full-hd", 1920, 1080), ("laptop", 1366, 768), ("phone", 390, 844)):
            pg = b.new_page(viewport=dict(width=w, height=h), reduced_motion="reduce")
            pg.on("pageerror", lambda e: print("ERROR   page:", e)); pg.on("console", lambda m: m.type == "error" and print("ERROR   console:", m.text))
            pg.goto(pathlib.Path(html).resolve().as_uri()); pg.evaluate("document.fonts.ready")
            for i in range(pg.evaluate("DATA.flows.length") + 1):
                pg.evaluate(f"tour({i - 1})"); pg.wait_for_timeout(60); view = "all" if not i else pg.evaluate(f"DATA.flows[{i-1}].name")
                pg.screenshot(path=str(shots / f"{name}-{i}.png")); m = pg.evaluate(js)
                if m["o"] or m["u"]: bad += 1
                print(f"{name:8} {view:12} smallest text {m['min']:.1f}px" + (f" | labels touching: {', '.join(m['o'])}" if m["o"] else "") + (f" | covered: {', '.join(m['u'])}" if m["u"] else ""))
            pg.close()
        if png:
            pg = b.new_page(viewport=dict(width=1920, height=1080), device_scale_factor=2, reduced_motion="reduce"); pg.goto(pathlib.Path(html).resolve().as_uri() + "#still"); pg.evaluate("document.fonts.ready"); pg.wait_for_timeout(100); pg.screenshot(path=png)
        b.close()
    print(f"{bad} views with collisions; look at the screenshots in {shots}")


def main(a):
    if a == ["--version"]: print(VERSION); return 0
    if a == ["setup"]: return setup()
    if len(a) >= 2 and a[0] == "icons":
        if not ICONS.is_dir(): print("The AWS icons are not installed; run: iso.py setup"); return 1
        names = sorted(f.stem for f in ICONS.glob("*.svg")); hits = [n for n in names if all(t.lower() in n.lower() for t in a[1:])]
        print("\n".join(hits[:60]) or "no match"); print("glyph:" + " glyph:".join(GLYPHS)); return 0
    if len(a) == 2 and a[0] == "validate": return 0 if report(Spec(a[1])) else 1
    if len(a) == 3 and a[0] == "build":
        s = Spec(a[1])
        if not report(s): return 1
        out = s.html(); pathlib.Path(a[2]).write_text(out, encoding="utf-8"); print(f"{a[2]} ({len(out)//1024} KB)"); return 0
    if len(a) in (3, 5) and a[0] == "check": check(a[1], a[2], a[4] if len(a) == 5 and a[3] == "--png" else None); return 0
    print(__doc__); return 2


if __name__ == "__main__": sys.exit(main(sys.argv[1:]))
