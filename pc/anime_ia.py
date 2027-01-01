# -*- coding: utf-8 -*-
"""
anime_ia.py - ANIME IA de MACRA PC.

Videos anime ORIGINALES hechos con IA GRATIS (sin API key, sin GPU local, sin Blender):
  1) GUION: micro-historia original en espanol mexicano (IA de texto gratis o guiones propios de MACRA).
  2) IMAGEN: anime original por escena con Pollinations (modelo Sana, gratis, sin cuenta).
  3) MOVIMIENTO: la imagen cobra vida con LTX-Video (Hugging Face Space gratis, anonimo) o, si la cuota
     anonima se agota, con WAN 2.2 Space o con el animador local 2.5D de MACRA (Ken Burns + particulas).
  4) COMPOSICION MACRA: 720x1280 @ 30 fps con voz es-MX, subtitulos de una palabra, musica propia,
     SFX, banner, titulo y vineta.

Nada de copiar personajes, arte, nombres ni historias de animes existentes: los generos son presets
originales (shonen, shojo, isekai, mecha, chica magica, cyberpunk, terror, deportes, fantasia) y los
personajes se describen con texto propio de MACRA.

Limites honestos de la IA gratis:
  - Pollinations: ~1 imagen cada 45 s por red; la marca de agua chica de abajo se recorta antes de animar.
  - Hugging Face ZeroGPU: cuota anonima compartida; puede tardar ~15-25 s por clip de 4 s o fallar si
    esta saturada. Si falla, se usa WAN o el respaldo local (el video SI sale, con aviso en el log).
  - La consistencia del personaje entre escenas es aproximada (misma descripcion y estilo, no la misma cara).
  - Sin internet no hay imagen IA: se cae al motor 2.5D anime local de MACRA (historias_animadas).

Arte, codigo y guiones base: 100% propios de MACRA (creador: PGAMPLEYS / Yosef Martinez).
"""
import bisect
import hashlib
import json
import math
import os
import random
import re
import shutil
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
from datetime import datetime
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

_BASE_DIR = str(Path(__file__).resolve().parent)
if _BASE_DIR not in sys.path:
    sys.path.insert(0, _BASE_DIR)

import ha_arte as A
import historias_animadas as HA

BASE = Path("C:/MACRA").resolve()
CARPETA_VIDEOS = BASE / "videos_creados"
CARPETA_CACHE = BASE / "cache" / "anime_ia"
CARPETA_IMGS = CARPETA_CACHE / "imagenes"
CARPETA_CLIPS = CARPETA_CACHE / "clips"
CARPETA_TMP = CARPETA_CACHE / "tmp"

W, H, FPS = 720, 1280, 30
ANCHO_IMG, ALTO_IMG = 576, 1024          # 9:16 igual que el video final
MIN_GAP_IMG = 47.0                        # segundos entre imagenes Pollinations (limite gratis ~45 s)
_SPACE_LTX = "Lightricks/ltx-video-distilled"
_SPACE_WAN = "Upsampler/wan-2-2-14b-image-to-video"
_NEG_LTX = ("worst quality, inconsistent motion, blurry, jittery, distorted, static, text, watermark, "
            "logo, extra limbs, deformed hands, face distortion")

_IMG_LOCK = threading.Lock()
_ULTIMA_IMG = [0.0]
_CUOTA_VIDEO = [0.0]   # timestamp hasta el que se omite LTX/WAN (cuota anonima de ZeroGPU agotada)
_VINETA = None
ULTIMO_RESULTADO = {}

MOVIMIENTO_BASE = ("gentle cinematic movement: hair, clothes and scarf move with the wind, ambient light "
                   "shimmers, background clouds drift, slow smooth camera push in")


# ==============================================================================
# GENEROS ORIGINALES DE MACRA (nada de copiar animes existentes)
# ==============================================================================

