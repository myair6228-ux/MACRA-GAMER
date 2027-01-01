# -*- coding: utf-8 -*-
"""
ha_comic_ui.py - Globos de dialogo comic, etiquetas de nombre, trama de medios tonos,
marcas de emocion (sudor, !!, estrellas, corazones), lineas de velocidad y estallido de impacto.
Overlay propio de MACRA para el estilo comic 2D.
"""

import math
import random

from PIL import Image, ImageDraw

import ha_comic_base as B
from ha_comic_base import TINTA, TINTA_A

W, H = 720, 1280

_TAG = {"pgam": (240, 120, 30), "macra": (110, 70, 200), "crush": (230, 90, 140), "rosita": (140, 90, 180),
        "tito": (60, 160, 84), "beto": (60, 120, 200), "pancho": (70, 110, 190), "bruno": (70, 140, 70),
        "herrera": (190, 60, 80), "tuk": (110, 112, 130), "mateo": (50, 96, 200), "valeria": (230, 150, 40),
        "profe": (130, 88, 58), "extra": (70, 170, 120)}

_CACHE_BURB = {}
_CACHE_HT = {}


def _nombre(clave):
    try:
        import ha_personajes as HP
        return str(HP.NOMBRES.get(clave) or str(clave).upper())
    except Exception:
        return str(clave).upper()


def _wrap(texto, f, max_w):
    tmp = Image.new("RGBA", (8, 8))
    d = ImageDraw.Draw(tmp)
    lines, cur = [], ""
    for w in str(texto).split():
        t = (cur + " " + w).strip()
        try:
            tw = d.textlength(t, font=f)
        except Exception:
            tw = len(t) * 20
        if tw <= max_w or not cur:
            cur = t
        else:
            lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


