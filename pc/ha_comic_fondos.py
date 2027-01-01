# -*- coding: utf-8 -*-
"""
ha_comic_fondos.py - Fondos planos estilo comic 2D (tinta gruesa, colores vivos, garabatos)
propios de MACRA para roblox_pueblo / roblox_crush y fondos pixel-bloque para minecraft_pueblo.
Devuelve el mismo formato de capas que ha_arte.crear_fondo: cielo, lejos, suelo, frente (900x1600).
"""

import math
import random

from PIL import Image, ImageDraw

import ha_comic_base as B
from ha_comic_base import BW, BH, HOR, TINTA_A, grad, trazo_poligono

import ha_arte as A

_CACHE = {}

_PAL = {
    "dia": dict(sky=((64, 176, 255), (150, 224, 255)), astro=(255, 214, 64), astro2=(255, 170, 40),
                nube=(255, 255, 255), suelo=((124, 214, 104), (58, 160, 86)), camino=(250, 214, 140),
                camino2=(226, 176, 96),
                pared=((255, 246, 210), (255, 172, 144), (168, 232, 214), (176, 208, 255), (255, 224, 150)),
                techo=((238, 86, 74), (246, 146, 60), (126, 96, 222), (60, 160, 170)), ventana=(150, 226, 255),
                puerta=(154, 92, 58), tronco=(150, 96, 58), hoja=(60, 184, 104), hoja2=(120, 228, 140),
                flor=(255, 110, 150)),
    "atardecer": dict(sky=((92, 58, 170), (255, 150, 128), (255, 212, 132)), astro=(255, 236, 130),
                      astro2=(255, 160, 90), nube=(255, 196, 190), suelo=((224, 128, 138), (120, 76, 132)),
                      camino=(236, 170, 130), camino2=(196, 126, 110),
                      pared=((255, 216, 184), (238, 156, 168), (188, 172, 244), (160, 196, 250)),
                      techo=((184, 72, 114), (124, 64, 156)), ventana=(255, 232, 140), puerta=(96, 56, 78),
                      tronco=(110, 64, 86), hoja=(232, 126, 160), hoja2=(255, 176, 196), flor=(255, 220, 120)),
    "noche": dict(sky=((22, 24, 78), (64, 48, 136)), astro=(255, 246, 196), astro2=(226, 214, 160),
                  nube=(116, 112, 204), suelo=((52, 92, 96), (26, 46, 74)), camino=(84, 78, 132),
                  camino2=(56, 52, 100),
                  pared=((82, 86, 152), (104, 80, 152), (72, 100, 144), (96, 88, 164)),
                  techo=((50, 44, 104), (84, 50, 116)), ventana=(255, 226, 110), puerta=(44, 38, 74),
                  tronco=(54, 44, 80), hoja=(44, 78, 112), hoja2=(70, 110, 140), flor=(200, 190, 255)),
    "bosque": dict(sky=((84, 176, 220), (196, 238, 220)), astro=(255, 238, 150), astro2=(255, 190, 80),
                   nube=(255, 255, 255), suelo=((86, 168, 86), (42, 116, 72)), camino=(206, 176, 124),
                   camino2=(164, 132, 92),
                   pared=((240, 230, 200), (220, 160, 140), (170, 210, 190), (180, 200, 240)),
                   techo=((170, 80, 70), (110, 130, 90)), ventana=(190, 236, 255), puerta=(120, 80, 54),
                   tronco=(120, 82, 54), hoja=(44, 158, 96), hoja2=(88, 200, 120), flor=(255, 240, 140)),
}


# ==============================================================================
# PIEZAS DE DIBUJO
# ==============================================================================

def _estrella4(d, x, y, r, col):
    pts = []
    for k in range(8):
        ang = k * math.pi / 4.0
        rr = r if k % 2 == 0 else r * 0.36
        pts.append((x + math.cos(ang) * rr, y + math.sin(ang) * rr))
    d.polygon(pts, fill=col)


def _corazon(d, cx, cy, r, fill, contorno=TINTA_A, w=5):
    pts = []
    for k in range(26):
        t = 2 * math.pi * k / 26.0
        x = 16 * (math.sin(t) ** 3)
        y = -(13 * math.cos(t) - 5 * math.cos(2 * t) - 2 * math.cos(3 * t) - math.cos(4 * t))
        pts.append((cx + x * r / 16.0, cy + y * r / 16.0))
    d.polygon(pts, fill=fill)
    if contorno and w:
        d.line(pts + [pts[0]], fill=contorno, width=int(w), joint="curve")


def _nube(d, cx, cy, w, col, tinta=TINTA_A):
    h = w * 0.30
    bolitas = [(-0.28, 0.10, 0.30), (-0.04, -0.10, 0.36), (0.24, 0.06, 0.28)]

    def pinta(g, c):
        for (dx, dy, rr) in bolitas:
            r = w * rr + g
            x = cx + dx * w
            y = cy + dy * w
            d.ellipse([x - r, y - r * 0.78, x + r, y + r * 0.78], fill=c)
        d.rounded_rectangle([cx - w * 0.62 - g, cy + h * 0.10 - g, cx + w * 0.62 + g, cy + h * 0.62 + g],
                            radius=int(h * 0.30 + g), fill=c)
    pinta(9, tinta)
    pinta(0, col)


