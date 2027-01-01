# -*- coding: utf-8 -*-
"""
ha_comic_pj.py - Personajes comic 2D propios de MACRA (cuerpo articulado, ojos grandes,
boca que se mueve al hablar, expresiones y accesorios por personaje).
Estilo Roblox/crush: caricatura plana con contorno de tinta. Estilo Minecraft: pixel/cubo.
"""

import math

from PIL import Image, ImageDraw

import ha_comic_base as B
from ha_comic_base import TINTA_A

S = 2                      # super-muestreo para contornos suaves
CAN_W, CAN_H = 640, 720
ORIGEN = (320, 708)        # pies
ALTO = 560.0               # alto canonico visible aprox

# geometria (canonico)
LEG_SZ, LEG_PIV = (78, 178), (39, 18)
LEG_IZQ, LEG_DER = (278, 544), (362, 544)
TOR_SZ, TOR_PIV = (236, 220), (118, 206)
TOR_DST = (320, 552)
HOM_IZQ, HOM_DER = (26, 46), (210, 46)     # locales al torso
ARM_SZ, ARM_PIV = (74, 202), (37, 20)
CAB_SZ, CAB_PIV = (262, 244), (131, 236)
CUELLO = (320, 376)                          # destino de la base de la cabeza

_PJ = {
    "pgam": dict(piel=(250, 198, 140), pelo=(112, 68, 38), ropa=(255, 138, 42), ropa2=(208, 92, 24),
                 pantalon=(60, 54, 78), zapato=(250, 250, 250), zapato2=(240, 120, 40), emblema=(255, 214, 64), acc="corona"),
    "macra": dict(piel=(244, 190, 132), pelo=(74, 52, 44), ropa=(126, 82, 216), ropa2=(90, 56, 170),
                  pantalon=(92, 88, 118), zapato=(160, 122, 240), zapato2=(255, 255, 255), emblema=(255, 214, 64), acc="gorro"),
    "crush": dict(piel=(252, 210, 166), pelo=(76, 46, 110), ropa=(86, 216, 184), ropa2=(54, 172, 148),
                  pantalon=(244, 244, 252), zapato=(164, 126, 240), zapato2=(255, 150, 190), emblema=(255, 110, 160),
                  acc="lazo", blush=True),
    "rosita": dict(piel=(246, 208, 172), pelo=(208, 208, 224), ropa=(156, 100, 196), ropa2=(118, 72, 160),
                   pantalon=(96, 84, 128), zapato=(70, 60, 90), zapato2=(240, 240, 240), emblema=(255, 214, 120),
                   acc="mono", falda=True, lentes=True),
    "tito": dict(piel=(252, 204, 150), pelo=(90, 60, 40), ropa=(72, 180, 96), ropa2=(48, 140, 72),
                 pantalon=(70, 70, 110), zapato=(240, 240, 250), zapato2=(220, 60, 60), emblema=(255, 214, 64),
                 acc="gorra_roja"),
    "beto": dict(piel=(242, 192, 140), pelo=(80, 58, 44), ropa=(86, 170, 240), ropa2=(54, 130, 200),
                 pantalon=(60, 74, 120), zapato=(80, 74, 70), zapato2=(250, 250, 250), emblema=(255, 255, 255),
                 acc="gorra_azul", bolsa=True),
    "pancho": dict(piel=(246, 196, 144), pelo=(96, 66, 44), ropa=(90, 146, 224), ropa2=(64, 112, 190),
                   pantalon=(70, 70, 96), zapato=(60, 54, 70), zapato2=(240, 240, 240), emblema=(255, 214, 64),
                   acc="chef", bigote=True, delantal=True),
    "bruno": dict(piel=(238, 190, 144), pelo=(110, 78, 50), ropa=(84, 156, 84), ropa2=(56, 112, 62),
                  pantalon=(110, 82, 56), zapato=(96, 70, 48), zapato2=(150, 110, 70), emblema=(230, 196, 110),
                  acc="calvo", falda=True),
    "herrera": dict(piel=(246, 200, 152), pelo=(120, 76, 44), ropa=(206, 66, 86), ropa2=(156, 44, 64),
                    pantalon=(90, 70, 100), zapato=(70, 50, 70), zapato2=(240, 220, 200), emblema=(255, 214, 120),
                    acc="rizos", falda=True, lentes=True, blush=True),
    "tuk": dict(piel=(156, 158, 170), pelo=(120, 122, 138), ropa=(120, 122, 140), ropa2=(86, 88, 106),
                pantalon=(96, 98, 116), zapato=(70, 72, 88), zapato2=(150, 152, 168), emblema=(255, 214, 64),
                acc="golem", piedra=True),
    "mateo": dict(piel=(244, 194, 142), pelo=(96, 62, 40), ropa=(64, 110, 220), ropa2=(40, 80, 170),
                  manga=(245, 245, 250), pantalon=(70, 76, 110), zapato=(250, 250, 250), zapato2=(60, 110, 220),
                  emblema=(255, 255, 255), acc="varsity"),
    "valeria": dict(piel=(252, 208, 164), pelo=(255, 132, 188), ropa=(255, 214, 86), ropa2=(236, 176, 50),
                    pantalon=(250, 250, 255), zapato=(255, 255, 255), zapato2=(255, 132, 188), emblema=(255, 120, 170),
                    acc="coleta", falda=True, blush=True),
    "profe": dict(piel=(240, 194, 146), pelo=(172, 172, 184), ropa=(142, 96, 64), ropa2=(104, 68, 46),
                  pantalon=(80, 72, 90), zapato=(60, 50, 50), zapato2=(220, 220, 220), emblema=(255, 214, 64),
                  acc="profe", lentes=True, bigote=True, corbata=(214, 60, 60)),
    "extra": dict(piel=(244, 198, 148), pelo=(70, 56, 48), ropa=(86, 190, 140), ropa2=(58, 150, 104),
                  pantalon=(70, 70, 96), zapato=(240, 240, 245), zapato2=(86, 190, 140), emblema=(255, 214, 64),
                  acc="normal"),
}

