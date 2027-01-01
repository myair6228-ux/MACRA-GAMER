# -*- coding: utf-8 -*-
"""
ha_comic_base.py - Base del arte COMIC 2D propio de MACRA (estilo storytime animado).
Fuentes, texto con contorno, degradados y utilidades de dibujo. 100% MACRA.
"""

import math
import os
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

BW, BH = 900, 1600
HOR = 1000
PIE = 1195
TINTA = (26, 20, 38)
TINTA_A = (26, 20, 38, 255)
BLANCO = (255, 255, 255)

_FDIR = Path(os.environ.get("WINDIR", r"C:\Windows")) / "Fonts"
_FUENTES = {
    "comic": ("comicbd.ttf", "segoeprb.ttf", "Inkfree.ttf", "seguibl.ttf", "ariblk.ttf"),
    "titulo": ("seguibli.ttf", "ariblk.ttf", "impact.ttf"),
    "mano": ("segoeprb.ttf", "comicbd.ttf", "Inkfree.ttf"),
    "pixel": ("ariblk.ttf", "impact.ttf", "seguibl.ttf"),
}
_CACHE_F = {}


def fuente(tam, tipo="comic"):
    tam = max(8, int(tam))
    key = (tam, tipo)
    f = _CACHE_F.get(key)
    if f is None:
        f = None
        for nombre in _FUENTES.get(tipo, _FUENTES["comic"]):
            r = _FDIR / nombre
            if r.exists():
                try:
                    f = ImageFont.truetype(str(r), tam)
                    break
                except Exception:
                    pass
        if f is None:
            f = ImageFont.load_default()
        if len(_CACHE_F) > 220:
            _CACHE_F.clear()
        _CACHE_F[key] = f
    return f


def osc(c, f):
    """Oscurece (f<1) o aclara (f>1) un color RGB(A)."""
    if f <= 1.0:
        return tuple(max(0, int(x * f)) for x in c[:3])
    return tuple(min(255, int(x + (255 - x) * (f - 1.0))) for x in c[:3])


def rgba(c, a=255):
    return (int(c[0]), int(c[1]), int(c[2]), int(max(0, min(255, a))))


def grad(w, h, c1, c2, c3=None, p3=0.55):
    """Degradado vertical RGB -> RGBA usando numpy."""
    import numpy as np
    ys = np.linspace(0.0, 1.0, h, dtype=np.float32)[:, None, None]
    a = np.array(c1[:3], np.float32)[None, None, :]
    b = np.array(c2[:3], np.float32)[None, None, :]
    if c3 is None:
        arr = a + (b - a) * ys
    else:
        m = np.array(c3[:3], np.float32)[None, None, :]
        arr = np.where(ys < p3, a + (m - a) * (ys / max(1e-3, p3)),
                       m + (b - m) * ((ys - p3) / max(1e-3, 1.0 - p3)))
    arr = np.repeat(arr, w, axis=1)
    return Image.fromarray(arr.clip(0, 255).astype("uint8"), "RGB").convert("RGBA")


def texto_comic(texto, tam, color=(255, 255, 255), borde=9, color_borde=TINTA,
                tipo="comic", sombra=True, cache=True):
    """Texto con contorno grueso estilo comic (PNG RGBA centrado). Cacheado por argumentos."""
    key = (str(texto), int(tam), tuple(color[:3]), int(borde), tuple(color_borde[:3]),
           tipo, bool(sombra))
    if cache and key in _CACHE_TXT:
        return _CACHE_TXT[key]
    texto = str(texto)
    f = fuente(tam, tipo)
    sw = max(1, int(borde))
    tmp = Image.new("RGBA", (8, 8))
    dt = ImageDraw.Draw(tmp)
    try:
        bb = dt.textbbox((0, 0), texto, font=f, stroke_width=sw + 3)
    except Exception:
        bb = (0, 0, max(10, len(texto) * int(tam * 0.6)), tam * 2)
    off = max(0, int(tam * 0.10)) if sombra else 0
    w = int(bb[2] - bb[0] + 12 + off * 2)
    h = int(bb[3] - bb[1] + 12 + off * 2)
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    x = (w - (bb[2] - bb[0])) / 2.0 - bb[0]
    y = (h - (bb[3] - bb[1])) / 2.0 - bb[1]
    if sombra:
        d.text((x + off, y + off), texto, font=f, fill=(0, 0, 0, 150),
               stroke_width=sw, stroke_fill=(0, 0, 0, 150))
    d.text((x, y), texto, font=f, fill=rgba(color), stroke_width=sw,
           stroke_fill=rgba(color_borde))
    if cache:
        if len(_CACHE_TXT) > 600:
            _CACHE_TXT.clear()
        _CACHE_TXT[key] = im
    return im


_CACHE_TXT = {}


def trazo_poligono(d, pts, fill, contorno=TINTA_A, w=8):
    """Poligono relleno con contorno de tinta (sin depender de width en polygon)."""
    d.polygon(pts, fill=fill)
    if contorno and w:
        d.line(list(pts) + [pts[0]], fill=contorno, width=int(w), joint="curve")


def linea_gruesa(d, pts, col=TINTA_A, w=8):
    d.line(list(pts), fill=col, width=int(w), joint="curve")