def _doodles(d, rnd, col, crush=False):
    for (cx, cy, r) in ((64, 830, 40), (838, 770, 36), (58, 962, 26)):
        for k in range(3):
            rr = r * (1 - k * 0.28)
            d.arc([cx - rr, cy - rr, cx + rr, cy + rr], start=rnd.randint(0, 110),
                  end=rnd.randint(210, 330), fill=col, width=5)
    for _ in range(5):
        x = rnd.choice([rnd.uniform(30, 210), rnd.uniform(690, 870)])
        y = rnd.uniform(130, 900)
        _estrella4(d, x, y, rnd.uniform(9, 16), col)
    if crush:
        for _ in range(6):
            _corazon(d, rnd.uniform(50, BW - 50), rnd.uniform(130, 780), rnd.uniform(15, 24),
                     (255, 120, 170, 255), col, 4)


def _colinas(d, pal, tinta):
    for (cx, cy, rx, ry, col) in ((180, HOR + 40, 430, 190, B.osc(pal["hoja"], 1.40)),
                                  (720, HOR + 50, 470, 170, B.osc(pal["hoja"], 1.62))):
        d.ellipse([cx - rx, cy - ry, cx + rx, cy + ry], fill=col, outline=tinta, width=8)


def _casa(d, x, base, w, h, pared, techo, ventana, noche, rnd, tinta=TINTA_A, puerta=(120, 78, 56)):
    d.rounded_rectangle([x, base - h, x + w, base], radius=8, fill=pared)
    d.rectangle([x + w * 0.72, base - h + 6, x + w - 6, base - 6], fill=B.osc(pared, 0.93))
    d.rounded_rectangle([x, base - h, x + w, base], radius=8, outline=tinta, width=8)
    rh = h * rnd.uniform(0.34, 0.44)
    pts = [(x - w * 0.08, base - h + 10), (x + w * 1.08, base - h + 10),
           (x + w * 0.78, base - h - rh), (x + w * 0.22, base - h - rh)]
    trazo_poligono(d, pts, techo, tinta, 8)
    # tejas
    for k in range(1, 4):
        yy = base - h + 10 - rh * k / 4.0
        d.line([x - w * 0.02 + k * w * 0.03, yy, x + w * 1.02 - k * w * 0.03, yy], fill=B.osc(techo, 0.78), width=4)
    # chimenea
    cx = x + w * rnd.uniform(0.60, 0.78)
    d.rectangle([cx, base - h - rh * 0.92, cx + w * 0.11, base - h - rh * 0.26], fill=B.osc(techo, 0.72), outline=tinta, width=7)
    if not noche:
        for k in range(3):
            rr = w * (0.045 + k * 0.02)
            d.ellipse([cx + w * 0.12 + k * 13 - rr, base - h - rh * 1.06 - k * 24 - rr,
                       cx + w * 0.12 + k * 13 + rr, base - h - rh * 1.06 - k * 24 + rr],
                      fill=(255, 255, 255, 160), outline=tinta, width=3)
    # puerta
    dw, dh = w * 0.22, h * 0.42
    dx0 = x + w * rnd.choice([0.14, 0.58])
    d.rounded_rectangle([dx0, base - dh, dx0 + dw, base], radius=int(dw * 0.35), fill=puerta, outline=tinta, width=7)
    d.ellipse([dx0 + dw * 0.72 - 5, base - dh * 0.5 - 5, dx0 + dw * 0.72 + 5, base - dh * 0.5 + 5], fill=(255, 228, 120, 255))
    # ventanas
    vw, vh = w * 0.17, h * 0.22
    for k in range(2):
        vx = x + w * (0.20 + k * 0.40)
        if k == 1 and dx0 > x + w * 0.5:
            continue
        if k == 0 and abs((vx + vw * 0.5) - (dx0 + dw * 0.5)) < dw * 0.75:
            vx = x + w * 0.62
        if vx + vw > x + w * 0.92:
            continue
        vy = base - h * 0.80
        if noche:
            d.ellipse([vx - 12, vy - 12, vx + vw + 12, vy + vh + 12], fill=(255, 226, 120, 66))
        d.rectangle([vx, vy, vx + vw, vy + vh], fill=ventana, outline=tinta, width=7)
        d.line([vx + vw / 2, vy, vx + vw / 2, vy + vh], fill=tinta, width=5)
        d.line([vx, vy + vh / 2, vx + vw, vy + vh / 2], fill=tinta, width=5)