_MC_ROPA = {
    "pgam": ((255, 138, 42), (208, 92, 24)), "macra": ((126, 82, 216), (90, 56, 170)),
    "crush": ((86, 216, 184), (54, 172, 148)), "rosita": ((156, 100, 196), (118, 72, 160)),
    "tito": ((72, 180, 96), (48, 140, 72)), "beto": ((86, 170, 240), (54, 130, 200)),
    "pancho": ((236, 236, 244), (190, 190, 204)), "bruno": ((84, 156, 84), (56, 112, 62)),
    "herrera": ((206, 66, 86), (156, 44, 64)), "tuk": ((150, 152, 168), (106, 108, 126)),
    "mateo": ((64, 110, 220), (40, 80, 170)), "valeria": ((255, 214, 86), (236, 176, 50)),
    "profe": ((142, 96, 64), (104, 68, 46)), "extra": ((86, 190, 140), (58, 150, 104)),
}

_CACHE_M = {}
_CACHE_CAB = {}


def _spec(clave):
    return _PJ.get(str(clave or "").lower(), _PJ["extra"])


def _ink_outline(im, w=4):
    """Contorno de tinta alrededor de una parte RGBA (silueta)."""
    from PIL import ImageFilter
    alfa = im.getchannel("A").point(lambda v: 255 if v > 40 else 0)
    crece = alfa.filter(ImageFilter.MaxFilter(w * 2 + 1))
    out = Image.new("RGBA", im.size, (0, 0, 0, 0))
    tinta = Image.new("RGBA", im.size, TINTA_A)
    out.paste(tinta, (0, 0), crece)
    out.alpha_composite(im)
    return out


# ==============================================================================
# PARTES FIJAS (torso, brazo, pierna): se dibujan una vez por personaje
# ==============================================================================

def _nuevo(sz):
    return Image.new("RGBA", (sz[0] * S, sz[1] * S), (0, 0, 0, 0))


def _bajar(im, sz):
    return im.resize(sz, Image.Resampling.LANCZOS)


def _torso(clave, mc=False):
    sp = _spec(clave)
    im = _nuevo(TOR_SZ)
    d = ImageDraw.Draw(im, "RGBA")
    ink = TINTA_A
    bs = 8 if not mc else 7

    def rr(x0, y0, x1, y1, r, fill, outline=ink, w=bs):
        d.rounded_rectangle([x0 * S, y0 * S, x1 * S, y1 * S], radius=r * S, fill=fill,
                            outline=outline, width=int(w * S))

    if sp.get("falda"):
        color = sp["ropa2"]
        d.polygon([(48 * S, 146 * S), (188 * S, 146 * S), (214 * S, 218 * S), (22 * S, 218 * S)], fill=color)
        d.line([(48 * S, 146 * S), (22 * S, 218 * S), (214 * S, 218 * S), (188 * S, 146 * S)], fill=ink,
               width=int(bs * S), joint="curve")
        d.line([(34 * S, 208 * S), (202 * S, 208 * S)], fill=B.osc(color, 0.8), width=int(5 * S))
    rr(18, 4, 218, 188, 34 if not mc else 8, sp["ropa"])
    if mc:
        for k in range(1, 6):
            d.line([(18 + k * 33) * S, 10 * S, (18 + k * 33) * S, 184 * S], fill=B.osc(sp["ropa"], 0.90), width=3 * S)
        for fila in range(1, 4):
            d.line([24 * S, (10 + fila * 44) * S, 212 * S, (10 + fila * 44) * S], fill=B.osc(sp["ropa"], 0.94), width=2 * S)
    else:
        # franja de sombra lateral
        rr(172, 10, 212, 182, 18, B.osc(sp["ropa"], 0.90), outline=None, w=0)
        rr(18, 4, 218, 188, 34, None, outline=ink, w=bs) if False else None
        # capucha
        rr(64, 0, 172, 40, 20, sp["ropa2"])
        # bolsa
        rr(56, 112, 182, 172, 22, B.osc(sp["ropa"], 0.94), w=6)
        # cordones
        for cx in (104, 132):
            d.line([cx * S, 34 * S, cx * S, 90 * S], fill=sp["emblema"], width=int(7 * S))
            d.ellipse([(cx - 7) * S, 86 * S, (cx + 7) * S, 100 * S], fill=sp["emblema"], outline=ink, width=int(4 * S))
    if sp.get("delantal"):
        rr(72, 44, 164, 186, 18, (252, 252, 255), w=bs)
        d.line([88 * S, 44 * S, 78 * S, 14 * S], fill=ink, width=int(6 * S))
        d.line([148 * S, 44 * S, 158 * S, 14 * S], fill=ink, width=int(6 * S))
    if sp.get("bolsa"):
        d.line([34 * S, 14 * S, 190 * S, 150 * S], fill=ink, width=int(12 * S))
        d.line([34 * S, 14 * S, 190 * S, 150 * S], fill=(196, 140, 80), width=int(6 * S))
        rr(158, 128, 232, 196, 14, (196, 140, 80), w=7)
        rr(176, 150, 214, 174, 8, (236, 196, 120), w=5)
    if sp.get("corbata"):
        rr(92, 4, 144, 60, 6, (250, 250, 255), w=6)
        d.polygon([(110 * S, 10 * S), (126 * S, 10 * S), (132 * S, 60 * S), (118 * S, 82 * S), (104 * S, 60 * S)],
                  fill=sp["corbata"])
        d.line([(110 * S, 10 * S), (104 * S, 60 * S), (118 * S, 82 * S), (132 * S, 60 * S), (126 * S, 10 * S)],
               fill=ink, width=int(5 * S), joint="curve")
    # parche con emblema (lado derecho del pecho)
    if not sp.get("delantal") and not sp.get("bolsa"):
        rr(150, 58, 196, 104, 14, sp["ropa2"] if not mc else B.osc(sp["ropa"], 0.82), w=6)
        _icono(d, 173, 81, 13, sp["emblema"], sp.get("acc"), ink)
    if sp.get("piedra"):
        for (x0, y0, x1, y1) in ((40, 40, 78, 62), (120, 120, 164, 140), (70, 150, 110, 172)):
            d.line([x0 * S, y0 * S, x1 * S, y1 * S], fill=B.osc(sp["ropa"], 0.72), width=int(5 * S))
    return _bajar(im, TOR_SZ)


