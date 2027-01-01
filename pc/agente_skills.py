"""
agente_skills.py - MACRA Code 2.0: agente local tipo Claude Code para MACRA (v3)
Creador: Yosef Martinez
Que hace:
- Bucle de hasta 24 pasos: PLANEAR (plan) -> ejecutar 1-4 herramientas -> VERIFICAR (py_compile
  automatico en .py) -> RESUMEN final. Repara JSON roto/cortado de modelos chicos.
- IA: usa el proveedor configurado (Gemini/Anthropic/OpenAI con API key) y si falla o no hay key
  cae al respaldo GRATIS de Pollinations texto (sin cuenta, sin pagar).
- Herramientas: leer_skill, listar_skills, listar_archivos, leer_archivo, buscar_en_codigo,
  escribir_archivo, editar_archivo (reemplazo exacto), ejecutar_comando, ver_imagen (con respaldo
  gratis de vision), extraer_fotogramas_video (yt-dlp + ffmpeg), crear_video_macra (codigo /
  personajes / historia animada) y respuesta_final.
- Seguridad: solo lee/escribe/ejecuta dentro de C:/MACRA y tu carpeta de After Effects; pregunta
  '¿Lo hago bro?' antes de escribir archivos, correr comandos o renderizar; bloquea comandos
  destructivos; nunca toca android/, release/ ni el APK.
Honesto: no es "un modelo mas inteligente que Claude"; es un agente gratis con plan, herramientas,
verificacion y skills propias.
"""

import os
import re
import sys
import json
import time
import shutil
import zipfile
import subprocess
import urllib.request
import urllib.error
from pathlib import Path

CARPETA_MACRA = Path("C:/MACRA").resolve()
CARPETA_SKILLS = CARPETA_MACRA / "skills"

COMANDOS_BLOQUEADOS = (
    "format ", "del ", "erase ", "rmdir ", "rd ", "remove-item",
    "shutdown", "reg ", "net user", "diskpart", "taskkill", "rm -rf",
    "cipher ", "bcdedit",
)

SKILLS_DEFAULT_MD = {
    "programador-macra": """---
name: programador-macra
description: Lee, diagnostica y edita de forma segura los archivos Python de MACRA en C:/MACRA.
---
# Skill: Programador MACRA
1. Usa `listar_archivos` o `buscar_en_codigo` para ubicar el archivo exacto.
2. Usa `leer_archivo` antes de proponer cambios.
3. Si debes modificar o crear un archivo, usa `escribir_archivo` con código completo y limpio.
4. Explica en español claro qué cambiaste y por qué.
""",
    "creador-youtube-shorts": """---
name: creador-youtube-shorts
description: Optimiza ganchos de 3 segundos, títulos de alto CTR, descripciones SEO y hashtags para YouTube Shorts, TikTok y Reels.
---
# Skill: Creador de YouTube Shorts / TikTok
1. El gancho de los primeros 2-3 segundos debe generar curiosidad inmediata.
2. Evita silencios iniciales.
3. Títulos cortos (< 70 caracteres) con emoción o pregunta, incluyendo `#Shorts` si es para YouTube Shorts.
4. Si Yosef pide guardar un guion o archivo SEO, guárdalo en `C:/MACRA/archivos/`.
""",
    "editor-after-effects": """---
name: editor-after-effects
description: Genera scripts oficiales ExtendScript (.jsx) en sintaxis ES3 para Adobe After Effects dentro de C:/MACRA/scripts_ae.
---
# Skill: Editor After Effects (.jsx)
1. Usa SOLO sintaxis ES3 (`var`, NUNCA `let`, `const`, ni `=>`).
2. Envuelve siempre en `app.beginUndoGroup("MACRA"); ... app.endUndoGroup();`.
3. Usa barras `/` en rutas `new File("C:/...")`.
4. Guarda los scripts dentro de `C:/MACRA/scripts_ae/` usando `escribir_archivo`.
""",
    "guionista-free-fire": """---
name: guionista-free-fire
description: Escribe guiones cortos estilo comedia Chafita y Andresito en Free Fire con diálogos rápidos y subtítulos de 3 palabras.
---
# Skill: Guionista Free Fire (Estilo Chafita)
1. Empieza con gancho rápido del NARRADOR ("¿Qué pasaría si...?").
2. Alterna diálogos cortos (máx 12 palabras) entre `NARRADOR:`, `PGAMPLEYS:`, `MACRA_GAMER:` y `CHICA:`.
3. Mantén ritmo ágil y conflicto claro entre escenas (Día 1, Día 2, Día 3).
""",
}


def inicializar_skills():
    CARPETA_SKILLS.mkdir(parents=True, exist_ok=True)
    for carpeta_nom, contenido in SKILLS_DEFAULT_MD.items():
        d = CARPETA_SKILLS / carpeta_nom
        d.mkdir(parents=True, exist_ok=True)
        ruta_md = d / "SKILL.md"
        if not ruta_md.exists():
            with open(ruta_md, "w", encoding="utf-8") as f:
                f.write(contenido.strip() + "\n")


inicializar_skills_claude = inicializar_skills


def _parsear_frontmatter(texto):
    nombre, desc = "", ""
    m = re.match(r"^---\s*\n(.*?)\n---", texto, re.DOTALL)
    if m:
        bloque = m.group(1)
        mn = re.search(r"^name:\s*(.+)$", bloque, re.MULTILINE)
        md = re.search(r"^description:\s*(.+)$", bloque, re.MULTILINE)
        if mn:
            nombre = mn.group(1).strip().strip('"').strip("'")
        if md:
            desc = md.group(1).strip().strip('"').strip("'")
    return nombre, desc


def listar_todas_las_skills():
    inicializar_skills()
    encontradas = []
    vistos = set()

    for ruta_md in sorted(CARPETA_SKILLS.rglob("SKILL.md")):
        try:
            with open(ruta_md, "r", encoding="utf-8", errors="replace") as f:
                txt = f.read(2500)
            nom, desc = _parsear_frontmatter(txt)
            nom = nom or ruta_md.parent.name
            if not desc:
                lineas = [l.strip("# ").strip() for l in txt.splitlines() if l.strip() and not l.startswith("---")]
                desc = lineas[0][:120] if lineas else "Agent Skill de MACRA"
            if nom not in vistos:
                vistos.add(nom)
                encontradas.append({"name": nom, "description": desc, "ruta": str(ruta_md), "tipo": "SKILL.md"})
        except Exception:
            pass

    for ruta_js in sorted(CARPETA_SKILLS.glob("*.json")):
        try:
            with open(ruta_js, "r", encoding="utf-8-sig") as f:
                d = json.load(f)
            nom = d.get("nombre") or ruta_js.stem
            desc = d.get("descripcion") or "Skill JSON de MACRA"
            if nom not in vistos:
                vistos.add(nom)
                encontradas.append({"name": nom, "description": desc, "ruta": str(ruta_js), "tipo": "json"})
        except Exception:
            pass

    # --- Carpetas de skill elegidas por Yosef (config.json -> skills_carpetas) ---
    try:
        with open(CARPETA_MACRA / "config.json", "r", encoding="utf-8-sig") as f:
            _cfg_sk = json.load(f)
        _carpetas_extra = _cfg_sk.get("skills_carpetas") or []
    except Exception:
        _carpetas_extra = []
    for _extra in _carpetas_extra:
        try:
            _base = Path(_extra)
            if not _base.exists():
                continue
            _mds = [_base / "SKILL.md"] if (_base / "SKILL.md").is_file() else sorted(_base.rglob("SKILL.md"))
            for ruta_md in _mds:
                try:
                    with open(ruta_md, "r", encoding="utf-8", errors="replace") as f:
                        txt = f.read(2500)
                    nom, desc = _parsear_frontmatter(txt)
                    nom = nom or ruta_md.parent.name
                    if not desc:
                        lineas = [l.strip("# ").strip() for l in txt.splitlines() if l.strip() and not l.startswith("---")]
                        desc = lineas[0][:120] if lineas else "Agent Skill de MACRA"
                    if nom not in vistos:
                        vistos.add(nom)
                        encontradas.append({"name": nom, "description": desc, "ruta": str(ruta_md), "tipo": "SKILL.md"})
                except Exception:
                    pass
            for ruta_js in sorted(_base.glob("*.json")):
                try:
                    with open(ruta_js, "r", encoding="utf-8-sig") as f:
                        d = json.load(f)
                    nom = d.get("nombre") or ruta_js.stem
                    desc = d.get("descripcion") or "Skill JSON de MACRA"
                    if nom not in vistos:
                        vistos.add(nom)
                        encontradas.append({"name": nom, "description": desc, "ruta": str(ruta_js), "tipo": "json"})
                except Exception:
                    pass
        except Exception:
            pass
    return encontradas


