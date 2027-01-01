# -*- coding: utf-8 -*-
"""
historias_animadas.py - Historias Animadas de MACRA PC (estilo "En este pueblo" / Minecraft / Anime / Free Fire).

Motor 2.5D propio (sin Blender ni GPU) que hace videos verticales 720x1280 (30 fps) desde la PC:
  1) GUION: historia original con formula de 4 tiempos (regla, ejemplos, problema, giro) escrita
     por IA (Gemini, el que ya usa MACRA) o desde la biblioteca propia de MACRA si no hay internet.
  2) PERSONAJES: usa tus imagenes de referencia de C:/MACRA/personajes (PGAMPLEYS y MACRA_GAMER),
     las recorta con chroma key y las anima con fisica de resortes (overshoot, squash & stretch).
  3) ESCENAS: fondos dibujados por capas (cielo, lejos, suelo, frente) con paralaje real de camara,
     tipo Roblox pueblo, Minecraft, Anime (escuela/sakura/ciudad) o isla estilo battle royale.
  4) RITMO: una imagen nueva aprox. cada 1.5-2 s, cortes duros, camara con punch/crash zoom/whip/shake,
     onomatopeyas, lineas de velocidad, polvo, destellos y particulas ambientales.
  5) AUDIO: voz es-MX (edge-tts con tiempos por palabra), subtitulos de UNA palabra a la vez con
     pop-in (blanco/amarillo, contorno negro), SFX sintetizados y musica instrumental propia opcional.

Todo el arte y el codigo son propios de MACRA (creador: PGAMPLEYS / Yosef Martinez).
Sin cuentas, sin pagar APIs, sin copiar videos, arte ni logos de otros.
"""

import hashlib
import json
import math
import os
import random
import re
import shutil
import subprocess
import time
import urllib.error
import urllib.request
import wave
from datetime import datetime
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

BASE = Path("C:/MACRA").resolve()
CARPETA_PERSONAJES = BASE / "personajes"
CARPETA_VIDEOS = BASE / "videos_creados"
CARPETA_TMP = BASE / "capturas"
CARPETA_CACHE = BASE / "capturas" / "_cache_ha"
CARPETA_ADMIN = Path(os.environ.get("LOCALAPPDATA", str(BASE))) / "MACRA" / "historias"

import ha_arte as A
import ha_anim as AN
try:
    import ha_comic as HC
except Exception:
    HC = None

W, H, FPS = 720, 1280, 30
BW, BH = A.BW, A.BH  # 900 x 1600 (base de dibujo)
PIE = A.PIE           # 1195: y base donde pisan los personajes
ESC_OUT = H / float(BH)

# ==============================================================================
# ESTILOS
# ==============================================================================

ESTILOS_INFO = {
    "roblox_pueblo": {
        "clave": "roblox_pueblo",
        "nombre": "Pueblo estilo Roblox",
        "banner": "EN ESTE PUEBLO",
        "voz": "energia",
        "nicho": "Misterio de pueblo con reglas raras y humor mexicano (terror suave); cada video trae una regla nueva.",
        "desc": "Regla absurda en un pueblo de bloques: PGAMPLEYS y MACRA GAMER descubren que pasa si la rompes.",
        "lugares": list(A.MAPA_LUGARES["roblox_pueblo"].keys()),
    },
    "minecraft_pueblo": {
        "clave": "minecraft_pueblo",
        "nombre": "Pueblo estilo Minecraft (EN ESTE PUEBLO)",
        "banner": "EN ESTE PUEBLO",
        "voz": "energia",
        "nicho": "Minecraft: aldeanos con secretos y reglas del mundo bloque a bloque; misterio y comedia.",
        "desc": "Pueblo de bloques Minecraft con aldeanos raros: regla del pueblo o del mundo, problema y giro.",
        "lugares": list(A.MAPA_LUGARES["minecraft_pueblo"].keys()),
    },
    "roblox_crush": {
        "clave": "roblox_crush",
        "nombre": "Roblox de tu CRUSH (romance escolar)",
        "banner": "MI CRUSH",
        "voz": "energia",
        "nicho": "Romance escolar en primera persona ('Mi crush...'): malentendidos, celos y final bonito, gancho de storytime.",
        "desc": "Romance escolar en primera persona: PGAMPLEYS y su crush LUNA (hoodie menta, pelo morado y pinza de corazon) viven un favor, un malentendido y un giro bonito o gracioso, estilo storytime.",
        "lugares": list(A.MAPA_LUGARES["roblox_crush"].keys()),
    },
    "anime": {
        "clave": "anime",
        "nombre": "Anime (escuela / sakura)",
        "banner": "EN ESTA ESCUELA",
        "voz": "narrador",
        "nicho": "Anime escolar misterioso con regla y giro.",
        "desc": "Escuela, sakura y atardecer: regla misteriosa de anime con giro.",
        "lugares": list(A.MAPA_LUGARES["anime"].keys()),
    },
    "freefire_isla": {
        "clave": "freefire_isla",
        "nombre": "Isla estilo battle royale",
        "banner": "EN ESTA ISLA",
        "voz": "energia",
        "nicho": "Battle royale en isla con trampas y bots.",
        "desc": "Isla, zona segura y bots: regla de supervivencia con giro.",
        "lugares": list(A.MAPA_LUGARES["freefire_isla"].keys()),
    },
}

_ALIAS_ESTILO = {
    "pueblo": "roblox_pueblo", "roblox": "roblox_pueblo", "roblox_pueblo": "roblox_pueblo",
    "en_este_pueblo": "roblox_pueblo", "ene stepueblo": "roblox_pueblo", "robloxpueblo": "roblox_pueblo",
    "minecraft": "minecraft_pueblo", "minecraft_pueblo": "minecraft_pueblo", "mc": "minecraft_pueblo",
    "anime": "anime", "escuela": "anime", "sakura": "anime",
    "freefire": "freefire_isla", "free_fire": "freefire_isla", "freefire_isla": "freefire_isla",
    "isla": "freefire_isla", "battle": "freefire_isla", "battle_royale": "freefire_isla",
    "crush": "roblox_crush", "mi_crush": "roblox_crush", "tu_crush": "roblox_crush",
    "roblox_crush": "roblox_crush", "de_tu_crush": "roblox_crush", "romance": "roblox_crush",
    "amor": "roblox_crush", "novia": "roblox_crush", "storytime": "roblox_crush",
}

ACCIONES_IA = ["idle", "aparecer", "entrar", "caminar", "caer", "salto", "temblar", "asustado",
               "senalar", "huir", "flotar", "agacharse", "glitch", "celebrar"]
CAMARAS_IA = ["punch_in", "crash_zoom", "whip_left", "whip_right", "tilt", "orbit_l", "orbit_r",
              "wide", "shake", "zoom_out"]
ONOS_IA = ["¡PLOP!", "¡BOING!", "¡ZAS!", "¡AH!", "¡BZZT!", "¡WOO!", "¡CHIS!", "¡BUM!"]


def normalizar_estilo(s):
    k = re.sub(r"\s+", "_", str(s or "").strip().lower())
    return _ALIAS_ESTILO.get(k, "roblox_pueblo")


def _avisar(progreso_fn, msg):
    print(msg, flush=True)
    if progreso_fn:
        try:
            progreso_fn(msg)
        except Exception:
            pass


def info_estilo(estilo):
    return ESTILOS_INFO[normalizar_estilo(estilo)]


def _slug(s):
    s = str(s or "").lower()
    s = "".join(c for c in s if c.isalnum() or c in " -_")[:28].strip().replace(" ", "_")
    return s or "historia"


# ==============================================================================
# BIBLIOTECA PROPIA DE HISTORIAS (respaldo sin internet / sin IA)
# Formato por escena: (texto, lugar, [(actor, accion)...], camara, ono, "")
# ==============================================================================

