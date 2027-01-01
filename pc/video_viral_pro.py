# -*- coding: utf-8 -*-
"""
video_viral_pro.py - Motor de Videos Virales estilo TikTok/Shorts
Guion IA + voz (edge-tts con tiempos por palabra) + subtitulos palabra por palabra
(blanco con contorno negro, enfasis en rojo) + camara dinamica + escenas IA.

Creador: MACRA / Yosef Martinez

Modos de escenas:
  1) IA (generar_ia=True): genera cada escena con FLUX.1 Kontext (Hugging Face, gratis)
     usando a PGAMPLEYS y MACRA_GAMER como referencia. Se guardan en escenas_ia/auto_<ts>.
  2) EXTERNO: si hay imagenes (.png/.jpg/.jpeg/.webp) o clips (.mp4/.mov/.webm/.mkv)
     directamente en C:/MACRA/escenas_ia, se usan a pantalla completa (con zoom/paneo si
     son fotos). Ignora archivos que empiezan con '_' y subcarpetas auto_*.
  3) COMPUESTO: si no hay nada, MACRA dibuja escenas ilustradas del juego y coloca a
     PGAMPLEYS y MACRA_GAMER animados encima.
"""

import os
import re
import json
import math
import time
import random
import shutil
import asyncio
import subprocess
from datetime import datetime
from functools import lru_cache
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageOps, ImageEnhance, ImageFilter

import redes

BASE = Path("C:/MACRA").resolve()
CARPETA_ESCENAS = BASE / "escenas_ia"
CARPETA_PERSONAJES = BASE / "personajes"
CARPETA_VIDEOS = BASE / "videos_creados"
CARPETA_TMP = BASE / "capturas"

W, H, FPS = 720, 1280, 30
BW, BH = 900, 1600  # base 1.25x para zoom/paneo

EXT_IMG = (".png", ".jpg", ".jpeg", ".webp", ".bmp")
EXT_VID = (".mp4", ".mov", ".webm", ".mkv", ".avi")

EFECTOS = ("zoom_in", "zoom_out", "pan_left", "pan_right", "pan_up", "shake")

TIPOS = {
    "que_pasaria": (
        "Hipotesis loca estilo '¿Que pasaria si...?': cada escena muestra una consecuencia "
        "divertida o exagerada en cadena hasta un remate sorpresa."
    ),
    "pueblo": (
        "Terror/misterio estilo creepypasta 'NO ENTRES A ESTE PUEBLO': advertencia, "
        "cosas raras, desapariciones y giro final."
    ),
    "regla": (
        "Regla absurda estilo 'En este pueblo si haces X pasa Y': situaciones cada vez "
        "mas extremas y final gracioso."
    ),
    "top": "Ranking/top con gancho y remate (3 datos o 3 niveles, cuenta regresiva).",
}

VOCES = {
    "narrador": ("es-MX-JorgeNeural", "+8%", "-2Hz"),
    "energia": ("es-MX-JorgeNeural", "+18%", "+4Hz"),
    "chafita": ("es-MX-JorgeNeural", "+26%", "+22Hz"),
    "mujer": ("es-MX-DaliaNeural", "+8%", "+2Hz"),
}

# v2.6: UNA VOZ DISTINTA POR PERSONAJE (edge-tts gratis, sin API key).
# Cada personaje del elenco tiene su propia voz base + tono + velocidad para que se distinga
# al oirlo (como en los videos de storytime con voces); se usa en dialogos y narracion.
VOCES_PERSONAJES = {
    "pgam":    ("es-MX-JorgeNeural", "+16%", "+4Hz"),    # PGAMPLEYS: protagonista, energico
    "macra":   ("es-US-AlonsoNeural", "+2%", "-6Hz"),    # MACRA GAMER: amigo serio, neutro
    "crush":   ("es-MX-DaliaNeural", "+6%", "+6Hz"),     # LUNA: dulce
    "rosita":  ("es-CL-CatalinaNeural", "-14%", "-10Hz"),  # DOÑA ROSITA: abuelita lenta
    "tito":    ("es-AR-TomasNeural", "+14%", "+32Hz"),   # TITO: niño
    "beto":    ("es-CO-GonzaloNeural", "+8%", "-1Hz"),   # BETO EL CARTERO
    "pancho":  ("es-PE-AlexNeural", "+2%", "-6Hz"),      # PANCHO EL PANADERO
    "bruno":   ("es-EC-LuisNeural", "-2%", "-2Hz"),      # BRUNO EL ALDEANO
    "herrera": ("es-CO-SalomeNeural", "-8%", "-8Hz"),    # DOÑA HERRERA
    "tuk":     ("es-PR-VictorNeural", "-22%", "-24Hz"),  # TUK EL GOLEM: grave y lento
    "mateo":   ("es-UY-MateoNeural", "+2%", "-4Hz"),     # MATEO
    "valeria": ("es-AR-ElenaNeural", "+8%", "+4Hz"),     # VALERIA
    "profe":   ("es-HN-CarlosNeural", "-8%", "-4Hz"),    # PROFE RAMIREZ
    "extra":   ("es-BO-MarceloNeural", "+6%", "+2Hz"),   # PERSONAJE EXTRA
}
for _pj, _voz in VOCES_PERSONAJES.items():
    VOCES["pj_" + _pj] = _voz

PALABRAS_VACIAS = {
    "porque", "cuando", "donde", "tambien", "siempre", "nunca", "entonces", "ahora",
    "todos", "todo", "pero", "para", "como", "este", "esta", "esto", "estos", "estas",
    "tiene", "tengo", "puede", "hacer", "hace", "desde", "hasta", "entre", "sobre",
    "aunque", "mientras", "despues", "antes", "nadie", "algo", "nada", "mas", "otra", "otro",
}


# ==============================================================================
# UTILIDADES GENERALES
# ==============================================================================

def _avisar(progreso_fn, msg):
    print(msg)
    if progreso_fn:
        try:
            progreso_fn(msg)
        except Exception:
            pass


def _limpiar_texto(s):
    s = str(s or "").strip()
    s = re.sub(r"[*_`#]+", "", s)
    s = s.strip('"\'“”‘’ ')
    s = re.sub(r"[\U0001F000-\U0001FAFF\u2600-\u27BF]", "", s)
    s = re.sub(r"\s+", " ", s).strip()
    return s