def instalar_skill_desde_local(ruta_origen, confirmar_fn=None, log_fn=None, progreso_fn=None):
    CARPETA_SKILLS.mkdir(parents=True, exist_ok=True)
    p = Path(str(ruta_origen).strip().strip('"')).resolve()
    if not p.exists():
        return False, f"No existe la ruta: {p}"
    if p == CARPETA_SKILLS or CARPETA_SKILLS in p.parents:
        return True, f"Esas skills ya están dentro de {CARPETA_SKILLS}."
    if confirmar_fn and not confirmar_fn(f"Instalar Skill(s) desde:\n{p}\ndentro de {CARPETA_SKILLS}"):
        return False, "Cancelado por Yosef."

    try:
        if p.is_file() and p.suffix.lower() == ".md":
            with open(p, "r", encoding="utf-8", errors="replace") as f:
                txt = f.read()
            nom, _ = _parsear_frontmatter(txt)
            nom_carp = re.sub(r"[^a-zA-Z0-9_-]", "_", nom or (p.parent.name if p.name.upper() == "SKILL.MD" else p.stem))
            dest_dir = CARPETA_SKILLS / nom_carp
            dest_dir.mkdir(parents=True, exist_ok=True)
            with open(dest_dir / "SKILL.md", "w", encoding="utf-8") as f:
                f.write(txt)
            if log_fn:
                log_fn(f"SKILL LOCAL (.md) INSTALADA: {nom_carp}")
            return True, f"✅ Skill '{nom_carp}' instalada en {dest_dir}"

        if p.is_file() and p.suffix.lower() == ".json":
            shutil.copy2(p, CARPETA_SKILLS / p.name)
            return True, f"✅ Skill JSON '{p.name}' instalada en {CARPETA_SKILLS}"

        if p.is_file() and p.suffix.lower() == ".zip":
            tmp_ext = Path("C:/MACRA/capturas/_tmp_skill_zip")
            if tmp_ext.exists():
                shutil.rmtree(tmp_ext, ignore_errors=True)
            with zipfile.ZipFile(p, "r") as zf:
                zf.extractall(tmp_ext)
            instaladas = 0
            for sk in tmp_ext.rglob("SKILL.md"):
                carp_o = sk.parent
                nom_sk = re.sub(r"[^a-zA-Z0-9_-]", "_", carp_o.name)
                dest = CARPETA_SKILLS / nom_sk
                if dest.exists():
                    shutil.rmtree(dest, ignore_errors=True)
                shutil.copytree(carp_o, dest)
                instaladas += 1
            if instaladas == 0:
                for js in tmp_ext.rglob("*.json"):
                    shutil.copy2(js, CARPETA_SKILLS / js.name)
                    instaladas += 1
            shutil.rmtree(tmp_ext, ignore_errors=True)
            return (True, f"✅ Se instalaron {instaladas} Skill(s) desde '{p.name}'.") if instaladas else (False, "El .zip no traía SKILL.md ni .json.")

        if p.is_dir():
            instaladas = 0
            for sk in p.rglob("SKILL.md"):
                carp_o = sk.parent
                nom_sk = re.sub(r"[^a-zA-Z0-9_-]", "_", carp_o.name)
                dest = CARPETA_SKILLS / nom_sk
                if dest.exists():
                    shutil.rmtree(dest, ignore_errors=True)
                shutil.copytree(carp_o, dest)
                instaladas += 1
            if instaladas == 0:
                for md in p.glob("*.md"):
                    with open(md, "r", encoding="utf-8", errors="replace") as f:
                        txt = f.read()
                    nom, _ = _parsear_frontmatter(txt)
                    nom_c = re.sub(r"[^a-zA-Z0-9_-]", "_", nom or md.stem)
                    d_out = CARPETA_SKILLS / nom_c
                    d_out.mkdir(parents=True, exist_ok=True)
                    with open(d_out / "SKILL.md", "w", encoding="utf-8") as fw:
                        fw.write(txt)
                    instaladas += 1
            if instaladas == 0:
                for js in p.glob("*.json"):
                    shutil.copy2(js, CARPETA_SKILLS / js.name)
                    instaladas += 1
            return (True, f"✅ Se instalaron {instaladas} Skill(s) desde '{p.name}'.") if instaladas else (False, f"No encontré SKILL.md ni .json en '{p}'.")

        return False, "Formato no soportado."
    except Exception as e:
        return False, f"Error instalando skill local: {e}"