_BIBLIOTECA = {
    "roblox_pueblo": [
        {"titulo": "LA VELA DE LA VIEJITA", "regla": "En este pueblo, si te regalan una vela, nunca la prendas.",
         "escenas": [
             ("En este pueblo hay una regla.", "plaza", [("pgam", "senalar")], "crash_zoom", "", ""),
             ("Si alguien te regala una vela...", "plaza", [("pgam", "hablar")], "punch_in", "", ""),
             ("...nunca, nunca la prendas.", "noche", [("pgam", "temblar")], "shake", "¡ZAS!", ""),
             ("PGAMPLEYS llegó de visita ese verano.", "calle", [("pgam", "caminar")], "wide", "", ""),
             ("El pueblo estaba vacío a mediodía.", "plaza", [("pgam", "idle")], "orbit_l", "", ""),
             ("¿Dónde está toda la gente?", "calle", [("pgam", "hablar")], "punch_in", "", ""),
             ("Solo se oían las campanas.", "plaza", [("pgam", "idle")], "tilt", "", ""),
             ("A las ocho, tocaron a la puerta.", "casa", [("pgam", "asustado")], "crash_zoom", "¡TOC!", ""),
             ("Era una viejita con un farol.", "casa", [("pgam", "temblar")], "punch_in", "", ""),
             ("Te traje una vela, niño.", "casa", [("ninguno", "idle")], "orbit_r", "", ""),
             ("Para que no tengas miedo.", "casa", [("pgam", "idle")], "punch_in", "", ""),
             ("PGAMPLEYS recordó la regla.", "casa", [("pgam", "hablar")], "tilt", "", ""),
             ("Pero la viejita parecía buena.", "casa", [("pgam", "idle")], "wide", "", ""),
             ("Gracias, señora.", "casa", [("pgam", "hablar")], "punch_in", "", ""),
             ("La vela se encendió sola.", "casa", [("pgam", "asustado")], "crash_zoom", "¡FLASH!", ""),
             ("La viejita sonrió demasiado.", "noche", [("pgam", "temblar")], "shake", "", ""),
             ("Y su farol se apagó.", "noche", [("pgam", "asustado")], "punch_in", "", ""),
             ("MACRA, creo que metí la pata.", "casa", [("pgam", "hablar")], "whip_left", "", ""),
             ("MACRA GAMER salió con su libreta.", "casa", [("macra", "entrar")], "wide", "", ""),
             ("No dije que la prestaras.", "casa", [("pgam", "idle"), ("macra", "hablar")], "punch_in", "", ""),
             ("Dije que nunca la prendieras.", "casa", [("pgam", "idle"), ("macra", "senalar")], "orbit_l", "", ""),
             ("MACRA olió la vela.", "casa", [("macra", "agacharse")], "punch_in", "", ""),
             ("Huele a cera... y a pólvora.", "casa", [("pgam", "idle"), ("macra", "hablar")], "tilt", "", ""),
             ("Esto no es una vela.", "casa", [("macra", "senalar")], "crash_zoom", "", ""),
             ("Es la mecha de su farol.", "noche", [("pgam", "temblar"), ("macra", "senalar")], "punch_in", "", ""),
             ("Quería su fuego de vuelta.", "noche", [("pgam", "asustado"), ("macra", "temblar")], "shake", "", ""),
             ("PGAMPLEYS sopló la vela.", "casa", [("pgam", "hablar")], "punch_in", "", ""),
             ("La viejita quedó congelada.", "noche", [("pgam", "idle"), ("macra", "idle")], "wide", "¡ZAS!", ""),
             ("Y el pueblo volvió a tener luz.", "plaza", [("pgam", "celebrar"), ("macra", "celebrar")], "zoom_out", "¡WOO!", ""),
             ("En este pueblo, si te dan una vela...", "plaza", [("pgam", "hablar")], "punch_in", "", ""),
             ("...sopla. Y luego agradece.", "plaza", [("pgam", "celebrar"), ("macra", "celebrar")], "crash_zoom", "¡PLOP!", ""),
         ]},
        {"titulo": "EL NIÑO DEL SILBATO", "regla": "En este pueblo, si oyes un silbato de noche, no voltees.",
         "escenas": [
             ("En este pueblo hay otra regla.", "plaza", [("pgam", "senalar")], "crash_zoom", "", ""),
             ("Si oyes un silbato de noche...", "noche", [("pgam", "hablar")], "punch_in", "", ""),
             ("...no voltees. Nunca.", "noche", [("pgam", "temblar")], "shake", "", ""),
             ("PGAMPLEYS y MACRA GAMER llegaron al pueblo.", "calle", [("pgam", "caminar"), ("macra", "caminar")], "wide", "", ""),
             ("El puesto de tamales estaba solo.", "plaza", [("pgam", "idle"), ("macra", "idle")], "orbit_l", "", ""),
             ("¿Y el que silba tan bonito?", "plaza", [("pgam", "hablar"), ("macra", "idle")], "punch_in", "", ""),
             ("MACRA miró hacia el kiosko.", "plaza", [("pgam", "idle"), ("macra", "senalar")], "whip_right", "", ""),
             ("Sobre el kiosko había un niño.", "noche", [("pgam", "asustado"), ("macra", "temblar")], "crash_zoom", "¡FIUU!", ""),
             ("Tenía los ojos tapados con un trapo.", "noche", [("pgam", "temblar"), ("macra", "idle")], "punch_in", "", ""),
             ("Y el silbato no estaba en su boca.", "noche", [("pgam", "asustado"), ("macra", "senalar")], "tilt", "", ""),
             ("Estaba en el suelo.", "noche", [("pgam", "idle"), ("macra", "agacharse")], "punch_in", "", ""),
             ("El niño extendió la mano.", "noche", [("pgam", "asustado"), ("macra", "temblar")], "orbit_r", "", ""),
             ("PGAMPLEYS sintió que lo llamaba.", "noche", [("pgam", "flotar"), ("macra", "asustado")], "shake", "", ""),
             ("Casi volteó.", "noche", [("pgam", "flotar"), ("macra", "hablar")], "punch_in", "", ""),
             ("MACRA le tapó los oídos.", "noche", [("pgam", "idle"), ("macra", "entrar")], "crash_zoom", "", ""),
             ("No lo escuches.", "noche", [("pgam", "idle"), ("macra", "hablar")], "punch_in", "", ""),
             ("El niño bajó del kiosko.", "noche", [("pgam", "temblar"), ("macra", "asustado")], "wide", "", ""),
             ("Caminó de espaldas hacia ellos.", "noche", [("pgam", "temblar"), ("macra", "temblar")], "shake", "", ""),
             ("El silbato seguía sonando.", "noche", [("pgam", "asustado"), ("macra", "asustado")], "tilt", "¡FIUU!", ""),
             ("MACRA recordó algo importante.", "noche", [("pgam", "idle"), ("macra", "hablar")], "punch_in", "", ""),
             ("La regla no dice que no corras.", "noche", [("pgam", "idle"), ("macra", "senalar")], "crash_zoom", "", ""),
             ("¡Corre, PGAM!", "noche", [("pgam", "huir")], "whip_right", "¡ZAS!", ""),
             ("Corrieron hasta la plaza.", "calle", [("pgam", "huir"), ("macra", "huir")], "wide", "", ""),
             ("El silbato se escuchó más cerca.", "plaza", [("pgam", "asustado"), ("macra", "temblar")], "shake", "", ""),
             ("Pero nadie volteó.", "plaza", [("pgam", "idle"), ("macra", "idle")], "punch_in", "", ""),
             ("El silbido se fue apagando.", "plaza", [("pgam", "idle"), ("macra", "idle")], "zoom_out", "", ""),
             ("Y el kiosko amaneció vacío.", "plaza", [("pgam", "idle"), ("macra", "idle")], "wide", "", ""),
             ("En este pueblo, si oyes un silbato...", "plaza", [("pgam", "hablar"), ("macra", "idle")], "punch_in", "", ""),
             ("...corre. Y no voltees.", "plaza", [("pgam", "celebrar"), ("macra", "celebrar")], "crash_zoom", "¡PLOP!", ""),
         ]},
    ],
    "minecraft_pueblo": [
        {"titulo": "EL BLOQUE QUE ZUMBABA", "regla": "En este mundo, si un bloque zumba, no lo piques de noche.",
         "escenas": [
             ("En este mundo hay una regla.", "plaza", [("pgam", "senalar")], "crash_zoom", "", ""),
             ("Si un bloque zumba...", "plaza", [("pgam", "hablar")], "punch_in", "", ""),
             ("...no lo piques de noche.", "noche", [("pgam", "temblar")], "shake", "¡BZZT!", ""),
             ("PGAMPLEYS y MACRA GAMER armaron su casa.", "plaza", [("pgam", "caminar"), ("macra", "caminar")], "wide", "", ""),
             ("Todo el pueblo estaba tranquilo.", "granja", [("pgam", "idle"), ("macra", "idle")], "orbit_l", "", ""),
             ("Hasta que PGAMPLEYS oyó un zumbido.", "granja", [("pgam", "asustado"), ("macra", "idle")], "punch_in", "¡BZZT!", ""),
             ("Venía de la pared de la casa.", "granja", [("pgam", "senalar"), ("macra", "idle")], "whip_left", "", ""),
             ("MACRA, ¿tú pusiste un bloque que vibra?", "granja", [("pgam", "hablar"), ("macra", "idle")], "punch_in", "", ""),
             ("MACRA se acercó a escuchar.", "granja", [("pgam", "idle"), ("macra", "agacharse")], "orbit_r", "", ""),
             ("Suena como un enjambre.", "granja", [("pgam", "idle"), ("macra", "hablar")], "punch_in", "", ""),
             ("Solo hay un bloque raro.", "granja", [("pgam", "senalar"), ("macra", "idle")], "tilt", "", ""),
             ("Parecía carbón, pero brillaba.", "noche", [("pgam", "idle"), ("macra", "idle")], "punch_in", "", ""),
             ("Y la regla decía que no lo picaras.", "noche", [("pgam", "hablar"), ("macra", "idle")], "wide", "", ""),
             ("PGAMPLEYS ya tenía el pico listo.", "noche", [("pgam", "saltar"), ("macra", "asustado")], "crash_zoom", "¡CLINK!", ""),
             ("Solo un golpecito.", "noche", [("pgam", "hablar"), ("macra", "idle")], "punch_in", "", ""),
             ("El bloque se partió... y el zumbido creció.", "noche", [("pgam", "asustado"), ("macra", "asustado")], "shake", "¡BUM!", ""),
             ("Del hueco salieron chispas moradas.", "noche", [("pgam", "temblar"), ("macra", "temblar")], "punch_in", "", ""),
             ("Y un aldeano con los ojos blancos.", "noche", [("pgam", "asustado"), ("macra", "asustado")], "crash_zoom", "¡AH!", ""),
             ("¿¡Un aldeano dentro de la pared!?", "noche", [("pgam", "hablar"), ("macra", "idle")], "punch_in", "", ""),
             ("El aldeano solo movió la cabeza.", "noche", [("pgam", "idle"), ("macra", "idle")], "orbit_l", "", ""),
             ("Y señaló el techo.", "noche", [("pgam", "temblar"), ("macra", "senalar")], "whip_right", "", ""),
             ("Arriba había cien bloques zumbando.", "noche", [("pgam", "asustado"), ("macra", "temblar")], "zoom_out", "¡BZZT!", ""),
             ("MACRA entendió todo.", "noche", [("pgam", "idle"), ("macra", "hablar")], "punch_in", "", ""),
             ("El aldeano estaba atrapado.", "noche", [("pgam", "idle"), ("macra", "hablar")], "tilt", "", ""),
             ("Y el zumbido era su señal de auxilio.", "noche", [("pgam", "idle"), ("macra", "hablar")], "punch_in", "", ""),
             ("¡Pues ayúdalo, hombre!", "noche", [("pgam", "celebrar"), ("macra", "hablar")], "crash_zoom", "¡WOO!", ""),
             ("Entre los dos abrieron el techo.", "noche", [("pgam", "saltar"), ("macra", "saltar")], "wide", "¡PLOP!", ""),
             ("Y el pueblo volvió a dormir tranquilo.", "granja", [("pgam", "celebrar"), ("macra", "celebrar")], "zoom_out", "", ""),
             ("En este mundo, si un bloque zumba...", "granja", [("pgam", "hablar"), ("macra", "idle")], "punch_in", "", ""),
             ("...no lo piques. Pregúntale qué quiere.", "granja", [("pgam", "celebrar"), ("macra", "celebrar")], "crash_zoom", "¡BOING!", ""),
         ]},
        {"titulo": "EL ALDEANO DE LA PUERTA", "regla": "En este pueblo de bloques, si tocan tu puerta tres veces, no abras.",
         "escenas": [
             ("En este pueblo hay una regla.", "plaza", [("pgam", "senalar")], "crash_zoom", "", ""),
             ("Si tocan tu puerta tres veces...", "casa", [("pgam", "hablar")], "punch_in", "", ""),
             ("...no abras. Nunca.", "noche", [("pgam", "temblar")], "shake", "¡TOC!", ""),
             ("PGAMPLEYS y MACRA GAMER se mudaron.", "calle", [("pgam", "caminar"), ("macra", "caminar")], "wide", "", ""),
             ("Era una aldea de puro bloque.", "plaza", [("pgam", "idle"), ("macra", "idle")], "orbit_l", "", ""),
             ("Los aldeanos los miraban raro.", "plaza", [("pgam", "idle"), ("macra", "idle")], "tilt", "", ""),
             ("Pero nadie les contó la regla.", "granja", [("pgam", "hablar"), ("macra", "idle")], "punch_in", "", ""),
             ("A medianoche tocaron la puerta.", "casa", [("pgam", "asustado")], "crash_zoom", "¡TOC!", ""),
             ("Una vez.", "casa", [("pgam", "temblar")], "punch_in", "", ""),
             ("Dos veces.", "casa", [("pgam", "temblar")], "shake", "¡TOC!", ""),
             ("PGAMPLEYS ya iba a abrir.", "casa", [("pgam", "caminar")], "punch_in", "", ""),
             ("MACRA lo detuvo en seco.", "casa", [("pgam", "idle"), ("macra", "entrar")], "whip_left", "", ""),
             ("¡No abras! Falta la tercera.", "casa", [("pgam", "idle"), ("macra", "hablar")], "crash_zoom", "", ""),
             ("Afuera alguien respiró fuerte.", "noche", [("pgam", "asustado"), ("macra", "temblar")], "tilt", "", ""),
             ("Y la puerta se abrió sola.", "casa", [("pgam", "asustado"), ("macra", "asustado")], "crash_zoom", "¡PLOP!", ""),
             ("En el marco había un aldeano.", "casa", [("pgam", "temblar"), ("macra", "idle")], "punch_in", "", ""),
             ("Tenía los ojos blancos y no parpadeaba.", "casa", [("pgam", "asustado"), ("macra", "temblar")], "shake", "", ""),
             ("Traía una esmeralda en la mano.", "casa", [("pgam", "idle"), ("macra", "idle")], "punch_in", "", ""),
             ("Y le habló a PGAMPLEYS.", "casa", [("pgam", "idle"), ("macra", "idle")], "orbit_l", "", ""),
             ("Tercera vez. Ya entré.", "casa", [("pgam", "asustado"), ("macra", "asustado")], "crash_zoom", "¡AH!", ""),
             ("MACRA agarró su pico de diamante.", "casa", [("pgam", "idle"), ("macra", "senalar")], "punch_in", "", ""),
             ("Pero el aldeano solo quería comerciar.", "casa", [("pgam", "idle"), ("macra", "idle")], "tilt", "", ""),
             ("Le ofrecía la esmeralda por un pan.", "casa", [("pgam", "idle"), ("macra", "hablar")], "punch_in", "", ""),
             ("Era el aldeano más educado del pueblo.", "casa", [("pgam", "idle"), ("macra", "idle")], "wide", "", ""),
             ("El problema era su forma de tocar.", "noche", [("pgam", "hablar"), ("macra", "idle")], "punch_in", "", ""),
             ("¡Tres veces y a medianoche!", "casa", [("pgam", "celebrar"), ("macra", "hablar")], "crash_zoom", "¡ZAS!", "", [("pgam", "¡Tres veces y a medianoche!"), ("macra", "¡Toca más temprano, hombre!")]),
             ("Desde entonces dejaron un pan en la ventana.", "granja", [("pgam", "idle"), ("macra", "idle")], "wide", "", ""),
             ("En este pueblo, si tocan tres veces...", "plaza", [("pgam", "hablar"), ("macra", "idle")], "punch_in", "", ""),
             ("...no abras. Desliza el pan por debajo.", "plaza", [("pgam", "celebrar"), ("macra", "celebrar")], "crash_zoom", "¡PLOP!", ""),
         ]},
    ],
    "roblox_crush": [
        {"titulo": "MI CRUSH ME PIDIÓ SU LIBRETA", "regla": "Si tu crush te pide su libreta, ábrela antes de devolverla.",
         "escenas": [
             ("Mi crush me pidió su libreta prestada.", "salon", [("pgam", "hablar"), ("crush", "idle")], "crash_zoom", "", ""),
             ("Bueno, yo se la pedí a ella.", "salon", [("pgam", "hablar"), ("crush", "idle")], "punch_in", "", ""),
             ("Y me dijo: cuídala mucho.", "salon", [("pgam", "idle"), ("crush", "hablar")], "punch_in", "", "", [("pgam", "Y me dijo:"), ("crush", "Cuídala mucho, ¿sí?")]),
             ("PGAMPLEYS llegó a su casa feliz.", "calle", [("pgam", "caminar")], "wide", "", ""),
             ("Esa noche la abrió para estudiar.", "casa", [("pgam", "idle")], "punch_in", "", ""),
             ("Y encontró una página doblada.", "casa", [("pgam", "asustado")], "crash_zoom", "¡ZAS!", ""),
             ("Decía: PGAM, no mires atrás.", "casa", [("pgam", "temblar")], "tilt", "", ""),
             ("¿Ella sabía que yo iba a leer?", "casa", [("pgam", "hablar")], "punch_in", "", ""),
             ("Al día siguiente se la devolvió.", "patio", [("pgam", "idle"), ("crush", "idle")], "wide", "", ""),
             ("Ella lo esperaba en el patio.", "patio", [("pgam", "idle"), ("crush", "hablar")], "punch_in", "", ""),
             ("¿La abriste?", "patio", [("pgam", "idle"), ("crush", "hablar")], "punch_in", "", "", [("crush", "¿La abriste?"), ("pgam", "Solo una página...")]),
             ("PGAMPLEYS se puso rojo.", "patio", [("pgam", "temblar"), ("crush", "idle")], "punch_in", "", ""),
             ("Ella se rió y le dio otra hoja.", "patio", [("pgam", "idle"), ("crush", "hablar")], "orbit_l", "", ""),
             ("Era una lista de cosas para hacer.", "salon", [("pgam", "idle"), ("crush", "idle")], "punch_in", "", ""),
             ("Número uno: caminar juntos a clase.", "salon", [("pgam", "hablar"), ("crush", "idle")], "tilt", "", ""),
             ("MACRA lo vio todo desde lejos.", "patio", [("pgam", "idle"), ("macra", "hablar")], "whip_right", "", ""),
             ("Bro, te está dando señales.", "patio", [("pgam", "idle"), ("macra", "hablar")], "crash_zoom", "", "", [("macra", "Bro, te está dando señales."), ("pgam", "¿Tú crees?")]),
             ("Pero había algo raro en la lista.", "salon", [("pgam", "idle"), ("macra", "idle")], "punch_in", "", ""),
             ("Número diez: no lo mires a los ojos.", "noche", [("pgam", "temblar"), ("macra", "asustado")], "shake", "¡BZZT!", ""),
             ("¿A quién no debía mirar?", "noche", [("pgam", "hablar"), ("macra", "idle")], "punch_in", "", ""),
             ("Al día siguiente, algo pasó en el patio.", "patio", [("pgam", "asustado"), ("crush", "senalar")], "crash_zoom", "¡AH!", ""),
             ("Un chico raro le hablaba a su crush.", "patio", [("pgam", "temblar"), ("crush", "idle")], "punch_in", "", ""),
             ("Y PGAMPLEYS recordó el número diez.", "patio", [("pgam", "idle"), ("crush", "idle")], "tilt", "", ""),
             ("Se paró en medio de los dos.", "patio", [("pgam", "entrar"), ("crush", "idle")], "crash_zoom", "", ""),
             ("Oye, ella está conmigo.", "patio", [("pgam", "hablar"), ("crush", "idle")], "punch_in", "", ""),
             ("Su crush sonrió y le apretó la mano.", "patio", [("pgam", "celebrar"), ("crush", "celebrar")], "zoom_out", "¡WOO!", ""),
             ("La lista era para espantar al chico raro.", "salon", [("pgam", "idle"), ("crush", "hablar")], "punch_in", "", ""),
             ("Era su forma de decir: te elijo a ti.", "salon", [("pgam", "celebrar"), ("crush", "celebrar")], "crash_zoom", "¡PLOP!", ""),
             ("Si tu crush te pide su libreta...", "escuela", [("pgam", "hablar"), ("crush", "idle")], "punch_in", "", ""),
             ("...ábrela. Y luego camina con ella a clase.", "escuela", [("pgam", "celebrar"), ("crush", "celebrar")], "zoom_out", "¡WOO!", ""),
         ]},
        {"titulo": "MI CRUSH ME CONFUNDIÓ CON OTRO", "regla": "Si tu crush te confunde con otro, ve de todos modos: igual y el otro eres tú.",
         "escenas": [
             ("Mi crush me mandó un mensaje.", "noche", [("pgam", "hablar")], "crash_zoom", "", ""),
             ("Decía: ¿vienes conmigo a la fiesta?", "noche", [("pgam", "idle"), ("crush", "idle")], "punch_in", "", ""),
             ("PGAMPLEYS contestó que sí en un segundo.", "casa", [("pgam", "celebrar")], "punch_in", "", ""),
             ("Pero el mensaje era para otro.", "casa", [("pgam", "asustado")], "shake", "¡BZZT!", ""),
             ("PGAM, ¿tú eres Mateo?", "calle", [("pgam", "idle"), ("crush", "hablar")], "punch_in", "", ""),
             ("No. Soy PGAMPLEYS.", "calle", [("pgam", "hablar"), ("crush", "idle")], "punch_in", "", ""),
             ("Ella se tapó la cara.", "calle", [("pgam", "idle"), ("crush", "temblar")], "orbit_l", "", ""),
             ("Olvídalo, qué pena.", "calle", [("pgam", "idle"), ("crush", "hablar")], "punch_in", "", ""),
             ("Pero PGAMPLEYS ya se había emocionado.", "calle", [("pgam", "idle")], "tilt", "", ""),
             ("Así que fue a la fiesta de todos modos.", "patio", [("pgam", "caminar"), ("macra", "caminar")], "wide", "", ""),
             ("MACRA lo acompañó por si acaso.", "patio", [("pgam", "idle"), ("macra", "hablar")], "punch_in", "", ""),
             ("Su crush estaba sola junto a la puerta.", "patio", [("pgam", "idle"), ("crush", "idle")], "orbit_r", "", ""),
             ("¿Vienes a buscarme?", "patio", [("pgam", "idle"), ("crush", "hablar")], "punch_in", "", ""),
             ("Dijiste que sí, ¿no?", "patio", [("pgam", "idle"), ("crush", "hablar")], "punch_in", "", ""),
             ("Yo no dije nada.", "patio", [("pgam", "hablar"), ("crush", "idle")], "punch_in", "", ""),
             ("Solo mandé el mensaje.", "patio", [("pgam", "hablar"), ("crush", "idle")], "punch_in", "", ""),
             ("Ella sacó su celular y le mostró la pantalla.", "patio", [("pgam", "idle"), ("crush", "senalar")], "crash_zoom", "", ""),
             ("El mensaje decía: ¿vienes conmigo, PGAM?", "patio", [("pgam", "asustado"), ("crush", "idle")], "punch_in", "¡ZAS!", ""),
             ("Entonces Mateo era ella.", "patio", [("pgam", "asustado"), ("crush", "idle")], "tilt", "", ""),
             ("Su celular había cambiado el nombre.", "patio", [("pgam", "idle"), ("crush", "hablar")], "punch_in", "", ""),
             ("PGAMPLEYS se quedó sin palabras.", "patio", [("pgam", "temblar"), ("crush", "idle")], "punch_in", "", ""),
             ("Ella le tomó la mano.", "patio", [("pgam", "idle"), ("crush", "hablar")], "orbit_l", "", ""),
             ("¿Entonces sí estabas hablando conmigo?", "patio", [("pgam", "hablar"), ("crush", "idle")], "punch_in", "", ""),
             ("Siempre fui yo, tonto.", "patio", [("pgam", "idle"), ("crush", "hablar")], "punch_in", "", ""),
             ("MACRA celebró desde la puerta.", "patio", [("macra", "celebrar")], "zoom_out", "¡WOO!", ""),
             ("Si tu crush te confunde con otro...", "escuela", [("pgam", "hablar"), ("crush", "idle")], "punch_in", "", ""),
             ("...ve de todos modos. Igual y el otro eres tú.", "escuela", [("pgam", "celebrar"), ("crush", "celebrar")], "crash_zoom", "¡PLOP!", ""),
         ]},
    ],
    "anime": [
        {"titulo": "LA SILLA DEL FONDO", "regla": "En esta escuela, si te duermes en la silla del fondo, despiertas en otro mundo.",
         "escenas": [
             ("En esta escuela hay una regla.", "escuela", [("pgam", "senalar")], "crash_zoom", "", ""),
             ("Nunca te duermas en la silla del fondo.", "salon", [("pgam", "hablar")], "punch_in", "", ""),
             ("Porque despiertas en otro lado.", "noche", [("pgam", "temblar")], "shake", "", ""),
             ("PGAMPLEYS llegó tarde a clase.", "escuela", [("pgam", "caminar")], "wide", "", ""),
             ("La única silla libre era la del fondo.", "salon", [("pgam", "idle")], "orbit_l", "", ""),
             ("Se sentó sin pensarlo.", "salon", [("pgam", "agacharse")], "punch_in", "", ""),
             ("El profesor hablaba de historia antigua.", "salon", [("pgam", "idle")], "tilt", "", ""),
             ("Y el sol de la tarde daba en la cara.", "salon", [("pgam", "idle")], "wide", "", ""),
             ("PGAMPLEYS se quedó dormido.", "salon", [("pgam", "flotar")], "punch_in", "¡ZZZ!", ""),
             ("Cuando abrió los ojos, el salón estaba vacío.", "salon", [("pgam", "asustado")], "crash_zoom", "", ""),
             ("Y afuera era de noche.", "noche", [("pgam", "temblar")], "shake", "", ""),
             ("Sobre el pizarrón había un mensaje.", "salon", [("pgam", "senalar")], "punch_in", "", ""),
             ("Bienvenido a la escuela de los que se duermen.", "noche", [("pgam", "asustado")], "tilt", "", ""),
             ("La puerta se abrió sola.", "salon", [("pgam", "asustado")], "whip_left", "¡PLOP!", ""),
             ("Y entró MACRA GAMER.", "salon", [("pgam", "idle"), ("macra", "entrar")], "punch_in", "", ""),
             ("¿Tú también te dormiste?", "salon", [("pgam", "hablar"), ("macra", "idle")], "orbit_r", "", ""),
             ("No. Yo vine a salvarte.", "salon", [("pgam", "idle"), ("macra", "hablar")], "punch_in", "", ""),
             ("MACRA GAMER abrió su cuaderno.", "salon", [("pgam", "idle"), ("macra", "hablar")], "tilt", "", ""),
             ("Dice que hay que despertar al primer alumno.", "salon", [("pgam", "idle"), ("macra", "senalar")], "punch_in", "", ""),
             ("¿Cuál primer alumno?", "salon", [("pgam", "hablar"), ("macra", "idle")], "punch_in", "", ""),
             ("El que lleva mil años en esa silla.", "noche", [("pgam", "temblar"), ("macra", "temblar")], "crash_zoom", "", ""),
             ("La silla empezó a temblar.", "noche", [("pgam", "asustado"), ("macra", "asustado")], "shake", "¡BZZT!", ""),
             ("Y de atrás salió un estudiante fantasma.", "noche", [("pgam", "asustado"), ("macra", "temblar")], "punch_in", "¡AH!", ""),
             ("No quería asustar. Quería entregar su tarea.", "noche", [("pgam", "idle"), ("macra", "idle")], "orbit_l", "", ""),
             ("PGAMPLEYS la recibió y el fantasma sonrió.", "noche", [("pgam", "hablar"), ("macra", "idle")], "punch_in", "", ""),
             ("El salón volvió a la normalidad.", "salon", [("pgam", "celebrar"), ("macra", "celebrar")], "zoom_out", "¡WOO!", ""),
             ("En esta escuela, si te duermes en el fondo...", "escuela", [("pgam", "hablar"), ("macra", "idle")], "punch_in", "", ""),
             ("...despiertas a tiempo. O entregas la tarea.", "escuela", [("pgam", "celebrar"), ("macra", "celebrar")], "crash_zoom", "¡PLOP!", ""),
         ]},
    ],
    "freefire_isla": [
        {"titulo": "LA ZONA SEGURA FALSA", "regla": "En esta isla, si ves una zona segura que no existe, no camines hacia la luz.",
         "escenas": [
             ("En esta isla hay una regla.", "isla", [("pgam", "senalar")], "crash_zoom", "", ""),
             ("Si ves una zona segura...", "isla", [("pgam", "hablar")], "punch_in", "", ""),
             ("...que no está en el mapa, no camines hacia ella.", "bahia", [("pgam", "temblar")], "shake", "¡BZZT!", ""),
             ("PGAMPLEYS y MACRA GAMER cayeron en la isla.", "isla", [("pgam", "caer"), ("macra", "caer")], "wide", "¡PLOP!", ""),
             ("Solo quedaban ellos dos en la partida.", "selva", [("pgam", "caminar"), ("macra", "caminar")], "orbit_l", "", ""),
             ("El círculo se cerraba rápido.", "bahia", [("pgam", "idle"), ("macra", "idle")], "punch_in", "", ""),
             ("MACRA, veo una zona segura allá.", "isla", [("pgam", "senalar"), ("macra", "idle")], "whip_right", "", ""),
             ("Pero esa zona no estaba en el mapa.", "isla", [("pgam", "idle"), ("macra", "temblar")], "tilt", "", ""),
             ("Brillaba demasiado bonito.", "noche", [("pgam", "flotar"), ("macra", "asustado")], "punch_in", "", ""),
             ("Era una burbuja azul y tibia.", "noche", [("pgam", "idle"), ("macra", "idle")], "orbit_r", "", ""),
             ("PGAMPLEYS dio un paso hacia la luz.", "noche", [("pgam", "caminar"), ("macra", "asustado")], "punch_in", "¡ZAS!", ""),
             ("MACRA lo detuvo del brazo.", "noche", [("pgam", "idle"), ("macra", "entrar")], "crash_zoom", "", ""),
             ("¡Espera! ¿No ves que no hay suelo?", "noche", [("pgam", "idle"), ("macra", "hablar")], "punch_in", "", ""),
             ("Debajo de la luz había puro vacío.", "noche", [("pgam", "asustado"), ("macra", "temblar")], "shake", "", ""),
             ("Y algo moviéndose en el fondo.", "noche", [("pgam", "temblar"), ("macra", "temblar")], "punch_in", "", ""),
             ("Era un bot gigante.", "noche", [("pgam", "asustado"), ("macra", "asustado")], "crash_zoom", "¡AH!", ""),
             ("Con la cara de todos los jugadores perdidos.", "noche", [("pgam", "temblar"), ("macra", "temblar")], "tilt", "", ""),
             ("Le tendió la mano a PGAMPLEYS.", "noche", [("pgam", "idle"), ("macra", "asustado")], "orbit_l", "", ""),
             ("Ven, aquí hay botín gratis.", "noche", [("pgam", "idle"), ("macra", "idle")], "punch_in", "", ""),
             ("PGAMPLEYS recordó la regla.", "noche", [("pgam", "hablar"), ("macra", "idle")], "tilt", "", ""),
             ("Y en lugar de caminar...", "noche", [("pgam", "agacharse"), ("macra", "idle")], "punch_in", "", ""),
             ("...le lanzó una granada.", "noche", [("pgam", "saltar"), ("macra", "celebrar")], "crash_zoom", "¡BUM!", ""),
             ("La burbuja se rompió en mil pedazos.", "noche", [("pgam", "idle"), ("macra", "idle")], "wide", "", ""),
             ("El bot se desvaneció y cayó el botín de verdad.", "isla", [("pgam", "celebrar"), ("macra", "celebrar")], "zoom_out", "¡WOO!", ""),
             ("En esta isla, si ves una zona segura falsa...", "bahia", [("pgam", "hablar"), ("macra", "idle")], "punch_in", "", ""),
             ("...no camines. Lánzale una granada.", "bahia", [("pgam", "celebrar"), ("macra", "celebrar")], "crash_zoom", "¡BOING!", ""),
         ]},
    ],
}