@lru_cache(maxsize=128)
def _fuente(tamano):
    wdir = os.environ.get("WINDIR", r"C:\Windows")
    for f in ("ariblk.ttf", "impact.ttf", "seguibl.ttf", "arialbd.ttf"):
        r = os.path.join(wdir, "Fonts", f)
        if os.path.exists(r):
            try:
                return ImageFont.truetype(r, int(tamano))
            except Exception:
                pass
    return ImageFont.load_default()


def _parse_json(raw):
    if not raw or not isinstance(raw, str):
        return None
    m = re.search(r"\{.*\}", raw, re.DOTALL)
    if not m:
        return None
    txt = m.group(0)
    try:
        return json.loads(txt)
    except Exception:
        pass
    try:
        txt2 = re.sub(r"```json|```", "", txt).strip()
        return json.loads(txt2)
    except Exception:
        return None


# ==============================================================================
# GUION VIRAL CON IA (con respaldo local si la IA falla)
# ==============================================================================

def _auto_enfasis(texto):
    cands = []
    for w in re.findall(r"[A-Za-zÁÉÍÓÚÜÑáéíóúüñ0-9]+", texto):
        lw = w.lower()
        if lw in PALABRAS_VACIAS or len(lw) < 5:
            continue
        cands.append((len(lw), w))
    if not cands:
        return []
    cands.sort(reverse=True)
    return [cands[0][1]]


def _normalizar_nombres(s):
    s = str(s or "")
    s = re.sub(r"\bMACRA[\s_\-]*GAMER\b", "MACRA_GAMER", s, flags=re.IGNORECASE)
    s = re.sub(r"\bPGAM[A-Z]+\b", "PGAMPLEYS", s, flags=re.IGNORECASE)
    return s


def _guion_ia(tema, juego, tipo, config_ia):
    desc_tipo = TIPOS.get(tipo, TIPOS["que_pasaria"])
    prompt = f"""Eres el mejor guionista de videos virales de TikTok/Shorts en espanol mexicano.
Crea el guion de un video vertical de {juego.upper()} con el tema: "{tema}".
Estilo: {desc_tipo}

Personajes:
- PGAMPLEYS: chavo rubio de pelo parado con chamarra naranja.
- MACRA_GAMER: chavo con gorra negra, cubrebocas negro con rosa y armadura oscura.
- MACRA (solo si el tema la menciona): la asistente de IA holografica azul; NO es lo mismo que MACRA_GAMER, no los confundas.

Reglas:
- Exactamente 9 escenas. La escena 1 es el gancho mas fuerte y plantea el tema (estilo "Que pasaria si..."). La escena 9 tiene un remate o giro gracioso.
- Cada "texto" es UNA frase corta de 5 a 11 palabras, facil de narrar en voz alta, con humor o drama, espanol mexicano coloquial, sin emojis, sin comillas, sin hashtags.
- Escribe con ortografia correcta y palabras reales (nada de inventos ni ingles a medias).
- Los nombres van SIEMPRE en mayusculas y exactos: PGAMPLEYS y MACRA_GAMER (nunca "Macragamer", "Macra Gamer" ni "PGAM").
- "enfasis": 1 o 2 palabras exactas COPIADAS LITERALMENTE de "texto" (deben aparecer tal cual) que se veran en rojo.
- "visual": prompt en INGLES de 25 a 40 palabras para generar la imagen 9:16 de esa escena con IA. Debe describir UNA accion clara e incluir SIEMPRE a los dos protagonistas: PGAMPLEYS (blonde spiky hair, orange puffer jacket) y MACRA_GAMER (black cap, black and pink face mask, dark armor), aunque sea uno al fondo reaccionando. Agrega lugar, accion y emocion. Sin texto, letreros ni subtitulos legibles en la imagen.
- "efecto": uno de zoom_in, zoom_out, pan_left, pan_right, pan_up, shake.
Responde SOLO con JSON valido con esta forma:
{{"titulo": "...", "escenas": [{{"texto": "...", "enfasis": ["..."], "visual": "...", "efecto": "zoom_in"}}]}}"""
    mejor = None
    for intento in range(2):
        try:
            raw = redes._pedir_texto_ia(prompt, config_ia)
        except Exception:
            raw = ""
        data = _parse_json(raw)
        if isinstance(data, dict) and isinstance(data.get("escenas"), list) and data.get("escenas"):
            mejor = data
            break
        if intento == 0:
            time.sleep(1.2)
    data = mejor
    if not isinstance(data, dict):
        return None
    esc = data.get("escenas")
    if not isinstance(esc, list) or not esc:
        return None
    limpias = []
    for e in esc:
        if not isinstance(e, dict):
            continue
        txt = _normalizar_nombres(_limpiar_texto(e.get("texto", "")))
        if not txt:
            continue
        enf = e.get("enfasis") or e.get("énfasis") or []
        if isinstance(enf, str):
            enf = [enf]
        enf = [_normalizar_nombres(str(x).strip()) for x in enf if str(x).strip()][:3]
        if not enf:
            enf = _auto_enfasis(txt)
        ef = str(e.get("efecto", "zoom_in")).lower().strip()
        if ef not in EFECTOS:
            ef = "zoom_in"
        limpias.append({
            "texto": txt, "enfasis": enf,
            "visual": _normalizar_nombres(str(e.get("visual", "")).strip()),
            "efecto": ef,
        })
    if not limpias:
        return None
    titulo = _normalizar_nombres(_limpiar_texto(data.get("titulo", ""))) or tema
    return {"titulo": titulo, "escenas": limpias}


def _guion_respaldo(tema, juego):
    t = tema.strip().rstrip(".")
    base = [
        ("Esto es lo que nadie te contó.", ["nadie"], "zoom_in"),
        ("Lo que voy a contarte parece mentira.", ["mentira"], "zoom_in"),
        ("Todo empieza como un día normal.", ["normal"], "pan_right"),
        ("Pero al cruzar la entrada todo cambia.", ["cambia"], "shake"),
        ("Las reglas de este lugar son raras.", ["raras"], "zoom_out"),
        ("Si rompes una, ya no hay vuelta atrás.", ["rompes"], "pan_up"),
        ("Cada vez que te acercas, algo te observa.", ["observa"], "shake"),
        ("Y justo cuando crees que todo terminó...", ["terminó"], "zoom_out"),
        ("El final te va a dejar pensando.", ["final"], "zoom_in"),
    ]
    return {
        "titulo": t[:70],
        "escenas": [
            {"texto": tx, "enfasis": enf, "efecto": ef,
             "visual": f"Vertical 9:16 viral game scene: {t} ({juego}), cinematic lighting, detailed, no text"}
            for tx, enf, ef in base
        ],
    }


