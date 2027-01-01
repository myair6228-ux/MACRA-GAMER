# -*- coding: utf-8 -*-
"""
ha_anim.py - Motor de animacion con fisica de resorte para las Historias Animadas de MACRA PC.

Se inspira en como se animan los Shorts virales "En este pueblo" (Potemer / kit TomasAdrianConIA):
pose a pose rapido con llegada en resorte (overshoot y asentamiento), holds casi quietos,
squash & stretch al aterrizar, camara con golpes (punch / crash zoom / whip / tilt),
cortes duros y overlays que acompanan la accion. Todo el codigo es propio de MACRA.

Cada accion devuelve pistas ya "horneadas" por frame (listas numpy) para dibujar rapido.
"""
import math
import random

import numpy as np

FPS = 30

# (frecuencia Hz, amortiguacion zeta) por clase de resorte
RESORTES = {
    "light": (5.2, 0.58),
    "std": (3.6, 0.46),
    "pop": (2.9, 0.50),
    "heavy": (2.1, 0.72),
}

ACCIONES = {
    "idle": "idle", "hablar": "idle", "quieto": "idle", "parado": "idle",
    "aparecer": "aparecer", "pop": "aparecer",
    "entrar": "entrar", "llegar": "entrar",
    "caminar": "caminar", "caminando": "caminar",
    "entrar_salto": "entrar_salto",
    "caer": "caer", "aterrizar": "caer", "cae": "caer",
    "salto": "salto", "saltar": "salto", "brincar": "salto",
    "temblar": "temblar", "temblor": "temblar",
    "asustado": "asustado", "susto": "asustado", "shock": "asustado",
    "senalar": "senalar", "apuntar": "senalar",
    "huir": "huir", "correr": "huir", "salir": "huir",
    "flotar": "flotar", "volar": "flotar",
    "agacharse": "agacharse", "esconderse": "agacharse",
    "glitch": "glitch",
    "celebrar": "celebrar", "festejar": "celebrar",
}

CAMARAS = {
    "punch_in": "punch_in", "zoom_in": "punch_in", "acercar": "punch_in",
    "crash_zoom": "crash_zoom",
    "whip_left": "whip_left", "whip_right": "whip_right",
    "tilt": "tilt", "inclinar": "tilt",
    "orbit_l": "orbit_l", "orbit_r": "orbit_r", "orbit": "orbit_l",
    "wide": "wide", "plano_abierto": "wide",
    "shake": "shake", "zoom_out": "zoom_out", "alejar": "zoom_out",
}


def normalizar_accion(a):
    return ACCIONES.get(str(a or "").strip().lower().replace(" ", "_"), "idle")


def normalizar_camara(c):
    return CAMARAS.get(str(c or "").strip().lower().replace(" ", "_"), "")


class Muelle:
    """Resorte amortiguado de 1 grado de libertad (x sigue a obj con overshoot y asentamiento)."""
    __slots__ = ("x", "v", "obj", "w", "z")

    def __init__(self, x=0.0, obj=0.0, freq=3.4, zeta=0.46):
        self.x = float(x)
        self.v = 0.0
        self.obj = float(obj)
        self.set(freq, zeta)

    def set(self, freq, zeta):
        self.w = 2.0 * math.pi * float(freq)
        self.z = float(zeta)

    def ir(self, obj):
        self.obj = float(obj)

    def paso(self, dt):
        n = 3
        h = dt / n
        w2 = self.w * self.w
        z2 = 2.0 * self.z * self.w
        for _ in range(n):
            a = -w2 * (self.x - self.obj) - z2 * self.v
            self.v += a * h
            self.x += self.v * h
        return self.x


def _habla(ts, palabras, amp=9.0):
    """Rebote de 'hablar' sincronizado con cada palabra (WordBoundary de la voz)."""
    out = np.zeros(len(ts), dtype=np.float32)
    for p in (palabras or []):
        try:
            w0, w1 = float(p[0]), float(p[1])
        except Exception:
            continue
        d = max(0.10, min(0.22, (w1 - w0) + 0.06))
        u = (ts - w0) / d
        m = (u >= 0.0) & (u <= 1.0)
        out[m] += amp * np.sin(np.pi * u[m])
    return out


def _n_frames(dur):
    return max(3, int(round(float(dur) * FPS)) + 1)


