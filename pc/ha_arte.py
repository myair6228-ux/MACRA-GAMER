# -*- coding: utf-8 -*-
"""
ha_arte.py - Arte para las Historias Animadas de MACRA PC (estilo "En este pueblo" / anime).

- Quita el fondo (chroma key) de las imagenes de referencia de personajes
  (C:/MACRA/personajes/PGAMPLEYS.png y MACRA_GAMER.png) para usarlas como sprites animados.
- Dibuja escenarios por capas (cielo, lejos, suelo, frente) para parallax real:
  Roblox pueblo, Minecraft pueblo, Anime (escuela/sakura/ciudad) y Free Fire isla.
- Utilidades de texto con contorno (subtitulos y letreros).

Creador: MACRA / Yosef Martinez (arte 100% propio, sin copiar arte de otros kits).
"""
import math
import os
import random
from functools import lru_cache
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

BW, BH = 900, 1600           # lienzo base (9:16)
HOR = int(BH * 0.62)         # horizonte
PIE = 1195                   # y donde pisan los personajes (coordenadas base)

_DIR_FUENTES = Path(os.environ.get("WINDIR", r"C:\Windows")) / "Fonts"
_CACHE_FUENTES = {}
_TIPOS_FUENTE = {
    "black": ("ariblk.ttf", "impact.ttf", "seguibl.ttf", "arialbd.ttf"),
    "bold": ("seguibl.ttf", "arialbd.ttf", "segoeuib.ttf"),
}


# ==============================================================================
# COLOR / FUENTES / TEXTO
# ==============================================================================

def _rgb(c):
    return tuple(int(max(0, min(255, x))) for x in c[:3])


def lerp(c1, c2, u):
    return tuple(int(round(c1[i] + (c2[i] - c1[i]) * u)) for i in range(3))


mezcla = lerp


def _osc(c, f):
    """Oscurece (f<1) o aclara (f>1) un color."""
    if f <= 1.0:
        return tuple(max(0, int(x * f)) for x in c[:3])
    return tuple(min(255, int(x + (255 - x) * (f - 1.0))) for x in c[:3])


def _a(c, a=255):
    return (int(c[0]), int(c[1]), int(c[2]), int(max(0, min(255, a))))


def fuente(tam, tipo="black"):
    tam = max(8, int(tam))
    key = (tam, tipo)
    if key in _CACHE_FUENTES:
        return _CACHE_FUENTES[key]
    f = None
    for nombre in _TIPOS_FUENTE.get(tipo, _TIPOS_FUENTE["black"]):
        r = _DIR_FUENTES / nombre
        if r.exists():
            try:
                f = ImageFont.truetype(str(r), tam)
                break
            except Exception:
                pass
    if f is None:
        f = ImageFont.load_default()
    _CACHE_FUENTES[key] = f
    return f


@lru_cache(maxsize=512)
def texto_imagen(texto, tam, color=(255, 255, 255), borde=10, tipo="black",
                 color_borde=(0, 0, 0), sombra=True, relleno_extra=0):
    """Devuelve una imagen RGBA con el texto centrado, contorno grueso y sombra (cacheada)."""
    texto = str(texto)
    f = fuente(tam, tipo)
    tmp = Image.new("RGBA", (8, 8))
    d = ImageDraw.Draw(tmp)
    sw = max(1, int(borde))
    try:
        bb = d.textbbox((0, 0), texto, font=f, stroke_width=sw + 4)
    except Exception:
        bb = (0, 0, len(texto) * tam, tam * 2)
    off = max(0, int(tam * 0.12)) if sombra else 0
    w = int(bb[2] - bb[0] + 12 + off * 2)
    h = int(bb[3] - bb[1] + 12 + off * 2)
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    dd = ImageDraw.Draw(im)
    x = (w - (bb[2] - bb[0])) / 2.0 - bb[0]
    y = (h - (bb[3] - bb[1])) / 2.0 - bb[1]
    if sombra:
        dd.text((x + off, y + off), texto, font=f, fill=(0, 0, 0, 170), stroke_width=sw,
                stroke_fill=(0, 0, 0, 170))
    dd.text((x, y), texto, font=f, fill=_a(color), stroke_width=sw, stroke_fill=_a(color_borde))
    if relleno_extra:
        dd.text((x, y), texto, font=f, fill=_a(color), stroke_width=max(1, sw - relleno_extra),
                stroke_fill=_a(color))
    return im


def gradiente(w, h, c1, c2, c3=None, c3_pos=0.55):
    """Degradado vertical en RGB usando numpy."""
    ys = np.linspace(0.0, 1.0, h, dtype=np.float32)[:, None, None]
    a = np.array(_rgb(c1), np.float32)[None, None, :]
    b = np.array(_rgb(c2), np.float32)[None, None, :]
    if c3 is None:
        arr = a + (b - a) * ys
    else:
        m = np.array(_rgb(c3), np.float32)[None, None, :]
        arr = np.where(ys < c3_pos, a + (m - a) * (ys / max(0.01, c3_pos)),
                       m + (b - m) * ((ys - c3_pos) / max(0.01, 1.0 - c3_pos)))
    arr = np.repeat(arr, w, axis=1)
    return Image.fromarray(arr.clip(0, 255).astype(np.uint8), "RGB")


def _brillo(im, cx, cy, r, color, alpha=90, blur=30):
    """Agrega un resplandor radial suave (RGBA) sobre la imagen RGBA."""
    cap = Image.new("RGBA", im.size, (0, 0, 0, 0))
    dd = ImageDraw.Draw(cap)
    dd.ellipse([cx - r, cy - r, cx + r, cy + r], fill=_a(color, alpha))
    cap = cap.filter(ImageFilter.GaussianBlur(max(2, blur)))
    return Image.alpha_composite(im, cap)


# ==============================================================================
# PALETAS Y MAPA DE LUGARES
# ==============================================================================

PALETAS = {
    "dia": dict(cielo=((64, 152, 255), (196, 232, 255), (128, 200, 255)), sol=(255, 246, 190),
                nube=(255, 255, 255), montana=(126, 176, 226), agua=(70, 160, 230),
                suelo=((104, 168, 84), (48, 92, 56)), camino=(196, 170, 128), casa=(240, 228, 204),
                casa2=(224, 138, 104), techo=(176, 76, 62), ventana=(255, 232, 150),
                puerta=(120, 76, 54), arbol=(64, 152, 76), arbol2=(96, 186, 90), tronco=(108, 76, 52),
                cesped=(80, 166, 78), flor=(255, 120, 150), sakura=(255, 172, 204), noche=False),
    "atardecer": dict(cielo=((72, 42, 124), (255, 206, 118), (255, 112, 92)), sol=(255, 230, 150),
                      nube=(255, 196, 176), montana=(150, 92, 136), agua=(236, 130, 110),
                      suelo=((122, 92, 100), (50, 38, 62)), camino=(162, 118, 104), casa=(128, 88, 100),
                      casa2=(104, 72, 108), techo=(76, 44, 70), ventana=(255, 218, 128),
                      puerta=(54, 32, 44), arbol=(100, 66, 104), arbol2=(128, 80, 112), tronco=(48, 30, 40),
                      cesped=(88, 58, 84), flor=(255, 160, 140), sakura=(255, 150, 170), noche=False),
    "noche": dict(cielo=((6, 10, 34), (58, 48, 110), (24, 26, 76)), sol=(238, 242, 255),
                  nube=(64, 70, 118), montana=(28, 30, 70), agua=(28, 44, 96),
                  suelo=((34, 38, 72), (10, 12, 30)), camino=(52, 54, 92), casa=(38, 40, 74),
                  casa2=(50, 40, 78), techo=(24, 24, 50), ventana=(255, 222, 126),
                  puerta=(16, 14, 32), arbol=(26, 54, 64), arbol2=(34, 70, 74), tronco=(26, 20, 34),
                  cesped=(30, 60, 66), flor=(210, 150, 220), sakura=(220, 160, 210), noche=True),
    "bosque": dict(cielo=((76, 164, 214), (214, 240, 228), (152, 214, 232)), sol=(255, 250, 214),
                   nube=(255, 255, 255), montana=(104, 156, 150), agua=(70, 160, 200),
                   suelo=((74, 136, 76), (28, 62, 44)), camino=(172, 144, 104), casa=(232, 216, 188),
                   casa2=(210, 128, 96), techo=(150, 66, 56), ventana=(255, 232, 150),
                   puerta=(112, 72, 50), arbol=(44, 128, 70), arbol2=(74, 168, 82), tronco=(96, 66, 46),
                   cesped=(58, 142, 70), flor=(255, 210, 110), sakura=(255, 178, 206), noche=False),
}