# ==============================================================================
# VOZ CON TIEMPOS POR PALABRA (edge-tts WordBoundary) + RESPALDO SAPI
# ==============================================================================

def _palabras_por_texto(texto, dur):
    toks = [t for t in re.split(r"\s+", texto.strip()) if t]
    if not toks:
        return []
    pesos = [max(2, len(t)) for t in toks]
    total = float(sum(pesos))
    t = 0.05
    out = []
    for tok, p in zip(toks, pesos):
        d = max(0.08, (dur - 0.10) * p / total)
        out.append((t, t + d, tok))
        t += d
    return out


def _tts_con_palabras(texto, ruta_mp3, perfil="narrador"):
    """Devuelve (ok, [(ini, fin, palabra), ...]). Usa edge-tts con WordBoundary."""
    voz, rate, pitch = VOCES.get(perfil, VOCES["narrador"])
    palabras = []

    try:
        import edge_tts

        async def _run():
            comm = edge_tts.Communicate(texto, voz, rate=rate, pitch=pitch, boundary="WordBoundary")
            with open(ruta_mp3, "wb") as f:
                async for ev in comm.stream():
                    if ev["type"] == "audio":
                        f.write(ev["data"])
                    elif ev["type"] == "WordBoundary":
                        ini = ev["offset"] / 1e7
                        palabras.append((ini, ini + ev["duration"] / 1e7, ev["text"]))

        asyncio.run(_run())
        if os.path.exists(ruta_mp3) and os.path.getsize(ruta_mp3) > 400:
            return True, palabras
    except Exception:
        palabras = []

    # Respaldo: voz de Windows (SAPI)
    try:
        ruta_wav = str(Path(ruta_mp3).with_suffix(".wav"))
        txt_safe = re.sub(r'["\'`]', "", texto)
        ps_cmd = (
            "Add-Type -AssemblyName System.Speech; "
            "$s = New-Object System.Speech.Synthesis.SpeechSynthesizer; "
            "$s.Rate = 2; "
            f'$s.SetOutputToWaveFile("{ruta_wav}"); '
            f'$s.Speak("{txt_safe}"); '
            "$s.Dispose()"
        )
        subprocess.run(["powershell", "-NoProfile", "-Command", ps_cmd], timeout=40, capture_output=True)
        if os.path.exists(ruta_wav) and os.path.getsize(ruta_wav) > 400:
            return True, [("wav", ruta_wav, palabras)]
    except Exception:
        pass
    return False, []


# ==============================================================================
# SUBTITULOS PALABRA POR PALABRA
# ==============================================================================

def _norm_token(w):
    s = re.sub(r"[^\wáéíóúüñ]+", "", str(w).lower())
    return s


def _norm_sin_acentos(w):
    return _norm_token(w).translate(str.maketrans("áéíóúüñ", "aeiouun"))


def _frases_enfasis(enfasis):
    frases = []
    for k in (enfasis or []):
        toks = [_norm_sin_acentos(x) for x in re.split(r"\s+", str(k).strip()) if _norm_sin_acentos(x)]
        if toks:
            frases.append(toks)
    return frases


def _marcas_enfasis(tokens, frases):
    """Devuelve una tupla de bool por palabra: True si esa palabra va en rojo."""
    norm = [_norm_sin_acentos(t) for t in tokens]
    mask = [False] * len(tokens)
    for frase in frases:
        L = len(frase)
        encontrado = False
        for i in range(0, len(norm) - L + 1):
            if norm[i:i + L] == frase:
                for j in range(i, i + L):
                    mask[j] = True
                encontrado = True
        if not encontrado:
            # tolerancia: si la frase no calzo exacto, marca las palabras sueltas
            for i, t in enumerate(norm):
                if t and t in frase:
                    mask[i] = True
    return tuple(mask)


def _crear_chunks(palabras, enfasis, dur_total):
    """Agrupa palabras en bloques de 1-3 palabras (max ~17 chars) con tiempos y marcas de enfasis."""
    chunks = []
    actual = []
    frases = _frases_enfasis(enfasis)

    def cerrar():
        if not actual:
            return
        t0 = actual[0][0]
        t1 = actual[-1][1]
        tokens = [p[2] for p in actual]
        mask = _marcas_enfasis(tokens, frases)
        chunks.append({
            "t0": t0, "t1": t1, "tokens": tokens, "texto": " ".join(tokens),
            "marcas": mask, "enfasis": any(mask),
        })
        actual.clear()

    for p in palabras:
        w = str(p[2]).strip()
        if not w:
            continue
        if actual:
            largo = sum(len(x[2]) + 1 for x in actual) + len(w)
            if len(actual) >= 3 or largo > 17:
                cerrar()
        actual.append((float(p[0]), float(p[1]), w))
        if re.search(r"[.!?…,;:]$", w):
            cerrar()
    cerrar()
    # tiempo de fin de cada bloque = inicio del siguiente (o fin de escena)
    for i, c in enumerate(chunks):
        c["t_fin"] = chunks[i + 1]["t0"] if i + 1 < len(chunks) else max(float(dur_total), c["t1"] + 0.25)
        c["t0"] = max(0.0, c["t0"])
    return chunks


def _wrap_tokens(draw, tokens, font, max_w):
    """Agrupa indices de palabras en lineas que quepan en max_w (con contorno)."""
    lineas, cur = [], []
    for i in range(len(tokens)):
        cand = cur + [i]
        texto = " ".join(tokens[j] for j in cand)
        try:
            bb = draw.textbbox((0, 0), texto, font=font, stroke_width=8)
            ancho = bb[2] - bb[0]
        except Exception:
            ancho = len(texto) * font.size * 0.62
        if cur and ancho > max_w:
            lineas.append(cur)
            cur = [i]
        else:
            cur = cand
    if cur:
        lineas.append(cur)
    return lineas


_CACHE_CAPTION = {}
_SCRATCH_IMG = Image.new("RGB", (8, 8))
_SCRATCH_DRAW = ImageDraw.Draw(_SCRATCH_IMG)