def _icono(d, cx, cy, r, col, acc, ink):
    """Icono chico del parche: corazon, estrella o rayo."""
    if acc in ("lazo", "coleta"):
        pts = []
        for k in range(20):
            t = 2 * math.pi * k / 20.0
            x = 16 * (math.sin(t) ** 3)
            y = -(13 * math.cos(t) - 5 * math.cos(2 * t) - 2 * math.cos(3 * t) - math.cos(4 * t))
            pts.append(((cx + x * r / 16.0) * S, (cy + y * r / 16.0) * S))
        d.polygon(pts, fill=col)
        d.line(pts + [pts[0]], fill=ink, width=3 * S, joint="curve")
    elif acc in ("corona", "varsity", "normal"):
        pts = []
        for k in range(10):
            ang = -math.pi / 2 + k * math.pi / 5.0
            rr = r if k % 2 == 0 else r * 0.45
            pts.append(((cx + math.cos(ang) * rr) * S, (cy + math.sin(ang) * rr) * S))
        d.polygon(pts, fill=col)
        d.line(pts + [pts[0]], fill=ink, width=3 * S, joint="curve")
    else:
        d.ellipse([(cx - r * 0.8) * S, (cy - r * 0.8) * S, (cx + r * 0.8) * S, (cy + r * 0.8) * S], fill=col,
                  outline=ink, width=3 * S)


def _brazo(clave, mc=False):
    sp = _spec(clave)
    im = _nuevo(ARM_SZ)
    d = ImageDraw.Draw(im, "RGBA")
    ink = TINTA_A
    manga = sp.get("manga") or sp["ropa"]
    bw = 8 if not mc else 7
    d.rounded_rectangle([9 * S, 6 * S, 65 * S, 152 * S], radius=26 * S if not mc else 8 * S, fill=manga,
                        outline=ink, width=bw * S)
    if mc:
        for k in range(1, 3):
            d.line([14 * S, (6 + k * 48) * S, 60 * S, (6 + k * 48) * S], fill=B.osc(manga, 0.9), width=3 * S)
    d.rounded_rectangle([7 * S, 128 * S, 67 * S, 164 * S], radius=14 * S, fill=sp["ropa2"], outline=ink, width=7 * S)
    d.ellipse([15 * S, 156 * S, 59 * S, 198 * S], fill=sp["piel"], outline=ink, width=8 * S)
    return _bajar(im, ARM_SZ)


def _pierna(clave, mc=False):
    sp = _spec(clave)
    im = _nuevo(LEG_SZ)
    d = ImageDraw.Draw(im, "RGBA")
    ink = TINTA_A
    bw = 8 if not mc else 7
    d.rounded_rectangle([12 * S, 6 * S, 66 * S, 144 * S], radius=22 * S if not mc else 7 * S, fill=sp["pantalon"],
                        outline=ink, width=bw * S)
    d.rounded_rectangle([6 * S, 116 * S, 72 * S, 172 * S], radius=22 * S if not mc else 8 * S, fill=sp["zapato"],
                        outline=ink, width=bw * S)
    d.rounded_rectangle([10 * S, 150 * S, 68 * S, 166 * S], radius=7 * S, fill=sp["zapato2"])
    return _bajar(im, LEG_SZ)


# ==============================================================================
# CABEZA DINAMICA (ojos grandes, boca que habla, expresion y accesorio)
# ==============================================================================