def _crear_burbuja(texto, clave, rev, crush=False):
    max_w = 548
    size = 46
    lines = []
    while size >= 26:
        f = B.fuente(size, "comic")
        lines = _wrap(texto, f, max_w)
        if len(lines) <= 3:
            break
        size -= 4
    f = B.fuente(size, "comic")
    tmp = Image.new("RGBA", (8, 8))
    dt = ImageDraw.Draw(tmp)
    try:
        anchos = [dt.textlength(l, font=f) for l in lines]
    except Exception:
        anchos = [len(l) * size * 0.55 for l in lines]
    ancho_txt = max(anchos) if anchos else 100
    lh = int(size * 1.16)
    pad_x, pad_y = 32, 24
    bw = int(max(232, ancho_txt + pad_x * 2))
    bh = int(pad_y * 2 + lh * len(lines) + 4)
    top = 36
    im = Image.new("RGBA", (bw, bh + top), (0, 0, 0, 0))
    d = ImageDraw.Draw(im, "RGBA")
    ink = TINTA_A
    r = min(52, bh // 2)
    d.rounded_rectangle([4, top + 2, bw - 4, top + bh - 2], radius=r, fill=(255, 255, 255, 252),
                        outline=ink, width=8)
    # brillo interior sutil
    d.arc([16, top + 14, bw - 16, top + bh - 14], 200, 250, fill=(180, 210, 255, 150), width=6)
    # texto (se revela palabra por palabra)
    col_txt = (24, 18, 34, 255)
    if crush:
        col_txt = (70, 24, 60, 255)
    idx_w = 0
    words_lines = [l.split() for l in lines]
    for li, ws in enumerate(words_lines):
        x = float(pad_x)
        y = top + pad_y + li * lh
        # centrar horizontalmente cada linea
        try:
            lw = dt.textlength(" ".join(ws), font=f)
        except Exception:
            lw = 0
        x = (bw - lw) / 2.0
        for w in ws:
            try:
                ww = dt.textlength(w + " ", font=f)
            except Exception:
                ww = len(w) * size * 0.55
            if idx_w < rev:
                d.text((x, y), w, font=f, fill=col_txt)
            idx_w += 1
            x += ww
    # etiqueta de nombre
    nom = _nombre(clave)
    f_n = B.fuente(26, "comic")
    try:
        nw = int(dt.textlength(nom, font=f_n)) + 34
    except Exception:
        nw = len(nom) * 16 + 34
    col = _TAG.get(clave, (90, 90, 110))
    d.rounded_rectangle([16, 2, 16 + nw, 46], radius=22, fill=col, outline=ink, width=6)
    d.text((16 + nw / 2.0, 23), nom, font=f_n, fill=(255, 255, 255, 255), anchor="mm")
    # ligera inclinacion estilo comic
    tilt = ((sum(ord(c) for c in str(clave)) % 5) - 2) * 1.1
    if abs(tilt) > 0.2:
        im = im.rotate(tilt, resample=Image.Resampling.BICUBIC, expand=True)
    return im


def _burbuja(texto, clave, rev, crush):
    key = (texto, clave, int(rev), bool(crush))
    im = _CACHE_BURB.get(key)
    if im is None:
        im = _crear_burbuja(texto, clave, rev, crush)
        if len(_CACHE_BURB) > 260:
            _CACHE_BURB.clear()
        _CACHE_BURB[key] = im
    return im


def _halftone(estilo):
    mc = str(estilo or "").startswith("minecraft")
    key = "mc" if mc else "rb"
    im = _CACHE_HT.get(key)
    if im is None:
        im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        d = ImageDraw.Draw(im, "RGBA")
        paso = 30
        for y in range(0, H, paso):
            for x in range(0, W, paso):
                # esquina superior izquierda
                dist1 = math.hypot(x, y)
                if dist1 < 230:
                    rr = max(1.0, (1.0 - dist1 / 230.0) * 8.0)
                    col = (26, 20, 38, int(30 + 50 * (1.0 - dist1 / 230.0)))
                    if mc:
                        d.rectangle([x - rr, y - rr, x + rr, y + rr], fill=col)
                    else:
                        d.ellipse([x - rr, y - rr, x + rr, y + rr], fill=col)
                dist2 = math.hypot(W - x, H - y)
                if dist2 < 250:
                    rr = max(1.0, (1.0 - dist2 / 250.0) * 9.0)
                    col = (26, 20, 38, int(30 + 50 * (1.0 - dist2 / 250.0)))
                    if mc:
                        d.rectangle([x - rr, y - rr, x + rr, y + rr], fill=col)
                    else:
                        d.ellipse([x - rr, y - rr, x + rr, y + rr], fill=col)
        _CACHE_HT[key] = im
    return im


def _gota(d, x, y, r, ink):
    # gota de sudor comic
    d.polygon([(x, y - r * 1.9), (x - r, y), (x + r, y)], fill=(120, 200, 255, 255))
    d.ellipse([x - r, y - r * 0.2, x + r, y + r * 1.6], fill=(120, 200, 255, 255))
    d.arc([x - r, y - r * 0.2, x + r, y + r * 1.6], 30, 150, fill=ink, width=3)


def _estrella(d, cx, cy, r, fill, ink):
    pts = []
    for k in range(10):
        ang = -math.pi / 2 + k * math.pi / 5.0
        rr = r if k % 2 == 0 else r * 0.46
        pts.append((cx + math.cos(ang) * rr, cy + math.sin(ang) * rr))
    d.polygon(pts, fill=fill)
    d.line(pts + [pts[0]], fill=ink, width=4, joint="curve")


def _corazon_peq(d, cx, cy, r, fill, ink):
    pts = []
    for k in range(18):
        t = 2 * math.pi * k / 18.0
        x = 16 * (math.sin(t) ** 3)
        y = -(13 * math.cos(t) - 5 * math.cos(2 * t) - 2 * math.cos(3 * t) - math.cos(4 * t))
        pts.append((cx + x * r / 16.0, cy + y * r / 16.0))
    d.polygon(pts, fill=fill)
    d.line(pts + [pts[0]], fill=ink, width=3, joint="curve")


def dibujar_overlay_comic(frame, estado, E, t, i, pos_actores=None):
    """Dibuja encima del frame comic: trama, marcas de emocion, velocidad, globos y destellos."""
    estilo = estado.get("estilo", "roblox_pueblo")
    crush = estilo == "roblox_crush"
    pos_actores = pos_actores or []
    frame.alpha_composite(_halftone(estilo))
    d = ImageDraw.Draw(frame, "RGBA")
    ink = TINTA_A

    # --- marcas de emocion por personaje ---
    for pa in pos_actores:
        cl = pa.get("clave", "")
        ax, top, al = float(pa["x"]), float(pa["y_top"]), float(pa["alto"])
        acc = str(pa.get("accion", ""))
        if acc in ("asustado", "susto", "shock", "temblar", "temblor", "glitch"):
            rnd = random.Random(31 + i * 7 + sum(ord(c) for c in cl))
            lado_s = -1 if cl == "macra" else 1
            for k in range(2):
                _gota(d, ax + lado_s * (al * 0.30) + k * 24 - 12 * lado_s, top + al * 0.05 + k * 30, 10, ink)
            tmk = B.texto_comic("!!", int(max(34, al * 0.20)), color=(255, 224, 60), borde=7,
                                color_borde=TINTA, tipo="titulo")
            frame.alpha_composite(tmk, (int(max(6, min(W - tmk.width - 6, ax + lado_s * al * 0.20 - tmk.width / 2))),
                                        int(max(170, top - al * 0.10))))
        elif acc in ("salto", "saltar", "brincar", "celebrar", "festejar"):
            for k in range(3):
                ang = t * 3.0 + k * 2.1
                sx = ax + math.cos(ang) * al * 0.42
                sy = top + al * 0.18 + math.sin(ang) * al * 0.16
                _estrella(d, sx, sy, 13, (255, 224, 60, 255), ink)
        if cl == "crush":
            for k in range(3):
                ph = (t * 0.55 + k * 0.33) % 1.0
                hx = ax + math.sin(t * 2.0 + k * 2.0) * al * 0.26 + (k - 1) * al * 0.22
                hy = top + al * 0.10 - ph * al * 0.46
                _corazon_peq(d, hx, hy, 13 * (1.0 - ph * 0.4),
                             (255, 130, 175, int(255 * (1.0 - ph * 0.6))), ink)

    # --- lineas de velocidad (huir / correr) ---
    if any(str(pa.get("accion", "")) in ("huir", "correr", "salir") for pa in pos_actores):
        rnd = random.Random(77 + i * 5 + int(t * 12))
        for k in range(11):
            y0 = rnd.uniform(H * 0.30, H * 0.78)
            x0 = 0 if k % 2 == 0 else W
            ll = rnd.uniform(90, 220)
            col = (255, 255, 255, 175) if k % 3 else (26, 20, 38, 150)
            d.line([x0, y0, x0 + (ll if x0 == 0 else -ll), y0 - rnd.uniform(20, 70)], fill=col,
                   width=rnd.choice([6, 8, 10]))

    # --- globos de dialogo ---
    for ln in (E.get("lineas") or []):
        q = ln.get("quien")
        tx = str(ln.get("texto") or "").strip()
        if not q or not tx:
            continue
        a0 = float(ln.get("t0", -99.0))
        dur = float(ln.get("dur", 0.0))
        if i > 0 and t < a0 - 0.02:
            continue
        if not (a0 - 0.02 <= t <= a0 + dur + 0.12):
            continue
        pa = None
        for p in pos_actores:
            if p.get("clave") == q:
                pa = p
                break
        if pa is None:
            continue
        words = tx.split()
        frac = 1.0 if dur <= 0.05 else max(0.0, min(1.0, (t - a0) / max(0.12, dur * 0.92)))
        rev = max(1, int(math.ceil(len(words) * frac)))
        img = _burbuja(tx, q, rev, crush)
        bw, bh = img.size
        ax = float(pa["x"])
        ay = max(170.0, float(pa["y_top"]) + 6.0)
        bx = int(max(16, min(W - bw - 16, ax - bw / 2.0)))
        by = int(max(244, min(452, ay - bh - 42.0)))
        # colita hacia la cabeza del que habla
        tby = by + bh - 8
        if ay > tby - 6:
            tbx = max(bx + 56.0, min(bx + bw - 56.0, ax))
            axc = max(bx + 20.0, min(bx + bw - 20.0, ax))
            d.polygon([(tbx - 28, tby - 6), (tbx + 28, tby - 6), (axc, ay)], fill=(255, 255, 255, 252))
            d.line([(tbx - 28, tby - 6), (axc, ay), (tbx + 28, tby - 6)], fill=ink, width=8, joint="curve")
        age = t - a0
        if age < 0.10:
            k = 0.72 + 0.28 * max(0.0, age / 0.10)
            im2 = img.resize((max(2, int(bw * k)), max(2, int(bh * k))), Image.Resampling.BILINEAR)
            frame.alpha_composite(im2, (int(bx + (bw - im2.width) / 2.0), int(by + bh - im2.height)))
        else:
            frame.alpha_composite(img, (bx, by))

    # --- estallido radial en destellos de impacto ---
    for (te, val) in (E.get("destellos") or []):
        age = t - te
        if 0.0 <= age <= 0.24:
            k = 1.0 - age / 0.24
            cx, cy = W * 0.5, H * 0.44
            rnd = random.Random(303 + i * 11 + int(te * 10))
            for j in range(22):
                ang = j * math.pi * 2.0 / 22.0 + rnd.uniform(-0.08, 0.08)
                r0 = rnd.uniform(150, 210)
                r1 = r0 + rnd.uniform(70, 190) * (0.4 + 0.6 * k)
                d.line([cx + math.cos(ang) * r0, cy + math.sin(ang) * r0,
                        cx + math.cos(ang) * r1, cy + math.sin(ang) * r1],
                       fill=(26, 20, 38, int(210 * k)), width=10)
