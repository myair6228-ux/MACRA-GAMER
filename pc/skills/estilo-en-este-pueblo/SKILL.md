---
name: estilo-en-este-pueblo
description: Hace videos de Historia Animada en comic 2D propio de MACRA (estilo storytime "En este pueblo"): guion con gancho y giro, dialogos con voz por personaje, globos, expresiones y render gratis.
---
# Skill: Historias Animadas en comic 2D (estilo "En este pueblo")

Que es: videos verticales 720x1280 (30 fps) con personajes 2D planos de contorno grueso, ojos grandes,
boca que se mueve al hablar, globos de dialogo con etiqueta de nombre, onomatopeyas, lineas de
velocidad, marcas de emocion y subtitulos palabra por palabra. Arte 100% propio de MACRA (Pillow),
sin pagar APIs ni cuentas.

## Cuando usarla
- El usuario pide una "historia animada", "en este pueblo", "minecraft animado", "mi crush", storytime,
  o un video narrativo con personajes de MACRA.

## Estilos disponibles (visual="comic" por defecto)
- roblox_pueblo -> lugares: plaza, calle, bosque, noche, casa. Elenco: pgam, macra, rosita, tito, beto, pancho.
- minecraft_pueblo -> lugares: plaza, bosque, calle, noche, granja, casa. Elenco: pgam, macra, bruno, herrera, tuk
  (version pixel-cubo de los personajes).
- roblox_crush -> lugares: escuela, salon, patio, parque, calle, casa, noche. Elenco: pgam, crush (LUNA),
  macra, mateo, valeria, profe.
- anime y freefire_isla siguen en el motor 2.5D clasico (visual se ignora ahi).
- visual="clasico" regresa al motor 2.5D anterior para los 3 estilos de comic.

## Como se hace (pasos)
1. Idea del usuario -> tema. Si no hay, usa la biblioteca propia (`usar_ia=False`) o pide guion con IA
   (`usar_ia=True`; Gemini de config.json; si falla, cae a la biblioteca).
2. Guion: 4 tiempos (gancho/regla, ejemplo, problema, giro), 8-14 escenas de 1.5-3 s, 1-2 lineas de
   dialogo por escena (max ~8 palabras), actores de 2 en 2 y el elenco completo a lo largo de la historia.
3. Voz: edge-tts gratis; cada personaje tiene su propia voz (`video_viral_pro.VOCES_PERSONAJES`),
   el narrador usa la voz base (energia / narrador / chafita / mujer).
4. Render: `historias_animadas.generar_historia_animada(estilo, tema, duracion, voz, musica, usar_ia,
   config_ia, guion, visual="comic")`.
5. Revisar sin gastar render: `preview=N` exporta PNGs de prueba (sin voz ni video) a
   %LOCALAPPDATA%/MACRA/historias/previews para revisar encuadre, globos y expresiones.
6. Video real desde el agente: `crear_video_macra {"modo":"historia","estilo":"roblox_pueblo","idea":"...","duracion":25,"visual":"comic"}`
   (confirma antes; en esta PC van ~20-25 s de render por cada 10 s de video).

## Reglas de contenido
- Originalidad total: NO copies nombres, personajes, arte, logos ni guiones de otros creadores o kits;
  inspirate solo en el formato (storytime en primera persona, elenco rotativo, gancho + giro, dialogos
  con voces distintas, estilo comic 2D).
- Humor mexicano limpio; terror suave; nada sexual con menores; nada de violencia real.
- PGAMPLEYS y MACRA GAMER siempre distintos; el crush original de MACRA es LUNA; todos con nombre
  distinto y saliendo en los videos.
- Todo gratis, sin cuentas ni paywalls.

## Archivos del motor (para mejorarlo)
- `C:/MACRA/ha_comic.py` fachada (es_comic, crear_fondo_comic, dibujar_personaje_comic, dibujar_overlay_comic, texto_comic).
- `C:/MACRA/ha_comic_base.py` fuentes, texto con contorno, degradados, oscurecer colores.
- `C:/MACRA/ha_comic_fondos.py` fondos planos por estilo/lugar (`crear_fondo_comic`).
- `C:/MACRA/ha_comic_pj.py` personajes articulados, expresiones, boca al hablar, variante Minecraft (`dibujar_personaje_comic`).
- `C:/MACRA/ha_comic_ui.py` globos con colita y nombre, trama, marcas, lineas de velocidad, estallidos.
- `C:/MACRA/historias_animadas.py` guion, voces, camaras, render (`visual="comic"`).

## Herramientas del agente para esta skill
- `listar_skills {"buscar":"pueblo"}`, `leer_archivo`, `buscar_en_codigo`, `editar_archivo`.
- `crear_video_macra {"modo":"historia", ...}`.
- `ejecutar_comando` con `python -X utf8 <script en C:/MACRA>` para previews o pruebas (el usuario confirma).
