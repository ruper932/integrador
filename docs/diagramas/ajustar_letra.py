"""Agranda la letra de páginas de draw.io y hace crecer las cajas hasta que el texto quepa.

Sirve para los diagramas dibujados a mano (o copiados) que quedaban con letra chica al colocarlos en la hoja
carta. Solo cambia tamaños de letra y de cajas (y, si se pide, separa las posiciones); no mueve conexiones.

Uso: python3 docs/diagramas/ajustar_letra.py archivo.drawio "Página" factor [sep_x sep_y]
Desde Python: ajustar(ruta, {"Página": (factor, sep_x, sep_y)})
Informa las cajas que se superponen después del ajuste para revisarlas.
"""
import base64
import html
import re
import sys
import urllib.parse
import xml.etree.ElementTree as ET
import zlib

from PIL import ImageFont

FONTS = {}
FONT_DIR = '/usr/share/fonts/TTF/'  # Arial.TTF y Arialbd.TTF (ttf-ms-fonts)


def font(size, bold):
    key = (round(size), bold)
    if key not in FONTS:
        FONTS[key] = ImageFont.truetype(FONT_DIR + ('Arialbd' if bold else 'Arial') + '.TTF', key[0])
    return FONTS[key]


def stylemap(st):
    return dict(p.split('=', 1) if '=' in p else (p, '') for p in st.split(';') if p)


def text_lines(value, base):
    """Líneas lógicas [(texto, tamaño, negrita)] del valor HTML de una celda."""
    v = re.sub(r'<br\s*/?>|</div>|</p>|</li>', '\n', value or '')
    out = []
    for line in v.split('\n'):
        size = base
        m = re.search(r'font-size:\s*(\d+)', line)
        if m:
            size = int(m.group(1))
        bold = '<b>' in line
        t = html.unescape(re.sub(r'<[^>]+>', '', line)).strip()
        if t:
            out.append((t, size, bold))
    return out


def wrapped_height(value, base, width, bold_all):
    """Alto del texto con ajuste de línea y ancho mínimo para que ninguna palabra se corte."""
    h = 0
    minw = 0
    for t, size, bold in text_lines(value, base):
        f = font(size, bold or bold_all)
        words, line, n = t.split(' '), '', 1
        for w in words:
            minw = max(minw, f.getlength(w))
            cand = (line + ' ' + w).strip()
            if f.getlength(cand) > width and line:
                n += 1
                line = w
            else:
                line = cand
        h += n * size * 1.17
    return h, minw


def spread(m, sx, sy):
    """Separa las posiciones (no los tamaños) de las celdas de primer nivel y los puntos de las líneas."""
    for c in m.iter('mxCell'):
        g = c.find('mxGeometry')
        if g is None:
            continue
        if c.get('vertex') and c.get('parent') == '1' and g.get('relative') != '1':
            x, y, w, h = (float(g.get(k, 0)) for k in ('x', 'y', 'width', 'height'))
            g.set('x', f'{(x + w / 2) * sx - w / 2:.1f}'); g.set('y', f'{(y + h / 2) * sy - h / 2:.1f}')
        if c.get('edge'):
            for p in g.iter('mxPoint'):
                if p.get('as') != 'offset':
                    p.set('x', f'{float(p.get("x", 0)) * sx:.1f}'); p.set('y', f'{float(p.get("y", 0)) * sy:.1f}')