# --- v2.5: biblioteca actualizada con TODO el elenco con nombre propio (cada estilo usa a sus personajes) ---
_BIBLIOTECA["roblox_pueblo"] = [
    {"titulo": "LA VELA DE DOÑA ROSITA", "regla": "En este pueblo, si te regalan una vela, nunca la prendas.",
     "escenas": [
         ("En este pueblo hay una regla.", "plaza", [("pgam", "senalar")], "crash_zoom", "", ""),
         ("Si alguien te regala una vela...", "plaza", [("pgam", "hablar")], "punch_in", "", ""),
         ("...nunca, nunca la prendas.", "noche", [("pgam", "temblar")], "shake", "¡ZAS!", ""),
         ("PGAMPLEYS llegó de visita ese verano.", "calle", [("pgam", "caminar")], "wide", "", ""),
         ("BETO EL CARTERO repartía un paquete.", "calle", [("pgam", "idle"), ("beto", "caminar")], "wide", "", ""),
         ("PANCHO EL PANADERO horneaba sin decir nada.", "plaza", [("pgam", "idle"), ("pancho", "idle")], "orbit_l", "", ""),
         ("TITO, el niño del silbato, no jugaba.", "plaza", [("pgam", "idle"), ("tito", "idle")], "tilt", "", ""),
         ("A las ocho, tocaron a la puerta.", "casa", [("pgam", "asustado")], "crash_zoom", "¡TOC!", ""),
         ("Era DOÑA ROSITA con su farol.", "casa", [("pgam", "temblar"), ("rosita", "idle")], "punch_in", "", ""),
         ("Te traje una vela, niño.", "casa", [("pgam", "idle"), ("rosita", "hablar")], "orbit_r", "", "", [("rosita", "Te traje una vela, niño."), ("pgam", "¿Para mí?")]),
         ("Para que no tengas miedo.", "casa", [("pgam", "idle"), ("rosita", "hablar")], "punch_in", "", "", [("rosita", "Para que no tengas miedo."), ("pgam", "Gracias, señora Rosita.")]),
         ("PGAMPLEYS recordó la regla.", "casa", [("pgam", "hablar")], "tilt", "", ""),
         ("Pero DOÑA ROSITA parecía buena.", "casa", [("pgam", "idle"), ("rosita", "idle")], "wide", "", ""),
         ("La voy a cuidar mucho.", "casa", [("pgam", "hablar"), ("rosita", "idle")], "punch_in", "", "", [("pgam", "La voy a cuidar mucho."), ("rosita", "Más te vale.")]),
         ("La vela se encendió sola.", "casa", [("pgam", "asustado")], "crash_zoom", "¡FLASH!", ""),
         ("DOÑA ROSITA sonrió demasiado.", "noche", [("pgam", "temblar"), ("rosita", "hablar")], "shake", "", ""),
         ("Y su farol se apagó.", "noche", [("pgam", "asustado"), ("rosita", "idle")], "punch_in", "", ""),
         ("MACRA, creo que metí la pata.", "casa", [("pgam", "hablar")], "whip_left", "", ""),
         ("MACRA GAMER salió con su libreta.", "casa", [("macra", "entrar")], "wide", "", ""),
         ("¿Y por qué la prendiste?", "casa", [("pgam", "idle"), ("macra", "hablar")], "punch_in", "", "", [("macra", "¿Y por qué la prendiste?"), ("pgam", "No sabía qué era.")]),
         ("Dije que nunca la prendieras.", "casa", [("pgam", "idle"), ("macra", "senalar")], "orbit_l", "", ""),
         ("MACRA olió la vela.", "casa", [("macra", "agacharse")], "punch_in", "", ""),
         ("Huele a cera... y a pólvora.", "casa", [("pgam", "idle"), ("macra", "hablar")], "tilt", "", "", [("macra", "Huele a cera... y a pólvora."), ("pgam", "¿Qué es?")]),
         ("Esto no es una vela.", "casa", [("pgam", "asustado"), ("macra", "hablar")], "crash_zoom", "", "", [("macra", "Esto no es una vela."), ("pgam", "¿Entonces qué es?")]),
         ("Es la mecha de su farol.", "noche", [("pgam", "temblar"), ("macra", "hablar")], "punch_in", "", ""),
         ("DOÑA ROSITA quería su fuego de vuelta.", "noche", [("pgam", "asustado"), ("rosita", "temblar")], "shake", "", ""),
         ("PGAMPLEYS sopló la vela.", "casa", [("pgam", "hablar")], "punch_in", "", ""),
         ("DOÑA ROSITA quedó congelada.", "noche", [("pgam", "idle"), ("rosita", "idle")], "wide", "¡ZAS!", ""),
         ("Y el pueblo volvió a tener luz.", "plaza", [("pgam", "celebrar"), ("macra", "celebrar")], "zoom_out", "¡WOO!", ""),
         ("TITO y PANCHO salieron a celebrar.", "plaza", [("tito", "celebrar"), ("pancho", "celebrar")], "wide", "¡WOO!", ""),
         ("En este pueblo, si te dan una vela...", "plaza", [("pgam", "hablar")], "punch_in", "", ""),
         ("...sopla. Y luego agradece.", "plaza", [("pgam", "celebrar"), ("macra", "celebrar")], "crash_zoom", "¡PLOP!", ""),
     ]},
    {"titulo": "EL SILBATO DE TITO", "regla": "En este pueblo, si oyes un silbato de noche, no voltees.",
     "escenas": [
         ("En este pueblo hay otra regla.", "plaza", [("pgam", "senalar")], "crash_zoom", "", ""),
         ("Si oyes un silbato de noche...", "noche", [("pgam", "hablar")], "punch_in", "", ""),
         ("...no voltees. Nunca.", "noche", [("pgam", "temblar")], "shake", "", ""),
         ("PGAMPLEYS y MACRA GAMER llegaron al pueblo.", "calle", [("pgam", "caminar"), ("macra", "caminar")], "wide", "", ""),
         ("El puesto de tamales de DOÑA ROSITA estaba solo.", "plaza", [("pgam", "idle"), ("rosita", "idle")], "orbit_l", "", ""),
         ("¿Y el que silba tan bonito?", "plaza", [("pgam", "hablar"), ("macra", "idle")], "punch_in", "", ""),
         ("BETO EL CARTERO pasó en su bici.", "calle", [("pgam", "idle"), ("beto", "caminar")], "wide", "", ""),
         ("Niño, no voltees.", "calle", [("pgam", "idle"), ("beto", "hablar")], "punch_in", "", ""),
         ("PANCHO cerró su panadería temprano.", "plaza", [("pgam", "idle"), ("pancho", "idle")], "tilt", "", ""),
         ("MACRA miró hacia el kiosko.", "plaza", [("pgam", "idle"), ("macra", "senalar")], "whip_right", "", ""),
         ("Sobre el kiosko estaba TITO.", "noche", [("pgam", "asustado"), ("tito", "idle")], "crash_zoom", "¡FIUU!", ""),
         ("Tenía los ojos tapados con un trapo.", "noche", [("pgam", "temblar"), ("tito", "idle")], "punch_in", "", ""),
         ("Y el silbato no estaba en su boca.", "noche", [("pgam", "asustado"), ("tito", "idle")], "tilt", "", ""),
         ("Estaba en el suelo.", "noche", [("pgam", "idle"), ("macra", "agacharse")], "punch_in", "", ""),
         ("TITO extendió la mano.", "noche", [("pgam", "asustado"), ("tito", "senalar")], "orbit_r", "", ""),
         ("PGAMPLEYS sintió que lo llamaba.", "noche", [("pgam", "flotar"), ("macra", "asustado")], "shake", "", ""),
         ("Casi volteó.", "noche", [("pgam", "flotar"), ("macra", "hablar")], "punch_in", "", ""),
         ("MACRA le tapó los oídos.", "noche", [("pgam", "idle"), ("macra", "entrar")], "crash_zoom", "", ""),
         ("No lo escuches.", "noche", [("pgam", "idle"), ("macra", "hablar")], "punch_in", "", ""),
         ("TITO bajó del kiosko.", "noche", [("pgam", "temblar"), ("tito", "caminar")], "wide", "", ""),
         ("Caminó de espaldas hacia ellos.", "noche", [("pgam", "temblar"), ("tito", "caminar")], "shake", "", ""),
         ("El silbato seguía sonando.", "noche", [("pgam", "asustado"), ("macra", "asustado")], "tilt", "¡FIUU!", ""),
         ("MACRA recordó algo importante.", "noche", [("pgam", "idle"), ("macra", "hablar")], "punch_in", "", ""),
         ("La regla no dice que no corras.", "noche", [("pgam", "idle"), ("macra", "senalar")], "crash_zoom", "", ""),
         ("¡Corre, PGAM!", "noche", [("pgam", "huir")], "whip_right", "¡ZAS!", ""),
         ("Corrieron hasta la panadería de PANCHO.", "calle", [("pgam", "huir"), ("pancho", "idle")], "wide", "", ""),
         ("El silbato se escuchó más cerca.", "plaza", [("pgam", "asustado"), ("macra", "temblar")], "shake", "", ""),
         ("Pero nadie volteó.", "plaza", [("pgam", "idle"), ("macra", "idle")], "punch_in", "", ""),
         ("El silbido se fue apagando.", "plaza", [("pgam", "idle"), ("macra", "idle")], "zoom_out", "", ""),
         ("Y el kiosko amaneció vacío.", "plaza", [("pgam", "idle"), ("macra", "idle")], "wide", "", ""),
         ("BETO encontró el silbato de TITO.", "calle", [("pgam", "idle"), ("beto", "senalar")], "punch_in", "", ""),
         ("En este pueblo, si oyes un silbato...", "plaza", [("pgam", "hablar"), ("macra", "idle")], "punch_in", "", ""),
         ("...corre. Y no voltees.", "plaza", [("pgam", "celebrar"), ("macra", "celebrar")], "crash_zoom", "¡PLOP!", ""),
     ]},
]

_BIBLIOTECA["minecraft_pueblo"] = [
    {"titulo": "EL BLOQUE QUE ZUMBABA", "regla": "En este mundo, si un bloque zumba, no lo piques de noche.",
     "escenas": [
         ("En este mundo hay una regla.", "plaza", [("pgam", "senalar")], "crash_zoom", "", ""),
         ("Si un bloque zumba...", "plaza", [("pgam", "hablar")], "punch_in", "", ""),
         ("...no lo piques de noche.", "noche", [("pgam", "temblar")], "shake", "¡BZZT!", ""),
         ("PGAMPLEYS y MACRA GAMER armaron su casa.", "plaza", [("pgam", "caminar"), ("macra", "caminar")], "wide", "", ""),
         ("BRUNO EL ALDEANO los saludó al pasar.", "granja", [("pgam", "idle"), ("bruno", "hablar")], "orbit_l", "", ""),
         ("DOÑA HERRERA les regaló pan.", "granja", [("pgam", "idle"), ("herrera", "hablar")], "punch_in", "", ""),
         ("TUK EL GÓLEM cuidaba la aldea.", "plaza", [("pgam", "idle"), ("tuk", "idle")], "tilt", "", ""),
         ("Hasta que PGAMPLEYS oyó un zumbido.", "granja", [("pgam", "asustado"), ("macra", "idle")], "punch_in", "¡BZZT!", ""),
         ("Venía de la pared de la casa.", "granja", [("pgam", "senalar"), ("macra", "idle")], "whip_left", "", ""),
         ("MACRA, ¿tú pusiste un bloque que vibra?", "granja", [("pgam", "hablar"), ("macra", "idle")], "punch_in", "", ""),
         ("MACRA se acercó a escuchar.", "granja", [("pgam", "idle"), ("macra", "agacharse")], "orbit_r", "", ""),
         ("Suena como un enjambre.", "granja", [("pgam", "idle"), ("macra", "hablar")], "punch_in", "", ""),
         ("Solo hay un bloque raro.", "granja", [("pgam", "senalar"), ("macra", "idle")], "tilt", "", ""),
         ("Parecía carbón, pero brillaba.", "noche", [("pgam", "idle"), ("macra", "idle")], "punch_in", "", ""),
         ("Y la regla decía que no lo picaras.", "noche", [("pgam", "hablar"), ("macra", "idle")], "wide", "", ""),
         ("PGAMPLEYS ya tenía el pico listo.", "noche", [("pgam", "saltar"), ("macra", "asustado")], "crash_zoom", "¡CLINK!", ""),
         ("Solo un golpecito.", "noche", [("pgam", "hablar"), ("macra", "idle")], "punch_in", "", ""),
         ("El bloque se partió... y el zumbido creció.", "noche", [("pgam", "asustado"), ("macra", "asustado")], "shake", "¡BUM!", ""),
         ("Del hueco salieron chispas moradas.", "noche", [("pgam", "temblar"), ("macra", "temblar")], "punch_in", "", ""),
         ("Y salió BRUNO EL ALDEANO.", "noche", [("pgam", "asustado"), ("bruno", "idle")], "crash_zoom", "¡AH!", ""),
         ("¿¡BRUNO estaba dentro de la pared!?", "noche", [("pgam", "hablar"), ("bruno", "idle")], "punch_in", "", ""),
         ("BRUNO solo movió la cabeza.", "noche", [("pgam", "idle"), ("bruno", "idle")], "orbit_l", "", ""),
         ("Y señaló el techo.", "noche", [("pgam", "temblar"), ("bruno", "senalar")], "whip_right", "", ""),
         ("Arriba había cien bloques zumbando.", "noche", [("pgam", "asustado"), ("macra", "temblar")], "zoom_out", "¡BZZT!", ""),
         ("MACRA entendió todo.", "noche", [("pgam", "idle"), ("macra", "hablar")], "punch_in", "", ""),
         ("BRUNO estaba atrapado.", "noche", [("pgam", "idle"), ("bruno", "idle")], "tilt", "", ""),
         ("Y el zumbido era su señal de auxilio.", "noche", [("pgam", "idle"), ("macra", "hablar")], "punch_in", "", ""),
         ("¡Pues ayúdalo, hombre!", "noche", [("pgam", "celebrar"), ("macra", "hablar")], "crash_zoom", "¡WOO!", ""),
         ("Entre los dos abrieron el techo.", "noche", [("pgam", "saltar"), ("macra", "saltar")], "wide", "¡PLOP!", ""),
         ("TUK EL GÓLEM apartó los escombros.", "noche", [("pgam", "idle"), ("tuk", "idle")], "wide", "", ""),
         ("Y la aldea volvió a dormir tranquila.", "granja", [("pgam", "celebrar"), ("macra", "celebrar")], "zoom_out", "", ""),
         ("En este mundo, si un bloque zumba...", "granja", [("pgam", "hablar"), ("macra", "idle")], "punch_in", "", ""),
         ("...no lo piques. Pregúntale qué quiere.", "granja", [("pgam", "celebrar"), ("macra", "celebrar")], "crash_zoom", "¡BOING!", ""),
     ]},
    {"titulo": "EL ALDEANO DE LA PUERTA", "regla": "En este pueblo de bloques, si tocan tu puerta tres veces, no abras.",
     "escenas": [
         ("En este pueblo hay una regla.", "plaza", [("pgam", "senalar")], "crash_zoom", "", ""),
         ("Si tocan tu puerta tres veces...", "casa", [("pgam", "hablar")], "punch_in", "", ""),
         ("...no abras. Nunca.", "noche", [("pgam", "temblar")], "shake", "¡TOC!", ""),
         ("PGAMPLEYS y MACRA GAMER se mudaron.", "calle", [("pgam", "caminar"), ("macra", "caminar")], "wide", "", ""),
         ("DOÑA HERRERA les llevó pan de bienvenida.", "plaza", [("pgam", "idle"), ("herrera", "hablar")], "orbit_l", "", ""),
         ("BRUNO EL ALDEANO los miraba raro.", "plaza", [("pgam", "idle"), ("bruno", "idle")], "tilt", "", ""),
         ("TUK EL GÓLEM solo decía: hm.", "plaza", [("pgam", "idle"), ("tuk", "idle")], "punch_in", "", ""),
         ("Pero nadie les contó la regla.", "granja", [("pgam", "hablar"), ("macra", "idle")], "punch_in", "", ""),
         ("A medianoche tocaron la puerta.", "casa", [("pgam", "asustado")], "crash_zoom", "¡TOC!", ""),
         ("Una vez.", "casa", [("pgam", "temblar")], "punch_in", "", ""),
         ("Dos veces.", "casa", [("pgam", "temblar")], "shake", "¡TOC!", ""),
         ("PGAMPLEYS ya iba a abrir.", "casa", [("pgam", "caminar")], "punch_in", "", ""),
         ("MACRA lo detuvo en seco.", "casa", [("pgam", "idle"), ("macra", "entrar")], "whip_left", "", ""),
         ("¡No abras! Falta la tercera.", "casa", [("pgam", "idle"), ("macra", "hablar")], "crash_zoom", "", ""),
         ("Afuera alguien respiró fuerte.", "noche", [("pgam", "asustado"), ("macra", "temblar")], "tilt", "", ""),
         ("Y la puerta se abrió sola.", "casa", [("pgam", "asustado"), ("macra", "asustado")], "crash_zoom", "¡PLOP!", ""),
         ("En el marco estaba BRUNO EL ALDEANO.", "casa", [("pgam", "temblar"), ("bruno", "idle")], "punch_in", "", ""),
         ("Tenía los ojos blancos y no parpadeaba.", "casa", [("pgam", "asustado"), ("bruno", "idle")], "shake", "", ""),
         ("Traía una esmeralda en la mano.", "casa", [("pgam", "idle"), ("bruno", "idle")], "punch_in", "", ""),
         ("Y le habló a PGAMPLEYS.", "casa", [("pgam", "idle"), ("bruno", "hablar")], "orbit_l", "", ""),
         ("Tercera vez. Ya entré.", "casa", [("pgam", "asustado"), ("bruno", "hablar")], "crash_zoom", "¡AH!", ""),
         ("MACRA agarró su pico de diamante.", "casa", [("pgam", "idle"), ("macra", "senalar")], "punch_in", "", ""),
         ("Pero BRUNO solo quería comerciar.", "casa", [("pgam", "idle"), ("bruno", "idle")], "tilt", "", ""),
         ("BRUNO ofrecía la esmeralda por un pan.", "casa", [("pgam", "idle"), ("bruno", "hablar")], "punch_in", "", "", [("bruno", "Una esmeralda por un pan."), ("pgam", "¿Solo por un pan?")]),
         ("DOÑA HERRERA le dio el pan más fresco.", "granja", [("bruno", "idle"), ("herrera", "hablar")], "wide", "", ""),
         ("El problema era su forma de tocar.", "noche", [("pgam", "hablar"), ("macra", "idle")], "punch_in", "", ""),
         ("¡Tres veces y a medianoche!", "casa", [("pgam", "celebrar"), ("macra", "hablar")], "crash_zoom", "¡ZAS!", "", [("pgam", "¡Tres veces y a medianoche!"), ("macra", "¡Toca más temprano, hombre!")]),
         ("Desde entonces dejan un pan en la ventana.", "granja", [("pgam", "idle"), ("macra", "idle")], "wide", "", ""),
         ("Y TUK EL GÓLEM vigila la puerta.", "plaza", [("pgam", "idle"), ("tuk", "idle")], "punch_in", "", ""),
         ("En este pueblo, si tocan tres veces...", "plaza", [("pgam", "hablar"), ("macra", "idle")], "punch_in", "", ""),
         ("...no abras. Desliza el pan por debajo.", "plaza", [("pgam", "celebrar"), ("macra", "celebrar")], "crash_zoom", "¡PLOP!", ""),
     ]},
]