def instalar_skill_desde_github(url, confirmar_fn=None, log_fn=None, progreso_fn=None):
    url = str(url or "").strip()
    if not url.startswith(("http://", "https://")):
        return False, "La URL debe empezar con http:// o https://"
    if confirmar_fn and not confirmar_fn(f"Descargar e instalar Agent Skills desde:\n{url}\ndentro de C:/MACRA/skills/"):
        return False, "Cancelado por Yosef."

    CARPETA_SKILLS.mkdir(parents=True, exist_ok=True)
    try:
        if url.lower().endswith(".md"):
            if "github.com/" in url and "/blob/" in url:
                url = url.replace("github.com/", "raw.githubusercontent.com/").replace("/blob/", "/")
            req = urllib.request.Request(url, headers={"User-Agent": "MACRA-AgentSkills"})
            with urllib.request.urlopen(req, timeout=25) as r:
                txt = r.read().decode("utf-8", errors="replace")
            nom, _ = _parsear_frontmatter(txt)
            nom_carp = re.sub(r"[^a-zA-Z0-9_-]", "_", nom or f"skill_{int(time.time())}")
            dest_dir = CARPETA_SKILLS / nom_carp
            dest_dir.mkdir(parents=True, exist_ok=True)
            with open(dest_dir / "SKILL.md", "w", encoding="utf-8") as f:
                f.write(txt)
            return True, f"✅ Skill '{nom_carp}' instalada en {dest_dir}"

        repo_base = url.rstrip("/")
        if repo_base.endswith(".git"):
            repo_base = repo_base[:-4]
        partes = repo_base.split("github.com/")[-1].split("/")
        if len(partes) < 2:
            return False, "Usa un link válido de GitHub."
        owner, repo = partes[0], partes[1]

        ruta_zip = Path("C:/MACRA/capturas/_tmp_skill_repo.zip")
        descargado = False
        for rama in ("main", "master"):
            zip_url = f"https://github.com/{owner}/{repo}/archive/refs/heads/{rama}.zip"
            try:
                if progreso_fn:
                    progreso_fn(f"⬇️ Descargando repo {owner}/{repo} ({rama})...")
                req = urllib.request.Request(zip_url, headers={"User-Agent": "MACRA-AgentSkills"})
                with urllib.request.urlopen(req, timeout=40) as resp, open(ruta_zip, "wb") as out:
                    shutil.copyfileobj(resp, out)
                descargado = True
                break
            except Exception:
                continue

        if not descargado:
            return False, "No pude descargar el repositorio de GitHub."

        tmp_ext = Path("C:/MACRA/capturas/_tmp_skill_ext")
        if tmp_ext.exists():
            shutil.rmtree(tmp_ext, ignore_errors=True)
        with zipfile.ZipFile(ruta_zip, "r") as zf:
            zf.extractall(tmp_ext)

        instaladas = 0
        for sk in tmp_ext.rglob("SKILL.md"):
            carp_origen = sk.parent
            nombre_sk = re.sub(r"[^a-zA-Z0-9_-]", "_", carp_origen.name)
            dest = CARPETA_SKILLS / nombre_sk
            if dest.exists():
                shutil.rmtree(dest, ignore_errors=True)
            shutil.copytree(carp_origen, dest)
            instaladas += 1

        shutil.rmtree(tmp_ext, ignore_errors=True)
        if ruta_zip.exists():
            ruta_zip.unlink()

        if instaladas == 0:
            return False, "El repositorio no traía archivos SKILL.md."
        if log_fn:
            log_fn(f"SKILLS GITHUB INSTALADAS ({instaladas}): {owner}/{repo}")
        return True, f"✅ Se instalaron {instaladas} Skill(s) de {owner}/{repo} en {CARPETA_SKILLS}"
    except Exception as e:
        return False, f"Error instalando skill: {e}"


# ==============================================================================
# HERRAMIENTAS DE EJECUCIÓN REAL (MACRA CODE 2.0 - agente local gratuito)
# ==============================================================================

def _ruta_permitida(ruta, carpeta_ae=""):
    try:
        r = Path(ruta)
        if not r.is_absolute():
            r = CARPETA_MACRA / r
        r = r.resolve()
        permitidas = [CARPETA_MACRA]
        if carpeta_ae and str(carpeta_ae).strip():
            permitidas.append(Path(carpeta_ae).resolve())
        for base in permitidas:
            if r == base or base in r.parents:
                return True, r
        return False, r
    except Exception:
        return False, Path(str(ruta))


def _recortar(txt, n):
    s = str(txt or "")
    if len(s) <= n:
        return s
    return s[:n] + f"\n... (recortado; el texto completo mide {len(s)} caracteres)"


def _arg(args, *nombres, default=None):
    """Saca el primer argumento presente entre varios alias (los modelos cambian nombres)."""
    if not isinstance(args, dict):
        return default
    for n in nombres:
        if n in args and args[n] is not None:
            return args[n]
    return default


def _ffmpeg_exe():
    p = shutil.which("ffmpeg")
    if p:
        return p
    for cand in (Path.home() / "AppData/Local/Microsoft/WinGet/Links/ffmpeg.exe",
                 Path("C:/ffmpeg/bin/ffmpeg.exe"), Path("C:/MACRA/tools/ffmpeg/bin/ffmpeg.exe")):
        if cand.exists():
            return str(cand)
    return ""


def _leer_skill_completa(sk):
    """Lee SKILL.md y lista sus carpetas extras (references/, assets/, scripts/) para que el agente pueda leerlas."""
    ruta_sk = Path(sk["ruta"])
    carp_sk = ruta_sk.parent
    with open(ruta_sk, "r", encoding="utf-8", errors="replace") as f:
        contenido = f.read(10000)

    extras = []
    if ruta_sk.name.upper() == "SKILL.MD":
        for sub in sorted(carp_sk.rglob("*")):
            if sub.is_file() and sub != ruta_sk:
                extras.append(str(sub).replace("\\", "/"))

    bloque_extras = ""
    if extras:
        bloque_extras = "\n\nArchivos adicionales dentro de esta Skill (puedes leerlos con `leer_archivo`):\n" + "\n".join(extras[:30])
    return f"--- SKILL {sk['name']} (carpeta: {str(carp_sk).replace(chr(92), '/')}) ---\n{contenido}{bloque_extras}"


def _verificar_py(r_path):
    """Revisa sintaxis con py_compile despues de escribir/editar un .py (verificacion automatica)."""
    try:
        import py_compile
        py_compile.compile(str(r_path), doraise=True)
        return "VERIFICACIÓN py_compile: OK (sintaxis correcta)."
    except Exception as e:
        return "VERIFICACIÓN py_compile: ERROR DE SINTAXIS -> " + _recortar(str(e), 600) + " (corrige el archivo antes de terminar)."


def _ver_imagen_pollinations(r_path, pregunta, timeout=100):
    """Respaldo gratis de vision con Pollinations (por si Gemini no tiene cupo). Devuelve texto o ''."""
    try:
        import base64
        ext = r_path.suffix.lower()
        mime = "image/png" if ext == ".png" else ("image/webp" if ext == ".webp" else "image/jpeg")
        b64 = base64.b64encode(r_path.read_bytes()).decode("ascii")
        payload = {
            "model": "openai",
            "temperature": 0.2,
            "messages": [{"role": "user", "content": [
                {"type": "text", "text": str(pregunta)},
                {"type": "image_url", "image_url": {"url": f"data:{mime};base64,{b64}"}},
            ]}],
        }
        req = urllib.request.Request("https://text.pollinations.ai/openai",
                                     data=json.dumps(payload).encode("utf-8"),
                                     headers={"Content-Type": "application/json", "User-Agent": "MACRA-GAMER/PC"})
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = json.loads(resp.read().decode("utf-8", errors="replace"))
        txt = (data.get("choices") or [{}])[0].get("message", {}).get("content", "") or ""
        return txt.strip()
    except Exception:
        return ""