def _layout_caption(tokens, marcas, pop_on):
    key = (tuple(tokens), tuple(bool(m) for m in marcas), bool(pop_on))
    if key in _CACHE_CAPTION:
        return _CACHE_CAPTION[key]
    max_w = W - 80
    draw = _SCRATCH_DRAW
    size_base = 98 if pop_on else 88
    elegido = None
    for size in range(size_base, 46, -6):
        font = _fuente(size)
        lineas = _wrap_tokens(draw, tokens, font, max_w)
        if len(lineas) <= 2:
            ok = True
            for idxs in lineas:
                ln = " ".join(tokens[j] for j in idxs)
                try:
                    bb = draw.textbbox((0, 0), ln, font=font, stroke_width=8)
                    if (bb[2] - bb[0]) > max_w:
                        ok = False
                        break
                except Exception:
                    pass
            if ok:
                elegido = (font, size, lineas)
                break
    if elegido is None:
        font = _fuente(50)
        elegido = (font, 50, _wrap_tokens(draw, tokens, font, max_w))
    font, size, lineas = elegido

    space_w = draw.textlength(" ", font=font) + max(2, int(size * 0.035))
    word_w = [draw.textlength(w, font=font) for w in tokens]
    line_h = int(size * 1.10)
    y_centro = int(H * 0.61)
    total_h = line_h * len(lineas)
    y0 = y_centro - total_h // 2 + line_h // 2
    pos = []  # (x, y, palabra, va_en_rojo)
    for li, idxs in enumerate(lineas):
        total_w = sum(word_w[j] for j in idxs) + space_w * (len(idxs) - 1)
        x = (W - total_w) / 2.0
        y = y0 + li * line_h
        for j in idxs:
            pos.append((x, y, tokens[j], bool(marcas[j]) if j < len(marcas) else False))
            x += word_w[j] + space_w
    layout = (font, pos)
    _CACHE_CAPTION[key] = layout
    return layout


_CACHE_CAPTION_IMG = {}