def _cabeza_rb(clave, expr, habla, blink, lado):
    sp = _spec(clave)
    acc = sp.get("acc", "normal")
    W_, H_ = CAB_SZ
    im = Image.new("RGBA", (W_ * S, H_ * S), (0, 0, 0, 0))
    d = ImageDraw.Draw(im, "RGBA")
    ink = TINTA_A
    piel, pelo = sp["piel"], sp["pelo"]

    def rr(x0, y0, x1, y1, r, fill, outline=ink, w=9):
        d.rounded_rectangle([x0 * S, y0 * S, x1 * S, y1 * S], radius=r * S, fill=fill, outline=outline,
                            width=int(w * S))

    def el(cx, cy, rx, ry, fill, outline=None, w=0):
        d.ellipse([(cx - rx) * S, (cy - ry) * S, (cx + rx) * S, (cy + ry) * S], fill=fill,
                  outline=outline, width=int(w * S) if outline else 0)

    def ln(pts, col=ink, w=8):
        d.line([(p[0] * S, p[1] * S) for p in pts], fill=col, width=int(w * S), joint="curve")

    def pg(pts, fill, outline=ink, w=9):
        d.polygon([(p[0] * S, p[1] * S) for p in pts], fill=fill)
        if outline:
            d.line([(p[0] * S, p[1] * S) for p in pts] + [(pts[0][0] * S, pts[0][1] * S)], fill=outline,
                   width=int(w * S), joint="curve")

    # ---- cabello / accesorio de atras ----
    if acc == "lazo":
        rr(8, 100, 54, 232, 22, pelo)
        rr(208, 100, 254, 232, 22, pelo)
    elif acc == "rizos":
        for (cx, cy, r) in ((46, 74, 42), (88, 38, 44), (136, 26, 46), (186, 38, 44), (222, 74, 42),
                            (26, 132, 34), (238, 132, 34)):
            el(cx, cy, r + 5, r + 5, ink)
        for (cx, cy, r) in ((46, 74, 42), (88, 38, 44), (136, 26, 46), (186, 38, 44), (222, 74, 42),
                            (26, 132, 34), (238, 132, 34)):
            el(cx, cy, r, r, pelo)
        el(70, 34, 22, 16, B.osc(pelo, 1.25))
        el(160, 24, 20, 14, B.osc(pelo, 1.25))
    elif acc == "mono":
        el(131, 24, 30, 28, ink)
        el(131, 24, 25, 23, pelo)
    elif acc == "coleta":
        el(244, 100, 30, 50, ink)
        el(244, 100, 24, 44, pelo)
        el(238, 62, 14, 10, (255, 214, 86), ink, 5)
    elif acc == "chef":
        for (cx, cy, r) in ((76, 46, 34), (131, 26, 38), (186, 46, 34)):
            el(cx, cy, r + 5, r + 5, ink)
        for (cx, cy, r) in ((76, 46, 34), (131, 26, 38), (186, 46, 34)):
            el(cx, cy, r, r, (252, 252, 255))
    elif acc == "gorro":
        el(131, 22, 24, 22, ink)
        el(131, 22, 19, 17, (250, 250, 255))

    # ---- cabeza ----
    rr(14, 46, 248, 228, 46, piel, w=9)
    if sp.get("piedra"):
        for (x0, y0, x1, y1) in ((38, 70, 62, 96), (196, 150, 226, 172), (60, 190, 92, 210)):
            ln([(x0, y0), (x1, y1)], B.osc(piel, 0.72), 5)
        ln([(198, 70), (214, 84), (206, 98)], B.osc(piel, 0.72), 5)

    # ---- cabello / accesorio de frente ----
    if acc == "corona":
        rr(14, 44, 248, 112, 42, pelo)
        pg([(14, 106), (44, 116), (66, 100), (92, 118), (118, 102), (144, 118), (170, 100), (196, 116), (222, 100),
            (248, 112), (248, 106), (14, 104)], pelo, ink, 8)
        pg([(64, 98), (64, 48), (92, 72), (114, 10), (136, 72), (164, 48), (164, 98)], (255, 214, 64), ink, 9)
        el(114, 26, 9, 9, (226, 70, 96), ink, 5)
        el(64, 56, 8, 8, (86, 204, 236), ink, 5)
        el(164, 56, 8, 8, (86, 204, 236), ink, 5)
        ln([(84, 90), (144, 90)], B.osc((255, 214, 64), 0.78), 6)
    elif acc == "gorro":
        rr(12, 26, 250, 126, 48, (248, 248, 254))
        for x in range(46, 230, 28):
            ln([(x, 36), (x, 100)], (214, 214, 230), 5)
        rr(8, 108, 254, 142, 18, (230, 230, 244), w=9)
        # flequillo cafe
        pg([(30, 146), (58, 138), (84, 150), (112, 140), (140, 152), (170, 140), (198, 150), (228, 140), (232, 150),
            (228, 146), (30, 146)], pelo, ink, 6)
    elif acc == "lazo":
        rr(10, 36, 252, 152, 48, pelo)
        pg([(12, 142), (42, 132), (68, 150), (96, 136), (124, 152), (152, 136), (180, 152), (208, 134), (250, 148),
            (250, 140), (12, 138)], pelo, ink, 6)
        pg([(214, 84), (226, 68), (238, 82), (250, 66), (250, 96), (238, 86), (226, 100)], (255, 110, 160), ink, 5)
    elif acc == "mono":
        rr(14, 44, 248, 130, 44, pelo)
        ln([(60, 60), (130, 44), (200, 60)], (236, 236, 246), 6)
    elif acc in ("gorra_roja", "gorra_azul"):
        col = (224, 62, 62) if acc == "gorra_roja" else (56, 110, 210)
        rr(14, 8, 248, 120, 54, col)
        rr(8, 100, 254, 132, 16, B.osc(col, 0.82), w=8)
        visor_x0, visor_x1 = (150, 280) if lado >= 0 else (-18, 112)
        rr(visor_x0, 100, visor_x1, 128, 14, B.osc(col, 0.72), w=9)
        el(131, 14, 12, 10, B.osc(col, 1.25), ink, 6)
        if acc == "gorra_roja":
            _icono(d, 131, 70, 20, (255, 214, 64), "corona", ink)
        else:
            rr(88, 52, 174, 88, 10, (250, 250, 255), w=5)
            ln([(102, 70), (160, 70)], (56, 110, 210), 6)
    elif acc == "chef":
        rr(58, 52, 204, 116, 16, (252, 252, 255), w=9)
        rr(8, 108, 56, 168, 18, pelo)
        rr(206, 108, 254, 168, 18, pelo)
    elif acc == "calvo":
        rr(6, 92, 42, 168, 16, pelo)
        rr(220, 92, 256, 168, 16, pelo)
        rr(40, 44, 222, 76, 30, piel, w=7)
        el(131, 164, 13, 11, B.osc(piel, 0.9), ink, 6)
    elif acc == "rizos":
        pass  # ya se dibujo el pelo atras; solo flequillo
    elif acc == "golem":
        pass
    elif acc == "varsity":
        rr(12, 42, 250, 118, 40, pelo)
        pg([(14, 112), (60, 104), (112, 130), (160, 100), (206, 122), (248, 108), (248, 100), (14, 100)], pelo, ink, 6)
        el(176, 66, 22, 12, B.osc(pelo, 1.3))
    elif acc == "coleta":
        rr(14, 38, 248, 146, 46, pelo)
        pg([(14, 136), (48, 124), (78, 144), (110, 128), (142, 146), (174, 126), (206, 144), (246, 128),
            (246, 130), (14, 130)], pelo, ink, 6)
        el(82, 60, 20, 12, B.osc(pelo, 1.3))
    elif acc == "profe":
        rr(8, 96, 46, 162, 16, pelo)
        rr(216, 96, 254, 162, 16, pelo)
    else:
        rr(12, 42, 250, 122, 42, pelo)
        pg([(14, 116), (54, 108), (96, 126), (140, 110), (190, 124), (248, 112), (248, 106), (14, 106)], pelo, ink, 6)

    # ---- CEJAS + OJOS ----
    ojo_y = 142
    ex1, ex2 = 92, 170
    rub = sp.get("rubor", sp.get("blush", False))
    if rub:
        el(ex1 - 20, 176, 22, 11, (255, 140, 170, 120))
        el(ex2 + 20, 176, 22, 11, (255, 140, 170, 120))
    if expr == "feliz":
        ln([(64, ojo_y + 4), (78, ojo_y - 12), (92, ojo_y - 16), (106, ojo_y - 12), (120, ojo_y + 4)], ink, 9)
        ln([(142, ojo_y + 4), (156, ojo_y - 12), (170, ojo_y - 16), (184, ojo_y - 12), (198, ojo_y + 4)], ink, 9)
        ln([(64, ojo_y - 44), (118, ojo_y - 52)], ink, 8)
        ln([(144, ojo_y - 52), (198, ojo_y - 44)], ink, 8)
    else:
        miedo = expr == "miedo"
        sorp = expr == "sorpresa"
        rx, ry = (26, 29) if not sorp else (29, 33)
        if miedo:
            rx, ry = 25, 27
        for ex in (ex1, ex2):
            el(ex, ojo_y, rx, ry, (255, 255, 255), ink, 8)
        if blink and not miedo:
            ln([(ex1 - rx + 4, ojo_y), (ex1 + rx - 4, ojo_y)], ink, 9)
            ln([(ex2 - rx + 4, ojo_y), (ex2 + rx - 4, ojo_y)], ink, 9)
        else:
            lx = int(max(-1, min(1, lado)) * 6)
            pr = 7 if miedo else (9 if sorp else 13)
            py_ = ojo_y + (3 if miedo else 1)
            for ex in (ex1, ex2):
                el(ex + lx, py_, pr, pr + (1 if pr > 10 else 0), (22, 18, 34))
                if pr > 10:
                    el(ex + lx - 4, py_ - 5, 4, 4, (255, 255, 255))
        if miedo:
            ln([(58, 92), (70, 102), (80, 96)], ink, 7)
            ln([(204, 92), (192, 102), (182, 96)], ink, 7)
            ln([(62, 100), (118, 108)], ink, 7)
            ln([(200, 100), (144, 108)], ink, 7)
        elif sorp:
            ln([(64, 88), (92, 76), (118, 84)], ink, 8)
            ln([(144, 84), (170, 76), (198, 88)], ink, 8)
        elif acc == "calvo":
            ln([(60, 96), (116, 110)], ink, 12)
            ln([(146, 110), (202, 96)], ink, 12)
        elif acc == "profe":
            ln([(62, 104), (118, 100)], (235, 235, 245), 11)
            ln([(144, 100), (200, 104)], (235, 235, 245), 11)
        elif acc == "golem":
            rr(60, 106, 124, 122, 6, B.osc(piel, 0.7), ink, 5)
            rr(138, 106, 202, 122, 6, B.osc(piel, 0.7), ink, 5)
        else:
            ln([(64, 100), (118, 94)], ink, 8)
            ln([(144, 94), (198, 100)], ink, 8)

    if sp.get("lentes"):
        rr(58, ojo_y - 30, 126, ojo_y + 30, 20, (190, 230, 255, 60), ink, 7)
        rr(136, ojo_y - 30, 204, ojo_y + 30, 20, (190, 230, 255, 60), ink, 7)
        ln([(126, ojo_y), (136, ojo_y)], ink, 7)
        ln([(58, ojo_y - 6), (42, ojo_y - 12)], ink, 6)
        ln([(204, ojo_y - 6), (220, ojo_y - 12)], ink, 6)

    # ---- BOCA ----
    my = 194
    if acc == "golem":
        my = 196
    if expr == "feliz":
        d.pieslice([(100) * S, (my - 22) * S, (162) * S, (my + 26) * S], 0, 180, fill=(96, 26, 42), outline=ink,
                   width=int(7 * S))
        d.pieslice([(116) * S, (my + 2) * S, (146) * S, (my + 24) * S], 180, 360, fill=(255, 120, 140))
    elif expr == "miedo":
        d.rounded_rectangle([(106) * S, (my - 10) * S, (156) * S, (my + 16) * S], radius=10 * S, fill=(96, 26, 42),
                            outline=ink, width=int(7 * S))
        ln([(112, my - 4), (120, my + 2), (128, my - 4), (136, my + 2), (144, my - 4), (150, my + 1)], (255, 255, 255), 5)
    elif expr == "sorpresa":
        el(131, my + 4, 14, 18, (96, 26, 42), ink, 7)
    elif habla > 0.07:
        hh = 5 + 22 * min(1.0, habla)
        ww = 17 + 5 * min(1.0, habla)
        d.ellipse([(131 - ww) * S, (my + 2 - hh) * S, (131 + ww) * S, (my + 2 + hh) * S], fill=(92, 24, 40),
                  outline=ink, width=int(7 * S))
        if hh > 12:
            el(131, my + 2 + hh * 0.55, ww * 0.55, hh * 0.32, (255, 116, 136))
            d.rectangle([(131 - ww * 0.7) * S, (my + 2 - hh) * S, (131 + ww * 0.7) * S, (my + 2 - hh + 6) * S],
                        fill=(255, 255, 255))
    else:
        d.arc([(106) * S, (my - 22) * S, (156) * S, (my + 18) * S], 20, 160, fill=ink, width=int(8 * S))
    if sp.get("bigote"):
        el(114, my - 14, 19, 9, pelo, ink, 4)
        el(148, my - 14, 19, 9, pelo, ink, 4)
    if acc == "golem":
        el(131, my + 4, 24, 6, B.osc(piel, 0.72))
    return im.resize((W_, H_), Image.Resampling.LANCZOS)