def _extraer_fotogramas(args, carpeta_ae, confirmar_fn, log_fn):
    video = str(_arg(args, "video", "ruta", "url", "archivo", default="") or "").strip()
    if not video:
        return "Falta 'video' (ruta local o URL de YouTube, TikTok, etc.)."
    try:
        cada = max(0.25, float(_arg(args, "cada", "cada_segundos", "intervalo", default=2.0)))
    except Exception:
        cada = 2.0
    try:
        max_f = max(1, min(16, int(_arg(args, "max", "maximo", "cantidad", default=8))))
    except Exception:
        max_f = 8
    ff = _ffmpeg_exe()
    if not ff:
        return "No encontré ffmpeg en esta PC."
    carpeta_tmp = CARPETA_MACRA / "capturas" / "_ref_videos"
    carpeta_tmp.mkdir(parents=True, exist_ok=True)
    es_url = video.lower().startswith(("http://", "https://"))
    if es_url:
        if confirmar_fn and not confirmar_fn(f"Descargar video de referencia (solo para analizar su estilo):\n{video}"):
            return "Cancelado por Yosef."
        clave = re.sub(r"[^a-zA-Z0-9]+", "_", video)[-24:].strip("_") or "ref"
        pref = carpeta_tmp / f"ref_{clave}"
        cmd = [sys.executable, "-m", "yt_dlp", "--no-playlist", "-f",
               "bv*[height<=720]+ba/b[height<=720]/b", "--merge-output-format", "mp4",
               "-o", str(pref) + ".%(ext)s", "--force-overwrites", video]
        try:
            res = subprocess.run(cmd, capture_output=True, text=True, errors="replace", timeout=420)
        except Exception as e:
            return f"No pude descargar el video de referencia: {e}"
        cands = sorted([c for c in carpeta_tmp.glob(f"ref_{clave}*")
                        if c.suffix.lower() in (".mp4", ".webm", ".mkv", ".mov")],
                       key=lambda p: p.stat().st_mtime, reverse=True)
        if not cands:
            return "No pude descargar el video (yt-dlp): " + _recortar((res.stderr or res.stdout or ""), 700)
        ruta_v = cands[0]
    else:
        r = Path(video)
        if not r.is_absolute():
            r = CARPETA_MACRA / r
        if not r.is_file():
            return f"No existe el video: {video}"
        ruta_v = r
    try:
        slug = re.sub(r"[^a-zA-Z0-9]+", "_", ruta_v.stem)[:24] or "video"
        dir_out = CARPETA_MACRA / "capturas" / "ref_frames" / f"{slug}_{int(time.time())}"
        dir_out.mkdir(parents=True, exist_ok=True)
        cmd = [ff, "-y", "-hide_banner", "-loglevel", "error"]
        try:
            inicio = max(0.0, float(_arg(args, "inicio", "desde", default=0.0)))
        except Exception:
            inicio = 0.0
        if inicio > 0:
            cmd += ["-ss", str(inicio)]
        cmd += ["-i", str(ruta_v), "-vf", f"fps=1/{cada:g},scale=480:-2", "-frames:v", str(max_f),
                "-q:v", "3", str(dir_out / "frame_%02d.jpg")]
        res2 = subprocess.run(cmd, capture_output=True, text=True, errors="replace", timeout=240)
        frames = sorted(dir_out.glob("frame_*.jpg"))
        if log_fn:
            log_fn(f"MACRA-AGENT FOTOGRAMAS: {ruta_v} -> {len(frames)} en {dir_out}")
        if not frames:
            return "ffmpeg no sacó fotogramas: " + _recortar((res2.stderr or res2.stdout or ""), 500)
        lineas = [f"Fotogramas extraídos ({len(frames)}) en {str(dir_out).replace(chr(92), '/')}:"]
        for fr in frames:
            lineas.append(str(fr).replace("\\", "/"))
        lineas.append("Ahora usa ver_imagen con cada ruta para analizar el estilo (colores, trazos, personajes, textos).")
        return "\n".join(lineas)
    except Exception as e:
        return f"Error extrayendo fotogramas: {e}"


def _ejecutar_tool(tool, args, config, confirmar_fn, log_fn, progreso_fn, detener_event):
    carpeta_ae = (config or {}).get("carpeta_ae", "")
    if not isinstance(args, dict):
        args = {}
    try:
        return _ejecutar_tool_int(tool, args, config, carpeta_ae, confirmar_fn, log_fn, progreso_fn, detener_event)
    except Exception as e:
        return f"ERROR en {tool}: {type(e).__name__}: {e}"