# ==============================================================================
# PISTAS DE PERSONAJE
# ==============================================================================
def construir_pista_personaje(accion, dur, lado=0.0, fase=0.0, palabras=None, n=None):
    """Devuelve dict con arrays por frame (x, lift, sx, sy, rot, vis, polvo, lineas) y eventos.
    lado: -1 = personaje de la izquierda, +1 = derecha, 0 = solo/centro."""
    accion = normalizar_accion(accion)
    dur = float(dur)
    n = int(n) if n else _n_frames(dur)
    dt = 1.0 / FPS
    ts = np.arange(n, dtype=np.float32) * dt
    lado = float(lado)

    x = np.zeros(n, dtype=np.float32)
    lift = np.zeros(n, dtype=np.float32)
    sx = np.ones(n, dtype=np.float32)
    sy = np.ones(n, dtype=np.float32)
    rot = np.zeros(n, dtype=np.float32)
    vis = np.ones(n, dtype=np.float32)
    polvo = np.zeros(n, dtype=np.float32)
    lineas = np.zeros(n, dtype=np.float32)
    ev = []  # (t, tipo, valor): tipo en {"sfx","ono","sacudida","polvo","destello","lineas"}
    habla = _habla(ts, palabras) if palabras else np.zeros(n, dtype=np.float32)

    mx = Muelle(0, 0, 2.4, 0.58)
    mrot = Muelle(0, 0, 3.2, 0.45)
    msq = Muelle(0, 0, 4.0, 0.34)      # squash (+) / estiron (-)
    mesc = Muelle(1, 1, 2.8, 0.42)
    mlift = Muelle(0, 0, 2.4, 0.55)

    def _aplicar(i, q=0.0, e=1.0, extra_sy=1.0):
        sx[i] = (1.0 + 0.78 * q) * e
        sy[i] = (1.0 - q) * e * extra_sy

    if accion == "idle":
        for i, t in enumerate(ts):
            br = 0.012 * math.sin(2 * math.pi * 0.35 * t + fase)
            sy[i] = 1.0 + br
            sx[i] = 1.0 - br * 0.6
            rot[i] = 1.2 * math.sin(2 * math.pi * 0.3 * t + fase)
            lift[i] = 0.85 * habla[i]

    elif accion == "aparecer":
        mesc.x = 0.22
        mrot.x = -16.0 if lado >= 0 else 16.0
        for i, t in enumerate(ts):
            e = max(0.05, mesc.paso(dt))
            r = mrot.paso(dt)
            q = msq.paso(dt)
            _aplicar(i, q, e)
            rot[i] = r
            lift[i] = 0.8 * habla[i]
            vis[i] = min(1.0, t / 0.10)
        ev = [(0.02, "sfx", "pop"), (0.0, "sacudida", 3.0)]

    elif accion in ("entrar", "caminar"):
        lado_ini = lado if lado != 0 else -1.0
        vel_ini = 560.0 if accion == "entrar" else 520.0
        tfin = min(0.66, max(0.4, dur * 0.5)) if accion == "entrar" else dur * 0.7
        mx.x = lado_ini * vel_ini
        mx.set(2.15, 0.64) if accion == "entrar" else mx.set(1.55, 0.68)
        mx.ir(0)
        v_ant = mx.x
        parado = False
        for i, t in enumerate(ts):
            v = mx.paso(dt)
            r = mrot.paso(dt)
            q = msq.paso(dt)
            l = mlift.paso(dt)
            vel = (v - v_ant) / dt
            v_ant = v
            if accion == "entrar":
                env = max(0.0, 1.0 - t / tfin)
            else:
                env = min(1.0, abs(vel) / 340.0)
            bob = 15.0 * abs(math.sin(2 * math.pi * 2.8 * t + fase)) * env
            rec = 5.0 * math.sin(2 * math.pi * 2.8 * t + fase) * env - lado_ini * 6.0 * env
            x[i] = v
            lift[i] = bob + l + 0.85 * habla[i] * (0.35 + 0.65 * (1.0 - env))
            rot[i] = r + rec
            _aplicar(i, q + 0.025 * math.sin(2 * math.pi * 5.6 * t) * env)
            polvo[i] = env * 0.85
            lineas[i] = env * 0.35
            if not parado and t >= tfin:
                parado = True
                msq.x += 0.11
                ev += [(t, "polvo", 0.8), (t, "sacudida", 2.5), (t, "sfx", "pop")]
        if any(not parado for _ in (0,)):
            pass

    elif accion in ("entrar_salto", "caer"):
        lado_ini = lado if lado != 0 else -1.0
        if accion == "entrar_salto":
            mx.x = lado_ini * 230.0
            mx.set(2.2, 0.58)
            mx.ir(0)
            mrot.x = -lado_ini * 22.0
            L0 = 1080.0
            t_land = min(0.52, max(0.34, dur * 0.26))
        else:
            L0 = 1400.0
            t_land = min(0.56, max(0.4, dur * 0.3))
        aterrizo = False
        for i, t in enumerate(ts):
            v = mx.paso(dt)
            r = mrot.paso(dt)
            q = msq.paso(dt)
            esc = mesc.paso(dt)
            u = t / t_land
            lk = L0 * (1.0 - u * u) if u < 1.0 else 0.0
            if u >= 1.0:
                ub = (t - t_land) / 0.30
                if 0.0 <= ub <= 1.0:
                    lk += 4.0 * 58.0 * ub * (1.0 - ub)
            x[i] = v
            lift[i] = lk + 0.85 * habla[i] * min(1.0, max(0.0, (t - t_land - 0.3) / 0.2))
            rot[i] = r
            _aplicar(i, q, esc)
            if u >= 1.0 and not aterrizo:
                aterrizo = True
                msq.x += 0.25
                ev += [(t_land, "sacudida", 9.0), (t_land, "sfx", "hit"), (t_land, "polvo", 1.0),
                       (t_land, "ono", "¡PLOP!"), (t_land, "destello", 0.35)]
            if aterrizo and t >= t_land:
                polvo[i] = max(0.0, 1.0 - (t - t_land) / 0.32)
        ev.insert(0, (0.04, "sfx", "whoosh"))

    elif accion == "salto":
        tj = min(0.50, max(0.22, dur * 0.24))
        T = min(0.62, max(0.42, dur - tj - 0.4))
        H = 260.0
        listo = False
        salto = False
        aterrizo = False
        t_land = tj + T
        for i, t in enumerate(ts):
            q = msq.paso(dt)
            r = mrot.paso(dt)
            l = mlift.paso(dt)
            if not listo and t >= max(0.0, tj - 0.2):
                listo = True
                msq.x += 0.13
            if not salto and t >= tj:
                salto = True
                msq.x -= 0.19
                ev += [(tj, "ono", "¡BOING!"), (tj, "sfx", "whoosh"), (tj, "sacudida", 3.0)]
            u = (t - tj) / T
            lk = 4.0 * H * u * (1.0 - u) if 0.0 <= u <= 1.0 else 0.0
            if salto and (not aterrizo) and t >= t_land:
                aterrizo = True
                msq.x += 0.27
                ev += [(t_land, "sacudida", 9.0), (t_land, "sfx", "hit"), (t_land, "polvo", 1.0),
                       (t_land, "destello", 0.3)]
            en_aire = 0.0 < u < 1.0
            lift[i] = lk + 0.85 * habla[i] * (0.0 if en_aire else 1.0)
            rot[i] = r + 6.0 * math.sin(math.pi * max(0.0, min(1.0, u)))
            _aplicar(i, q)
            if aterrizo and t >= t_land:
                polvo[i] = max(0.0, 1.0 - (t - t_land) / 0.32)

    elif accion == "temblar":
        p0 = max(0.05, dur * 0.1)
        inicio = False
        for i, t in enumerate(ts):
            q = msq.paso(dt)
            r = mrot.paso(dt)
            e = mesc.paso(dt)
            if not inicio and t >= p0:
                inicio = True
                msq.ir(0.055)
                mesc.ir(0.95)
            amp = min(1.0, max(0.0, (t - p0) / 0.2)) if t >= p0 else 0.0
            x[i] = 4.5 * math.sin(2 * math.pi * 8.5 * t + fase) * amp
            rot[i] = r + 2.3 * math.sin(2 * math.pi * 10.5 * t + fase) * amp
            lift[i] = 0.7 * habla[i]
            _aplicar(i, q, e)
        ev = [(p0 + 0.05, "sfx", "pop")]

    elif accion == "asustado":
        t0 = max(0.16, min(0.36, dur * 0.1))
        T = 0.40
        H = 95.0
        afuera = lado if lado != 0 else 1.0
        iniciado = False
        calmado = False
        aterrizo = False
        t_land = t0 + T
        for i, t in enumerate(ts):
            q = msq.paso(dt)
            r = mrot.paso(dt)
            e = mesc.paso(dt)
            vx = mx.paso(dt)
            if not iniciado and t >= t0:
                iniciado = True
                mesc.ir(1.07)
                mx.ir(afuera * 78.0)
                mrot.ir((lado if lado != 0 else 1.0) * 10.0)
                msq.x -= 0.10
                ev += [(t0, "sacudida", 10.0), (t0, "sfx", "hit"), (t0, "ono", "¡AH!"),
                       (t0, "lineas", 1.0)]
            if iniciado and (not calmado) and t >= t0 + 0.55:
                calmado = True
                mx.ir(0.0)
                mrot.ir(0.0)
                mesc.ir(1.0)
            u = (t - t0) / T
            lk = 4.0 * H * u * (1.0 - u) if 0.0 <= u <= 1.0 else 0.0
            if iniciado and (not aterrizo) and t >= t_land:
                aterrizo = True
                msq.x += 0.14
                ev += [(t_land, "polvo", 0.7)]
            x[i] = vx
            lift[i] = lk + 0.6 * habla[i] * (0.0 if (iniciado and 0.0 < u < 1.0) else 1.0)
            rot[i] = r
            _aplicar(i, q, e)
            if iniciado:
                lineas[i] = max(0.0, 1.0 - (t - t0) / 0.34)
            if aterrizo and t >= t_land:
                polvo[i] = max(0.0, 1.0 - (t - t_land) / 0.3)

    elif accion == "senalar":
        t0 = max(0.08, min(0.3, dur * 0.08))
        lean = -lado * 10.0 if lado != 0 else 8.0
        inicio = False
        for i, t in enumerate(ts):
            q = msq.paso(dt)
            r = mrot.paso(dt)
            vx = mx.paso(dt)
            if not inicio and t >= t0:
                inicio = True
                mrot.set(2.6, 0.42)
                mrot.ir(lean)
                mx.ir(-lado * 36.0 if lado != 0 else 20.0)
                ev += [(t0, "sfx", "pop")]
            nod = 2.0 * math.sin(2 * math.pi * 2.3 * (t - t0)) if t >= t0 else 0.0
            x[i] = vx
            rot[i] = r + nod
            lift[i] = 0.85 * habla[i]
            _aplicar(i, q)

    elif accion == "huir":
        t0 = max(0.3, dur * 0.42)
        inicio = False
        direc = lado if lado != 0 else 1.0
        for i, t in enumerate(ts):
            q = msq.paso(dt)
            r = mrot.paso(dt)
            vx = mx.paso(dt)
            if not inicio and t >= t0:
                inicio = True
                mrot.ir(direc * 12.0)
                ev += [(t0, "sfx", "whoosh"), (t0, "ono", "¡ZAS!"), (t0, "sacudida", 4.0)]
            u = (t - t0) / 0.55
            if u > 0.0:
                kin = direc * 680.0 * (min(u, 1.25) ** 2.1)
                env = max(0.0, 1.0 - u) if u < 1.0 else 0.0
            else:
                kin = 0.0
                env = 0.0
            x[i] = vx + kin
            bob = 16.0 * abs(math.sin(2 * math.pi * 3.6 * t)) * env
            lift[i] = bob + 0.6 * habla[i] * (1.0 - min(1.0, max(0.0, u)))
            rot[i] = r + 5.0 * math.sin(2 * math.pi * 3.6 * t) * env
            _aplicar(i, q)
            polvo[i] = env * 0.8
            lineas[i] = env
            if u >= 1.0:
                vis[i] = 0.0

    elif accion == "flotar":
        mlift.set(2.0, 0.55)
        mlift.ir(150.0)
        mrot.set(1.7, 0.5)
        mrot.ir(-lado * 4.0 if lado != 0 else 0.0)
        for i, t in enumerate(ts):
            l = mlift.paso(dt)
            r = mrot.paso(dt)
            q = msq.paso(dt)
            e = mesc.paso(dt)
            sub = min(1.0, t / 0.5)
            hov = 24.0 * math.sin(2 * math.pi * 0.6 * t + fase) * sub
            roc = 4.0 * math.sin(2 * math.pi * 0.45 * t + fase) * sub
            lift[i] = l + hov + 0.7 * habla[i]
            rot[i] = r + roc
            _aplicar(i, q, e)
        ev = [(0.06, "sfx", "sparkle")]

    elif accion == "agacharse":
        t0 = max(0.06, dur * 0.1)
        inicio = False
        for i, t in enumerate(ts):
            q = msq.paso(dt)
            e = mesc.paso(dt)
            r = mrot.paso(dt)
            if not inicio and t >= t0:
                inicio = True
                msq.set(3.4, 0.5)
                msq.ir(0.27)
                mesc.ir(1.02)
                ev += [(t0, "sfx", "pop")]
            _aplicar(i, q, e)
            lift[i] = 0.6 * habla[i]
            rot[i] = r

    elif accion == "glitch":
        for i, t in enumerate(ts):
            racha = 1.0 if math.sin(2 * math.pi * 1.4 * t + fase) > 0.35 else 0.15
            x[i] = 3.5 * math.sin(2 * math.pi * 7.0 * t + fase) * racha
            rot[i] = 1.6 * math.sin(2 * math.pi * 9.0 * t + fase) * racha
            br = 0.012 * math.sin(2 * math.pi * 0.35 * t + fase)
            sy[i] = 1.0 + br
            sx[i] = 1.0 - br * 0.6
            lift[i] = 0.7 * habla[i]
        ev = [(0.12, "ono", "¡BZZT!"), (0.12, "sfx", "hit")]

    elif accion == "celebrar":
        for i, t in enumerate(ts):
            hu = ((t + fase * 0.17) % 0.44) / 0.44
            lk = 4.0 * 78.0 * hu * (1.0 - hu)
            rot[i] = 6.0 * math.sin(2 * math.pi * (t / 0.88) + fase)
            lift[i] = lk + 0.8 * habla[i]
            br = 0.02 * math.sin(2 * math.pi * (t / 0.44) + fase)
            sx[i] = 1.0 - br * 0.6
            sy[i] = 1.0 + br
        ev = [(0.05, "sfx", "boing"), (0.05, "ono", "¡WOO!")]

    else:  # respaldo: idle
        for i, t in enumerate(ts):
            lift[i] = 0.8 * habla[i]
            sy[i] = 1.0 + 0.012 * math.sin(2 * math.pi * 0.35 * t + fase)

    return {
        "accion": accion, "n": n, "dur": dur, "lado": lado,
        "x": x, "lift": lift, "sx": sx, "sy": sy, "rot": rot, "vis": vis,
        "polvo": polvo, "lineas": lineas, "habla": habla, "eventos": ev,
    }