def _cabeza_mc(clave, expr, habla, blink, lado):
    """Cabeza cubo pixel (Minecraft) con cara pixel y accesorio en bloques."""
    sp = _spec(clave)
    acc = sp.get("acc", "normal")
    ropa, ropa2 = _MC_ROPA.get(str(clave or "").lower(), _MC_ROPA["extra"])
    W_, H_ = CAB_SZ
    im = Image.new("RGBA", (W_ * S, H_ * S), (0, 0, 0, 0))
    d = ImageDraw.Draw(im, "RGBA")
    ink = TINTA_A
    piel, pelo = sp["piel"], sp["pelo"]

    def bx(cx, cy, w, h, fill, outline=ink, ow=8):
        d.rectangle([(cx - w / 2) * S, (cy - h / 2) * S, (cx + w / 2) * S, (cy + h / 2) * S], fill=fill,
                    outline=outline, width=int(ow * S))

    def col_b(x, y, w, h, fill):
        d.rectangle([x * S, y * S, (x + w) * S, (y + h) * S], fill=fill)

    # cabeza
    bx(131, 150, 232, 176, piel, ink, 9)
    # sombreado pixel lateral
    col_b(214, 66, 26, 166, B.osc(piel, 0.88))
    col_b(28, 66, 232, 12, B.osc(piel, 1.12))
    d.rectangle([15 * S, 63 * S, 247 * S, 237 * S], outline=ink, width=9 * S)
    # pelo / accesorio (bloques)
    if acc == "corona":
        col_b(20, 44, 222, 46, pelo)
        d.rectangle([15 * S, 40 * S, 247 * S, 92 * S], outline=ink, width=8 * S)
        for (x, y, w, h) in ((58, 12, 26, 36), (98, 0, 26, 46), (130, 10, 26, 36), (162, 0, 26, 46), (194, 12, 26, 36)):
            col_b(x, y, w, h, (255, 214, 64))
            d.rectangle([x * S, y * S, (x + w) * S, (y + h) * S], outline=ink, width=7 * S)
        col_b(54, 44, 162, 26, (255, 214, 64))
        d.rectangle([54 * S, 42 * S, 216 * S, 72 * S], outline=ink, width=8 * S)
    elif acc == "gorro":
        col_b(20, 30, 222, 70, (248, 248, 254))
        d.rectangle([14 * S, 24 * S, 250 * S, 108 * S], outline=ink, width=8 * S)
        for x in range(44, 230, 38):
            col_b(x, 34, 10, 66, (212, 212, 232))
        col_b(14, 100, 234, 22, (230, 230, 246))
        d.rectangle([10 * S, 96 * S, 252 * S, 128 * S], outline=ink, width=8 * S)
        col_b(116, 0, 36, 30, (248, 248, 254))
        d.rectangle([110 * S, -4 * S, 158 * S, 32 * S], outline=ink, width=8 * S)
        col_b(30, 128, 202, 12, pelo)
    elif acc == "lazo":
        col_b(14, 40, 234, 100, pelo)
        col_b(8, 120, 30, 110, pelo)
        col_b(224, 120, 30, 110, pelo)
        col_b(44, 138, 40, 14, pelo)
        col_b(112, 140, 54, 12, pelo)
        col_b(88, 124, 22, 12, pelo)
        for k in range(3):
            col_b(214 + k * 12, 84 + k * 12, 14, 14, (255, 110, 160))
    elif acc == "mono":
        col_b(20, 44, 222, 76, pelo)
        col_b(107, 0, 48, 34, pelo)
        d.rectangle([101 * S, -6 * S, 161 * S, 38 * S], outline=ink, width=8 * S)
    elif acc in ("gorra_roja", "gorra_azul"):
        col = (224, 62, 62) if acc == "gorra_roja" else (56, 110, 210)
        col_b(16, 26, 230, 86, col)
        d.rectangle([10 * S, 20 * S, 252 * S, 118 * S], outline=ink, width=8 * S)
        if lado >= 0:
            col_b(150, 112, 120, 22, B.osc(col, 0.78))
            d.rectangle([146 * S, 106 * S, 276 * S, 138 * S], outline=ink, width=8 * S)
        else:
            col_b(-10, 112, 120, 22, B.osc(col, 0.78))
            d.rectangle([-20 * S, 106 * S, 110 * S, 138 * S], outline=ink, width=8 * S)
    elif acc == "chef":
        col_b(40, 46, 182, 62, (252, 252, 255))
        d.rectangle([34 * S, 40 * S, 228 * S, 114 * S], outline=ink, width=8 * S)
        col_b(56, 6, 60, 44, (252, 252, 255))
        col_b(148, 6, 60, 44, (252, 252, 255))
        col_b(98, 0, 68, 50, (252, 252, 255))
        d.rectangle([50 * S, 0 * S, 214 * S, 50 * S], outline=ink, width=8 * S)
        col_b(8, 110, 30, 62, pelo)
        col_b(224, 110, 30, 62, pelo)
    elif acc == "calvo":
        col_b(6, 110, 26, 62, pelo)
        col_b(230, 110, 26, 62, pelo)
    elif acc == "rizos":
        for (x, y, w, h) in ((20, 34, 60, 40), (66, 14, 70, 40), (126, 6, 70, 44), (186, 24, 60, 44),
                             (6, 74, 34, 52), (222, 76, 34, 52)):
            col_b(x, y, w, h, pelo)
            d.rectangle([x * S, y * S, (x + w) * S, (y + h) * S], outline=ink, width=7 * S)
    elif acc == "coleta":
        col_b(20, 36, 222, 92, pelo)
        col_b(236, 70, 26, 86, pelo)
        d.rectangle([232 * S, 64 * S, 268 * S, 162 * S], outline=ink, width=8 * S)
        col_b(238, 62, 22, 14, (255, 214, 86))
    elif acc == "profe":
        col_b(6, 110, 28, 54, pelo)
        col_b(228, 110, 28, 54, pelo)
    elif acc == "golem":
        for (x, y, w, h) in ((36, 70, 34, 8), (120, 104, 40, 8), (62, 196, 36, 8), (190, 74, 26, 8)):
            col_b(x, y, w, h, B.osc(piel, 0.72))
    elif acc == "varsity":
        col_b(20, 40, 222, 60, pelo)
        col_b(60, 96, 80, 18, pelo)
        col_b(140, 88, 70, 18, pelo)
    elif acc == "normal":
        col_b(20, 40, 222, 66, pelo)
    elif acc in ("corona", "gorro", "lazo"):
        col_b(24, 114, 214, 14, pelo)

    # ---- ojos pixel ----
    ey = 136
    if expr == "feliz":
        for ex in (92, 170):
            col_b(ex - 24, ey - 6, 48, 12, ink)
            col_b(ex - 14, ey - 18, 28, 12, ink)
    elif blink:
        for ex in (92, 170):
            col_b(ex - 22, ey - 6, 44, 12, ink)
    else:
        miedo = expr == "miedo"
        for ex in (92, 170):
            col_b(ex - 26, ey - 28, 52, 56, (255, 255, 255) if not miedo else (240, 240, 250))
            if miedo:
                col_b(ex - 10 + lado * 4, ey - 4, 20, 20, ink)
            elif expr == "sorpresa":
                col_b(ex - 12 + lado * 4, ey - 12, 24, 24, ink)
            else:
                col_b(ex - 16 + lado * 8, ey - 16, 32, 32, ink)
                col_b(ex - 14 + lado * 8, ey - 14, 10, 10, (255, 255, 255))
    # cejas
    if expr == "miedo":
        col_b(62, 92, 50, 12, ink)
        col_b(150, 92, 50, 12, ink)
    elif acc == "calvo":
        col_b(62, 96, 54, 18, ink)
        col_b(146, 96, 54, 18, ink)
    else:
        col_b(64, 96, 52, 12, ink)
        col_b(146, 96, 52, 12, ink)

    if sp.get("lentes"):
        for ex in (92, 170):
            d.rectangle([(ex - 34) * S, (ey - 34) * S, (ex + 34) * S, (ey + 34) * S], outline=ink, width=7 * S)
        col_b(124, ey - 4, 14, 8, ink)

    # ---- boca pixel ----
    my = 196
    if expr == "feliz":
        col_b(104, my - 6, 54, 14, ink)
        col_b(94, my - 20, 14, 14, ink)
        col_b(154, my - 20, 14, 14, ink)
    elif expr == "miedo":
        col_b(104, my - 10, 54, 22, (92, 24, 40))
        for k in range(4):
            col_b(110 + k * 12, my - 4, 6, 10, (255, 255, 255))
    elif expr == "sorpresa":
        col_b(116, my - 14, 30, 30, (92, 24, 40))
    elif habla > 0.07:
        hh = 8 + 26 * min(1.0, habla)
        col_b(104, my - hh / 2, 54, hh, (92, 24, 40))
        if hh > 18:
            col_b(116, my + hh / 2 - 12, 30, 8, (255, 116, 136))
    else:
        col_b(104, my - 6, 54, 10, ink)
    if sp.get("bigote"):
        col_b(92, my - 26, 34, 12, pelo)
        col_b(136, my - 26, 34, 12, pelo)
    return im.resize((W_, H_), Image.Resampling.LANCZOS)


