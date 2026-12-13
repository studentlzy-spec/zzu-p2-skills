import re
import xml.etree.ElementTree as ET

TOL = 0.12
NUM = r'[-+]?(?:\d*\.\d+|\d+\.?)(?:[eE][-+]?\d+)?'
TRANS = re.compile(r'translate\(\s*([^)]*)\)')
def _tag(e): return e.tag.rsplit('}', 1)[-1]
def _num(e, n):
    v = e.get(n)
    return float(re.sub(r'[^0-9.eE+-]', '', v)) if v else 0.0
def _collect(root):
    gs = {}
    def walk(e, tr):
        t = e.get('transform'); tr = tr + [t] if t else tr
        if _tag(e) == 'defs': return
        if _tag(e) == 'g' and e.get('id'): gs.setdefault(e.get('id'), []).append((e, tr))
        for c in e: walk(c, tr)
    walk(root, []); return gs
def _off(ts):
    s = ' '.join(ts).strip()
    if not s: return (0.0, 0.0)
    if TRANS.sub('', s).strip(' ,\t\r\n'): return None
    d = [0.0, 0.0]
    for a in TRANS.findall(s):
        v = a.replace(',', ' ').split()
        if len(v) not in (1, 2): return None
        try: d[0] += float(v[0]); d[1] += float(v[1]) if len(v) == 2 else 0.0
        except ValueError: return None
    return (d[0], d[1])
def _path(d):
    ts = re.findall(r'[A-Za-z]|' + NUM, d or '')
    pts, i, cmd, x, y, sx, sy, closed = [], 0, None, 0.0, 0.0, 0.0, 0.0, False
    while i < len(ts):
        t = ts[i]
        if t.isalpha():
            cmd = t; i += 1
            if cmd in 'Zz': closed = True; x, y = sx, sy
            elif cmd not in 'MmLl': return None, False
            continue
        if cmd is None or i + 1 >= len(ts): return None, False
        try: nx, ny = float(ts[i]), float(ts[i + 1])
        except ValueError: return None, False
        i += 2; x = nx if cmd in 'ML' else x + nx; y = ny if cmd in 'ML' else y + ny
        pts.append((x, y))
        if cmd in 'Mm': sx, sy = x, y; cmd = 'L' if cmd == 'M' else 'l'
    return (pts, closed) if pts else (None, False)
def _one(g, tag, gid, issues):
    def active(node):
        if _tag(node)=='defs':return
        if _tag(node)==tag:yield node
        for c in node:yield from active(c)
    es=list(active(g))
    if len(es) != 1: issues.append('%s: expected one <%s>, found %d' % (gid, tag, len(es))); return None
    return es[0]
def _shape(kind, pts, closed, ex, ey, eoy):
    if kind == 'error':
        if len(pts) != 2: return None, 'error is not a single vertical segment'
        (x0, y0), (x1, y1) = pts
        if abs(x0 - x1) > TOL: return None, 'error path is not vertical'
    else:
        if not closed and max(abs(pts[0][0] - pts[-1][0]), abs(pts[0][1] - pts[-1][1])) > 1e-9: return None, 'bar path not closed'
        if len(pts) == 5 and max(abs(pts[0][0] - pts[-1][0]), abs(pts[0][1] - pts[-1][1])) <= 1e-9: pts = pts[:-1]
        if len(pts) != 4: return None, 'bar is not a rectangular path'
        xs = sorted(p[0] for p in pts); ys = sorted(p[1] for p in pts); x0, x1, y0, y1 = xs[0], xs[-1], ys[0], ys[-1]
        if x1-x0<=1e-9: return None,'bar has zero width'
        if y1-y0<=1e-9 and abs(ey-eoy)>TOL: return None,'bar has unexpected zero height'
        for i in range(4):
            a, b = pts[i], pts[(i + 1) % 4]
            if (abs(a[0] - b[0]) > 1e-9 and abs(a[1] - b[1]) > 1e-9) or min(abs(a[0] - x0), abs(a[0] - x1)) > 1e-9 or min(abs(a[1] - y0), abs(a[1] - y1)) > 1e-9:
                return None, 'bar path is not an axis-aligned rectangle'
    cx=(x0+x1)/2
    return min(max(abs(cx-ex),abs(y0-ey),abs(y1-eoy)),max(abs(cx-ex),abs(y0-eoy),abs(y1-ey))),None
def audit(svg_path, expected):
    issues, checked, md = [], 0, 0.0
    try: root = ET.parse(svg_path).getroot()
    except Exception as e: return {'checked': 0, 'issues': ['cannot parse SVG: %s' % e], 'max_delta_pt': 0.0}
    groups = _collect(root)
    for it in expected or []:
        gid, kind = str(it.get('gid', '')), it.get('kind')
        if kind not in ('point', 'bar', 'error'): issues.append('%s: unknown kind %r' % (gid, kind)); continue
        try: ex, ey = float(it['x']), float(it['y']); eoy = float(it.get('other_y', 0.0))
        except (KeyError, TypeError, ValueError): issues.append('%s: invalid expected geometry' % gid); continue
        hits = groups.get(gid, [])
        if not hits: issues.append('%s: missing gid' % gid); continue
        if len(hits) > 1: issues.append('%s: duplicate gid (%d)' % (gid, len(hits))); continue
        g, tr = hits[0]; off = _off(tr)
        if off is None: issues.append('%s: unsupported transform' % gid); continue
        dx, dy = off
        try:
            e = _one(g, 'use' if kind == 'point' else 'path', gid, issues)
            if e is None: continue
            if e.get('transform'): issues.append('%s: unsupported transform on <%s>' % (gid, _tag(e))); continue
            if kind == 'point':
                delta = max(abs(_num(e, 'x') + dx - ex), abs(_num(e, 'y') + dy - ey))
            else:
                pts, closed = _path(e.get('d'))
                if pts is None: issues.append('%s: unsupported path commands' % gid); continue
                delta, msg = _shape(kind, [(x + dx, y + dy) for x, y in pts], closed, ex, ey, eoy)
                if msg: issues.append('%s: %s' % (gid, msg)); continue
                if kind=='bar' and 'width' in it:
                    xs=[p[0] for p in pts]
                    delta=max(delta,abs(max(xs)-min(xs)-it['width']))
        except Exception as e: issues.append('%s: cannot read geometry (%s)' % (gid, e)); continue
        checked += 1; md = max(md, abs(delta))
        if abs(delta) > TOL: issues.append('%s: geometry off by %.3f pt' % (gid, abs(delta)))
    return {'checked': checked, 'issues': issues, 'max_delta_pt': round(md, 6)}
