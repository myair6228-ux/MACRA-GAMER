# -*- coding: utf-8 -*-
"""
ha_personajes.py - Personajes de las Historias Animadas de MACRA PC.

- Estilo "roblox": PGAMPLEYS y MACRA GAMER como avatares bloque estilo Roblox (cabezota,
  torso y extremidades rectangulares con bisel), con la ropa y colores de las imagenes de
  referencia: chamarra naranja / playera amarilla / pelo rubio parado (PGAMPLEYS) y gorra
  negra con logo / cubrebocas negro-rosa / armadura oscura con nucleo cian / shorts azul
  claro con rosa (MACRA GAMER).
- Estilo "minecraft": los mismos personajes en cubos voxel con texturas pixel art propias
  (cabeza 8x8, torso 8x12, brazos y piernas 4x12), como skin de Minecraft.
- Estilo "sprite": para anime / isla se usan tal cual las imagenes de referencia recortadas.

Los munecos estan articulados (cabeza, torso, brazos, piernas) y se posan por frame con
angulos que salen de la accion (caminar, saltar, asustarse, senalar, huir, celebrar...).
Arte y codigo 100% propios de MACRA (creador: PGAMPLEYS / Yosef Martinez).
"""
import math

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

# ==============================================================================
# PALETAS DE LOS PERSONAJES (tomadas de las imagenes de referencia)
# ==============================================================================

PAL = {
    "pgam": {
        "piel": (248, 201, 143), "piel_s": (228, 172, 118),
        "pelo": (255, 212, 74), "pelo_s": (232, 169, 44), "pelo_b": (176, 118, 30),
        "naranja": (255, 138, 61), "naranja_s": (217, 105, 31), "naranja_b": (150, 72, 26),
        "amarillo": (255, 216, 102), "amarillo_s": (240, 188, 70),
        "marron": (90, 44, 22), "negro": (44, 38, 42), "negro_s": (30, 26, 30),
        "blanco": (246, 242, 236), "rojo": (150, 34, 34), "boca": (94, 44, 36),
    },
    "macra": {
        "piel": (247, 199, 154), "piel_s": (224, 168, 124),
        "pelo": (255, 139, 61), "pelo_s": (214, 104, 38),
        "negro": (26, 26, 32), "gris": (44, 46, 58), "gris_l": (60, 64, 82), "gris_b": (18, 18, 24),
        "cyan": (95, 216, 255), "cyan_l": (211, 248, 255), "cyan_b": (34, 140, 200),
        "rosa": (255, 63, 164), "rosa_l": (255, 138, 200), "rosa_b": (176, 28, 104),
        "azul": (169, 183, 234), "azul_s": (134, 150, 208),
        "oro": (255, 207, 74), "oro_s": (212, 150, 34),
        "blanco": (246, 242, 236), "ojo": (196, 54, 52),
    },
    "crush": {
        "piel": (252, 210, 174), "piel_s": (232, 182, 146),
        "pelo": (74, 44, 86), "pelo_s": (52, 30, 66), "pelo_l": (128, 82, 144),
        "menta": (72, 200, 184), "menta_s": (44, 160, 148), "menta_b": (24, 104, 100),
        "lila": (150, 112, 224), "lila_s": (116, 82, 188), "lila_b": (74, 50, 128),
        "blanco": (248, 244, 248), "rosa": (255, 106, 164), "rosa_l": (255, 176, 206),
        "oro": (255, 214, 102), "ojo": (62, 38, 92), "boca": (196, 74, 96),
    },
}
TINTA = (22, 16, 28, 255)


def _c(col, a=255):
    return (int(col[0]), int(col[1]), int(col[2]), int(a))


def _osc(col, f):
    if f <= 1.0:
        return tuple(max(0, int(c * f)) for c in col[:3])
    return tuple(min(255, int(c + (255 - c) * (f - 1.0))) for c in col[:3])


def _lienzo(w, h):
    return Image.new("RGBA", (max(1, int(round(w))), max(1, int(round(h)))), (0, 0, 0, 0))


def _gradiente_rect(im, box, radio, arriba=34, abajo=44):
    """Sombreado suave (luz arriba, sombra abajo) dentro de un rectangulo redondeado."""
    x0, y0, x1, y1 = [int(round(v)) for v in box]
    w, h = max(1, x1 - x0), max(1, y1 - y0)
    arr = np.zeros((h, w, 4), np.float32)
    ys = np.linspace(0.0, 1.0, h, dtype=np.float32)[:, None]
    al_arriba = np.clip(1.0 - ys * 2.4, 0, 1) * arriba
    al_abajo = np.clip((ys - 0.42) / 0.58, 0, 1) ** 1.3 * abajo
    arr[:, :, :3] = 255.0
    arr[:, :, 3] = al_arriba
    cap_arriba = Image.fromarray(arr.astype(np.uint8), "RGBA")
    arr2 = np.zeros((h, w, 4), np.float32)
    arr2[:, :, :3] = 0.0
    arr2[:, :, 3] = al_abajo
    cap_abajo = Image.fromarray(arr2.astype(np.uint8), "RGBA")
    mask = Image.new("L", (w, h), 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, w - 1, h - 1], radius=int(radio), fill=255)
    cap = Image.alpha_composite(cap_arriba, cap_abajo)
    cap.putalpha(Image.composite(cap.getchannel("A"), Image.new("L", (w, h), 0), mask))
    im.alpha_composite(cap, (x0, y0))


# ==============================================================================
# POSES POR ACCION (angulos de articulaciones)
# ==============================================================================

def _res(t, t0, freq=2.6, dec=7.0):
    """Respuesta de resorte 0 -> 1 con sobrepaso y asentamiento (para t >= t0)."""
    u = t - t0
    if u <= 0.0:
        return 0.0
    return 1.0 - math.exp(-u * dec) * math.cos(2.0 * math.pi * freq * u)


BASE_POSE = {"brazo_izq": 7.0, "brazo_der": 7.0, "pierna_izq": 2.0, "pierna_der": 2.0,
             "pie_izq": 0.0, "pie_der": 0.0, "cabeza": 0.0, "cuerpo": 0.0}


def pose_personaje(accion, t, dur, fase=0.0, lado=0.0, habla=0.0, en_aire=False):
    """Devuelve angulos (grados, 'hacia afuera' positivo) para el muneco en el instante t."""
    p = dict(BASE_POSE)
    a = str(accion or "idle").strip().lower()
    t = float(t)
    dur = max(0.05, float(dur))
    habla = max(0.0, float(habla or 0.0))

    if a in ("idle", "hablar", "quieto", "parado"):
        p["brazo_izq"] = 7.0 + 2.2 * math.sin(2 * math.pi * 0.3 * t + fase) + 13.0 * habla
        p["brazo_der"] = 7.0 + 2.2 * math.sin(2 * math.pi * 0.3 * t + fase + 1.2) + 13.0 * habla
        p["cabeza"] = 2.2 * math.sin(2 * math.pi * 0.3 * t + fase * 0.7)

    elif a in ("aparecer", "pop"):
        k = math.exp(-t * 4.2)
        p["brazo_izq"] = max(3.0, 8.0 + 72.0 * k * math.cos(2 * math.pi * 2.0 * t))
        p["brazo_der"] = max(3.0, 8.0 + 72.0 * k * math.cos(2 * math.pi * 2.0 * t + 0.35))
        p["pierna_izq"] = max(1.0, 2.0 + 16.0 * k * math.cos(2 * math.pi * 2.0 * t))
        p["pierna_der"] = max(1.0, 2.0 + 16.0 * k * math.cos(2 * math.pi * 2.0 * t + 0.35))
        p["cabeza"] = 5.0 * k * math.cos(2 * math.pi * 2.0 * t)

    elif a in ("entrar", "caminar", "caminando", "llegar"):
        if a == "entrar":
            # deja de caminar cuando llega al centro
            u = min(1.0, max(0.0, (t - 0.40) / 0.26))
            env = 1.0 - (u * u * (3 - 2 * u))
        else:
            env = 1.0
        sw = math.sin(2 * math.pi * 2.8 * t + fase)
        p["pi"] = sw
        p["brazo_izq"] = 8.0 + (-24.0 * sw) * env + 8.0 * habla * (1.0 - env)
        p["brazo_der"] = 8.0 + (24.0 * sw) * env + 8.0 * habla * (1.0 - env)
        p["pierna_izq"] = 2.0 + (17.0 * sw) * env
        p["pierna_der"] = 2.0 + (-17.0 * sw) * env
        p["pie_izq"] = max(0.0, sw) * 0.09 * env
        p["pie_der"] = max(0.0, -sw) * 0.09 * env
        p["cuerpo"] = 3.5 * env
        p["cabeza"] = 2.0 * math.sin(2 * math.pi * 2.8 * t + fase)

    elif a in ("entrar_salto", "caer", "aterrizar", "cae"):
        if en_aire:
            p["brazo_izq"] = 138.0 + 9.0 * math.sin(2 * math.pi * 3.2 * t + fase)
            p["brazo_der"] = 138.0 + 9.0 * math.sin(2 * math.pi * 3.2 * t + fase + 0.5)
            p["pierna_izq"] = 10.0
            p["pierna_der"] = 10.0
            p["pie_izq"] = 0.05
            p["pie_der"] = 0.05
            p["cabeza"] = -4.0
        else:
            p["brazo_izq"] = 9.0 + 6.0 * habla
            p["brazo_der"] = 9.0 + 6.0 * habla
            p["pierna_izq"] = 5.0
            p["pierna_der"] = 5.0

    elif a in ("salto", "saltar", "brincar"):
        if en_aire:
            p["brazo_izq"] = 128.0 + 12.0 * math.sin(2 * math.pi * 2.4 * t + fase)
            p["brazo_der"] = 128.0 + 12.0 * math.sin(2 * math.pi * 2.4 * t + fase + 0.6)
            p["pierna_izq"] = 13.0
            p["pierna_der"] = 6.0
            p["pie_izq"] = 0.06
            p["pie_der"] = 0.03
            p["cabeza"] = -3.0
        elif t < 0.22:
            # agacharse antes de saltar
            k = math.sin(math.pi * min(1.0, t / 0.22))
            p["brazo_izq"] = 7.0 - 3.0 * k
            p["brazo_der"] = 7.0 - 3.0 * k
            p["pierna_izq"] = 8.0 * k
            p["pierna_der"] = 8.0 * k
        else:
            p["brazo_izq"] = 9.0 + 6.0 * habla
            p["brazo_der"] = 9.0 + 6.0 * habla
            p["pierna_izq"] = 5.0
            p["pierna_der"] = 5.0

    elif a in ("temblar", "temblor"):
        t0 = max(0.05, dur * 0.1)
        amp = min(1.0, max(0.0, (t - t0) / 0.16)) if t >= t0 else 0.0
        p["brazo_izq"] = 7.0 + 22.0 * amp + 3.0 * math.sin(2 * math.pi * 9.0 * t + fase) * amp
        p["brazo_der"] = 7.0 + 22.0 * amp + 3.0 * math.sin(2 * math.pi * 9.0 * t + fase + 1.3) * amp
        p["pierna_izq"] = 2.0 + 4.0 * amp
        p["pierna_der"] = 2.0 + 4.0 * amp
        p["cabeza"] = 3.2 * math.sin(2 * math.pi * 11.0 * t + fase) * amp
        p["cuerpo"] = 1.2 * math.sin(2 * math.pi * 8.0 * t + fase) * amp

    elif a in ("asustado", "susto", "shock"):
        t0 = max(0.16, min(0.36, dur * 0.1))
        if t >= t0:
            r = _res(t, t0, 2.5, 7.5)
            p["brazo_izq"] = min(168.0, 8.0 + 130.0 * r + 6.0 * math.sin(2 * math.pi * 6 * t))
            p["brazo_der"] = min(168.0, 8.0 + 130.0 * r + 6.0 * math.sin(2 * math.pi * 6 * t + 0.8))
            p["pierna_izq"] = min(20.0, 2.0 + 12.0 * r)
            p["pierna_der"] = min(20.0, 2.0 + 12.0 * r)
            p["cabeza"] = 5.0

    elif a in ("senalar", "apuntar"):
        t0 = max(0.08, min(0.3, dur * 0.08))
        r = _res(t, t0, 2.8, 10.0)
        ang = min(104.0, 8.0 + 82.0 * r + 4.0 * math.sin(2 * math.pi * 2.3 * t)) if t >= t0 else 8.0
        if lado < 0:
            p["brazo_izq"] = ang
            p["brazo_der"] = 7.0 + 4.0 * habla
        else:
            p["brazo_der"] = ang
            p["brazo_izq"] = 7.0 + 4.0 * habla
        p["cabeza"] = 3.5 if t >= t0 else 0.0

    elif a in ("huir", "correr", "salir"):
        t0 = max(0.3, dur * 0.42)
        env = min(1.0, max(0.0, (t - t0 + 0.10) / 0.18))
        sw = math.sin(2 * math.pi * 4.3 * t + fase)
        p["brazo_izq"] = 10.0 + 10.0 * env + (-42.0 * sw) * env
        p["brazo_der"] = 10.0 + 10.0 * env + (42.0 * sw) * env
        p["pierna_izq"] = 3.0 + (24.0 * sw) * env
        p["pierna_der"] = 3.0 + (-24.0 * sw) * env
        p["pie_izq"] = max(0.0, sw) * 0.13 * env
        p["pie_der"] = max(0.0, -sw) * 0.13 * env
        p["cuerpo"] = 9.0 * env
        p["cabeza"] = -5.0 * env

    elif a in ("flotar", "volar"):
        p["brazo_izq"] = 30.0 + 7.0 * math.sin(2 * math.pi * 0.6 * t + fase)
        p["brazo_der"] = 30.0 + 7.0 * math.sin(2 * math.pi * 0.6 * t + fase + 1.4)
        p["pierna_izq"] = 8.0 + 3.0 * math.sin(2 * math.pi * 0.5 * t + fase)
        p["pierna_der"] = 8.0 + 3.0 * math.sin(2 * math.pi * 0.5 * t + fase + 0.9)
        p["cabeza"] = 3.0 * math.sin(2 * math.pi * 0.45 * t + fase)

    elif a in ("agacharse", "esconderse"):
        t0 = max(0.06, dur * 0.1)
        r = max(0.0, min(1.2, _res(t, t0, 3.0, 9.0))) if t >= t0 else 0.0
        p["brazo_izq"] = 8.0 + 16.0 * r
        p["brazo_der"] = 8.0 + 16.0 * r
        p["pierna_izq"] = 2.0 + 12.0 * r
        p["pierna_der"] = 2.0 + 12.0 * r
        p["cabeza"] = 4.0 * r

    elif a == "glitch":
        p["brazo_izq"] = 30.0 + 7.0 * math.sin(2 * math.pi * 9.0 * t + fase)
        p["brazo_der"] = 30.0 + 7.0 * math.sin(2 * math.pi * 9.0 * t + fase + 2.1)
        p["pierna_izq"] = 4.0
        p["pierna_der"] = 4.0
        p["cabeza"] = 3.0 * math.sin(2 * math.pi * 10.0 * t + fase)

    elif a in ("celebrar", "festejar"):
        p["brazo_izq"] = 138.0 + 22.0 * math.sin(2 * math.pi * 2.2 * t + fase)
        p["brazo_der"] = 138.0 + 22.0 * math.sin(2 * math.pi * 2.2 * t + fase + 1.6)
        p["pierna_izq"] = 4.0 + 4.0 * math.sin(2 * math.pi * 2.2 * t + fase)
        p["pierna_der"] = 4.0 - 4.0 * math.sin(2 * math.pi * 2.2 * t + fase)
        p["cabeza"] = 3.0 * math.sin(2 * math.pi * 1.1 * t + fase)
    return p