def _ejecutar_tool_int(tool, args, config, carpeta_ae, confirmar_fn, log_fn, progreso_fn, detener_event):
    if tool == "leer_skill":
        nombre = str(_arg(args, "nombre", "name", "skill", default="")).lower().strip()
        for sk in listar_todas_las_skills():
            if nombre and (nombre in sk["name"].lower() or nombre in Path(sk["ruta"]).parent.name.lower()):
                return _leer_skill_completa(sk)
        return f"No encontré la skill '{nombre}'. Usa listar_skills para ver las disponibles."

    elif tool == "listar_skills":
        q = str(_arg(args, "buscar", "texto", "q", default="") or "").lower().strip()
        out = []
        for sk in listar_todas_las_skills():
            if q and q not in sk["name"].lower() and q not in sk["description"].lower():
                continue
            out.append(f"- {sk['name']}: {sk['description']}")
        return "\n".join(out[:70]) or "Sin skills que coincidan."

    elif tool == "listar_archivos":
        carp = _arg(args, "carpeta", "ruta", "path", default="C:/MACRA")
        ok, r = _ruta_permitida(carp, carpeta_ae)
        if not ok or not r.is_dir():
            return f"Carpeta no permitida o no existe: {carp}"
        lista = []
        for root, dirs, files in os.walk(r):
            dirs[:] = [d for d in dirs if d not in ("venv", "node_modules", "__pycache__", ".git", "capturas", "videos_creados")]
            for f in files:
                lista.append(os.path.join(root, f).replace("\\", "/"))
            if len(lista) >= 120:
                break
        return "\n".join(lista[:120]) or "(Carpeta vacía)"

    elif tool == "leer_archivo":
        ruta = str(_arg(args, "ruta", "archivo", "path", default=""))
        ok, r = _ruta_permitida(ruta, carpeta_ae)
        if not ok or not r.is_file():
            return f"Acceso denegado o no existe: {ruta}"
        with open(r, "r", encoding="utf-8", errors="replace") as f:
            texto = f.read(60000)
        lineas = texto.splitlines()
        try:
            inicio = max(1, int(_arg(args, "inicio", "desde_linea", default=1)))
        except Exception:
            inicio = 1
        try:
            limite = int(_arg(args, "limite", "lineas", default=0))
        except Exception:
            limite = 0
        if inicio > 1 or limite > 0:
            fin = (inicio - 1 + limite) if limite > 0 else len(lineas)
            sel = lineas[inicio - 1:fin]
            texto = "\n".join(f"{inicio + k}: {l}" for k, l in enumerate(sel))
            texto = f"(líneas {inicio}-{min(len(lineas), fin)} de {len(lineas)})\n" + texto
        elif len(texto) > 15000:
            texto = texto[:15000] + f"\n... (archivo recortado; mide {len(texto)} caracteres; usa inicio/limite para ver más)"
        if log_fn:
            log_fn(f"MACRA-AGENT LEER: {r}")
        return texto

    elif tool == "buscar_en_codigo":
        patron = str(_arg(args, "texto", "patron", "query", "buscar", default="")).lower().strip()
        if not patron:
            return "Falta 'texto' a buscar."
        hits = []
        for ext in ("*.py", "*.ts", "*.tsx", "*.js", "*.jsx", "*.md", "*.json"):
            for arc in CARPETA_MACRA.rglob(ext):
                if any(ig in arc.parts for ig in ("venv", "node_modules", "__pycache__", ".git", "github_repo", "capturas")):
                    continue
                try:
                    with open(arc, "r", encoding="utf-8", errors="replace") as f:
                        for num, linea in enumerate(f, 1):
                            if patron in linea.lower():
                                hits.append(f"{str(arc).replace(chr(92), '/')}:{num}: {linea.strip()[:220]}")
                except Exception:
                    pass
                if len(hits) >= 45:
                    break
            if len(hits) >= 45:
                break
        return "\n".join(hits[:45]) or "Sin coincidencias."

    elif tool == "escribir_archivo":
        ruta = str(_arg(args, "ruta", "archivo", "path", default=""))
        contenido = str(_arg(args, "contenido", "texto", "codigo", "content", default=""))
        ok, r = _ruta_permitida(ruta, carpeta_ae)
        if not ok:
            return f"BLOQUEADO: Solo puedo escribir dentro de C:/MACRA o tu carpeta AE ({ruta})."
        if confirmar_fn and not confirmar_fn(f"Crear/modificar archivo:\n{r}\n({len(contenido)} caracteres)"):
            return "Cancelado por Yosef."
        r.parent.mkdir(parents=True, exist_ok=True)
        with open(r, "w", encoding="utf-8", newline="") as f:
            f.write(contenido)
        if log_fn:
            log_fn(f"MACRA-AGENT ESCRIBIR: {r}")
        return f"OK: Archivo guardado en {str(r).replace(chr(92), '/')} ({len(contenido)} caracteres)."

    elif tool == "editar_archivo":
        ruta = str(_arg(args, "ruta", "archivo", "path", default=""))
        buscar = _arg(args, "buscar", "old", "old_string", "oldString", "texto_original", "original", default=None)
        reemplazar = _arg(args, "reemplazar", "new", "new_string", "newString", "texto_nuevo", "nuevo", default=None)
        if buscar is None or reemplazar is None:
            return "Faltan 'buscar' y 'reemplazar' (reemplazo exacto de texto)."
        buscar = str(buscar)
        reemplazar = str(reemplazar)
        if buscar == reemplazar:
            return "Nada que cambiar: 'buscar' y 'reemplazar' son iguales."
        ok, r = _ruta_permitida(ruta, carpeta_ae)
        if not ok or not r.is_file():
            return f"Acceso denegado o no existe: {ruta}"
        with open(r, "r", encoding="utf-8", errors="replace", newline="") as f:
            txt = f.read()
        n = txt.count(buscar)
        if n == 0:
            return "NO ENCONTRADO: el texto de 'buscar' no aparece exacto en el archivo. Usa leer_archivo y copia el texto tal cual (incluidos espacios)."
        todas = bool(_arg(args, "todas", "replaceAll", "replace_all", "todos", default=False))
        if n > 1 and not todas:
            return f"AMBIGUO: 'buscar' aparece {n} veces en {r.name}; agrega más contexto para que sea único o manda todas=true."
        if confirmar_fn and not confirmar_fn(f"Editar archivo:\n{r}\n({n if todas else 1} reemplazo(s) de {len(buscar)} caracteres)"):
            return "Cancelado por Yosef."
        nuevo = txt.replace(buscar, reemplazar) if todas else txt.replace(buscar, reemplazar, 1)
        with open(r, "w", encoding="utf-8", newline="") as f:
            f.write(nuevo)
        if log_fn:
            log_fn(f"MACRA-AGENT EDITAR: {r}")
        return f"OK: Archivo editado ({n if todas else 1} reemplazo(s)) en {str(r).replace(chr(92), '/')}."

    elif tool == "ejecutar_comando":
        cmd = str(_arg(args, "comando", "command", "cmd", default="")).strip()
        cwd_raw = str(_arg(args, "carpeta_trabajo", "carpeta", "cwd", default="C:/MACRA") or "C:/MACRA").strip()
        if not cmd:
            return "Falta 'comando'."
        ok_cwd, r_cwd = _ruta_permitida(cwd_raw, carpeta_ae)
        if not ok_cwd:
            return f"BLOQUEADO: Carpeta de trabajo fuera de C:/MACRA ({cwd_raw})."
        r_cwd.mkdir(parents=True, exist_ok=True)

        low = cmd.lower()
        if any(b in low for b in COMANDOS_BLOQUEADOS):
            return f"BLOQUEADO por seguridad: comando peligroso '{cmd}'."
        if cmd.startswith("python "):
            cmd = f'"{sys.executable}" ' + cmd[7:]
        elif cmd.startswith(".\\venv\\Scripts\\python "):
            cmd = f'"{sys.executable}" ' + cmd[len(".\\venv\\Scripts\\python "):]

        if confirmar_fn and not confirmar_fn(f"Ejecutar comando en {r_cwd}:\n{cmd}"):
            return "Cancelado por Yosef."
        try:
            res = subprocess.run(cmd, shell=True, cwd=str(r_cwd), capture_output=True, text=True, errors="replace", timeout=240)
        except subprocess.TimeoutExpired:
            return "Tiempo límite agotado (240s) ejecutando el comando."
        if log_fn:
            log_fn(f"MACRA-AGENT CMD ({r_cwd}): {cmd}")
        salida = (res.stdout or "") + ("\n[STDERR]: " + res.stderr if res.stderr else "")
        return salida.strip()[:4000] or f"Terminado con código {res.returncode}."

    elif tool == "ver_imagen":
        ruta = str(_arg(args, "ruta", "imagen", "archivo", "path", default=""))
        preg = str(_arg(args, "pregunta", "prompt", "texto",
                         default="Describe qué se ve en esta imagen y si hay algún error visual."))
        ok, r = _ruta_permitida(ruta, carpeta_ae)
        if not ok or not r.is_file():
            return f"No puedo ver esa imagen (no existe o está fuera de C:/MACRA): {ruta}"
        resp = ""
        try:
            import vision
            mime = "image/png" if r.suffix.lower() == ".png" else "image/jpeg"
            resp = vision._llamar_ia_con_imagen(str(r), mime, preg, config, max_tokens=600, temperatura=0.2) or ""
        except Exception as e:
            resp = f"[Aviso Visión IA]: {e}"
        if not resp.strip() or resp.strip().startswith("[Aviso"):
            alt = _ver_imagen_pollinations(r, preg)
            if alt:
                return alt
            return (resp.strip() or "No pude analizar la imagen.") + " (visión Gemini no disponible y el respaldo gratis de Pollinations tampoco respondió)"
        return resp

    elif tool == "extraer_fotogramas_video":
        return _extraer_fotogramas(args, carpeta_ae, confirmar_fn, log_fn)

    elif tool == "crear_video_macra":
        modo = str(_arg(args, "modo", "tipo", default="codigo")).lower().strip()
        idea = str(_arg(args, "idea", "tema", "titulo", "texto", default="Video con MACRA")).strip()
        if modo.startswith("hist") or modo in ("comic", "historia_animada", "cuento"):
            try:
                import historias_animadas as HA
            except Exception as e:
                return f"No pude importar historias_animadas: {e}"
            estilo = HA.normalizar_estilo(_arg(args, "estilo", "style", default="roblox_pueblo"))
            try:
                dur = float(_arg(args, "duracion", "duración", "segundos", default=30))
            except Exception:
                dur = 30.0
            visual = str(_arg(args, "visual", default="comic"))
            usar_ia = bool(_arg(args, "usar_ia", "ia", default=True))
            if confirmar_fn and not confirmar_fn(f"Generar Historia Animada ({estilo}, {dur:.0f}s, visual {visual}):\n{idea}"):
                return "Cancelado por Yosef."
            ruta = HA.generar_historia_animada(
                estilo=estilo, tema=idea or None, duracion=dur, voz=_arg(args, "voz", default=None),
                musica=True, usar_ia=usar_ia, config_ia=config, progreso_fn=progreso_fn, log_fn=log_fn,
                detener_event=detener_event, visual=visual)
            if ruta:
                return f"Video de historia animada creado en: {ruta}"
            return "No se pudo crear el video (revisa el log de arriba)."
        import video_codigo
        if modo.startswith("person") or modo in ("que_pasaria", "personajes"):
            ruta = video_codigo.crear_historia_que_pasaria_si(
                idea, None, None, "", config,
                confirmar_fn=confirmar_fn, log_fn=log_fn, progreso_fn=progreso_fn, detener_event=detener_event
            )
        else:
            ruta = video_codigo.crear_video_motion_graphics_codigo(
                idea, "", config,
                confirmar_fn=confirmar_fn, log_fn=log_fn, progreso_fn=progreso_fn, detener_event=detener_event
            )
        return f"Video creado en: {ruta}" if ruta else "No se pudo crear el video o fue cancelado."

    return f"Herramienta desconocida: {tool}. Usa una de: {', '.join(HERRAMIENTAS)}"


