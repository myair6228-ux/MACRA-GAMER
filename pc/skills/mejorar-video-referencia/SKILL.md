---
name: mejorar-video-referencia
description: Analiza un video de referencia (YouTube/TikTok o archivo local) con yt-dlp + ffmpeg + vision IA, saca su formato (ritmo, encuadres, colores, textos) y mejora el motor de videos de MACRA sin copiar arte ni contenido ajeno.
---
# Skill: Mejorar los videos de MACRA a partir de un video de referencia

Objetivo: que los videos de MACRA se vean y se sientan como el formato que le gusta al usuario
(ritmo, estilo visual, edicion, encuadres, tipo de letra, globos) usando SOLO arte y codigo propios.
La referencia se usa para ENTENDER el formato, nunca para copiar su arte, voces, personajes ni guion.

## Pasos
1. Sacar fotogramas: `extraer_fotogramas_video {"video":"<URL o ruta local>","cada":2,"max":8}`.
   - Si es URL, descarga con yt-dlp (paquete del venv) a C:/MACRA/capturas/_ref_videos/.
   - ffmpeg exporta JPGs a C:/MACRA/capturas/ref_frames/<carpeta>/frame_01.jpg, frame_02.jpg...
   - `cada` = segundos entre fotogramas (2-3 sirve para ver escenas); `max` hasta 16.
2. Ver los fotogramas con `ver_imagen {"ruta":".../frame_01.jpg","pregunta":"..."}`.
   Pregunta por: estilo de trazo (grosor, color), paleta, proporcion de personajes, ojos/boca,
   tipo de fondo (plano, garabatos, detalle), textos y tipo de letra, globos de dialogo, composicion,
   ritmo de cortes y que emocion transmite. Repite con 3-6 fotogramas distintos.
   - Si la vision de Gemini falla, el agente usa el respaldo gratis de Pollinations automaticamente.
3. Escribir un diagnostico corto: 6-10 puntos accionables (ej.: "contorno mas grueso", "fondo plano
   de 1 color con garabatos", "globos con etiqueta de nombre", "corte cada 1.8 s", "subtitulo de 1 palabra",
   "marca de emocion !!" junto a la cabeza).
4. Mapear cada punto al archivo del motor MACRA que le toca:
   - Paleta, fondos, garabatos, medios tonos -> `ha_comic_fondos.py` / `ha_comic_base.py`.
   - Personajes, proporciones, ojos, expresiones, boca, ropa, variante pixel -> `ha_comic_pj.py`.
   - Globos, etiqueta de nombre, marcas de emocion, lineas de velocidad, estallidos, trama -> `ha_comic_ui.py`.
   - Ritmo, camaras, subtitulos, onomatopeyas, banner/titulo, render -> `historias_animadas.py`.
5. Editar con `editar_archivo` (cambios chicos y exactos) o `escribir_archivo` (reescritura completa).
   El sistema corre py_compile solo despues de cada cambio en .py: si marca ERROR DE SINTAXIS, corregir
   antes de seguir.
6. Probar barato: previews PNG (`preview=6..8`) y comparar contra los fotogramas; luego un render corto
   real con `crear_video_macra {"modo":"historia","estilo":"...","idea":"...","duracion":20}`.
7. Reportar al usuario: que se cambio, en que archivo, evidencia (py_compile, previews, video) y que
   NO se copio de la referencia.

## Limites honestos
- No se "supera" a otro modelo de IA por decreto: se mejora el formato, el motor y el flujo de trabajo.
- No copies codigo, arte, logos, nombres, personajes, voces ni guiones de los videos de referencia;
  inspírate solo en el formato.
- No toques `C:/MACRA/android`, `release/` ni el APK; no instales programas en el sistema sin permiso.
- Analizar el estilo (formato) es valido; reutilizar imagenes, voces o guiones ajenos no lo es.
- Todo gratis: Pollinations (texto/vision de respaldo), edge-tts, ffmpeg, yt-dlp y el motor propio de MACRA.