# (estilo, lugar) -> (variante de paleta, tipo de escenario)
MAPA_LUGARES = {
    "roblox_pueblo": {"plaza": ("dia", "pueblo"), "calle": ("atardecer", "calle"),
                      "bosque": ("bosque", "bosque"), "noche": ("noche", "pueblo"),
                      "casa": ("noche", "casa")},
    "roblox_crush": {"escuela": ("dia", "escuela"), "salon": ("dia", "escuela"),
                     "patio": ("dia", "sakura"), "parque": ("atardecer", "sakura"),
                     "calle": ("atardecer", "calle"), "casa": ("noche", "casa"),
                     "noche": ("noche", "pueblo")},
    "minecraft_pueblo": {"plaza": ("dia", "pueblo"), "bosque": ("bosque", "bosque"),
                         "calle": ("atardecer", "pueblo"), "noche": ("noche", "pueblo"),
                         "granja": ("dia", "granja"), "casa": ("noche", "casa")},
    "anime": {"escuela": ("dia", "escuela"), "calle": ("atardecer", "calle"),
              "parque": ("dia", "sakura"), "noche": ("noche", "ciudad"),
              "plaza": ("atardecer", "calle"), "salon": ("dia", "escuela")},
    "freefire_isla": {"isla": ("dia", "isla"), "bahia": ("atardecer", "bahia"),
                      "selva": ("bosque", "isla"), "noche": ("noche", "isla"),
                      "bunker": ("dia", "bunker")},
}
ESTILOS = list(MAPA_LUGARES.keys())


def lugar_valido(estilo, lugar):
    mapa = MAPA_LUGARES.get(estilo) or MAPA_LUGARES["roblox_pueblo"]
    l = str(lugar or "").strip().lower()
    return l if l in mapa else list(mapa.keys())[0]


def _nube(d, estilo, x, y, w, pal, rnd):
    col = _a(pal["nube"], 235)
    if estilo in ("minecraft", "minecraft_pueblo"):
        b = max(18, int(w * 0.14))
        for fx, fy in ((0.0, 0.35), (0.14, 0.18), (0.30, 0.0), (0.50, 0.10), (0.68, 0.26), (0.84, 0.40)):
            d.rectangle([x + fx * w, y + fy * w * 0.6, x + fx * w + b * 1.6, y + fy * w * 0.6 + b], fill=col)
    elif estilo in ("roblox", "roblox_pueblo", "roblox_crush"):
        d.rounded_rectangle([x, y, x + w, y + w * 0.26], radius=int(w * 0.13), fill=col)
        d.rounded_rectangle([x + w * 0.18, y - w * 0.16, x + w * 0.56, y + w * 0.12], radius=int(w * 0.12), fill=col)
        d.rounded_rectangle([x + w * 0.52, y - w * 0.09, x + w * 0.86, y + w * 0.12], radius=int(w * 0.1), fill=col)
    else:
        for i in range(7):
            cx = x + (i + 0.5) / 7.0 * w + rnd.uniform(-0.04, 0.04) * w
            cy = y + w * 0.08 + rnd.uniform(-0.05, 0.03) * w
            r = w * (0.14 + 0.08 * rnd.random())
            d.ellipse([cx - r, cy - r * 0.72, cx + r, cy + r * 0.72], fill=col)


def _montanas(d, pal, rnd, estilo):
    """Montanas / colinas lejanas en la capa del cielo."""
    col = pal["montana"]
    col2 = _osc(col, 0.86)
    if estilo in ("minecraft", "minecraft_pueblo", "roblox", "roblox_pueblo", "roblox_crush"):
        # siluetas escalonadas (bloques) para mantener el look
        for capa, (color, alt) in enumerate(((col2, 0.13), (col, 0.085))):
            paso = 64 if estilo in ("minecraft", "minecraft_pueblo") else 90
            x = -paso
            while x < BW + paso:
                colina = alt * BH * (0.45 + 0.55 * rnd.random())
                w = paso * rnd.choice([2, 3, 4])
                d.rectangle([x, HOR - colina, x + w, HOR + 4], fill=color)
                x += w
    else:
        for capa, (color, alt) in enumerate(((col2, 0.17), (col, 0.11))):
            pts = [(0, HOR + 4)]
            x = 0
            fase = rnd.uniform(0, 6.28)
            while x <= BW:
                y = HOR - alt * BH * (0.45 + 0.35 * math.sin(x * 0.004 + fase) + 0.2 * rnd.random())
                pts.append((x, y))
                x += rnd.randint(40, 90)
            pts.append((BW, HOR + 4))
            d.polygon(pts, fill=_a(color, 255))


def _hacer_cielo(estilo, pal, rnd):
    im = gradiente(BW, BH, pal["cielo"][0], pal["cielo"][1], pal["cielo"][2], c3_pos=0.5 if pal["noche"] else 0.58)
    im = im.convert("RGBA")
    d = ImageDraw.Draw(im, "RGBA")

    if pal["noche"]:
        # estrellas
        for _ in range(190):
            sx, sy = rnd.randint(0, BW - 1), rnd.randint(0, int(HOR * 0.82))
            r = rnd.choice([1, 1, 1, 2, 2, 3])
            a = rnd.randint(120, 255)
            d.ellipse([sx - r, sy - r, sx + r, sy + r], fill=(236, 240, 255, a))
            if r == 3:
                d.line([sx - 7, sy, sx + 7, sy], fill=(255, 255, 255, 150), width=1)
                d.line([sx, sy - 7, sx, sy + 7], fill=(255, 255, 255, 150), width=1)
        # luna
        mx = rnd.randint(int(BW * 0.18), int(BW * 0.82))
        my = rnd.randint(int(HOR * 0.14), int(HOR * 0.32))
        mr = rnd.randint(54, 74)
        im = _brillo(im, mx, my, int(mr * 2.6), pal["sol"], alpha=46, blur=36)
        d = ImageDraw.Draw(im, "RGBA")
        d.ellipse([mx - mr, my - mr, mx + mr, my + mr], fill=_a(pal["sol"], 255))
        d.ellipse([mx - mr + 22, my - mr + 14, mx + mr - 12, my + mr - 8], fill=(40, 38, 84, 60))
        d.ellipse([mx - mr + 8, my - mr + 30, mx + mr - 26, my + mr - 12], fill=_a(pal["sol"], 255))
    else:
        sx = rnd.randint(int(BW * 0.16), int(BW * 0.84))
        sy = rnd.randint(int(HOR * 0.16), int(HOR * 0.34))
        sr = rnd.randint(58, 80)
        halo_col = pal["sol"] if pal["cielo"][0][0] < 120 else (255, 236, 160)
        im = _brillo(im, sx, sy, int(sr * 3.0), halo_col, alpha=64, blur=40)
        im = _brillo(im, sx, sy, int(sr * 1.7), halo_col, alpha=90, blur=20)
        d = ImageDraw.Draw(im, "RGBA")
        if estilo in ("minecraft", "minecraft_pueblo"):
            d.rectangle([sx - sr, sy - sr, sx + sr, sy + sr], fill=_a(pal["sol"], 255))
            d.rectangle([sx - sr + 14, sy - sr + 14, sx + sr - 14, sy + sr - 14], fill=_a(_osc(pal["sol"], 1.0), 255))
        else:
            d.ellipse([sx - sr, sy - sr, sx + sr, sy + sr], fill=_a(pal["sol"], 255))

    # nubes
    n = rnd.randint(4, 6) if not pal["noche"] else rnd.randint(2, 4)
    for _ in range(n):
        cx = rnd.randint(-120, BW - 60)
        cy = rnd.randint(int(HOR * 0.10), int(HOR * 0.52))
        cw = rnd.randint(170, 330)
        _nube(d, estilo, cx, cy, cw, pal, rnd)

    # montanas lejanas
    _montanas(d, pal, rnd, estilo)

    # pajaros (pinceladas en V) de dia
    if not pal["noche"] and estilo in ("anime", "roblox_pueblo", "roblox_crush", "freefire_isla"):
        for _ in range(rnd.randint(3, 6)):
            bx, by = rnd.randint(60, BW - 60), rnd.randint(40, int(HOR * 0.45))
            s = rnd.randint(8, 15)
            d.line([bx - s, by, bx, by + s * 0.5], fill=(40, 50, 70, 190), width=3)
            d.line([bx, by + s * 0.5, bx + s, by], fill=(40, 50, 70, 190), width=3)
    return im


# ==============================================================================
# EDIFICIOS, ARBOLES Y PROPS (capa "lejos")
# ==============================================================================

def _ventana(d, x, y, w, h, pal, estilo, noche, cruz=True, marco=None):
    marco = marco or _osc(pal["casa"], 0.62)
    d.rectangle([x - 4, y - 4, x + w + 4, y + h + 4], fill=marco)
    if noche:
        col = pal["ventana"]
        d.rectangle([x, y, x + w, y + h], fill=_a(col, 255))
        d.rectangle([x, y, x + w, y + int(h * 0.45)], fill=_a(_osc(col, 1.0), 255))
        if cruz:
            d.line([x + w / 2, y, x + w / 2, y + h], fill=marco, width=3)
            d.line([x, y + h / 2, x + w, y + h / 2], fill=marco, width=3)
    else:
        d.rectangle([x, y, x + w, y + h], fill=(150, 208, 240, 255))
        d.polygon([(x + 3, y + h - 3), (x + int(w * 0.55), y + 3), (x + int(w * 0.8), y + 3),
                   (x + 3, y + int(h * 0.62))], fill=(210, 238, 255, 210))
        if cruz:
            d.line([x + w / 2, y, x + w / 2, y + h], fill=marco, width=3)
            d.line([x, y + h / 2, x + w, y + h / 2], fill=marco, width=3)
    d.rectangle([x - 6, y + h + 3, x + w + 6, y + h + 9], fill=marco)