def _arbol(d, x, base, s, tronco, hoja, hoja2, tinta=TINTA_A, sakura=False):
    tw, th = s * 0.20, s * 0.62
    d.rounded_rectangle([x - tw / 2, base - th, x + tw / 2, base], radius=6, fill=tronco, outline=tinta, width=7)
    bolitas = [(-0.30, -0.66, 0.34), (0.30, -0.68, 0.34), (0.0, -0.90, 0.40), (0.0, -0.62, 0.36)]
    for g, col in ((9, tinta), (0, hoja)):
        for dx, dy, rr in bolitas:
            r = s * rr + g
            cx, cy = x + dx * s, base + dy * s
            d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=col)
    for dx, dy, rr in ((-0.18, -0.98, 0.14), (0.22, -0.80, 0.12), (-0.34, -0.70, 0.10)):
        cx, cy = x + dx * s, base + dy * s
        r = s * rr
        d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=hoja2)
    if sakura:
        rnd = random.Random(int(x) + 7)
        for _ in range(8):
            px = x + rnd.uniform(-0.5, 0.5) * s
            py = base + rnd.uniform(-1.05, -0.4) * s
            d.ellipse([px - 8, py - 5, px + 8, py + 5], fill=(255, 190, 214, 255), outline=tinta, width=2)


def _poste(d, x, base, h, col_luz, noche):
    tinta = TINTA_A
    d.line([x, base, x, base - h], fill=tinta, width=13)
    d.line([x, base - h, x + 46, base - h - 18], fill=tinta, width=10)
    cx, cy = x + 50, base - h - 10
    if noche:
        d.ellipse([cx - 80, cy - 44, cx + 80, cy + 110], fill=(255, 232, 140, 46))
    d.ellipse([cx - 20, cy - 20, cx + 20, cy + 20], fill=col_luz, outline=tinta, width=6)
    d.rounded_rectangle([cx - 28, cy - 36, cx + 28, cy - 12], radius=8, fill=B.osc(col_luz, 0.72), outline=tinta, width=6)


def _cerca(d):
    y = HOR + 8
    for x in range(150, 770, 74):
        d.rounded_rectangle([x, y - 58, x + 18, y + 4], radius=4, fill=(255, 246, 214), outline=TINTA_A, width=5)
    d.line([150, y - 42, 762, y - 42], fill=TINTA_A, width=8)
    d.line([150, y - 22, 762, y - 22], fill=TINTA_A, width=6)


def _arbusto(d, x, base, s, pal, tinta=TINTA_A):
    for g, col in ((9, tinta), (0, pal["hoja"])):
        for dx, dy, rr in ((0.0, -0.55, 0.55), (0.45, -0.34, 0.42), (-0.35, -0.30, 0.36), (0.2, -0.78, 0.34)):
            r = s * rr + g
            cx, cy = x + dx * s, base + dy * s
            d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=col)
    cx, cy, r = x + 0.1 * s, base - 0.62 * s, s * 0.12
    d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=pal["hoja2"])


def _escuela(d, x, base, w, h, noche):
    tinta = TINTA_A
    d.rectangle([x, base - h, x + w, base], fill=(255, 244, 214), outline=tinta, width=10)
    d.rectangle([x + 10, base - h + 10, x + 32, base - 10], fill=(240, 224, 184))
    trazo_poligono(d, [(x - 26, base - h + 8), (x + w + 26, base - h + 8),
                       (x + w - 40, base - h - 62), (x + 40, base - h - 62)], (226, 78, 66), tinta, 9)
    cx = x + w * 0.5
    d.rectangle([cx - 78, base - h - 128, cx + 78, base - h - 50], fill=(255, 248, 224), outline=tinta, width=9)
    trazo_poligono(d, [(cx - 96, base - h - 124), (cx + 96, base - h - 124), (cx, base - h - 192)], (226, 78, 66), tinta, 9)
    d.ellipse([cx - 40, base - h - 152, cx + 40, base - h - 78], fill=(255, 255, 255), outline=tinta, width=7)
    d.line([cx, base - h - 115, cx, base - h - 138], fill=tinta, width=6)
    d.line([cx, base - h - 115, cx + 20, base - h - 106], fill=tinta, width=6)
    vy = base - h * 0.80
    vw, vh = w * 0.105, h * 0.24
    for i in range(6):
        if i in (2, 3):
            continue
        vx = x + w * (0.10 + i * 0.135)
        d.rectangle([vx, vy, vx + vw, vy + vh], fill=(150, 222, 255) if not noche else (255, 226, 120),
                    outline=tinta, width=7)
        d.line([vx + vw / 2, vy, vx + vw / 2, vy + vh], fill=tinta, width=4)
        d.line([vx, vy + vh / 2, vx + vw, vy + vh / 2], fill=tinta, width=4)
        d.line([vx + 8, vy + vh - 12, vx + vw * 0.55, vy + 10], fill=(255, 255, 255, 130), width=5)
    dx0 = cx - w * 0.10
    d.rounded_rectangle([dx0, base - h * 0.44, dx0 + w * 0.20, base], radius=14, fill=(150, 96, 60), outline=tinta, width=8)
    d.line([cx, base - h * 0.44, cx, base], fill=tinta, width=6)
    d.ellipse([cx - 24, base - h * 0.22, cx - 12, base - h * 0.22 + 12], fill=(255, 228, 120, 255))
    d.ellipse([cx + 12, base - h * 0.22, cx + 24, base - h * 0.22 + 12], fill=(255, 228, 120, 255))
    ly = base - h * 0.56
    d.rounded_rectangle([cx - 132, ly - 36, cx + 132, ly + 36], radius=12, fill=(52, 72, 160), outline=tinta, width=7)
    d.text((cx, ly - 2), "ESCUELA", font=B.fuente(48, "titulo"), fill=(255, 255, 255),
           stroke_width=6, stroke_fill=tinta, anchor="mm")