GENEROS = {
    "shonen": {
        "nombre": "Shonen (acción y amistad)",
        "voz": "energia",
        "particulas": "chispas",
        "semilla": 3101,
        "estilo": ("vibrant shonen 2D anime key visual, bold cel shading, dynamic action lines, dramatic "
                   "golden-hour lighting, crisp line art, high detail"),
        "heroe": ("an original 16-year-old anime boy hero with spiky teal hair, amber eyes, an orange hoodie, "
                  "a white scarf and a crescent-moon pendant"),
        "acomp": "an original anime girl ally with short pink hair, a green jacket and goggles",
        "mundo": "a floating stone training arena above the clouds",
        "base": [
            {"texto": "¡El torneo prohibido empieza hoy!", "visual": "the hero stands at the edge of a floating stone arena above the clouds, glowing energy swirling around his fists, wind blowing his scarf, low-angle hero shot", "movimiento": "energy swirls around his fists, scarf and hair blow in the wind, camera pushes in slowly"},
            {"texto": "¡Ese golpe no me va a vencer!", "visual": "the hero blocking a massive energy blast with crossed arms, sparks flying, dust rising from the arena floor, dramatic angle", "movimiento": "sparks and dust fly, his arms shake holding the blast, hair whips, camera shakes slightly"},
            {"texto": "¡La amistad rompe la maldición!", "visual": "the hero and his pink-haired ally standing back to back, a giant glowing crescent symbol behind them, clouds parting with bright light", "movimiento": "their clothes and hair flow, the glowing crescent pulses, camera slowly orbits, light flares"},
        ],
    },
    "shojo": {
        "nombre": "Shojo (romance escolar)",
        "voz": "mujer",
        "particulas": "petalos",
        "semilla": 3202,
        "estilo": ("soft shojo 2D anime illustration, delicate line art, pastel colors, sparkling eyes, cherry "
                   "blossom petals, dreamy sunset backlight, high detail"),
        "heroe": ("an original 16-year-old anime girl with long chestnut-brown hair in a high ponytail, big "
                  "hazel eyes, a navy sailor school uniform with a red ribbon"),
        "acomp": "an original anime boy with messy silver hair, gentle blue eyes and a white school shirt",
        "mundo": "a Japanese-style high school rooftop at sunset with cherry blossom trees",
        "base": [
            {"texto": "Ese chico siempre llega tarde a clase.", "visual": "the girl in a navy sailor uniform peeking from behind a classroom door at the silver-haired boy sleeping on his desk, warm sunbeams and floating dust motes", "movimiento": "sunbeams shimmer, dust motes float, her ponytail sways gently as she peeks, camera slowly pushes in"},
            {"texto": "Hoy por fin me va a hablar.", "visual": "the girl and the silver-haired boy standing on a school rooftop at sunset, cherry blossom petals swirling between them, she blushes holding a folded letter", "movimiento": "petals swirl in the wind, hair and red ribbon flutter, the boy turns toward her, camera slowly orbits"},
            {"texto": "Me dijo: te estaba esperando.", "visual": "close-up of the girl smiling with happy tears as the boy offers her a folded paper note, warm sunset rim light, sparkling cherry blossom petals", "movimiento": "petals drift, hair and ribbon blow softly, the note flutters, gentle camera push and light sparkle"},
        ],
    },
    "isekai": {
        "nombre": "Isekai (otro mundo)",
        "voz": "narrador",
        "particulas": "luciernagas",
        "semilla": 3303,
        "estilo": ("fantasy isekai 2D anime key visual, lush painterly backgrounds, soft magical glow, rich greens "
                   "and golds, crisp cel-shaded characters, high detail"),
        "heroe": ("an original anime young hero with messy black hair, green eyes, a worn brown traveler cloak "
                  "over a blue tunic and a small glowing lantern"),
        "acomp": "an original small floating fairy companion with tiny wings and a glowing yellow core",
        "mundo": "a magical medieval fantasy kingdom with floating islands, a colossal glowing tree and twin moons",
        "base": [
            {"texto": "Desperté en un mundo con dos lunas.", "visual": "the hero in a traveler cloak waking up on a grassy hill under two giant moons, floating islands and a colossal glowing tree in the distance, fireflies drifting", "movimiento": "fireflies drift upward, grass and cloak sway in the wind, the two moons glow softly, slow camera pull back"},
            {"texto": "Esta espada me está hablando.", "visual": "the hero kneeling in a mossy ruin holding a glowing ancient sword pulled from a stone pedestal, magic runes floating in the air, his tiny fairy companion circling", "movimiento": "runes orbit the blade, glowing light pulses, the fairy flutters around him, camera slowly orbits"},
            {"texto": "¡Tengo que salvar este reino!", "visual": "the hero raising the glowing sword on a cliff edge as a distant dragon silhouette rises over the mountains, wind sweeping his cloak, epic sunrise", "movimiento": "the cloak billows dramatically, glowing embers rise, the dragon shadow moves in the distance, camera pushes in"},
        ],
    },
    "mecha": {
        "nombre": "Mecha (robots gigantes)",
        "voz": "energia",
        "particulas": "chispas",
        "semilla": 3404,
        "estilo": ("mecha sci-fi 2D anime key visual, detailed mechanical panels, metallic highlights, cinematic "
                   "lighting, lens flares, dynamic composition, high detail"),
        "heroe": ("an original anime young pilot with short dark-blue hair, amber eyes and a white-and-orange "
                  "pilot jumpsuit"),
        "acomp": ("an original giant white-and-orange humanoid mecha robot with a glowing blue chest core and "
                  "a single visor"),
        "mundo": "a giant futuristic hangar launch bay opening to a burning sky over a futuristic city",
        "base": [
            {"texto": "Mi robot despertó sin permiso.", "visual": "the giant white-and-orange mecha reacting with a glowing chest core inside a dark hangar launch bay, the pilot standing small in the foreground looking up, steam drifting", "movimiento": "the chest core pulses with light, steam vents from the hangar, cables sway, camera slowly pushes in"},
            {"texto": "¡Los invasores ya están aquí!", "visual": "the mecha launching out of the hangar into a burning sky over a futuristic city, enemy drone ships approaching in formation, glowing thrusters", "movimiento": "thrusters flare, smoke and sparks stream past, the drones glide forward, camera shakes and pushes in"},
            {"texto": "¡Puño cohete, activado!", "visual": "the mecha flying forward with its glowing rocket fist extended, breaking through a wave of drones with sparks and shockwave rings", "movimiento": "the rocket fist launches with a bright flare, drones explode into sparks, shockwave ripples, fast camera push"},
        ],
    },
    "mahou": {
        "nombre": "Chica mágica",
        "voz": "mujer",
        "particulas": "estrellas",
        "semilla": 3505,
        "estilo": ("magical girl 2D anime illustration, sparkling stars, ribbons and light trails, vivid pastel "
                   "jewel colors, glossy highlights, dynamic pose, high detail"),
        "heroe": ("an original anime magical girl with long pastel-pink twin-tail hair, big violet eyes, a white "
                  "and mint-green magical dress with a star brooch and a ribbon wand"),
        "acomp": ("an original tiny flying cat-like mascot with wings and a crescent mark on its forehead"),
        "mundo": "a floating crystal city above a sea of clouds under a starry aurora sky",
        "base": [
            {"texto": "¡Estrella, transformación!", "visual": "the magical girl spinning in mid-air surrounded by spiraling ribbons of mint and pink light, stars bursting around her, hair and dress flowing", "movimiento": "light ribbons spiral around her, stars burst and drift, hair and dress swirl, camera orbits upward"},
            {"texto": "El corazón de la ciudad se apaga.", "visual": "the magical girl floating above a crystal city where a giant heart-shaped crystal is dimming to grey, dark smoky cracks spreading, the tiny mascot beside her", "movimiento": "dark smoke creeps along the crystal, light flickers, her hair and ribbons blow, camera slowly pushes in"},
            {"texto": "¡Brilla, varita estelar!", "visual": "the magical girl pointing her ribbon wand at the crystal heart, a beam of mint and pink starlight hitting the darkness and shattering it into sparkles", "movimiento": "the starlight beam pulses, dark smoke shatters into sparkles, ribbons and hair fly, bright flare and camera push"},
        ],
    },
    "cyberpunk": {
        "nombre": "Cyberpunk (neón)",
        "voz": "energia",
        "particulas": "lluvia",
        "semilla": 3606,
        "estilo": ("cyberpunk 2D anime key visual, neon magenta and cyan glow, rain-slick neon city, holographic "
                   "signs, cinematic anamorphic flares, high detail"),
        "heroe": ("an original anime cyberpunk girl with short asymmetrical cyan hair, yellow cybernetic eyes, a "
                  "black leather jacket with glowing magenta lines and headphones around her neck"),
        "acomp": "an original small hovering holographic drone with a smiling cat face and a glowing cyan ring",
        "mundo": "a rainy neon megacity street with holographic billboards and elevated trains",
        "base": [
            {"texto": "La ciudad entera era una mentira.", "visual": "the cyberpunk girl standing on a rain-soaked neon street looking up at giant holographic billboards glitching, crowds with glowing umbrellas, puddle reflections", "movimiento": "rain falls steadily, neon signs flicker and glitch, puddles ripple, camera slowly pushes in"},
            {"texto": "Mi drone encontró la señal.", "visual": "the cat-faced holographic drone projecting a glowing map in the air in a dark alley, the girl touching the hologram, neon reflections on wet asphalt, steam rising", "movimiento": "the hologram rotates and flickers, steam rises, rain falls, her hair and jacket sway, camera orbits slowly"},
            {"texto": "¡Apaguemos el sistema!", "visual": "the girl jacking a glowing cable into a giant neon tower, sparks bursting, the whole city grid pulsing cyan behind her, the drone hovering beside her", "movimiento": "the grid pulses, sparks burst, rain streaks, camera pulls back revealing the glowing city"},
        ],
    },
    "terror": {
        "nombre": "Terror escolar",
        "voz": "narrador",
        "particulas": "ceniza",
        "semilla": 3707,
        "estilo": ("dark suspense anime 2D illustration, moody blue-green shadows, eerie fog, stark contrast, "
                   "flickering fluorescent light, film grain, high detail"),
        "heroe": ("an original anime high school girl with short messy black hair, pale skin, wide dark eyes, a "
                  "dark grey school blazer and a red ribbon"),
        "acomp": ("an original tall shadowy ghost student with glowing white eyes and an old school uniform, "
                  "slightly transparent"),
        "mundo": "an empty old Japanese-style high school hallway at midnight with flickering lights and fog",
        "base": [
            {"texto": "Las luces se apagaron a medianoche.", "visual": "the schoolgirl standing alone in a long dark school hallway at midnight, the last ceiling light flickering above her, fog creeping along the floor, classroom doors slightly open", "movimiento": "the light flickers, fog rolls along the floor, her hair moves slightly, slow tense camera push"},
            {"texto": "Alguien me llamó desde el salón.", "visual": "over-the-shoulder view of the schoolgirl looking at a half-open classroom door glowing faintly, a pale handprint on the glass, fog spilling into the hallway", "movimiento": "the door creaks open a little more, fog spills out, the light flickers, camera slowly pushes in"},
            {"texto": "Era el fantasma... y solo quería su silla.", "visual": "the ghost student with glowing eyes sitting politely at a classroom desk and pointing at an empty chair, the schoolgirl holding back a laugh, eerie pale light", "movimiento": "the ghost sways and points, the flickering light steadies, fog swirls gently, camera eases back"},
        ],
    },
    "deportes": {
        "nombre": "Deportes (cancha)",
        "voz": "energia",
        "particulas": "chispas",
        "semilla": 3808,
        "estilo": ("sports 2D anime key visual, dynamic motion blur, vivid gym lighting, sweat droplets, speed "
                   "lines, energetic composition, high detail"),
        "heroe": ("an original anime high school boy with short bright red hair, green eyes and a white-and-green "
                  "basketball jersey number 7"),
        "acomp": ("an original anime girl team captain with long dark braided hair, a green tracksuit and a "
                  "clipboard"),
        "mundo": "a packed high school basketball gym with colorful banners and bright spotlights",
        "base": [
            {"texto": "Faltan tres segundos y vamos perdiendo.", "visual": "the red-haired basketball player dribbling hard down the court, defenders chasing him, blurred cheering crowd, glowing scoreboard, sweat flying", "movimiento": "he dribbles forward, sweat and motion lines streak, the crowd blurs, camera tracks alongside"},
            {"texto": "El entrenador me dijo: confía en tu equipo.", "visual": "the player passing the ball with a confident smile as his teammate jumps to catch it, bright gym lights flaring, team banners waving", "movimiento": "the ball flies across the frame, banners sway, light flares, camera pans quickly then settles"},
            {"texto": "¡Canasta de tres... y todos llorando!", "visual": "the basketball swishing through the hoop as the team piles up cheering, confetti falling from the gym ceiling, the captain crying happy tears with her clipboard in the air", "movimiento": "the ball drops through the net, confetti falls, hands raise, happy camera push and lens flare"},
        ],
    },
    "fantasia": {
        "nombre": "Fantasía épica (dragones)",
        "voz": "narrador",
        "particulas": "chispas",
        "semilla": 3909,
        "estilo": ("epic fantasy 2D anime key visual, painterly backgrounds, dramatic skylight, rich jewel tones, "
                   "gold trim details, cinematic composition, high detail"),
        "heroe": ("an original anime young dragon knight with long silver hair, golden eyes, ornate dark-blue "
                  "armor with gold trim and a red cape"),
        "acomp": "an original huge gentle silver dragon with golden horns and wise amber eyes",
        "mundo": "a mountain castle courtyard above the clouds at dawn",
        "base": [
            {"texto": "El último dragón me eligió a mí.", "visual": "the silver-haired dragon knight standing on a castle wall as the huge silver dragon lands before him, wind and golden dawn light, clouds swirling below", "movimiento": "the dragon lands with a gust, clouds swirl, the red cape billows, camera slowly pushes in"},
            {"texto": "El rey quiere sus escamas.", "visual": "inside the castle courtyard at dawn, armored soldiers surrounding the silver dragon, the knight stepping between them with his hand on his sword, tense air", "movimiento": "the dragon's horns glow, dust drifts, the hero's cape and hair blow, slow tense camera orbit"},
            {"texto": "¡Hoy protegemos al dragón!", "visual": "the hero raising a glowing shield in front of the dragon as golden light repels the soldiers, bright dawn rays breaking through the clouds", "movimiento": "golden light bursts outward, cape and hair whip, clouds part, camera pushes in with lens flare"},
        ],
    },
}