def _render_caption_layer(tokens, marcas, pop_on):
    """Pre-renderiza el bloque de subtitulo (sombra + palabras) en una capa RGBA y la cachea."""
    key = (tuple(tokens), tuple(bool(m) for m in marcas), bool(pop_on))
    cached = _CACHE_CAPTION_IMG.get(key)
    if cached is not None:
        return cached
    font, pos = _layout_caption(tokens, marcas, pop_on)
    size = font.size
    y_top = max(0, int(min(p[1] for p in pos) - size))
    y_bot = min(H, int(max(p[1] for p in pos) + size + 16))
    if y_bot <= y_top:
        y_bot = min(H, y_top + size * 2)
    layer = Image.new("RGBA", (W, y_bot - y_top), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    for x, y, w, _e in pos:
        d.text((x, y + 7 - y_top), w, font=font, fill=(0, 0, 0, 255), anchor="lm", stroke_width=12, stroke_fill=(0, 0, 0, 255))
    for x, y, w, e in pos:
        fill = (255, 52, 52, 255) if e else (255, 255, 255, 255)
        d.text((x, y - y_top), w, font=font, fill=fill, anchor="lm", stroke_width=8, stroke_fill=(0, 0, 0, 255))
    cached = (layer, y_top)
    if len(_CACHE_CAPTION_IMG) > 500:
        _CACHE_CAPTION_IMG.clear()
    _CACHE_CAPTION_IMG[key] = cached
    return cached


def _dibujar_caption(frame, tokens, marcas=None, pop=0.0):
    if isinstance(tokens, str):
        tokens = [w for w in tokens.split() if w]
        if isinstance(marcas, bool):
            marcas = tuple(marcas for _ in tokens)
    tokens = [str(w) for w in (tokens or []) if str(w).strip()]
    if not tokens:
        return
    if not marcas or len(marcas) != len(tokens):
        marcas = tuple(False for _ in tokens)
    layer, y_top = _render_caption_layer(tokens, marcas, pop > 0.35)
    frame.paste(layer, (0, y_top), layer)


# ==============================================================================
# ESCENAS VISUALES
# ==============================================================================

def _lerp(c1, c2, u):
    return tuple(int(c1[i] + (c2[i] - c1[i]) * u) for i in range(3))


def _crear_escena_fondo(juego, idx, w=BW, h=BH):
    """Dibuja una escena ilustrada (pueblo/ciudad/paisaje) como fondo para los personajes."""
    rnd = random.Random(idx * 977 + 13)
    juego = (juego or "").lower()
    paletas = [
        {"cielo": ((24, 16, 60), (255, 120, 80)), "suelo": ((60, 40, 46), (18, 14, 20)), "casa": (36, 26, 46), "ventana": (255, 214, 110), "sol": (255, 220, 160), "noche": False},
        {"cielo": ((8, 12, 40), (70, 50, 130)), "suelo": ((28, 30, 52), (8, 10, 22)), "casa": (20, 20, 38), "ventana": (255, 230, 130), "sol": (240, 240, 255), "noche": True},
        {"cielo": ((70, 150, 235), (190, 230, 255)), "suelo": ((96, 66, 44), (50, 34, 24)), "casa": (200, 190, 170), "ventana": (255, 226, 130), "sol": (255, 250, 200), "noche": False},
        {"cielo": ((16, 10, 26), (120, 30, 60)), "suelo": ((40, 22, 28), (12, 8, 10)), "casa": (30, 18, 28), "ventana": (255, 120, 80), "sol": (255, 180, 140), "noche": True},
    ]
    if juego == "minecraft":
        pal = paletas[2] if idx % 2 else paletas[0]
    elif juego == "roblox":
        pal = paletas[2] if idx % 3 == 0 else paletas[1]
    elif juego == "freefire":
        pal = paletas[0] if idx % 2 else paletas[3]
    else:
        pal = paletas[idx % len(paletas)]

    im = Image.new("RGB", (w, h), pal["cielo"][0])
    d = ImageDraw.Draw(im)
    hor = int(h * 0.58)

    # cielo con degradado
    for y in range(hor):
        d.line([(0, y), (w, y)], fill=_lerp(pal["cielo"][0], pal["cielo"][1], y / float(hor)))

    # estrellas
    if pal["noche"]:
        for _ in range(90):
            sx = rnd.randint(0, w - 1)
            sy = rnd.randint(0, int(hor * 0.78))
            r = rnd.choice([1, 1, 2])
            d.ellipse([sx - r, sy - r, sx + r, sy + r], fill=(235, 235, 255))

    # sol / luna con halo
    sx = rnd.randint(int(w * 0.15), int(w * 0.85))
    sy = rnd.randint(int(hor * 0.18), int(hor * 0.45))
    sr = rnd.randint(58, 88)
    halo = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    hd = ImageDraw.Draw(halo)
    for k, rr in enumerate((sr * 2.6, sr * 2.0, sr * 1.6)):
        hd.ellipse([sx - rr, sy - rr, sx + rr, sy + rr], fill=pal["sol"] + (18 + k * 14,))
    halo = halo.filter(ImageFilter.GaussianBlur(24))
    im = Image.alpha_composite(im.convert("RGBA"), halo).convert("RGB")
    d = ImageDraw.Draw(im)
    d.ellipse([sx - sr, sy - sr, sx + sr, sy + sr], fill=pal["sol"])

    # nubes
    col_nube = _lerp(pal["cielo"][1], (255, 255, 255), 0.45)
    for _ in range(4):
        cx = rnd.randint(0, w)
        cy = rnd.randint(int(hor * 0.12), int(hor * 0.48))
        cw = rnd.randint(140, 320)
        for dx, dy, ww, hh in ((0, 0, cw, 34), (-cw * 0.18, -16, cw * 0.5, 36), (cw * 0.2, -20, cw * 0.45, 40)):
            d.ellipse([cx + dx, cy + dy, cx + dx + ww, cy + dy + hh], fill=col_nube)

    # montanas lejanas
    for col, base_h in ((tuple(int(c * 0.55) for c in pal["casa"]), 0.12), (pal["casa"], 0.07)):
        pts = [(0, hor)]
        x = 0
        while x <= w:
            pts.append((x, int(hor - h * base_h * (0.35 + rnd.random()))))
            x += rnd.randint(90, 200)
        pts.append((w, hor))
        d.polygon(pts, fill=col)

    # casas / edificios
    if juego == "freefire":
        x = -20
        while x < w:
            bw = rnd.randint(80, 150)
            bh = rnd.randint(int(h * 0.10), int(h * 0.30))
            d.rectangle([x, hor - bh, x + bw, hor + 10], fill=pal["casa"])
            for wy in range(hor - bh + 18, hor - 12, 32):
                for wx in range(x + 12, x + bw - 14, 26):
                    if rnd.random() < 0.45:
                        col = rnd.choice([pal["ventana"], (80, 200, 255), (255, 80, 160)])
                        d.rectangle([wx, wy, wx + 12, wy + 16], fill=col)
            x += bw + rnd.randint(6, 26)
    else:
        x = rnd.randint(-30, 20)
        while x < w:
            bw = rnd.randint(90, 170)
            walls_h = rnd.randint(int(h * 0.09), int(h * 0.17))
            top = hor + 14
            d.rectangle([x, top - walls_h, x + bw, top], fill=pal["casa"])
            roof_h = rnd.randint(34, 66)
            techo = tuple(max(0, int(c * 0.75)) for c in pal["casa"])
            d.polygon([(x - 12, top - walls_h), (x + bw / 2.0, top - walls_h - roof_h), (x + bw + 12, top - walls_h)], fill=techo)
            for wi in range(2):
                if rnd.random() < 0.8:
                    wx = x + 16 + wi * int(bw * 0.48)
                    wy = top - walls_h + 26
                    d.rectangle([wx, wy, wx + 24, wy + 30], fill=pal["ventana"])
                    d.rectangle([wx + 11, wy, wx + 13, wy + 30], fill=(20, 14, 20))
            dxp = x + int(bw * 0.42)
            d.rectangle([dxp, top - 54, dxp + 26, top], fill=(24, 16, 22))
            x += bw + rnd.randint(10, 50)

    # suelo con degradado
    for y in range(hor, h):
        u = (y - hor) / float(h - hor)
        d.line([(0, y), (w, y)], fill=_lerp(pal["suelo"][0], pal["suelo"][1], u))
    # camino
    d.polygon([(w * 0.30, hor), (w * 0.70, hor), (w * 0.98, h), (w * 0.02, h)],
              fill=_lerp(pal["suelo"][0], (255, 255, 255), 0.06))

    # postes de luz con brillo
    for k in range(3):
        px = int(w * (0.12 + 0.32 * k + rnd.uniform(-0.03, 0.03)))
        py = int(hor + (h - hor) * (0.10 + 0.26 * k))
        ph = int(h * (0.16 + 0.05 * k))
        grosor = max(4, int(8 - k * 2))
        d.line([(px, py), (px, py - ph)], fill=(24, 22, 30), width=grosor)
        d.line([(px, py - ph), (px + int(26 + k * 8), py - ph)], fill=(24, 22, 30), width=grosor)
        gx = px + int(26 + k * 8)
        gy = py - ph + 6
        glow = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        gd = ImageDraw.Draw(glow)
        gr = int(70 - k * 12)
        for rr, a in ((gr, 40), (int(gr * 0.6), 80), (int(gr * 0.25), 170)):
            gd.ellipse([gx - rr, gy - rr, gx + rr, gy + rr], fill=pal["ventana"] + (a,))
        glow = glow.filter(ImageFilter.GaussianBlur(14))
        im = Image.alpha_composite(im.convert("RGBA"), glow).convert("RGB")
        d = ImageDraw.Draw(im)
        d.ellipse([gx - 7, gy - 7, gx + 7, gy + 7], fill=pal["ventana"])

    # niebla
    fog = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    fd = ImageDraw.Draw(fog)
    for k in range(6):
        fy = hor + int((h - hor) * (0.05 + 0.12 * k))
        a = int(70 - k * 9)
        fd.ellipse([-w * 0.3 + rnd.randint(-80, 80), fy - 40, w * 1.3, fy + 90], fill=(220, 225, 235, max(0, a)))
    fog = fog.filter(ImageFilter.GaussianBlur(30))
    im = Image.alpha_composite(im.convert("RGBA"), fog).convert("RGB")

    # vineta
    vig = Image.new("L", (w, h), 0)
    vd = ImageDraw.Draw(vig)
    vd.ellipse([-int(w * 0.35), -int(h * 0.15), int(w * 1.35), int(h * 1.15)], fill=255)
    vig = vig.filter(ImageFilter.GaussianBlur(120))
    im = Image.composite(im, Image.new("RGB", (w, h), (0, 0, 0)), vig)
    return im


def _cargar_sprites():
    out = {}
    for nombre, clave in (("PGAMPLEYS.png", "pgam"), ("MACRA_GAMER.png", "macra")):
        r = CARPETA_PERSONAJES / nombre
        if not r.exists():
            continue
        try:
            im = Image.open(r).convert("RGBA")
            bbox = im.getchannel("A").getbbox()
            if bbox:
                im = im.crop(bbox)
            out[clave] = im
        except Exception:
            pass
    return out


def _pegar_personajes(frame, sprites, t, idx):
    hablante = "pgam" if idx % 2 == 0 else "macra"
    for clave, izq, fase in (("pgam", True, 0.0), ("macra", False, 1.7)):
        spr = sprites.get(clave)
        if spr is None:
            continue
        habla = (clave == hablante)
        if habla:
            hh = 500 + int(abs(math.sin(t * 9.0 + fase)) * 14)
            bob = int(abs(math.sin(t * 9.0 + fase)) * 10)
        else:
            hh = 470 + int(math.sin(t * 2.2 + fase) * 5)
            bob = 0
        ratio = hh / float(spr.height)
        sw = max(1, int(spr.width * ratio))
        im = spr.resize((sw, hh), Image.Resampling.LANCZOS)
        if not habla:
            im = ImageEnhance.Brightness(im).enhance(0.86)
        x = 16 if izq else W - sw - 16
        y = H - hh - 170 - bob
        frame.paste(im, (x, y), im)


def _cargar_visuales_externos():
    """Imagenes/clips que el usuario puso directamente en C:/MACRA/escenas_ia
    (ignora archivos que empiezan con '_' o '.', como la referencia de personajes,
    y tambien ignora subcarpetas como auto_*)."""
    if not CARPETA_ESCENAS.exists():
        return []
    return sorted(
        [f for f in CARPETA_ESCENAS.iterdir()
         if f.is_file() and not f.name.startswith(("_", ".")) and f.suffix.lower() in EXT_IMG + EXT_VID],
        key=lambda p: p.name.lower(),
    )


def _preparar_img_externa(ruta):
    with Image.open(ruta) as im:
        return ImageOps.fit(im.convert("RGB"), (BW, BH), method=Image.Resampling.LANCZOS)


def _extraer_frames_video(ruta, carpeta):
    import imageio_ffmpeg
    ff = imageio_ffmpeg.get_ffmpeg_exe()
    carpeta.mkdir(parents=True, exist_ok=True)
    pat = str(carpeta / "f_%05d.jpg")
    vf = f"fps={FPS},scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},setsar=1"
    subprocess.run(
        [ff, "-y", "-i", str(ruta), "-vf", vf, "-q:v", "4", pat],
        capture_output=True, timeout=900,
    )
    return sorted(carpeta.glob("f_*.jpg"))


def _escenas_ia_existentes(carpeta):
    """Busca clips/imagenes ya generados en una carpeta auto_* (01.mp4, 01.png, 02.mp4...).
    Devuelve {indice_0based: ruta} usando el primer formato disponible por numero."""
    out = {}
    carpeta = Path(carpeta) if carpeta else None
    if not carpeta or not carpeta.exists():
        return out
    for i in range(1, 13):
        for ext in EXT_VID + EXT_IMG:
            p = carpeta / f"{i:02d}{ext}"
            if p.exists() and p.stat().st_size > 4096:
                out[i - 1] = str(p)
                break
    return out


def _param_camara(t, dur, efecto):
    u = max(0.0, min(1.0, t / max(0.01, dur)))
    z, ox, oy = 1.0 + 0.10 * u, 0.5, 0.5
    if efecto == "zoom_out":
        z = 1.12 - 0.12 * u
    elif efecto == "pan_left":
        z, ox = 1.10, 0.62 - 0.24 * u
    elif efecto == "pan_right":
        z, ox = 1.10, 0.38 + 0.24 * u
    elif efecto == "pan_up":
        z, oy = 1.10, 0.60 - 0.20 * u
    elif efecto == "shake":
        z = 1.07 + 0.03 * math.sin(t * 9.0)
        ox = 0.5 + 0.025 * math.sin(t * 31.0)
        oy = 0.5 + 0.02 * math.cos(t * 27.0)
    if t < 0.22:
        z += 0.05 * (1.0 - t / 0.22)
    return z, ox, oy


# ==============================================================================
# MOTOR PRINCIPAL
# ==============================================================================

def generar_video_viral_pro(tema, juego="freefire", tipo="que_pasaria", config_ia=None,
                            ruta_musica="", voz_perfil=None, generar_ia=False,
                            confirmar_fn=None, log_fn=None, progreso_fn=None, detener_event=None,
                            guion=None, carpeta_ia=None):
    """
    Genera un video viral vertical (720x1280, 30fps) con:
    - Guion IA (Gemini) estilo TikTok
    - Voz edge-tts (narrador) con tiempos por palabra
    - Subtitulos palabra por palabra (blanco + palabra clave en rojo, contorno negro)
    - Escenas:
        * generar_ia=True -> genera cada escena con FLUX Kontext (Hugging Face, gratis)
          manteniendo a PGAMPLEYS y MACRA_GAMER consistentes (carpeta escenas_ia/auto_<ts>)
        * si hay imagenes/clips en C:/MACRA/escenas_ia (puestos por el usuario) se usan
        * si falta una escena IA o no hay nada, se usa escena ilustrada local
    Extras:
        guion: dict ya generado ({"titulo":..., "escenas":[...]}) para saltar la IA de texto.
        carpeta_ia: carpeta con clips/imagenes ya hechos (01.mp4, 01.png, ...) para usarlos tal cual.
    Devuelve la ruta del MP4 o None.
    """
    try:
        from moviepy import VideoClip, AudioFileClip, CompositeAudioClip, concatenate_audioclips
    except Exception as e:
        _avisar(progreso_fn, f"[ERROR]: Falta moviepy: {e}")
        return None

    tema = (tema or "").strip()
    juego = (juego or "freefire").strip().lower()
    if not tema:
        tema = f"vivir en {juego}"
    tipo = (tipo or "que_pasaria").strip().lower()

    CARPETA_VIDEOS.mkdir(parents=True, exist_ok=True)
    CARPETA_TMP.mkdir(parents=True, exist_ok=True)
    CARPETA_ESCENAS.mkdir(parents=True, exist_ok=True)
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    tmp_dir = CARPETA_TMP / f"_tmp_viralpro_{ts}"
    tmp_dir.mkdir(parents=True, exist_ok=True)

    clips_abiertos = []
    try:
        # 1) GUION
        if isinstance(guion, dict) and isinstance(guion.get("escenas"), list) and guion.get("escenas"):
            _avisar(progreso_fn, "🧠 Usando guion guardado (sin pedir otro a la IA)...")
        else:
            _avisar(progreso_fn, "🧠 Escribiendo guion viral con IA...")
            guion = _guion_ia(tema, juego, tipo, config_ia)
            if not guion:
                _avisar(progreso_fn, "[AVISO]: La IA no respondio; usando guion de respaldo.")
                guion = _guion_respaldo(tema, juego)
        escenas = guion.get("escenas", [])[:12]
        if not escenas:
            guion = _guion_respaldo(tema, juego)
            escenas = guion["escenas"]
        titulo = guion.get("titulo") or tema
        _avisar(progreso_fn, f"🎬 Guion listo: '{titulo}' ({len(escenas)} escenas)")

        # Guardar prompts visuales para que el usuario genere escenas IA si quiere
        prompts_path = CARPETA_ESCENAS / f"prompts_{ts}.txt"
        try:
            with open(prompts_path, "w", encoding="utf-8") as f:
                f.write(f"=== PROMPTS DE ESCENAS (video: {titulo}) ===\n")
                f.write("Genera cada imagen/clip en 9:16 (Google Flow, Gemini, etc.) y guardalos en\n")
                f.write("C:/MACRA/escenas_ia/ como 01.png, 02.png... (o 01.mp4, 02.mp4...).\n")
                f.write("La proxima vez que generes el video, MACRA los usara automaticamente.\n\n")
                for i, e in enumerate(escenas, 1):
                    f.write(f"Escena {i:02d} - {e.get('texto', '')}\n{e.get('visual', '')}\n\n")
            _avisar(progreso_fn, f"📝 Prompts de escenas guardados en: {prompts_path.name}")
        except Exception:
            pass

        # 1.5) ESCENAS IA (opcional) con FLUX Kontext
        ia_paths = {}
        modo = "compuesto"
        if carpeta_ia:
            ia_paths = _escenas_ia_existentes(carpeta_ia)
            if ia_paths:
                modo = "ia"
                _avisar(progreso_fn, f"🎞️ Usando {len(ia_paths)} escena(s) IA ya generadas de {Path(carpeta_ia).name}")
        if generar_ia and not ia_paths:
            try:
                import ia_imagenes
            except Exception as e:
                ia_imagenes = None
                _avisar(progreso_fn, f"[AVISO]: No se pudo cargar ia_imagenes: {e}")
            if ia_imagenes is not None:
                carpeta_auto = CARPETA_ESCENAS / f"auto_{ts}"
                _avisar(progreso_fn, f"🤖 Generando {len(escenas)} escenas IA con FLUX Kontext (~30-40s por escena)...")
                t_ia = time.time()
                res = ia_imagenes.generar_escenas_desde_guion(
                    escenas, progreso_fn=progreso_fn, detener_event=detener_event,
                    carpeta_salida=carpeta_auto,
                )
                for k, ruta_r in enumerate(res or []):
                    if ruta_r and os.path.exists(str(ruta_r)):
                        ia_paths[k] = str(ruta_r)
                if ia_paths:
                    modo = "ia"
                    _avisar(progreso_fn, f"🖼️ Escenas IA listas: {len(ia_paths)}/{len(escenas)} (en {time.time() - t_ia:.0f}s)")
                else:
                    _avisar(progreso_fn, "[AVISO]: No se genero ninguna escena IA; usando escenas ilustradas.")
            if detener_event and detener_event.is_set():
                _avisar(progreso_fn, "🛑 Video cancelado por el usuario.")
                return None

        externos = [] if modo == "ia" else _cargar_visuales_externos()
        if externos:
            modo = "externo"
            _avisar(progreso_fn, f"🖼️ Usando {len(externos)} archivo(s) de C:/MACRA/escenas_ia")
        elif modo == "compuesto":
            _avisar(progreso_fn, "🖼️ Escenas ilustradas con PGAMPLEYS y MACRA_GAMER (activa las escenas IA o agrega imagenes/clips en C:/MACRA/escenas_ia)")

        # cache de frames de videos externos
        frames_cache = {}

        # 2) VOZ + ESCENAS
        datos = []
        inicio = 0.0
        perfil_voz = voz_perfil or ("energia" if tipo in ("que_pasaria", "top") else "narrador")
        for i, e in enumerate(escenas):
            if detener_event and detener_event.is_set():
                return None
            texto = _limpiar_texto(e.get("texto", ""))
            if not texto:
                continue
            enfasis = e.get("enfasis") or []
            efecto = str(e.get("efecto", "zoom_in")).lower()
            if efecto not in EFECTOS:
                efecto = "zoom_in"

            _avisar(progreso_fn, f"🎙️ Voz {i + 1}/{len(escenas)}: {texto}")
            ruta_audio = str(tmp_dir / f"voz_{i:02d}.mp3")
            ok, palabras = _tts_con_palabras(texto, ruta_audio, perfil_voz)

            dur_audio = None
            ruta_wav = None
            if ok and palabras and palabras[0][0] == "wav":
                # respaldo SAPI: (marca, ruta_wav, palabras[])
                ruta_wav = palabras[0][1]
                palabras = []
                ruta_audio = ruta_wav
                try:
                    import wave
                    with wave.open(ruta_wav, "rb") as wf:
                        dur_audio = wf.getnframes() / float(wf.getframerate() or 16000)
                except Exception:
                    dur_audio = None
                if not dur_audio:
                    dur_audio = max(1.6, len(texto.split()) * 0.36)
                palabras = _palabras_por_texto(texto, dur_audio)
            elif ok:
                try:
                    ac_dur = AudioFileClip(ruta_audio)
                    dur_audio = float(ac_dur.duration)
                    ac_dur.close()
                except Exception:
                    dur_audio = None
                if not dur_audio:
                    dur_audio = max(1.6, len(texto.split()) * 0.36)
                if not palabras:
                    palabras = _palabras_por_texto(texto, dur_audio)
            else:
                _avisar(progreso_fn, f"[AVISO]: Sin voz para la escena {i + 1}; usando duracion estimada.")
                ruta_audio = None
                dur_audio = max(1.6, len(texto.split()) * 0.36)
                palabras = _palabras_por_texto(texto, dur_audio)

            dur = float(dur_audio) + 0.22

            # visual de la escena
            if i in ia_paths:
                ruta_ia = Path(ia_paths[i])
                if ruta_ia.suffix.lower() in EXT_VID:
                    if str(ruta_ia) not in frames_cache:
                        _avisar(progreso_fn, f"🎞️ Preparando clip IA: {ruta_ia.name}")
                        frames_cache[str(ruta_ia)] = _extraer_frames_video(ruta_ia, tmp_dir / f"vid_{len(frames_cache)}")
                    frames = frames_cache[str(ruta_ia)]
                    vis = {"tipo": "vid", "frames": frames} if frames else {"tipo": "comp", "base": _crear_escena_fondo(juego, i)}
                else:
                    vis = {"tipo": "img", "base": _preparar_img_externa(ruta_ia)}
            elif modo == "externo":
                ruta_vis = externos[i % len(externos)]
                ext = ruta_vis.suffix.lower()
                if ext in EXT_VID:
                    if str(ruta_vis) not in frames_cache:
                        _avisar(progreso_fn, f"🎞️ Preparando clip: {ruta_vis.name}")
                        frames_cache[str(ruta_vis)] = _extraer_frames_video(ruta_vis, tmp_dir / f"vid_{len(frames_cache)}")
                    frames = frames_cache[str(ruta_vis)]
                    vis = {"tipo": "vid", "frames": frames} if frames else {"tipo": "comp", "base": _crear_escena_fondo(juego, i)}
                else:
                    vis = {"tipo": "img", "base": _preparar_img_externa(ruta_vis)}
            else:
                vis = {"tipo": "comp", "base": _crear_escena_fondo(juego, i)}

            chunks = _crear_chunks(palabras, enfasis, dur)
            datos.append({
                "texto": texto, "efecto": efecto, "dur": dur, "inicio": inicio,
                "ruta_audio": ruta_audio, "chunks": chunks, "vis": vis,
            })
            inicio += dur

        if not datos:
            _avisar(progreso_fn, "[ERROR]: No se genero ninguna escena.")
            return None
        total = inicio

        salida = str((CARPETA_VIDEOS / f"viralpro_{juego}_{ts}.mp4").resolve()).replace("\\", "/")
        if confirmar_fn and not confirmar_fn(
            f"Renderizar VIDEO VIRAL PRO ({len(datos)} escenas, ~{total:.0f}s) en:\n{salida}"
        ):
            return None

        # 3) RENDER
        sprites = _cargar_sprites()
        starts = [d["inicio"] for d in datos]

        def frame_fn(t):
            if detener_event and detener_event.is_set():
                raise RuntimeError("Detenido por el usuario")
            idx = len(datos) - 1
            for k in range(len(datos)):
                if starts[k] <= t < starts[k] + datos[k]["dur"]:
                    idx = k
                    break
            seg = datos[idx]
            tl = max(0.0, min(seg["dur"] - 0.001, t - starts[idx]))
            vis = seg["vis"]
            if vis["tipo"] == "vid":
                frames = vis["frames"]
                n_fr = len(frames)
                # si el clip alcanza para toda la escena: velocidad real;
                # si es mas corto: se estira suavemente (camara lenta) sin reiniciar
                if n_fr >= int(seg["dur"] * FPS):
                    fi = min(n_fr - 1, int(tl * FPS))
                else:
                    fi = min(n_fr - 1, int(tl / max(0.05, seg["dur"]) * n_fr))
                try:
                    with Image.open(frames[fi]) as im:
                        frame = im.convert("RGB")
                except Exception:
                    frame = Image.new("RGB", (W, H), (10, 10, 16))
            else:
                z, ox, oy = _param_camara(tl, seg["dur"], seg["efecto"])
                cw, ch = BW / z, BH / z
                x = max(0.0, min(BW - cw, ox * BW - cw / 2.0))
                y = max(0.0, min(BH - ch, oy * BH - ch / 2.0))
                base = vis["base"]
                x0 = max(0, int(round(x)))
                y0 = max(0, int(round(y)))
                x1 = min(BW, max(x0 + 1, int(round(x + cw))))
                y1 = min(BH, max(y0 + 1, int(round(y + ch))))
                frame = base.resize((W, H), Image.Resampling.BILINEAR, box=(x0, y0, x1, y1))
                if vis["tipo"] == "comp":
                    _pegar_personajes(frame, sprites, tl, idx)
            # subtitulo palabra por palabra
            cap = None
            for c in seg["chunks"]:
                if tl >= c["t0"] - 0.03:
                    cap = c
            if cap is not None and tl < cap["t_fin"]:
                age = max(0.0, tl - cap["t0"])
                pop = max(0.0, 1.0 - age / 0.12)
                _dibujar_caption(frame, cap.get("tokens") or cap["texto"], cap.get("marcas"), pop)
            return np.array(frame, dtype=np.uint8)

        _avisar(progreso_fn, f"⚙️ Renderizando {total:.0f}s de video a {W}x{H}...")
        clip = VideoClip(frame_function=frame_fn, duration=total).with_fps(FPS)

        audio_clips = []
        for seg in datos:
            if seg["ruta_audio"] and os.path.exists(seg["ruta_audio"]):
                try:
                    ac = AudioFileClip(seg["ruta_audio"]).with_start(seg["inicio"])
                    audio_clips.append(ac)
                except Exception:
                    pass
        if ruta_musica and os.path.isfile(str(ruta_musica).strip('"').strip("'")):
            try:
                mus = AudioFileClip(str(ruta_musica).strip('"').strip("'"))
                dur_m = float(mus.duration)
                if dur_m > 0 and dur_m < total:
                    reps = int(total / dur_m) + 1
                    mus = concatenate_audioclips([mus] * reps)
                mus = mus.subclipped(0, total).with_volume_scaled(0.16)
                audio_clips.append(mus)
            except Exception as e:
                _avisar(progreso_fn, f"[AVISO]: No se pudo usar la musica: {e}")
        if audio_clips:
            clip = clip.with_audio(CompositeAudioClip(audio_clips))

        clip.write_videofile(
            salida, fps=FPS, codec="libx264", audio_codec="aac",
            ffmpeg_params=["-pix_fmt", "yuv420p", "-preset", "veryfast", "-crf", "20"],
            temp_audiofile=str(tmp_dir / "audio_mix.m4a"), logger=None,
        )
        try:
            clip.close()
        except Exception:
            pass
        for ac in audio_clips:
            try:
                ac.close()
            except Exception:
                pass
        del audio_clips

        if not os.path.exists(salida) or os.path.getsize(salida) < 4096:
            _avisar(progreso_fn, "[ERROR]: El MP4 salio vacio o incompleto.")
            return None

        tam = os.path.getsize(salida)
        _avisar(progreso_fn, f"✅ ¡VIDEO VIRAL PRO LISTO ({tam // 1024} KB)!\n🎬 Archivo: {salida}")
        if log_fn:
            try:
                log_fn(f"VIDEO VIRAL PRO ({juego}/{tipo}): {salida} | tema: {tema[:60]}")
            except Exception:
                pass
        return salida

    except Exception as e:
        if detener_event and detener_event.is_set():
            _avisar(progreso_fn, "🛑 Video cancelado por el usuario.")
        else:
            _avisar(progreso_fn, f"[ERROR video viral pro]: {e}")
        return None
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)