# ==============================================================================
# FONDO ROBLOX / CRUSH (COMIC 2D)
# ==============================================================================

def _fondo_rb(variante, tipo, rnd, crush=False):
    pal = _PAL.get(variante, _PAL["dia"])
    noche = variante == "noche"
    tinta = TINTA_A
    # ---------- CIELO ----------
    sk = pal["sky"]
    cielo = grad(BW, BH, sk[0], sk[1], sk[2] if len(sk) > 2 else None)
    d = ImageDraw.Draw(cielo, "RGBA")
    if noche:
        r2 = random.Random(11)
        for _ in range(96):
            x, y = r2.uniform(0, BW), r2.uniform(0, HOR * 0.9)
            rr = r2.choice([2.0, 2.5, 3.0, 4.0])
            d.ellipse([x - rr, y - rr, x + rr, y + rr], fill=(255, 255, 255, r2.randint(120, 240)))
        for _ in range(9):
            _estrella4(d, r2.uniform(40, BW - 40), r2.uniform(40, HOR * 0.7),
                       r2.uniform(14, 26), (255, 250, 210, 235))
    ax, ay = rnd.uniform(150, BW - 230), rnd.uniform(190, 300)
    ar = rnd.uniform(78, 98)
    if noche:
        for k, rr in enumerate((ar + 26, ar + 12)):
            d.ellipse([ax - rr, ay - rr, ax + rr, ay + rr], fill=pal["astro"] + (int(26 + k * 22),))
        d.ellipse([ax - ar, ay - ar, ax + ar, ay + ar], fill=pal["astro"], outline=tinta, width=9)
        for dx, dy, rr in ((-0.32, -0.22, 0.20), (0.26, 0.12, 0.26), (-0.10, 0.38, 0.15)):
            cx, cy, r = ax + dx * ar, ay + dy * ar, ar * rr
            d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=pal["astro2"])
    else:
        for k in range(12):
            ang = k * math.pi / 6.0 + 0.26
            x1, y1 = ax + math.cos(ang) * (ar + 16), ay + math.sin(ang) * (ar + 16)
            x2, y2 = ax + math.cos(ang) * (ar + 46), ay + math.sin(ang) * (ar + 46)
            d.line([x1, y1, x2, y2], fill=pal["astro2"] + (255,), width=10)
        d.ellipse([ax - ar, ay - ar, ax + ar, ay + ar], fill=pal["astro"], outline=tinta, width=9)
        _estrella4(d, ax - 26, ay - 20, ar * 0.40, (255, 255, 255, 120))
    n = 3 if tipo in ("escuela", "sakura") else 4
    for k in range(n):
        cx = (k + 0.5) / n * BW + rnd.uniform(-40, 40)
        cy = rnd.uniform(320, 560) if tipo in ("escuela", "sakura") else rnd.uniform(340, 700)
        _nube(d, cx, cy, rnd.uniform(170, 250), pal["nube"] + (255,), tinta)
    _doodles(d, rnd, tinta, crush)

    # ---------- LEJOS ----------
    lejos = Image.new("RGBA", (BW, BH), (0, 0, 0, 0))
    dl = ImageDraw.Draw(lejos, "RGBA")
    _colinas(dl, pal, tinta)
    hb = HOR + 26
    if tipo == "escuela":
        _escuela(dl, 130, hb, 640, 430, noche)
        _arbol(dl, 70, hb + 4, 240, pal["tronco"], (255, 158, 200), (255, 206, 224), tinta, sakura=True)
        _arbol(dl, 830, hb + 4, 250, pal["tronco"], (255, 158, 200), (255, 206, 224), tinta, sakura=True)
        _cerca(dl)
    elif tipo == "sakura":
        for x, s in ((100, 300), (450, 250), (800, 320)):
            _arbol(dl, x, hb + 4, s, pal["tronco"], (255, 158, 200), (255, 206, 224), tinta, sakura=True)
        _cerca(dl)
    elif tipo == "bosque":
        for x, s in ((70, 330), (240, 280), (430, 360), (640, 300), (830, 340)):
            _arbol(dl, x, hb + 4, s, pal["tronco"], pal["hoja"], pal["hoja2"], tinta)
    elif tipo == "calle":
        for (x, w, h) in ((20, 150, 330), (185, 120, 260), (620, 130, 300), (760, 140, 360)):
            _casa(dl, x, hb, w, h, rnd.choice(pal["pared"]), rnd.choice(pal["techo"]),
                  pal["ventana"], noche, rnd, tinta, pal["puerta"])
        for x in (350, 560):
            _poste(dl, x, hb, 190, pal["ventana"], noche)
    elif tipo == "casa":
        _arbol(dl, 90, hb + 4, 280, pal["tronco"], pal["hoja"], pal["hoja2"], tinta)
        _casa(dl, 250, hb + 2, 420, 360, rnd.choice(pal["pared"]), rnd.choice(pal["techo"]),
              pal["ventana"], noche, rnd, tinta, pal["puerta"])
    else:
        for k, x in enumerate((30, 230, 430, 640)):
            w = rnd.uniform(150, 200)
            h = rnd.uniform(240, 380)
            _casa(dl, x, hb, w, h, pal["pared"][k % len(pal["pared"])], pal["techo"][k % len(pal["techo"])],
                  pal["ventana"], noche, rnd, tinta, pal["puerta"])
            if k % 2 == 0:
                _arbol(dl, x + w + 44, hb, rnd.uniform(170, 220), pal["tronco"], pal["hoja"], pal["hoja2"], tinta)

    # ---------- SUELO ----------
    suelo = Image.new("RGBA", (BW, BH), (0, 0, 0, 0))
    ds = ImageDraw.Draw(suelo, "RGBA")
    s1, s2 = pal["suelo"]
    ds.rectangle([0, HOR, BW, BH], fill=s1)
    ds.rectangle([0, HOR + 200, BW, BH], fill=s2)
    r2 = random.Random(5)
    for _ in range(26):
        x, y = r2.uniform(-30, BW), r2.uniform(HOR + 30, BH - 30)
        w = r2.uniform(70, 190)
        ds.ellipse([x, y, x + w, y + w * 0.22], fill=B.osc(s2, 0.94) + (140,))
    ds.line([0, HOR, BW, HOR], fill=tinta, width=10)
    pts = [(BW * 0.5 - 90, HOR), (BW * 0.5 + 90, HOR), (BW * 0.5 + 410, BH), (BW * 0.5 - 410, BH)]
    trazo_poligono(ds, pts, pal["camino"], tinta, 9)
    for k in range(6):
        u = (k + 0.4) / 6.0
        yy = HOR + (BH - HOR) * (u ** 1.4)
        ww = 60 + 190 * (u ** 1.3)
        hh = 8 + 16 * u
        ds.rounded_rectangle([BW / 2 - ww / 2, yy, BW / 2 + ww / 2, yy + hh], radius=int(hh / 2), fill=pal["camino2"])
    for _ in range(22):
        side = r2.choice([0, 1])
        x = r2.uniform(30, BW * 0.30) if side == 0 else r2.uniform(BW * 0.70, BW - 30)
        y = r2.uniform(HOR + 70, BH - 40)
        if r2.random() < 0.45:
            c = pal["flor"]
            ds.ellipse([x - 10, y - 10, x + 10, y + 10], fill=c, outline=tinta, width=4)
            ds.ellipse([x - 3, y - 3, x + 3, y + 3], fill=(255, 240, 150))
        else:
            ds.line([x, y, x - 12, y - 26], fill=tinta, width=6)
            ds.line([x, y, x + 6, y - 30], fill=tinta, width=6)
            ds.line([x, y, x + 20, y - 20], fill=tinta, width=6)

    # ---------- FRENTE ----------
    frente = Image.new("RGBA", (BW, BH), (0, 0, 0, 0))
    df = ImageDraw.Draw(frente, "RGBA")
    _arbusto(df, -20, BH + 10, 175, pal, tinta)
    _arbusto(df, BW + 20, BH + 10, 155, pal, tinta)
    if crush:
        for (hx, hy, hr) in ((92, 300, 22), (806, 230, 18), (76, 690, 16)):
            _corazon(df, hx, hy, hr, (255, 120, 170, 255), tinta, 4)
    return {"cielo": cielo, "lejos": lejos, "suelo": suelo, "frente": frente}