_ALIAS_GENERO = {
    "shonen": "shonen", "acción": "shonen", "accion": "shonen", "pelea": "shonen", "aventura": "shonen",
    "shojo": "shojo", "romance": "shojo", "amor": "shojo", "romantico": "shojo",
    "isekai": "isekai", "otro_mundo": "isekai", "otro mundo": "isekai", "fantasia_isekai": "isekai",
    "mecha": "mecha", "robot": "mecha", "robots": "mecha",
    "mahou": "mahou", "magical": "mahou", "chica_magica": "mahou", "chica magica": "mahou", "magia": "mahou",
    "cyberpunk": "cyberpunk", "neon": "cyberpunk", "cyber": "cyberpunk",
    "terror": "terror", "miedo": "terror", "misterio": "terror", "espanto": "terror",
    "deportes": "deportes", "deporte": "deportes", "basquet": "deportes", "basquetbol": "deportes", "futbol": "deportes",
    "fantasia": "fantasia", "fantasía": "fantasia", "dragon": "fantasia", "dragones": "fantasia", "epico": "fantasia",
}


def normalizar_genero(g):
    k = str(g or "").strip().lower()
    if k in GENEROS:
        return k
    k2 = re.sub(r"\s+", "_", k)
    return _ALIAS_GENERO.get(k, _ALIAS_GENERO.get(k2, "shonen"))


def info_generos_anime():
    """Para menus: clave -> nombre + descripcion corta."""
    return {k: {"nombre": v["nombre"], "voz": v["voz"], "heroe": v["heroe"], "mundo": v["mundo"]}
            for k, v in GENEROS.items()}


# ==============================================================================
# UTILIDADES
# ==============================================================================

def _avisar(progreso_fn, msg):
    try:
        print(msg, flush=True)
    except Exception:
        pass
    if progreso_fn:
        try:
            progreso_fn(msg)
        except Exception:
            pass


def _slug(s):
    s = str(s or "").lower()
    s = "".join(c for c in s if c.isalnum() or c in " -_")[:28].strip().replace(" ", "_")
    return s or "anime"


def _asegurar_carpetas():
    for c in (CARPETA_VIDEOS, CARPETA_CACHE, CARPETA_IMGS, CARPETA_CLIPS, CARPETA_TMP):
        try:
            c.mkdir(parents=True, exist_ok=True)
        except Exception:
            pass


def _detenido(detener_event):
    try:
        return bool(detener_event is not None and detener_event.is_set())
    except Exception:
        return False


def _duracion_video(ruta):
    r = str(ruta or "")
    if not r or not os.path.exists(r):
        return 0.0
    try:
        from moviepy import VideoFileClip
        vc = VideoFileClip(r)
        d = float(vc.duration or 0.0)
        vc.close()
        return d
    except Exception:
        pass
    try:
        import subprocess
        out = subprocess.run(
            ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "json", r],
            capture_output=True, text=True, timeout=30)
        return float(json.loads(out.stdout or "{}").get("format", {}).get("duration", 0.0) or 0.0)
    except Exception:
        return 0.0


def _ajustar_ancho(im, max_w):
    if im is None:
        return None
    if im.width > max_w:
        k = max_w / float(im.width)
        im = im.resize((max(2, int(im.width * k)), max(2, int(im.height * k))), Image.Resampling.LANCZOS)
    return im


def _cover(im, w, h):
    """Recorta/redimensiona una imagen para cubrir exactamente w x h (centrado)."""
    im = im.convert("RGB")
    k = max(w / float(im.width), h / float(im.height))
    nw, nh = max(w, int(round(im.width * k))), max(h, int(round(im.height * k)))
    im = im.resize((nw, nh), Image.Resampling.LANCZOS)
    x0, y0 = (nw - w) // 2, (nh - h) // 2
    return im.crop((x0, y0, x0 + w, y0 + h))


def _limpiar_marca_agua(im):
    """Quita la marca de agua de Pollinations (esquina inferior derecha) recortando ~5.5% de abajo."""
    im = im.convert("RGB")
    w, h = im.size
    corte = max(8, int(round(h * 0.058)))
    im = im.crop((0, 0, w, max(1, h - corte)))
    return im.resize((w, h), Image.Resampling.LANCZOS)


def _vineta():
    global _VINETA
    if _VINETA is None:
        _VINETA = A.vineta(W, H, 0.48)
    return _VINETA


# ==============================================================================
# PARTICULAS POR GENERO (overlay 2D ligero)
# ==============================================================================

def _crear_particulas(tipo, semilla=0, n=26):
    rnd = random.Random(9100 + int(semilla) * 131 + len(str(tipo)))
    out = []
    for _ in range(n):
        out.append({
            "x": rnd.uniform(0, W), "y": rnd.uniform(0, H),
            "vx": rnd.uniform(-14, 14), "vy": rnd.uniform(18, 54),
            "r": rnd.uniform(2.2, 5.4), "ph": rnd.uniform(0, 6.283),
            "w": rnd.uniform(0.6, 1.6), "a": rnd.randint(110, 210), "rot": rnd.uniform(0, 6.283),
        })
    return {"tipo": tipo, "ps": out}