# ==============================================================================
# IA: PROVEEDOR CONFIGURADO + RESPALDO GRATIS (POLLINATIONS TEXTO)
# ==============================================================================

def _ia_pollinations_texto(sistema, mensajes, timeout=80):
    """Respaldo gratis sin API key (Pollinations texto). Devuelve (texto, error)."""
    msgs = [{"role": "system", "content": str(sistema)}]
    for m in list(mensajes or [])[-12:]:
        r = str(m.get("role", "user"))
        c = str(m.get("content", ""))
        msgs.append({"role": "assistant" if r == "assistant" else "user", "content": c[:6000]})
    payload = {"model": "openai", "temperature": 0.35, "private": True, "messages": msgs}
    ultimo = ""
    for intento in range(3):
        try:
            req = urllib.request.Request(
                "https://text.pollinations.ai/openai",
                data=json.dumps(payload).encode("utf-8"),
                headers={"Content-Type": "application/json", "User-Agent": "MACRA-GAMER/PC"},
            )
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                data = json.loads(resp.read().decode("utf-8", errors="replace"))
            txt = ((data.get("choices") or [{}])[0].get("message") or {}).get("content") or ""
            if str(txt).strip():
                return str(txt).strip(), None
            ultimo = "respuesta vacía"
        except urllib.error.HTTPError as e:
            ultimo = f"HTTP {e.code}"
            if e.code in (402, 429, 500, 502, 503, 504):
                time.sleep(6 + intento * 10)
                continue
            break
        except Exception as e:
            ultimo = str(e)
            time.sleep(4 + intento * 6)
    return None, f"Pollinations gratis no respondió ({ultimo})"


def _llamar_ia_proveedor(mensajes, sistema, config):
    """Llama a Gemini / Anthropic / OpenAI con la API key del usuario (si esta configurada)."""
    proveedor = (config or {}).get("ai_provider", "").lower().strip()
    api_key = (config or {}).get("ai_api_key", "").strip()
    if not api_key or not proveedor:
        return None, "Sin API key configurada"

    try:
        if proveedor == "gemini":
            modelo_cfg = (config or {}).get("ai_model") or "gemini-3.6-flash"
            candidatos = []
            for m in [modelo_cfg, "gemini-3.6-flash", "gemini-3.8-flash", "gemini-3.5-flash-lite", "gemini-3.1-flash-lite", "gemini-4-hydrogen"]:
                if m and m not in candidatos:
                    candidatos.append(m)
            payload = {
                "system_instruction": {"parts": [{"text": sistema}]},
                "contents": [{"role": "model" if m["role"] == "assistant" else "user", "parts": [{"text": m["content"]}]} for m in mensajes],
                "generationConfig": {"temperature": 0.25, "maxOutputTokens": 8192}
            }
            ultimo_err = ""
            for modelo in candidatos:
                url = f"https://generativelanguage.googleapis.com/v1beta/models/{modelo}:generateContent?key={api_key}"
                req = urllib.request.Request(url, data=json.dumps(payload).encode("utf-8"), headers={"Content-Type": "application/json"})
                try:
                    with urllib.request.urlopen(req, timeout=50) as resp:
                        data = json.loads(resp.read().decode("utf-8"))
                        partes = data.get("candidates", [{}])[0].get("content", {}).get("parts", [])
                        txt = "".join(p.get("text", "") for p in partes if "text" in p).strip()
                        if txt:
                            return txt, None
                except urllib.error.HTTPError as e:
                    ultimo_err = f"HTTP {e.code} ({modelo})"
                    if e.code in (403, 404, 429, 500, 503):
                        time.sleep(0.6)
                        continue
                    return None, ultimo_err
                except Exception as e:
                    ultimo_err = str(e)
                    time.sleep(0.6)
                    continue
            return None, f"Gemini no respondió ({ultimo_err})"

        elif proveedor == "anthropic":
            req = urllib.request.Request(
                "https://api.anthropic.com/v1/messages",
                data=json.dumps({"model": config.get("ai_model") or "claude-sonnet-5-5", "max_tokens": 3000, "system": sistema, "messages": mensajes}).encode("utf-8"),
                headers={"Content-Type": "application/json", "x-api-key": api_key, "anthropic-version": "2023-06-01"}
            )
            with urllib.request.urlopen(req, timeout=50) as resp:
                return json.loads(resp.read().decode("utf-8"))["content"][0]["text"], None

        elif proveedor == "openai":
            req = urllib.request.Request(
                "https://api.openai.com/v1/chat/completions",
                data=json.dumps({"model": config.get("ai_model") or "gpt-4o-mini", "messages": [{"role": "system", "content": sistema}] + mensajes}).encode("utf-8"),
                headers={"Content-Type": "application/json", "Authorization": f"Bearer {api_key}"}
            )
            with urllib.request.urlopen(req, timeout=50) as resp:
                return json.loads(resp.read().decode("utf-8"))["choices"][0]["message"]["content"], None
    except Exception as e:
        return None, str(e)
    return None, "Sin respuesta."


def _llamar_ia_json_o_texto(mensajes, sistema, config):
    """Primero el proveedor configurado; si falla o no hay key, cae al respaldo gratis (Pollinations)."""
    txt, err = _llamar_ia_proveedor(mensajes, sistema, config)
    if txt:
        return txt, None
    ptxt, perr = _ia_pollinations_texto(sistema, mensajes)
    if ptxt:
        return ptxt, None
    return None, f"{err or 'proveedor sin respuesta'} | respaldo gratis: {perr}"


# ==============================================================================
# REPARACIÓN ROBUSTA DE JSON (los modelos chicos rompen el JSON seguido)
# ==============================================================================

def _json_sanear_controles(txt):
    """Escapa saltos de línea/tabs literales dentro de cadenas JSON (error típico de modelos chicos)."""
    out, en, esc = [], False, False
    for ch in txt:
        if en:
            if esc:
                out.append(ch)
                esc = False
                continue
            if ch == "\\":
                out.append(ch)
                esc = True
                continue
            if ch == '"':
                out.append(ch)
                en = False
                continue
            if ch == "\n":
                out.append("\\n")
                continue
            if ch == "\r":
                continue
            if ch == "\t":
                out.append("\\t")
                continue
            out.append(ch)
        else:
            if ch == '"':
                en = True
            out.append(ch)
    return "".join(out)


def _json_cerrar_truncado(txt):
    """Intenta cerrar un JSON cortado (por límite de tokens): cierra cadena y llaves/corchetes abiertos."""
    pila, en, esc, out = [], False, False, []
    for ch in txt:
        out.append(ch)
        if en:
            if esc:
                esc = False
            elif ch == "\\":
                esc = True
            elif ch == '"':
                en = False
        else:
            if ch == '"':
                en = True
            elif ch in "{[":
                pila.append("}" if ch == "{" else "]")
            elif ch in "}]":
                if pila:
                    pila.pop()
    s2 = "".join(out)
    if en:
        s2 += '"'
    while True:
        s3 = s2.rstrip()
        if s3 and s3[-1] in ",:":
            s2 = s3[:-1]
            continue
        s2 = s3
        break
    s2 = re.sub(r',\s*"[^"]*"\s*$', "", s2) if s2.endswith('"') else s2
    return s2 + "".join(reversed(pila))