# ==============================================================================
# FONDO MINECRAFT (BLOQUES PIXEL CON CONTORNO)
# ==============================================================================

def _tint(col, mul):
    return tuple(max(0, min(255, int(col[i] * mul[i]))) for i in range(3))


_MC_VAR = {
    "dia": dict(sky=((96, 170, 255), (176, 226, 255)), mul=(1.0, 1.0, 1.0), noche=False,
                astro=((255, 226, 96), (255, 176, 60)), nube=(255, 255, 255)),
    "atardecer": dict(sky=((84, 62, 150), (255, 170, 120), (255, 208, 130)), mul=(1.0, 0.82, 0.74), noche=False,
                      astro=((255, 232, 130), (255, 150, 80)), nube=(255, 196, 180)),
    "noche": dict(sky=((18, 22, 64), (54, 48, 118)), mul=(0.42, 0.46, 0.74), noche=True,
                  astro=((240, 240, 210), (196, 198, 176)), nube=(96, 100, 170)),
    "bosque": dict(sky=((70, 150, 200), (170, 226, 206)), mul=(0.92, 1.0, 0.92), noche=False,
                   astro=((255, 240, 160), (255, 196, 90)), nube=(240, 255, 246)),
}

_MC_COL = dict(pasto=(98, 178, 82), pasto2=(66, 136, 62), tierra=(150, 104, 70), tierra2=(112, 76, 52),
               camino=(198, 162, 110), camino2=(160, 126, 84), tronco=(128, 92, 58), hoja=(64, 160, 74),
               hoja2=(46, 128, 60), pared=(214, 190, 132), pared2=(172, 142, 98), piedra=(168, 168, 176),
               techo=(128, 92, 58), ventana=(190, 236, 255), puerta=(108, 72, 46), flor=(255, 110, 150),
               amarillo=(255, 226, 96), corazon=(240, 80, 110))