_BIBLIOTECA["roblox_crush"] = [
    {"titulo": "MI CRUSH ME PIDIÓ SU LIBRETA", "regla": "Si tu crush te pide su libreta, ábrela antes de devolverla.",
     "escenas": [
         ("Mi crush me pidió su libreta prestada.", "salon", [("pgam", "hablar"), ("crush", "idle")], "crash_zoom", "", ""),
         ("Bueno, yo se la pedí a ella.", "salon", [("pgam", "hablar"), ("crush", "idle")], "punch_in", "", ""),
         ("Y me dijo: cuídala mucho.", "salon", [("pgam", "idle"), ("crush", "hablar")], "punch_in", "", "", [("pgam", "Y me dijo:"), ("crush", "Cuídala mucho, ¿sí?")]),
         ("PROFE RAMÍREZ dictaba clase de historia.", "salon", [("pgam", "idle"), ("profe", "hablar")], "wide", "", ""),
         ("VALERIA, la amiga de mi crush, me dijo:", "salon", [("pgam", "idle"), ("valeria", "hablar")], "punch_in", "", ""),
         ("Cuídala, es la favorita de Luna.", "salon", [("pgam", "idle"), ("valeria", "hablar")], "tilt", "", ""),
         ("PGAMPLEYS llegó a su casa feliz.", "calle", [("pgam", "caminar")], "wide", "", ""),
         ("Esa noche la abrió para estudiar.", "casa", [("pgam", "idle")], "punch_in", "", ""),
         ("Y encontró una página doblada.", "casa", [("pgam", "asustado")], "crash_zoom", "¡ZAS!", ""),
         ("Decía: PGAM, no mires atrás.", "casa", [("pgam", "temblar")], "tilt", "", ""),
         ("¿Ella sabía que yo iba a leer?", "casa", [("pgam", "hablar")], "punch_in", "", ""),
         ("Al día siguiente se la devolvió.", "patio", [("pgam", "idle"), ("crush", "idle")], "wide", "", ""),
         ("Ella lo esperaba en el patio.", "patio", [("pgam", "idle"), ("crush", "hablar")], "punch_in", "", ""),
         ("¿La abriste?", "patio", [("pgam", "idle"), ("crush", "hablar")], "punch_in", "", "", [("crush", "¿La abriste?"), ("pgam", "Solo una página...")]),
         ("PGAMPLEYS se puso rojo.", "patio", [("pgam", "temblar"), ("crush", "idle")], "punch_in", "", ""),
         ("Ella se rió y le dio otra hoja.", "patio", [("pgam", "idle"), ("crush", "hablar")], "orbit_l", "", ""),
         ("Era una lista de cosas para hacer.", "salon", [("pgam", "idle"), ("crush", "idle")], "punch_in", "", ""),
         ("Número uno: caminar juntos a clase.", "salon", [("pgam", "hablar"), ("crush", "idle")], "tilt", "", ""),
         ("MACRA lo vio todo desde lejos.", "patio", [("pgam", "idle"), ("macra", "hablar")], "whip_right", "", ""),
         ("Bro, te está dando señales.", "patio", [("pgam", "idle"), ("macra", "hablar")], "crash_zoom", "", "", [("macra", "Bro, te está dando señales."), ("pgam", "¿Tú crees?")]),
         ("Pero había algo raro en la lista.", "salon", [("pgam", "idle"), ("macra", "idle")], "punch_in", "", ""),
         ("Número diez: no lo mires a los ojos.", "noche", [("pgam", "temblar"), ("macra", "asustado")], "shake", "¡BZZT!", ""),
         ("¿A quién no debía mirar?", "noche", [("pgam", "hablar"), ("macra", "idle")], "punch_in", "", ""),
         ("Al día siguiente, MATEO llegó al patio.", "patio", [("pgam", "asustado"), ("mateo", "idle")], "crash_zoom", "¡AH!", ""),
         ("El chico raro le hablaba a mi crush.", "patio", [("crush", "idle"), ("mateo", "hablar")], "punch_in", "", ""),
         ("Y PGAMPLEYS recordó el número diez.", "patio", [("pgam", "idle"), ("mateo", "idle")], "tilt", "", ""),
         ("Se paró en medio de los dos.", "patio", [("pgam", "entrar"), ("mateo", "idle")], "crash_zoom", "", ""),
         ("Oye, MATEO, ella está conmigo.", "patio", [("pgam", "hablar"), ("mateo", "idle")], "punch_in", "", "", [("pgam", "Oye, MATEO, ella está conmigo."), ("mateo", "Tranquilo, solo traje su mochila.")]),
         ("MATEO se quitó los lentes de sol.", "patio", [("pgam", "idle"), ("mateo", "hablar")], "orbit_r", "", ""),
         ("Era el primo de mi crush.", "patio", [("pgam", "asustado"), ("mateo", "idle")], "punch_in", "¡ZAS!", ""),
         ("Solo venía a dejarle su mochila.", "patio", [("pgam", "idle"), ("mateo", "hablar")], "tilt", "", ""),
         ("Su crush sonrió y le apretó la mano.", "patio", [("pgam", "celebrar"), ("crush", "celebrar")], "zoom_out", "¡WOO!", ""),
         ("La lista era para espantar a MATEO.", "salon", [("pgam", "idle"), ("crush", "hablar")], "punch_in", "", ""),
         ("Era su forma de decir: te elijo a ti.", "salon", [("pgam", "celebrar"), ("crush", "celebrar")], "crash_zoom", "¡PLOP!", ""),
         ("Si tu crush te pide su libreta...", "escuela", [("pgam", "hablar"), ("crush", "idle")], "punch_in", "", ""),
         ("...ábrela. Y luego camina con ella a clase.", "escuela", [("pgam", "celebrar"), ("crush", "celebrar")], "zoom_out", "¡WOO!", ""),
     ]},
    {"titulo": "MI CRUSH ME CONFUNDIÓ CON MATEO", "regla": "Si tu crush te confunde con otro, ve de todos modos: igual y el otro eres tú.",
     "escenas": [
         ("Mi crush me mandó un mensaje.", "noche", [("pgam", "hablar")], "crash_zoom", "", ""),
         ("Decía: ¿vienes conmigo a la fiesta?", "noche", [("pgam", "idle"), ("crush", "idle")], "punch_in", "", ""),
         ("PGAMPLEYS contestó que sí en un segundo.", "casa", [("pgam", "celebrar")], "punch_in", "", ""),
         ("Pero el mensaje era para otro.", "casa", [("pgam", "asustado")], "shake", "¡BZZT!", ""),
         ("PGAM, ¿tú eres Mateo?", "calle", [("pgam", "idle"), ("crush", "hablar")], "punch_in", "", ""),
         ("No. Soy PGAMPLEYS.", "calle", [("pgam", "hablar"), ("crush", "idle")], "punch_in", "", ""),
         ("Ella se tapó la cara.", "calle", [("pgam", "idle"), ("crush", "temblar")], "orbit_l", "", ""),
         ("Olvídalo, qué pena.", "calle", [("pgam", "idle"), ("crush", "hablar")], "punch_in", "", ""),
         ("Pero PGAMPLEYS ya se había emocionado.", "calle", [("pgam", "idle")], "tilt", "", ""),
         ("MATEO, el chico de los lentes, pasó por ahí.", "calle", [("pgam", "idle"), ("mateo", "caminar")], "wide", "", ""),
         ("VALERIA, su amiga, se rió de los dos.", "calle", [("pgam", "idle"), ("valeria", "idle")], "punch_in", "", ""),
         ("PROFE RAMÍREZ les recordó la tarea.", "escuela", [("pgam", "idle"), ("profe", "hablar")], "wide", "", ""),
         ("Así que fue a la fiesta de todos modos.", "patio", [("pgam", "caminar"), ("macra", "caminar")], "wide", "", ""),
         ("MACRA lo acompañó por si acaso.", "patio", [("pgam", "idle"), ("macra", "hablar")], "punch_in", "", ""),
         ("Su crush estaba sola junto a la puerta.", "patio", [("pgam", "idle"), ("crush", "idle")], "orbit_r", "", ""),
         ("¿Vienes a buscarme?", "patio", [("pgam", "idle"), ("crush", "hablar")], "punch_in", "", ""),
         ("Dijiste que sí, ¿no?", "patio", [("pgam", "idle"), ("crush", "hablar")], "punch_in", "", ""),
         ("Yo no dije nada.", "patio", [("pgam", "hablar"), ("crush", "idle")], "punch_in", "", ""),
         ("Solo mandé el mensaje.", "patio", [("pgam", "hablar"), ("crush", "idle")], "punch_in", "", ""),
         ("Ella sacó su celular y le mostró la pantalla.", "patio", [("pgam", "idle"), ("crush", "senalar")], "crash_zoom", "", ""),
         ("El mensaje decía: ¿vienes conmigo, PGAM?", "patio", [("pgam", "asustado"), ("crush", "idle")], "punch_in", "¡ZAS!", ""),
         ("Entonces Mateo era ella.", "patio", [("pgam", "asustado"), ("crush", "idle")], "tilt", "", ""),
         ("Su celular había cambiado el nombre.", "patio", [("pgam", "idle"), ("crush", "hablar")], "punch_in", "", ""),
         ("PGAMPLEYS se quedó sin palabras.", "patio", [("pgam", "temblar"), ("crush", "idle")], "punch_in", "", ""),
         ("Ella le tomó la mano.", "patio", [("pgam", "idle"), ("crush", "hablar")], "orbit_l", "", ""),
         ("¿Entonces sí estabas hablando conmigo?", "patio", [("pgam", "hablar"), ("crush", "idle")], "punch_in", "", ""),
         ("Siempre fui yo, tonto.", "patio", [("pgam", "idle"), ("crush", "hablar")], "punch_in", "", ""),
         ("MACRA celebró desde la puerta.", "patio", [("macra", "celebrar")], "zoom_out", "¡WOO!", ""),
         ("MATEO y VALERIA también celebraron.", "patio", [("mateo", "celebrar"), ("valeria", "celebrar")], "wide", "¡WOO!", ""),
         ("Si tu crush te confunde con otro...", "escuela", [("pgam", "hablar"), ("crush", "idle")], "punch_in", "", ""),
         ("...ve de todos modos. Igual y el otro eres tú.", "escuela", [("pgam", "celebrar"), ("crush", "celebrar")], "crash_zoom", "¡PLOP!", ""),
     ]},
]


# ==============================================================================
# GUION: IA (Gemini que ya usa MACRA) + VALIDACION + RESPALDO BIBLIOTECA
# ==============================================================================

def _cfg_ia(config_ia=None):
    cfg = {"ai_provider": "gemini", "ai_api_key": "", "ai_model": "gemini-3.6-flash"}
    try:
        raw = json.loads((BASE / "config.json").read_text(encoding="utf-8"))
        cfg["ai_provider"] = raw.get("ai_provider", "gemini")
        cfg["ai_api_key"] = raw.get("ai_api_key", "")
        cfg["ai_model"] = raw.get("ai_model", "gemini-3.6-flash")
    except Exception:
        pass
    if isinstance(config_ia, dict):
        for k, v in config_ia.items():
            if v:
                cfg[k] = v
    return cfg


def _extraer_json(txt):
    if not txt:
        return None
    t = str(txt).strip()
    t = re.sub(r"^```(?:json)?", "", t, flags=re.I).strip()
    t = re.sub(r"```$", "", t).strip()
    i, j = t.find("{"), t.rfind("}")
    if i < 0 or j <= i:
        return None
    trozo = t[i:j + 1]
    for intento in (trozo, re.sub(r",\s*([}\]])", r"\1", trozo)):
        try:
            return json.loads(intento)
        except Exception:
            pass
    # Reparacion tolerante: la IA gratis a veces devuelve JSON casi valido (claves con espacio, sin comilla o sin ':')
    try:
        x = _reparar_json(trozo)
        return json.loads(x)
    except Exception:
        pass
    # JSON cortado a mitad (limite de tokens de la IA gratis): rescatar las escenas que si quedaron completas
    try:
        x = _cerrar_json_truncado(trozo)
        if x:
            return json.loads(x)
    except Exception:
        pass
    return None


def _cerrar_json_truncado(trozo):
    """Si el JSON se corto a mitad, conserva las escenas completas de 'escenas' y cierra el objeto. None si no aplica."""
    t = _reparar_json(trozo)
    m = re.search(r'"escenas"\s*:\s*\[', t)
    if not m:
        return None
    i = m.end()
    depth = 0
    en_str = False
    corte = -1
    while i < len(t):
        c = t[i]
        if en_str:
            if c == "\\":
                i += 2
                continue
            if c == '"':
                en_str = False
        else:
            if c == '"':
                en_str = True
            elif c in "{[":
                depth += 1
            elif c in "}]":
                depth -= 1
                if depth == 0 and c == "}":
                    corte = i + 1
        i += 1
    if corte < 0:
        return None
    return t[:corte] + "]}"


def _reparar_json(s):
    x = str(s or "").replace("\u00a0", " ").replace("\ufeff", "")
    x = re.sub(r"[\u201c\u201d]", '"', x)
    # claves con espacios alrededor: " texto": -> "texto":
    x = re.sub(r'"\s*([A-Za-zÁÉÍÓÚÜÑáéíóúüñ_]+)\s*":', lambda m: '"' + m.group(1) + '":', x)
    # claves sin comilla de cierre antes de ': " texto:"valor" -> "texto":"valor"
    x = re.sub(r'"\s*([A-Za-zÁÉÍÓÚÜÑáéíóúüñ_]+)\s*:\s*"', lambda m: '"' + m.group(1) + '":"', x)
    # claves sin ':' antes del valor: "lugar "patio", -> "lugar":"patio",
    x = re.sub(r'"\s*([A-Za-zÁÉÍÓÚÜÑáéíóúüñ_]+)\s+"([^"]*)"(\s*[,}\]])',
               lambda m: '"' + m.group(1) + '":"' + m.group(2) + '"' + m.group(3), x)
    # claves sin comillas: {texto:"..." -> {"texto":"..."
    x = re.sub(r'([{,]\s*)([A-Za-zÁÉÍÓÚÜÑáéíóúüñ_]+)\s*:', lambda m: m.group(1) + '"' + m.group(2) + '":', x)
    # comas finales
    x = re.sub(r",\s*([}\]])", r"\1", x)
    return x


_ACCIONES_EXTRA = {"hablar", "hablando", "quieto", "parado", "caminando", "llegar", "apuntar",
                   "susto", "shock", "correr", "volar", "esconderse", "festejar", "pop", "brincar"}


def _accion_ok(a):
    s = str(a or "").strip().lower().replace(" ", "_")
    if s in ("hablar", "hablando"):
        return "hablar"
    n = AN.normalizar_accion(s)
    if s in _ACCIONES_EXTRA or s in AN.ACCIONES:
        if n in ("caminar", "entrar"):
            return "caminar" if s in ("caminar", "caminando") else "entrar"
        return n
    return "idle"


def _camara_ok(c):
    s = str(c or "").strip().lower().replace(" ", "_")
    if not s or s in ("ninguna", "none", "auto"):
        return ""
    n = AN.normalizar_camara(s)
    return n if n in CAMARAS_IA else ""


_ONOS_EXTRA = ["¡TOC!", "¡FLASH!", "¡FIUU!", "¡ZZZ!", "¡CLINK!", "¡BUM!", "¡PLOP!"]
_ONO_CORES = {o.strip("¡!").upper(): o for o in list(ONOS_IA) + _ONOS_EXTRA}


def _ono_ok(o):
    c = str(o or "").strip().strip("¡!").upper()
    if not c or c in ("NO", "NINGUNA", "NONE", "-"):
        return ""
    return _ONO_CORES.get(c, "")


def _texto_ok(t):
    t = re.sub(r"\s+", " ", str(t or "")).strip().strip('"“”«»')
    if not t:
        return ""
    if len(t) > 118:
        t = t[:115].rsplit(" ", 1)[0] + "…"
    if t[-1] not in ".!?…":
        t += "."
    return t


def _titulo_ok(t):
    t = re.sub(r"\s+", " ", str(t or "")).strip().strip('"“”«»').upper()
    t = t[:52].strip()
    return t or "HISTORIA DE MACRA"


_ALIAS_ACTOR = {
    "pgam": ("pgampleys", "yo", "pgam", "protagonista"),
    "macra": ("macra", "macra gamer", "macra_gamer", "mejor amiga", "mejor_amiga"),
    "crush": ("crush", "luna", "mi crush", "mi_crush", "tu crush", "tu_crush", "ella", "enamorada", "enamorado",
              "novia", "amor", "romance", "interes"),
    "rosita": ("rosita", "dona rosita", "doña rosita", "viejita", "la viejita", "abuela", "señora", "senora"),
    "tito": ("tito", "nino", "niño", "el nino", "el niño", "nino del silbato", "niño del silbato"),
    "beto": ("beto", "cartero", "beto el cartero", "el cartero"),
    "pancho": ("pancho", "panadero", "pancho el panadero", "el panadero"),
    "bruno": ("bruno", "aldeano", "bruno el aldeano", "el aldeano"),
    "herrera": ("herrera", "dona herrera", "doña herrera", "la herrera"),
    "tuk": ("tuk", "golem", "gólem", "tuk el golem", "tuk el gólem"),
    "mateo": ("mateo",),
    "valeria": ("valeria",),
    "profe": ("profe", "profe ramirez", "profe ramírez", "ramirez", "ramírez", "maestro", "el profe"),
}


def _norm_actor(q, estilo):
    """Normaliza el nombre de un actor al de nuestro elenco (o '' si no pertenece a ese estilo)."""
    q = re.sub(r"\s+", " ", str(q or "").strip().lower())
    q2 = q.replace(" ", "_")
    if not q:
        return ""
    validos = HP.ELENCO.get(estilo, ["pgam", "macra"])
    for k, als in _ALIAS_ACTOR.items():
        if q in als or q2 in [a.replace(" ", "_") for a in als]:
            return k if k in validos else ""
    for k in validos:
        if q2.startswith(k) or q.startswith(k):
            return k
    return ""


def _perfil_pj(clave):
    """Perfil de voz propio del personaje (pj_<clave>) o '' si no tiene."""
    k = str(clave or "").strip().lower()
    if not k:
        return ""
    try:
        import video_viral_pro as VVP
        if k in getattr(VVP, "VOCES_PERSONAJES", {}):
            return "pj_" + k
    except Exception:
        pass
    return ""