def _parsear_json_ia(raw):
    """Devuelve dict aunque el modelo mande ```json, texto alrededor, saltos sin escapar o JSON cortado."""
    if raw is None:
        return None
    s = str(raw).strip()
    s = re.sub(r"^```(?:json|JSON)?\s*", "", s)
    s = re.sub(r"\s*```\s*$", "", s)
    try:
        obj = json.loads(s)
        if isinstance(obj, dict):
            return obj
    except Exception:
        pass
    dec = json.JSONDecoder()
    for m in re.finditer(r"\{", s):
        frag = s[m.start():]
        for cand in (frag, _json_sanear_controles(frag)):
            try:
                obj, _ = dec.raw_decode(cand)
                if isinstance(obj, dict) and obj:
                    return obj
            except Exception:
                pass
    i = s.find("{")
    if i < 0:
        return None
    frag = _json_sanear_controles(s[i:])
    try:
        obj = json.loads(_json_cerrar_truncado(frag))
        if isinstance(obj, dict):
            return obj
    except Exception:
        pass
    return None


def _normalizar_decision(dec):
    """Acepta {"tool","args"} o {"tools":[{tool,args},...]} y devuelve (plan, tools, texto_final)."""
    if not isinstance(dec, dict):
        return [], [], ""
    plan = dec.get("plan") or dec.get("pasos") or []
    if isinstance(plan, str):
        plan = [plan]
    if not isinstance(plan, list):
        plan = []
    plan = [str(x) for x in plan][:8]
    tools = []
    tl = dec.get("tools") or dec.get("acciones")
    if isinstance(tl, list) and tl:
        for it in tl[:4]:
            if isinstance(it, dict) and (it.get("tool") or it.get("herramienta")):
                tools.append((str(it.get("tool") or it.get("herramienta")), it.get("args") or it.get("argumentos") or {}))
            elif isinstance(it, str) and it.strip():
                tools.append((it.strip(), {}))
    if not tools:
        t = dec.get("tool") or dec.get("herramienta")
        if t:
            tools.append((str(t), dec.get("args") or dec.get("argumentos") or {}))
    texto = dec.get("texto") or dec.get("respuesta") or dec.get("mensaje") or ""
    if any(t == "respuesta_final" for t, _ in tools):
        for t, a in tools:
            if t == "respuesta_final":
                a = a if isinstance(a, dict) else {}
                return plan, [("respuesta_final", a)], str(a.get("texto") or a.get("respuesta") or texto or dec.get("pensamiento") or "")
    return plan, tools, (str(texto) if not tools else "")


# ==============================================================================
# BUCLE DEL AGENTE: PLAN -> HERRAMIENTAS -> VERIFICAR -> RESUMEN
# ==============================================================================

def _bucle_agente(peticion_usuario, historial_chat, config, sistema, max_pasos=24, confirmar_fn=None,
                  log_fn=None, progreso_fn=None, detener_event=None):
    hist = []
    for m in list(historial_chat or [])[-6:]:
        try:
            hist.append({"role": str(m.get("role", "user")), "content": str(m.get("content", ""))[:2000]})
        except Exception:
            pass
    mensajes = hist + [{"role": "user", "content": str(peticion_usuario)}]
    archivos, plan_ultimo = [], []
    cancelaciones = 0
    pasos_dados = 0

    for paso in range(1, int(max_pasos) + 1):
        if detener_event is not None and getattr(detener_event, "is_set", lambda: False)():
            return "🛑 Detenido por Yosef."
        raw, err = _llamar_ia_json_o_texto(mensajes[-16:], sistema, config)
        if err or not raw:
            extra = ("\nArchivos tocados: " + ", ".join(archivos)) if archivos else ""
            return f"[Aviso MACRA Code]: {err}{extra}"
        dec = _parsear_json_ia(raw)
        if dec is None:
            return str(raw).strip()[:3500]
        plan, tools, texto_final = _normalizar_decision(dec)
        if plan:
            plan_ultimo = plan
        pens = str(dec.get("pensamiento") or dec.get("thought") or "").strip()
        if not tools:
            return (texto_final or pens or str(dec.get("texto") or "")).strip()[:3500] or str(raw).strip()[:3500]
        if len(tools) == 1 and tools[0][0] == "respuesta_final":
            return (str(texto_final or pens) or "Listo.").strip()[:3500]

        pasos_dados = paso
        resultados = []
        cancelado_ahora = False
        for tool, args in tools[:4]:
            if detener_event is not None and getattr(detener_event, "is_set", lambda: False)():
                return "🛑 Detenido por Yosef."
            if not isinstance(args, dict):
                args = {}
            if progreso_fn:
                try:
                    progreso_fn(f"⚡ [Paso {paso}/{max_pasos}] {tool}: {_recortar(json.dumps(args, ensure_ascii=False), 90)}")
                except Exception:
                    pass
            salida = _ejecutar_tool(tool, args, config, confirmar_fn, log_fn, progreso_fn, detener_event)
            salida = str(salida)
            if tool in ("escribir_archivo", "editar_archivo"):
                ruta = str(_arg(args, "ruta", "archivo", "path", default=""))
                ok_r, r_path = _ruta_permitida(ruta, (config or {}).get("carpeta_ae", ""))
                if ok_r and r_path.suffix.lower() == ".py" and salida.startswith("OK"):
                    salida += "\n" + _verificar_py(r_path)
                if ok_r and salida.startswith("OK") and str(r_path) not in archivos:
                    archivos.append(str(r_path))
            if "cancelado por yosef" in salida.lower():
                cancelado_ahora = True
                cancelaciones += 1
            resultados.append(f"Resultado de {tool}:\n{_recortar(salida, 2400)}")

        mensajes.append({"role": "assistant", "content": _recortar(json.dumps(dec, ensure_ascii=False), 3000)})
        cuerpo = "\n\n".join(resultados)
        if cancelaciones >= 2:
            return ("🛑 Cancelado por Yosef (2 acciones canceladas). No toqué nada más; dime qué prefieres hacer. "
                    + (("Archivos tocados antes: " + ", ".join(archivos) + ".") if archivos else "")).strip()
        if cancelado_ahora:
            cuerpo += "\n\n(Nota: el usuario CANCELÓ esa acción. No la repitas igual: pregúntale qué prefiere o propón otra alternativa más segura.)"
        mensajes.append({"role": "user", "content": cuerpo})

    aviso = f"Llegué al límite de {max_pasos} pasos y me detengo para no dar vueltas. "
    if archivos:
        aviso += "Archivos tocados: " + ", ".join(archivos) + ". "
    if plan_ultimo:
        aviso += "Plan: " + " → ".join(plan_ultimo)
    return aviso.strip()


def _buscar_skill_por_slash(nombre_cmd, skills):
    for sk in skills:
        nom_sk = sk["name"].lower()
        carp_sk = Path(sk["ruta"]).parent.name.lower()
        if nombre_cmd in (nom_sk, carp_sk):
            return sk
    for sk in skills:
        nom_sk = sk["name"].lower()
        carp_sk = Path(sk["ruta"]).parent.name.lower()
        if nombre_cmd in nom_sk or nombre_cmd in carp_sk:
            return sk
    return None