def _mc_bloque(d, x, y, s, col, tinta, borde=5, alto=True):
    d.rectangle([x, y, x + s, y + s], fill=col)
    if alto:
        d.rectangle([x + s * 0.70, y + borde * 2, x + s - borde, y + s - borde], fill=B.osc(col, 0.86))
        d.rectangle([x + borde, y + borde, x + s * 0.32, y + borde * 3], fill=B.osc(col, 1.16))
    d.rectangle([x, y, x + s, y + s], outline=tinta, width=borde)


def _mc_nube(d, x, y, s, col, tinta):
    forma = [(0, 2, 5), (1, 1, 4), (2, 0, 3), (3, 1, 2)]
    for g, c in ((5, tinta), (0, col)):
        for (fila, ini, n) in forma:
            for k in range(n):
                bx = x + (ini + k) * s - g
                by = y + fila * s - g
                d.rectangle([bx, by, bx + s + g * 2, by + s + g * 2], fill=c)
    for (fila, ini, n) in forma:
        for k in range(n):
            bx = x + (ini + k) * s
            by = y + fila * s
            d.rectangle([bx, by, bx + s, by + s], fill=col)
            if (k + fila) % 3 == 0:
                d.rectangle([bx + 4, by + s - 10, bx + s - 4, by + s - 4], fill=B.osc(col, 0.90))