def fit(m, factor):
    report = []
    for c in m.iter('mxCell'):
        st = c.get('style') or ''
        st = re.sub(r'fontSize=(\d+)', lambda k: f'fontSize={round(int(k.group(1)) * factor)}', st)
        c.set('style', st)
        if c.get('value'):
            c.set('value', re.sub(r'font-size:\s*(\d+)px', lambda k: f'font-size:{round(int(k.group(1)) * factor)}px',
                                  c.get('value')))
        if not c.get('vertex') or not c.get('value'):
            continue
        s = stylemap(st)
        g = c.find('mxGeometry')
        if g is None or g.get('relative') == '1':
            continue
        # Las figuras sin texto propio (actores, elipses, carriles) se dejan como están.
        if any(k in s for k in ('shape', 'rhombus', 'ellipse', 'swimlane')) and s.get('shape') not in (
                'note', 'folder', 'cube', 'cylinder3', 'module', 'process') and 'rhombus' not in s:
            continue
        x, y, w, h = (float(g.get(k, 0)) for k in ('x', 'y', 'width', 'height'))
        base = int(s.get('fontSize', 11))
        pad_x = float(s.get('spacingLeft', 0)) + float(s.get('spacingRight', 0)) + 2 * float(s.get('spacing', 2)) + 4
        pad_y = float(s.get('spacingTop', 0)) + float(s.get('spacingBottom', 0)) + 2 * float(s.get('spacing', 2)) + 4
        if s.get('shape') == 'cube':
            pad_x += 12; pad_y += 12
        if s.get('shape') == 'cylinder3':
            pad_y += 22
        k = 1.0
        if 'rhombus' in s:
            k = 0.62  # el texto de un rombo usa más o menos el rectángulo inscrito
        text = s.get('text') is not None or 'text' in st.split(';')[0]
        bold_all = s.get('fontStyle') in ('1', '3')
        if s.get('shape') == 'folder':
            pad_y += float(s.get('tabHeight', 20))
        if s.get('shape') == 'cube' or 'umlFrame' in st or w * h > 120000:
            # Contenedores: solo cuenta su encabezado.
            continue
        need, minw = wrapped_height(c.get('value'), base, w * k - pad_x, bold_all)
        nw = w
        if minw + pad_x > w * k:
            nw = (minw + pad_x) / k
        if nw != w:
            need, _ = wrapped_height(c.get('value'), base, nw * k - pad_x, bold_all)
        nh = max(h, (need + pad_y) / k)
        if 'rhombus' in s:
            # Un rombo crece poco en alto (las líneas que llegan de costado lo atravesarían) y el resto en ancho.
            nw = max(nw, w)
            value = c.get('value')

            def fits(W_, H_, value=value, base=base, pad_x=pad_x, pad_y=pad_y, bold_all=bold_all):
                return wrapped_height(value, base, W_ * 0.6 - pad_x, bold_all)[0] + pad_y <= H_ * 0.8
            nh = h
            while not fits(nw, nh) and nh < 1.3 * h:
                nh += 2
            while not fits(nw, nh) and nw < 3 * w:
                nw += 4
        if nw > w + 0.5 or nh > h + 0.5:
            va = s.get('verticalAlign', 'middle')
            g.set('x', f'{x - (nw - w) / 2:.1f}')
            if va != 'top' or text:
                g.set('y', f'{y - (nh - h) / 2:.1f}')
            g.set('width', f'{nw:.1f}'); g.set('height', f'{nh:.1f}')
            report.append((c.get('id'), html.unescape(re.sub(r'<[^>]+>', ' ', c.get('value')))[:40], w, h, nw, nh))
    return report


def boxes(m):
    cells = {c.get('id'): c for c in m.iter('mxCell')}
    out = {}
    for c in cells.values():
        g = c.find('mxGeometry')
        if c.get('vertex') and g is not None and g.get('width') and g.get('relative') != '1':
            x, y = float(g.get('x', 0)), float(g.get('y', 0))
            p = cells.get(c.get('parent'))
            while p is not None and p.get('vertex'):
                pg = p.find('mxGeometry'); x += float(pg.get('x', 0)); y += float(pg.get('y', 0))
                p = cells.get(p.get('parent'))
            out[c.get('id')] = (x, y, float(g.get('width')), float(g.get('height')), c.get('parent'),
                                c.get('style') or '', c.get('value') or '')
    return out


def overlaps(m):
    b = boxes(m)
    ids = list(b)
    res = []
    for i, a in enumerate(ids):
        for d in ids[i + 1:]:
            A, D = b[a], b[d]
            if A[4] != D[4]:
                continue
            ix = min(A[0] + A[2], D[0] + D[2]) - max(A[0], D[0])
            iy = min(A[1] + A[3], D[1] + D[3]) - max(A[1], D[1])
            if ix > 1 and iy > 1:
                inside = lambda P, Q: P[0] >= Q[0] - 1 and P[1] >= Q[1] - 1 and P[0] + P[2] <= Q[0] + Q[2] + 1 and P[1] + P[3] <= Q[1] + Q[3] + 1
                if inside(A, D) or inside(D, A):
                    continue
                lab = lambda X: html.unescape(re.sub(r'<[^>]+>', ' ', X[6]))[:25]
                res.append((a, lab(A), d, lab(D), round(ix), round(iy)))
    return res


def extent(m):
    b = boxes(m).values()
    xs = [v[0] for v in b] + [v[0] + v[2] for v in b]
    ys = [v[1] for v in b] + [v[1] + v[3] for v in b]
    for p in m.iter('mxPoint'):
        if p.get('as') not in ('offset',):
            xs.append(float(p.get('x', 0))); ys.append(float(p.get('y', 0)))
    return min(xs), min(ys), max(xs), max(ys)


def pages(path):
    tree = ET.parse(path)
    for d in tree.getroot().iter('diagram'):
        m = d.find('mxGraphModel')
        if m is None:
            m = ET.fromstring(urllib.parse.unquote(zlib.decompress(base64.b64decode(d.text), -15).decode()))
            d.text = None
            d.append(m)
        yield tree, d, m


def ajustar(path, plan):
    """Aplica {página: (factor, sep_x, sep_y)} y guarda el archivo sin comprimir."""
    tree = None
    for tree, d, m in pages(path):
        if d.get('name') in plan:
            factor, sx, sy = plan[d.get('name')]
            if (sx, sy) != (1, 1):
                spread(m, sx, sy)
            fit(m, factor)
            for o in overlaps(m):
                print(f'  {d.get("name")}: se superponen', o)
    tree.write(path, encoding='utf-8')


if __name__ == '__main__':
    args = sys.argv[1:]
    sep = (float(args[3]), float(args[4])) if len(args) > 4 else (1, 1)
    ajustar(args[0], {args[1]: (float(args[2]), *sep)})