def _construir_sistema(skills, skill_forzada="", config=None):
    catalogo = []
    for s in skills[:60]:
        d = str(s.get("description") or "").strip().replace("\n", " ")
        catalogo.append(f"- {s['name']}: {d[:105]}")
    node_ok = bool(shutil.which("node"))
    ff_ok = bool(_ffmpeg_exe())
    try:
        import yt_dlp  # noqa: F401
        yt_ok = True
    except Exception:
        yt_ok = False
    hoy = time.strftime("%Y-%m-%d")
    proveedor = (config or {}).get("ai_provider", "") or "(ninguno)"
    return f"""Eres MACRA Code 2.0, el agente local de MACRA GAMER para Yosef Martinez (Windows, hoy {hoy}).
Eres honesto y directo, hablas en español mexicano. No inventes resultados: lo que no verificaste, dilo.
Entorno: C:/MACRA (carpeta raiz permitida) | Python: {sys.executable} | Node.js: {'SI' if node_ok else 'NO instalado'} | ffmpeg: {'SI' if ff_ok else 'NO'} | yt-dlp: {'SI' if yt_ok else 'NO'} | proveedor IA configurado: {proveedor}.
Tu valor no es "ser mas inteligente" que otro modelo: es PLANEAR, USAR HERRAMIENTAS, VERIFICAR y no rendirte, gratis y sin cuenta.

Skills instaladas en C:/MACRA/skills/ (usalas con leer_skill antes de una tarea de ese tema):
{chr(10).join(catalogo) if catalogo else '(ninguna)'}{skill_forzada}

Responde SIEMPRE con UN solo objeto JSON valido, sin texto fuera de el, en uno de estos formatos:
A) Para usar herramientas (1 a 4 por turno):
{{"pensamiento":"que entiendo y por que hago esto","plan":["paso 1","paso 2"],"tools":[{{"tool":"leer_archivo","args":{{"ruta":"C:/MACRA/main.py","inicio":820,"limite":60}}}}]}}
B) Para terminar:
{{"pensamiento":"...","tool":"respuesta_final","texto":"Resumen claro en español de lo que hiciste, con rutas y como probarlo"}}

HERRAMIENTAS (args exactos):
- leer_skill {{"nombre":"..."}} : lee el SKILL.md completo.
- listar_skills {{"buscar":"opcional"}} : busca skills por nombre/descripcion.
- listar_archivos {{"carpeta":"C:/MACRA/..."}}
- leer_archivo {{"ruta":"...","inicio":1,"limite":0}} : lee archivo (usa inicio/limite si es largo).
- buscar_en_codigo {{"texto":"..."}} : busca en .py/.md/.json/.ts.
- escribir_archivo {{"ruta":"...","contenido":"..."}} : crea o reescribe completo (el usuario confirma).
- editar_archivo {{"ruta":"...","buscar":"texto exacto","reemplazar":"texto nuevo","todas":false}} : reemplazo exacto (preferido para cambios chicos).
- ejecutar_comando {{"comando":"...","carpeta_trabajo":"C:/MACRA"}} : corre comandos (nada destructivo; el usuario confirma).
- ver_imagen {{"ruta":"...","pregunta":"..."}} : analiza una imagen/fotograma con IA de vision.
- extraer_fotogramas_video {{"video":"URL o ruta","cada":2,"max":8}} : baja (yt-dlp) y saca fotogramas a C:/MACRA/capturas/ref_frames/.
- crear_video_macra {{"modo":"historia","estilo":"roblox_pueblo|minecraft_pueblo|roblox_crush|anime|freefire_isla","idea":"tema","duracion":30,"visual":"comic"}} : genera video real con el motor MACRA. modo "historia" = Historia Animada (comic 2D por defecto). Tambien modo "codigo" o "personajes".
- respuesta_final {{"texto":"..."}}

COMO TRABAJAR (obligatorio):
1. Primero entiende: lee lo necesario (leer_archivo, buscar_en_codigo, listar_skills) antes de tocar nada.
2. Escribe tu plan en "plan". Si algo falla, corrige el plan (no repitas la misma llamada con los mismos args).
3. Cambios chicos: editar_archivo con texto exacto. Archivos nuevos o reescrituras: escribir_archivo.
4. Despues de escribir/editar un .py, el sistema corre py_compile solo: si sale ERROR DE SINTAXIS, corrígelo de inmediato.
5. Verifica con evidencia (py_compile, previews, leer el resultado) antes de decir que quedo.
6. Si el usuario cancela una accion, no insistas igual: pregunta o cambia de enfoque.
7. Si la IA configurada falla, sigues funcionando con el respaldo gratis: se breve en el JSON (textos largos mejor con escribir_archivo).
8. No toques C:/MACRA/android, release, APK ni apps del usuario; nada de atajos de accesibilidad, macros ni aimbot; no desactives Firewall.
9. Originalidad: inspírate SOLO en el formato de otros creadores; NUNCA copies ni uses nombres, logos, personajes, arte, voces ni capturas de terceros (ni de kits o skills de YouTube que los usen). Todo el arte y el código son propios de MACRA.
10. Nada de contenido sexual con menores ni violencia real. Nada de pagar APIs ni pedir cuentas: todo gratis.
11. Si la tarea es charla normal, contesta con respuesta_final y ya.
"""


def ejecutar_modo_agente(peticion_usuario, historial_chat, config, confirmar_fn=None, log_fn=None,
                         progreso_fn=None, detener_event=None, max_pasos=24, contexto_extra=""):
    """MACRA Code 2.0: ejecuta tareas reales (plan + herramientas + verificacion) con IA configurada o respaldo gratis."""
    historial_chat = historial_chat or []
    config = config or {}
    peticion_usuario = str(peticion_usuario or "").strip()
    skills = listar_todas_las_skills()
    node_ok = bool(shutil.which("node"))
    _ = node_ok
    skill_forzada = ""
    m_slash = re.match(r"^/([a-zA-Z0-9_-]+)(?:\s+(.*))?$", peticion_usuario, re.DOTALL)
    if m_slash:
        nombre_cmd = m_slash.group(1).lower()
        resto_msg = (m_slash.group(2) or "").strip()
        sk_match = _buscar_skill_por_slash(nombre_cmd, skills)
        if sk_match:
            try:
                skill_forzada = "\n\n" + _leer_skill_completa(sk_match)
                if progreso_fn:
                    progreso_fn(f"🧩 Skill activada directo: {sk_match['name']}")
            except Exception:
                pass
        peticion_usuario = resto_msg or f"El usuario activó /{nombre_cmd}. Sigue la skill o pregúntale qué quiere hacer."
    sistema = _construir_sistema(skills, skill_forzada, config)
    if contexto_extra:
        sistema += "\nCONTEXTO EXTRA:\n" + str(contexto_extra)[:3000] + "\n"
    return _bucle_agente(peticion_usuario, historial_chat, config, sistema, max_pasos=max_pasos,
                         confirmar_fn=confirmar_fn, log_fn=log_fn, progreso_fn=progreso_fn,
                         detener_event=detener_event)


ejecutar_modo_claude_code = ejecutar_modo_agente

HERRAMIENTAS = ("leer_skill", "listar_skills", "listar_archivos", "leer_archivo", "buscar_en_codigo",
                "escribir_archivo", "editar_archivo", "ejecutar_comando", "ver_imagen",
                "extraer_fotogramas_video", "crear_video_macra", "respuesta_final")