def _casa_roblox(d, x, base, w, h, pal, rnd, noche):
    casa = rnd.choice([pal["casa"], pal["casa2"], mezcla(pal["casa"], pal["casa2"], 0.5),
                       mezcla(pal["casa"], (255, 255, 255), 0.14)])
    d.rectangle([x, base - h, x + w, base], fill=_a(casa))
    d.rectangle([x + w - 12, base - h, x + w, base], fill=_a(_osc(casa, 0.84)))
    d.rectangle([x, base - h, x + w, base - h + 14], fill=_a(_osc(casa, 0.78)))
    # zocalo
    d.rectangle([x, base - 26, x + w, base], fill=_a(_osc(casa, 0.7)))
    techo = rnd.choice([pal["techo"], _osc(casa, 0.55), (92, 64, 110)])
    d.rounded_rectangle([x - 16, base - h - 30, x + w + 16, base - h + 8], radius=9, fill=_a(techo))
    d.rounded_rectangle([x - 16, base - h - 30, x + w + 16, base - h - 18], radius=9, fill=_a(_osc(techo, 1.18)))
    # chimenea
    if rnd.random() < 0.5 and w > 150:
        cx = x + int(w * rnd.uniform(0.62, 0.82))
        d.rectangle([cx, base - h - 66, cx + 30, base - h - 20], fill=_a(_osc(techo, 0.82)))
        d.rectangle([cx - 5, base - h - 74, cx + 35, base - h - 62], fill=_a(_osc(techo, 0.7)))
    # puerta
    dw = max(44, int(w * 0.24))
    dx = x + int(w * (0.16 if rnd.random() < 0.5 else 0.58))
    d.rounded_rectangle([dx - 5, base - 120, dx + dw + 5, base], radius=8, fill=_a(_osc(casa, 0.5)))
    d.rounded_rectangle([dx, base - 114, dx + dw, base], radius=6, fill=_a(pal["puerta"]))
    d.ellipse([dx + dw - 14, base - 62, dx + dw - 6, base - 54], fill=(255, 220, 120, 255))
    # ventanas
    nv = 2 if w >= 150 else 1
    for i in range(nv):
        wx = x + int(w * (0.14 + 0.46 * i)) if nv == 2 else x + int(w * 0.3)
        ww = int(w * 0.24) if nv == 2 else int(w * 0.3)
        _ventana(d, wx, base - h + 46, ww, int(h * 0.34), pal, "roblox", noche)
    if noche:
        d.rectangle([x, base - 34, x + w, base - 28], fill=_a(_osc(pal["ventana"], 0.85)))
    return casa


def _bloque(d, x, y, w, h, col, rnd, bevel=True):
    c = _osc(col, rnd.uniform(0.93, 1.06))
    d.rectangle([x, y, x + w, y + h], fill=_a(c))
    if bevel:
        d.line([x, y, x + w, y], fill=_a(_osc(c, 1.18)), width=2)
        d.line([x, y, x, y + h], fill=_a(_osc(c, 1.1)), width=2)
        d.line([x, y + h, x + w, y + h], fill=_a(_osc(c, 0.78)), width=2)
        d.line([x + w, y, x + w, y + h], fill=_a(_osc(c, 0.82)), width=2)


