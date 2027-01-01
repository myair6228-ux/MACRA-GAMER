# -*- coding: utf-8 -*-
"""ha_comic.py - Fachada del arte COMIC 2D propio de MACRA (estilo 'En este pueblo')."""
from ha_comic_base import (BW, BH, HOR, PIE, TINTA, TINTA_A, fuente, texto_comic, grad, osc, rgba)
from ha_comic_fondos import crear_fondo_comic
from ha_comic_pj import (dibujar_personaje_comic, expresion_de, partes_para_hoja, ALTO)
from ha_comic_ui import dibujar_overlay_comic

COMIC_ESTILOS = ("roblox_pueblo", "roblox_crush", "minecraft_pueblo")


def es_comic(estilo, visual="comic"):
    """True si el estilo usa el arte comic 2D (Roblox pueblo, crush y Minecraft); 'clasico' lo apaga."""
    v = str(visual if visual is not None else "comic").strip().lower()
    if v in ("clasico", "clásico", "classic", "0", "no", "false", "off"):
        return False
    return str(estilo or "") in COMIC_ESTILOS