# ==============================================================================
# COMPOSICION: pegar una parte rotada alrededor de su pivote
# ==============================================================================

def _pegar_rotado(dest, parte, ang_pil, pivote, destino):
    """Pega `parte` (RGBA) rotada ang_pil grados CCW alrededor de `pivote` (px dentro de
    la parte) de modo que ese pivote caiga en `destino` (px dentro de dest)."""
    if parte is None:
        return
    w, h = parte.size
    px, py = pivote
    ox, oy = float(destino[0]), float(destino[1])
    if abs(ang_pil) < 0.05:
        x, y = int(round(ox - px)), int(round(oy - py))
        _pegar(dest, parte, x, y)
        return
    rot = parte.rotate(ang_pil, resample=Image.Resampling.BICUBIC, expand=True)
    rw, rh = rot.size
    a = math.radians(ang_pil)
    dx, dy = px - w / 2.0, py - h / 2.0
    rx = dx * math.cos(a) + dy * math.sin(a)
    ry = -dx * math.sin(a) + dy * math.cos(a)
    x = int(round(ox - (rw / 2.0 + rx)))
    y = int(round(oy - (rh / 2.0 + ry)))
    _pegar(dest, rot, x, y)


def _pegar(dest, img, x, y):
    """alpha_composite tolerante a coordenadas fuera de rango."""
    W, H = dest.size
    if x >= W or y >= H or x + img.width <= 0 or y + img.height <= 0:
        return
    if x < 0 or y < 0 or x + img.width > W or y + img.height > H:
        x0, y0 = max(0, x), max(0, y)
        x1, y1 = min(W, x + img.width), min(H, y + img.height)
        img = img.crop((x0 - x, y0 - y, x1 - x, y1 - y))
        x, y = x0, y0
        dest.alpha_composite(img, (x, y))
    else:
        dest.alpha_composite(img, (int(x), int(y)))


# ==============================================================================
# MUNECO (rig) GENERICO
# ==============================================================================

class Muneco:
    """Partes canonicas + geometria del rig de un personaje bloque."""

    def __init__(self, estilo, clave):
        self.estilo = estilo
        self.clave = clave
        self.partes = {}
        self.can_w = self.can_h = 1
        self.origen = (0.0, 0.0)   # pies (centro-abajo) en px canonicos
        self.alto = 1.0            # altura util (cabeza a pies) en px canonicos
        self.geo = {}              # pivotes y destinos canonicos de cada articulacion
        self._esc = None           # cache de partes escaladas (k, {nombre: img})


# ==============================================================================
# UTILIDADES DE DIBUJO
# ==============================================================================