# ==============================================================================
# PISTAS DE CAMARA
# ==============================================================================
def crear_pista_camara(camara, accion, dur, foco_x=0.5, n=None, semilla=0, sacudidas=None):
    """Camara virtual (z, cx, cy, roll, shake) con golpes de camara estilo Shorts virales."""
    cam = normalizar_camara(camara)
    if not cam:
        acc = normalizar_accion(accion)
        cam = {"entrar_salto": "punch_in", "caer": "punch_in", "salto": "punch_in",
               "asustado": "shake", "huir": "whip_left" if foco_x < 0.5 else "whip_right",
               "senalar": "punch_in", "aparecer": "crash_zoom", "flotar": "orbit_l",
               "temblar": "tilt", "glitch": "shake", "agacharse": "wide",
               "caminar": "orbit_r", "entrar": "wide", "celebrar": "punch_in"}.get(acc, "orbit_l")
    dur = float(dur)
    n = int(n) if n else _n_frames(dur)
    dt = 1.0 / FPS
    ts = np.arange(n, dtype=np.float32) * dt
    foco = float(max(0.0, min(1.0, foco_x)))

    mz = Muelle(1.0, 1.0, 2.4, 0.6)
    mcx = Muelle(0.5, 0.5, 2.4, 0.6)
    mcy = Muelle(0.525, 0.525, 2.4, 0.6)
    mro = Muelle(0.0, 0.0, 2.6, 0.5)
    sac = []  # (t, fuerza)

    if cam == "punch_in":
        mz.x = 1.0
        mz.set(2.5, 0.62)
        mz.ir(1.16)
        mcx.ir(0.5 + (foco - 0.5) * 0.24)
        mcy.ir(0.53)
    elif cam == "crash_zoom":
        mz.x = 1.50
        mz.set(4.0, 0.5)
        mz.ir(1.14)
        mcx.x = 0.5 + (foco - 0.5) * 0.6
        mcx.ir(0.5 + (foco - 0.5) * 0.22)
        mcy.ir(0.53)
        sac.append((0.0, 9.0))
    elif cam == "whip_left":
        mz.set(2.8, 0.6)
        mz.ir(1.13)
        mcx.x = 0.62
        mcx.set(3.0, 0.55)
        mcx.ir(0.5 + (foco - 0.5) * 0.25)
        mro.x = -2.2
        mro.ir(0.0)
    elif cam == "whip_right":
        mz.set(2.8, 0.6)
        mz.ir(1.13)
        mcx.x = 0.38
        mcx.set(3.0, 0.55)
        mcx.ir(0.5 + (foco - 0.5) * 0.25)
        mro.x = 2.2
        mro.ir(0.0)
    elif cam == "tilt":
        mz.set(2.2, 0.62)
        mz.ir(1.12)
        mro.ir(3.4 if semilla % 2 == 0 else -3.4)
        mcx.ir(0.5 + (foco - 0.5) * 0.2)
        mcy.ir(0.525)
    elif cam in ("orbit_l", "orbit_r"):
        mz.set(2.2, 0.62)
        mz.ir(1.13)
        mcy.ir(0.52)
    elif cam == "wide":
        mz.ir(1.045)
        mcx.ir(0.5)
        mcy.ir(0.52)
    elif cam == "shake":
        mz.set(2.6, 0.6)
        mz.ir(1.14)
        mcx.ir(0.5 + (foco - 0.5) * 0.22)
        mcy.ir(0.53)
        sac.append((0.0, 12.0))
    elif cam == "zoom_out":
        mz.x = 1.24
        mz.set(2.4, 0.62)
        mz.ir(1.04)
        mcx.ir(0.5)
        mcy.ir(0.52)

    sac.extend(sacudidas or [])
    # sacudida base para shake/orbit: pequena vibracion continua
    if cam in ("shake",):
        sac.append((dur * 0.5, 7.0))
    if cam in ("entrar_salto", "salto", "asustado") and not sac:
        sac.append((dur * 0.4, 4.0))

    z = np.zeros(n, dtype=np.float32)
    cx = np.zeros(n, dtype=np.float32)
    cy = np.zeros(n, dtype=np.float32)
    roll = np.zeros(n, dtype=np.float32)
    sac_amp = np.zeros(n, dtype=np.float32)
    for i, t in enumerate(ts):
        if cam in ("orbit_l", "orbit_r"):
            u = min(1.0, t / max(0.01, dur))
            s = u * u * (3 - 2 * u)  # smoothstep
            mcx.x = 0.565 - 0.13 * s if cam == "orbit_l" else 0.435 + 0.13 * s
        zz = mz.paso(dt)
        cxx = mcx.paso(dt)
        cyy = mcy.paso(dt)
        rr = mro.paso(dt)
        amp = 0.0
        for (te, fe) in sac:
            if t >= te:
                amp += fe * math.exp(-(t - te) * 7.5)
        if cam == "shake":
            amp += 3.0 + 1.5 * math.sin(2 * math.pi * 0.7 * t)
        sac_amp[i] = amp
        rng = random.Random(10007 * (semilla + 1) + i * 131)
        jx = (rng.random() - 0.5) * 2.0 * amp / 900.0
        jy = (rng.random() - 0.5) * 2.0 * amp / 1600.0
        jr = (rng.random() - 0.5) * 2.0 * amp * 0.09
        z[i] = max(1.0, zz)
        cx[i] = cxx + jx
        cy[i] = cyy + jy
        roll[i] = rr + jr

    return {"cam": cam, "n": n, "z": z, "cx": cx, "cy": cy, "roll": roll, "sac_amp": sac_amp}