def _casa_minecraft(d, x, base, w, h, pal, rnd, noche, b=36):
    cols = ["madera", "madera2", "piedra", "blanco"]
    tipo = rnd.choice(cols)
    base_col = {"madera": (188, 152, 100), "madera2": (164, 128, 82), "piedra": (178, 178, 184),
                "blanco": (232, 228, 216)}[tipo]
    noche_tint = pal["noche"]
    if noche_tint:
        base_col = _osc(base_col, 0.45)
    nx = max(3, int(w // b))
    ny = max(3, int(h // b))
    x0 = x
    y0 = base - ny * b
    for iy in range(ny):
        for ix in range(nx):
            _bloque(d, x0 + ix * b, y0 + iy * b, b, b, base_col, rnd)
    # techo escalonado de bloques oscuros
    techo_col = (112, 74, 54) if rnd.random() < 0.6 else (86, 86, 100)
    if noche_tint:
        techo_col = _osc(techo_col, 0.5)
    pasos = max(2, int(nx // 2))
    for k in range(pasos):
        yy = y0 - (k + 1) * (b // 2)
        _bloque(d, x0 - (k + 1) * 4, yy, (nx + 2) * b * 1.0 + (k + 1) * 8, b // 2 + 4, techo_col, rnd)
    # puerta
    dx = x0 + (nx // 2) * b
    for iy in range(2):
        _bloque(d, dx, base - (iy + 1) * b, b, b, (96, 62, 40), rnd, bevel=True)
    d.rectangle([dx + b - 12, base - int(b * 1.15), dx + b - 6, base - int(b * 1.15) + 8], fill=(220, 190, 90, 255))
    # ventanas de cristal
    for (ix, iy) in ((0, max(1, ny - 2)), (nx - 1, max(1, ny - 2))):
        gx, gy = x0 + ix * b, y0 + iy * b
        if noche:
            d.rectangle([gx + 3, gy + 3, gx + b - 3, gy + b - 3], fill=_a(pal["ventana"]))
        else:
            d.rectangle([gx + 3, gy + 3, gx + b - 3, gy + b - 3], fill=(150, 210, 240, 230))
        d.line([gx + 3, gy + 3, gx + b - 3, gy + 3], fill=(235, 245, 250, 255), width=3)
    # antorcha junto a la puerta
    tx = dx + (b + 8 if dx + b + 20 < x0 + nx * b else -14)
    d.rectangle([tx, base - b - 6, tx + 6, base - 6], fill=(120, 84, 52, 255))
    d.rectangle([tx - 3, base - b - 14, tx + 9, base - b - 2], fill=(255, 196, 60, 255))
    if noche:
        im2 = None
    return (tx, base - b - 8)


def _casa_anime(d, x, base, w, h, pal, rnd, noche):
    casa = rnd.choice([(250, 240, 224), (244, 224, 208), (226, 232, 244), (250, 228, 220), (236, 236, 226)])
    if noche:
        casa = _osc(casa, 0.5)
    contorno = (52, 40, 60)
    d.rectangle([x, base - h, x + w, base], fill=_a(casa))
    d.rectangle([x, base - h, x + w, base - h + 16], fill=_a(_osc(casa, 0.88)))
    d.rectangle([x, base - 28, x + w, base], fill=_a(_osc(casa, 0.76)))
    d.rectangle([x, base - h, x + w, base], outline=_a(contorno), width=4)
    # techo a dos aguas
    techo = rnd.choice([(188, 86, 74), (120, 98, 150), (88, 120, 152), (170, 110, 80)])
    if noche:
        techo = _osc(techo, 0.55)
    alto = max(50, int(h * 0.34))
    d.polygon([(x - 18, base - h + 6), (x + w / 2.0, base - h - alto), (x + w + 18, base - h + 6)], fill=_a(techo))
    d.line([(x - 18, base - h + 6), (x + w / 2.0, base - h - alto), (x + w + 18, base - h + 6)], fill=_a(contorno), width=4)
    for k in range(1, 5):
        u = k / 5.0
        yy = base - h + 6 - alto * (1 - u) * 0.5 + 10
        d.line([(x - 6 + w * 0.12 * u, yy), (x + w + 6 - w * 0.12 * u, yy)], fill=_a(_osc(techo, 0.78)), width=3)
    # puerta con toldo
    dw = max(46, int(w * 0.22))
    dx = x + int(w * (0.14 if rnd.random() < 0.5 else 0.6))
    d.rectangle([dx, base - 118, dx + dw, base], fill=_a((120, 76, 56) if not noche else (58, 40, 44)))
    d.rectangle([dx, base - 118, dx + dw, base], outline=_a(contorno), width=3)
    d.rectangle([dx + dw - 14, base - 64, dx + dw - 6, base - 56], fill=(255, 220, 120, 255))
    toldo = rnd.choice([(220, 80, 70), (70, 140, 200), (80, 170, 110)])
    for k in range(3):
        d.rectangle([dx - 8 + k * (dw + 16) / 3.0, base - 136, dx - 8 + (k + 1) * (dw + 16) / 3.0, base - 116],
                    fill=_a(toldo if k % 2 == 0 else (245, 240, 232)))
    # ventanas
    nv = 2 if w >= 170 else 1
    for i in range(nv):
        wx = x + int(w * (0.12 + 0.48 * i)) if nv == 2 else x + int(w * 0.28)
        ww = int(w * 0.24) if nv == 2 else int(w * 0.36)
        wy = base - h + int(h * 0.26)
        _ventana(d, wx, wy, ww, int(h * 0.34), pal, "anime", noche, marco=_osc(casa, 0.55))
        # macetas
        d.rectangle([wx - 4, wy + int(h * 0.34) + 12, wx + ww + 4, wy + int(h * 0.34) + 24], fill=(128, 82, 58, 255))
        for k in range(4):
            fx = wx + 4 + k * (ww - 8) / 3.0
            d.ellipse([fx - 7, wy + int(h * 0.34) + 2, fx + 7, wy + int(h * 0.34) + 16],
                      fill=_a(rnd.choice([(240, 110, 130), (255, 200, 90), (250, 250, 250)])))
    return casa


def _edificio_anime(d, x, base, w, h, pal, rnd, noche):
    col = rnd.choice([(56, 62, 98), (48, 54, 88), (64, 58, 96), (44, 66, 92)])
    if not noche:
        col = rnd.choice([(176, 190, 214), (198, 190, 214), (164, 200, 214)])
    d.rectangle([x, base - h, x + w, base], fill=_a(col))
    d.rectangle([x, base - h, x + w, base], outline=_a(_osc(col, 0.55)), width=3)
    # letrero luminoso
    if rnd.random() < 0.6:
        sc = rnd.choice([(255, 80, 120), (80, 220, 255), (255, 200, 70)])
        sy = base - h + rnd.randint(20, 60)
        d.rectangle([x + 12, sy, x + w - 12, sy + 16], fill=_a(sc, 220))
    cols = max(2, int(w // 46))
    filas = max(2, int(h // 56))
    for fy in range(filas):
        for fx in range(cols):
            if rnd.random() < (0.55 if noche else 0.35):
                vx = x + 12 + fx * (w - 24) / cols
                vy = base - h + 30 + fy * (h - 50) / filas
                vw = (w - 24) / cols * 0.62
                vh = (h - 50) / filas * 0.5
                colv = rnd.choice([(255, 226, 140), (255, 200, 120), (190, 232, 255)])
                d.rectangle([vx, vy, vx + vw, vy + vh], fill=_a(colv, 235))
    return col


def _escuela_anime(d, x, base, w, h, pal, rnd, noche):
    contorno = (46, 38, 60)
    cuerpo = (246, 236, 220) if not noche else (70, 62, 92)
    d.rectangle([x, base - h, x + w, base], fill=_a(cuerpo))
    d.rectangle([x, base - 36, x + w, base], fill=_a(_osc(cuerpo, 0.8)))
    d.rectangle([x, base - h, x + w, base], outline=_a(contorno), width=4)
    # techo plano con cornisa
    d.rectangle([x - 14, base - h - 18, x + w + 14, base - h + 6], fill=_a((88, 98, 130) if not noche else (34, 36, 62)))
    d.rectangle([x - 14, base - h - 18, x + w + 14, base - h + 6], outline=_a(contorno), width=3)
    # torre central con reloj
    tw = int(w * 0.22)
    tx = x + int((w - tw) / 2)
    th = int(h * 0.26)
    d.rectangle([tx, base - h - th, tx + tw, base - h + 10], fill=_a(_osc(cuerpo, 0.96)))
    d.rectangle([tx, base - h - th, tx + tw, base - h + 10], outline=_a(contorno), width=3)
    d.polygon([(tx - 12, base - h - th), (tx + tw / 2.0, base - h - th - 46), (tx + tw + 12, base - h - th)],
              fill=_a((166, 84, 74) if not noche else (60, 44, 68)))
    d.line([(tx - 12, base - h - th), (tx + tw / 2.0, base - h - th - 46), (tx + tw + 12, base - h - th)],
           fill=_a(contorno), width=4)
    cx, cy, cr = tx + tw // 2, base - h - th // 2, 26
    d.ellipse([cx - cr, cy - cr, cx + cr, cy + cr], fill=(255, 252, 240, 255), outline=_a(contorno), width=4)
    d.line([cx, cy, cx, cy - cr + 6], fill=_a(contorno), width=4)
    d.line([cx, cy, cx + cr - 9, cy + 4], fill=_a(contorno), width=4)
    # filas de ventanas (2 pisos)
    pisos = 2
    for piso in range(pisos):
        wy = base - h + 34 + piso * int((h - 70) / 2.0)
        wh = int((h - 70) / 2.0 * 0.52)
        n = 7
        for i in range(n):
            wx = x + 26 + i * (w - 52) / n
            ww = (w - 52) / n * 0.62
            if tx - 10 < wx < tx + tw + 10:
                continue
            _ventana(d, wx, wy, ww, wh, pal, "anime", noche, marco=_osc(cuerpo, 0.55))
    # entrada
    dw = int(w * 0.16)
    dx = x + int((w - dw) / 2)
    d.rectangle([dx, base - 122, dx + dw, base], fill=_a((104, 68, 52) if not noche else (40, 32, 46)))
    d.rectangle([dx, base - 122, dx + dw, base], outline=_a(contorno), width=3)
    d.line([dx + dw / 2, base - 122, dx + dw / 2, base], fill=_a(contorno), width=3)
    # letrero
    f_l = fuente(32, "black")
    d.rounded_rectangle([tx - 10, base - h + 12, tx + tw + 10, base - h + 62], radius=6, fill=_a((60, 70, 100)))
    d.text((tx + tw // 2, base - h + 37), "ESCUELA", font=f_l, fill=(255, 255, 255, 255), anchor="mm",
           stroke_width=4, stroke_fill=(20, 24, 44, 255))
    return cuerpo


def _arbol_roblox(d, x, base, s, pal, rnd):
    tronco = _osc(pal["tronco"], 0.9 if pal["noche"] else 1.0)
    tw = max(14, int(s * 0.16))
    th = int(s * 0.55)
    d.rounded_rectangle([x - tw / 2, base - th, x + tw / 2, base], radius=4, fill=_a(tronco))
    d.rectangle([x, base - th, x + tw / 2, base], fill=_a(_osc(tronco, 0.82)))
    col = pal["arbol"]
    for dx, dy, r in ((0, -th - 20, 0.34), (-0.26, -th + 10, 0.26), (0.26, -th + 6, 0.28), (0, -th + 34, 0.3)):
        rr = s * r
        d.rounded_rectangle([x + dx * s - rr, base + dy - rr * 0.8, x + dx * s + rr, base + dy + rr * 0.8],
                            radius=int(rr * 0.4), fill=_a(_osc(col, rnd.uniform(0.9, 1.1))))
    for _ in range(4):
        hx, hy = x + rnd.uniform(-0.25, 0.25) * s, base - th - rnd.uniform(-10, 40)
        d.rounded_rectangle([hx - 14, hy - 9, hx + 14, hy + 9], radius=6, fill=_a(_osc(pal["arbol2"], 1.02)))


def _arbol_minecraft(d, x, base, s, pal, rnd, b=26):
    tronco = (118, 84, 52) if not pal["noche"] else (50, 40, 44)
    alto = int(s * 0.5 / b)
    for i in range(alto + 1):
        _bloque(d, x - b // 2, base - (i + 1) * b, b, b, tronco, rnd)
    hoja = pal["arbol"] if not pal["noche"] else (30, 64, 68)
    hoja2 = pal["arbol2"] if not pal["noche"] else (40, 82, 80)
    y0 = base - (alto + 1) * b
    forma = [(0, -3), (0, -2), (-1, -2), (1, -2), (-2, -1), (-1, -1), (0, -1), (1, -1), (2, -1),
             (-1, 0), (0, 0), (1, 0), (0, -4)]
    for (ix, iy) in forma:
        if rnd.random() < 0.12 and iy < 0:
            continue
        _bloque(d, x - b // 2 + ix * b, y0 + iy * b, b, b, rnd.choice([hoja, hoja2, _osc(hoja, 1.1)]), rnd)


def _sakura(d, x, base, s, pal, rnd, noche_claro=False):
    tronco = (104, 70, 62) if not pal["noche"] else (40, 32, 48)
    tw = max(18, int(s * 0.10))
    th = int(s * 0.62)
    d.polygon([(x - tw, base), (x - tw * 0.6, base - th), (x + tw * 0.7, base - th), (x + tw, base)], fill=_a(tronco))
    for sg in (-1, 1):
        d.line([(x + sg * tw * 0.3, base - th * 0.62), (x + sg * s * 0.28, base - th - s * 0.10)],
               fill=_a(tronco), width=max(6, int(s * 0.045)))
    rosas = [(255, 178, 206), (255, 202, 222), (244, 146, 186), (255, 224, 236)]
    if pal["noche"]:
        rosas = [(150, 110, 160), (176, 132, 180), (128, 96, 150), (196, 156, 196)]
    cx, cy = x, base - th - s * 0.14
    for _ in range(26):
        ox, oy = rnd.uniform(-0.36, 0.36) * s, rnd.uniform(-0.26, 0.22) * s
        r = rnd.uniform(0.10, 0.2) * s
        col = rnd.choice(rosas)
        d.ellipse([cx + ox - r, cy + oy - r * 0.8, cx + ox + r, cy + oy + r * 0.8], fill=_a(col, 242))
    for _ in range(16):
        ox, oy = rnd.uniform(-0.3, 0.3) * s, rnd.uniform(-0.2, 0.12) * s
        r = rnd.uniform(0.05, 0.1) * s
        d.ellipse([cx + ox - r, cy + oy - r * 0.7, cx + ox + r, cy + oy + r * 0.7], fill=_a((255, 236, 244) if not pal["noche"] else (210, 180, 220), 235))


def _pino(d, x, base, s, pal, rnd):
    col = pal["arbol"] if not pal["noche"] else (26, 56, 66)
    tw = max(10, int(s * 0.09))
    d.rectangle([x - tw / 2, base - s * 0.28, x + tw / 2, base], fill=_a(pal["tronco"]))
    for k in range(4):
        r = s * (0.34 - k * 0.06)
        y = base - s * 0.2 - k * s * 0.2
        d.polygon([(x - r, y), (x, y - s * 0.34), (x + r, y)], fill=_a(_osc(col, rnd.uniform(0.9, 1.1))))
        d.line([(x, y - s * 0.34), (x - r, y)], fill=_a(_osc(col, 1.16)), width=2)


def _palmera(d, x, base, s, pal, rnd):
    tronco = (146, 104, 66) if not pal["noche"] else (48, 40, 52)
    seg = 9
    px, py = x, base
    for i in range(seg):
        u = i / float(seg)
        nx = x + math.sin(u * 2.0) * s * 0.12 + u * s * 0.06
        ny = base - (u + 0.11) * s * 0.72
        d.polygon([(px - 14 + u * 5, py), (nx - 11 + u * 4, ny), (nx + 11 + u * 4, ny), (px + 14 + u * 5, py)],
                  fill=_a(_osc(tronco, rnd.uniform(0.9, 1.08))))
        px, py = nx, ny
    hoja = (46, 150, 84) if not pal["noche"] else (24, 70, 72)
    hoja2 = (78, 186, 96) if not pal["noche"] else (34, 92, 86)
    for ang in (-160, -130, -100, -70, -40, -15, 15, 165):
        rad = math.radians(ang)
        largo = s * rnd.uniform(0.34, 0.46)
        ex, ey = px + math.cos(rad) * largo, py + math.sin(rad) * largo * 0.72 + s * 0.08
        mx, my = px + math.cos(rad) * largo * 0.5, py + math.sin(rad) * largo * 0.25 - s * 0.07
        d.line([(px, py), (mx, my), (ex, ey)], fill=_a(rnd.choice([hoja, hoja2])), width=max(8, int(s * 0.05)), joint="curve")
    d.ellipse([px - 16, py - 10, px + 16, py + 18], fill=_a((106, 74, 46) if not pal["noche"] else (40, 34, 48)))


def _farol(d, x, base, alto, pal, noche, lado=1):
    poster = (54, 58, 84) if noche else (86, 90, 112)
    d.rectangle([x - 5, base - alto, x + 5, base], fill=_a(poster))
    d.rectangle([x - 22, base - 10, x + 22, base], fill=_a(_osc(poster, 0.8)))
    d.line([(x, base - alto), (x + 36 * lado, base - alto - 8)], fill=_a(poster), width=8)
    lx, ly = x + 38 * lado, base - alto - 4
    d.rounded_rectangle([lx - 18, ly - 8, lx + 18, ly + 18], radius=8, fill=_a(poster))
    col = pal["ventana"]
    d.ellipse([lx - 11, ly - 2, lx + 11, ly + 20], fill=_a(_osc(col, 1.0) if noche else (220, 226, 232), 255))
    if noche:
        for r, a in ((90, 26), (55, 44), (28, 84)):
            d.ellipse([lx - r, ly + 8 - r, lx + r, ly + 8 + r], fill=_a(col, a))


def _valla(d, x0, x1, base, pal, alto=70):
    col = (238, 232, 220) if not pal["noche"] else (54, 54, 86)
    d.rectangle([x0, base - alto * 0.7, x1, base - alto * 0.7 + 10], fill=_a(col))
    d.rectangle([x0, base - alto * 0.35, x1, base - alto * 0.35 + 10], fill=_a(col))
    x = x0
    while x <= x1:
        d.rectangle([x, base - alto, x + 12, base], fill=_a(_osc(col, 0.92)))
        x += 46


def _letrero(d, x, base, w, h, pal, txt=None, color=None):
    madera = (152, 106, 66) if not pal["noche"] else (70, 52, 60)
    d.rectangle([x + w * 0.12, base - h - 54, x + w * 0.12 + 12, base], fill=_a(_osc(madera, 0.8)))
    d.rectangle([x + w * 0.8, base - h - 54, x + w * 0.8 + 12, base], fill=_a(_osc(madera, 0.8)))
    d.rounded_rectangle([x, base - h - 50, x + w, base - 20], radius=8, fill=_a(color or madera))
    d.rounded_rectangle([x, base - h - 50, x + w, base - 20], radius=8, outline=_a(_osc(madera, 0.55)), width=4)
    if txt:
        d.text((x + w / 2.0, base - h - 35), str(txt)[:16], font=fuente(30, "black"), fill=(255, 255, 255, 255),
               anchor="mm", stroke_width=4, stroke_fill=(24, 16, 20, 255))


def _arbusto(d, x, base, s, pal, rnd, bloque=False):
    col = pal["arbol"] if not pal["noche"] else (26, 56, 66)
    if bloque:
        b = max(14, int(s * 0.2))
        for ix, iy in ((0, 0), (1, 0), (-1, 0), (0, -1), (1, -1)):
            _bloque(d, x + ix * b, base + iy * b - b, b, b, _osc(col, rnd.uniform(0.9, 1.1)), rnd)
        return
    for _ in range(5):
        ox = rnd.uniform(-0.35, 0.35) * s
        r = rnd.uniform(0.28, 0.42) * s
        d.ellipse([x + ox - r, base - r * 1.5, x + ox + r, base + r * 0.4], fill=_a(_osc(col, rnd.uniform(0.88, 1.1))))
    for _ in range(4):
        fx, fy = x + rnd.uniform(-0.3, 0.3) * s, base - rnd.uniform(0.4, 1.2) * s
        col_f = rnd.choice([(255, 120, 150), (255, 214, 90), (255, 255, 255), pal["flor"]])
        d.ellipse([fx - 7, fy - 7, fx + 7, fy + 7], fill=_a(col_f, 255))
        d.ellipse([fx - 3, fy - 3, fx + 3, fy + 3], fill=_a((255, 220, 90), 255))


_TECHO_NAMES = ("casa",)


def _hacer_lejos(estilo, pal, tipo, rnd):
    im = Image.new("RGBA", (BW, BH), (0, 0, 0, 0))
    d = ImageDraw.Draw(im, "RGBA")
    noche = pal["noche"]

    # --- mar / agua para la isla (se ve entre el horizonte y la arena)
    if tipo in ("isla", "bahia", "bunker"):
        mar = gradiente(BW, 130, _osc(pal["agua"], 0.86), _osc(pal["agua"], 1.06))
        im.paste(mar, (0, HOR - 40))
        d = ImageDraw.Draw(im, "RGBA")
        for _ in range(46):
            wx = rnd.randint(0, BW - 40)
            wy = HOR - 30 + rnd.randint(0, 100)
            ww = rnd.randint(16, 70)
            d.line([(wx, wy), (wx + ww, wy)], fill=(255, 255, 255, rnd.randint(40, 110)), width=2)
        if rnd.random() < 0.8:
            bx = rnd.randint(120, 560)
            by = HOR + 6
            d.polygon([(bx, by), (bx + 120, by), (bx + 100, by + 20), (bx + 18, by + 20)], fill=_a(_osc(pal["agua"], 0.5)))
            d.line([(bx + 58, by), (bx + 58, by - 48)], fill=_a(_osc(pal["agua"], 0.5)), width=4)
            d.polygon([(bx + 62, by - 46), (bx + 104, by - 8), (bx + 62, by - 8)], fill=_a(pal["nube"], 210))

    def base_y():
        return HOR + rnd.randint(8, 26)

    if tipo in ("pueblo", "calle", "casa"):
        x = -30
        while x < BW + 10:
            w = rnd.randint(160, 250) if tipo != "calle" else rnd.randint(150, 230)
            if tipo == "casa":
                w = rnd.randint(190, 260)
            h = rnd.randint(200, 300)
            if estilo in ("roblox_pueblo", "roblox_crush"):
                if rnd.random() < 0.4:
                    h += 90
                _casa_roblox(d, x, base_y(), w, h, pal, rnd, noche)
            elif estilo == "minecraft_pueblo":
                b = rnd.choice([34, 38])
                nx = max(4, int(w / b))
                ny = rnd.randint(5, 7)
                _casa_minecraft(d, x, base_y(), nx * b, ny * b, pal, rnd, noche, b=b)
                w = nx * b
            else:
                _casa_anime(d, x, base_y(), w, h + 30, pal, rnd, noche)
            x += w + rnd.randint(18, 56)

        # arboles entre casas
        for _ in range(4 if tipo != "casa" else 2):
            tx = rnd.randint(30, BW - 30)
            tb = HOR + rnd.randint(18, 44)
            s = rnd.randint(180, 260)
            if estilo in ("roblox_pueblo", "roblox_crush"):
                _arbol_roblox(d, tx, tb, s, pal, rnd)
            elif estilo == "minecraft_pueblo":
                _arbol_minecraft(d, tx, tb, s, pal, rnd)
            else:
                if rnd.random() < 0.4:
                    _sakura(d, tx, tb, s + 30, pal, rnd)
                else:
                    _arbol_roblox(d, tx, tb, s, pal, rnd)

        # faroles
        for k in range(3):
            lx = int(BW * (0.08 + 0.42 * k) + rnd.randint(-30, 30))
            _farol(d, lx, HOR + rnd.randint(46, 70), 210, pal, noche, lado=1 if k % 2 == 0 else -1)

        if tipo == "calle" and estilo == "anime":
            for k in range(2):
                px = 70 + k * 700 + rnd.randint(-20, 20)
                ph = HOR - 40
                d.line([(px, base_y() + 16), (px, base_y() + 16 - ph)], fill=_a((58, 58, 84)), width=10)
                d.line([(px - 50, base_y() + 16 - ph + 24), (px + 50, base_y() + 16 - ph + 24)], fill=_a((58, 58, 84)), width=8)
                for dxl in (-170, 150):
                    d.line([(px - 50, base_y() + 16 - ph + 24), (px + dxl, base_y() + 16 - ph + 64)], fill=_a((58, 58, 84), 190), width=2)
        if tipo == "pueblo" and rnd.random() < 0.8:
            _letrero(d, rnd.randint(120, 300), HOR + rnd.randint(40, 64), 190, 70, pal,
                     rnd.choice(["PUEBLO", "BIENVENIDOS", "PLAZA"]))
        if estilo == "minecraft_pueblo":
            # antorchas extra
            for tx in (120, 420, 720):
                d.rectangle([tx, HOR + 34, tx + 8, HOR + 84], fill=_a((120, 84, 52)))
                d.rectangle([tx - 4, HOR + 20, tx + 12, HOR + 36], fill=_a((255, 196, 60)))
                if noche:
                    d.ellipse([tx - 46, HOR - 22, tx + 54, HOR + 78], fill=_a(pal["ventana"], 26))

    elif tipo == "bosque":
        for capa in range(2):
            n = 10 if capa == 0 else 7
            for i in range(n):
                tx = int((i + 0.5 + rnd.uniform(-0.3, 0.3)) * BW / n)
                tb = HOR + (rnd.randint(30, 60) if capa else rnd.randint(4, 26))
                s = rnd.randint(190, 270) * (1.15 if capa else 0.9)
                if estilo in ("roblox_pueblo", "roblox_crush"):
                    _arbol_roblox(d, tx, tb, s, pal, rnd)
                elif estilo == "minecraft_pueblo":
                    _arbol_minecraft(d, tx, tb, s, pal, rnd)
                elif estilo == "freefire_isla":
                    _palmera(d, tx, tb, s * 1.3, pal, rnd)
                else:
                    if rnd.random() < 0.5:
                        _sakura(d, tx, tb, s * 1.1, pal, rnd)
                    else:
                        _pino(d, tx, tb, s * 1.05, pal, rnd)
        if rnd.random() < 0.7:
            _farol(d, rnd.randint(150, 750), HOR + rnd.randint(50, 70), 200, pal, noche, lado=rnd.choice([-1, 1]))

    elif tipo == "escuela":
        _escuela_anime(d, 96, HOR + 22, BW - 192, 430, pal, rnd, noche)
        _sakura(d, 62, HOR + 54, 250, pal, rnd)
        _sakura(d, BW - 64, HOR + 56, 270, pal, rnd)
        _valla(d, 30, 300, HOR + 66, pal)
        _valla(d, BW - 300, BW - 30, HOR + 66, pal)
        _farol(d, 330, HOR + 68, 190, pal, noche, lado=-1)
        _farol(d, BW - 330, HOR + 68, 190, pal, noche, lado=1)

    elif tipo == "sakura":
        for i, tx in enumerate((86, 250, 650, 820)):
            _sakura(d, tx, HOR + rnd.randint(40, 66), rnd.randint(250, 330), pal, rnd)
        for lx in (450,):
            _farol(d, lx - 150, HOR + 64, 200, pal, noche, lado=1)
        # banca
        bx, by = 520, HOR + 62
        d.rectangle([bx, by - 40, bx + 150, by - 26], fill=_a((150, 104, 70)))
        d.rectangle([bx + 8, by - 40, bx + 18, by], fill=_a((70, 66, 84)))
        d.rectangle([bx + 132, by - 40, bx + 142, by], fill=_a((70, 66, 84)))

    elif tipo == "ciudad":
        x = -20
        while x < BW + 20:
            w = rnd.randint(96, 180)
            h = rnd.randint(300, 600)
            _edificio_anime(d, x, HOR + 12, w, h, pal, rnd, noche)
            x += w + rnd.randint(2, 18)
        for k in range(3):
            _farol(d, 90 + k * 360, HOR + 60, 200, pal, noche, lado=1)

    elif tipo in ("isla", "bahia", "bunker"):
        _palmera(d, 78, HOR + 62, 300, pal, rnd)
        _palmera(d, BW - 80, HOR + 64, 280, pal, rnd)
        if tipo == "bunker" or rnd.random() < 0.6:
            # caseta / bunker
            bx, bw, bh = 330, 240, 170
            by = HOR + 46
            d.rectangle([bx, by - bh, bx + bw, by], fill=_a((128, 128, 132) if not noche else (52, 54, 70)))
            d.rectangle([bx - 10, by - bh - 16, bx + bw + 10, by - bh], fill=_a((96, 98, 106) if not noche else (40, 42, 58)))
            d.rectangle([bx + 90, by - 112, bx + 150, by], fill=_a((60, 58, 66) if not noche else (26, 26, 40)))
            d.rectangle([bx + 26, by - 136, bx + 86, by - 84], fill=_a(pal["ventana"] if noche else (150, 206, 236)))
            d.line([(bx + 30, by - bh - 16), (bx + 30, by - bh - 96)], fill=_a((70, 70, 90)), width=5)
            d.line([(bx + 16, by - bh - 78), (bx + 46, by - bh - 78)], fill=_a((70, 70, 90)), width=4)
            d.ellipse([bx + 24, by - bh - 104, bx + 36, by - bh - 92], fill=(255, 70, 70, 255))
        else:
            _palmera(d, 380, HOR + 50, 230, pal, rnd)
        # cajas
        for (cx, cy, cw) in ((700, HOR + 40, 64), (626, HOR + 48, 52)):
            d.rectangle([cx, cy - cw, cx + cw, cy], fill=_a((166, 120, 70) if not noche else (68, 50, 58)))
            d.rectangle([cx, cy - cw, cx + cw, cy], outline=_a((96, 66, 40)), width=3)
            d.line([(cx, cy - cw), (cx + cw, cy)], fill=_a((96, 66, 40)), width=3)
        _rocas_lado(d, rnd, pal)

    return im


def _rocas_lado(d, rnd, pal):
    for (x0, y0, s) in ((20, HOR + 64, 70), (810, HOR + 60, 80)):
        col = (128, 126, 130) if not pal["noche"] else (50, 52, 72)
        d.ellipse([x0 - s, y0 - s * 0.6, x0 + s, y0 + s * 0.5], fill=_a(col))
        d.ellipse([x0 - s * 0.7, y0 - s * 0.55, x0 + s * 0.4, y0 + s * 0.1], fill=_a(_osc(col, 1.18)))


def _hacer_suelo(estilo, pal, tipo, rnd):
    top = HOR + (44 if tipo in ("isla", "bahia", "bunker") else 0)
    im = Image.new("RGBA", (BW, BH), (0, 0, 0, 0))
    grad = gradiente(BW, BH - top, pal["suelo"][0], pal["suelo"][1]).convert("RGBA")
    im.paste(grad, (0, top))
    d = ImageDraw.Draw(im, "RGBA")
    noche = pal["noche"]
    alto = BH - top

    # --- camino / calle
    camino = pal["camino"]
    if tipo in ("pueblo", "casa", "granja"):
        d.polygon([(BW * 0.42, top), (BW * 0.58, top), (BW * 0.94, BH), (BW * 0.06, BH)],
                  fill=_a(_osc(camino, 0.92 if not noche else 0.7), 235))
        for k in range(7):
            u = k / 7.0
            yy = top + u * alto
            half = (BW * 0.08 + u * BW * 0.38)
            for _ in range(5):
                sx = BW / 2 + rnd.uniform(-half, half)
                rr = 3 + u * 7
                d.ellipse([sx - rr, yy - rr * 0.5, sx + rr, yy + rr * 0.5], fill=_a(_osc(camino, 0.72), 110))
    elif tipo in ("calle", "ciudad", "escuela"):
        d.polygon([(BW * 0.36, top), (BW * 0.64, top), (BW * 1.06, BH), (-BW * 0.06, BH)],
                  fill=_a(_osc(camino, 0.62 if estilo == "anime" else 0.85), 245))
        # banquetas
        d.polygon([(BW * 0.36, top), (BW * 0.31, top), (-BW * 0.2, BH), (-BW * 0.06, BH)],
                  fill=_a(_osc(camino, 1.12), 255))
        d.polygon([(BW * 0.64, top), (BW * 0.69, top), (BW * 1.2, BH), (BW * 1.06, BH)],
                  fill=_a(_osc(camino, 1.12), 255))
        # lineas del centro (perspectiva)
        for k in range(8):
            u0 = (k + 0.15) / 8.0
            u1 = (k + 0.55) / 8.0
            y0, y1 = top + u0 * alto, top + u1 * alto
            hw0, hw1 = 4 + u0 * 12, 4 + u1 * 12
            d.polygon([(BW / 2 - hw0, y0), (BW / 2 + hw0, y0), (BW / 2 + hw1, y1), (BW / 2 - hw1, y1)],
                      fill=_a((255, 224, 120) if tipo == "calle" else (235, 235, 240), 190))
        # losas de banqueta
        for k in range(1, 12):
            yy = top + (k / 12.0) ** 1.6 * alto
            d.line([(0, yy), (BW, yy)], fill=(0, 0, 0, 26), width=2)

    # --- texturas por estilo
    if estilo in ("roblox_pueblo", "roblox_crush"):
        # studs (circulos cuadrados) en perspectiva
        y = top + 18
        fila = 0
        while y < BH + 20:
            u = (y - top) / float(alto)
            w = 44 + u * 74
            off = (fila % 2) * w * 0.5
            x = -w + off
            while x < BW + w:
                d.rounded_rectangle([x - w * 0.2, y - w * 0.08, x + w * 0.2, y + w * 0.08], radius=int(w * 0.08),
                                    fill=(255, 255, 255, 30), outline=(0, 0, 0, 26), width=2)
                x += w
            y += w * 0.52
            fila += 1
        if noche:
            for lx in (BW * 0.25, BW * 0.5, BW * 0.75):
                d.ellipse([lx - 150, top + 60, lx + 150, top + 160], fill=_a(pal["ventana"], 22))

    elif estilo == "minecraft_pueblo":
        # bloques con perspectiva
        y = top
        fila = 0
        b_prev = 0
        while y < BH + 10:
            u = max(0.0, (y - top) / float(alto))
            b = int(34 + u * 68)
            if b == b_prev:
                b += 1
            b_prev = b
            off = (fila % 2) * (b // 2) - b
            x = off
            while x < BW + b:
                cx = x + b / 2.0
                cy = y + b / 2.0
                uu = min(1.0, max(0.0, (cy - top) / float(alto)))
                half = BW * 0.08 + uu * BW * 0.40
                if tipo in ("pueblo", "casa", "granja") and abs(cx - BW / 2) < half:
                    col = _osc(camino, rnd.uniform(0.86, 1.08))
                elif tipo in ("calle", "ciudad", "escuela") and abs(cx - BW / 2) < half * 0.85:
                    col = _osc(camino, rnd.uniform(0.55, 0.66))
                else:
                    col = rnd.choice([pal["cesped"], _osc(pal["cesped"], 0.9), _osc(pal["cesped"], 1.08),
                                      pal["suelo"][0]])
                _bloque(d, x, y, b - 1, b - 1, col, rnd, bevel=True)
                x += b
            y += b
            fila += 1
        if noche:
            for lx in (BW * 0.25, BW * 0.5, BW * 0.75):
                d.ellipse([lx - 130, top + 80, lx + 130, top + 170], fill=_a(pal["ventana"], 24))

    else:
        # pasto con briznas (roblox ya no entra aqui; anime / freefire)
        for _ in range(520):
            u = rnd.random() ** 0.7
            yy = top + u * alto
            xx = rnd.randint(0, BW - 1)
            # no tanto pasto sobre el camino
            hw = BW * 0.08 + u * BW * 0.40
            en_camino = (tipo in ("pueblo", "casa", "granja") and abs(xx - BW / 2) < hw) or \
                        (tipo in ("calle", "ciudad", "escuela") and abs(xx - BW / 2) < hw * 0.78)
            if en_camino:
                if estilo == "anime" and tipo in ("calle", "ciudad", "escuela"):
                    # juntas de las losas
                    pass
                continue
            largo = 6 + u * 15
            col = rnd.choice([(255, 255, 255, 26), (0, 0, 0, 34), _a(_osc(pal["cesped"], 1.28), 110)])
            d.line([(xx, yy), (xx + rnd.randint(-5, 5), yy - largo)], fill=col, width=max(2, int(2 + u * 3)))
        if tipo == "sakura":
            for _ in range(70):
                px, py = rnd.randint(0, BW), rnd.randint(top + 20, BH)
                rr = rnd.randint(3, 7)
                d.ellipse([px - rr, py - rr * 0.6, px + rr, py + rr * 0.6], fill=_a(pal["sakura"], 210))
        if noche and tipo not in ("isla", "bahia"):
            for lx in (BW * 0.12, BW * 0.42, BW * 0.88):
                gr = Image.new("RGBA", (BW, BH), (0, 0, 0, 0))
                gd = ImageDraw.Draw(gr)
                gd.ellipse([lx - 170, top + 90, lx + 170, top + 200], fill=_a(pal["ventana"], 42))
                gr = gr.filter(ImageFilter.GaussianBlur(18))
                im = Image.alpha_composite(im, gr)
                d = ImageDraw.Draw(im, "RGBA")
    return im


def _hacer_frente(estilo, pal, tipo, rnd):
    im = Image.new("RGBA", (BW, BH), (0, 0, 0, 0))
    d = ImageDraw.Draw(im, "RGBA")
    noche = pal["noche"]

    if estilo == "minecraft_pueblo":
        hoja = pal["arbol"] if not noche else (22, 50, 58)
        b = 44
        # esquinas inferiores: bloques de pasto / hojas
        for (x0, y0, dirx) in ((-10, BH - 10, 1), (BW - b * 3 + 10, BH - 10, -1)):
            for iy in range(3):
                for ix in range(3):
                    if rnd.random() < 0.25:
                        continue
                    bx = x0 + ix * b
                    by = y0 - (iy + 1) * b
                    col = rnd.choice([hoja, pal["cesped"], _osc(hoja, 0.86)])
                    _bloque(d, bx, by, b, b, _osc(col, 0.8), rnd)
        # rama de hojas arriba a la izquierda
        for iy in range(2):
            for ix in range(4):
                if rnd.random() < 0.2:
                    continue
                _bloque(d, ix * b - 10, -b + iy * b + 6, b, b, _osc(hoja, 0.82), rnd)
        return im

    if estilo in ("roblox_pueblo", "roblox_crush"):
        col = _osc(pal["arbol"], 0.72 if not noche else 0.9)
        for (cx, cy, sx, sy) in ((40, BH - 10, 190, 150), (BW - 30, BH - 6, 170, 130)):
            for _ in range(4):
                ox, oy = rnd.uniform(-0.3, 0.3) * sx, rnd.uniform(-0.25, 0.15) * sy
                r = rnd.uniform(0.28, 0.4) * sx
                d.rounded_rectangle([cx + ox - r, cy + oy - r * 0.8, cx + ox + r, cy + oy + r * 0.8], radius=int(r * 0.42),
                                    fill=_a(_osc(col, rnd.uniform(0.88, 1.08)), 245))
            for _ in range(3):
                fx, fy = cx + rnd.uniform(-0.35, 0.35) * sx, cy - rnd.uniform(0.2, 0.7) * sy
                d.ellipse([fx - 9, fy - 9, fx + 9, fy + 9], fill=_a(rnd.choice([pal["flor"], (255, 220, 90), (255, 255, 255)]), 240))
        # hojas arriba derecha
        for _ in range(4):
            ox = BW - rnd.randint(10, 170)
            oy = rnd.randint(-10, 70)
            r = rnd.randint(36, 70)
            d.rounded_rectangle([ox - r, oy - r * 0.7, ox + r, oy + r * 0.7], radius=int(r * 0.4), fill=_a(_osc(col, 0.82), 245))
        return im

    # --- anime / freefire: briznas, flores y rama
    verde = _osc(pal["arbol"], 0.7) if not noche else (20, 44, 56)
    for lado in (0, 1):
        n = 26
        for _ in range(n):
            bx = (rnd.uniform(0, 0.26) if lado == 0 else rnd.uniform(0.74, 1.0)) * BW
            by = BH
            alto = rnd.uniform(90, 230)
            incl = rnd.uniform(-40, 40) + (-30 if lado == 0 else 30)
            col = _a(_osc(verde, rnd.uniform(0.8, 1.15)), 240)
            d.polygon([(bx - 7, by), (bx + incl, by - alto), (bx + 7, by)], fill=col)
        for _ in range(5):
            fx = (rnd.uniform(0.02, 0.22) if lado == 0 else rnd.uniform(0.78, 0.98)) * BW
            fy = BH - rnd.uniform(70, 190)
            colf = rnd.choice([pal["flor"], (255, 226, 120), (255, 255, 255)])
            for k in range(5):
                ang = k * 1.2566
                d.ellipse([fx + math.cos(ang) * 11 - 9, fy + math.sin(ang) * 11 - 9, fx + math.cos(ang) * 11 + 9,
                           fy + math.sin(ang) * 11 + 9], fill=_a(colf, 245))
            d.ellipse([fx - 7, fy - 7, fx + 7, fy + 7], fill=(255, 220, 90, 255))
    # rama con hojas/sakura arriba
    if not (estilo == "freefire_isla" and tipo == "isla"):
        if tipo == "sakura" or (estilo == "anime" and rnd.random() < 0.7) or (estilo in ("roblox_pueblo", "roblox_crush")):
            x0, y0 = BW + 20, -10
            pts = [(x0, y0), (x0 - 170, 40), (x0 - 300, 30), (x0 - 420, 80)]
            d.line(pts, fill=_a((54, 38, 46) if not noche else (22, 20, 34), 245), width=16, joint="curve")
            for _ in range(12):
                bx = x0 - rnd.randint(40, 430)
                by = rnd.randint(0, 110)
                r = rnd.randint(26, 54)
                col = rnd.choice([pal["sakura"], _osc(pal["sakura"], 1.12), _osc(pal["sakura"], 0.88)])
                d.ellipse([bx - r, by - r * 0.7, bx + r, by + r * 0.7], fill=_a(col, 240))
    else:
        # palma: fronda arriba derecha
        for k in range(5):
            bx = BW + 10
            d.line([(bx, -10), (bx - rnd.randint(180, 420), rnd.randint(60, 220))], fill=_a((22, 70, 60), 235),
                   width=rnd.randint(14, 26))
    return im


# ==============================================================================
# FONDO COMPLETO (con cache) + VINETA
# ==============================================================================

_CACHE_FONDOS = {}


def crear_fondo(estilo, lugar, semilla=0):
    """Devuelve dict con capas RGBA (cielo, lejos, suelo, frente) y datos del escenario."""
    estilo = estilo if estilo in MAPA_LUGARES else "roblox_pueblo"
    lugar = lugar_valido(estilo, lugar)
    variante, tipo = MAPA_LUGARES[estilo][lugar]
    key = (estilo, lugar, int(semilla) % 3)
    if key in _CACHE_FONDOS:
        return _CACHE_FONDOS[key]
    if len(_CACHE_FONDOS) >= 5:
        _CACHE_FONDOS.clear()
    rnd = random.Random(hash(key) & 0xFFFFFF)
    pal = dict(PALETAS[variante])
    # ajustes por estilo
    if estilo == "freefire_isla":
        pal["cesped"] = _osc(pal["arbol2"], 0.9)
    cielo = _hacer_cielo(estilo, pal, rnd)
    lejos = _hacer_lejos(estilo, pal, tipo, rnd)
    suelo = _hacer_suelo(estilo, pal, tipo, rnd)
    frente = _hacer_frente(estilo, pal, tipo, rnd)
    fondo = {"cielo": cielo, "lejos": lejos, "suelo": suelo, "frente": frente,
             "variante": variante, "tipo": tipo, "pal": pal, "estilo": estilo, "lugar": lugar}
    _CACHE_FONDOS[key] = fondo
    return fondo


@lru_cache(maxsize=8)
def vineta(w, h, fuerza=0.55):
    """Ovla RGBA negra en las esquinas para dar look cinematografico."""
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    nx = (xx / max(1, w - 1) - 0.5) * 2.0
    ny = (yy / max(1, h - 1) - 0.5) * 2.0
    r = np.sqrt(nx * nx + ny * ny) / 1.4142
    a = np.clip((r - 0.52) / 0.48, 0, 1) ** 1.7 * 150.0 * (fuerza / 0.55)
    arr = np.zeros((h, w, 4), np.uint8)
    arr[:, :, 3] = np.clip(a, 0, 255).astype(np.uint8)
    return Image.fromarray(arr, "RGBA")


# ==============================================================================
# PERSONAJES: RECORTE POR CHROMA KEY DESDE LAS IMAGENES DE REFERENCIA
# ==============================================================================

def extraer_personaje(ruta, destino=None, forzar=False):
    """Convierte una imagen de referencia (fondo verde plano) en sprite RGBA limpio.
    Devuelve la ruta del PNG recortado (o None si falla)."""
    from scipy import ndimage
    ruta = Path(ruta)
    if not ruta.exists():
        return None
    destino = Path(destino) if destino else (ruta.parent / "_recortes" / (ruta.stem + "_sprite.png"))
    if destino.exists() and not forzar and destino.stat().st_mtime >= ruta.stat().st_mtime:
        return destino
    try:
        im = Image.open(ruta).convert("RGBA")
    except Exception:
        return None
    # si ya trae transparencia real (esquinas transparentes), solo recortar
    arr0 = np.asarray(im)
    esquinas = np.concatenate([arr0[0:4, 0:4, 3].reshape(-1), arr0[-4:, -4:, 3].reshape(-1),
                               arr0[0:4, -4:, 3].reshape(-1), arr0[-4:, 0:4, 3].reshape(-1)])
    if float(np.median(esquinas)) < 20:
        rgba = im
    else:
        rgb = np.asarray(im.convert("RGB")).astype(np.float32)
        h, w, _ = rgb.shape
        borde = np.concatenate([rgb[0:5].reshape(-1, 3), rgb[-5:].reshape(-1, 3), rgb[:, 0:5].reshape(-1, 3),
                                rgb[:, -5:].reshape(-1, 3)])
        bg = np.median(borde, axis=0)
        dist = np.sqrt(((rgb - bg) ** 2).sum(axis=2))
        # componentes de fondo conectados al borde (para no borrar colores parecidos dentro del personaje)
        parecido = dist < 46.0
        lab, n = ndimage.label(parecido)
        labs_borde = np.unique(np.concatenate([lab[0, :], lab[-1, :], lab[:, 0], lab[:, -1]]))
        labs_borde = labs_borde[labs_borde > 0]
        fondo = np.isin(lab, labs_borde)
        alfa = np.clip((dist - 20.0) / 34.0, 0.0, 1.0)
        alfa[fondo] = 0.0
        # suavizado del borde
        alfa = ndimage.gaussian_filter(alfa, sigma=1.15)
        alfa[fondo & (dist < 60)] *= 0.2
        # quitar contaminacion del color de fondo (despill) en pixeles semitransparentes
        a3 = np.clip(alfa, 0.05, 1.0)[:, :, None]
        corr = (rgb - bg[None, None, :] * (1.0 - a3)) / a3
        # solo corregir donde el pixel esta cerca del fondo
        peso = np.clip((95.0 - dist) / 75.0, 0.0, 1.0)[:, :, None]
        rgb2 = rgb * (1.0 - peso) + np.clip(corr, 0, 255) * peso
        # reducir verde dominante en el borde
        r_, g_, b_ = rgb2[:, :, 0], rgb2[:, :, 1], rgb2[:, :, 2]
        dom = (g_ > np.maximum(r_, b_)) & (dist < 140)
        g2 = np.where(dom, np.maximum(r_, b_) + (g_ - np.maximum(r_, b_)) * 0.25, g_)
        rgb2[:, :, 1] = g2
        out = np.dstack([np.clip(rgb2, 0, 255).astype(np.uint8), np.clip(alfa * 255.0, 0, 255).astype(np.uint8)])
        rgba = Image.fromarray(out, "RGBA")
    # recortar al contenido
    bbox = rgba.getchannel("A").point(lambda v: 255 if v > 24 else 0).getbbox()
    if bbox:
        rgba = rgba.crop(bbox)
    destino.parent.mkdir(parents=True, exist_ok=True)
    rgba.save(destino, "PNG")
    return destino


def sprites_disponibles(carpeta_personajes, forzar=False):
    """Carga los personajes de C:/MACRA/personajes: pgam (PGAMPLEYS.png), macra (MACRA_GAMER.png)
    y cualquier extra (otras imagenes). Devuelve {clave: Image RGBA recortada}."""
    carpeta = Path(carpeta_personajes)
    out = {}
    fijos = (("pgam", "PGAMPLEYS.png"), ("macra", "MACRA_GAMER.png"))
    usados = set()
    for clave, nombre in fijos:
        r = carpeta / nombre
        if not r.exists():
            # buscar por nombre parecido
            cand = [f for f in carpeta.glob("*.png") if clave in f.stem.lower().replace("_", "")]
            r = cand[0] if cand else r
        if r.exists():
            sp = extraer_personaje(r, forzar=forzar)
            if sp and Path(sp).exists():
                try:
                    out[clave] = Image.open(sp).convert("RGBA")
                    usados.add(r.name)
                except Exception:
                    pass
    extras = []
    if carpeta.exists():
        for f in sorted(carpeta.iterdir()):
            if f.is_file() and f.suffix.lower() == ".png" and f.name not in usados and not f.name.startswith("_"):
                sp = extraer_personaje(f, forzar=forzar)
                if sp and Path(sp).exists():
                    try:
                        extras.append((f.stem, Image.open(sp).convert("RGBA")))
                    except Exception:
                        pass
    if extras:
        out["extra"] = extras[0][1]
        out["extra_nombre"] = extras[0][0]
    return out


def redimensionar_sprite(spr, alto):
    """Escala un sprite RGBA a la altura dada conservando proporcion."""
    alto = max(2, int(alto))
    w = max(2, int(spr.width * alto / float(max(1, spr.height))))
    return spr.resize((w, alto), Image.Resampling.LANCZOS)