def _dibujar_particulas(frame_rgba, partic, t):
    """Dibuja las particulas del genero sobre el frame RGBA (en su lugar)."""
    if not partic:
        return
    tipo = partic.get("tipo")
    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov, "RGBA")
    for p in partic["ps"]:
        if tipo == "lluvia":
            x = (p["x"] - 90.0 * t) % (W + 80) - 40
            y = (p["y"] + 780.0 * t) % (H + 60) - 30
            d.line([(x, y), (x + 5, y + 26)], fill=(175, 225, 255, min(190, p["a"])), width=2)
            continue
        x = (p["x"] + p["vx"] * t + 10.0 * math.sin(t * p["w"] + p["ph"])) % (W + 40) - 20
        y = (p["y"] + p["vy"] * t) % (H + 40) - 20
        r = p["r"]
        a = int(p["a"] * (0.65 + 0.35 * math.sin(t * p["w"] * 1.7 + p["ph"])))
        if tipo == "petalos":
            rx, ry = r * 1.9, r * 0.95
            d.ellipse([x - rx, y - ry, x + rx, y + ry], fill=(255, 168, 200, a))
            d.ellipse([x - rx * 0.5, y - ry * 0.4, x + rx * 0.3, y + ry * 0.3], fill=(255, 222, 236, min(255, a + 30)))
        elif tipo == "estrellas":
            c = (255, 236, 140, a)
            d.ellipse([x - r, y - r, x + r, y + r], fill=c)
            d.line([(x - r * 2.4, y), (x + r * 2.4, y)], fill=c, width=2)
            d.line([(x, y - r * 2.4), (x, y + r * 2.4)], fill=c, width=2)
        elif tipo == "luciernagas":
            c = (196, 255, 150, a)
            d.ellipse([x - r * 1.2, y - r * 1.2, x + r * 1.2, y + r * 1.2], fill=c)
            d.ellipse([x - r * 2.2, y - r * 2.2, x + r * 2.2, y + r * 2.2], fill=(196, 255, 150, max(20, a // 4)))
        elif tipo == "ceniza":
            d.ellipse([x - r, y - r, x + r, y + r], fill=(206, 214, 224, max(40, a - 30)))
        elif tipo == "chispas":
            c = (255, 190, 90, a)
            d.ellipse([x - r, y - r, x + r, y + r], fill=c)
            if p["a"] > 170:
                d.line([(x - r * 1.8, y + r * 0.5), (x + r * 1.8, y - r * 0.5)], fill=(255, 240, 190, a), width=2)
        else:
            d.ellipse([x - r, y - r, x + r, y + r], fill=(255, 255, 255, a))
    frame_rgba.alpha_composite(ov)


# ==============================================================================
# GUION: IA DE TEXTO GRATIS (Pollinations) O GUIONES BASE ORIGINALES DE MACRA
# ==============================================================================

def _prompt_guion_anime(g, idea, n_escenas):
    idea_txt = (idea or "").strip() or "inventa una micro-historia nueva con gancho y giro"
    return (
        "Eres guionista de videos cortos verticales de anime ORIGINAL en espanol mexicano.\n"
        "Genero: " + g["nombre"] + ".\n"
        "Todo debe ser ORIGINAL de MACRA (nada de copiar personajes, titulos, tramas ni arte de animes existentes).\n"
        "Protagonista (describelo igual en todas las escenas): " + g["heroe"] + ".\n"
        "Estilo visual: " + g["estilo"] + ". Mundo: " + g["mundo"] + ".\n"
        "Idea del usuario (si dice algo, respetala): " + idea_txt + ".\n\n"
        "Escribe una micro-historia de EXACTAMENTE " + str(n_escenas) + " escenas con gancho, tension y giro final.\n"
        "Cada escena dura 4 segundos: el texto debe ser UNA frase corta en espanol mexicano de maximo 11 palabras "
        "(25 a 60 caracteres) que se pueda decir en 3 segundos.\n"
        "Cada escena necesita un 'visual' en INGLES (maximo 35 palabras) que describa la imagen fija: personaje, "
        "accion, lugar, angulo y luz, sin texto ni letreros.\n"
        "Y un 'movimiento' en INGLES (maximo 16 palabras) que diga que se mueve: pelo, ropa, viento, luces, camara.\n\n"
        "Responde SOLO con JSON valido, sin explicaciones ni markdown, con esta forma:\n"
        '{"titulo":"TITULO EN MAYUSCULAS (maximo 28 letras)","escenas":['
        '{"texto":"frase de la escena","visual":"english image prompt","movimiento":"english motion prompt"}]}'
    )


def _extraer_json(txt):
    try:
        return HA._extraer_json(txt)
    except Exception:
        pass
    s = str(txt or "").strip()
    m = re.search(r"\{.*\}", s, re.S)
    if not m:
        return None
    try:
        return json.loads(m.group(0))
    except Exception:
        return None


def _titulo_ok(t):
    t = re.sub(r"\s+", " ", str(t or "").strip().strip('"“”')).upper()
    t = re.sub(r"[^A-ZÁÉÍÓÚÜÑ0-9 ¡!¿?.,:+\-]", "", t).strip(" .,-")
    if len(t) > 30:
        t = t[:30].rsplit(" ", 1)[0].strip()
    return t or "MI ANIME ORIGINAL"


def _validar_guion_anime(datos, g, n):
    if not isinstance(datos, dict):
        return None
    esc = datos.get("escenas") or datos.get("scenes") or datos.get("escena")
    if not isinstance(esc, list):
        return None
    out = []
    for e in esc:
        if len(out) >= n:
            break
        if isinstance(e, dict):
            texto = str(e.get("texto") or e.get("frase") or e.get("text") or "").strip()
            visual = str(e.get("visual") or e.get("imagen") or e.get("image") or "").strip()
            mov = str(e.get("movimiento") or e.get("movimiento_prompt") or e.get("motion") or "").strip()
        elif isinstance(e, str):
            texto, visual, mov = e.strip(), "", ""
        else:
            continue
        texto = re.sub(r"\s+", " ", texto).strip()
        if not texto:
            continue
        if len(texto) > 95:
            texto = texto[:92].rsplit(" ", 1)[0].rstrip(",.;:") + "..."
        if not visual:
            base = g["base"][len(out) % len(g["base"])]
            visual = base["visual"]
        if not mov:
            base = g["base"][len(out) % len(g["base"])]
            mov = base["movimiento"]
        out.append({"texto": texto, "visual": visual[:420], "movimiento": mov[:220]})
    if not out:
        return None
    # si la IA devolvio menos escenas de las pedidas, completar con escenas base del genero (sin repetir texto)
    k = 0
    usados = {x["texto"] for x in out}
    while len(out) < n and k < len(g["base"]) * 2:
        b = dict(g["base"][k % len(g["base"])])
        k += 1
        if b["texto"] in usados:
            continue
        usados.add(b["texto"])
        out.append(b)
    return {"titulo": _titulo_ok(datos.get("titulo") or datos.get("title")), "escenas": out[:max(1, n)],
            "genero": None, "fuente": "ia"}


def _guion_base_original(gkey, n, idea=None):
    g = GENEROS[gkey]
    base = [dict(x) for x in g["base"]]
    # rotacion por dia para que la biblioteca no sea siempre igual
    rot = int(datetime.now().strftime("%j")) % len(base)
    base = base[rot:] + base[:rot]
    if n > len(base):
        n = len(base)
    out = [dict(x) for x in base[:n]]
    titulo = {
        "shonen": "EL TORNEO PROHIBIDO", "shojo": "TE ESTABA ESPERANDO", "isekai": "DOS LUNAS",
        "mecha": "MI ROBOT DESPERTÓ", "mahou": "VARITA ESTELAR", "cyberpunk": "LA CIUDAD MENTIRA",
        "terror": "EL FANTASMA DEL SALÓN", "deportes": "TRES SEGUNDOS", "fantasia": "EL ÚLTIMO DRAGÓN",
    }.get(gkey, "MI ANIME ORIGINAL")
    if idea and 3 <= len(str(idea).strip()) <= 40:
        titulo = _titulo_ok(idea)
    return {"titulo": titulo, "escenas": out, "genero": gkey, "fuente": "biblioteca"}


def _generar_guion_anime(gkey, idea, n, usar_ia=True, config_ia=None, progreso_fn=None):
    g = GENEROS[gkey]
    if usar_ia:
        prompt = _prompt_guion_anime(g, idea, n)
        intentos = [("IA gratis de texto (Pollinations)", lambda p_: HA._ia_pollinations(p_, timeout=75), 2)]
        if config_ia:
            intentos.insert(0, ("IA de config.json", lambda p_: HA._ia_redes(prompt, config_ia), 1))
        for nombre, pedir, n_try in intentos:
            for k_try in range(n_try):
                try:
                    _avisar(progreso_fn, f"🧠 Escribiendo el guion anime con {nombre}...")
                    t0 = time.time()
                    p_uso = prompt if k_try == 0 else (
                        prompt + "\n\n[Variacion creativa #" + str(random.randint(1000, 9999)) +
                        ": escribe un guion NUEVO y responde SOLO con JSON valido]")
                    crudo = pedir(p_uso)
                    datos = _extraer_json(crudo)
                    val = _validar_guion_anime(datos, g, n)
                    if val and len(val["escenas"]) >= max(1, n):
                        val["genero"] = gkey
                        _avisar(progreso_fn, f"✅ Guion anime listo ({len(val['escenas'])} escenas, {time.time() - t0:.0f}s): {val['titulo']}")
                        return val
                    _avisar(progreso_fn, f"⚠️ {nombre} no devolvió un guion usable; sigo con el respaldo.")
                except Exception as e:
                    _avisar(progreso_fn, f"⚠️ No se pudo usar {nombre}: {e}")
    guion = _guion_base_original(gkey, n, idea)
    _avisar(progreso_fn, f"📚 Guion original de MACRA ({g['nombre']}): {guion['titulo']} ({len(guion['escenas'])} escenas)")
    return guion


# ==============================================================================
# IMAGEN ANIME GRATIS (Pollinations Sana, sin API key)
# ==============================================================================

def _prompt_imagen(g, escena, idea=None):
    texto_vis = escena.get("visual") or ""
    extra_idea = ""
    if idea and str(idea).strip():
        extra_idea = ""
    partes = [
        texto_vis,
        "featuring " + g["heroe"],
        g["estilo"],
        "vertical 9:16 anime key visual, cinematic composition, highly detailed, clean image with no text, "
        "no letters, no subtitles, no logo",
    ]
    if extra_idea:
        partes.insert(1, extra_idea)
    return ", ".join(p for p in partes if p)


def _ruta_img_cache(prompt, seed):
    h = hashlib.md5((str(prompt) + "|" + str(seed) + "|sana").encode("utf-8")).hexdigest()[:20]
    return CARPETA_IMGS / f"anime_{h}.png"


def _pedir_imagen_pollinations(prompt, seed, ruta, progreso_fn=None, detener_event=None):
    """Genera una imagen anime con Pollinations (Sana). Devuelve True/False. Respeta el limite gratis (~1/45 s)."""
    ruta = Path(ruta)
    if ruta.exists() and ruta.stat().st_size > 8000:
        return True
    _asegurar_carpetas()
    url = ("https://image.pollinations.ai/prompt/" + urllib.parse.quote(prompt[:1200], safe="")
           + f"?width={ANCHO_IMG}&height={ALTO_IMG}&seed={int(seed)}&model=sana&nologo=true")
    for intento in range(4):
        if _detenido(detener_event):
            return False
        # respetar el limite anonimo: minimo 47 s entre imagenes (salvo la primera)
        with _IMG_LOCK:
            ahora = time.time()
            espera = MIN_GAP_IMG - (ahora - _ULTIMA_IMG[0]) if _ULTIMA_IMG[0] > 0 else 0.0
        if espera > 0.5:
            _avisar(progreso_fn, f"⏳ Límite gratis de imágenes (1 cada 45 s): espero {int(espera) + 1}s...")
            fin = time.time() + espera
            while time.time() < fin:
                if _detenido(detener_event):
                    return False
                time.sleep(0.4)
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "MACRA-GAMER/PC", "Accept": "image/*"})
            with urllib.request.urlopen(req, timeout=120) as r:
                data = r.read()
            _ULTIMA_IMG[0] = time.time()
            if not data or len(data) < 4000 or data[:2] not in (b"\xff\xd8", b"\x89P"):
                raise ValueError("respuesta no es imagen")
            tmp = str(ruta) + ".part"
            with open(tmp, "wb") as f:
                f.write(data)
            im = Image.open(tmp)
            im.load()
            im = _limpiar_marca_agua(im)
            im = _cover(im, ANCHO_IMG, ALTO_IMG)
            im.save(str(ruta), "PNG")
            try:
                os.remove(tmp)
            except Exception:
                pass
            return True
        except urllib.error.HTTPError as e:
            _ULTIMA_IMG[0] = time.time()
            cuerpo = ""
            try:
                cuerpo = e.read().decode("utf-8", "replace")
            except Exception:
                pass
            if e.code in (402, 429, 503) and intento < 3:
                m = re.search(r"Retry after\s+(\d+)", cuerpo) or re.search(r"retry[^0-9]{0,10}(\d+)", cuerpo, re.I)
                espera = int(m.group(1)) + 3 if m else 48
                espera = max(10, min(65, espera))
                _avisar(progreso_fn, f"⏳ Pollinations pidió esperar {espera}s (límite gratis); reintento {intento + 2}/4...")
                fin = time.time() + espera
                while time.time() < fin:
                    if _detenido(detener_event):
                        return False
                    time.sleep(0.4)
                continue
            _avisar(progreso_fn, f"⚠️ Pollinations imagen respondió HTTP {e.code}; uso respaldo.")
            return False
        except Exception as e:
            _avisar(progreso_fn, f"⚠️ Pollinations imagen falló ({type(e).__name__}); reintento...")
            fin = time.time() + 5.0
            while time.time() < fin:
                if _detenido(detener_event):
                    return False
                time.sleep(0.3)
    return False


# ==============================================================================
# ANIMACION IA GRATIS (Hugging Face Spaces anonimos) + RESPALDO LOCAL 2.5D
# ==============================================================================

def _buscar_video_en_respuesta(res):
    """Recorre la respuesta de gradio_client y devuelve la ruta del primer .mp4/.webm utilizable."""
    encontrados = []

    def walk(x):
        if isinstance(x, dict):
            for k in ("video", "path", "name"):
                v = x.get(k)
                if isinstance(v, str) and v.lower().rsplit("?", 1)[0].endswith((".mp4", ".webm", ".mov")):
                    encontrados.append(v)
            for v in x.values():
                walk(v)
        elif isinstance(x, (list, tuple)):
            for v in x:
                walk(v)
        elif isinstance(x, str) and x.lower().rsplit("?", 1)[0].endswith((".mp4", ".webm", ".mov")):
            encontrados.append(x)

    walk(res)
    for r in encontrados:
        try:
            if os.path.exists(r) and os.path.getsize(r) > 2048:
                return r
        except Exception:
            continue
    return None


def _animar_ltx(img_path, mov_prompt, seed=42, duracion=4, progreso_fn=None, detener_event=None):
    """Anima una imagen con LTX-Video distilled (HF Space gratis, anonimo). Devuelve ruta del MP4 o None."""
    if time.time() < _CUOTA_VIDEO[0]:
        return None
    try:
        from gradio_client import Client, handle_file
    except Exception as e:
        _avisar(progreso_fn, f"⚠️ Falta gradio_client ({e}); uso animador local.")
        return None
    prompt = (str(mov_prompt or MOVIMIENTO_BASE) + ", smooth natural cinematic anime motion, consistent character, "
              "no text, no watermark, no morphing")
    dur_ui = int(max(2, min(6, round(float(duracion)))))
    for intento in range(2):
        if _detenido(detener_event):
            return None
        try:
            t0 = time.time()
            c = Client(_SPACE_LTX, verbose=False)
            res = c.predict(
                prompt=prompt, negative_prompt=_NEG_LTX,
                input_image_filepath=handle_file(str(img_path)), input_video_filepath=None,
                height_ui=1024, width_ui=576, mode="image-to-video", duration_ui=dur_ui,
                ui_frames_to_use=9, seed_ui=int(seed), randomize_seed=False,
                ui_guidance_scale=1.0, improve_texture_flag=True,
                api_name="/image_to_video",
            )
            vid = _buscar_video_en_respuesta(res)
            if vid:
                # devolver copia persistente (gradio la borra luego)
                dst = CARPETA_CLIPS / f"ltx_{uuid.uuid4().hex[:10]}.mp4"
                shutil.copyfile(vid, dst)
                if dst.stat().st_size > 4096:
                    _avisar(progreso_fn, f"🎞️ LTX-Video listo en {time.time() - t0:.0f}s ({dst.stat().st_size // 1024} KB)")
                    return str(dst)
            _avisar(progreso_fn, f"⚠️ LTX-Video no devolvió video (intento {intento + 1}/2).")
        except Exception as e:
            msg = str(e).replace("\n", " ")[:180]
            _avisar(progreso_fn, f"⚠️ LTX-Video falló ({type(e).__name__}: {msg}).")
            if "quota" in msg.lower() or "runs limit" in msg.lower():
                # la cuota anonima de ZeroGPU se agoto: no insistir, pasar directo al respaldo
                _CUOTA_VIDEO[0] = time.time() + 600.0
                _avisar(progreso_fn, "ℹ️ Cuota anónima de ZeroGPU agotada por ahora; paso al respaldo sin reintentar "
                                     "(se vuelve a probar la IA de video en ~10 min).")
                return None
        time.sleep(1.5)
    return None


def _animar_wan(img_path, mov_prompt, seed=42, duracion=4, progreso_fn=None, detener_event=None):
    """Respaldo: WAN 2.2 image-to-video (HF Space gratis, anonimo). Devuelve ruta del MP4 o None."""
    if _detenido(detener_event) or time.time() < _CUOTA_VIDEO[0]:
        return None
    try:
        from gradio_client import Client, handle_file
    except Exception:
        return None
    prompt = (str(mov_prompt or MOVIMIENTO_BASE) + ", smooth natural cinematic anime motion, high quality, "
              "no text, no watermark")
    try:
        t0 = time.time()
        c = Client(_SPACE_WAN, verbose=False)
        res = c.predict(
            input_image=handle_file(str(img_path)), prompt=prompt, steps=6,
            negative_prompt=_NEG_LTX, duration_seconds=float(max(2.0, min(5.0, float(duracion)))),
            guidance_scale=1.0, guidance_scale_2=1.0, seed=int(seed), randomize_seed=False,
            end_image=None, api_name="/generate_video",
        )
        vid = _buscar_video_en_respuesta(res)
        if vid:
            dst = CARPETA_CLIPS / f"wan_{uuid.uuid4().hex[:10]}.mp4"
            shutil.copyfile(vid, dst)
            if dst.stat().st_size > 4096:
                _avisar(progreso_fn, f"🎞️ Respaldo WAN 2.2 listo en {time.time() - t0:.0f}s")
                return str(dst)
    except Exception as e:
        msg = str(e).replace("\n", " ")[:150]
        _avisar(progreso_fn, f"⚠️ Respaldo WAN 2.2 falló ({type(e).__name__}: {msg}).")
        if "quota" in msg.lower() or "runs limit" in msg.lower():
            _CUOTA_VIDEO[0] = time.time() + 600.0
    return None


def _animar_local(img_path, mov_prompt="", seed=0, duracion=4.0, particulas="petalos", progreso_fn=None):
    """Respaldo 100% local y gratis (sin IA de video): zoom/paneo suave + respiracion + particulas del genero.
    Convierte la imagen anime fija en un clip 2.5D 720x1280 @ 30 fps."""
    try:
        from moviepy import VideoClip
    except Exception as e:
        _avisar(progreso_fn, f"⚠️ No hay moviepy para el respaldo local: {e}")
        return None
    try:
        base = Image.open(str(img_path)).convert("RGB")
    except Exception:
        return None
    base = _cover(base, W, H)
    # lienzo un poco mas grande para poder hacer zoom/paneo sin pixelear
    grande = base.resize((int(W * 1.22), int(H * 1.22)), Image.Resampling.LANCZOS)
    gw, gh = grande.size
    dur = max(2.0, float(duracion))
    n = int(round(dur * FPS))
    rnd = random.Random(5000 + int(seed) * 17)
    zoom_in = rnd.random() < 0.72
    deriva_x = rnd.uniform(-0.035, 0.035)
    deriva_y = rnd.uniform(-0.02, 0.02)
    part = _crear_particulas(particulas, seed, n=22)
    dst = CARPETA_CLIPS / f"local_{uuid.uuid4().hex[:10]}.mp4"

    def _frame(t):
        u = max(0.0, min(1.0, float(t) / dur))
        e = u * u * (3.0 - 2.0 * u)
        z = (0.80 + 0.20 * e) if zoom_in else (1.0 - 0.20 * e)
        z += 0.012 * math.sin(2.0 * math.pi * 0.6 * t)
        cw, ch = gw / z, gh / z
        cx = gw * 0.5 + deriva_x * gw * (e - 0.5) + 6.0 * math.sin(2.0 * math.pi * 0.23 * t)
        cy = gh * 0.5 + deriva_y * gh * (e - 0.5)
        iw, ih = max(2, int(round(cw))), max(2, int(round(ch)))
        iw, ih = min(gw, iw), min(gh, ih)
        x0 = int(max(0, min(gw - iw, round(cx - iw * 0.5))))
        y0 = int(max(0, min(gh - ih, round(cy - ih * 0.5))))
        im = grande.crop((x0, y0, x0 + iw, y0 + ih)).resize((W, H), Image.Resampling.BILINEAR).convert("RGBA")
        _dibujar_particulas(im, part, t)
        return np.asarray(im.convert("RGB"), dtype=np.uint8)

    clip = VideoClip(frame_function=_frame, duration=dur).with_fps(FPS)
    try:
        clip.write_videofile(str(dst), fps=FPS, codec="libx264", audio=False, threads=2,
                             ffmpeg_params=["-pix_fmt", "yuv420p", "-preset", "veryfast", "-crf", "20"],
                             logger=None)
        return str(dst) if dst.exists() and dst.stat().st_size > 4096 else None
    except Exception as e:
        _avisar(progreso_fn, f"⚠️ Animador local falló: {e}")
        return None
    finally:
        try:
            clip.close()
        except Exception:
            pass


# ==============================================================================
# COMPOSICION FINAL (720x1280 @ 30 fps): voz + subtitulos + musica + SFX + banner + particulas
# ==============================================================================

def _componer_video(scenes, titulo, gkey, particulas_tipo, salida, musica=True, progreso_fn=None,
                    log_fn=None, detener_event=None):
    """scenes: lista de dicts {clip, dur, voz, palabras, texto}. Devuelve True/False."""
    g = GENEROS[gkey]
    from moviepy import VideoClip, VideoFileClip, AudioFileClip, CompositeAudioClip, concatenate_audioclips
    total = float(sum(float(s["dur"]) for s in scenes))
    inicios = []
    acc = 0.0
    for s in scenes:
        inicios.append(acc)
        acc += float(s["dur"])
    _asegurar_carpetas()
    marca = datetime.now().strftime("%Y%m%d_%H%M%S")
    tmp_dir = CARPETA_TMP / f"_tmp_anime_{marca}_{uuid.uuid4().hex[:4]}"
    tmp_dir.mkdir(parents=True, exist_ok=True)

    # --- abrir clips de video ---
    vclips = []
    try:
        for s in scenes:
            vc = VideoFileClip(str(s["clip"]))
            vclips.append(vc)
    except Exception as e:
        _avisar(progreso_fn, f"❌ No se pudo abrir un clip animado: {e}")
        for vc in vclips:
            try:
                vc.close()
            except Exception:
                pass
        return False

    # --- overlays: banner, titulo, particulas, subtitulos ---
    try:
        img_banner = _ajustar_ancho(
            A.texto_imagen("ANIME IA", 68, color=(255, 255, 255), borde=12,
                           color_borde=(24, 10, 46), tipo="black"), int(W * 0.92))
    except Exception:
        img_banner = None
    try:
        img_titulo = (_ajustar_ancho(
            A.texto_imagen(str(titulo or "").strip(), 42, color=(255, 224, 60), borde=9,
                           color_borde=(24, 10, 46), tipo="black"), int(W * 0.90)) if titulo else None)
    except Exception:
        img_titulo = None
    vis_listas = [HA._palabras_visibles([(a + 0.08, b + 0.08, w) for a, b, w in (s.get("palabras") or [])],
                                        float(s["dur"])) for s in scenes]
    part = _crear_particulas(particulas_tipo, g["semilla"], n=28)
    vig = _vineta()

    def _frame(t_abs):
        if _detenido(detener_event):
            raise RuntimeError("Detenido por el usuario")
        t_abs = max(0.0, min(total - 1e-3, float(t_abs)))
        i = bisect.bisect_right(inicios, t_abs) - 1
        i = max(0, min(len(scenes) - 1, i))
        s = scenes[i]
        t_local = max(0.0, min(float(s["dur"]) - 1e-3, t_abs - inicios[i]))
        vc = vclips[i]
        td = max(0.0, min(t_local, float(vc.duration or 0.0) - 0.04))
        arr = vc.get_frame(td)                     # HxWx3 (576x1024 o similar)
        im = Image.fromarray(np.asarray(arr, dtype=np.uint8)).convert("RGB")
        if im.size != (W, H):
            im = im.resize((W, H), Image.Resampling.BILINEAR)
        frame = im.convert("RGBA")
        # particulas del genero
        _dibujar_particulas(frame, part, t_abs)
        # subtitulos de una palabra (motor de MACRA)
        HA._dibujar_caption(frame, vis_listas[i], t_local)
        # banner + titulo en las 2 primeras escenas
        if i <= 1 and img_banner is not None:
            if i == 0 and t_local < 0.28:
                u = t_local / 0.28
                sc = 0.65 + 0.35 * u + 0.07 * math.sin(math.pi * u)
                ib = img_banner.resize((max(2, int(img_banner.width * sc)), max(2, int(img_banner.height * sc))),
                                       Image.Resampling.BILINEAR)
            else:
                ib = img_banner
            by = int(H * 0.082) + int(round(3.0 * math.sin(2 * math.pi * 0.5 * t_local)))
            frame.alpha_composite(ib, (max(0, int(W / 2 - ib.width / 2)), max(0, int(by - ib.height / 2))))
        if i == 0 and img_titulo is not None:
            ty = int(H * 0.148)
            frame.alpha_composite(img_titulo, (max(0, int(W / 2 - img_titulo.width / 2)),
                                               max(0, int(ty - img_titulo.height / 2))))
        # vineta
        frame.alpha_composite(vig)
        return np.asarray(frame.convert("RGB"), dtype=np.uint8)

    clip = VideoClip(frame_function=_frame, duration=total).with_fps(FPS)
    audio_clips = []
    try:
        # voz
        for s, ini in zip(scenes, inicios):
            rv = s.get("voz")
            if rv and os.path.exists(str(rv)):
                try:
                    audio_clips.append(AudioFileClip(str(rv)).with_start(float(ini) + 0.06).with_volume_scaled(1.0))
                except Exception:
                    pass
        # SFX: whoosh en cada transicion y sparkle al inicio
        try:
            w = HA._ruta_sfx("whoosh")
            sp = HA._ruta_sfx("sparkle")
            for k, ini in enumerate(inicios):
                if k == 0:
                    audio_clips.append(AudioFileClip(str(sp)).with_start(0.12).with_volume_scaled(0.30))
                else:
                    audio_clips.append(AudioFileClip(str(w)).with_start(max(0.0, ini - 0.12)).with_volume_scaled(0.38))
        except Exception:
            pass
        # musica instrumental propia de MACRA
        if musica and total > 0.6:
            try:
                mus = AudioFileClip(str(HA._ruta_musica("anime", total, semilla=len(scenes) + 1)))
                dm = float(mus.duration or 0.0)
                if 0 < dm < total:
                    mus = concatenate_audioclips([mus] * (int(total / dm) + 2))
                mus = mus.subclipped(0, min(total, float(mus.duration or total))).with_volume_scaled(0.17)
                audio_clips.append(mus)
            except Exception as e:
                _avisar(progreso_fn, f"[AVISO] Música no disponible: {e}")
        if audio_clips:
            comp = CompositeAudioClip(audio_clips)
            try:
                if comp.duration and comp.duration > total:
                    comp = comp.subclipped(0, total)
            except Exception:
                pass
            clip = clip.with_audio(comp)
    except Exception as e:
        _avisar(progreso_fn, f"[AVISO] Audio: {e}")

    _avisar(progreso_fn, f"🎬 Componiendo video final {W}x{H} @ {FPS} fps ({total:.1f}s, {len(scenes)} escenas)...")
    ok = False
    try:
        clip.write_videofile(
            str(salida), fps=FPS, codec="libx264", audio_codec="aac", threads=4,
            ffmpeg_params=["-pix_fmt", "yuv420p", "-preset", "veryfast", "-crf", "20"],
            temp_audiofile=str(tmp_dir / "audio_mix.m4a"), logger=None,
        )
        ok = os.path.exists(str(salida)) and os.path.getsize(str(salida)) > 8192
    except Exception as e:
        if "Detenido por el usuario" in str(e):
            _avisar(progreso_fn, "⏹️ Anime IA detenido.")
        else:
            _avisar(progreso_fn, f"❌ Error al componer el video: {e}")
    finally:
        for obj in [clip] + audio_clips + vclips:
            try:
                obj.close()
            except Exception:
                pass
        shutil.rmtree(str(tmp_dir), ignore_errors=True)
    return ok


# ==============================================================================
# API PUBLICA
# ==============================================================================

def generar_video_anime_ia(genero="shonen", idea=None, escenas=3, voz=None, musica=True, usar_ia=True,
                           config_ia=None, duracion_clip=4, progreso_fn=None, log_fn=None,
                           detener_event=None, imagen_propia=None, preview=False, solo_local=False,
                           usar_wan=True, movimiento=None):
    """Genera un video ANIME IA vertical 720x1280 @ 30 fps (MP4) con IA gratis.

    - genero: shonen | shojo | isekai | mecha | mahou | cyberpunk | terror | deportes | fantasia (o alias)
    - idea: tema o frase del usuario (opcional)
    - escenas: 2 a 6 clips de ~4 s cada uno (3 = ~12 s recomendado)
    - voz: energia | narrador | chafita | mujer (None = la del genero)
    - usar_ia: True usa IA de texto gratis para el guion; False usa el guion base de MACRA
    - imagen_propia: ruta de una imagen anime del usuario -> se anima ESA imagen (1 escena, idea = frase)
    - solo_local: True = no uses Spaces de video (solo animador local 2.5D; las imagenes si son Pollinations)
    - preview: True = solo genera las imagenes (PNG) y devuelve la lista de rutas, sin animar ni componer
    Devuelve la ruta del MP4 (o lista de PNGs en preview, o None si falla).
    """
    global ULTIMO_RESULTADO
    gkey = normalizar_genero(genero)
    g = GENEROS[gkey]
    _asegurar_carpetas()
    t_ini = time.time()
    try:
        n_esc = int(escenas)
    except Exception:
        n_esc = 3
    n_esc = max(1, min(6, n_esc))
    es_imagen_propia = bool(imagen_propia) and os.path.exists(str(imagen_propia))
    if es_imagen_propia:
        n_esc = 1
    perfil = str(voz or g.get("voz") or "energia").strip().lower()
    if perfil not in ("energia", "chafita", "narrador", "mujer"):
        perfil = g.get("voz", "energia")
    dur_clip = max(2.0, min(6.0, float(duracion_clip or 4)))

    _avisar(progreso_fn, "🌸 ANIME IA de MACRA (100% gratis, sin API key ni GPU local)")
    _avisar(progreso_fn, f"🎭 Género original: {g['nombre']} · {n_esc} escena(s) · voz: {perfil}")
    _avisar(progreso_fn, "ℹ️ IA gratis: imágenes Pollinations (Sana) + animación LTX-Video / WAN 2.2 (Hugging Face "
                         "Spaces anónimos). Límites reales: ~1 imagen cada 45 s, cuota anónima compartida y marca "
                         "de agua recortada; si los Spaces fallan entra el animador local 2.5D.")

    # ---------------- 1) GUION ----------------
    if es_imagen_propia:
        texto = str(idea or "").strip() or "Mira cómo cobra vida mi personaje."
        texto = re.sub(r"\s+", " ", texto)[:120]
        mov_propio = (str(movimiento).strip()[:240] if movimiento else
                      MOVIMIENTO_BASE + ", the character breathes and looks around")
        guion = {"titulo": _titulo_ok(texto if len(texto) <= 30 else "MI ANIME IA"),
                 "escenas": [{"texto": texto, "visual": "", "movimiento": mov_propio}],
                 "genero": gkey, "fuente": "imagen_propia"}
    elif preview:
        # en preview no gastamos cuota de texto: guion base del genero (o idea como titulo)
        guion = _guion_base_original(gkey, n_esc, idea)
    else:
        guion = _generar_guion_anime(gkey, idea, n_esc, usar_ia=usar_ia, config_ia=config_ia,
                                     progreso_fn=progreso_fn)
    esc_list = guion["escenas"][:n_esc]
    titulo = guion["titulo"]

    if not es_imagen_propia and preview:
        dir_p = CARPETA_CACHE / "previews"
        dir_p.mkdir(parents=True, exist_ok=True)
        rutas = []
        for i, e in enumerate(esc_list):
            if _detenido(detener_event):
                break
            prompt = _prompt_imagen(g, e, idea)
            seed = g["semilla"] + i * 13
            r = _ruta_img_cache(prompt, seed)
            _avisar(progreso_fn, f"🎨 Imagen anime {i + 1}/{len(esc_list)} (Pollinations Sana)...")
            if _pedir_imagen_pollinations(prompt, seed, r, progreso_fn, detener_event):
                dst = dir_p / f"anime_ia_{gkey}_{i + 1:02d}_{datetime.now().strftime('%H%M%S')}.png"
                try:
                    shutil.copyfile(r, dst)
                    rutas.append(str(dst))
                except Exception:
                    pass
        return rutas

    # ---------------- 2) POR ESCENA: VOZ + IMAGEN + ANIMACION ----------------
    escenas_ok = []
    fuentes = {"imagen": [], "video": [], "guion": guion.get("fuente", "")}
    for i, e in enumerate(esc_list):
        if _detenido(detener_event):
            break
        # --- voz / subtitulos ---
        _avisar(progreso_fn, f"🎙️ Voz {i + 1}/{len(esc_list)}: {e['texto'][:56]}...")
        try:
            ruta_v, palabras, dur_voz = HA._tts_escena(e["texto"], perfil, con_voz=True)
        except Exception as ex:
            _avisar(progreso_fn, f"⚠️ Voz falló ({ex}); sigo sin voz en esta escena.")
            ruta_v, palabras, dur_voz = None, HA._tts_escena(e["texto"], perfil, con_voz=False)[1:]
        dur_obj = max(float(dur_clip), float(dur_voz or 0.0) + 0.55, 2.4)

        # --- imagen anime ---
        seed = g["semilla"] + i * 13
        if es_imagen_propia and i == 0:
            img_path = CARPETA_IMGS / f"propia_{uuid.uuid4().hex[:10]}.png"
            try:
                im = Image.open(str(imagen_propia))
                im = _cover(im, ANCHO_IMG, ALTO_IMG)
                im.save(str(img_path), "PNG")
                fuentes["imagen"].append("imagen_propia")
            except Exception as ex:
                _avisar(progreso_fn, f"❌ No pude abrir tu imagen: {ex}")
                return None
        else:
            prompt = _prompt_imagen(g, e, idea)
            img_path = _ruta_img_cache(prompt, seed)
            if not (img_path.exists() and img_path.stat().st_size > 8000):
                _avisar(progreso_fn, f"🎨 Imagen anime {i + 1}/{len(esc_list)} (Pollinations Sana, gratis)...")
            if _pedir_imagen_pollinations(prompt, seed, img_path, progreso_fn, detener_event):
                fuentes["imagen"].append("pollinations_sana")
            else:
                _avisar(progreso_fn, f"⚠️ No se pudo generar la imagen de la escena {i + 1}; la salto.")
                fuentes["imagen"].append("fallo")
                continue

        # --- animacion ---
        mov = e.get("movimiento") or MOVIMIENTO_BASE
        clip_path = None
        fuente_v = None
        if not solo_local and time.time() >= _CUOTA_VIDEO[0]:
            _avisar(progreso_fn, f"🎞️ Animando escena {i + 1}/{len(esc_list)} con LTX-Video (Space gratis)...")
            clip_path = _animar_ltx(img_path, mov, seed=seed, duracion=dur_clip,
                                    progreso_fn=progreso_fn, detener_event=detener_event)
            if clip_path:
                fuente_v = "ltx-video-distilled (HF Space gratis)"
            elif usar_wan and not _detenido(detener_event) and time.time() >= _CUOTA_VIDEO[0]:
                _avisar(progreso_fn, f"🎞️ LTX no dio video; pruebo respaldo WAN 2.2 (Space gratis)...")
                clip_path = _animar_wan(img_path, mov, seed=seed, duracion=dur_clip,
                                        progreso_fn=progreso_fn, detener_event=detener_event)
                if clip_path:
                    fuente_v = "wan-2.2-i2v (HF Space gratis)"
        if not clip_path and not _detenido(detener_event):
            _avisar(progreso_fn, f"🎞️ Animación local 2.5D para la escena {i + 1} (zoom/paneo + partículas, sin IA)...")
            clip_path = _animar_local(img_path, mov, seed=seed, duracion=dur_clip,
                                      particulas=g["particulas"], progreso_fn=progreso_fn)
            if clip_path:
                fuente_v = "local 2.5D MACRA (zoom/paneo + partículas)"
        if not clip_path:
            fuentes["video"].append("fallo")
            continue
        fuentes["video"].append(fuente_v)
        dur_real_clip = _duracion_video(clip_path) or dur_clip
        dur_esc = max(float(dur_real_clip), float(dur_voz or 0.0) + 0.55, 2.4)
        n_fr = int(math.ceil(dur_esc * FPS))
        dur_esc = n_fr / float(FPS)
        escenas_ok.append({"clip": clip_path, "dur": dur_esc, "voz": ruta_v, "palabras": palabras,
                           "texto": e["texto"], "imagen": str(img_path)})

    if _detenido(detener_event):
        _avisar(progreso_fn, "⏹️ Anime IA detenido por el usuario.")
        return None

    # ---------------- 3) RESPALDO SI NO HUBO NINGUNA IMAGEN IA ----------------
    if not escenas_ok:
        if es_imagen_propia:
            _avisar(progreso_fn, "❌ No se pudo animar tu imagen.")
            return None
        _avisar(progreso_fn, "⚠️ La IA gratis no respondió (imágenes). Uso el motor anime 2.5D local de MACRA...")
        try:
            r = HA.generar_historia_animada(
                estilo="anime", tema=idea, duracion=max(15.0, n_esc * 4.0), voz=perfil, musica=bool(musica),
                usar_ia=False, progreso_fn=progreso_fn, log_fn=log_fn, detener_event=detener_event)
        except Exception as ex:
            _avisar(progreso_fn, f"❌ Respaldo local falló: {ex}")
            r = None
        ULTIMO_RESULTADO = {"salida": r, "genero": gkey, "titulo": "RESPALDO ANIME 2.5D", "escenas": n_esc,
                            "fuentes": {"guion": "biblioteca", "imagen": "respaldo_local", "video": "motor 2.5D MACRA"}}
        return r

    # ---------------- 4) COMPONER VIDEO FINAL ----------------
    marca = datetime.now().strftime("%Y%m%d_%H%M%S")
    salida = CARPETA_VIDEOS / f"ANIME_IA_{gkey}_{_slug(titulo)}_{marca}.mp4"
    ok = _componer_video(escenas_ok, titulo, gkey, g["particulas"], salida, musica=musica,
                         progreso_fn=progreso_fn, log_fn=log_fn, detener_event=detener_event)
    if not ok:
        ULTIMO_RESULTADO = {"salida": None, "genero": gkey, "titulo": titulo, "escenas": len(escenas_ok),
                            "fuentes": fuentes}
        return None
    seg = max(1, int(time.time() - t_ini))
    tam = os.path.getsize(str(salida))
    ULTIMO_RESULTADO = {"salida": str(salida), "genero": gkey, "titulo": titulo, "escenas": len(escenas_ok),
                        "duracion": round(sum(s["dur"] for s in escenas_ok), 1), "fuentes": fuentes,
                        "segundos": seg, "bytes": tam}
    if log_fn:
        try:
            log_fn(f"ANIME-IA: {gkey} | {titulo} | {len(escenas_ok)} escenas | {tam // 1024} KB | {seg}s | "
                   f"imagen={set(fuentes['imagen'])} | video={set(fuentes['video'])}")
        except Exception:
            pass
    _avisar(progreso_fn, f"✅ ¡ANIME IA LISTO! ({tam // 1024} KB, {seg}s, {len(escenas_ok)} escena(s))\n🎬 Archivo: {salida}")
    _avisar(progreso_fn, "📌 Fuentes usadas -> imagen: " + ", ".join(sorted(set(fuentes["imagen"])))
                         + " | animación: " + ", ".join(sorted(set(str(x) for x in fuentes["video"]))))
    if any(str(f).startswith("local") for f in fuentes["video"]):
        _avisar(progreso_fn, "ℹ️ Ojo: al menos una escena se animó con el respaldo local 2.5D (la cuota gratis de "
                             "video IA no estaba disponible en ese momento).")
    return str(salida)


def animar_imagen_anime(imagen, texto=None, movimiento=None, genero="shonen", voz=None, musica=True,
                        progreso_fn=None, log_fn=None, detener_event=None, solo_local=False, usar_wan=True):
    """Anima UNA imagen anime que ya tengas (PNG/JPG) con IA gratis (LTX-Video / local) y le pone voz,
    subtitulo, musica y banner MACRA. Devuelve la ruta del MP4 o None."""
    idea = str(texto or "").strip() or "Mira cómo cobra vida mi personaje."
    gkey = normalizar_genero(genero)
    return generar_video_anime_ia(
        genero=gkey, idea=idea, escenas=1, voz=voz, musica=musica, usar_ia=False, duracion_clip=4,
        progreso_fn=progreso_fn, log_fn=log_fn, detener_event=detener_event, imagen_propia=imagen,
        solo_local=solo_local, usar_wan=usar_wan, movimiento=movimiento)


if __name__ == "__main__":
    # prueba rapida por consola: python anime_ia.py [genero] [escenas] [idea]
    gen = sys.argv[1] if len(sys.argv) > 1 else "shonen"
    nec = int(sys.argv[2]) if len(sys.argv) > 2 else 3
    ide = sys.argv[3] if len(sys.argv) > 3 else None
    r = generar_video_anime_ia(genero=gen, idea=ide, escenas=nec, progreso_fn=print)
    print("RESULTADO:", r)
    print("DETALLE:", json.dumps(ULTIMO_RESULTADO, ensure_ascii=False))