def _mc_arbol(d, x, base, s, pal, tinta):
    # tronco 2x3 bloques, copa 5x4 con escalones
    for fila in range(3):
        for k in range(2):
            _mc_bloque(d, x + k * s, base - (fila + 1) * s, s, pal["tronco"], tinta, max(4, s // 14), alto=False)
            d.rectangle([x + k * s + s * 0.3, base - (fila + 1) * s + 6, x + k * s + s * 0.45,
                         base - fila * s - 6], fill=B.osc(pal["tronco"], 0.82))
    copa = [(3, 1), (4, 0), (5, 0), (5, 1)]
    top = base - 3 * s
    for fila, ini in copa:
        n = 5 if fila >= 2 else 3
        for k in range(n):
            col = pal["hoja"] if (k + fila) % 3 else pal["hoja2"]
            _mc_bloque(d, x - 1.5 * s + (ini + k) * s, top - (4 - fila + 1) * s, s, col, tinta, max(4, s // 14), alto=False)


def _mc_casa(d, x, base, s, pal, tinta, noche):
    # cuerpo 4x3 bloques madera, techo escalonado, puerta y ventana
    for fila in range(3):
        for k in range(4):
            col = pal["pared"] if (fila + k) % 2 == 0 else pal["pared2"]
            _mc_bloque(d, x + k * s, base - (fila + 1) * s, s, col, tinta, max(5, s // 12), alto=False)
            d.line([x + k * s + 4, base - (fila + 1) * s + s / 2, x + (k + 1) * s - 4, base - (fila + 1) * s + s / 2],
                   fill=B.osc(col, 0.84), width=3)
    for k in range(5):
        col = pal["techo"] if k % 2 == 0 else B.osc(pal["techo"], 0.86)
        _mc_bloque(d, x + (k - 0.5) * s, base - 4 * s, s, col, tinta, max(5, s // 12), alto=False)
    for k in range(3):
        _mc_bloque(d, x + (k + 0.5) * s, base - 5 * s, s, pal["techo"], tinta, max(5, s // 12), alto=False)
    # puerta 1x2
    for fila in range(2):
        _mc_bloque(d, x + s, base - (fila + 1) * s, s, pal["puerta"], tinta, max(4, s // 14), alto=False)
    d.rectangle([x + s + s * 0.70, base - s * 0.9, x + s + s * 0.84, base - s * 0.74], fill=pal["amarillo"])
    # ventana 1x1
    vx, vy = x + 2 * s, base - 2.4 * s
    _mc_bloque(d, vx, vy, s * 0.8, pal["ventana"] if not noche else pal["amarillo"], tinta, max(4, s // 14), alto=False)
    d.line([vx + s * 0.4, vy, vx + s * 0.4, vy + s * 0.8], fill=tinta, width=4)
    d.line([vx, vy + s * 0.4, vx + s * 0.8, vy + s * 0.4], fill=tinta, width=4)
    if noche:
        d.rectangle([vx - 14, vy - 14, vx + s * 0.8 + 14, vy + s * 0.8 + 14], outline=(255, 226, 120, 70), width=10)


def _fondo_mc(variante, tipo, rnd):
    v = _MC_VAR.get(variante, _MC_VAR["dia"])
    mul = v["mul"]
    noche = v["noche"]
    tinta = TINTA_A
    pal = {k: _tint(c, mul) for k, c in _MC_COL.items()}

    # ---------- CIELO (bandas planas pixel) ----------
    sk = v["sky"]
    cielo = grad(BW, BH, sk[0], sk[1], sk[2] if len(sk) > 2 else None)
    d = ImageDraw.Draw(cielo, "RGBA")
    # bandas horizontales para look pixel (solo cambio sutil de tono)
    for k in range(0, BH, 110):
        if k // 110 % 2 == 0:
            d.rectangle([0, k, BW, k + 110], fill=(255, 255, 255, 8))
    r2 = random.Random(21)
    if noche:
        for _ in range(70):
            x = r2.randrange(0, BW, 14)
            y = r2.randrange(0, int(HOR * 0.85), 14)
            ss = r2.choice([4, 6, 8])
            d.rectangle([x, y, x + ss, y + ss], fill=(255, 255, 255, r2.randint(130, 235)))
    # sol / luna cuadrado pixel
    ax = rnd.randrange(150, BW - 260, 20)
    ay = rnd.randrange(110, 180, 20)
    a1, a2 = v["astro"]
    s = 150 if not noche else 130
    d.rectangle([ax - 16, ay - 16, ax + s + 16, ay + s + 16], fill=a2)
    d.rectangle([ax, ay, ax + s, ay + s], fill=a1)
    d.rectangle([ax + s * 0.55, ay + 14, ax + s - 14, ay + s * 0.45], fill=B.osc(a1, 0.92))
    d.rectangle([ax + 18, ay + s * 0.55, ax + s * 0.4, ay + s - 14], fill=B.osc(a1, 0.92))
    if not noche:
        for (rx, ry, rw, rh) in ((ax + 20, ay + 18, 44, 18), (ax + 44, ay + 46, 26, 14)):
            d.rectangle([rx, ry, rx + rw, ry + rh], fill=(255, 255, 255, 140))
    # nubes pixel
    for k in range(3):
        cx = rnd.randrange(30, BW - 280, 10)
        cy = rnd.randrange(340, 600, 10)
        _mc_nube(d, cx, cy, 36, v["nube"] + (255,), tinta)
    for _ in range(7):
        x = r2.choice([r2.uniform(30, 200), r2.uniform(690, 860)])
        y = r2.uniform(130, 900)
        d.rectangle([x - 10, y - 3, x + 10, y + 3], fill=tinta)
        d.rectangle([x - 3, y - 10, x + 3, y + 10], fill=tinta)

    # ---------- LEJOS ----------
    lejos = Image.new("RGBA", (BW, BH), (0, 0, 0, 0))
    dl = ImageDraw.Draw(lejos, "RGBA")
    # cerro escalonado
    s = 110
    for k in range(9):
        alturas = [1, 2, 3, 4, 5, 4, 3, 2, 1]
        nb = alturas[k]
        for f in range(nb):
            col = pal["pasto"] if f == nb - 1 else pal["tierra"]
            _mc_bloque(dl, k * s + 20, HOR - (f + 1) * s + 40, s, col, tinta, 5, alto=False)
    hb = HOR + 30
    if tipo in ("granja", "plaza", "calle", "pueblo"):
        if tipo in ("pueblo", "calle"):
            _mc_casa(dl, 140, hb, 66, pal, tinta, noche)
            _mc_casa(dl, 590, hb, 62, pal, tinta, noche)
            _mc_arbol(dl, 46, hb, 34, pal, tinta)
        elif tipo == "plaza":
            _mc_casa(dl, 250, hb, 84, pal, tinta, noche)
            _mc_arbol(dl, 70, hb, 46, pal, tinta)
            _mc_arbol(dl, 760, hb, 42, pal, tinta)
        else:
            _mc_casa(dl, 160, hb, 70, pal, tinta, noche)
            _mc_arbol(dl, 500, hb, 42, pal, tinta)
            _mc_arbol(dl, 690, hb, 38, pal, tinta)
        if tipo == "granja":
            for k in range(8):
                xk = 560 + (k % 4) * 48
                yk = HOR + 40 + (k // 4) * 56
                dl.rectangle([xk, yk, xk + 30, yk + 30], fill=pal["hoja"], outline=tinta, width=4)
                dl.rectangle([xk + 10, yk + 5, xk + 18, yk + 25], fill=B.osc(pal["amarillo"], 0.95))
    elif tipo == "bosque":
        for (x, sb) in ((70, 50), (250, 46), (430, 54), (610, 48), (790, 52)):
            _mc_arbol(dl, x, hb, sb, pal, tinta)
    elif tipo == "casa":
        _mc_arbol(dl, 80, hb, 50, pal, tinta)
        _mc_casa(dl, 250, hb, 112, pal, tinta, noche)
    else:
        _mc_arbol(dl, 100, hb, 46, pal, tinta)
        _mc_casa(dl, 560, hb, 90, pal, tinta, noche)

    # ---------- SUELO (rejilla de bloques) ----------
    suelo = Image.new("RGBA", (BW, BH), (0, 0, 0, 0))
    ds = ImageDraw.Draw(suelo, "RGBA")
    bs = 150
    filas = int(math.ceil((BH - HOR) / float(bs))) + 1
    cols = int(math.ceil(BW / float(bs))) + 1
    for fr in range(filas):
        y = HOR + fr * bs
        for cc in range(cols):
            x = cc * bs - (bs // 2 if fr % 2 else 0)
            centro = abs((x + bs / 2.0) - BW / 2.0) < (120 + fr * 14)
            if centro:
                col = pal["camino"] if (fr + cc) % 2 == 0 else pal["camino2"]
            else:
                col = pal["pasto"] if (fr + cc) % 2 == 0 else pal["pasto2"]
            ds.rectangle([x, y, x + bs, y + bs], fill=col, outline=tinta, width=6)
            if not centro:
                ds.rectangle([x + 6, y + 6, x + bs - 6, y + 30], fill=pal["pasto"])
            else:
                ds.ellipse([x + 30, y + 44, x + 52, y + 56], fill=B.osc(col, 0.86))
                ds.ellipse([x + 92, y + 96, x + 108, y + 106], fill=B.osc(col, 0.86))
    # flores pixel
    r2 = random.Random(9)
    for _ in range(12):
        side = r2.choice([0, 1])
        x = r2.uniform(30, BW * 0.26) if side == 0 else r2.uniform(BW * 0.74, BW - 40)
        y = r2.uniform(HOR + 90, BH - 60)
        x, y = int(x // 8 * 8), int(y // 8 * 8)
        col = r2.choice([pal["flor"], pal["amarillo"], (255, 255, 255)])
        for (dx, dy) in ((-8, 0), (8, 0), (0, -8), (0, 8)):
            ds.rectangle([x + dx - 5, y + dy - 5, x + dx + 5, y + dy + 5], fill=col, outline=tinta, width=2)
        ds.rectangle([x - 5, y - 5, x + 5, y + 5], fill=(255, 236, 140))

    # ---------- FRENTE (bloques esquinados) ----------
    frente = Image.new("RGBA", (BW, BH), (0, 0, 0, 0))
    df = ImageDraw.Draw(frente, "RGBA")
    for (bx, by, bl) in ((30, BH - 130, 180), (BW - 150, BH - 110, 150)):
        _mc_bloque(df, bx, by, bl, pal["pasto2"], tinta, 8, alto=False)
        df.rectangle([bx + 8, by + 8, bx + bl - 8, by + bl * 0.28], fill=pal["pasto"])
        for k in range(6):
            r3 = random.Random(bx + k)
            px = bx + r3.uniform(16, bl * 0.72)
            py = by + r3.uniform(bl * 0.36, bl - 24)
            df.rectangle([px, py, px + 26, py + 16], fill=pal["tierra2"])
    if noche:
        for _ in range(5):
            x, y = r2.uniform(40, BW - 40), r2.uniform(HOR + 60, BH - 120)
            df.rectangle([x - 6, y - 6, x + 6, y + 6], fill=(255, 236, 150, 180))
    return {"cielo": cielo, "lejos": lejos, "suelo": suelo, "frente": frente}


# ==============================================================================
# API
# ==============================================================================

def crear_fondo_comic(estilo, lugar, semilla=0):
    """Devuelve dict de capas (cielo, lejos, suelo, frente) estilo comic para el estilo/lugar."""
    estilo_n = estilo if estilo in A.MAPA_LUGARES else "roblox_pueblo"
    lugar_n = A.lugar_valido(estilo_n, lugar)
    variante, tipo = A.MAPA_LUGARES[estilo_n][lugar_n]
    key = (estilo_n, lugar_n, int(semilla) % 2)
    if key in _CACHE:
        return _CACHE[key]
    rnd = random.Random((hash(key) & 0xFFFFFF) + 77)
    if estilo_n == "minecraft_pueblo":
        capas = _fondo_mc(variante, tipo, rnd)
    else:
        capas = _fondo_rb(variante, tipo, rnd, crush=(estilo_n == "roblox_crush"))
    fondo = dict(capas)
    fondo.update({"variante": variante, "tipo": tipo, "pal": {"noche": variante == "noche"},
                  "estilo": estilo_n, "lugar": lugar_n})
    if len(_CACHE) >= 4:
        _CACHE.clear()
    _CACHE[key] = fondo
    return fondo