_NOMBRES_DLG = ("narrador", "narracion", "narración", "voz en off", "narrator", "voz")


def _parsear_dialogo_texto(texto, estilo):
    """Detecta lineas tipo 'LUNA: hola | PGAMPLEYS: que tal' o 'NARRADOR: ...' y las devuelve como
    [(clave|None, frase)]. None si el texto no trae ese formato."""
    t = str(texto or "").strip()
    if not t or ":" not in t:
        return None
    partes = [p.strip() for p in re.split(r"\s*(?:\n+|\|+)\s*", t) if p.strip()]
    if not partes:
        return None
    out = []
    for p in partes:
        m = re.match(r"^([A-Za-zÁÉÍÓÚÜÑáéíóúüñ .]{2,26}?)\s*:\s*(.+)$", p)
        if not m:
            return None
        pre = m.group(1).strip().lower()
        tx = _texto_ok(m.group(2))
        if not tx:
            return None
        if pre in _NOMBRES_DLG:
            q = None
        else:
            q = _norm_actor(pre, estilo)
            if not q:
                return None
        out.append((q, tx))
    return out or None


def _norm_dialogo(dlg, estilo, max_lineas=4):
    """Normaliza un dialogo (dict, lista de dicts o pares [quien, texto]) a [(clave|None, frase)].
    None = narrador (voz base); clave = personaje con su propia voz. Devuelve None si queda vacio."""
    out = []
    if isinstance(dlg, dict):
        if any(k in dlg for k in ("quien", "actor", "personaje")) and any(k in dlg for k in ("texto", "frase", "linea", "text")):
            dlg = [dlg]
        else:
            dlg = list(dlg.items())
    if isinstance(dlg, (list, tuple)):
        for it in dlg:
            q, tx = "", ""
            if isinstance(it, dict):
                q = it.get("quien") or it.get("actor") or it.get("personaje") or ""
                tx = it.get("texto") or it.get("frase") or it.get("linea") or it.get("text") or ""
            elif isinstance(it, (list, tuple)) and len(it) >= 2:
                q, tx = it[0], it[1]
            elif isinstance(it, str) and ":" in it:
                q, tx = it.split(":", 1)
            else:
                continue
            qs = str(q or "").strip().lower()
            if qs in ("", "narrador", "narracion", "narración", "voz en off", "narrator"):
                k = None
            else:
                k = _norm_actor(qs, estilo)
                if not k:
                    k = None
            tx = _texto_ok(tx)
            if not tx:
                continue
            out.append((k, tx))
            if len(out) >= max_lineas:
                break
    return out or None


def _validar_guion(datos, estilo, n_max=40, min_escenas=4):
    """Convierte la respuesta de la IA al formato interno de escenas. Devuelve None si no sirve.
    Cada escena: (texto, lugar, actores, camara, ono, "", dialogo|None)."""
    if not isinstance(datos, dict):
        return None
    esc_in = datos.get("escenas") or datos.get("escena") or datos.get("scenes")
    if not isinstance(esc_in, list):
        return None
    out = []
    for e in esc_in:
        if len(out) >= n_max:
            break
        dlg = None
        if isinstance(e, dict):
            texto = _texto_ok(e.get("texto") or e.get("frase") or e.get("voz") or e.get("text") or "")
            lugar = A.lugar_valido(estilo, e.get("lugar") or e.get("escenario") or e.get("lugar_nombre") or "")
            act = e.get("actores")
            if act is None:
                act = [{"quien": e.get("quien") or e.get("actor") or "pgam",
                        "accion": e.get("accion") or e.get("action") or "hablar"}]
            cam = e.get("camara") or e.get("camera") or ""
            ono = e.get("ono") or e.get("onomatopeya") or ""
            dlg_crudo = e.get("dialogo") or e.get("dialog") or e.get("lineas") or e.get("replica")
            if dlg_crudo:
                dlg = _norm_dialogo(dlg_crudo, estilo)
            elif texto:
                dlg = _parsear_dialogo_texto(texto, estilo)
        elif isinstance(e, (list, tuple)) and len(e) >= 3:
            texto = _texto_ok(e[0])
            lugar = A.lugar_valido(estilo, e[1])
            act = e[2]
            cam = e[3] if len(e) > 3 else ""
            ono = e[4] if len(e) > 4 else ""
            if len(e) > 6:
                dlg = _norm_dialogo(e[6], estilo)
            if dlg is None and texto:
                dlg = _parsear_dialogo_texto(texto, estilo)
        else:
            continue
        if not texto and not dlg:
            continue
        if not texto and dlg:
            texto = dlg[0][1]
        if isinstance(act, str) and not dlg:
            act = [{"quien": p, "accion": "idle"} for p in re.split(r"[,\s]+", act) if p]
        if isinstance(act, dict):
            act = [act]
        actores = []
        vistos = set()
        if isinstance(act, (list, tuple)):
            for a in act:
                if isinstance(a, dict):
                    q = str(a.get("quien") or a.get("actor") or a.get("personaje") or "").strip().lower()
                    ac = _accion_ok(a.get("accion") or a.get("action") or "idle")
                elif isinstance(a, (list, tuple)) and len(a) >= 2:
                    q = str(a[0]).strip().lower()
                    ac = _accion_ok(a[1])
                else:
                    q = str(a).strip().lower()
                    ac = "idle"
                q = _norm_actor(q, estilo)
                if not q:
                    continue
                if q in vistos:
                    continue
                vistos.add(q)
                actores.append((q, ac))
                if len(actores) >= 2:
                    break
        if dlg:
            # los que hablan deben estar en escena y con la boca animada (si cabe, max 2)
            hablantes = []
            for q, _tx in dlg:
                if q and q not in hablantes:
                    hablantes.append(q)
            for q in hablantes:
                if q in vistos:
                    actores = [(qa, ("hablar" if qa == q else aca)) for qa, aca in actores]
                    continue
                if len(actores) < 2:
                    actores.append((q, "hablar"))
                    vistos.add(q)
                else:
                    for j, (qa, aca) in enumerate(actores):
                        if qa not in hablantes and not str(aca).startswith("hablar"):
                            actores[j] = (q, "hablar")
                            vistos.add(q)
                            break
        if not actores:
            actores = [("pgam", "hablar")]
        if not dlg and all(ac not in ("hablar",) for _, ac in actores) and len(out) > 0:
            # la mayoria de escenas deben tener a alguien hablando
            actores[0] = (actores[0][0], "hablar") if actores[0][1] in ("idle",) else actores[0]
        out.append((texto, lugar, actores, _camara_ok(cam), _ono_ok(ono), "", dlg))
    if len(out) < max(1, int(min_escenas)):
        return None
    return {"titulo": _titulo_ok(datos.get("titulo") or datos.get("title")),
            "regla": str(datos.get("regla") or "").strip()[:160], "escenas": out}


def _recortar_escenas(esc, n):
    esc = list(esc)
    if n <= 0 or len(esc) <= n:
        return esc
    if n <= 6:
        return esc[:max(1, n - 1)] + [esc[-1]]
    ini, fin = esc[:3], esc[-3:]
    mid = esc[3:-3]
    k = max(1, n - 6)
    if k >= len(mid):
        return esc[:n]
    picks = []
    for i in range(k):
        j = int(round(i * (len(mid) - 1) / float(max(1, k - 1))))
        if j not in picks:
            picks.append(j)
    return ini + [mid[j] for j in picks] + fin


def _historia_biblioteca(estilo, tema, duracion):
    lista = _BIBLIOTECA.get(estilo) or _BIBLIOTECA["roblox_pueblo"]
    h = None
    palabras_tema = [w for w in re.findall(r"[a-záéíóúñ]{4,}", (tema or "").lower())]
    if palabras_tema:
        for cand in lista:
            blob = (cand["titulo"] + " " + cand["regla"]).lower()
            if any(w in blob for w in palabras_tema):
                h = cand
                break
    if h is None:
        rnd = random.Random(f"{(tema or '').strip().lower()}|{estilo}|{datetime.now().strftime('%Y%m%d')}")
        h = lista[rnd.randrange(len(lista))]
    n_obj = max(12, min(36, int(round(float(duracion) / 1.9))))
    esc = _recortar_escenas(h["escenas"], n_obj)
    return {"titulo": h["titulo"], "regla": h["regla"], "escenas": esc, "estilo": estilo, "fuente": "biblioteca"}


def _ia_redes(prompt, cfg):
    """Pide texto al proveedor de config.json (Gemini/Anthropic) usando redes._pedir_texto_ia. "" si falla."""
    try:
        import redes
        t = str(redes._pedir_texto_ia(prompt, cfg) or "").strip()
    except Exception:
        return ""
    if (not t) or t.startswith("Error") or t.startswith("Sin respuesta") or t.startswith("Configura"):
        return ""
    return t


def _ia_pollinations(prompt, timeout=80):
    """Respaldo gratuito sin API key (Pollinations texto, modelo openai). Limite anonimo: ~1 respuesta cada 45 s;
    si el limite esta activo espera lo que pide el servidor (max 55 s) y reintenta una vez."""
    body = json.dumps({"model": "openai", "temperature": 0.85,
                       "messages": [{"role": "user", "content": prompt}]}).encode("utf-8")
    for intento in range(3):
        try:
            req = urllib.request.Request(
                "https://text.pollinations.ai/openai", data=body,
                headers={"Content-Type": "application/json", "User-Agent": "MACRA-GAMER/PC"},
            )
            with urllib.request.urlopen(req, timeout=timeout) as r:
                data = json.loads(r.read().decode("utf-8", "replace"))
            ch = ((data.get("choices") or [{}])[0].get("message") or {}).get("content", "")
            return str(ch or "").strip()
        except urllib.error.HTTPError as e:
            if intento < 2 and e.code in (402, 429, 503):
                espera = 20
                try:
                    m = re.search(r"Retry after (\d+)", e.read().decode("utf-8", "replace"))
                    if m:
                        espera = int(m.group(1)) + 2
                except Exception:
                    pass
                time.sleep(max(2, min(55, espera)))
                continue
            return ""
        except Exception:
            return ""
    return ""


def _prompt_guion(estilo, tema, n_escenas):
    info = ESTILOS_INFO[estilo]
    lugares = ", ".join(info["lugares"])
    acciones = ", ".join(ACCIONES_IA + ["hablar"])
    tema_txt = (tema or "").strip() or "inventa una historia nueva y original para hoy"
    if estilo == "roblox_crush":
        personas = (
            "Elenco disponible (nombre y clave entre parentesis):\n" + HP.elenco_texto(estilo) +
            "\nMaximo 2 actores por escena (casi siempre pgam y crush, o pgam y macra). "
            "En el video deben aparecer TODOS los personajes del elenco al menos una vez (Luna, Mateo, Valeria, "
            "Profe Ramirez y MACRA rotandolos entre escenas; no metas mas de 2 por escena)."
        )
        estructura = (
            "Estructura obligatoria (romance escolar estilo storytime viral, 100% original, sin copiar titulos, guiones ni personajes de otros creadores):\n"
            "1) Escena 1: gancho en primera persona que empiece con 'Mi crush...' o 'Descubri que mi crush...' (ejemplo: 'Mi crush me pidio su libreta prestada.').\n"
            "2) Escenas 2-4: la situacion adorable o rara entre PGAMPLEYS y su crush (un favor, un mensaje, una libreta, una apuesta).\n"
            "3) Escenas 5-9: malentendido, celos, un rival o algo incomodo; tension y momentos de comedia.\n"
            "4) Escenas 10-14: PGAMPLEYS intenta resolverlo con ayuda de MACRA o por su cuenta.\n"
            "5) Giro bonito o gracioso (el crush tambien sentia algo, era una broma, un mensaje secreto, etc.) y final feliz con moraleja romantica que repite la regla con un cambio.\n"
        )
    else:
        personas = ("Elenco disponible (nombre y clave entre parentesis):\n" + HP.elenco_texto(estilo) +
                    "\nMaximo 2 actores por escena; casi siempre habla uno solo. En el video deben aparecer TODOS "
                    "los personajes del elenco al menos una vez (rotalos entre escenas; no metas mas de 2 por escena).")
        gancho = {"roblox_pueblo": "'En este pueblo...'", "minecraft_pueblo": "'En este pueblo...' o 'En este mundo...'",
                  "anime": "'En esta escuela...'", "freefire_isla": "'En esta isla...'"}.get(estilo, "'En este pueblo...'")
        estructura = (
            "Estructura obligatoria:\n"
            "1) Escena 1: gancho irresistible que empieza con " + gancho + " segun el estilo.\n"
            "2) Escenas 2-3: la regla absurda y misteriosa (que pasa si la rompes).\n"
            "3) Escenas 4-8: ejemplo con PGAMPLEYS y MACRA GAMER; algo raro empieza a pasar.\n"
            "4) Escenas siguientes: problema, tension creciente, momento de susto.\n"
            "5) Giro inesperado (explicacion rara o graciosa) y final con moraleja que repite la regla con un cambio.\n"
        )
    return (
        "Eres guionista de Shorts verticales virales en espanol mexicano, estilo '" + info["banner"] + "'.\n"
        "Escribe una historia ORIGINAL de MACRA GAMER (nada de copiar titulos, guiones ni personajes de otros creadores).\n"
        + personas + "\n"
        "Explicacion del estilo: " + info["desc"] + "\n"
        "Lugares permitidos: " + lugares + ".\n\n"
        + estructura + "\n"
        "Nicho del canal: " + str(info.get("nicho") or "") + "\n"
        "Reglas de escritura (para que sea viral y lo vean todos):\n"
        "- Exactamente " + str(n_escenas) + " escenas.\n"
        "- Cada escena se cuenta como en un storytime actuado: los personajes HABLAN entre ellos con dialogo directo (frases cortas, como en una obra de teatro). Usa 'dialogo' con 1 o 2 lineas por escena; cada personaje tiene su PROPIA voz y mueve la boca cuando le toca (varias escenas con 2 lineas de 2 personajes distintos; otras con 1 linea).\n"
        "- Cada linea de dialogo: maximo 8 palabras (50 caracteres), en espanol mexicano, natural, con emocion (susto, risa, sorpresa, ternura). Sin prefijos tipo 'dijo:' ni acotaciones dentro de la linea.\n"
        "- 'texto' es la narracion breve (opcional, maximo 8 palabras); si la escena es puro dialogo deja 'texto' vacio. La historia se entiende con lo que dicen y lo que pasa.\n"
        "- Se breve y directo: el JSON completo debe caber en unos 4000 caracteres (no repitas ideas ni alargues las frases).\n"
        "- Si hablan 2 personajes en la misma escena, pon a los 2 en 'actores' con accion 'hablar' (los 2 se ven en pantalla); si habla 1, pon al otro de oyente con otra accion (idle, asustado, senalar, etc.).\n"
        "- Primeros 2 segundos: gancho imposible o pregunta que obligue a quedarse.\n"
        "- Deja una curiosidad abierta a mitad de la historia y resuelvela con un giro inesperado.\n"
        "- Usa los nombres de los personajes cuando haga falta; todos deben aparecer al menos una vez y hablar al menos una vez.\n"
        "- Nada de groserias, sangre grafica, marcas ajenas ni politica; nada de mencionar a otros creadores ni sus personajes.\n\n"
        "Tema o idea del usuario (si dice algo, respetalo): " + tema_txt + "\n\n"
        "Responde SOLO con JSON valido, sin explicaciones ni markdown, con esta forma:\n"
        '{"titulo":"TITULO CORTO EN MAYUSCULAS","regla":"la regla en una frase","escenas":['
        '{"texto":"narracion breve o vacio","lugar":"uno de los lugares permitidos",'
        '"actores":[{"quien":"pgam","accion":"hablar"},{"quien":"crush","accion":"hablar"}],'
        '"dialogo":[{"quien":"crush","texto":"¿La abriste?"},{"quien":"pgam","texto":"Solo una página..."}],'
        '"camara":"punch_in","ono":""}]}\n'
        "acciones permitidas: " + acciones + "\n"
        "camaras permitidas: " + ", ".join(CAMARAS_IA) + "\n"
        "ono: dejo vacio casi siempre; a veces una de: " + ", ".join(ONOS_IA) + "\n"
    )