# ==============================================================================
# ARMADO DEL MUÑECO (cacheado por estilo + clave)
# ==============================================================================

def _muneco(estilo, clave):
    mc = str(estilo or "").lower().startswith("minecraft")
    ck = str(clave or "").lower()
    if ck not in _PJ:
        ck = "extra"
    key = ("mc" if mc else "rb", ck)
    m = _CACHE_M.get(key)
    if m is None:
        m = {"mc": mc, "clave": ck, "torso": _torso(ck, mc), "brazo": _brazo(ck, mc),
             "pierna": _pierna(ck, mc), "_esc": {}}
        _CACHE_M[key] = m
    return m


def _rotar_punto(pt, piv, ang):
    if abs(ang) < 0.01:
        return pt
    a = math.radians(ang)
    dx, dy = pt[0] - piv[0], pt[1] - piv[1]
    return (piv[0] + dx * math.cos(a) + dy * math.sin(a), piv[1] - dx * math.sin(a) + dy * math.cos(a))


def _pegar_rotado(dest, parte, ang, piv, dst):
    """Pega `parte` rotada `ang` grados CCW (PIL) haciendo que `piv` caiga en `dst`."""
    if abs(ang) < 0.05:
        dest.alpha_composite(parte, (int(round(dst[0] - piv[0])), int(round(dst[1] - piv[1]))))
        return
    w, h = parte.size
    rot = parte.rotate(ang, resample=Image.Resampling.BICUBIC, expand=True)
    rw, rh = rot.size
    a = math.radians(ang)
    dx, dy = piv[0] - w / 2.0, piv[1] - h / 2.0
    px_n = rw / 2.0 + dx * math.cos(a) + dy * math.sin(a)
    py_n = rh / 2.0 - dx * math.sin(a) + dy * math.cos(a)
    dest.alpha_composite(rot, (int(round(dst[0] - px_n)), int(round(dst[1] - py_n))))