def _panel(w, h, col, radio=18, borde=5, grad=True, arriba=30, abajo=44):
    w, h = int(round(w)), int(round(h))
    im = _lienzo(w, h)
    d = ImageDraw.Draw(im)
    b = max(1, int(borde))
    d.rounded_rectangle([b / 2.0, b / 2.0, w - 1 - b / 2.0, h - 1 - b / 2.0], radius=int(radio),
                        fill=_c(col), outline=TINTA, width=b)
    if grad:
        _gradiente_rect(im, (b, b, w - b, h - b), radio=max(1, radio - b // 2), arriba=arriba, abajo=abajo)
    return im


def _brillo(im, cx, cy, r, col, alpha=150, blur=10):
    cap = Image.new("RGBA", im.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(cap)
    d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=_c(col, alpha))
    cap = cap.filter(ImageFilter.GaussianBlur(max(1, blur)))
    im.alpha_composite(cap)


def _linea(d, pts, col, w=4, alpha=255):
    d.line(pts, fill=_c(col, alpha), width=int(w), joint="curve")


# ==============================================================================
# ROBLOX: AVATARES BLOQUE (PGAMPLEYS y MACRA GAMER)
# ==============================================================================

U = 150
ROB_CAN_W, ROB_CAN_H = 8 * U, int(6.6 * U)      # 1200 x 990
ROB_ORIGEN = (4 * U, 6.2 * U)                    # pies: (600, 930)


def _roblox_pierna_pgam():
    P = PAL["pgam"]
    im = _panel(150, 300, P["negro"], radio=20)
    d = ImageDraw.Draw(im)
    # pliegues del pants
    _linea(d, [(112, 40), (116, 130), (112, 225)], P["negro_s"], 5, 200)
    _linea(d, [(44, 60), (48, 150)], P["negro_s"], 4, 120)
    # tenis naranja con puntera blanca
    d.rounded_rectangle([7, 232, 143, 295], radius=26, fill=_c(P["naranja"]), outline=TINTA, width=5)
    _gradiente_rect(im, (12, 238, 138, 290), 22, 26, 34)
    d.rounded_rectangle([10, 240, 72, 282], radius=18, fill=_c(P["blanco"]), outline=TINTA, width=4)
    d.rounded_rectangle([10, 276, 141, 296], radius=9, fill=_c(P["blanco"]), outline=TINTA, width=4)
    _linea(d, [(86, 252), (118, 252)], P["blanco"], 4)
    _linea(d, [(90, 264), (122, 264)], P["blanco"], 4)
    return im


def _roblox_brazo_pgam():
    P = PAL["pgam"]
    im = _panel(150, 300, P["naranja"], radio=22)
    d = ImageDraw.Draw(im)
    # costuras de la chamarra acolchada
    for y in (92, 158):
        d.rounded_rectangle([9, y, 141, y + 7], radius=3, fill=_c(P["naranja_s"], 210))
        _linea(d, [(14, y + 2), (136, y + 2)], _osc(P["naranja"], 1.25), 2, 110)
    _linea(d, [(128, 26), (130, 90)], P["naranja_s"], 4, 160)
    # puño oscuro
    d.rounded_rectangle([12, 204, 138, 246], radius=14, fill=_c(P["marron"]), outline=TINTA, width=5)
    # mano
    d.rounded_rectangle([24, 238, 126, 290], radius=24, fill=_c(P["piel_s"]), outline=TINTA, width=5)
    _gradiente_rect(im, (28, 242, 122, 286), 22, 22, 30)
    d.rounded_rectangle([34, 246, 50, 272], radius=8, fill=_c(P["piel"], 190))
    return im


def _roblox_torso_pgam():
    P = PAL["pgam"]
    im = _panel(300, 300, P["naranja"], radio=28)
    d = ImageDraw.Draw(im)
    # costuras horizontales del acolchado (lado izquierdo y derecho)
    for y in (92, 148, 204, 254):
        for x0, x1 in ((10, 104), (196, 290)):
            d.rounded_rectangle([x0, y, x1, y + 7], radius=3, fill=_c(P["naranja_s"], 215))
    # playera amarilla al centro
    d.rounded_rectangle([106, 44, 194, 290], radius=12, fill=_c(P["amarillo"]), outline=_c(P["naranja_b"]), width=5)
    _gradiente_rect(im, (110, 50, 190, 286), 10, 26, 36)
    # cuello oscuro en V
    d.polygon([(104, 6), (196, 6), (176, 52), (150, 76), (124, 52)], fill=_c(P["marron"]), outline=TINTA)
    _linea(d, [(106, 8), (124, 52), (150, 76), (176, 52), (194, 8)], TINTA, 5)
    # cierre / bordes de la chamarra
    _linea(d, [(104, 60), (104, 286)], P["naranja_b"], 4, 220)
    _linea(d, [(196, 60), (196, 286)], P["naranja_b"], 4, 220)
    # bolsillos
    _linea(d, [(30, 196), (76, 212)], P["naranja_b"], 5, 220)
    _linea(d, [(270, 196), (224, 212)], P["naranja_b"], 5, 220)
    d.rounded_rectangle([18, 270, 282, 290], radius=8, fill=_c(P["naranja_s"], 170))
    # parche oscuro en el pecho (como la referencia)
    d.rounded_rectangle([222, 104, 268, 140], radius=8, fill=_c((44, 38, 40)), outline=TINTA, width=4)
    for i in range(2):
        for j in range(2):
            d.rectangle([230 + i * 16, 113 + j * 12, 240 + i * 16, 121 + j * 12], fill=_c(P["blanco"]))
    # botones
    for y in (86, 148):
        d.ellipse([98, y, 110, y + 12], fill=_c(P["marron"]), outline=TINTA, width=2)
    return im


def _roblox_cabeza_pgam():
    P = PAL["pgam"]
    W0, H0 = 270, 262
    im = _lienzo(W0, H0)
    bx, by, bw, bh = 34, 78, 202, 180
    # --- bloque de cabeza
    cab = _panel(bw, bh, P["piel"], radio=44)
    im.alpha_composite(cab, (bx, by))
    d = ImageDraw.Draw(im)
    # orejas laterales pequenas
    for ex in (bx - 10, bx + bw - 8):
        d.rounded_rectangle([ex, by + 74, ex + 18, by + 114], radius=8, fill=_c(P["piel_s"]), outline=TINTA, width=4)
    # ojos rojos
    for cx in (bx + 62, bx + bw - 62):
        cy = by + 92
        d.ellipse([cx - 13, cy - 20, cx + 13, cy + 20], fill=_c(P["rojo"]), outline=TINTA, width=4)
        d.ellipse([cx - 8, cy - 12, cx + 6, cy + 8], fill=_c((92, 18, 26)))
        d.ellipse([cx - 8, cy - 14, cx - 1, cy - 7], fill=_c(P["blanco"]))
        # ceja rubia inclinada
        sg = -1 if cx < bx + bw / 2 else 1
        d.line([(cx - 20 * sg if False else cx - 20, cy - 34 - 4 * sg * 0), (cx + 20, cy - 40)], fill=_c(P["pelo_b"]), width=6)
        draw_pts = [(cx - 22, cy - 30 + (5 if sg < 0 else -1)), (cx + 22, cy - 30 + (-1 if sg < 0 else 5))]
        _linea(d, draw_pts, P["pelo_b"], 6)
    # boca con colmillo
    _linea(d, [(bx + 78, by + 140), (bx + 104, by + 148), (bx + 128, by + 138)], P["boca"], 5)
    d.polygon([(bx + 114, by + 145), (bx + 126, by + 142), (bx + 122, by + 156)], fill=_c(P["blanco"]), outline=TINTA)
    # --- pelo rubio parado (spikes traseros, luego casquete, luego flequillo)
    base_y = by + 34
    traseros = [(30, 54, 26, -20), (222, 60, 26, 20)]
    for x, h, hw, tilt in traseros:
        d.polygon([(x - hw, base_y + 46), (x + tilt, base_y - h), (x + hw, base_y + 46)],
                  fill=_c(P["pelo_s"]), outline=TINTA)
    delanteros = [(58, 62, 30, -14), (96, 92, 32, -6), (136, 104, 34, 2), (176, 90, 32, 10), (212, 64, 28, 18)]
    for x, h, hw, tilt in delanteros:
        d.polygon([(x - hw, base_y + 40), (x + tilt, base_y - h), (x + hw, base_y + 40)],
                  fill=_c(P["pelo"]), outline=TINTA)
    # casquete de pelo
    d.rounded_rectangle([bx - 4, base_y - 6, bx + bw + 4, base_y + 64], radius=40, fill=_c(P["pelo"]), outline=TINTA, width=5)
    _gradiente_rect(im, (bx + 4, base_y, bx + bw - 4, base_y + 56), 34, 34, 26)
    # flequillo en picos sobre la frente
    for x, h, hw in ((bx + 30, 34, 26), (bx + 74, 42, 26), (bx + 118, 30, 24), (bx + 160, 40, 26)):
        yb = base_y + 56
        d.polygon([(x - hw, yb), (x + 4, yb + h), (x + hw, yb)], fill=_c(P["pelo"]), outline=TINTA)
    # lineas de brillo en el pelo
    for x, h, hw, tilt in delanteros:
        _linea(d, [(x + tilt * 0.4, base_y - h + 26), (x + tilt * 0.1 + 6, base_y + 8)], P["pelo_s"], 5, 190)
    d.arc([bx + 26, base_y + 6, bx + 120, base_y + 60], 200, 280, fill=_c(P["pelo_s"]), width=5)
    return im


def _roblox_pierna_macra():
    P = PAL["macra"]
    im = _panel(150, 300, P["gris"], radio=18)
    d = ImageDraw.Draw(im)
    # legging oscuro con brillo
    d.rounded_rectangle([14, 60, 136, 250], radius=14, fill=_c((38, 40, 54)), outline=TINTA, width=4)
    _linea(d, [(104, 80), (108, 220)], (66, 70, 92), 5, 170)
    # bandas rosas en la rodilla
    d.polygon([(30, 126), (48, 118), (112, 152), (96, 162)], fill=_c(P["rosa"]))
    d.polygon([(44, 158), (60, 150), (112, 180), (98, 188)], fill=_c(P["rosa_l"]))
    # detallitos blancos (como la referencia)
    for (x, y) in ((78, 196), (90, 204), (84, 212)):
        _linea(d, [(x - 5, y), (x + 5, y)], P["blanco"], 3, 210)
        _linea(d, [(x, y - 5), (x, y + 5)], P["blanco"], 3, 210)
    # short azul claro encima
    d.rounded_rectangle([3, 4, 147, 236], radius=20, fill=_c(P["azul"]), outline=TINTA, width=5)
    _gradiente_rect(im, (8, 9, 142, 232), 17, 32, 40)
    # franja rosa y ruedo oscuro del short
    d.rectangle([10, 176, 140, 190], fill=_c(P["rosa"]))
    d.rectangle([10, 190, 140, 200], fill=_c(P["rosa_l"], 230))
    d.rounded_rectangle([6, 200, 144, 234], radius=12, fill=_c(P["negro"]), outline=TINTA, width=4)
    _linea(d, [(24, 212), (126, 212)], P["gris_l"], 4, 200)
    # bolsillo lateral
    d.rounded_rectangle([14, 32, 46, 78], radius=8, fill=_c(P["azul_s"]), outline=TINTA, width=3)
    # bota
    d.rounded_rectangle([8, 262, 142, 297], radius=14, fill=_c(P["gris_l"]), outline=TINTA, width=5)
    d.rectangle([16, 272, 134, 280], fill=_c(P["gris_b"]))
    _linea(d, [(34, 262), (34, 286)], P["negro"], 4, 160)
    return im


def _roblox_brazo_macra():
    P = PAL["macra"]
    im = _lienzo(150, 300)
    d = ImageDraw.Draw(im)
    # hombrera
    hom = _panel(146, 76, P["gris_l"], radio=24)
    im.alpha_composite(hom, (3, 4))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle([104, 24, 132, 60], radius=8, fill=_c(P["cyan"]), outline=TINTA, width=3)
    d.rounded_rectangle([110, 30, 124, 46], radius=5, fill=_c(P["cyan_l"]))
    # manga
    d.rounded_rectangle([18, 62, 132, 240], radius=16, fill=_c(P["gris"]), outline=TINTA, width=5)
    _gradiente_rect(im, (22, 68, 128, 236), 13, 26, 40)
    _linea(d, [(112, 80), (114, 220)], P["gris_l"], 4, 170)
    # placa de antebrazo
    d.rounded_rectangle([24, 168, 126, 228], radius=14, fill=_c(P["gris_l"]), outline=TINTA, width=4)
    d.rectangle([38, 180, 112, 188], fill=_c(P["cyan"], 210))
    _linea(d, [(40, 206), (110, 206)], P["negro"], 4, 130)
    # guante
    d.rounded_rectangle([16, 226, 134, 294], radius=24, fill=_c(P["negro"]), outline=TINTA, width=5)
    for kx in (40, 72, 104):
        d.rounded_rectangle([kx, 242, kx + 20, 258], radius=6, fill=_c(P["gris_l"]))
    d.rounded_rectangle([24, 264, 126, 276], radius=6, fill=_c(P["gris"], 200))
    return im


def _roblox_torso_macra():
    P = PAL["macra"]
    im = _panel(300, 300, P["negro"], radio=26)
    d = ImageDraw.Draw(im)
    # placa pectoral
    d.polygon([(46, 18), (254, 18), (278, 108), (236, 190), (64, 190), (22, 108)],
              fill=_c(P["gris"]), outline=TINTA)
    _gradiente_rect(im, (40, 26, 260, 180), 20, 34, 30)
    d.polygon([(62, 30), (238, 30), (252, 84), (210, 74), (150, 50), (90, 74), (48, 84)], fill=_c(P["gris_l"], 210))
    _linea(d, [(46, 18), (22, 108), (64, 190), (236, 190), (278, 108), (254, 18)], TINTA, 5)
    # lineas de placa
    _linea(d, [(84, 130), (150, 158), (216, 130)], P["negro"], 5, 190)
    _linea(d, [(70, 160), (150, 184), (230, 160)], P["negro"], 4, 150)
    # tiras cyan laterales
    d.rounded_rectangle([34, 106, 48, 158], radius=7, fill=_c(P["cyan"]), outline=TINTA, width=3)
    d.rounded_rectangle([252, 106, 266, 158], radius=7, fill=_c(P["cyan"]), outline=TINTA, width=3)
    # nucleo cian con brillo
    _brillo(im, 150, 98, 40, P["cyan"], alpha=120, blur=14)
    d = ImageDraw.Draw(im)
    d.polygon([(150, 62), (182, 98), (150, 134), (118, 98)], fill=_c(P["cyan_b"]), outline=TINTA)
    d.polygon([(150, 70), (174, 98), (150, 126), (126, 98)], fill=_c(P["cyan"]))
    d.polygon([(150, 82), (164, 98), (150, 114), (136, 98)], fill=_c(P["cyan_l"]))
    # placas abdominales
    for i, y in enumerate((200, 232, 262)):
        w = 104 - i * 8
        d.rounded_rectangle([150 - w, y, 150 - 8, y + 26], radius=8, fill=_c(P["gris"]), outline=TINTA, width=4)
        d.rounded_rectangle([150 + 8, y, 150 + w, y + 26], radius=8, fill=_c(P["gris"]), outline=TINTA, width=4)
    # cinturon con broche y banda rosa
    d.rounded_rectangle([8, 284, 292, 298], radius=6, fill=_c(P["negro"]))
    d.polygon([(20, 206), (64, 180), (84, 190), (34, 226)], fill=_c(P["rosa"]))
    d.polygon([(44, 232), (78, 206)], fill=_c(P["rosa_l"]), width=8)
    d.ellipse([132, 268, 168, 300], fill=_c(P["gris_l"]), outline=TINTA, width=5)
    d.ellipse([142, 278, 158, 294], fill=_c(P["rosa"]))
    return im


def _roblox_cabeza_macra():
    P = PAL["macra"]
    W0, H0 = 270, 262
    im = _lienzo(W0, H0)
    bx, by, bw, bh = 34, 78, 202, 180
    # pelo naranja asomando a los lados
    d = ImageDraw.Draw(im)
    d.polygon([(bx - 8, by + 38), (bx + 30, by + 30), (bx + 22, by + 74), (bx - 4, by + 96), (bx - 14, by + 62)],
              fill=_c(P["pelo"]), outline=TINTA)
    d.polygon([(bx + bw + 8, by + 38), (bx + bw - 30, by + 30), (bx + bw - 22, by + 74), (bx + bw + 4, by + 96), (bx + bw + 14, by + 62)],
              fill=_c(P["pelo"]), outline=TINTA)
    # bloque de cabeza
    cab = _panel(bw, bh, P["piel"], radio=44)
    im.alpha_composite(cab, (bx, by))
    d = ImageDraw.Draw(im)
    # ojos coloridos y cejas
    for cx in (bx + 66, bx + bw - 66):
        cy = by + 64
        d.polygon([(cx - 20, cy + 2), (cx - 2, cy - 12), (cx + 18, cy + 2), (cx, cy + 12)], fill=_c(P["ojo"]), outline=TINTA)
        d.ellipse([cx - 6, cy - 6, cx + 6, cy + 6], fill=_c(P["negro"]))
        d.ellipse([cx - 5, cy - 7, cx + 1, cy - 1], fill=_c(P["blanco"]))
        _linea(d, [(cx - 22, cy - 20), (cx + 20, cy - 16)], P["pelo_s"], 6)
    # cubrebocas negro con dientes rosa
    d.rounded_rectangle([bx - 2, by + 96, bx + bw + 2, by + bh - 2], radius=34, fill=_c(P["negro"]), outline=TINTA, width=5)
    _gradiente_rect(im, (bx + 6, by + 102, bx + bw - 6, by + bh - 8), 28, 22, 40)
    for k in range(5):
        x0 = bx + 18 + k * 35
        d.polygon([(x0, by + 100), (x0 + 26, by + 100), (x0 + 13, by + 126)], fill=_c(P["rosa"]), outline=TINTA)
    d.polygon([(bx + 28, by + 160), (bx + 58, by + 140), (bx + 66, by + 152), (bx + 38, by + 172)], fill=_c(P["rosa_l"]))
    d.polygon([(bx + 124, by + 150), (bx + 166, by + 126), (bx + 172, by + 140), (bx + 132, by + 164)], fill=_c(P["rosa"]))
    _linea(d, [(bx + 16, by + 118), (bx + 16, by + 166)], (52, 52, 62), 4)
    _linea(d, [(bx + bw - 16, by + 118), (bx + bw - 16, by + 166)], (52, 52, 62), 4)
    # gorra negra con visera y logo dorado
    d.rounded_rectangle([bx + 2, by - 44, bx + bw - 2, by + 30], radius=46, fill=_c(P["negro"]), outline=TINTA, width=5)
    _gradiente_rect(im, (bx + 8, by - 38, bx + bw - 8, by + 24), 40, 34, 26)
    d.ellipse([bx + bw // 2 - 9, by - 52, bx + bw // 2 + 9, by - 36], fill=_c(P["gris_l"]), outline=TINTA, width=4)
    # visera
    d.rounded_rectangle([bx - 14, by + 14, bx + bw + 14, by + 46], radius=20, fill=_c(P["gris"]), outline=TINTA, width=5)
    _linea(d, [(bx + 10, by + 30), (bx + bw - 10, by + 30)], P["negro"], 5, 170)
    # logo R dorado
    try:
        f = ImageFont.truetype("C:/Windows/Fonts/ariblk.ttf", 46)
    except Exception:
        f = ImageFont.load_default()
    d.text((bx + bw // 2, by - 4), "R", font=f, fill=_c(P["oro"]), anchor="mm", stroke_width=5, stroke_fill=_c(P["gris_b"]))
    d.ellipse([bx + bw // 2 - 30, by - 32, bx + bw // 2 - 20, by - 22], fill=_c(P["oro"]))
    d.ellipse([bx + bw // 2 + 20, by - 32, bx + bw // 2 + 30, by - 22], fill=_c(P["oro"]))
    return im


def _roblox_pierna_crush():
    P = PAL["crush"]
    im = _panel(150, 300, P["piel"], radio=20)
    d = ImageDraw.Draw(im)
    # calceta blanca arriba de la rodilla
    d.rounded_rectangle([5, 92, 145, 246], radius=18, fill=_c(P["blanco"]), outline=TINTA, width=5)
    _gradiente_rect(im, (10, 98, 140, 240), 16, 26, 30)
    d = ImageDraw.Draw(im)
    d.rounded_rectangle([5, 92, 145, 112], radius=14, fill=_c(P["menta"]), outline=TINTA, width=4)
    # tenis lila con suela blanca
    d.rounded_rectangle([7, 228, 143, 295], radius=26, fill=_c(P["lila"]), outline=TINTA, width=5)
    _gradiente_rect(im, (12, 234, 138, 290), 22, 26, 32)
    d = ImageDraw.Draw(im)
    d.rounded_rectangle([10, 276, 141, 296], radius=9, fill=_c(P["blanco"]), outline=TINTA, width=4)
    for y in (244, 256, 268):
        _linea(d, [(58, y), (114, y + 4)], P["blanco"], 4)
    d.ellipse([104, 238, 126, 254], fill=_c(P["rosa"]), outline=TINTA, width=3)
    return im


def _roblox_brazo_crush():
    P = PAL["crush"]
    im = _panel(150, 300, P["menta"], radio=24)
    d = ImageDraw.Draw(im)
    # costuras y bolsillo de la hoodie
    _linea(d, [(126, 28), (128, 190)], P["menta_s"], 4, 180)
    d.rounded_rectangle([22, 112, 128, 190], radius=14, outline=_c(P["menta_b"], 190), width=5)
    # puño blanco
    d.rounded_rectangle([10, 200, 140, 242], radius=14, fill=_c(P["blanco"]), outline=TINTA, width=5)
    # mano
    d.rounded_rectangle([24, 236, 126, 290], radius=24, fill=_c(P["piel_s"]), outline=TINTA, width=5)
    _gradiente_rect(im, (28, 240, 122, 286), 22, 22, 30)
    # corazoncito en la manga
    hx, hy, hs = 72, 56, 22
    d.ellipse([hx - hs, hy - hs * 0.5, hx, hy + hs * 0.5], fill=_c(P["rosa"]), outline=TINTA, width=3)
    d.ellipse([hx, hy - hs * 0.5, hx + hs, hy + hs * 0.5], fill=_c(P["rosa"]), outline=TINTA, width=3)
    d.polygon([(hx - hs + 2, hy + hs * 0.25), (hx + hs - 2, hy + hs * 0.25), (hx, hy + hs * 1.25)],
              fill=_c(P["rosa"]), outline=TINTA)
    return im


def _roblox_torso_crush():
    P = PAL["crush"]
    im = _panel(300, 300, P["menta"], radio=28)
    d = ImageDraw.Draw(im)
    # bolsillo canguro
    d.rounded_rectangle([62, 168, 238, 276], radius=22, outline=_c(P["menta_b"], 210), width=6)
    _linea(d, [(150, 174), (150, 270)], P["menta_s"], 4, 150)
    # cordones blancos
    for x0, x1 in ((108, 96), (192, 204)):
        d.line([(x0, 44), (x1, 120)], fill=_c(P["blanco"]), width=7)
        d.ellipse([x1 - 8, 116, x1 + 8, 132], fill=_c(P["blanco"]), outline=TINTA, width=3)
    # capucha blanca al cuello
    d.rounded_rectangle([78, 0, 222, 58], radius=26, fill=_c(P["blanco"]), outline=TINTA, width=5)
    d.rounded_rectangle([104, 14, 196, 56], radius=18, fill=_c(P["piel_s"]), outline=TINTA, width=4)
    # corazon grande al pecho
    _brillo(im, 150, 108, 42, P["rosa"], alpha=90, blur=10)
    d = ImageDraw.Draw(im, "RGBA")
    hx, hy, hs = 150, 104, 34
    d.ellipse([hx - hs, hy - hs * 0.55, hx, hy + hs * 0.55], fill=_c(P["rosa"]), outline=TINTA, width=4)
    d.ellipse([hx, hy - hs * 0.55, hx + hs, hy + hs * 0.55], fill=_c(P["rosa"]), outline=TINTA, width=4)
    d.polygon([(hx - hs + 3, hy + hs * 0.25), (hx + hs - 3, hy + hs * 0.25), (hx, hy + hs * 1.3)],
              fill=_c(P["rosa"]), outline=TINTA)
    d.ellipse([hx - 16, hy - 14, hx - 4, hy - 4], fill=_c(P["rosa_l"], 230))
    # cintura de la hoodie
    d.rounded_rectangle([10, 272, 290, 292], radius=10, fill=_c(P["menta_s"]), outline=TINTA, width=4)
    return im


def _roblox_cabeza_crush():
    P = PAL["crush"]
    W0, H0 = 270, 262
    im = _lienzo(W0, H0)
    d = ImageDraw.Draw(im)
    # pelo largo oscuro cayendo a los lados (detras de la cabeza)
    for (x0, x1, y1) in ((8, 62, 258), (208, 262, 258)):
        d.rounded_rectangle([x0, 96, x1, y1], radius=26, fill=_c(P["pelo_s"]), outline=TINTA, width=5)
        d.rounded_rectangle([x0 + 8, 104, x1 - 8, y1 - 14], radius=18, fill=_c(P["pelo"]), outline=TINTA, width=3)
        _linea(d, [(x0 + 18, 132), (x0 + 20, y1 - 36)], P["pelo_l"], 5, 170)
    bx, by, bw, bh = 34, 78, 202, 180
    cab = _panel(bw, bh, P["piel"], radio=44)
    im.alpha_composite(cab, (bx, by))
    d = ImageDraw.Draw(im)
    # orejas
    for ex in (bx - 10, bx + bw - 8):
        d.rounded_rectangle([ex, by + 78, ex + 18, by + 116], radius=8, fill=_c(P["piel_s"]), outline=TINTA, width=4)
    # ojos grandes con pestañas
    for cx in (bx + 62, bx + bw - 62):
        cy = by + 96
        d.ellipse([cx - 15, cy - 23, cx + 15, cy + 23], fill=_c(P["ojo"]), outline=TINTA, width=4)
        d.ellipse([cx - 10, cy - 15, cx + 4, cy + 5], fill=_c((30, 16, 52)))
        d.ellipse([cx - 10, cy - 16, cx - 2, cy - 8], fill=_c(P["blanco"]))
        d.ellipse([cx + 3, cy + 5, cx + 9, cy + 11], fill=_c(P["rosa_l"]))
        _linea(d, [(cx - 18, cy - 24), (cx + 16, cy - 30)], P["pelo_s"], 7)
        d.line([(cx + (14 if cx < bx + bw / 2 else -14), cy - 25), (cx + (24 if cx < bx + bw / 2 else -24), cy - 34)],
               fill=_c(P["pelo_s"]), width=5)
        # mejilla sonrojada
        d.ellipse([cx - 24, cy + 22, cx - 6, cy + 34], fill=_c(P["rosa"], 120))
        d.ellipse([cx + 6, cy + 22, cx + 24, cy + 34], fill=_c(P["rosa"], 120))
    # sonrisa
    d.arc([bx + 84, by + 124, bx + 118, by + 150], 20, 160, fill=_c(P["boca"]), width=5)
    # casquete de pelo y flequillo
    base_y = by + 30
    d.rounded_rectangle([bx - 8, base_y - 22, bx + bw + 8, base_y + 62], radius=46, fill=_c(P["pelo"]), outline=TINTA, width=5)
    _gradiente_rect(im, (bx + 2, base_y - 16, bx + bw - 2, base_y + 54), 38, 34, 26)
    d = ImageDraw.Draw(im)
    for (x, h, hw, tilt) in ((bx + 34, 32, 34, -8), (bx + 94, 40, 38, 2), (bx + 154, 34, 34, 10)):
        yb = base_y + 54
        d.polygon([(x - hw, yb), (x + tilt, yb + h), (x + hw, yb)], fill=_c(P["pelo"]), outline=TINTA)
    _linea(d, [(bx + 44, base_y - 12), (bx + 84, base_y - 16)], P["pelo_l"], 6, 190)
    _linea(d, [(bx + 120, base_y - 16), (bx + 164, base_y - 8)], P["pelo_l"], 6, 190)
    # pinza de corazon rosa
    hx, hy, hs = bx + bw - 18, base_y + 18, 22
    d.ellipse([hx - hs, hy - hs * 0.5, hx, hy + hs * 0.5], fill=_c(P["rosa"]), outline=TINTA, width=4)
    d.ellipse([hx, hy - hs * 0.5, hx + hs, hy + hs * 0.5], fill=_c(P["rosa"]), outline=TINTA, width=4)
    d.polygon([(hx - hs + 2, hy + hs * 0.25), (hx + hs - 2, hy + hs * 0.25), (hx, hy + hs * 1.25)],
              fill=_c(P["rosa"]), outline=TINTA)
    d.ellipse([hx - 10, hy - 8, hx - 3, hy - 2], fill=_c(P["rosa_l"]))
    return im


# ==============================================================================
# PERSONAJES SECUNDARIOS CON NOMBRE PROPIO (pueblo, crush y Minecraft)
# Cada uno tiene nombre, paleta y accesorios distintos; arte 100% propio de MACRA.
# ==============================================================================

NOMBRES = {
    "pgam": "PGAMPLEYS", "macra": "MACRA GAMER", "crush": "LUNA",
    "rosita": "DOÑA ROSITA", "tito": "TITO", "beto": "BETO EL CARTERO", "pancho": "PANCHO EL PANADERO",
    "bruno": "BRUNO EL ALDEANO", "herrera": "DOÑA HERRERA", "tuk": "TUK EL GÓLEM",
    "mateo": "MATEO", "valeria": "VALERIA", "profe": "PROFE RAMÍREZ",
    "extra": "PERSONAJE EXTRA",
}

# clave -> (genero/nicho, descripcion corta con nombre) para prompts y menus
ELENCO = {
    "roblox_pueblo": ["pgam", "macra", "rosita", "tito", "beto", "pancho"],
    "minecraft_pueblo": ["pgam", "macra", "bruno", "herrera", "tuk"],
    "roblox_crush": ["pgam", "crush", "macra", "mateo", "valeria", "profe"],
    "anime": ["pgam", "macra"],
    "freefire_isla": ["pgam", "macra"],
}

# Descripcion de cada personaje (clave -> texto) para prompts de IA y menus
DESCRIPCION = {
    "pgam": "PGAMPLEYS (pgam): protagonista, chamarra naranja, playera amarilla, pelo rubio parado y bufanda blanca",
    "macra": "MACRA GAMER (macra): mejor amiga, gorra negra, cubrebocas y armadura oscura con nucleo cian",
    "crush": "LUNA (crush): la enamorada de PGAMPLEYS, hoodie menta con corazon rosa, pelo largo morado y pinza de corazon",
    "rosita": "DOÑA ROSITA (rosita): viejita del pueblo, rebozo morado, chongo blanco y su farol",
    "tito": "TITO (tito): niño travieso del pueblo, playera de rayas rojas, gorra verde y silbato",
    "beto": "BETO EL CARTERO (beto): cartero de camisa celeste, gorra azul y mochila",
    "pancho": "PANCHO EL PANADERO (pancho): panadero con gorro blanco, delantal y bigote",
    "bruno": "BRUNO EL ALDEANO (bruno): aldeano de bata cafe con ojos verdes",
    "herrera": "DOÑA HERRERA (herrera): herrera del pueblo con delantal blanco y pelo naranja",
    "tuk": "TUK EL GOLEM (tuk): golem de hierro con ojos rojos y enredaderas verdes",
    "mateo": "MATEO (mateo): el chico raro de la escuela, chaqueta roja y lentes de sol",
    "valeria": "VALERIA (valeria): amiga rubia de coleta, sueter rosa y lazo",
    "profe": "PROFE RAMIREZ (profe): maestro de camisa beige, corbata roja y lentes",
}


def elenco_texto(estilo):
    """Lineas de elenco (con nombre y clave) para el prompt de la IA."""
    return "\n".join("  - " + DESCRIPCION.get(k, k) for k in ELENCO.get(estilo, ["pgam", "macra"]))


def nombre_personaje(clave):
    return NOMBRES.get(str(clave or "").strip().lower(), str(clave or "").upper())

# Personajes extra de estilo Roblox (avatar bloque): paleta + accesorios.
_VECINOS = {
    "rosita": {
        "pal": {"piel": (240, 196, 158), "piel_s": (214, 164, 126), "pelo": (234, 234, 240), "pelo_s": (196, 196, 208),
                "camisa": (120, 82, 168), "camisa_s": (90, 58, 132), "pantalon": (62, 54, 84), "pantalon_s": (42, 36, 60),
                "zapatos": (52, 42, 60), "ojos": (60, 44, 72), "boca": (176, 86, 96), "blanco": (246, 242, 236),
                "luz": (255, 226, 130)},
        "acc": ["rebozo", "chongo", "farol", "ojos_chicos"],
        "cabeza": (270, 262),
    },
    "tito": {
        "pal": {"piel": (238, 190, 146), "piel_s": (212, 160, 116), "pelo": (74, 50, 36), "pelo_s": (50, 34, 26),
                "camisa": (214, 64, 58), "camisa_s": (172, 46, 46), "pantalon": (58, 74, 112), "pantalon_s": (40, 52, 84),
                "zapatos": (242, 242, 246), "ojos": (54, 38, 30), "boca": (176, 72, 78), "blanco": (248, 246, 242),
                "gris": (150, 158, 170)},
        "acc": ["rayas", "gorra_verde", "silbato", "pelo_corto"],
        "cabeza": (270, 262),
    },
    "beto": {
        "pal": {"piel": (226, 176, 134), "piel_s": (198, 148, 108), "pelo": (62, 46, 38), "pelo_s": (42, 32, 28),
                "camisa": (86, 164, 226), "camisa_s": (58, 122, 182), "pantalon": (64, 88, 140), "pantalon_s": (46, 64, 108),
                "zapatos": (62, 46, 38), "ojos": (52, 38, 32), "boca": (168, 84, 84), "blanco": (246, 244, 240),
                "gris": (120, 108, 96)},
        "acc": ["mochila", "gorra_azul", "pelo_corto"],
        "cabeza": (270, 262),
    },
    "pancho": {
        "pal": {"piel": (244, 204, 164), "piel_s": (218, 174, 132), "pelo": (64, 44, 34), "pelo_s": (44, 30, 24),
                "camisa": (248, 244, 236), "camisa_s": (218, 212, 202), "pantalon": (112, 86, 62), "pantalon_s": (84, 62, 44),
                "zapatos": (66, 48, 36), "ojos": (54, 38, 30), "boca": (172, 82, 82), "blanco": (250, 248, 244),
                "gris": (190, 182, 168)},
        "acc": ["delantal", "gorro_cocinero", "bigote", "pelo_corto"],
        "cabeza": (270, 262),
    },
    "mateo": {
        "pal": {"piel": (236, 190, 150), "piel_s": (210, 160, 122), "pelo": (104, 68, 46), "pelo_s": (74, 48, 34),
                "camisa": (196, 50, 54), "camisa_s": (144, 34, 42), "pantalon": (54, 58, 78), "pantalon_s": (38, 40, 58),
                "zapatos": (242, 242, 246), "ojos": (48, 34, 28), "boca": (166, 74, 80), "blanco": (246, 244, 240),
                "gris": (44, 44, 54)},
        "acc": ["gafas_sol", "pelo_cresta", "cuello_alto"],
        "cabeza": (270, 262),
    },
    "valeria": {
        "pal": {"piel": (250, 208, 172), "piel_s": (226, 180, 142), "pelo": (250, 212, 98), "pelo_s": (214, 168, 62),
                "camisa": (252, 132, 180), "camisa_s": (218, 94, 146), "pantalon": (94, 112, 162), "pantalon_s": (68, 84, 130),
                "zapatos": (250, 244, 248), "ojos": (66, 44, 92), "boca": (196, 84, 110), "blanco": (248, 244, 248),
                "rosa": (255, 106, 164)},
        "acc": ["coleta_lado", "lazo", "pelo_largo"],
        "cabeza": (270, 262),
    },
    "profe": {
        "pal": {"piel": (232, 186, 142), "piel_s": (204, 158, 118), "pelo": (60, 52, 48), "pelo_s": (150, 146, 142),
                "camisa": (228, 216, 190), "camisa_s": (190, 176, 150), "pantalon": (86, 76, 66), "pantalon_s": (62, 54, 48),
                "zapatos": (52, 42, 36), "ojos": (56, 42, 36), "boca": (160, 82, 80), "blanco": (244, 240, 232),
                "corbata": (176, 52, 58), "gris": (92, 86, 82)},
        "acc": ["corbata", "lentes", "pelo_corto", "canas"],
        "cabeza": (270, 262),
    },
}


def _vecino_roblox_cabeza(clave, spec):
    P = spec["pal"]
    acc = set(spec.get("acc", []))
    W0, H0 = spec.get("cabeza", (270, 262))
    im = _lienzo(W0, H0)
    d = ImageDraw.Draw(im)
    if "pelo_largo" in acc:
        for (x0, x1, y1) in ((8, 62, 258), (208, 262, 258)):
            d.rounded_rectangle([x0, 96, x1, y1], radius=26, fill=_c(P["pelo_s"]), outline=TINTA, width=5)
            d.rounded_rectangle([x0 + 8, 104, x1 - 8, y1 - 14], radius=18, fill=_c(P["pelo"]), outline=TINTA, width=3)
            _linea(d, [(x0 + 18, 132), (x0 + 20, y1 - 36)], P["pelo_s"], 5, 170)
    if "coleta_lado" in acc:
        # coleta rubia a un costado
        d.rounded_rectangle([206, 96, 264, 236], radius=30, fill=_c(P["pelo_s"]), outline=TINTA, width=5)
        d.rounded_rectangle([214, 104, 256, 222], radius=24, fill=_c(P["pelo"]), outline=TINTA, width=3)
        _linea(d, [(232, 120), (236, 200)], P["pelo_s"], 5, 170)
    bx, by, bw, bh = 34, 78, 202, 180
    im.alpha_composite(_panel(bw, bh, P["piel"], radio=44), (bx, by))
    d = ImageDraw.Draw(im)
    for ex in (bx - 10, bx + bw - 8):
        d.rounded_rectangle([ex, by + 78, ex + 18, by + 116], radius=8, fill=_c(P["piel_s"]), outline=TINTA, width=4)
    chico = "ojos_chicos" in acc
    for cx in (bx + 62, bx + bw - 62):
        cy = by + 96
        if chico:
            d.arc([cx - 17, cy - 12, cx + 17, cy + 14], 200, 340, fill=_c(P["ojos"]), width=6)
            d.ellipse([cx - 21, cy + 14, cx - 5, cy + 28], fill=_c((240, 128, 140), 120))
        elif "gafas_sol" in acc:
            pass
        else:
            d.ellipse([cx - 15, cy - 23, cx + 15, cy + 23], fill=_c(P["ojos"]), outline=TINTA, width=4)
            d.ellipse([cx - 10, cy - 15, cx + 4, cy + 5], fill=_c((26, 16, 40)))
            d.ellipse([cx - 10, cy - 16, cx - 2, cy - 8], fill=_c(P["blanco"]))
            d.ellipse([cx + 3, cy + 5, cx + 9, cy + 11], fill=_c(P["piel_s"]))
            _linea(d, [(cx - 18, cy - 24), (cx + 16, cy - 30)], P["pelo_s"], 7)
            d.ellipse([cx - 24, cy + 24, cx - 6, cy + 36], fill=_c((240, 120, 130), 90))
            d.ellipse([cx + 6, cy + 24, cx + 24, cy + 36], fill=_c((240, 120, 130), 90))
    if "gafas_sol" in acc:
        for cx in (bx + 62, bx + bw - 62):
            d.rounded_rectangle([cx - 34, by + 78, cx + 34, by + 118], radius=14, fill=_c(P["gris"]), outline=TINTA, width=5)
            d.line([(cx - 20, by + 88), (cx - 6, by + 108)], fill=_c((150, 156, 170)), width=4)
        d.line([(bx + 96, by + 96), (bx + bw - 96, by + 96)], fill=_c(P["gris"]), width=6)
    if "lentes" in acc:
        for cx in (bx + 62, bx + bw - 62):
            d.ellipse([cx - 24, by + 74, cx + 24, by + 120], outline=_c(P["gris"]), width=5)
        d.line([(bx + 86, by + 96), (bx + bw - 86, by + 96)], fill=_c(P["gris"]), width=5)
    # boca
    if "bigote" in acc:
        d.rounded_rectangle([bx + 66, by + 128, bx + 104, by + 142], radius=10, fill=_c(P["pelo_s"]), outline=TINTA, width=3)
        d.rounded_rectangle([bx + 98, by + 128, bx + 136, by + 142], radius=10, fill=_c(P["pelo_s"]), outline=TINTA, width=3)
        d.arc([bx + 82, by + 136, bx + 120, by + 158], 20, 160, fill=_c(P["boca"]), width=5)
    else:
        d.arc([bx + 84, by + 124, bx + 118, by + 152], 20, 160, fill=_c(P["boca"]), width=5)
    # pelo / sombrero
    base_y = by + 30
    if "gorro_cocinero" in acc:
        # gorro blanco de panadero
        d.rounded_rectangle([bx + 26, by - 66, bx + bw - 26, by + 30], radius=44, fill=_c(P["blanco"]), outline=TINTA, width=5)
        _gradiente_rect(im, (bx + 32, by - 60, bx + bw - 32, by + 24), 38, 26, 30)
        d = ImageDraw.Draw(im)
        d.rounded_rectangle([bx + 4, by + 8, bx + bw - 4, by + 42], radius=14, fill=_c(P["blanco"]), outline=TINTA, width=5)
        d.line([(bx + 70, by - 20), (bx + 70, by + 6)], fill=_c(P["gris"]), width=4)
        d.line([(bx + 132, by - 20), (bx + 132, by + 6)], fill=_c(P["gris"]), width=4)
    elif "gorra_verde" in acc or "gorra_azul" in acc:
        col = (54, 152, 86) if "gorra_verde" in acc else P["camisa"]
        if "gorra_azul" in acc:
            col = (34, 96, 176)
        d.rounded_rectangle([bx - 8, by - 14, bx + bw + 8, by + 40], radius=40, fill=_c(col), outline=TINTA, width=5)
        _gradiente_rect(im, (bx, by - 8, bx + bw, by + 34), 34, 30, 26)
        d = ImageDraw.Draw(im)
        d.rounded_rectangle([bx + bw - 30, by + 28, bx + bw + 74, by + 58], radius=14, fill=_c(_osc(col, 0.84)), outline=TINTA, width=5)
        d.ellipse([bx + bw // 2 - 10, by - 22, bx + bw // 2 + 10, by - 2], fill=_c(_osc(col, 1.2)), outline=TINTA, width=3)
    else:
        d.rounded_rectangle([bx - 8, base_y - 22, bx + bw + 8, base_y + 58], radius=46, fill=_c(P["pelo"]), outline=TINTA, width=5)
        _gradiente_rect(im, (bx + 2, base_y - 16, bx + bw - 2, base_y + 50), 38, 34, 26)
        d = ImageDraw.Draw(im)
        if "pelo_corto" in acc:
            d.rounded_rectangle([bx + 8, base_y + 18, bx + 88, base_y + 48], radius=14, fill=_c(P["pelo"]), outline=TINTA, width=4)
            d.rounded_rectangle([bx + bw - 88, base_y + 18, bx + bw - 8, base_y + 48], radius=14, fill=_c(P["pelo"]), outline=TINTA, width=4)
        else:
            for (x, h, hw, tilt) in ((bx + 34, 26, 32, -8), (bx + 94, 36, 38, 2), (bx + 154, 28, 32, 10)):
                yb = base_y + 50
                d.polygon([(x - hw, yb), (x + tilt, yb + h), (x + hw, yb)], fill=_c(P["pelo"]), outline=TINTA)
        _linea(d, [(bx + 44, base_y - 12), (bx + 84, base_y - 16)], P["pelo_s"], 6, 190)
        _linea(d, [(bx + 120, base_y - 16), (bx + 164, base_y - 8)], P["pelo_s"], 6, 190)
        if "canas" in acc:
            _linea(d, [(bx + 12, base_y + 40), (bx + 40, base_y + 44)], P["pelo_s"], 6, 220)
            _linea(d, [(bx + bw - 40, base_y + 44), (bx + bw - 12, base_y + 40)], P["pelo_s"], 6, 220)
        if "chongo" in acc:
            d.ellipse([bx + bw // 2 - 36, by - 40, bx + bw // 2 + 36, by + 32], fill=_c(P["pelo"]), outline=TINTA, width=5)
            d.ellipse([bx + bw // 2 - 22, by - 28, bx + bw // 2 + 8, by - 4], fill=_c(P["blanco"], 170))
        if "lazo" in acc:
            col = P.get("rosa", (255, 106, 164))
            lx, ly = bx + bw - 26, base_y + 6
            d.polygon([(lx, ly), (lx + 30, ly - 16), (lx + 30, ly + 16)], fill=_c(col), outline=TINTA, width=4)
            d.polygon([(lx, ly), (lx - 30, ly - 16), (lx - 30, ly + 16)], fill=_c(col), outline=TINTA, width=4)
            d.ellipse([lx - 8, ly - 8, lx + 8, ly + 8], fill=_c(col), outline=TINTA, width=3)
    return im


def _vecino_roblox_torso(clave, spec):
    P = spec["pal"]
    acc = set(spec.get("acc", []))
    im = _panel(300, 300, P["camisa"], radio=28)
    d = ImageDraw.Draw(im)
    if "rayas" in acc:
        for y in range(30, 280, 48):
            d.rounded_rectangle([10, y, 290, y + 18], radius=8, fill=_c(P["blanco"], 232))
    if "delantal" in acc:
        d.rounded_rectangle([66, 46, 234, 294], radius=22, fill=_c(P["blanco"]), outline=TINTA, width=5)
        d.rounded_rectangle([112, 84, 188, 128], radius=12, outline=_c(P["gris"]), width=4)
        d.line([(70, 30), (100, 52)], fill=_c(P["blanco"]), width=10)
        d.line([(230, 30), (200, 52)], fill=_c(P["blanco"]), width=10)
    if "corbata" in acc:
        d.polygon([(134, 6), (166, 6), (176, 34), (150, 58), (124, 34)], fill=_c(P["corbata"]), outline=TINTA)
        d.polygon([(142, 58), (158, 58), (168, 240), (150, 276), (132, 240)], fill=_c(P["corbata"]), outline=TINTA)
        _linea(d, [(150, 70), (150, 236)], _osc(P["corbata"], 1.25), 5, 170)
    if "rebozo" in acc:
        d.rounded_rectangle([30, 0, 270, 92], radius=44, fill=_c(P["camisa_s"]), outline=TINTA, width=5)
        d.polygon([(150, 52), (82, 156), (150, 122), (218, 156)], fill=_c(P["camisa_s"]), outline=TINTA)
        _linea(d, [(92, 60), (150, 96), (208, 60)], _osc(P["camisa_s"], 1.25), 5, 190)
    if "cuello_alto" in acc:
        d.rounded_rectangle([92, 0, 208, 54], radius=16, fill=_c(P["camisa_s"]), outline=TINTA, width=5)
        _linea(d, [(118, 26), (182, 26)], _osc(P["camisa_s"], 1.3), 4, 200)
    if "mochila" in acc:
        for x in (46, 228):
            d.rounded_rectangle([x, 34, x + 26, 286], radius=10, fill=_c(P["camisa_s"]), outline=TINTA, width=4)
        d.rounded_rectangle([96, 70, 204, 246], radius=18, outline=_c(P["camisa_s"]), width=5)
    if "silbato" in acc:
        # silbato plateado colgado del cuello
        d.line([(118, 6), (146, 96)], fill=_c(P["gris"]), width=5)
        d.line([(182, 6), (154, 96)], fill=_c(P["gris"]), width=5)
        d.rounded_rectangle([132, 92, 172, 124], radius=12, fill=_c(P["gris"]), outline=TINTA, width=4)
        d.ellipse([140, 102, 152, 114], fill=_c((40, 40, 48)))
    if "farol" in acc:
        lx, ly = 190, 150
        _brillo(im, lx + 22, ly + 38, 46, P["luz"], alpha=110, blur=14)
        d = ImageDraw.Draw(im, "RGBA")
        d.rounded_rectangle([lx, ly, lx + 46, ly + 78], radius=10, fill=_c(P["luz"]), outline=TINTA, width=4)
        d.rectangle([lx + 9, ly + 14, lx + 37, ly + 64], fill=_c((255, 250, 214)))
        d.rounded_rectangle([lx - 6, ly - 10, lx + 52, ly + 8], radius=6, fill=_c(P["camisa_s"]), outline=TINTA, width=4)
        d.rounded_rectangle([lx - 4, ly + 74, lx + 50, ly + 92], radius=6, fill=_c(P["camisa_s"]), outline=TINTA, width=4)
        d.line([(lx + 23, ly - 10), (lx + 23, 12)], fill=_c(P["camisa_s"]), width=5)
    # cuello y cintura
    d.rounded_rectangle([88, 0, 212, 40], radius=16, fill=_c(P["piel_s"]), outline=TINTA, width=4)
    d.rounded_rectangle([10, 272, 290, 292], radius=10, fill=_c(P["camisa_s"]), outline=TINTA, width=4)
    return im


def _vecino_roblox_brazo(clave, spec):
    P = spec["pal"]
    acc = set(spec.get("acc", []))
    im = _panel(150, 300, P["camisa"], radio=24)
    d = ImageDraw.Draw(im)
    if "rayas" in acc:
        for y in (30, 76, 122):
            d.rounded_rectangle([8, y, 142, y + 18], radius=8, fill=_c(P["blanco"], 232))
    if "delantal" in acc or "mochila" in acc:
        d.rounded_rectangle([10, 190, 140, 246], radius=16, fill=_c(P["blanco"] if "delantal" in acc else P["camisa_s"]),
                            outline=TINTA, width=5)
    else:
        d.rounded_rectangle([10, 198, 140, 244], radius=14, fill=_c(P["camisa_s"]), outline=TINTA, width=5)
    d.rounded_rectangle([24, 236, 126, 292], radius=24, fill=_c(P["piel_s"]), outline=TINTA, width=5)
    _gradiente_rect(im, (28, 240, 122, 288), 22, 22, 30)
    return im


def _vecino_roblox_pierna(clave, spec):
    P = spec["pal"]
    acc = set(spec.get("acc", []))
    crema = "gris" in P and "delantal" in acc
    im = _panel(150, 300, P["camisa"] if crema else P["pantalon"], radio=20)
    d = ImageDraw.Draw(im)
    if crema:
        # pantalon claro de panadero con pliegues
        _linea(d, [(112, 60), (116, 160), (112, 226)], P["camisa_s"], 5, 200)
        d.rounded_rectangle([60, 0, 90, 300], radius=8, fill=_c(P["pantalon"], 200))
    else:
        _linea(d, [(112, 40), (116, 140), (112, 226)], P["pantalon_s"], 5, 190)
        _linea(d, [(44, 60), (48, 150)], P["pantalon_s"], 4, 120)
    if "bata" in acc:
        d.rounded_rectangle([4, 4, 146, 156], radius=18, fill=_c(P["camisa"]), outline=TINTA, width=4)
    d.rounded_rectangle([7, 232, 143, 295], radius=26, fill=_c(P["zapatos"]), outline=TINTA, width=5)
    _gradiente_rect(im, (12, 238, 138, 290), 22, 26, 32)
    d = ImageDraw.Draw(im)
    d.rounded_rectangle([10, 276, 141, 296], radius=9, fill=_c(_osc(P["zapatos"], 1.25)), outline=TINTA, width=4)
    return im


def _muneco_vecino_roblox(clave):
    """Muneco articulado de un vecino con nombre propio (mismo rig que los avatares Roblox)."""
    spec = _VECINOS[clave]
    m = Muneco("roblox", clave)
    m.partes = {"cabeza": _vecino_roblox_cabeza(clave, spec), "torso": _vecino_roblox_torso(clave, spec),
                "brazo": _vecino_roblox_brazo(clave, spec), "pierna": _vecino_roblox_pierna(clave, spec)}
    m.can_w, m.can_h = ROB_CAN_W, ROB_CAN_H
    m.origen = ROB_ORIGEN
    m.u = U
    m.alto = 838.0
    m.geo = {
        "pierna_izq": (3.0 * U, 4.2 * U), "pierna_der": (4.5 * U, 4.2 * U),
        "torso": (4.0 * U, 2.2 * U),
        "brazo_izq": (2.5 * U, 2.2 * U + 10.0), "brazo_der": (5.5 * U, 2.2 * U + 10.0),
        "cuello": (4.0 * U, 2.2 * U + 12.0),
        "piv_pierna": (0.5 * U, 14.0), "piv_torso": (U, 2.0),
        "piv_brazo": (0.5 * U, 16.0), "piv_cabeza": (135.0, 258.0),
    }
    return m


def _muneco_roblox(clave):
    m = Muneco("roblox", clave)
    if clave == "macra":
        m.partes = {"cabeza": _roblox_cabeza_macra(), "torso": _roblox_torso_macra(),
                    "brazo": _roblox_brazo_macra(), "pierna": _roblox_pierna_macra()}
    elif clave == "crush":
        # LUNA, la crush de PGAMPLEYS (hoodie menta, pelo morado, pinza de corazon)
        m.partes = {"cabeza": _roblox_cabeza_crush(), "torso": _roblox_torso_crush(),
                    "brazo": _roblox_brazo_crush(), "pierna": _roblox_pierna_crush()}
    elif clave in _VECINOS:
        return _muneco_vecino_roblox(clave)
    else:
        clave = "pgam"
        m.clave = clave
        m.partes = {"cabeza": _roblox_cabeza_pgam(), "torso": _roblox_torso_pgam(),
                    "brazo": _roblox_brazo_pgam(), "pierna": _roblox_pierna_pgam()}
    m.can_w, m.can_h = ROB_CAN_W, ROB_CAN_H
    m.origen = ROB_ORIGEN
    m.u = U
    m.alto = 838.0
    m.geo = {
        "pierna_izq": (3.0 * U, 4.2 * U), "pierna_der": (4.5 * U, 4.2 * U),
        "torso": (4.0 * U, 2.2 * U),
        "brazo_izq": (2.5 * U, 2.2 * U + 10.0), "brazo_der": (5.5 * U, 2.2 * U + 10.0),
        "cuello": (4.0 * U, 2.2 * U + 12.0),
        "piv_pierna": (0.5 * U, 14.0), "piv_torso": (U, 2.0),
        "piv_brazo": (0.5 * U, 16.0), "piv_cabeza": (135.0, 258.0),
    }
    return m


# ==============================================================================
# MINECRAFT: SKINS VOXEL PIXEL ART (PGAMPLEYS y MACRA GAMER)
# Cabeza 8x8, torso 8x12, brazos y piernas 4x12 "pixeles" (como una skin de MC).
# ==============================================================================

MC_P = 26
MC_CAN_W, MC_CAN_H = 20 * MC_P, 36 * MC_P      # 520 x 936
MC_ORIGEN = (10 * MC_P, 35 * MC_P)             # pies: (260, 910)

_MC_PAL = {
    "pgam": {
        "A": PAL["pgam"]["pelo"], "a": PAL["pgam"]["pelo_s"], "B": PAL["pgam"]["pelo_b"],
        "P": PAL["pgam"]["piel"], "p": PAL["pgam"]["piel_s"],
        "O": PAL["pgam"]["naranja"], "o": PAL["pgam"]["naranja_s"], "b": PAL["pgam"]["naranja_b"],
        "Y": PAL["pgam"]["amarillo"], "y": PAL["pgam"]["amarillo_s"],
        "M": PAL["pgam"]["marron"], "N": PAL["pgam"]["negro"], "n": PAL["pgam"]["negro_s"],
        "W": PAL["pgam"]["blanco"], "R": PAL["pgam"]["rojo"], "K": PAL["pgam"]["boca"],
    },
    "macra": {
        "P": PAL["macra"]["piel"], "p": PAL["macra"]["piel_s"],
        "A": PAL["macra"]["pelo"], "a": PAL["macra"]["pelo_s"],
        "N": PAL["macra"]["negro"], "n": PAL["macra"]["gris_b"],
        "G": PAL["macra"]["gris"], "L": PAL["macra"]["gris_l"], "D": PAL["macra"]["gris_b"],
        "C": PAL["macra"]["cyan"], "c": PAL["macra"]["cyan_l"], "B": PAL["macra"]["cyan_b"],
        "R": PAL["macra"]["rosa"], "r": PAL["macra"]["rosa_l"],
        "U": PAL["macra"]["azul"], "u": PAL["macra"]["azul_s"], "O": PAL["macra"]["oro"],
        "W": PAL["macra"]["blanco"], "E": PAL["macra"]["ojo"], "K": PAL["macra"]["piel_s"],
    },
}

# Cada fila es una fila de pixeles de la skin (de arriba a abajo); cada letra = 1 pixel.
_MC_TEX = {
    "pgam": {
        "cabeza": [
            "AAaAAAAa",
            "AAAAAAAA",
            "AAaPPaAA",
            "APRPPRPA",
            "APPPPPPA",
            "PPPPPPPP",
            "PPPKKPPP",
            "pPPPPPPp",
        ],
        "torso": [
            "OOOMMOOO",
            "OOOYYOOO",
            "OOOYYOOO",
            "oooYYooo",
            "OWOYYOOO",
            "ONOYYOOO",
            "OOOYYOOO",
            "oooYYooo",
            "OOOYYOOO",
            "OOOYYOOO",
            "ooOYYOoo",
            "oooYYooo",
        ],
        "brazo": [
            "OOOO",
            "OOOO",
            "OOOO",
            "oooo",
            "OOOO",
            "OOOO",
            "oooo",
            "OOOO",
            "oooo",
            "MMMM",
            "MMMM",
            "pppp",
        ],
        "pierna": [
            "NNNN",
            "NNNN",
            "NnNN",
            "NNNN",
            "NNNN",
            "NnNN",
            "NNNN",
            "NNNN",
            "NNNN",
            "OOOO",
            "OOWW",
            "WWWW",
        ],
    },
    "macra": {
        "cabeza": [
            "NNNNNNNN",
            "NNNOONNN",
            "LLLLLLLL",
            "APRPPRPA",
            "APPPPPPA",
            "PNRNNRNP",
            "PNNRRNNP",
            "pNNNNNNp",
        ],
        "torso": [
            "DLLGGLLD",
            "CGGCCGGC",
            "CGGCCGGC",
            "CGGccGGC",
            "CGGCCGGC",
            "DGGGGGGD",
            "DGGGGGGD",
            "DGGGGGGD",
            "NGGGGGGN",
            "NNNRRNNN",
            "uUUUUUUu",
            "RRRRRRRR",
        ],
        "brazo": [
            "DLLD",
            "DCLD",
            "GGGG",
            "GGGG",
            "GGGG",
            "GCCG",
            "GGGG",
            "GGGG",
            "LLLL",
            "NNNN",
            "NLLN",
            "NNNN",
        ],
        "pierna": [
            "UUUU",
            "UUUU",
            "RRRR",
            "NNNN",
            "NNNN",
            "RRRN",
            "NRRN",
            "NNRR",
            "NNNN",
            "LLLL",
            "LDLL",
            "DDDD",
        ],
    },
}


def _mc_parte(filas, pal, luz=24, sombra=36):
    """Convierte una rejilla de letras en una parte pixel art RGBA (cada letra = MC_P px)."""
    h = len(filas)
    w = max(len(f) for f in filas)
    im = Image.new("RGBA", (w * MC_P, h * MC_P), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    for j, fila in enumerate(filas):
        for i, ch in enumerate(fila):
            col = pal.get(ch)
            if col is None:
                continue
            d.rectangle([i * MC_P, j * MC_P, (i + 1) * MC_P - 1, (j + 1) * MC_P - 1],
                        fill=_c(col))
    # bisel suave: luz arriba, sombra abajo y contorno tenue para que resalte en el fondo
    _gradiente_rect(im, (0, 0, w * MC_P, h * MC_P), 0, arriba=luz, abajo=sombra)
    d = ImageDraw.Draw(im)
    d.rectangle([1, 1, w * MC_P - 2, h * MC_P - 2], outline=(10, 8, 18, 80), width=3)
    return im


# --- Personajes extra de Minecraft (aldea): BRUNO, DOÑA HERRERA y TUK el golem -------------
_MC_EXTRA = {
    "bruno": {
        "acc": ("bata",),
        "col": {"P": (196, 150, 110), "p": (168, 124, 88), "A": (104, 72, 48), "a": (76, 50, 34),
                "T": (122, 84, 52), "t": (92, 60, 36), "N": (96, 66, 40), "n": (72, 48, 30),
                "Z": (62, 42, 28), "z": (44, 30, 20), "E": (60, 176, 104), "M": (110, 66, 54),
                "G": (150, 150, 150), "g": (110, 110, 110), "V": (88, 168, 86), "R": (255, 96, 64)},
    },
    "herrera": {
        "acc": ("delantal",),
        "col": {"P": (230, 180, 140), "p": (204, 152, 112), "A": (200, 98, 44), "a": (156, 68, 30),
                "T": (164, 74, 104), "t": (120, 50, 78), "N": (84, 64, 82), "n": (62, 46, 62),
                "Z": (52, 42, 46), "z": (36, 28, 32), "E": (72, 170, 110), "M": (160, 80, 80),
                "W": (248, 244, 236), "G": (150, 150, 150), "g": (110, 110, 110), "V": (88, 168, 86),
                "R": (255, 96, 64)},
    },
    "tuk": {
        "acc": ("golem",),
        "col": {"P": (188, 194, 204), "p": (150, 158, 172), "A": (176, 182, 192), "a": (128, 136, 150),
                "T": (170, 176, 188), "t": (138, 146, 160), "N": (158, 164, 176), "n": (124, 132, 146),
                "Z": (112, 120, 134), "z": (88, 96, 110), "E": (255, 96, 64), "M": (255, 96, 64),
                "W": (236, 240, 246), "G": (186, 192, 202), "g": (140, 148, 162), "V": (88, 168, 86),
                "R": (255, 96, 64)},
    },
}
_CACHE_MC_EXTRA = {}


def _mc_texturas_extra(clave):
    if clave in _CACHE_MC_EXTRA:
        return _CACHE_MC_EXTRA[clave]
    acc = set(_MC_EXTRA[clave].get("acc", ()))
    if "golem" in acc:
        cab = ["GVGGGGVG", "GGGGGGGG", "GgGGGGgG", "GRGGGGRG", "GGGGGGGG", "GgGGGGgG", "VGGGGGGV", "gGGGGGGg"]
        tor = ["GGGGGGGG", "GGVGGGGG", "GGGGGGGG", "GGGGGGgG", "GGgGGGGG", "GGGGGGGG", "GGGVGGGG", "GGGGGGGG",
               "GgGGGGgG", "gggggggg", "GgGGGGgG", "GGGGGGGG"]
        bra = ["GGGG", "GGGG", "GVGG", "GGGG", "GGGG", "GGGG", "GgGG", "GGGG", "GGGG", "GGGG", "gggg", "GGGG"]
        pie = ["GGGG", "GGGG", "GgGG", "GGGG", "GGGG", "GGGG", "GGGG", "GGGG", "gggg", "ZZZZ", "ZZZZ", "zzzz"]
    else:
        cab = ["AAAAAAAA", "AAAAAAAA", "AAPPPPAA", "APEPPEPA", "PPPPPPPP", "PPPMMPPP", "pPPPPPPp", "pppppppp"]
        if "delantal" in acc:
            tor = ["TTTTTTTT", "TTTTTTTT", "TTWWWWTT", "TTWWWWTT", "TTWWWWTT", "TTWWWWTT", "TTWWWWTT",
                   "TTWWWWTT", "TTWWWWTT", "ttWWWWtt", "NNNNNNNN", "NNNNNNNN"]
        else:
            tor = ["TTTTTTTT"] * 8 + ["tttttttt", "TTTTTTTT", "NNNNNNNN", "NNNNNNNN"]
        bra = ["TTTT", "TTTT", "TTTT", "TTTT", "TTTT", "TTTT", "TTTT", "tttt", "PPPP", "PPPP", "pppp", "pppp"]
        if "bata" in acc:
            pie = ["TTTT", "TTTT", "TTTT", "TTTT", "TTTT", "TTTT", "TTTT", "TTTT", "tttt", "ZZZZ", "ZZZZ", "zzzz"]
        else:
            pie = ["NNNN", "NNNN", "NnNN", "NNNN", "NnNN", "NNNN", "NNNN", "NNNN", "nNNN", "ZZZZ", "ZZZZ", "zzzz"]
    tex = {"cabeza": cab, "torso": tor, "brazo": bra, "pierna": pie}
    _CACHE_MC_EXTRA[clave] = tex
    return tex


def _muneco_minecraft(clave):
    if clave in _MC_EXTRA:
        m = Muneco("minecraft", clave)
        pal = _MC_EXTRA[clave]["col"]
        tex = _mc_texturas_extra(clave)
        for nombre in ("cabeza", "torso", "brazo", "pierna"):
            m.partes[nombre] = _mc_parte(tex[nombre], pal)
    else:
        if clave != "macra":
            clave = "pgam"
        m = Muneco("minecraft", clave)
        pal = _MC_PAL[clave]
        for nombre in ("cabeza", "torso", "brazo", "pierna"):
            m.partes[nombre] = _mc_parte(_MC_TEX[clave][nombre], pal)
    m.can_w, m.can_h = MC_CAN_W, MC_CAN_H
    m.origen = MC_ORIGEN
    m.alto = 32.0 * MC_P                              # 832 px de la cabeza a los pies
    m.geo = {
        "pierna_izq": (8 * MC_P, 23 * MC_P), "pierna_der": (12 * MC_P, 23 * MC_P),
        "torso": (10 * MC_P, 11 * MC_P),
        "brazo_izq": (4 * MC_P, 12 * MC_P), "brazo_der": (16 * MC_P, 12 * MC_P),
        "cuello": (10 * MC_P, 11 * MC_P + 2),
        "piv_pierna": (2 * MC_P, 6.0), "piv_torso": (4 * MC_P, 4.0),
        "piv_brazo": (2 * MC_P, 8.0), "piv_cabeza": (4 * MC_P, 8 * MC_P - 4.0),
    }
    return m


# ==============================================================================
# ISLA BATTLE ROYALE: CHIBIS TACTICOS (cabezas redondas, casco/visor, chaleco)
# ==============================================================================

CH_CAN_W, CH_CAN_H = 900, 900
CH_ORIGEN = (450, 840)


def _chibi_pierna(clave):
    if clave == "macra":
        P = PAL["macra"]
        im = _panel(110, 200, P["negro"], radio=32, borde=5)
        d = ImageDraw.Draw(im)
        d.rounded_rectangle([3, 4, 107, 92], radius=28, fill=_c(P["azul"]), outline=TINTA, width=5)
        _gradiente_rect(im, (8, 9, 102, 88), 24, 26, 30)
        d = ImageDraw.Draw(im)
        d.rectangle([11, 72, 99, 84], fill=_c(P["rosa"]))
        d.rounded_rectangle([22, 114, 88, 132], radius=8, fill=_c(P["rosa"]), outline=TINTA, width=3)
        d.rounded_rectangle([4, 148, 106, 196], radius=20, fill=_c(P["gris_l"]), outline=TINTA, width=5)
        d.rectangle([20, 158, 60, 168], fill=_c(P["cyan"], 230))
        d.rectangle([10, 180, 100, 188], fill=_c(P["gris_b"]))
    else:
        P = PAL["pgam"]
        im = _panel(110, 200, P["negro"], radio=32, borde=5)
        d = ImageDraw.Draw(im)
        _linea(d, [(66, 30), (60, 120), (64, 146)], P["negro_s"], 5, 210)
        _linea(d, [(40, 44), (42, 100)], P["negro_s"], 4, 140)
        d.rounded_rectangle([2, 150, 108, 196], radius=24, fill=_c(P["naranja"]), outline=TINTA, width=5)
        d.rounded_rectangle([8, 158, 54, 180], radius=12, fill=_c(P["blanco"]), outline=TINTA, width=4)
        d.rounded_rectangle([4, 180, 106, 196], radius=9, fill=_c(P["blanco"]), outline=TINTA, width=4)
        _linea(d, [(64, 156), (90, 156)], P["marron"], 4)
    return im


def _chibi_brazo(clave):
    im = _lienzo(92, 200)
    d = ImageDraw.Draw(im)
    if clave == "macra":
        P = PAL["macra"]
        d.rounded_rectangle([10, 30, 82, 158], radius=28, fill=_c(P["gris"]), outline=TINTA, width=5)
        _gradiente_rect(im, (14, 36, 78, 154), 24, 24, 34)
        d = ImageDraw.Draw(im)
        d.rectangle([16, 96, 78, 106], fill=_c(P["cyan"], 225))
        d.rounded_rectangle([4, 144, 88, 198], radius=24, fill=_c(P["negro"]), outline=TINTA, width=5)
        d.rounded_rectangle([18, 156, 74, 170], radius=6, fill=_c(P["gris_l"]))
        hom = _panel(92, 72, P["gris_l"], radio=30, borde=5)
        im.alpha_composite(hom, (0, 2))
        d = ImageDraw.Draw(im)
        d.rounded_rectangle([44, 18, 76, 42], radius=8, fill=_c(P["cyan"]), outline=TINTA, width=3)
        d.rectangle([50, 23, 62, 30], fill=_c(P["cyan_l"]))
    else:
        P = PAL["pgam"]
        d.rounded_rectangle([10, 30, 82, 158], radius=28, fill=_c(P["naranja"]), outline=TINTA, width=5)
        _gradiente_rect(im, (14, 36, 78, 154), 24, 26, 34)
        d = ImageDraw.Draw(im)
        _linea(d, [(14, 80), (78, 80)], P["naranja_s"], 5, 220)
        _linea(d, [(14, 114), (78, 114)], P["naranja_s"], 5, 220)
        d.rounded_rectangle([4, 146, 88, 198], radius=24, fill=_c(P["piel_s"]), outline=TINTA, width=5)
        d.rounded_rectangle([4, 146, 88, 168], radius=18, fill=_c(P["marron"]), outline=TINTA, width=4)
        d.rounded_rectangle([20, 170, 72, 184], radius=6, fill=_c(P["piel"]))
        hom = _panel(92, 72, P["amarillo"], radio=30, borde=5)
        im.alpha_composite(hom, (0, 2))
        d = ImageDraw.Draw(im)
        d.rounded_rectangle([44, 20, 74, 40], radius=8, fill=_c(P["naranja"]), outline=TINTA, width=3)
    return im


def _chibi_torso(clave):
    if clave == "macra":
        P = PAL["macra"]
        im = _panel(250, 230, P["gris"], radio=48, borde=5)
        d = ImageDraw.Draw(im)
        d.rounded_rectangle([22, 20, 228, 122], radius=28, fill=_c(P["gris_l"]), outline=TINTA, width=4)
        _gradiente_rect(im, (26, 24, 224, 118), 24, 30, 30)
        d = ImageDraw.Draw(im)
        _linea(d, [(30, 70), (125, 96), (220, 70)], P["negro"], 5, 180)
        # bolsillos del chaleco
        d.rounded_rectangle([30, 138, 92, 186], radius=12, fill=_c(P["gris"]), outline=TINTA, width=4)
        d.rectangle([40, 146, 82, 156], fill=_c(P["cyan"], 230))
        d.rounded_rectangle([158, 138, 220, 186], radius=12, fill=_c(P["gris"]), outline=TINTA, width=4)
        d.rectangle([168, 146, 210, 156], fill=_c(P["rosa"], 230))
        # cinturon con broche rosa
        d.rounded_rectangle([8, 194, 242, 226], radius=12, fill=_c(P["negro"]), outline=TINTA, width=4)
        d.rounded_rectangle([98, 198, 152, 222], radius=8, fill=_c(P["rosa"]), outline=TINTA, width=3)
        # nucleo cian con brillo
        _brillo(im, 125, 66, 36, P["cyan"], alpha=130, blur=12)
        d = ImageDraw.Draw(im)
        d.polygon([(125, 34), (153, 66), (125, 98), (97, 66)], fill=_c(P["cyan_b"]), outline=TINTA)
        d.polygon([(125, 42), (145, 66), (125, 90), (105, 66)], fill=_c(P["cyan"]))
        d.polygon([(125, 52), (135, 66), (125, 80), (115, 66)], fill=_c(P["cyan_l"]))
    else:
        P = PAL["pgam"]
        im = _panel(250, 230, P["naranja"], radio=48, borde=5)
        d = ImageDraw.Draw(im)
        d.rounded_rectangle([84, 6, 166, 228], radius=16, fill=_c(P["amarillo"]), outline=_c(P["naranja_b"]), width=5)
        _gradiente_rect(im, (88, 10, 162, 224), 12, 26, 34)
        d = ImageDraw.Draw(im)
        for x0, x1 in ((18, 80), (170, 232)):
            d.rounded_rectangle([x0, 24, x1, 128], radius=16, fill=_c(P["naranja_s"]), outline=TINTA, width=4)
            d.rounded_rectangle([x0 + 8, 34, x1 - 8, 66], radius=10, fill=_c(P["amarillo"], 240))
            d.rounded_rectangle([x0 + 8, 80, x1 - 8, 114], radius=10, fill=_c(P["marron"]), outline=TINTA, width=3)
            d.rectangle([x0 + 14, 90, x1 - 14, 98], fill=_c(P["naranja"]))
        for y in (150, 180, 208):
            _linea(d, [(26, y), (76, y)], P["naranja_b"], 5, 220)
            _linea(d, [(174, y), (224, y)], P["naranja_b"], 5, 220)
        d.polygon([(88, 4), (162, 4), (146, 34), (125, 46), (104, 34)], fill=_c(P["marron"]), outline=TINTA)
        _linea(d, [(88, 4), (104, 34), (125, 46), (146, 34), (162, 4)], TINTA, 5)
    return im


def _chibi_cabeza(clave):
    W0, H0 = 320, 300
    im = _lienzo(W0, H0)
    d = ImageDraw.Draw(im)
    if clave == "macra":
        P = PAL["macra"]
        # pelo naranja asomando a los lados
        for x0, x1 in ((14, 70), (250, 306)):
            d.rounded_rectangle([x0, 130, x1, 214], radius=24, fill=_c(P["pelo"]), outline=TINTA, width=5)
        cab = _panel(256, 232, P["piel"], radio=104, borde=5)
        im.alpha_composite(cab, (32, 56))
        d = ImageDraw.Draw(im)
        # ojos rojizos
        for cx in (118, 202):
            cy = 158
            d.ellipse([cx - 17, cy - 22, cx + 17, cy + 22], fill=_c(P["ojo"]), outline=TINTA, width=5)
            d.ellipse([cx - 9, cy - 12, cx + 5, cy + 4], fill=_c((80, 18, 28)))
            d.ellipse([cx - 9, cy - 15, cx - 1, cy - 7], fill=_c(P["blanco"]))
            _linea(d, [(cx - 24, cy - 30), (cx + 20, cy - 34)], P["pelo_s"], 7)
        # cubrebocas negro con dientes rosa
        d.rounded_rectangle([52, 184, 268, 284], radius=42, fill=_c(P["negro"]), outline=TINTA, width=5)
        _gradiente_rect(im, (58, 190, 262, 278), 36, 20, 40)
        d = ImageDraw.Draw(im)
        for k in range(4):
            x0 = 74 + k * 46
            d.polygon([(x0, 188), (x0 + 34, 188), (x0 + 17, 216)], fill=_c(P["rosa"]), outline=TINTA)
        d.polygon([(94, 252), (132, 228), (144, 242), (106, 266)], fill=_c(P["rosa_l"]))
        d.polygon([(190, 236), (244, 212), (252, 228), (198, 252)], fill=_c(P["rosa"]))
        # gorra negra con visera y logo R dorado
        gorra = _panel(272, 98, P["negro"], radio=48, borde=5)
        im.alpha_composite(gorra, (24, 20))
        _gradiente_rect(im, (30, 26, 290, 112), 42, 30, 20)
        d = ImageDraw.Draw(im)
        d.rounded_rectangle([16, 100, 304, 128], radius=14, fill=_c(P["gris_l"]), outline=TINTA, width=5)
        _linea(d, [(34, 114), (286, 114)], P["negro"], 4, 150)
        try:
            f = ImageFont.truetype("C:/Windows/Fonts/ariblk.ttf", 56)
        except Exception:
            f = ImageFont.load_default()
        d.text((160, 64), "R", font=f, fill=_c(P["oro"]), anchor="mm", stroke_width=6, stroke_fill=_c(P["gris_b"]))
        d.ellipse([160 - 96, 34, 160 - 80, 50], fill=_c(P["oro"]))
        d.ellipse([160 + 80, 34, 160 + 96, 50], fill=_c(P["oro"]))
    else:
        P = PAL["pgam"]
        base_y = 100
        # picos de pelo detras de la cabeza
        for x, h, hw, tilt in ((70, 62, 42, -18), (250, 62, 42, 18)):
            d.polygon([(x - hw, base_y + 36), (x + tilt, base_y - h + 22), (x + hw, base_y + 36)],
                      fill=_c(P["pelo_s"]), outline=TINTA)
        cab = _panel(256, 232, P["piel"], radio=104, borde=5)
        im.alpha_composite(cab, (32, 56))
        d = ImageDraw.Draw(im)
        # ojos rojos
        for cx in (118, 202):
            cy = 166
            d.ellipse([cx - 16, cy - 22, cx + 16, cy + 22], fill=_c(P["rojo"]), outline=TINTA, width=5)
            d.ellipse([cx - 8, cy - 11, cx + 5, cy + 4], fill=_c((86, 16, 24)))
            d.ellipse([cx - 8, cy - 14, cx, cy - 6], fill=_c(P["blanco"]))
            _linea(d, [(cx - 24, cy - 33), (cx + 22, cy - 39)], P["pelo_b"], 7)
        # sonrisa con colmillo
        d.arc([96, 192, 224, 254], 20, 160, fill=_c(P["boca"]), width=8)
        d.polygon([(184, 226), (204, 222), (197, 248)], fill=_c(P["blanco"]), outline=TINTA)
        # casquete de pelo y flequillo
        for x, h, hw, tilt in ((64, 54, 34, -14), (106, 74, 36, -6), (152, 80, 38, 2), (198, 72, 36, 10), (246, 52, 32, 16)):
            d.polygon([(x - hw, base_y + 44), (x + tilt, base_y - h + 14), (x + hw, base_y + 44)],
                      fill=_c(P["pelo"]), outline=TINTA)
        d.rounded_rectangle([28, base_y - 16, 292, base_y + 56], radius=44, fill=_c(P["pelo"]), outline=TINTA, width=5)
        _gradiente_rect(im, (36, base_y - 10, 284, base_y + 48), 38, 34, 24)
        d = ImageDraw.Draw(im)
        # visor tactico cyan en la frente
        d.rounded_rectangle([60, base_y + 22, 260, base_y + 52], radius=14, fill=_c((24, 40, 64)), outline=TINTA, width=5)
        d.rounded_rectangle([72, base_y + 29, 248, base_y + 45], radius=8, fill=_c((95, 216, 255)))
        d.rounded_rectangle([84, base_y + 32, 150, base_y + 38], radius=4, fill=_c((211, 248, 255)))
        d.ellipse([228, base_y + 30, 242, base_y + 44], fill=_c(P["naranja"]), outline=TINTA, width=2)
        # audifono
        d.rounded_rectangle([2, 148, 40, 210], radius=16, fill=_c(P["marron"]), outline=TINTA, width=5)
        d.rounded_rectangle([12, 162, 30, 196], radius=8, fill=_c(P["naranja"]))
    return im


def _muneco_battle(clave):
    if clave != "macra":
        clave = "pgam"
    m = Muneco("battle", clave)
    m.partes = {"cabeza": _chibi_cabeza(clave), "torso": _chibi_torso(clave),
                "brazo": _chibi_brazo(clave), "pierna": _chibi_pierna(clave)}
    m.can_w, m.can_h = CH_CAN_W, CH_CAN_H
    m.origen = CH_ORIGEN
    m.alto = 660.0
    m.geo = {
        "pierna_izq": (390.0, 640.0), "pierna_der": (510.0, 640.0),
        "torso": (450.0, 420.0),
        "brazo_izq": (300.0, 440.0), "brazo_der": (600.0, 440.0),
        "cuello": (450.0, 452.0),
        "piv_pierna": (55.0, 10.0), "piv_torso": (125.0, 8.0),
        "piv_brazo": (46.0, 14.0), "piv_cabeza": (160.0, 284.0),
    }
    return m


# ==============================================================================
# COMPOSITOR: posa y pega las partes articuladas de cualquier muneco
# ==============================================================================

_MUNECOS = {}


def obtener_muneco(estilo, clave):
    """Devuelve el muneco articulado segun el estilo de historia (o None para 'anime')."""
    e = str(estilo or "").strip().lower()
    ck = str(clave or "").strip().lower()
    e = e.replace(" ", "_")
    if e.startswith("roblox") or e.startswith("pueblo") or e.startswith("en_este") or e.startswith("miau"):
        fam = "roblox"
    elif e.startswith("minecraft") or e == "mc":
        fam = "minecraft"
    elif e.startswith("freefire") or e.startswith("isla") or e.startswith("battle"):
        fam = "battle"
    else:
        return None
    # 1) personajes extra con nombre propio (solo en su estilo)
    if fam == "roblox" and ck in _VECINOS:
        c = ck
    elif fam == "minecraft" and ck in _MC_EXTRA:
        c = ck
    elif ck.startswith("macra"):
        c = "macra"
    elif ck.startswith("crush") or ck in ("luna", "mi_crush", "tu_crush", "amor", "romance", "interes",
                                          "chica", "chico", "enamorada", "enamorado", "ella", "novia"):
        c = "crush"
    else:
        c = "pgam"
    if c == "crush" and fam != "roblox":
        c = "pgam"
    if fam == "minecraft" and c == "crush":
        c = "pgam"
    key = (fam, c)
    if key not in _MUNECOS:
        if fam == "roblox":
            _MUNECOS[key] = _muneco_roblox(c)
        elif fam == "minecraft":
            _MUNECOS[key] = _muneco_minecraft(c)
        else:
            _MUNECOS[key] = _muneco_battle(c)
    return _MUNECOS[key]


def _escalar_partes(m, k):
    """Partes ya escaladas a kk = k redondeada a pasos de 0.01 (cache por muneco, hasta 4 escalas).
    Devuelve (partes, kk): el ajuste fino k/kk lo hace la transformacion final de dibujar_personaje."""
    kk = max(0.05, round(float(k) * 100.0) / 100.0)
    cache = m._esc
    if not isinstance(cache, dict):
        cache = {}
        m._esc = cache
    sp = cache.get(kk)
    if sp is None:
        sp = {}
        for nombre, im in m.partes.items():
            sp[nombre] = im.resize((max(2, int(round(im.width * kk))), max(2, int(round(im.height * kk)))),
                                   Image.Resampling.LANCZOS)
        if len(cache) >= 4:
            cache.pop(next(iter(cache)))
        cache[kk] = sp
    return sp, kk


def _rotar_punto(pt, piv, ang_pil):
    """Rota un punto alrededor de otro: ang_pil positivo = giro antihorario visual (PIL)."""
    if abs(ang_pil) < 0.01:
        return pt
    a = math.radians(ang_pil)
    dx, dy = pt[0] - piv[0], pt[1] - piv[1]
    return (piv[0] + dx * math.cos(a) + dy * math.sin(a), piv[1] - dx * math.sin(a) + dy * math.cos(a))


def dibujar_personaje(dest, muneco, pose, x, y, alto, sx=1.0, sy=1.0, rot_cw=0.0, alpha=1.0):
    """Dibuja el muneco articulado en `dest` (RGBA): pies en (x, y), altura `alto` px,
    squash & stretch (sx, sy) y rotacion de todo el cuerpo `rot_cw` grados (horario) sobre los pies."""
    if muneco is None or alto is None or alto <= 2:
        return
    m = muneco
    k = float(alto) / float(m.alto)
    g = m.geo
    partes, kk = _escalar_partes(m, k)
    k = kk
    _fino = float(alto) / float(m.alto) / kk   # ajuste fino de escala (la parte se dibujo a kk)
    can = _lienzo(m.can_w * k, m.can_h * k)
    cuerpo = float(pose.get("cuerpo", 0.0) or 0.0)
    a_torso = -cuerpo
    a_izq = a_torso - float(pose.get("brazo_izq", 7.0))
    a_der = a_torso + float(pose.get("brazo_der", 7.0))
    a_pizq = -float(pose.get("pierna_izq", 2.0))
    a_pder = float(pose.get("pierna_der", 2.0))
    a_cab = a_torso - float(pose.get("cabeza", 0.0))
    piv_p = (g["piv_pierna"][0] * k, g["piv_pierna"][1] * k)
    piv_t = (g["piv_torso"][0] * k, g["piv_torso"][1] * k)
    piv_b = (g["piv_brazo"][0] * k, g["piv_brazo"][1] * k)
    piv_c = (g["piv_cabeza"][0] * k, g["piv_cabeza"][1] * k)
    # piernas (fijas al piso)
    _pegar_rotado(can, partes["pierna"], a_pizq, piv_p, (g["pierna_izq"][0] * k, g["pierna_izq"][1] * k))
    _pegar_rotado(can, partes["pierna"], a_pder, piv_p, (g["pierna_der"][0] * k, g["pierna_der"][1] * k))
    # torso
    pt = (g["torso"][0] * k, g["torso"][1] * k)
    _pegar_rotado(can, partes["torso"], a_torso, piv_t, pt)
    # brazos: cuelgan de los hombros, que giran junto con el torso
    hi = _rotar_punto((g["brazo_izq"][0] * k, g["brazo_izq"][1] * k), pt, a_torso)
    hd = _rotar_punto((g["brazo_der"][0] * k, g["brazo_der"][1] * k), pt, a_torso)
    _pegar_rotado(can, partes["brazo"], a_izq, piv_b, hi)
    _pegar_rotado(can, partes["brazo"], a_der, piv_b, hd)
    # cabeza: va al final (encima del torso)
    cu = _rotar_punto((g["cuello"][0] * k, g["cuello"][1] * k), pt, a_torso)
    _pegar_rotado(can, partes["cabeza"], a_cab, piv_c, cu)
    # squash & stretch y rotacion del cuerpo completo sobre los pies (una sola pasada afin)
    if alpha < 0.999:
        af = max(0.0, min(1.0, float(alpha)))
        can.putalpha(can.getchannel("A").point(lambda v: int(v * af)))
    ox, oy = m.origen[0] * k, m.origen[1] * k
    sx = max(0.25, min(2.6, float(sx))) * _fino
    sy = max(0.25, min(2.6, float(sy))) * _fino
    rot_cw = float(rot_cw)
    if abs(sx - 1.0) <= 0.004 and abs(sy - 1.0) <= 0.004 and abs(rot_cw) < 0.05:
        _pegar(dest, can, int(round(x - ox)), int(round(y - oy)))
        return
    theta = math.radians(-rot_cw)              # giro visual antihorario (PIL)
    c, s = math.cos(theta), math.sin(theta)
    px, py = ox * sx, oy * sy                  # pivote (pies) despues de escalar
    xs, ys = [], []
    for cx0, cy0 in ((0.0, 0.0), (can.width * sx, 0.0), (0.0, can.height * sy), (can.width * sx, can.height * sy)):
        dx, dy = cx0 - px, cy0 - py
        xs.append(dx * c + dy * s)
        ys.append(-dx * s + dy * c)
    minx, maxx, miny, maxy = min(xs), max(xs), min(ys), max(ys)
    ow = max(2, int(math.ceil(maxx - minx)) + 1)
    oh = max(2, int(math.ceil(maxy - miny)) + 1)
    # inversa de: r = p_s + R * S * (q - p)  (S = squash sobre pies, R = giro visual antihorario)
    # q = p + S^-1 * R^T * (r - p_s);  r = p_s + (minx + u, miny + v)
    # (minx, miny) ya son relativos al pivote p_s
    dx0, dy0 = minx, miny
    coef = (c / sx, -s / sx, ox + (c * dx0 - s * dy0) / sx,
            s / sy, c / sy, oy + (s * dx0 + c * dy0) / sy)
    out = can.transform((ow, oh), Image.Transform.AFFINE, coef, resample=Image.Resampling.BILINEAR)
    # (minx, miny) son offsets respecto a los PIES (x, y), que son el pivote en el destino
    _pegar(dest, out, int(round(x + minx)), int(round(y + miny)))