def generar_guion_historia(estilo, tema=None, duracion=45, config_ia=None, progreso_fn=None):
    """Genera la historia (dict con titulo, regla, escenas, estilo, fuente) usando IA o biblioteca propia."""
    est = normalizar_estilo(estilo)
    try:
        dur = float(duracion)
    except Exception:
        dur = 45.0
    dur = max(15.0, min(120.0, dur))
    n_obj = max(12, min(36, int(round(dur / 1.9))))
    prompt = _prompt_guion(est, tema, n_obj)
    cfg = _cfg_ia(config_ia)
    # 1) Gemini / proveedor configurado en config.json (el que ya usa MACRA)
    # 2) Respaldo gratuito sin API key (Pollinations, modelo openai)
    # 3) Si ninguno sirve: biblioteca original de MACRA
    intentos = (
        ("Gemini (config.json)", lambda p_: _ia_redes(prompt, cfg), "ia", 1),
        ("IA gratuita de respaldo", lambda p_: _ia_pollinations(p_), "ia_gratis", 2),
    )
    elenco = list(HP.ELENCO.get(est, []))
    mejor = None  # (faltan, guion) por si ninguna IA logra meter a todo el elenco
    for nombre, pedir, fuente, n_try in intentos:
        for k_try in range(n_try):
            try:
                _avisar(progreso_fn, f"🧠 Escribiendo la historia original con {nombre}...")
                # en reintentos se cambia el prompt (nonce) para que Pollinations no devuelva la misma respuesta en cache
                p_uso = prompt if k_try == 0 else (
                    prompt + "\n\n[Variacion creativa #" + str(random.randint(1000, 9999)) +
                    ": escribe una historia NUEVA y responde SOLO con JSON valido]")
                crudo = pedir(p_uso)
                datos = _extraer_json(crudo)
                val = _validar_guion(datos, est, n_max=n_obj + 6)
                if val and len(val["escenas"]) >= max(6, n_obj // 2):
                    if len(val["escenas"]) > n_obj + 1:
                        val["escenas"] = _recortar_escenas(val["escenas"], n_obj)
                    val["estilo"] = est
                    val["fuente"] = fuente
                    vistos = set()
                    for e in val["escenas"]:
                        for a in (e[2] or []):
                            try:
                                vistos.add(a[0])
                            except Exception:
                                pass
                        if len(e) > 6 and e[6]:
                            for q, _tx in e[6]:
                                if q:
                                    vistos.add(q)
                    faltan = [q for q in elenco if q not in vistos]
                    if not faltan:
                        _avisar(progreso_fn, f"✅ Guion IA listo ({nombre}): {val['titulo']} ({len(val['escenas'])} escenas)")
                        return val
                    if mejor is None or len(faltan) < mejor[0]:
                        mejor = (len(faltan), val)
                    _avisar(progreso_fn, f"⚠️ {nombre} dejó fuera a {len(faltan)} personaje(s) del elenco; reintento.")
                    continue
                _avisar(progreso_fn, f"⚠️ {nombre} no devolvió un guion usable.")
            except Exception as e:
                _avisar(progreso_fn, f"⚠️ No se pudo usar {nombre} ({e}).")
    if mejor is not None:
        val = mejor[1]
        _avisar(progreso_fn, f"✅ Guion IA listo: {val['titulo']} ({len(val['escenas'])} escenas; faltó meter a {mejor[0]} personaje(s) del elenco)")
        return val
    _avisar(progreso_fn, "⚠️ Ninguna IA respondió un guion usable; uso la biblioteca original de MACRA.")
    h = _historia_biblioteca(est, tema, dur)
    _avisar(progreso_fn, f"📚 Historia original de MACRA: {h['titulo']} ({len(h['escenas'])} escenas)")
    return h


# ==============================================================================
# VOZ (edge-tts es-MX con tiempos por palabra, respaldo SAPI) Y CACHE
# ==============================================================================

def _asegurar_carpetas():
    for c in (CARPETA_CACHE, CARPETA_VIDEOS, CARPETA_ADMIN, CARPETA_TMP):
        try:
            c.mkdir(parents=True, exist_ok=True)
        except Exception:
            pass


def _duracion_audio(ruta):
    r = str(ruta or "")
    if not r or not os.path.exists(r):
        return 0.0
    try:
        if r.lower().endswith(".wav"):
            with wave.open(r, "rb") as w:
                fr = w.getframerate() or 1
                return float(w.getnframes()) / float(fr)
    except Exception:
        pass
    try:
        from moviepy import AudioFileClip
        ac = AudioFileClip(r)
        d = float(ac.duration or 0.0)
        ac.close()
        return d
    except Exception:
        return 0.0


def _tts_escena(texto, perfil="energia", con_voz=True):
    """Devuelve (ruta_audio|None, [(ini,fin,word)], dur_voz_s)."""
    import video_viral_pro as VVP
    voz_txt = re.sub(r"[«»\"“”]", "", str(texto or ""))
    voz_txt = re.sub(r"\s+", " ", voz_txt).strip() or "Historia."
    if not con_voz:
        dur = max(1.45, min(4.4, len(voz_txt) / 13.5 + 0.50))
        pals = VVP._palabras_por_texto(voz_txt, max(0.5, dur - 0.35))
        return None, [(float(a), float(b), str(c)) for a, b, c in pals], dur
    _asegurar_carpetas()
    dir_tts = CARPETA_CACHE / "tts"
    dir_tts.mkdir(parents=True, exist_ok=True)
    clave = hashlib.md5((str(perfil) + "|" + voz_txt).encode("utf-8")).hexdigest()[:18]
    meta = dir_tts / (clave + ".json")
    if meta.exists():
        try:
            d = json.loads(meta.read_text(encoding="utf-8"))
            r = d.get("ruta")
            if r and os.path.exists(r):
                pals = [(float(p[0]), float(p[1]), str(p[2])) for p in d.get("palabras", []) if len(p) >= 3]
                dur = float(d.get("dur", 0.0) or 0.0)
                if dur <= 0.2:
                    dur = _duracion_audio(r)
                if dur > 0.2 and pals:
                    return r, pals, dur
        except Exception:
            pass
    ruta_mp3 = dir_tts / (clave + ".mp3")
    ruta = None
    pals = []
    try:
        ok, res = VVP._tts_con_palabras(voz_txt, str(ruta_mp3), perfil)
    except Exception:
        ok, res = False, []
    if ok and res:
        if isinstance(res[0], (list, tuple)) and res[0] and res[0][0] == "wav":
            ruta = res[0][1]
            pals = [(float(a), float(b), str(c)) for a, b, c in (res[0][2] if len(res[0]) > 2 else [])]
        else:
            ruta = str(ruta_mp3)
            try:
                pals = [(float(a), float(b), str(c)) for a, b, c in res]
            except Exception:
                pals = []
    dur = _duracion_audio(ruta) if ruta else 0.0
    if not ruta or dur <= 0.15:
        dur = max(1.35, len(voz_txt) / 13.5 + 0.35)
        pals = [(float(a), float(b), str(c)) for a, b, c in VVP._palabras_por_texto(voz_txt, max(0.5, dur - 0.15))]
        return None, pals, dur
    pals = [(max(0.0, a), min(dur, max(a + 0.08, b)), c) for a, b, c in pals if a < dur]
    if not pals or pals[-1][1] < dur * 0.35:
        # el TTS no dio tiempos utiles (p. ej. respaldo SAPI): repartir por texto
        pals = [(float(a), float(b), str(c)) for a, b, c in VVP._palabras_por_texto(voz_txt, max(0.5, dur - 0.12))]
    try:
        meta.write_text(json.dumps({"ruta": ruta, "palabras": pals, "dur": dur}, ensure_ascii=False), encoding="utf-8")
    except Exception:
        pass
    return ruta, pals, dur


# ==============================================================================
# SUBTITULOS: UNA PALABRA A LA VEZ CON POP-IN
# ==============================================================================

_ENF_PALABRAS = {
    "nunca", "nadie", "nada", "siempre", "regla", "pueblo", "mundo", "escuela", "isla", "miedo",
    "peligro", "muere", "muerto", "magia", "secreto", "grito", "cuidado", "prohibido", "fuego",
    "noche", "sangre", "error", "ayuda", "corre", "sopla", "prende", "prendas", "voltees",
    "despiertas", "camines", "preguntale", "pregúntale", "lanza", "granada", "zumba", "pica",
    "piques", "duermas", "fondo", "vela", "bloque", "puertas", "tarea", "fantasma", "zona",
    "segura", "falsa", "botin", "botín", "llama", "llamas", "nombre", "mortal", "prohibida",
    "prohibido", "mentira", "trampa", "silencio", "escucha", "mira", "detente", "alto", "fuera",
    "adios", "adiós", "gracias", "final", "jamas", "jamás", "terror", "monstruo", "virus",
    "alerta", "todos", "mil", "cien", "cien", "gigante", "verdad", "mentiras", "traidor",
    "crush", "libreta", "mensaje", "fiesta", "mano", "beso", "señales", "señal", "tres", "aldeano",
    "esmeralda", "pan", "corazon", "corazón", "tonto", "elige", "elijo",
}

_CACHE_CAP = {}


def _palabra_limpia(w):
    t = str(w or "").strip().lower()
    t = t.strip('¡!¿?.,;:"“”«»()[]…-—')
    t = t.replace("…", "").replace("—", "").replace("-", " ")
    return re.sub(r"\s+", " ", t).strip()


def _es_enfasis(orig, limpia):
    if len(limpia) >= 8:
        return True
    if any(ch.isdigit() for ch in limpia):
        return True
    if limpia in _ENF_PALABRAS:
        return True
    if "!" in str(orig) and len(limpia) >= 3:
        return True
    if str(orig).strip().isupper() and len(limpia) >= 4:
        return True
    return False


def _tam_caption(limpia):
    n = len(limpia)
    if n <= 8:
        return 100
    if n <= 11:
        return 86
    if n <= 15:
        return 74
    return 60


def _img_caption(limpia, enf, comic=False):
    key = (limpia, bool(enf), bool(comic))
    im = _CACHE_CAP.get(key)
    if im is None:
        col = (255, 224, 60) if enf else (255, 255, 255)
        if comic and HC is not None:
            tam = max(34, int(round(_tam_caption(limpia) * 1.06)))
            im = HC.texto_comic(limpia, tam, color=col, borde=12, color_borde=(26, 20, 38),
                                tipo="titulo", sombra=True)
        else:
            im = A.texto_imagen(limpia, _tam_caption(limpia), color=col, borde=11,
                                color_borde=(14, 10, 22), tipo="black", sombra=True)
        if len(_CACHE_CAP) > 700:
            _CACHE_CAP.clear()
        _CACHE_CAP[key] = im
    return im


def _palabras_visibles(palabras, dur):
    out = []
    pals = list(palabras or [])
    for k, p in enumerate(pals):
        a, b, w = float(p[0]), float(p[1]), p[2]
        limpia = _palabra_limpia(w)
        if not limpia:
            continue
        a = max(0.0, a)
        b = max(a + 0.09, b)
        nxt = float(pals[k + 1][0]) if k + 1 < len(pals) else dur
        fin = min(b + 0.08, nxt - 0.01) if nxt > a + 0.02 else b + 0.08
        fin = max(a + 0.07, min(dur, fin))
        out.append({"a": a, "b": fin, "w": limpia, "enf": _es_enfasis(w, limpia)})
    return out


def _dibujar_caption(frame, vis, t, comic=False):
    activa = None
    for it in vis:
        if it["a"] - 0.02 <= t <= it["b"]:
            activa = it
        elif it["a"] > t:
            break
    if activa is None:
        return
    img = _img_caption(activa["w"], activa["enf"], comic=comic)
    age = t - activa["a"]
    if age < 0.10:
        u = max(0.0, age / 0.10)
        sc = 0.62 + 0.58 * u
        dy = int(round(10 * (1.0 - u)))
    else:
        g = math.exp(-(age - 0.10) * 20.0)
        sc = 1.0 + 0.11 * g * math.cos((age - 0.10) * 30.0)
        dy = 0
    if sc <= 0.06:
        return
    if abs(sc - 1.0) >= 0.03:
        im = img.resize((max(2, int(img.width * sc)), max(2, int(img.height * sc))), Image.Resampling.BILINEAR)
    else:
        im = img
    cx = W // 2
    cy = int(H * 0.705) + dy
    frame.paste(im, (int(cx - im.width / 2), int(cy - im.height / 2)), im)


# ==============================================================================
# SFX SINTETIZADOS (numpy + wave) Y MUSICA INSTRUMENTAL PROPIA
# ==============================================================================

_SR = 44100
_SNFX_SEED = {"pop": 11, "hit": 12, "boing": 13, "sparkle": 14, "whoosh": 15, "buzz": 16}
_SFX_ONO = {"PLOP": "pop", "BOING": "boing", "ZAS": "whoosh", "WOO": "sparkle", "CHIS": "sparkle",
            "FLASH": "sparkle", "CLINK": "sparkle", "AH": "hit", "BUM": "hit", "TOC": "hit",
            "BZZT": "buzz", "FIUU": "whoosh", "ZZZ": "pop", "PLOP!": "pop"}


def _sfx_de_ono(ono):
    return _SFX_ONO.get(str(ono or "").strip("¡!").upper(), "pop")


def _tono(freq, dur, sr=_SR, vol=0.5, dec=8.0, attack=0.005, arm=None, sweep=1.0):
    n = max(1, int(sr * dur))
    t = np.arange(n, dtype=np.float32) / float(sr)
    if abs(sweep - 1.0) > 1e-4:
        f = freq * np.power(sweep, t / max(1e-4, dur))
        phase = (2.0 * np.pi * np.cumsum(f.astype(np.float64)) / float(sr)).astype(np.float32)
    else:
        phase = (2.0 * np.pi * freq * t).astype(np.float32)
    x = np.sin(phase)
    for k, a in (arm or ()):
        x = x + a * np.sin(k * phase)
    env = np.exp(-dec * t)
    if attack > 0:
        env = env * np.clip(t / attack, 0.0, 1.0)
    return (vol * env * x).astype(np.float32)


def _crear_sfx(tipo):
    rnd = np.random.RandomState(_SNFX_SEED.get(tipo, 17))
    if tipo == "pop":
        x = _tono(190, 0.11, vol=0.55, dec=26, attack=0.002, sweep=4.2, arm=[(0.3, 0.2)])
        x[:int(_SR * 0.06)] += 0.20 * _tono(70, 0.06, vol=0.5, dec=38)
    elif tipo == "hit":
        x = _tono(64, 0.26, vol=0.72, dec=11, attack=0.002, arm=[(2, 0.35)])
        x[:int(_SR * 0.16)] += 0.35 * _tono(130, 0.16, vol=0.5, dec=24, sweep=0.45)
        nr = int(_SR * 0.06)
        x[:nr] += (rnd.randn(nr).astype(np.float32) * np.exp(-np.linspace(0, 7, nr)) * 0.30)
    elif tipo == "boing":
        n = int(_SR * 0.42)
        t = np.arange(n, dtype=np.float32) / float(_SR)
        f = 180.0 + 170.0 * np.exp(-3.5 * t) + 55.0 * np.sin(2 * np.pi * 11.0 * t)
        ph = (2 * np.pi * np.cumsum(f.astype(np.float64)) / _SR).astype(np.float32)
        env = np.exp(-5.5 * t) * np.clip(t / 0.01, 0.0, 1.0)
        x = (0.5 * env * (np.sin(ph) + 0.3 * np.sin(2 * ph) + 0.12 * np.sin(3 * ph))).astype(np.float32)
    elif tipo == "sparkle":
        x = np.zeros(int(_SR * 0.55), dtype=np.float32)
        for f, d in ((1320, 0.0), (1760, 0.055), (2217, 0.11), (2637, 0.165), (3520, 0.22)):
            y = _tono(f, 0.22, vol=0.28, dec=14, attack=0.003, arm=[(2, 0.25)])
            i0 = int(_SR * d)
            j = min(len(x), i0 + len(y))
            x[i0:j] += y[:j - i0]
    elif tipo == "whoosh":
        n = int(_SR * 0.34)
        t = np.arange(n, dtype=np.float32) / float(_SR)
        ruido = np.convolve(rnd.randn(n).astype(np.float32), np.ones(9, dtype=np.float32) / 9.0, mode="same")
        env = np.sin(np.pi * np.clip(t / 0.34, 0.0, 1.0)) ** 1.6
        x = (0.55 * env * ruido).astype(np.float32)
    elif tipo == "buzz":
        n = int(_SR * 0.36)
        t = np.arange(n, dtype=np.float32) / float(_SR)
        x = np.sign(np.sin(2 * np.pi * 86.0 * t)) * 0.22 + np.sin(2 * np.pi * 172.0 * t) * 0.16
        x = (x * (0.55 + 0.45 * np.sin(2 * np.pi * 28.0 * t)) * np.exp(-3.2 * t)
             * np.clip(t / 0.005, 0.0, 1.0)).astype(np.float32)
    else:
        x = _tono(300, 0.15, vol=0.4, dec=18)
    x = np.asarray(x, dtype=np.float32)
    mx = float(np.max(np.abs(x))) or 1.0
    if mx > 0.98:
        x = x * (0.98 / mx)
    return x


def _escribir_wav(ruta, mono):
    x = np.clip(np.asarray(mono, dtype=np.float32), -1.0, 1.0)
    pcm = (x * 32767.0).astype(np.int16)
    tmp = str(ruta) + ".tmp"
    with wave.open(tmp, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(_SR)
        w.writeframes(pcm.tobytes())
    try:
        os.replace(tmp, str(ruta))
    except Exception:
        pass


def _ruta_sfx(tipo):
    tipo = str(tipo or "pop").strip().lower()
    if tipo not in _SNFX_SEED:
        tipo = "pop"
    _asegurar_carpetas()
    d = CARPETA_CACHE / "sfx"
    d.mkdir(parents=True, exist_ok=True)
    ruta = d / (tipo + ".wav")
    if not ruta.exists() or ruta.stat().st_size < 800:
        _escribir_wav(ruta, _crear_sfx(tipo))
    return ruta


_MUSICA_ESCALAS = {
    "roblox_pueblo": ([220.0, 261.63, 293.66, 329.63, 392.0, 440.0, 523.25, 587.33], [110.0, 87.31, 130.81, 98.0], 112.0),
    "minecraft_pueblo": ([196.0, 220.0, 261.63, 293.66, 329.63, 392.0, 440.0, 523.25], [98.0, 87.31, 110.0, 130.81], 94.0),
    "anime": ([261.63, 293.66, 329.63, 392.0, 440.0, 493.88, 523.25, 659.25], [130.81, 110.0, 98.0, 146.83], 102.0),
    "freefire_isla": ([174.61, 196.0, 207.65, 233.08, 261.63, 311.13, 349.23, 415.30], [87.31, 69.3, 77.78, 87.31], 122.0),
    "roblox_crush": ([261.63, 329.63, 392.0, 440.0, 523.25, 587.33, 659.25, 783.99], [130.81, 110.0, 146.83, 98.0], 108.0),
}


def _ruta_musica(estilo, dur, semilla=0):
    """Musica instrumental propia (plucks pentatonicos + bajo + percusion suave), WAV mono."""
    estilo = normalizar_estilo(estilo)
    dur = max(2.0, float(dur))
    _asegurar_carpetas()
    d = CARPETA_CACHE / "musica"
    d.mkdir(parents=True, exist_ok=True)
    sem = int(semilla) % 3
    ruta = d / f"mus_{estilo}_{int(round(dur * 2))}_{sem}.wav"
    if ruta.exists() and ruta.stat().st_size > 4000:
        return ruta
    sr = _SR
    escalas, bajos, bpm = _MUSICA_ESCALAS.get(estilo, _MUSICA_ESCALAS["roblox_pueblo"])
    beat = 60.0 / bpm
    n = int(sr * dur) + 1
    buf = np.zeros(n, dtype=np.float32)
    rnd = random.Random(7001 + sem * 37 + len(estilo) * 11)

    def _pluck(freq, vol, dd=0.85, dec=5.0, arm=((2, 0.30), (3, 0.10))):
        nn = int(sr * dd)
        tt = np.arange(nn, dtype=np.float32) / float(sr)
        ph = (2.0 * np.pi * freq * tt).astype(np.float32)
        y = np.sin(ph)
        for k, a in arm:
            y = y + a * np.sin(k * ph)
        return (vol * np.exp(-dec * tt) * np.clip(tt / 0.006, 0.0, 1.0) * y).astype(np.float32)

    total_beats = int(dur / beat) + 2
    for b in range(total_beats):
        tb = b * beat
        i0 = int(tb * sr)
        if i0 >= n:
            break
        if b % 4 == 0:
            f = bajos[(b // 4) % len(bajos)]
            y = _pluck(f * 0.5, 0.15, dd=1.9, dec=2.1, arm=((2, 0.25),))
            j = min(n, i0 + len(y))
            buf[i0:j] += y[:j - i0]
        for half in (0, 1):
            if rnd.random() < (0.24 if half else 0.14):
                continue
            f = escalas[rnd.randrange(len(escalas))]
            if estilo == "freefire_isla" and rnd.random() < 0.3:
                f *= 2.0
            y = _pluck(f, 0.20 if half == 0 else 0.13, dd=0.82, dec=5.5)
            i = int((tb + half * beat * 0.5) * sr)
            if i >= n:
                continue
            j = min(n, i + len(y))
            buf[i:j] += y[:j - i]
        if estilo in ("roblox_pueblo", "freefire_isla", "roblox_crush") and b % 2 == 1:
            nn = int(sr * 0.05)
            ruido = np.random.RandomState(b + 99 + sem).randn(nn).astype(np.float32) * np.linspace(1.0, 0.0, nn) ** 3 * 0.06
            i = int((tb + beat * 0.5) * sr)
            if i + nn < n:
                buf[i:i + nn] += ruido
    f_in = min(n, int(sr * 0.5))
    f_out = min(n, int(sr * 1.1))
    buf[:f_in] *= np.linspace(0.0, 1.0, f_in, dtype=np.float32)
    buf[-f_out:] *= np.linspace(1.0, 0.0, f_out, dtype=np.float32)
    mx = float(np.max(np.abs(buf))) or 1.0
    buf = buf * (0.86 / mx)
    _escribir_wav(ruta, buf)
    return ruta


# ==============================================================================
# MOTOR DE RENDER 2.5D (720x1280 @ 30 fps)
# ==============================================================================

import bisect

import ha_personajes as HP

ALTO_ESTILO = {"roblox_pueblo": 500.0, "minecraft_pueblo": 500.0, "freefire_isla": 470.0, "anime": 500.0,
               "roblox_crush": 500.0}
# En arte comic 2D los personajes se miden distinto (canon 560 = alto completo con accesorio)
ALTO_ESTILO_COMIC = {"roblox_pueblo": 560.0, "minecraft_pueblo": 560.0, "roblox_crush": 560.0}
PJ_PIE = PIE + 55.0  # los personajes pisan un poco mas abajo para dejar respirar los subtitulos
_CAPAS_ESCENARIO = (("cielo", 0.30), ("lejos", 0.76), ("suelo", 1.0))
_PROF_FRENTE = 1.18
_X_IZQ, _X_DER, _X_CEN = BW * 0.285, BW * 0.715, BW * 0.5
_BLANCO = Image.new("RGBA", (W, H), (255, 255, 255, 255))
_VINETA = None


def _vineta():
    global _VINETA
    if _VINETA is None:
        _VINETA = A.vineta(W, H, 0.50)
    return _VINETA


def _cam_capa(capa, cx, cy, z, roll, prof):
    """Transforma una capa del fondo (900x1600) a pantalla (720x1280) con zoom, paneo, roll y paralaje."""
    zl = max(1.0, 1.0 + (float(z) - 1.0) * float(prof))
    cxl = 0.5 + (float(cx) - 0.5) * float(prof)
    cyl = 0.5 + (float(cy) - 0.5) * float(prof)
    th = math.radians(float(roll) * min(1.0, float(prof)))
    s = (W / float(BW)) * zl
    c, sn = math.cos(th), math.sin(th)
    a = c / s
    b = sn / s
    d = -sn / s
    e = c / s
    cc = cxl * BW - (W * 0.5) * a - (H * 0.5) * b
    ff = cyl * BH - (W * 0.5) * d - (H * 0.5) * e
    return capa.transform((W, H), Image.Transform.AFFINE, (a, b, cc, d, e, ff),
                          resample=Image.Resampling.BILINEAR)


def _mundo_a_pantalla(wx, wy, cx, cy, z, roll):
    s = (W / float(BW)) * float(z)
    th = math.radians(float(roll))
    c, sn = math.cos(th), math.sin(th)
    dx = float(wx) - float(cx) * BW
    dy = float(wy) - float(cy) * BH
    return (W * 0.5 + (dx * c - dy * sn) * s, H * 0.5 + (dx * sn + dy * c) * s, s)


def _dibujar_sprite(dest, spr, x, y, alto, sx=1.0, sy=1.0, rot_cw=0.0, alpha=1.0):
    """Dibuja un sprite RGBA (imagen de referencia recortada) con pies en (x,y), squash y rotacion."""
    if spr is None or alto is None or alto <= 2:
        return
    k = float(alto) / float(spr.height)
    w = spr.width * k
    h = float(alto)
    ox, oy = w * 0.5, h
    sx = max(0.25, min(2.6, float(sx)))
    sy = max(0.25, min(2.6, float(sy)))
    rot_cw = float(rot_cw)
    theta = math.radians(-rot_cw)
    c, s = math.cos(theta), math.sin(theta)
    px, py = ox * sx, oy * sy
    xs, ys = [], []
    for cx0, cy0 in ((0.0, 0.0), (w * sx, 0.0), (0.0, h * sy), (w * sx, h * sy)):
        dx, dy = cx0 - px, cy0 - py
        xs.append(dx * c + dy * s)
        ys.append(-dx * s + dy * c)
    minx, maxx, miny, maxy = min(xs), max(xs), min(ys), max(ys)
    ow = max(2, int(math.ceil(maxx - minx)) + 1)
    oh = max(2, int(math.ceil(maxy - miny)) + 1)
    kk = max(1e-3, k)
    # inversa de: r = p_s + R * S * (k*(q - p))  ->  q = p + S^-1 * R^T * (r - p_s) / k
    dx0, dy0 = minx, miny
    coef = (c / (sx * kk), -s / (sx * kk), (ox + (c * dx0 - s * dy0) / sx) / kk,
            s / (sy * kk), c / (sy * kk), (oy + (s * dx0 + c * dy0) / sy) / kk)
    out = spr.transform((ow, oh), Image.Transform.AFFINE, coef, resample=Image.Resampling.BILINEAR)
    if alpha < 0.995:
        af = max(0.0, min(1.0, float(alpha)))
        out.putalpha(out.getchannel("A").point(lambda v: int(v * af)))
    dest.paste(out, (int(round(x + minx)), int(round(y + miny))), out)


def _crear_particulas(fondo, idx):
    rnd = random.Random(9000 + idx * 13)
    tipo = fondo.get("estilo", "roblox_pueblo")
    noche = bool((fondo.get("pal") or {}).get("noche"))
    out = []
    if tipo == "anime":
        col = (255, 190, 214) if not noche else (255, 225, 190)
        for _ in range(11):
            out.append({"x": rnd.uniform(0, W), "y": rnd.uniform(0, H), "vx": rnd.uniform(-26, 34),
                        "vy": rnd.uniform(26, 62), "r": rnd.uniform(4.0, 8.5), "f": rnd.uniform(0, 6.28),
                        "col": col, "tipo": "petalo"})
    elif tipo == "minecraft_pueblo":
        col = (210, 230, 255) if not noche else (160, 170, 220)
        for _ in range(9):
            out.append({"x": rnd.uniform(0, W), "y": rnd.uniform(0, H), "vx": rnd.uniform(-8, 8),
                        "vy": rnd.uniform(10, 26), "r": rnd.choice([3.0, 4.0, 5.0]), "f": rnd.uniform(0, 6.28),
                        "col": col, "tipo": "pixel"})
    elif tipo == "freefire_isla":
        col = (255, 190, 90) if noche else (255, 245, 220)
        for _ in range(10):
            out.append({"x": rnd.uniform(0, W), "y": rnd.uniform(0, H), "vx": rnd.uniform(-10, 10),
                        "vy": rnd.uniform(-34, -12) if noche else rnd.uniform(6, 18), "r": rnd.uniform(2.0, 4.5),
                        "f": rnd.uniform(0, 6.28), "col": col, "tipo": "brasa"})
    else:
        col = (255, 255, 235) if not noche else (255, 240, 200)
        for _ in range(8):
            out.append({"x": rnd.uniform(0, W), "y": rnd.uniform(0, H), "vx": rnd.uniform(-8, 12),
                        "vy": rnd.uniform(8, 22), "r": rnd.uniform(2.0, 4.0), "f": rnd.uniform(0, 6.28),
                        "col": col, "tipo": "brasa"})
    return out


def _dibujar_particulas(frame, partes, t):
    if not partes:
        return
    d = ImageDraw.Draw(frame, "RGBA")
    for p in partes:
        x = (p["x"] + p["vx"] * t) % (W + 40) - 20
        y = (p["y"] + p["vy"] * t) % (H + 40) - 20
        r = p["r"]
        a = int(130 + 65 * math.sin(p["f"] + t * 2.2 + x * 0.01))
        a = max(40, min(205, a))
        col = tuple(p["col"]) + (a,)
        tp = p["tipo"]
        if tp == "pixel":
            d.rectangle([x - r, y - r, x + r, y + r], fill=col)
        elif tp == "petalo":
            dx = 6.0 * math.sin(p["f"] + t * 1.6)
            d.ellipse([x - r * 1.3 + dx, y - r * 0.62, x + r * 1.3 + dx, y + r * 0.62], fill=col)
        else:
            d.ellipse([x - r, y - r, x + r, y + r], fill=col)


def _crear_ono(texto, idx, k, t0, comic=False):
    rnd = random.Random(500 + idx * 17 + k * 7)
    txt = str(texto).upper()
    if comic and HC is not None:
        img = HC.texto_comic(txt, 118, color=(255, 224, 60), borde=13, color_borde=(26, 20, 38),
                             tipo="titulo", sombra=True)
    else:
        img = A.texto_imagen(txt, 108, color=(255, 224, 60), borde=12,
                             color_borde=(22, 12, 26), tipo="black")
    img = img.rotate(rnd.uniform(-10.0, 10.0), resample=Image.Resampling.BICUBIC, expand=True)
    return {"img": img, "x": W * rnd.uniform(0.30, 0.70), "y": H * rnd.uniform(0.25, 0.43), "t0": float(t0)}


def _sanear_guion(guion, est, n_max=48):
    esc = []
    for e in list(guion.get("escenas") or [])[:n_max]:
        if isinstance(e, (list, tuple)) and len(e) >= 3:
            texto = str(e[0])
            dlg = _norm_dialogo(e[6], est) if len(e) > 6 else None
            if not dlg and texto:
                dlg = _parsear_dialogo_texto(texto, est)
            if not texto and dlg:
                texto = dlg[0][1]
            esc.append((texto, A.lugar_valido(est, e[1]), e[2] or [], str(e[3]) if len(e) > 3 else "",
                        str(e[4]) if len(e) > 4 else "", "", dlg))
        elif isinstance(e, dict):
            out = _validar_guion({"escenas": [e], "titulo": guion.get("titulo")}, est, n_max=1, min_escenas=1)
            if out:
                esc.extend(out["escenas"])
    return {"titulo": guion.get("titulo") or "HISTORIA DE MACRA", "regla": guion.get("regla") or "",
            "escenas": esc, "estilo": est, "fuente": guion.get("fuente", "manual")}


def _construir_estado(historia, estilo, voz="energia", musica=True, con_voz=True, progreso_fn=None,
                      solo_escenas=None, alto=None, visual="comic"):
    info = ESTILOS_INFO[estilo]
    escenas = list(historia.get("escenas") or [])
    if solo_escenas:
        escenas = escenas[:max(1, int(solo_escenas))]
    es_comic = bool(HC is not None and HC.es_comic(estilo, visual))
    alto_base = float(alto) if alto else float((ALTO_ESTILO_COMIC if es_comic else ALTO_ESTILO).get(estilo, 600.0))
    perfil = str(voz or info.get("voz") or "energia").strip().lower()
    if perfil not in ("energia", "chafita", "narrador", "mujer"):
        perfil = info.get("voz", "energia")
    munecos, sprites = {}, {}
    if estilo == "anime":
        try:
            sp = A.sprites_disponibles(CARPETA_PERSONAJES)
            for k in ("pgam", "macra"):
                if k in sp:
                    sprites[k] = sp[k]
            base_spr = sprites.get("pgam") or sp.get("extra") or sprites.get("macra")
            if base_spr is not None:
                sprites.setdefault("pgam", base_spr)
                sprites.setdefault("macra", sprites.get("macra") or base_spr)
        except Exception:
            sprites = {}
    claves_pj = tuple(HP.ELENCO.get(estilo) or ("pgam", "macra"))
    if not sprites and not es_comic:
        for k in claves_pj:
            try:
                m = HP.obtener_muneco("roblox_pueblo" if estilo == "anime" else estilo, k)
            except Exception:
                m = None
            if m is not None:
                munecos[k] = m
    estado = {"estilo": estilo, "info": info, "historia": historia, "escenas": [], "inicios": [],
              "audios_voz": [], "audios_sfx": [], "musica": None, "alto": alto_base, "perfil": perfil,
              "titulo": str(historia.get("titulo") or ""), "con_voz": bool(con_voz),
              "fuente": historia.get("fuente", ""), "visual": "comic" if es_comic else "clasico",
              "es_comic": es_comic}
    fondo_cache = {}
    t0 = 0.0
    total_esc = len(escenas)
    for idx, esc in enumerate(escenas):
        try:
            texto, lugar, actores_raw, camara, ono = esc[0], esc[1], esc[2], esc[3], esc[4]
        except Exception:
            continue
        dlg_raw = esc[6] if len(esc) > 6 else None
        texto = str(texto or "").strip()
        lugar = A.lugar_valido(estilo, lugar)
        # ---- personajes en escena ----
        acts = []
        vistos = set()
        for a in (actores_raw or []):
            if isinstance(a, (list, tuple)) and len(a) >= 2:
                q = str(a[0]).strip().lower()
                ac = str(a[1]).strip().lower().replace(" ", "_")
            else:
                q = str(a).strip().lower()
                ac = "idle"
            q = _norm_actor(q, estilo)
            if not q:
                continue
            if q in vistos:
                continue
            vistos.add(q)
            acts.append((q, ac))
        if len(acts) > 2:
            acts = acts[:2]
        # ---- dialogo: una o varias lineas, cada personaje con SU PROPIA VOZ ----
        dlg = _norm_dialogo(dlg_raw, estilo) if dlg_raw else None
        if dlg is None and texto:
            dlg_txt = _parsear_dialogo_texto(texto, estilo)
            if dlg_txt:
                dlg = dlg_txt
        if not dlg:
            if not texto:
                continue
            habl = [q for q, ac in acts if str(ac or "").startswith("hablar")]
            quien = habl[0] if habl else None
            if quien:
                # si la linea empieza con el nombre del personaje es narracion en tercera persona
                nom = str(HP.NOMBRES.get(quien) or quien).strip().lower()
                tt = texto.lower().lstrip("¡!¿?\"' ")
                if nom and (tt.startswith(nom + " ") or tt.startswith(nom + ",") or tt.startswith(nom + ":")
                            or tt.startswith(str(quien) + " ")):
                    quien = None
            dlg = [(quien, texto)]
        # los que hablan deben estar en escena (max 2 personas visibles)
        hablantes_dlg = []
        for q_l, _tx in dlg:
            if q_l and q_l not in hablantes_dlg:
                hablantes_dlg.append(q_l)
        for q_l in hablantes_dlg:
            if q_l in vistos:
                acts = [(qa, ("hablar" if qa == q_l else aca)) for qa, aca in acts]
                continue
            if len(acts) < 2:
                acts.append((q_l, "hablar"))
                vistos.add(q_l)
            else:
                for j, (qa, aca) in enumerate(acts):
                    if qa not in hablantes_dlg and not str(aca).startswith("hablar"):
                        acts[j] = (q_l, "hablar")
                        vistos.add(q_l)
                        break
        orden_pj = {"pgam": 0, "crush": 1, "macra": 9}
        acts.sort(key=lambda z_: orden_pj.get(z_[0], 2))
        # ---- voz por linea: cada personaje usa su propia voz; el narrador usa la voz base ----
        lineas = []
        actor_words = {}
        palabras = []
        offset = 0.0
        for k_l, (q_l, tx_l) in enumerate(dlg):
            perfil_l = _perfil_pj(q_l) or perfil
            if con_voz:
                try:
                    nom_l = str(HP.NOMBRES.get(q_l) or q_l) if q_l else "Narrador"
                except Exception:
                    nom_l = "Narrador"
                _avisar(progreso_fn, f"🎙️ Voz {idx + 1}/{total_esc} · {nom_l} ({k_l + 1}/{len(dlg)}): {tx_l[:46]}...")
                ruta_l, pals_l, dur_l = _tts_escena(tx_l, perfil_l, con_voz=True)
            else:
                ruta_l, pals_l, dur_l = _tts_escena(tx_l, perfil_l, con_voz=False)
            pals_off = [(offset + 0.02 + float(a), offset + 0.02 + float(b), str(w)) for a, b, w in pals_l]
            if ruta_l:
                estado["audios_voz"].append((ruta_l, t0 + offset + 0.02, 1.0))
            palabras.extend(pals_off)
            if q_l:
                actor_words.setdefault(q_l, []).extend(pals_off)
            lineas.append({"quien": q_l, "texto": tx_l, "ruta": ruta_l, "dur": float(dur_l),
                           "off": float(offset + 0.02), "fin": float(offset + 0.02 + dur_l)})
            offset += float(dur_l) + (0.16 if k_l < len(dlg) - 1 else 0.0)
        dur = max(1.5, float(offset) + 0.26)
        n = max(3, int(round(dur * FPS)))
        dur = n / float(FPS)
        # ---- fondo (1 por lugar) ----
        kf = (estilo, lugar)
        fondo = fondo_cache.get(kf)
        if fondo is None:
            if es_comic:
                fondo = HC.crear_fondo_comic(estilo, lugar, semilla=0)
            else:
                fondo = A.crear_fondo(estilo, lugar, semilla=0)
            fondo_cache[kf] = fondo
        tracks = []
        for j, (q, ac) in enumerate(acts):
            ac_n = AN.normalizar_accion(ac)
            hablante = q in actor_words
            if len(acts) == 1:
                lado = -1.0 if idx % 2 == 0 else 1.0
                x0 = _X_CEN
            elif j == 0:
                lado, x0 = -1.0, _X_IZQ
            else:
                lado, x0 = 1.0, _X_DER
            fase = idx * 0.41 + j * 1.7
            pista = AN.construir_pista_personaje(ac_n, dur, lado=lado, fase=fase,
                                                 palabras=(actor_words.get(q) if hablante else None), n=n)
            tracks.append({"clave": q, "accion": ac, "accion_n": ac_n, "hablante": hablante,
                           "lado": lado, "x0": x0, "fase": fase, "pista": pista})
        foco_x = (sum(tr["x0"] for tr in tracks) / len(tracks) / float(BW)) if tracks else 0.5
        # ---- camara ----
        sacud = []
        for tr in tracks:
            for evt in tr["pista"]["eventos"]:
                try:
                    if evt[1] == "sacudida":
                        sacud.append((float(evt[0]), float(evt[2])))
                except Exception:
                    pass
        cam_n = AN.normalizar_camara(camara) or ""
        acc_principal = "idle"
        for tr in tracks:
            if tr["hablante"]:
                acc_principal = tr["accion_n"]
                break
        else:
            if tracks:
                acc_principal = tracks[0]["accion_n"]
        pcam = AN.crear_pista_camara(cam_n, acc_principal, dur, foco_x=foco_x, n=n, semilla=idx, sacudidas=sacud)
        # ---- eventos: SFX, onomatopeyas, destellos ----
        onos, destellos = [], []
        for tr in tracks:
            for evt in tr["pista"]["eventos"]:
                try:
                    te, tipo, val = float(evt[0]), str(evt[1]), evt[2]
                except Exception:
                    continue
                if tipo == "sfx":
                    estado["audios_sfx"].append((str(val), t0 + te, 0.50))
                elif tipo == "ono":
                    txt = str(val)
                    onos.append(_crear_ono(txt, idx, len(onos), te, comic=es_comic))
                    estado["audios_sfx"].append((_sfx_de_ono(txt), t0 + te, 0.40))
                elif tipo == "destello":
                    try:
                        destellos.append((te, float(val)))
                    except Exception:
                        destellos.append((te, 0.8))
        ono_txt = str(ono or "").strip()
        if ono_txt:
            t_ono = min(0.30, dur * 0.20)
            onos.append(_crear_ono(ono_txt, idx, len(onos) + 3, t_ono, comic=es_comic))
            estado["audios_sfx"].append((_sfx_de_ono(ono_txt), t0 + t_ono, 0.50))
        vis_pal = _palabras_visibles(palabras, dur)
        act_est = []
        for tr in tracks:
            q = tr["clave"]
            act_est.append({"clave": q, "accion_pose": "hablar" if tr["hablante"] else tr["accion_n"],
                            "accion_n": tr["accion_n"],
                            "fase": tr["fase"], "lado": tr["lado"], "x0": tr["x0"],
                            "pista": tr["pista"], "hablante": tr["hablante"],
                            "muneco": munecos.get(q), "sprite": sprites.get(q), "alto": alto_base})
        lineas_e = [dict(ln, t0=ln["off"]) for ln in lineas]
        E = {"i": idx, "texto": texto, "lugar": lugar, "dur": dur, "n": n, "t0": t0, "fondo": fondo,
             "actores": act_est, "pcam": pcam, "vis_pal": vis_pal, "palabras": palabras, "onos": onos,
             "destellos": destellos, "particulas": _crear_particulas(fondo, idx), "banner": idx <= 1,
             "lineas": lineas_e}
        estado["escenas"].append(E)
        estado["inicios"].append(t0)
        t0 += dur
    estado["total"] = t0
    estado["n_total"] = int(sum(E["n"] for E in estado["escenas"]))
    def _ajustar_ancho(im, max_w):
        if im is None:
            return None
        if im.width > max_w:
            k = max_w / float(im.width)
            im = im.resize((max(2, int(im.width * k)), max(2, int(im.height * k))), Image.Resampling.LANCZOS)
        return im
    try:
        if es_comic and HC is not None:
            estado["img_banner"] = _ajustar_ancho(
                HC.texto_comic(str(info["banner"]), 80, color=(255, 255, 255), borde=13,
                               color_borde=(26, 20, 38), tipo="titulo", sombra=True), int(W * 0.94))
        else:
            estado["img_banner"] = _ajustar_ancho(
                A.texto_imagen(str(info["banner"]), 68, color=(255, 255, 255), borde=12,
                               color_borde=(16, 10, 28), tipo="black"), int(W * 0.92))
    except Exception:
        estado["img_banner"] = None
    titulo = str(historia.get("titulo") or "").strip()
    try:
        if es_comic and HC is not None:
            estado["img_titulo"] = (_ajustar_ancho(
                HC.texto_comic(titulo, 46, color=(255, 224, 60), borde=10,
                               color_borde=(26, 20, 38), tipo="titulo", sombra=True), int(W * 0.92)) if titulo else None)
        else:
            estado["img_titulo"] = (_ajustar_ancho(
                A.texto_imagen(titulo, 42, color=(255, 224, 60), borde=9,
                               color_borde=(16, 10, 28), tipo="black"), int(W * 0.90)) if titulo else None)
    except Exception:
        estado["img_titulo"] = None
    if musica and con_voz and estado["total"] > 0.5:
        try:
            estado["musica"] = str(_ruta_musica(estilo, max(2.0, estado["total"]), semilla=len(estado["escenas"])))
        except Exception:
            estado["musica"] = None
    return estado


def _render_frame(estado, t_abs):
    """Devuelve un frame RGB (PIL 720x1280) de la historia en el tiempo absoluto t_abs."""
    escs = estado["escenas"]
    if not escs:
        return Image.new("RGB", (W, H), (20, 20, 30))
    # (el lienzo de trabajo es RGBA porque dibujar_personaje usa alpha_composite; se devuelve RGB)
    i = bisect.bisect_right(estado["inicios"], float(t_abs)) - 1
    i = max(0, min(len(escs) - 1, i))
    E = escs[i]
    t = max(0.0, min(E["dur"] - 1e-3, float(t_abs) - E["t0"]))
    fi = min(E["n"] - 1, max(0, int(round(t * FPS))))
    pc = E["pcam"]
    z = float(pc["z"][fi])
    cx = float(pc["cx"][fi])
    cy = float(pc["cy"][fi])
    roll = float(pc["roll"][fi])
    fondo = E["fondo"]
    # 1) fondo multicapa con paralaje real de camara
    frame = None
    for nombre, prof in _CAPAS_ESCENARIO:
        capa = _cam_capa(fondo[nombre], cx, cy, z, roll, prof)
        if frame is None:
            frame = capa.convert("RGBA")
        else:
            frame.paste(capa, (0, 0), capa)
    # 2) particulas ambientales
    _dibujar_particulas(frame, E["particulas"], t)
    # 3) sombras + personajes
    es_comic = bool(estado.get("es_comic") and HC is not None)
    estilo_e = estado.get("estilo", "roblox_pueblo")
    pos_actores = []
    for A_ in E["actores"]:
        tr = A_["pista"]
        vis = float(tr["vis"][fi])
        if vis <= 0.02:
            continue
        wx = A_["x0"] + float(tr["x"][fi])
        lift = float(tr["lift"][fi])
        gx, gy, sc = _mundo_a_pantalla(wx, PJ_PIE, cx, cy, z, roll)
        alto_s = A_["alto"] * sc
        dd = ImageDraw.Draw(frame, "RGBA")
        if vis > 0.25:
            sw = alto_s * (0.30 if es_comic else 0.33) / (1.0 + max(0.0, lift) / 60.0)
            sh = alto_s * (0.058 if es_comic else 0.070) / (1.0 + max(0.0, lift) / 60.0)
            dd.ellipse([gx - sw, gy - sh, gx + sw, gy + sh],
                       fill=(12, 8, 22, int((58 if es_comic else 64) * min(1.0, vis))))
        px, py, sc = _mundo_a_pantalla(wx, PJ_PIE - lift, cx, cy, z, roll)
        sx_t = float(tr["sx"][fi])
        sy_t = float(tr["sy"][fi])
        rot_t = float(tr["rot"][fi])
        hab = min(1.2, float(tr["habla"][fi]) / 9.0) if A_["hablante"] else 0.0
        pose = HP.pose_personaje(A_["accion_pose"], t, E["dur"], fase=A_["fase"], lado=A_["lado"],
                                 habla=hab, en_aire=(lift > 6.0))
        if es_comic:
            acc_n = str(A_.get("accion_n") or A_["accion_pose"] or "idle")
            expr = HC.expresion_de(acc_n, hab, A_["hablante"])
            HC.dibujar_personaje_comic(frame, estilo_e, A_["clave"], pose, px, py, alto_s,
                                       sx=sx_t, sy=sy_t, rot_cw=rot_t, alpha=vis, habla=hab,
                                       expr=expr, t=t, idx=i, lado=float(A_.get("lado") or -1.0))
            pos_actores.append({"clave": A_["clave"], "x": px, "y_top": py - alto_s * 1.04,
                                "alto": alto_s, "accion": acc_n})
        elif A_["muneco"] is not None:
            HP.dibujar_personaje(frame, A_["muneco"], pose, px, py, alto_s, sx=sx_t, sy=sy_t,
                                 rot_cw=rot_t, alpha=vis)
        elif A_["sprite"] is not None:
            rot_s = rot_t + float(pose.get("cuerpo", 0.0)) * 0.5
            _dibujar_sprite(frame, A_["sprite"], px, py, alto_s, sx=sx_t, sy=sy_t, rot_cw=rot_s, alpha=vis)
        # polvo al aterrizar / caminar
        pv = float(tr["polvo"][fi])
        if pv > 0.03:
            dd = ImageDraw.Draw(frame, "RGBA")
            for k in range(6):
                ox = (k - 2.5) * 20.0 * pv * (1.0 if k % 2 else -1.0)
                oy = -6.0 - (k % 3) * 9.0 * pv
                rr = (9.0 + (k % 3) * 4.5) * min(1.4, pv)
                dd.ellipse([gx + ox - rr, gy + oy - rr, gx + ox + rr, gy + oy + rr],
                           fill=(240, 233, 218, int(105 * min(1.0, pv))))
        # lineas de velocidad (correr / huir) - en comic las dibuja el overlay
        lv = float(tr["lineas"][fi])
        if lv > 0.03 and not es_comic:
            rngl = random.Random(1000 + i * 53 + int(fi // 2))
            dd = ImageDraw.Draw(frame, "RGBA")
            for k in range(5):
                ly = py - alto_s * rngl.uniform(0.25, 0.95)
                ll = alto_s * rngl.uniform(0.12, 0.28) * min(1.4, lv) * (1.0 if wx < BW * 0.5 else -1.0)
                lx = px - ll * 0.35
                dd.line([lx, ly, lx + ll, ly], fill=(255, 255, 255, int(125 * min(1.0, lv))), width=4)
    # 4) capa frontal con paralaje extra
    fr = _cam_capa(fondo["frente"], cx, cy, z, roll, _PROF_FRENTE)
    frame.paste(fr, (0, 0), fr)
    # 4.5) overlay comic 2D: trama, marcas de emocion, lineas de velocidad, globos y estallidos
    if es_comic:
        HC.dibujar_overlay_comic(frame, estado, E, t, i, pos_actores)
    # 5) destellos
    for (te, val) in E["destellos"]:
        age = t - te
        if 0.0 <= age <= 0.22:
            k = max(0.0, min(0.85, val)) * (1.0 - age / 0.22)
            if k > 0.01:
                frame = Image.blend(frame, _BLANCO, k)
    # 6) onomatopeyas con pop
    for o in E["onos"]:
        age = t - o["t0"]
        if 0.0 <= age <= 0.85:
            img = o["img"]
            if age < 0.14:
                sc = 0.45 + 0.72 * (age / 0.14)
            elif age > 0.70:
                sc = max(0.05, 1.0 - (age - 0.70) / 0.15)
            else:
                sc = 1.0 + 0.07 * math.exp(-(age - 0.14) * 14.0) * math.cos((age - 0.14) * 26.0)
            if sc > 0.06:
                if abs(sc - 1.0) >= 0.03:
                    img2 = img.resize((max(2, int(img.width * sc)), max(2, int(img.height * sc))),
                                      Image.Resampling.BILINEAR)
                else:
                    img2 = img
                frame.paste(img2, (int(o["x"] - img2.width / 2), int(o["y"] - img2.height / 2)), img2)
    # 7) subtitulos: una palabra a la vez
    _dibujar_caption(frame, E["vis_pal"], t, comic=es_comic)
    # 8) banner del estilo (2 primeras escenas) + titulo (escena 1)
    if i <= 1:
        imgb = estado.get("img_banner")
        if imgb is not None:
            if i == 0 and t < 0.28:
                u = t / 0.28
                sc = 0.65 + 0.35 * u + 0.07 * math.sin(math.pi * u)
                ib = imgb.resize((max(2, int(imgb.width * sc)), max(2, int(imgb.height * sc))),
                                 Image.Resampling.BILINEAR)
            else:
                ib = imgb
            by = int(H * 0.082) + int(round(3.0 * math.sin(2 * math.pi * 0.5 * t)))
            frame.paste(ib, (int(W / 2 - ib.width / 2), int(by - ib.height / 2)), ib)
        if i == 0 and estado.get("img_titulo") is not None:
            it = estado["img_titulo"]
            ty = int(H * 0.148)
            frame.paste(it, (int(W / 2 - it.width / 2), int(ty - it.height / 2)), it)
    # 9) viñeta (en comic 2D el fondo es claro y plano: sin viñeta oscura)
    if not es_comic:
        vig = _vineta()
        frame.paste(vig, (0, 0), vig)
    return frame.convert("RGB")


# ==============================================================================
# API PUBLICA
# ==============================================================================

def generar_historia_animada(estilo="roblox_pueblo", tema=None, duracion=45, voz=None, musica=True,
                             usar_ia=True, config_ia=None, guion=None, progreso_fn=None, log_fn=None,
                             detener_event=None, preview=False, alto=None, visual="comic"):
    """Genera un video vertical 720x1280 (MP4) con historia animada estilo Roblox / Minecraft / Anime / Isla.

    - estilo: roblox_pueblo | minecraft_pueblo | roblox_crush | anime | freefire_isla (acepta alias)
    - visual: "comic" (por defecto: arte comic 2D propio tipo storytime animado en Roblox pueblo,
      Roblox crush y Minecraft) o "clasico" (motor 2.5D anterior). Anime e isla siempre van clasico.
    - tema: idea del usuario (o None para que la IA invente / biblioteca propia)
    - duracion: segundos aproximados (15 a 120; se ajusta a la duracion real de la voz)
    - voz: energia | narrador | chafita | mujer (o None = la del estilo). Es la voz del NARRADOR;
      en los dialogos cada personaje habla con su propia voz (VOCES_PERSONAJES, edge-tts gratis)
    - usar_ia: True usa Gemini (config.json); si falla o es False usa la biblioteca original de MACRA
    - guion: dict ya generado (formato interno de generar_guion_historia) para saltar la IA
    - preview: True / numero de escenas -> NO renderiza video; exporta PNGs de prueba y devuelve la lista de rutas
    Devuelve la ruta del MP4 (o lista de PNGs en preview, o None si falla).
    """
    est = normalizar_estilo(estilo)
    info = ESTILOS_INFO[est]
    _asegurar_carpetas()
    t_ini = time.time()
    try:
        dur_obj = float(duracion)
    except Exception:
        dur_obj = 45.0
    dur_obj = max(15.0, min(120.0, dur_obj))
    # 1) GUION
    historia = None
    if isinstance(guion, dict) and guion.get("escenas"):
        historia = _sanear_guion(guion, est)
    elif isinstance(guion, (list, tuple)) and guion:
        historia = _sanear_guion({"escenas": list(guion), "titulo": tema or "HISTORIA DE MACRA"}, est)
        historia["fuente"] = "manual"
    if historia is None or not historia["escenas"]:
        if usar_ia:
            historia = generar_guion_historia(est, tema, dur_obj, config_ia, progreso_fn)
        else:
            historia = _historia_biblioteca(est, tema, dur_obj)
            _avisar(progreso_fn, f"📚 Historia original de MACRA: {historia['titulo']} ({len(historia['escenas'])} escenas)")
    if not historia.get("escenas"):
        _avisar(progreso_fn, "❌ La historia quedó vacía.")
        return None
    # 2) PREVIEW (solo PNGs de prueba, sin voz ni video)
    if preview:
        k = int(preview) if isinstance(preview, int) and not isinstance(preview, bool) else 6
        estado = _construir_estado(historia, est, voz=voz or info.get("voz"), musica=False, con_voz=False,
                                   progreso_fn=None, solo_escenas=k, alto=alto, visual=visual)
        dir_p = CARPETA_ADMIN / "previews"
        dir_p.mkdir(parents=True, exist_ok=True)
        rutas = []
        marca = datetime.now().strftime("%H%M%S")
        for E in estado["escenas"]:
            for frac in (0.30, 0.74):
                frm = _render_frame(estado, E["t0"] + E["dur"] * frac)
                r = dir_p / f"ha_{est}_{E['i'] + 1:02d}_{int(frac * 100):02d}_{marca}.png"
                frm.save(str(r), "PNG")
                rutas.append(str(r))
        _avisar(progreso_fn, f"🖼️ Preview listo: {len(rutas)} PNGs en {dir_p}")
        return rutas
    # 3) ESTADO COMPLETO (voz + pistas + fondos + camaras)
    estado = _construir_estado(historia, est, voz=voz or info.get("voz"), musica=bool(musica), con_voz=True,
                               progreso_fn=progreso_fn, alto=alto, visual=visual)
    if not estado["escenas"]:
        _avisar(progreso_fn, "❌ No hay escenas para renderizar.")
        return None
    total = float(estado["total"])
    n_total = int(estado["n_total"])
    marca = datetime.now().strftime("%Y%m%d_%H%M%S")
    tmp_dir = CARPETA_TMP / f"_tmp_ha_{marca}"
    try:
        tmp_dir.mkdir(parents=True, exist_ok=True)
    except Exception:
        pass
    nombre = f"HA_{est}_{_slug(historia.get('titulo') or tema or 'historia')}_{marca}.mp4"
    salida = CARPETA_VIDEOS / nombre
    try:
        from moviepy import VideoClip, AudioFileClip, CompositeAudioClip, concatenate_audioclips
    except Exception as e:
        _avisar(progreso_fn, f"❌ Falta moviepy: {e}")
        return None
    _avisar(progreso_fn, f"🎬 Renderizando {n_total} frames ({total:.0f}s) a {W}x{H} con fisica de resortes...")
    # Render por lotes en paralelo: Pillow suelta el GIL en transform/paste, asi que varios frames
    # a la vez (hilos) aceleran bastante sin GPU. Cada lote se guarda y moviepy los va pidiendo en orden.
    from concurrent.futures import ThreadPoolExecutor
    n_hilos = max(2, min(10, (os.cpu_count() or 4) - 4))
    lote = 8
    _pool = ThreadPoolExecutor(max_workers=n_hilos, thread_name_prefix="ha_frame")
    cache_f = {"frames": {}, "ult": -1, "prox": 0}

    def _render_uno(fi):
        if detener_event is not None and getattr(detener_event, "is_set", lambda: False)():
            raise RuntimeError("Detenido por el usuario")
        f = _render_frame(estado, min(total, float(fi) / float(FPS)))
        return np.asarray(f, dtype=np.uint8)

    def frame_fn(t):
        if detener_event is not None and getattr(detener_event, "is_set", lambda: False)():
            raise RuntimeError("Detenido por el usuario")
        fi = max(0, min(n_total - 1, int(round(float(t) * FPS))))
        if fi not in cache_f["frames"]:
            ids = sorted(set(min(n_total - 1, fi + j) for j in range(lote)))
            res = list(_pool.map(_render_uno, ids))
            cache_f["frames"] = dict(zip(ids, res))
        if progreso_fn and fi >= cache_f["prox"]:
            av = int(100 * min(1.0, float(fi) / max(1, n_total)))
            if av >= cache_f["ult"] + 2:
                cache_f["ult"] = av
                cache_f["prox"] = fi + max(lote, n_total // 50)
                try:
                    progreso_fn(f"🎞️ Renderizando historia animada... {av}%")
                except Exception:
                    pass
        return cache_f["frames"][fi]

    clip = VideoClip(frame_function=frame_fn, duration=total).with_fps(FPS)
    audio_clips = []
    try:
        for (ruta_a, t_a, vol) in estado["audios_voz"]:
            if ruta_a and os.path.exists(str(ruta_a)):
                try:
                    audio_clips.append(AudioFileClip(str(ruta_a)).with_start(float(t_a)).with_volume_scaled(float(vol)))
                except Exception:
                    pass
        for (tipo, t_a, vol) in estado["audios_sfx"]:
            try:
                p = _ruta_sfx(tipo)
                audio_clips.append(AudioFileClip(str(p)).with_start(max(0.0, float(t_a))).with_volume_scaled(float(vol)))
            except Exception:
                pass
        if estado.get("musica"):
            try:
                mus = AudioFileClip(str(estado["musica"]))
                dm = float(mus.duration or 0.0)
                if 0 < dm < total:
                    reps = int(total / dm) + 2
                    mus = concatenate_audioclips([mus] * reps)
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
    ok = False
    try:
        clip.write_videofile(
            str(salida), fps=FPS, codec="libx264", audio_codec="aac", threads=4,
            ffmpeg_params=["-pix_fmt", "yuv420p", "-preset", "veryfast", "-crf", "20"],
            temp_audiofile=str(tmp_dir / "audio_mix.m4a"), logger=None,
        )
        ok = os.path.exists(salida) and os.path.getsize(salida) > 4096
    except Exception as e:
        msg = str(e)
        if "Detenido por el usuario" in msg:
            _avisar(progreso_fn, "⏹️ Historia animada detenida.")
        else:
            _avisar(progreso_fn, f"❌ Error al renderizar el video: {e}")
    finally:
        for obj in [clip] + audio_clips:
            try:
                obj.close()
            except Exception:
                pass
        try:
            shutil.rmtree(str(tmp_dir), ignore_errors=True)
        except Exception:
            pass
        try:
            _pool.shutdown(wait=False, cancel_futures=True)
        except Exception:
            pass
    if not ok:
        try:
            if os.path.exists(str(salida)) and os.path.getsize(salida) <= 4096:
                os.remove(str(salida))
        except Exception:
            pass
        return None
    seg = max(1, int(time.time() - t_ini))
    tam = os.path.getsize(str(salida))
    _avisar(progreso_fn, f"✅ ¡HISTORIA ANIMADA LISTA! ({tam // 1024} KB, {seg}s)\n🎬 Archivo: {salida}")
    return str(salida)


def info_voces_historia():
    """Voces disponibles para las historias animadas (perfil -> descripcion).
    La voz base la usa el narrador; cada personaje del elenco tiene ademas SU PROPIA voz
    (VOCES_PERSONAJES en video_viral_pro.py) y se usa automaticamente en dialogos."""
    out = {"energia": "Jorge (energía, estilo viral) - voz del narrador",
           "narrador": "Jorge (narrador sereno) - voz del narrador",
           "chafita": "Jorge (voz chafita rápida) - voz del narrador",
           "mujer": "Dalia (voz femenina) - voz del narrador"}
    try:
        import video_viral_pro as VVP
        import ha_personajes as HP
        for k in getattr(VVP, "VOCES_PERSONAJES", {}):
            out["pj_" + k] = "Personaje " + str(HP.NOMBRES.get(k, k)) + " (voz propia)"
    except Exception:
        pass
    return out