def _escalar(m, kk):
    sp = m["_esc"]
    if kk not in sp:
        def esc(im):
            return im.resize((max(2, int(round(im.width * kk))), max(2, int(round(im.height * kk)))),
                             Image.Resampling.LANCZOS)
        sp[kk] = {"torso": esc(m["torso"]), "brazo": esc(m["brazo"]), "pierna": esc(m["pierna"])}
        if len(sp) > 5:
            sp.pop(next(iter(sp)))
    return sp[kk]


def _cabeza_cache(mc, clave, expr, habla, blink, lado):
    hb = int(round(max(0.0, min(1.0, habla)) * 6.0))
    ls = 1 if lado > 0.15 else (-1 if lado < -0.15 else 0)
    key = (mc, clave, expr, hb, bool(blink), ls)
    im = _CACHE_CAB.get(key)
    if im is None:
        if mc:
            im = _cabeza_mc(clave, expr, hb / 6.0, blink, ls)
        else:
            im = _cabeza_rb(clave, expr, hb / 6.0, blink, ls)
        if len(_CACHE_CAB) > 900:
            _CACHE_CAB.clear()
        _CACHE_CAB[key] = im
    return im


def _pegar_final(dest, can, x, y, ox, oy, sx, sy, rot_cw, alpha):
    """Pega `can` con pivote (ox, oy) en (x, y), squash (sx, sy) y giro horario rot_cw."""
    if alpha < 0.999:
        af = max(0.0, min(1.0, float(alpha)))
        can = can.copy()
        can.putalpha(can.getchannel("A").point(lambda v: int(v * af)))
    if abs(sx - 1.0) < 0.006 and abs(sy - 1.0) < 0.006 and abs(rot_cw) < 0.08:
        dest.alpha_composite(can, (int(round(x - ox)), int(round(y - oy))))
        return
    th = math.radians(-float(rot_cw))
    c, s = math.cos(th), math.sin(th)
    px, py = ox * sx, oy * sy
    xs, ys = [], []
    for (cx0, cy0) in ((0.0, 0.0), (can.width * sx, 0.0), (0.0, can.height * sy), (can.width * sx, can.height * sy)):
        dx, dy = cx0 - px, cy0 - py
        xs.append(dx * c + dy * s)
        ys.append(-dx * s + dy * c)
    minx, maxx, miny, maxy = min(xs), max(xs), min(ys), max(ys)
    ow, oh = max(2, int(math.ceil(maxx - minx)) + 2), max(2, int(math.ceil(maxy - miny)) + 2)
    k_ = (c / sx, -s / sx, ox + (c * minx - s * miny) / sx,
          s / sy, c / sy, oy + (s * minx + c * miny) / sy)
    out = can.transform((ow, oh), Image.Transform.AFFINE, k_, resample=Image.Resampling.BILINEAR)
    dest.alpha_composite(out, (int(round(x + minx)), int(round(y + miny))))


def dibujar_personaje_comic(dest, estilo, clave, pose, x, y, alto, sx=1.0, sy=1.0, rot_cw=0.0,
                            alpha=1.0, habla=0.0, expr="normal", t=0.0, idx=0, lado=0.0):
    """Dibuja el personaje comic con los pies en (x, y) y altura `alto` (mismo contrato que ha_personajes)."""
    if alto is None or alto <= 2:
        return
    m = _muneco(estilo, clave)
    k = float(alto) / float(ALTO)
    kk = max(0.05, round(k * 100.0) / 100.0)
    fino = k / kk
    partes = _escalar(m, kk)
    can = Image.new("RGBA", (max(2, int(CAN_W * kk)), max(2, int(CAN_H * kk))), (0, 0, 0, 0))
    cuerpo = float(pose.get("cuerpo", 0.0) or 0.0)
    a_torso = -cuerpo
    a_izq = a_torso - float(pose.get("brazo_izq", 7.0))
    a_der = a_torso + float(pose.get("brazo_der", 7.0))
    a_pizq = -float(pose.get("pierna_izq", 2.0))
    a_pder = float(pose.get("pierna_der", 2.0))
    a_cab = a_torso - float(pose.get("cabeza", 0.0))
    # parpadeo organico
    blink = ((t * 0.63 + idx * 0.37 + (hash(str(clave)) % 7) * 0.21) % 3.4) < 0.11
    cab = _cabeza_cache(m["mc"], m["clave"], expr, habla, blink and expr not in ("feliz", "miedo"), lado)
    cab = cab.resize((max(2, int(round(CAB_SZ[0] * kk))), max(2, int(round(CAB_SZ[1] * kk)))), Image.Resampling.LANCZOS)
    # piernas
    _pegar_rotado(can, partes["pierna"], a_pizq, (LEG_PIV[0] * kk, LEG_PIV[1] * kk), (LEG_IZQ[0] * kk, LEG_IZQ[1] * kk))
    _pegar_rotado(can, partes["pierna"], a_pder, (LEG_PIV[0] * kk, LEG_PIV[1] * kk), (LEG_DER[0] * kk, LEG_DER[1] * kk))
    # torso
    tor_dst = (TOR_DST[0] * kk, TOR_DST[1] * kk)
    _pegar_rotado(can, partes["torso"], a_torso, (TOR_PIV[0] * kk, TOR_PIV[1] * kk), tor_dst)
    # hombros
    tor_abs = (TOR_DST[0] - TOR_PIV[0], TOR_DST[1] - TOR_PIV[1])
    piv_torso = (TOR_DST[0], TOR_DST[1])
    hom_izq = _rotar_punto((tor_abs[0] + HOM_IZQ[0], tor_abs[1] + HOM_IZQ[1]), piv_torso, a_torso)
    hom_der = _rotar_punto((tor_abs[0] + HOM_DER[0], tor_abs[1] + HOM_DER[1]), piv_torso, a_torso)
    _pegar_rotado(can, partes["brazo"], a_izq, (ARM_PIV[0] * kk, ARM_PIV[1] * kk), (hom_izq[0] * kk, hom_izq[1] * kk))
    _pegar_rotado(can, partes["brazo"], a_der, (ARM_PIV[0] * kk, ARM_PIV[1] * kk), (hom_der[0] * kk, hom_der[1] * kk))
    # cabeza
    cuello = _rotar_punto(CUELLO, piv_torso, a_torso)
    _pegar_rotado(can, cab, a_cab, (CAB_PIV[0] * kk, CAB_PIV[1] * kk), (cuello[0] * kk, cuello[1] * kk))
    _pegar_final(dest, can, x, y, ORIGEN[0] * kk, ORIGEN[1] * kk,
                 max(0.25, min(2.6, float(sx))) * fino, max(0.25, min(2.6, float(sy))) * fino,
                 float(rot_cw), alpha)


def expresion_de(accion, habla=0.0, hablante=False):
    a = str(accion or "").strip().lower()
    if a in ("asustado", "susto", "shock", "temblar", "temblor", "huir", "correr", "salir", "glitch"):
        return "miedo"
    if a in ("caer", "cae", "aterrizar", "entrar_salto", "agacharse", "esconderse"):
        return "sorpresa"
    if a in ("salto", "saltar", "brincar", "celebrar", "festejar"):
        return "feliz"
    if hablante and float(habla or 0.0) > 0.07:
        return "habla"
    return "normal"


def partes_para_hoja(estilo, clave):
    """Devuelve (cabeza_normal, torso, brazo, pierna) para pruebas/hojas de personajes."""
    mc = str(estilo or "").lower().startswith("minecraft")
    m = _muneco(estilo, clave)
    cab = _cabeza_cache(mc, m["clave"], "normal", 0.0, False, 0)
    return cab, m["torso"], m["brazo"], m["pierna"]
