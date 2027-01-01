"""
main.py - Pantalla Gráfica Flotante (MACRA HUD) + Videos Virales (PGAMPLEYS & MACRA_GAMER) + Skills + AE + PS
NOMBRE: MACRA
CREADOR: Yosef Martinez
"""

import os
import re
import sys
import time
import json
import glob
import shutil
import winreg
import random
import threading
import subprocess
import urllib.request
import urllib.error
from datetime import datetime
from pathlib import Path
import tkinter as tk
from tkinter import ttk, scrolledtext, messagebox, simpledialog, filedialog

import voz
import vision
import manos
import editor_video
import after_effects

try:
    import video_viral_pro
except ImportError:
    video_viral_pro = None

try:
    import redes
except ImportError:
    redes = None

try:
    import video_codigo
except ImportError:
    video_codigo = None

try:
    import historia_viral
except ImportError:
    historia_viral = None

try:
    import voz_clon
except ImportError:
    voz_clon = None

try:
    import optimizador_pc
except ImportError:
    optimizador_pc = None

try:
    import historias_animadas
except Exception:
    historias_animadas = None

try:
    import anime_ia
except Exception:
    anime_ia = None

try:
    import agente_skills as macra_agent
except ImportError:
    try:
        import claude_code as macra_agent
    except ImportError:
        macra_agent = None

CARPETA_MACRA = Path("C:/MACRA").resolve()
CARPETA_SKILLS = CARPETA_MACRA / "skills"
CARPETA_PACKS = CARPETA_MACRA / "stream_packs"
CARPETA_SCRIPTS_AE = CARPETA_MACRA / "scripts_ae"
RUTA_LOG = CARPETA_MACRA / "log.txt"
RUTA_CONFIG = CARPETA_MACRA / "config.json"

# --- Opciones nuevas (v2.4.2): Shorts con IA + voz clonada ---
CARPETA_SHORTS_IA = CARPETA_MACRA / "shorts_roblox_ia"
CARPETA_PACK_VIRAL = CARPETA_SHORTS_IA / "PACK_VIRAL_MINECRAFT_ROBLOX_FREEFIRE"
CARPETA_GAMEPLAY_FF = CARPETA_SHORTS_IA / "gameplay_ff"
CARPETA_VOZ_CLON = CARPETA_MACRA / "voz_clon" / "muestra"
RUTA_CREAR_SHORT_FF = CARPETA_PACK_VIRAL / "crear_short_ff.py"
RUTA_KIT_ROBLOX = CARPETA_SHORTS_IA / "TomasAdrianConIA - Shorts estilo Roblox con IA" / "2 - Skill" / "Motor-Historias-TomasAdrianConIA"
EXT_AUDIO_MUESTRA = (".wav", ".mp3", ".m4a", ".ogg", ".flac", ".aac", ".opus")
EXT_CLIP_FF = (".mp4", ".mov", ".webm", ".mkv", ".avi")


def detectar_shorts_ia():
    """Detecta que opciones nuevas hay disponibles en la PC (pack, short FF, voz clonada, kit, clips)."""
    muestra = None
    motor = False
    try:
        if voz_clon is not None:
            m = voz_clon.buscar_muestra()
            muestra = m.name if m else None
            motor = bool(voz_clon.motor_instalado())
    except Exception:
        pass
    if muestra is None and CARPETA_VOZ_CLON.exists():
        try:
            for f in sorted(CARPETA_VOZ_CLON.iterdir()):
                if f.is_file() and f.suffix.lower() in EXT_AUDIO_MUESTRA and f.stat().st_size > 8192:
                    muestra = f.name
                    break
        except Exception:
            pass
    if not motor:
        try:
            import importlib.util
            motor = importlib.util.find_spec("TTS") is not None and importlib.util.find_spec("torch") is not None
        except Exception:
            motor = False
    clips = []
    try:
        if CARPETA_GAMEPLAY_FF.exists():
            clips = [f.name for f in sorted(CARPETA_GAMEPLAY_FF.iterdir()) if f.is_file() and f.suffix.lower() in EXT_CLIP_FF]
    except Exception:
        clips = []
    return {
        "pack_viral": CARPETA_PACK_VIRAL.exists(),
        "short_ff": RUTA_CREAR_SHORT_FF.exists() and video_viral_pro is not None,
        "voz_motor": motor,
        "voz_muestra": muestra,
        "voz_clon_lista": bool(motor and muestra),
        "gameplay_ff": clips,
        "kit_roblox": RUTA_KIT_ROBLOX.exists(),
        "guiones_ff": (CARPETA_PACK_VIRAL / "04_guiones_FreeFire.md").exists(),
        "prompts_ia": (CARPETA_PACK_VIRAL / "05_prompts_IA.txt").exists(),
        "historias_animadas": historias_animadas is not None,
        "anime_ia": anime_ia is not None,
    }


def listar_carpetas_skills():
    """Carpetas de skills disponibles para elegir (una o varias): C:/MACRA/skills y sus subcarpetas,
    las del kit de Roblox, y las ya guardadas en config.json -> skills_carpetas."""
    cands = []
    vistos = set()

    def agregar(d, origen=""):
        try:
            d = Path(d)
            if not d.is_dir():
                return
            r = str(d.resolve())
        except Exception:
            return
        if r in vistos:
            return
        vistos.add(r)
        try:
            if (d / "SKILL.md").is_file():
                txt = (d / "SKILL.md").read_text(encoding="utf-8", errors="replace")[:1200]
                m = re.search(r"^description:\s*(.+)$", txt, re.M)
                desc = (m.group(1).strip().strip('"\'') if m else "").strip()[:60]
                cands.append({"texto": f"📁 {d.name}  ({desc or origen or 'skill'})  ·  {r}", "valor": r})
                return
            hijos = [h for h in d.iterdir() if h.is_dir() and (h / "SKILL.md").is_file()]
            jsons = list(d.glob("*.json"))
            if hijos or jsons:
                cands.append({"texto": f"📁 {d.name}/  ({len(hijos)} skills + {len(jsons)} json)  ·  {r}", "valor": r})
        except Exception:
            return

    raices = [CARPETA_SKILLS]
    kit_skills = RUTA_KIT_ROBLOX / ".claude" / "skills"
    if kit_skills.exists():
        raices.append(kit_skills)
    for raiz in raices:
        agregar(raiz)
        try:
            for h in sorted(raiz.iterdir()):
                if h.is_dir() and (h / "SKILL.md").is_file():
                    agregar(h)
        except Exception:
            pass
    for r in (CONFIG.get("skills_carpetas") or []):
        agregar(r, "elegida")
    return cands


def listar_ideas_virales():
    """Ideas virales (regla + giro) de los guiones del pack de Minecraft, Roblox y Free Fire."""
    ideas = []
    archivos = [
        ("Minecraft", CARPETA_PACK_VIRAL / "02_guiones_Minecraft.md"),
        ("Roblox", CARPETA_PACK_VIRAL / "03_guiones_Roblox.md"),
        ("Free Fire", CARPETA_PACK_VIRAL / "04_guiones_FreeFire.md"),
    ]
    for juego, ruta in archivos:
        try:
            if not ruta.is_file():
                continue
            for linea in ruta.read_text(encoding="utf-8", errors="replace").splitlines():
                s = linea.strip()
                if not s.startswith("|"):
                    continue
                cols = [c.strip() for c in s.strip("|").split("|")]
                if len(cols) < 3 or not re.match(r"^\d+$", cols[0]):
                    continue
                regla, giro = cols[1], cols[2]
                if not regla:
                    continue
                ideas.append({"texto": f"💡 [{juego}] {regla}  →  giro: {giro}", "valor": regla, "juego": juego})
        except Exception:
            pass
    return ideas


def texto_estado_shorts_ia(est=None):
    est = est or detectar_shorts_ia()
    v = "✅" if est["voz_motor"] else "❌"
    return (
        "🆕 Opciones nuevas detectadas:\n"
        f"  🎬 Video Viral IA (todo en uno): {'✅' if est['short_ff'] else '❌ falta crear_short_ff.py / video_viral_pro'} (personajes + juego + voz + gameplay)\n"
        f"  🎙️ Clonar mi voz: motor coqui-tts {v} | muestra: {est['voz_muestra'] or '❌ falta (guarda 10-30 s en C:/MACRA/voz_clon/muestra)'}\n"
        f"  👾 Gameplay Free Fire en gameplay_ff: {len(est['gameplay_ff'])} clip(s)\n"
        f"  📦 Pack Viral (Minecraft/Roblox/Free Fire): {'✅' if est['pack_viral'] else '❌'} | Kit Roblox: {'✅' if est['kit_roblox'] else '❌'}\n"
        f"  🎮 Historia Animada (Roblox/Minecraft/Anime/Isla/Crush): {'✅' if est.get('historias_animadas') else '❌ falta historias_animadas.py'} (motor 2.5D propio: guion + voz + subtitulos + SFX)\n"
        f"  🌸 Anime IA (video anime original gratis): {'✅' if est.get('anime_ia') else '❌ falta anime_ia.py'} (Pollinations + LTX-Video/WAN Space + respaldo local 2.5D)\n"
        f"  📁 Skills elegidas: {len(CONFIG.get('skills_carpetas') or [])} carpeta(s) | 💡 Ideas elegidas: {len(CONFIG.get('ideas_elegidas') or [])}"
    )

MODO_VOZ = False
HISTORIAL_CHAT = []
DETENER_EVENT = threading.Event()
HUD_APP = None

CONFIG = {
    "dueno": "Yosef Martinez",
    "carpeta_ae": "",
    "ai_provider": "",
    "ai_api_key": "",
    "ai_model": "",
    "canales": {
        "marca": "Yosef Martinez",
        "youtube": "@YosefMartinez",
        "tiktok": "@yosefmartinez",
        "instagram": "@yosef.martinez",
        "twitch": "YosefMartinezLive",
    },
}

ESTILOS_STREAM = [
    {"id": "crimson_cyber", "bg": "#10080A", "acento": "#EF4444", "anim": "glitch"},
    {"id": "cozy_setup", "bg": "#0F172A", "acento": "#F59E0B", "anim": "bounce"},
    {"id": "sakura_vertical", "bg": "#0C192C", "acento": "#38BDF8", "anim": "float"},
    {"id": "electric_neon", "bg": "#060B18", "acento": "#2563EB", "anim": "flash"},
    {"id": "tactical_hud", "bg": "#0B0E14", "acento": "#06B6D4", "anim": "sweep"},
]


def _crear_skills_default():
    CARPETA_SKILLS.mkdir(parents=True, exist_ok=True)
    skills_base = {
        "01_historia_free_fire.json": {
            "nombre": "Historias Virales (9:16)",
            "descripcion": "Crea historias virales con PGAMPLEYS y MACRA_GAMER para Minecraft, Roblox y Free Fire.",
            "plataforma": "TikTok / Shorts / Reels",
        },
        "02_video_con_imagenes.json": {
            "nombre": "Video con Imágenes",
            "descripcion": "Convierte imágenes en video vertical u horizontal con zoom Ken Burns, texto gancho y música.",
        },
        "03_subir_canal_navegador.json": {
            "nombre": "Subir por Pestaña Abierta",
            "descripcion": "Detecta el canal abierto en Chrome, verifica dueño, pide 'sí, hazlo' dos veces y sube usando cursor y teclado.",
        },
        "04_youtube_todo_junto.json": {
            "nombre": "YouTube Todo Junto (API)",
            "descripcion": "Quita silencios, convierte a Short 9:16, genera título/tags SEO con Gemini y lo sube por API.",
        },
        "05_stream_pack_ps_ae.json": {
            "nombre": "Stream Pack + Rig PS y AE",
            "descripcion": "Divide el personaje por partes en Photoshop, anima articulaciones en After Effects y genera escenas y alertas.",
        },
        "06_agente_visual_editores.json": {
            "nombre": "Agente Visual Editores",
            "descripcion": "Mira Premiere, CapCut, Filmora o After Effects y mueve mouse/atajos paso a paso.",
        },
    }
    for archivo, data in skills_base.items():
        ruta = CARPETA_SKILLS / archivo
        if not ruta.exists():
            with open(ruta, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=4, ensure_ascii=False)

    if macra_agent is not None:
        macra_agent.inicializar_skills()


def guardar_config():
    try:
        with open(RUTA_CONFIG, "w", encoding="utf-8") as f:
            json.dump(CONFIG, f, indent=4, ensure_ascii=False)
    except Exception:
        pass


def registrar_log(mensaje):
    try:
        marca = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        with open(RUTA_LOG, "a", encoding="utf-8") as f:
            f.write(f"[{marca}] {mensaje}\n")
    except Exception:
        pass


def recargar_y_detectar_apis():
    ruta_txt = CARPETA_MACRA / "config.json.txt"
    for cand in (RUTA_CONFIG, ruta_txt):
        if cand.exists():
            try:
                with open(cand, "r", encoding="utf-8-sig") as f:
                    txt = f.read().strip()
                if txt:
                    cargada = json.loads(txt)
                    if isinstance(cargada, dict) and (cargada.get("ai_api_key", "").strip() or not CONFIG.get("ai_api_key")):
                        CONFIG.update(cargada)
                        if cand == ruta_txt:
                            guardar_config()
                        break
            except Exception:
                pass

    if "canales" not in CONFIG or not isinstance(CONFIG["canales"], dict):
        CONFIG["canales"] = {"marca": "Yosef Martinez", "youtube": "@YosefMartinez", "tiktok": "@yosefmartinez", "instagram": "@yosef.martinez", "twitch": "YosefMartinezLive"}

    key = str(CONFIG.get("ai_api_key", "")).strip().strip('"').strip("'")
    prov = str(CONFIG.get("ai_provider", "")).strip().strip('"').strip("'").lower()
    modelo = str(CONFIG.get("ai_model", "")).strip().strip('"').strip("'")
    if any(p in key for p in ("PEGA_AQUI", "PON_AQUI")):
        key = ""

    if key:
        if not prov:
            if key.startswith(("AIza", "AQ.")):
                prov = "gemini"
            elif key.startswith("sk-ant-"):
                prov = "anthropic"
            elif key.startswith("sk-"):
                prov = "openai"
        if prov == "gemini" and (not modelo or " " in modelo):
            modelo = "gemini-3.6-flash"
        elif prov == "anthropic" and (not modelo or " " in modelo):
            modelo = "claude-sonnet-5-5"
        elif prov == "openai" and (not modelo or " " in modelo):
            modelo = "gpt-4o-mini"

    CONFIG["ai_api_key"] = key
    CONFIG["ai_provider"] = prov
    CONFIG["ai_model"] = modelo


def inicializar_entorno():
    subcarpetas = [
        "capturas", "imagenes", "personajes", "fondos", "escenas_compuestas",
        "videos", "videos_creados", "videos_codigo", "videos_editados",
        "scripts_ae", "stream_packs", "bridge", "archivos", "credenciales", "skills",
        "voz_clon", "voz_clon/muestra", "voz_clon/cache",
        "shorts_roblox_ia", "shorts_roblox_ia/gameplay_ff",
    ]
    CARPETA_MACRA.mkdir(parents=True, exist_ok=True)
    for sub in subcarpetas:
        (CARPETA_MACRA / sub).mkdir(parents=True, exist_ok=True)
    if not RUTA_LOG.exists():
        with open(RUTA_LOG, "w", encoding="utf-8") as f:
            f.write("=== LOG DE ACTIVIDAD DE MACRA (Creador: Yosef Martinez) ===\n")
    if not RUTA_CONFIG.exists():
        guardar_config()
    _crear_skills_default()
    recargar_y_detectar_apis()
    registrar_log("SESIÓN INICIADA (MACRA HUD + PGAMPLEYS & MACRA_GAMER).")


def preguntar_lo_hago_bro(descripcion_accion):
    if HUD_APP is None:
        return False
    return HUD_APP.pedir_confirmacion_ui("¿Lo hago bro?", f"MACRA va a hacer esto:\n\n{descripcion_accion}\n\n¿Lo hago bro?")


def confirmar_doble_critica(accion_critica):
    if HUD_APP is None:
        return False
    validas = ("sí, hazlo", "si, hazlo", "si hazlo", "sí hazlo")
    r1 = HUD_APP.pedir_texto_ui("Seguridad 1/2", f"ALERTA: {accion_critica}\n\nEscribe exactamente: sí, hazlo").lower()
    if r1 not in validas:
        registrar_log(f"SEGURIDAD BLOQUEADA (1/2): {accion_critica}")
        HUD_APP.escribir_pantalla("[SEGURIDAD]: Cancelado en confirmación 1/2.")
        return False

    r2 = HUD_APP.pedir_texto_ui("Seguridad 2/2", f"Segunda confirmación obligatoria para:\n{accion_critica}\n\nEscribe otra vez: sí, hazlo").lower()
    if r2 not in validas:
        registrar_log(f"SEGURIDAD BLOQUEADA (2/2): {accion_critica}")
        HUD_APP.escribir_pantalla("[SEGURIDAD]: Cancelado en confirmación 2/2.")
        return False

    registrar_log(f"DOBLE CONFIRMACIÓN ACEPTADA: {accion_critica}")
    return True


def buscar_photoshop_exe():
    for p in sorted(glob.glob(r"C:\Program Files\Adobe\Adobe Photoshop*\Photoshop.exe"), reverse=True):
        if os.path.exists(p):
            return p
    return ""


def buscar_apps_instaladas(busqueda=""):
    resultados, vistos = [], set()
    q = busqueda.lower().strip()

    def agregar(nombre, tipo, destino):
        clave = (nombre.lower(), str(destino).lower())
        if clave not in vistos:
            vistos.add(clave)
            resultados.append({"nombre": nombre, "tipo": tipo, "destino": destino})

    if not q or "photoshop" in q or "ps" == q:
        ps = buscar_photoshop_exe()
        if ps:
            agregar("Adobe Photoshop", "exe", ps)
    if not q or "after" in q or "ae" == q:
        ae = after_effects.buscar_after_effects_exe()
        if ae:
            agregar("Adobe After Effects", "exe", ae)
    if not q or "premiere" in q:
        for p in sorted(glob.glob(r"C:\Program Files\Adobe\Adobe Premiere Pro*\Adobe Premiere Pro.exe"), reverse=True):
            agregar("Adobe Premiere Pro", "exe", p)
            break
    if not q or "chrome" in q:
        for p in (r"C:\Program Files\Google\Chrome\Application\chrome.exe", os.path.expandvars(r"%LOCALAPPDATA%\Google\Chrome\Application\chrome.exe")):
            if os.path.exists(p):
                agregar("Google Chrome", "exe", p)
                break
    if not q or "explorador" in q:
        agregar("Explorador de archivos", "exe", r"C:\Windows\explorer.exe")
    return resultados


def _limpiar_handle(valor, fallback):
    txt = str(valor or "").strip()
    for ajeno in ("soy_mazzyy", "mechan28_", "verse x yesos"):
        txt = txt.replace(ajeno, "").replace(ajeno.upper(), "")
    return txt.strip() or fallback


def _generar_scripts_ps_ae(ruta_personaje, progreso_fn=None):
    CARPETA_PACKS.mkdir(parents=True, exist_ok=True)
    CARPETA_SCRIPTS_AE.mkdir(parents=True, exist_ok=True)
    can = CONFIG.get("canales", {})
    marca = _limpiar_handle(can.get("marca") or CONFIG.get("dueno"), "Yosef Martinez")
    yt = _limpiar_handle(can.get("youtube"), "@YosefMartinez")
    tt = _limpiar_handle(can.get("tiktok"), "@yosefmartinez")
    ig = _limpiar_handle(can.get("instagram"), "@yosef.martinez")
    tw = _limpiar_handle(can.get("twitch"), "YosefMartinezLive")

    if callable(progreso_fn):
        progreso_fn("👀 [1/4] Analizando partes del personaje...")

    rig = {"head": {"x": 26, "y": 7, "w": 48, "h": 38}, "eyes": {"x": 36, "y": 21, "w": 28, "h": 10}, "torso": {"x": 18, "y": 42, "w": 64, "h": 48}, "leftArm": {"x": 6, "y": 48, "w": 22, "h": 42}, "rightArm": {"x": 72, "y": 48, "w": 22, "h": 42}}
    pool = ESTILOS_STREAM[:]
    random.shuffle(pool)
    est = {"inicio": pool[0], "pausa": pool[1], "final": pool[2], "ov16": pool[3], "ov9": pool[4]}

    psd_salida = str((CARPETA_PACKS / "MACRA_StreamPack_Yosef.psd").resolve()).replace("\\", "/")
    img_js = str(Path(ruta_personaje).resolve()).replace("\\", "/")

    ps_jsx = after_effects._TEMPLATE_PS_JSX if hasattr(after_effects, "_TEMPLATE_PS_JSX") else ""
    ruta_ps = CARPETA_PACKS / "macra_photoshop_splitter.jsx"
    ruta_ae = CARPETA_SCRIPTS_AE / "macra_after_effects_rig.jsx"
    with open(ruta_ps, "w", encoding="utf-8") as f:
        f.write(ps_jsx)
    return str(ruta_ps), str(ruta_ae), psd_salida


def responder_chat(mensaje):
    recargar_y_detectar_apis()
    api_key = CONFIG.get("ai_api_key", "").strip()
    proveedor = CONFIG.get("ai_provider", "").lower().strip()
    if not api_key or not proveedor:
        return "Modo básico: configura tu API key con el botón '⚙️ Config / APIs'."

    sistema = "Eres MACRA, el asistente personal en Windows de Yosef Martinez (tu creador y dueño). Protagonistas absolutos de los videos: PGAMPLEYS y MACRA_GAMER."
    mensajes_ctx = HISTORIAL_CHAT[-10:] + [{"role": "user", "content": mensaje}]
    try:
        respuesta = ""
        if proveedor == "gemini":
            modelo_cfg = CONFIG.get("ai_model") or "gemini-3.6-flash"
            candidatos = [m for m in [modelo_cfg, "gemini-3.6-flash", "gemini-3.8-flash", "gemini-3.5-flash-lite"] if m]
            payload = {"system_instruction": {"parts": [{"text": sistema}]}, "contents": [{"role": "model" if m["role"] == "assistant" else "user", "parts": [{"text": m["content"]}]} for m in mensajes_ctx], "generationConfig": {"temperature": 0.7, "maxOutputTokens": 4096}}
            for modelo in candidatos:
                url = f"https://generativelanguage.googleapis.com/v1beta/models/{modelo}:generateContent?key={api_key}"
                req = urllib.request.Request(url, data=json.dumps(payload).encode("utf-8"), headers={"Content-Type": "application/json"})
                try:
                    with urllib.request.urlopen(req, timeout=40) as resp:
                        partes = json.loads(resp.read().decode("utf-8")).get("candidates", [{}])[0].get("content", {}).get("parts", [])
                        txt = "".join(p.get("text", "") for p in partes if "text" in p).strip()
                        if txt:
                            respuesta = txt
                            break
                except Exception:
                    continue
        if respuesta:
            HISTORIAL_CHAT.append({"role": "user", "content": mensaje})
            HISTORIAL_CHAT.append({"role": "assistant", "content": respuesta})
            return respuesta
    except Exception as e:
        return f"[Error chat IA]: {e}"
    return "Servidores ocupados, intenta en unos segundos."


class MacraHUD:
    def __init__(self, root):
        self.root = root
        self.root.title("MACRA AI — Yosef Martinez (PGAMPLEYS & MACRA_GAMER)")
        self.root.configure(bg="#11131a")

        sw = self.root.winfo_screenwidth()
        sh = self.root.winfo_screenheight()
        w_win = 445
        h_win = min(760, sh - 60)
        x_win = max(0, sw - w_win - 10)
        y_win = 14
        self.root.geometry(f"{w_win}x{h_win}+{x_win}+{y_win}")
        self.root.attributes("-topmost", True)

        self.siempre_arriba = tk.BooleanVar(value=True)
        self.hablar_voz = tk.BooleanVar(value=False)
        self.modo_agente_skills = tk.BooleanVar(value=True)

        self._construir_interfaz()
        self.actualizar_estado_api()

    def _construir_interfaz(self):
        top = tk.Frame(self.root, bg="#191c26", pady=5, padx=10)
        top.pack(fill="x")

        tk.Label(top, text="🤖 MACRA", font=("Segoe UI", 12, "bold"), bg="#191c26", fg="#00e5ff").pack(side="left")
        self.lbl_api = tk.Label(top, text="IA: ...", font=("Segoe UI", 9), bg="#191c26", fg="#a0aab8")
        self.lbl_api.pack(side="left", padx=8)

        tk.Button(top, text="🛑 PARAR", font=("Segoe UI", 9, "bold"), bg="#d32f2f", fg="white", relief="flat", padx=8, command=self.parar_todo).pack(side="right")

        opts = tk.Frame(self.root, bg="#151821", padx=8, pady=2)
        opts.pack(fill="x")
        tk.Checkbutton(opts, text="📌 Arriba", variable=self.siempre_arriba, command=lambda: self.root.attributes("-topmost", self.siempre_arriba.get()), bg="#151821", fg="#cfd8dc", selectcolor="#1e2230", activebackground="#151821").pack(side="left")
        tk.Checkbutton(opts, text="🔊 Voz", variable=self.hablar_voz, command=self._toggle_voz, bg="#151821", fg="#cfd8dc", selectcolor="#1e2230", activebackground="#151821").pack(side="left", padx=4)
        tk.Checkbutton(opts, text="⚡ MACRA Agent", variable=self.modo_agente_skills, bg="#151821", fg="#80e27e", selectcolor="#1e2230", activebackground="#1e2230").pack(side="left", padx=4)

        skills_frame = LabelFrame = tk.LabelFrame(self.root, text=" ⚡ Protagonistas: PGAMPLEYS & MACRA_GAMER ", font=("Segoe UI", 9, "bold"), bg="#11131a", fg="#ff9800", padx=5, pady=3)
        skills_frame.pack(fill="x", padx=8, pady=2)

        botones = [
            ("🎬 Video Viral IA (todo en uno)", "#0d47a1", self.skill_video_viral_ia_todo),
            ("🚀 Video Viral PRO", "#e11d48", self.skill_video_viral_pro),
            ("🎮 Historia Animada (Roblox/MC/Anime)", "#7b1fa2", self.skill_historia_animada),
            ("🌸 Anime IA (video anime gratis)", "#ad1457", self.skill_anime_ia),
            ("🔥 Video Viral (PGAM & MACRA)", "#b71c1c", self.skill_video_viral),
            ("🖼️ Video c/ Imágenes", "#0277bd", self.skill_video_imagenes),
            ("🤖 Agente Visual (Edit)", "#6a1b9a", self.skill_agente_visual),
            ("🌐 Subir a Canal", "#2e7d32", self.skill_subir_navegador),
            ("🔥 YT Todo Junto", "#c62828", self.skill_youtube_todo_junto),
            ("✂️ Auto-Editar Video", "#4527a0", self.skill_auto_editar),
            ("🎭 Dividir Personaje PS", "#7c2d12", self.skill_dividir_personaje_ps),
            ("⚡ Rig + Alertas AE", "#1d4ed8", self.skill_animar_rig_ae),
            ("🔌 AE / Premiere Vivo", "#4e342e", self.skill_conector_adobe),
            ("👀 MACRA Mira", "#00695c", self.skill_mirar_pantalla),
            ("📺 Vision En Vivo", "#0f766e", self.skill_vision_en_vivo),
            ("🛠️ Diagnosticar Error", "#b45309", self.skill_diagnosticar_error),
            ("📱 Abrir Apps PC", "#37474f", self.skill_abrir_app),
            ("📣 Mis Canales Stream", "#155e75", self.skill_config_canales),
            ("🧩 MACRA Skills", "#512da8", self.skill_gestionar_skills),
            ("🧹 Limpiar PC / Apps", "#00695c", self.skill_limpiar_pc),
            ("📂 Videos Creados", "#263238", self.abrir_carpeta_videos_creados),
        ]
        for idx, (texto, color, cmd) in enumerate(botones):
            b = tk.Button(skills_frame, text=texto, bg=color, fg="white", font=("Segoe UI", 8, "bold"), relief="flat", pady=2, cursor="hand2", command=cmd)
            b.grid(row=idx // 2, column=idx % 2, sticky="ew", padx=2, pady=1)
        skills_frame.columnconfigure(0, weight=1)
        skills_frame.columnconfigure(1, weight=1)

        prog_frame = tk.Frame(self.root, bg="#11131a", padx=8)
        prog_frame.pack(fill="x", pady=(2, 0))
        self.lbl_estado = tk.Label(prog_frame, text="Listo para trabajar bro (Creador: Yosef Martinez)", font=("Segoe UI", 8, "bold"), bg="#11131a", fg="#80cbc4", anchor="w")
        self.lbl_estado.pack(fill="x")
        self.barra = ttk.Progressbar(prog_frame, mode="indeterminate")
        self.barra.pack(fill="x", pady=2)

        bot = tk.Frame(self.root, bg="#191c26", padx=8, pady=6)
        bot.pack(side="bottom", fill="x")

        self.entrada_chat = tk.Entry(bot, font=("Segoe UI", 10), bg="#252a38", fg="white", insertbackground="white", relief="flat")
        self.entrada_chat.pack(side="left", fill="x", expand=True, ipady=5, padx=(0, 6))
        self.entrada_chat.bind("<Return>", lambda e: self.enviar_chat())

        tk.Button(bot, text="🎤", bg="#37474f", fg="white", font=("Segoe UI", 10), relief="flat", padx=8, command=self.escuchar_voz).pack(side="left", padx=(0, 4))
        tk.Button(bot, text="Enviar", bg="#00b0ff", fg="#000", font=("Segoe UI", 9, "bold"), relief="flat", padx=10, command=self.enviar_chat).pack(side="left")

        self.pantalla = scrolledtext.ScrolledText(self.root, wrap="word", font=("Consolas", 9), height=5, bg="#0b0d12", fg="#e0e6ed", insertbackground="white", relief="flat", padx=8, pady=6)
        self.pantalla.pack(fill="both", expand=True, padx=8, pady=4)
        self.pantalla.configure(state="disabled")

        self.escribir_pantalla("🤖 MACRA iniciado (Protagonistas: PGAMPLEYS y MACRA_GAMER).\n📂 Personajes: C:/MACRA/personajes | Fondos: C:/MACRA/fondos\n")
        try:
            self.escribir_pantalla(texto_estado_shorts_ia())
        except Exception:
            pass

    def _toggle_voz(self):
        global MODO_VOZ
        MODO_VOZ = self.hablar_voz.get()

    def actualizar_estado_api(self):
        recargar_y_detectar_apis()
        prov = CONFIG.get("ai_provider") or "Local"
        mod = CONFIG.get("ai_model") or ""
        self.lbl_api.config(text=f"IA: {prov} ({mod})" if mod else f"IA: {prov}")

    def escribir_pantalla(self, texto):
        def _do():
            self.pantalla.configure(state="normal")
            self.pantalla.insert("end", texto + "\n")
            self.pantalla.see("end")
            self.pantalla.configure(state="disabled")
            lineas = [l for l in texto.splitlines() if l.strip()]
            if lineas:
                self.lbl_estado.config(text=lineas[-1][:60])
        self.root.after(0, _do)

    def iniciar_progreso(self):
        DETENER_EVENT.clear()
        self.root.after(0, lambda: self.barra.start(12))

    def detener_progreso(self):
        self.root.after(0, self.barra.stop)

    def parar_todo(self):
        DETENER_EVENT.set()
        self.detener_progreso()
        self.escribir_pantalla("🛑 Señal de PARAR activada.")

    def pedir_confirmacion_ui(self, titulo, mensaje):
        res = {"ok": False}
        ev = threading.Event()
        def _ask():
            try:
                res["ok"] = messagebox.askyesno(titulo, mensaje, parent=self.root)
            finally:
                ev.set()
        self.root.after(0, _ask)
        ev.wait()
        return res["ok"]

    def pedir_texto_ui(self, titulo, mensaje):
        res = {"val": ""}
        ev = threading.Event()
        def _ask():
            try:
                val = simpledialog.askstring(titulo, mensaje, parent=self.root)
                res["val"] = val.strip() if val else ""
            finally:
                ev.set()
        self.root.after(0, _ask)
        ev.wait()
        return res["val"]

    def _correr_en_hilo(self, fn):
        def _wrap():
            self.iniciar_progreso()
            try:
                fn()
            except Exception as e:
                self.escribir_pantalla(f"[ERROR]: {e}")
            finally:
                self.detener_progreso()
        threading.Thread(target=_wrap, daemon=True).start()

    # ==========================================================================
    # SKILL: VIDEO VIRAL (PGAMPLEYS & MACRA_GAMER)
    # ==========================================================================

    def skill_video_viral(self):
        if historia_viral is None:
            self.escribir_pantalla("⚠️ Falta C:/MACRA/historia_viral.py")
            return

        juego = simpledialog.askstring(
            "Video Viral — PGAMPLEYS & MACRA_GAMER",
            "Elige el formato del video:\n"
            "1 = Roblox ('En este pueblo...')\n"
            "2 = Minecraft ('En este pueblo...' + Crush)\n"
            "3 = Free Fire ('¿Qué pasaría si...?' / Escuadra)",
            parent=self.root
        )
        mapa = {"1": "roblox", "2": "minecraft", "3": "freefire"}
        j_sel = mapa.get((juego or "").strip())
        if not j_sel:
            return

        sugerencias = {
            "roblox": "En este pueblo si te equivocas de nombre ganas una moneda",
            "minecraft": "En este pueblo cada vez que piensas en tu crush aparece dinamita sobre ti",
            "freefire": "¿Qué pasaría si PGAMPLEYS y MACRA_GAMER se consiguen novia en plena batalla?",
        }
        tema = simpledialog.askstring(
            "Idea del Video Viral",
            f"Escribe la regla o idea para {j_sel.upper()}:\n(Enter para usar la fórmula viral con tus protas)",
            parent=self.root,
            initialvalue=sugerencias[j_sel]
        ) or sugerencias[j_sel]

        mus = filedialog.askopenfilename(title="Música de fondo opcional (o Cancelar)", filetypes=[("Audio", "*.mp3 *.wav *.m4a")]) or ""

        def _tarea():
            carp_p = CARPETA_MACRA / "personajes"
            carp_p.mkdir(parents=True, exist_ok=True)
            hay_p = [f for f in carp_p.iterdir() if f.suffix.lower() in (".png", ".jpg", ".jpeg", ".webp")]
            rutas_p = None
            if not hay_p:
                sel_p = filedialog.askopenfilenames(title="Elige las imágenes de PGAMPLEYS y MACRA_GAMER", filetypes=[("Imágenes", "*.png *.jpg *.jpeg *.webp")])
                if not sel_p:
                    return
                for sp in sel_p:
                    shutil.copy2(sp, carp_p / Path(sp).name)
                rutas_p = [str(carp_p / Path(sp).name) for sp in sel_p]

            salida = historia_viral.renderizar_video_viral(
                j_sel, tema, rutas_p, None, mus, CONFIG,
                confirmar_fn=preguntar_lo_hago_bro, log_fn=registrar_log,
                progreso_fn=self.escribir_pantalla, detener_event=DETENER_EVENT
            )
            if salida and self.pedir_confirmacion_ui("Video Viral Listo", f"Guardado en:\n{salida}\n\n¿Quieres subirlo ahorita por tu navegador?"):
                plat = self.pedir_texto_ui("¿A qué canal?", "Escribe: tiktok, youtube o instagram")
                if plat in ("tiktok", "youtube", "instagram") and redes is not None:
                    redes.subir_por_pestana_navegador(
                        salida, plat, CONFIG, preguntar_lo_hago_bro, confirmar_doble_critica,
                        self.pedir_texto_ui, registrar_log, self.escribir_pantalla, DETENER_EVENT
                    )

        self._correr_en_hilo(_tarea)

    # ==========================================================================
    # SKILL: VIDEO VIRAL PRO (guion IA + voz + subtitulos palabra por palabra)
    # ==========================================================================

    def skill_video_viral_pro(self):
        if video_viral_pro is None:
            self.escribir_pantalla("⚠️ Falta C:/MACRA/video_viral_pro.py")
            return
        sel_j = simpledialog.askstring(
            "Video Viral PRO",
            "Elige juego:\n1 = Free Fire\n2 = Roblox\n3 = Minecraft",
            parent=self.root
        )
        juego = {"1": "freefire", "2": "roblox", "3": "minecraft"}.get((sel_j or "").strip())
        if not juego:
            return
        sel_t = simpledialog.askstring(
            "Video Viral PRO",
            "Estilo:\n1 = ¿Qué pasaría si...?\n2 = NO ENTRES A ESTE PUEBLO (misterio)\n3 = En este pueblo (regla viral)\n4 = Top / Ranking",
            parent=self.root
        )
        tipo = {"1": "que_pasaria", "2": "pueblo", "3": "regla", "4": "top"}.get((sel_t or "").strip(), "que_pasaria")
        sugerencias = {
            ("freefire", "que_pasaria"): "tu rango de Free Fire decidiera en qué país vivirías",
            ("freefire", "pueblo"): "un pueblo secreto dentro de Free Fire",
            ("freefire", "regla"): "en Free Fire si te equivocas de nombre desapareces",
            ("freefire", "top"): "3 cosas que no sabías de Free Fire",
            ("roblox", "que_pasaria"): "te quedas atrapado dentro de Roblox",
            ("roblox", "pueblo"): "un pueblo prohibido en Roblox",
            ("roblox", "regla"): "en este pueblo de Roblox si te equivocas de nombre desapareces",
            ("roblox", "top"): "3 lugares secretos de Roblox",
            ("minecraft", "que_pasaria"): "cada vez que piensas en tu crush cae dinamita sobre ti",
            ("minecraft", "pueblo"): "un pueblo embrujado en Minecraft",
            ("minecraft", "regla"): "en este pueblo de Minecraft si duermes te roban todo",
            ("minecraft", "top"): "3 trucos secretos de Minecraft",
        }
        tema = simpledialog.askstring(
            "Idea del video",
            "Escribe la idea o regla del video:",
            initialvalue=sugerencias.get((juego, tipo), ""),
            parent=self.root
        )
        tema = (tema or "").strip() or sugerencias.get((juego, tipo), juego)
        mus = filedialog.askopenfilename(title="Música de fondo opcional (o Cancelar)", filetypes=[("Audio", "*.mp3 *.wav *.m4a")]) or ""
        generar_ia = messagebox.askyesno(
            "Escenas con IA",
            "¿Genero las escenas del video con IA (FLUX Kontext)?\n\n"
            "Sí = crea una imagen IA por escena con PGAMPLEYS y MACRA_GAMER consistentes "
            "(gratis, tarda ~30-40 seg por escena).\n\n"
            "No = usa imágenes/clips que ya tengas en C:/MACRA/escenas_ia o escenas ilustradas.",
            parent=self.root
        )

        def _tarea():
            salida = video_viral_pro.generar_video_viral_pro(
                tema, juego, tipo, CONFIG, ruta_musica=mus, generar_ia=generar_ia,
                confirmar_fn=preguntar_lo_hago_bro, log_fn=registrar_log,
                progreso_fn=self.escribir_pantalla, detener_event=DETENER_EVENT
            )
            if salida and self.pedir_confirmacion_ui("Video Viral PRO listo", f"Guardado en:\n{salida}\n\n¿Quieres subirlo ahorita por tu navegador?"):
                plat = self.pedir_texto_ui("¿A qué canal?", "Escribe: tiktok, youtube o instagram")
                if plat in ("tiktok", "youtube", "instagram") and redes is not None:
                    redes.subir_por_pestana_navegador(
                        salida, plat, CONFIG, preguntar_lo_hago_bro, confirmar_doble_critica,
                        self.pedir_texto_ui, registrar_log, self.escribir_pantalla, DETENER_EVENT
                    )

        self._correr_en_hilo(_tarea)

    # ==========================================================================
    # SKILL: HISTORIA ANIMADA (motor 2.5D propio: Roblox / Minecraft / Anime / Isla)
    # ==========================================================================

    def skill_historia_animada(self):
        if historias_animadas is None:
            self.escribir_pantalla("⚠️ Falta C:/MACRA/historias_animadas.py (o ha_arte.py / ha_anim.py / ha_personajes.py)")
            return
        sel_e = simpledialog.askstring(
            "Historia Animada",
            "Elige estilo (Roblox pueblo, Minecraft y Crush ahora en CÓMIC 2D dibujado tipo storytime):\n"
            "1 = Roblox (EN ESTE PUEBLO)\n2 = Minecraft (EN ESTE PUEBLO)\n3 = Anime (EN ESTA ESCUELA)\n"
            "4 = Isla tipo battle royale (EN ESTA ISLA)\n5 = Roblox de tu CRUSH (MI CRUSH, estilo storytime)",
            parent=self.root
        )
        estilo = {"1": "roblox_pueblo", "2": "minecraft_pueblo", "3": "anime", "4": "freefire_isla",
                  "5": "roblox_crush"}.get((sel_e or "").strip())
        if not estilo:
            return
        visual = "comic"
        if estilo in ("roblox_pueblo", "minecraft_pueblo", "roblox_crush"):
            sel_vis = simpledialog.askstring(
                "Estilo visual",
                "¿Cómo quieres que se vean los personajes y el fondo?\n"
                "1 = Cómic 2D dibujado a mano, con globos de diálogo (recomendado, tipo 'En este pueblo')\n"
                "2 = Bloques 2.5D clásico (el motor de antes)",
                initialvalue="1", parent=self.root
            )
            visual = "clasico" if str(sel_vis or "1").strip() == "2" else "comic"
        suger = {
            "roblox_pueblo": "en este pueblo si contestas un mensaje de noche desapareces",
            "minecraft_pueblo": "en este pueblo si tocan tres veces tu puerta no abras",
            "anime": "en esta escuela la silla del fondo concede un deseo",
            "freefire_isla": "en esta isla la zona segura es una trampa",
            "roblox_crush": "mi crush me pidio su libreta y encontre algo raro adentro",
        }
        tema = simpledialog.askstring(
            "Idea de la historia",
            "Escribe tu idea, regla o tema (déjalo como está para usar el ejemplo):",
            initialvalue=suger[estilo],
            parent=self.root
        )
        tema = (tema or "").strip() or suger[estilo]
        sel_d = simpledialog.askstring(
            "Duración",
            "Duración aproximada en segundos:\n30 = corto\n45 = recomendado\n60 = más historia",
            initialvalue="45",
            parent=self.root
        )
        try:
            duracion = float(str(sel_d or "45").replace("s", "").strip())
        except Exception:
            duracion = 45.0
        duracion = max(15.0, min(120.0, duracion))
        usar_ia = messagebox.askyesno(
            "Guion con IA",
            "¿Escribo el guion con IA (Gemini, el que ya usa MACRA)?\n\n"
            "Sí = historia nueva e irrepetible (necesita internet).\n"
            "No = uso una historia original de la biblioteca de MACRA.",
            parent=self.root
        )
        sel_v = simpledialog.askstring(
            "Voz",
            "Elige voz del NARRADOR (en los diálogos cada personaje habla con SU PROPIA voz):\n"
            "1 = Energía (Jorge, estilo viral) + voces propias por personaje (recomendado)\n"
            "2 = Narrador\n3 = Chafita rápida\n4 = Mujer (Dalia)",
            initialvalue="1",
            parent=self.root
        )
        voz = {"1": "energia", "2": "narrador", "3": "chafita", "4": "mujer"}.get((sel_v or "1").strip(), "energia")
        musica = messagebox.askyesno(
            "Música",
            "¿Le pongo música instrumental propia de fondo?",
            parent=self.root
        )

        def _tarea():
            salida = historias_animadas.generar_historia_animada(
                estilo=estilo, tema=tema, duracion=duracion, voz=voz, musica=musica,
                usar_ia=usar_ia, config_ia=CONFIG, progreso_fn=self.escribir_pantalla,
                log_fn=registrar_log, detener_event=DETENER_EVENT, visual=visual
            )
            if salida and self.pedir_confirmacion_ui("Historia Animada lista", f"Guardado en:\n{salida}\n\n¿Quieres subirlo ahorita por tu navegador?"):
                plat = self.pedir_texto_ui("¿A qué canal?", "Escribe: tiktok, youtube o instagram")
                if plat in ("tiktok", "youtube", "instagram") and redes is not None:
                    redes.subir_por_pestana_navegador(
                        salida, plat, CONFIG, preguntar_lo_hago_bro, confirmar_doble_critica,
                        self.pedir_texto_ui, registrar_log, self.escribir_pantalla, DETENER_EVENT
                    )

        self._correr_en_hilo(_tarea)

    def _estilo_historia_de_texto(self, low):
        low = str(low or "").lower()
        if any(k in low for k in ("crush", "mi amor", "romance", "enamorad", "mi novia", "mi novio", "luna")):
            return "roblox_crush"
        if "minecraft" in low:
            return "minecraft_pueblo"
        if any(k in low for k in ("en este pueblo", "roblox", "aldea", "aldeano", "pueblo")):
            return "roblox_pueblo"
        if "anime" in low or "escuela" in low or "sakura" in low:
            return "anime"
        if "isla" in low or "free fire" in low or "freefire" in low or "battle" in low:
            return "freefire_isla"
        return "roblox_pueblo"

    # ==========================================================================
    # SKILL: ANIME IA (video anime ORIGINAL con IA gratis: Pollinations + LTX/WAN + respaldo local)
    # ==========================================================================

    def skill_anime_ia(self):
        if anime_ia is None:
            self.escribir_pantalla("⚠️ Falta C:/MACRA/anime_ia.py (necesita historias_animadas.py, ha_arte.py y gradio_client para la animación IA)")
            return
        generos = anime_ia.info_generos_anime()
        claves = list(generos.keys())
        menu = "\n".join(f"{i + 1} = {generos[k]['nombre']}" for i, k in enumerate(claves))
        sel_g = simpledialog.askstring(
            "Anime IA",
            "Elige el genero anime ORIGINAL (nada de copiar animes existentes):\n" + menu,
            initialvalue="1", parent=self.root
        )
        try:
            gkey = claves[max(0, min(len(claves) - 1, int(str(sel_g or "1").strip()) - 1))]
        except Exception:
            gkey = anime_ia.normalizar_genero(sel_g)
        modo = simpledialog.askstring(
            "Anime IA",
            "Que quieres hacer?\n1 = Video anime nuevo (IA gratis: imagenes + movimiento + voz + subtitulos)\n"
            "2 = Animar UNA imagen anime mia (PNG/JPG) con IA gratis\n3 = Solo probar imagenes (no gasta cuota de video)",
            initialvalue="1", parent=self.root
        )
        modo = (modo or "1").strip()
        if modo == "3":
            idea = simpledialog.askstring("Idea", "Tema o frase para las imagenes (opcional):", parent=self.root) or None
            sel_n = simpledialog.askstring("Escenas", "Cuantas imagenes (1 a 4)?", initialvalue="2", parent=self.root)
            try:
                n_esc = max(1, min(4, int(str(sel_n or "2").strip())))
            except Exception:
                n_esc = 2

            def _tarea_pv():
                rutas = anime_ia.generar_video_anime_ia(genero=gkey, idea=idea, escenas=n_esc, usar_ia=False,
                                                        preview=True, progreso_fn=self.escribir_pantalla,
                                                        detener_event=DETENER_EVENT)
                if rutas:
                    self.escribir_pantalla("Imagenes anime listas:\n" + "\n".join(str(r) for r in rutas))
                else:
                    self.escribir_pantalla("No se pudieron generar imagenes (revisa internet o el limite gratis de Pollinations).")

            self._correr_en_hilo(_tarea_pv)
            return
        if modo == "2":
            ruta = filedialog.askopenfilename(
                title="Elige tu imagen anime (PNG/JPG)",
                filetypes=[("Imagenes", "*.png *.jpg *.jpeg *.webp *.bmp")]
            )
            if not ruta:
                return
            texto = simpledialog.askstring("Texto", "Frase que dira la voz (corta, maximo 12 palabras):",
                                           initialvalue="Mira como cobra vida mi personaje.", parent=self.root)
            mov = simpledialog.askstring(
                "Movimiento", "Movimiento en ingles (opcional; vacio = viento, pelo, ropa y camara suave):",
                parent=self.root
            ) or None
            sel_v = simpledialog.askstring("Voz", "Voz:\n1 = Energia\n2 = Narrador\n3 = Chafita\n4 = Mujer\n5 = La del genero",
                                           initialvalue="5", parent=self.root)
            voz = {"1": "energia", "2": "narrador", "3": "chafita", "4": "mujer"}.get((sel_v or "5").strip())

            def _tarea_img():
                salida = anime_ia.animar_imagen_anime(
                    ruta, texto=texto, movimiento=mov, genero=gkey, voz=voz,
                    progreso_fn=self.escribir_pantalla, log_fn=registrar_log, detener_event=DETENER_EVENT
                )
                if salida:
                    self.escribir_pantalla(f"✅ Anime IA listo: {salida}")
                else:
                    self.escribir_pantalla("❌ No se pudo animar la imagen (revisa el log).")

            self._correr_en_hilo(_tarea_img)
            return
        idea = simpledialog.askstring(
            "Idea", "Idea, tema o gancho para tu anime (vacio = la IA inventa uno viral):", parent=self.root
        ) or None
        sel_n = simpledialog.askstring(
            "Escenas", "Cuantas escenas (cada una dura ~4 s; recomendado 3 = ~12 s):", initialvalue="3", parent=self.root
        )
        try:
            n_esc = max(1, min(6, int(str(sel_n or "3").strip())))
        except Exception:
            n_esc = 3
        sel_v = simpledialog.askstring(
            "Voz", "Voz:\n1 = Energia (estilo viral)\n2 = Narrador\n3 = Chafita rapida\n4 = Mujer\n5 = La del genero",
            initialvalue="5", parent=self.root
        )
        voz = {"1": "energia", "2": "narrador", "3": "chafita", "4": "mujer"}.get((sel_v or "5").strip())
        usar_ia = messagebox.askyesno(
            "Guion con IA",
            "¿Escribo el guion con IA de texto gratis (Pollinations) segun tu idea?\n\n"
            "Si = historia nueva (necesita internet; el texto es gratis y sin cuenta).\n"
            "No = guion original de la biblioteca anime de MACRA.",
            parent=self.root
        )
        musica = messagebox.askyesno("Musica", "¿Le pongo musica instrumental propia de MACRA de fondo?", parent=self.root)

        def _tarea():
            self.escribir_pantalla("🌸 Anime IA: imagenes Pollinations (1 cada ~45 s por limite gratis) + animacion LTX-Video/WAN "
                                   "(Spaces gratis) o respaldo local 2.5D. Puede tardar varios minutos.")
            salida = anime_ia.generar_video_anime_ia(
                genero=gkey, idea=idea, escenas=n_esc, voz=voz, musica=musica, usar_ia=usar_ia,
                config_ia=CONFIG, progreso_fn=self.escribir_pantalla, log_fn=registrar_log,
                detener_event=DETENER_EVENT
            )
            if salida:
                self.escribir_pantalla(f"✅ Anime IA listo: {salida}")
                if self.pedir_confirmacion_ui("Anime IA listo", f"Guardado en:\n{salida}\n\n¿Quieres subirlo ahorita por tu navegador?"):
                    plat = self.pedir_texto_ui("¿A que canal?", "Escribe: tiktok, youtube o instagram")
                    if plat in ("tiktok", "youtube", "instagram") and redes is not None:
                        redes.subir_por_pestana_navegador(
                            salida, plat, CONFIG, preguntar_lo_hago_bro, confirmar_doble_critica,
                            self.pedir_texto_ui, registrar_log, self.escribir_pantalla, DETENER_EVENT
                        )
            else:
                self.escribir_pantalla("❌ Anime IA no genero el video. Revisa el log o intenta otra vez (la cuota gratis de los Spaces es compartida).")

        self._correr_en_hilo(_tarea)

    # ==========================================================================
    # OPCION UNICA: VIDEO VIRAL IA (todo en uno)
    # pide personajes -> juego -> idea/guion -> gameplay (opcional) -> voz -> escenas IA -> video
    # ==========================================================================

    def _guardar_personaje_png(self, origen, destino):
        try:
            from PIL import Image
            im = Image.open(origen)
            if im.mode != "RGBA":
                im = im.convert("RGBA")
            im.save(destino, "PNG")
            return True
        except Exception:
            try:
                shutil.copy2(origen, destino)
                return True
            except Exception:
                return False

    def _pedir_personajes_ui(self):
        """Pide las imagenes de los personajes (PGAMPLEYS y MACRA_GAMER). Devuelve lista de rutas o None."""
        carp = CARPETA_MACRA / "personajes"
        carp.mkdir(parents=True, exist_ok=True)
        p_pg = carp / "PGAMPLEYS.png"
        p_mc = carp / "MACRA_GAMER.png"
        if p_pg.exists() and p_mc.exists():
            if messagebox.askyesno(
                "Paso 1 · Personajes",
                "Ya tienes tus personajes guardados:\n• PGAMPLEYS.png\n• MACRA_GAMER.png\n\n¿Usar estos personajes para el video?\n\nSí = usar estos\nNo = elegir imágenes nuevas",
                parent=self.root,
            ):
                return [str(p_pg), str(p_mc)]
        r1 = filedialog.askopenfilename(title="Personaje 1: elige la imagen de PGAMPLEYS", filetypes=[("Imágenes", "*.png *.jpg *.jpeg *.webp")], parent=self.root)
        if not r1:
            return [str(p_pg), str(p_mc)] if (p_pg.exists() and p_mc.exists()) else None
        r2 = filedialog.askopenfilename(title="Personaje 2: elige la imagen de MACRA_GAMER", filetypes=[("Imágenes", "*.png *.jpg *.jpeg *.webp")], parent=self.root)
        if not r2:
            return [str(p_pg), str(p_mc)] if (p_pg.exists() and p_mc.exists()) else None
        try:
            for f in carp.iterdir():
                if f.is_file() and f.suffix.lower() in (".png", ".jpg", ".jpeg", ".webp") and f.name not in ("PGAMPLEYS.png", "MACRA_GAMER.png"):
                    f.unlink()
        except Exception:
            pass
        ok1 = self._guardar_personaje_png(r1, p_pg)
        ok2 = self._guardar_personaje_png(r2, p_mc)
        if not (ok1 and ok2):
            return None
        return [str(p_pg), str(p_mc)]

    def _elegir_una(self, titulo, grupos, preseleccionado=""):
        """Ventana modal de seleccion UNICA (doble clic o seleccionar + Elegir). Devuelve el valor o None."""
        res = {"val": None}
        top = tk.Toplevel(self.root)
        top.title(titulo)
        top.configure(bg="#11131a")
        top.attributes("-topmost", True)
        top.geometry("780x580+90+70")
        try:
            top.transient(self.root)
        except Exception:
            pass
        tk.Label(top, text="Elige UNA opción (doble clic, o selecciónala y pulsa ✅ Elegir):", font=("Segoe UI", 9, "bold"), bg="#11131a", fg="#80cbc4", anchor="w").pack(fill="x", padx=10, pady=(8, 2))
        listas = []
        for etiqueta, items in grupos:
            tk.Label(top, text=etiqueta, font=("Segoe UI", 9, "bold"), bg="#11131a", fg="#ffb300", anchor="w").pack(fill="x", padx=10, pady=(6, 1))
            marco = tk.Frame(top, bg="#11131a")
            marco.pack(fill="both", expand=True, padx=10)
            sb = tk.Scrollbar(marco, orient="vertical")
            lb = tk.Listbox(marco, selectmode="browse", activestyle="none", bg="#0b0d12", fg="#e0e6ed",
                            selectbackground="#00b0ff", selectforeground="#000", font=("Consolas", 9),
                            yscrollcommand=sb.set, exportselection=False)
            sb.config(command=lb.yview)
            sb.pack(side="right", fill="y")
            lb.pack(side="left", fill="both", expand=True)
            for it in items:
                lb.insert("end", it["texto"])
                if preseleccionado and str(it["valor"]) == str(preseleccionado):
                    lb.selection_set("end")
            listas.append((lb, [it["valor"] for it in items]))

        def _aceptar(_e=None):
            for lb, valores in listas:
                sel = lb.curselection()
                if sel:
                    res["val"] = valores[sel[0]]
                    top.destroy()
                    return
            messagebox.showinfo("Elige una", "Selecciona una opción de la lista.", parent=top)

        for lb, _v in listas:
            lb.bind("<Double-Button-1>", _aceptar)
        barra = tk.Frame(top, bg="#11131a", pady=6)
        barra.pack(fill="x", padx=10)
        tk.Button(barra, text="Cancelar", bg="#37474f", fg="white", font=("Segoe UI", 9, "bold"), relief="flat", padx=10, command=top.destroy).pack(side="right")
        tk.Button(barra, text="✅ Elegir", bg="#00b0ff", fg="#000", font=("Segoe UI", 9, "bold"), relief="flat", padx=10, command=_aceptar).pack(side="right", padx=6)
        try:
            top.grab_set()
        except Exception:
            pass
        self.root.wait_window(top)
        return res["val"]

    def _guiones_listos(self, juego):
        md = {"freefire": "04_guiones_FreeFire.md", "roblox": "03_guiones_Roblox.md", "minecraft": "02_guiones_Minecraft.md"}.get(juego, "04_guiones_FreeFire.md")
        ruta = CARPETA_PACK_VIRAL / md
        out = []
        try:
            if ruta.is_file():
                txt = ruta.read_text(encoding="utf-8", errors="replace")
                for m in re.finditer(r"^##\s+([FRG]\d)\s*·\s*«(.+?)»\s*·\s*(.*)$", txt, re.M):
                    out.append({"texto": f"📝 Guion listo {m.group(1)} · «{m.group(2)}» · {m.group(3).strip()}", "valor": m.group(1)})
        except Exception:
            pass
        return out

    def skill_video_viral_ia_todo(self):
        if not RUTA_CREAR_SHORT_FF.exists() or video_viral_pro is None:
            self.escribir_pantalla("⚠️ Falta C:/MACRA/shorts_roblox_ia/PACK_VIRAL_MINECRAFT_ROBLOX_FREEFIRE/crear_short_ff.py o video_viral_pro.py")
            return
        est = detectar_shorts_ia()
        self.escribir_pantalla("🎬 VIDEO VIRAL IA (todo en uno): personajes → juego → idea/guion → gameplay → voz → video")

        # ---- PASO 1: PERSONAJES
        personajes = self._pedir_personajes_ui()
        if personajes:
            self.escribir_pantalla("🧑‍🎤 Personajes: " + " y ".join(Path(x).name for x in personajes))
        else:
            self.escribir_pantalla("⚠️ Sin imágenes de personajes: el video se hace solo con escenas de fondo.")

        # ---- PASO 2: JUEGO
        sel_j = simpledialog.askstring("Paso 2/5 · Juego", "¿De qué juego es el video?\n1 = Free Fire\n2 = Roblox\n3 = Minecraft", parent=self.root, initialvalue="1")
        clave_j = (sel_j or "").strip().lower()
        juego = {"1": "freefire", "2": "roblox", "3": "minecraft", "freefire": "freefire", "roblox": "roblox", "minecraft": "minecraft"}.get(clave_j, "freefire")
        nom_j = {"freefire": "Free Fire", "roblox": "Roblox", "minecraft": "Minecraft"}[juego]

        # ---- PASO 3: IDEA O GUION
        grupos = []
        ideas_j = [it for it in listar_ideas_virales() if str(it.get("juego", "")).lower() == nom_j.lower()]
        if ideas_j:
            grupos.append((f"💡 Ideas virales de {nom_j} (elige 1)", ideas_j))
        guiones = self._guiones_listos(juego)
        if guiones:
            grupos.append((f"📝 Guiones listos de {nom_j} (elige 1)", guiones))
        grupos.append(("✍️ Otra cosa", [{"texto": "✍️ Escribir mi propia idea o tema...", "valor": "__custom__"}]))
        pre = ""
        for ide in (CONFIG.get("ideas_elegidas") or []):
            if any(str(ide) == str(it["valor"]) for it in ideas_j):
                pre = str(ide)
                break
        elegido = self._elegir_una(f"Paso 3/5 · Idea o guion para {nom_j}", grupos, pre)
        if not elegido:
            self.escribir_pantalla("Cancelado.")
            return
        idea_txt, guion_code = "", ""
        if elegido == "__custom__":
            t = self.pedir_texto_ui("Tu idea", f"Escribe la idea/regla para el video de {nom_j}:")
            if not t:
                return
            idea_txt = t
        elif re.match(r"^[FRG][1-9]$", str(elegido)):
            guion_code = str(elegido)
        else:
            idea_txt = str(elegido)

        # ---- PASO 4: GAMEPLAY (opcional)
        sufijo = {"freefire": "ff", "roblox": "roblox", "minecraft": "minecraft"}[juego]
        carp_game = CARPETA_SHORTS_IA / f"gameplay_{sufijo}"
        try:
            carp_game.mkdir(parents=True, exist_ok=True)
        except Exception:
            pass
        clips = [f.name for f in sorted(carp_game.iterdir()) if f.is_file() and f.suffix.lower() in EXT_CLIP_FF] if carp_game.exists() else []
        game_dir = ""
        if clips:
            if messagebox.askyesno(
                f"Paso 4/5 · Gameplay de {nom_j} (opcional)",
                f"Clips detectados en {carp_game.name}: {len(clips)}\n" + "\n".join(clips[:5])
                + "\n\n¿Usar estos clips de fondo?\n\nSí = usarlos\nNo = elegir otra carpeta o seguir sin clips",
                parent=self.root,
            ):
                game_dir = str(carp_game)
                clips = clips
            else:
                d = filedialog.askdirectory(title="Carpeta con tus clips de gameplay (Cancelar = sin clips)", parent=self.root)
                if d:
                    game_dir = d
                    try:
                        clips = [f.name for f in sorted(Path(d).iterdir()) if f.is_file() and f.suffix.lower() in EXT_CLIP_FF]
                    except Exception:
                        clips = []
        else:
            if messagebox.askyesno(
                f"Paso 4/5 · Gameplay de {nom_j} (opcional)",
                f"No hay clips en {carp_game}.\n\n¿Elegir una carpeta con tus clips de gameplay?\n\nSí = elegir carpeta\nNo = la IA dibuja las escenas (con tus personajes si los pusiste)",
                parent=self.root,
            ):
                d = filedialog.askdirectory(title="Carpeta con tus clips de gameplay", parent=self.root)
                if d:
                    game_dir = d
                    try:
                        clips = [f.name for f in sorted(Path(d).iterdir()) if f.is_file() and f.suffix.lower() in EXT_CLIP_FF]
                    except Exception:
                        clips = []

        # ---- PASO 5: VOZ
        modo_voz = "edge"
        if est["voz_clon_lista"]:
            modo_voz = "clon" if messagebox.askyesno(
                "Paso 5/5 · Voz",
                f"¿Usar TU VOZ CLONADA? (muestra: {est['voz_muestra']})\n\nSí = voz clonada\nNo = voz neuronal edge-tts",
                parent=self.root,
            ) else "edge"
        else:
            falta = "tu muestra de voz (10-30 s en C:\\MACRA\\voz_clon\\muestra)" if not est["voz_muestra"] else "el motor coqui-tts"
            if not est["voz_muestra"] and messagebox.askyesno(
                "Paso 5/5 · Voz",
                f"Aún no puedo clonar tu voz: falta {falta}.\n\n¿Elegir ahora un audio con tu voz (10-30 s hablando normal)?\n\nSí = elegir audio (se usa voz clonada)\nNo = usar voz neuronal edge-tts",
                parent=self.root,
            ):
                ruta_v = filedialog.askopenfilename(title="Tu muestra de voz (10-30 s hablando normal)", filetypes=[("Audio", "*.mp3 *.wav *.m4a *.ogg *.flac *.aac")], parent=self.root)
                if ruta_v:
                    CARPETA_VOZ_CLON.mkdir(parents=True, exist_ok=True)
                    try:
                        for f in CARPETA_VOZ_CLON.iterdir():
                            if f.is_file() and f.suffix.lower() in EXT_AUDIO_MUESTRA:
                                f.unlink()
                        shutil.copy2(ruta_v, CARPETA_VOZ_CLON / Path(ruta_v).name)
                    except Exception:
                        pass
                    est = detectar_shorts_ia()
                    if est["voz_clon_lista"]:
                        modo_voz = "clon"

        # ---- ESCENAS IA (solo si no hay gameplay)
        usar_ia = False
        if not game_dir:
            usar_ia = messagebox.askyesno(
                "Escenas IA (opcional)",
                "No hay clips de gameplay.\n\n¿Dibujar también las escenas con IA (FLUX Kontext)?\n\nSí = escenas IA (tarda ~30-40 s por escena)\nNo = escenas ilustradas con tus personajes",
                parent=self.root,
            )

        # ---- RESUMEN + CONFIRMAR
        que = f"guion listo {guion_code}" if guion_code else f"idea: {idea_txt[:80]}"
        resumen = (
            f"🎬 VIDEO VIRAL IA — resumen\n\n• Juego: {nom_j}\n• {que}\n"
            f"• Personajes: {', '.join(Path(x).name for x in personajes) if personajes else 'sin imágenes'}\n"
            f"• Gameplay: {(Path(game_dir).name + ' (' + str(len(clips)) + ' clips)') if game_dir else 'escenas generadas por MACRA'}\n"
            f"• Voz: {'CLONADA de ti' if modo_voz == 'clon' else 'edge-tts'}\n• Escenas IA FLUX: {'sí' if usar_ia else 'no'}"
        )
        if not self.pedir_confirmacion_ui("¿Lo hago bro?", resumen):
            self.escribir_pantalla("Cancelado; no se generó nada.")
            return
        nombre = simpledialog.askstring("Nombre del video (opcional)", "Nombre del MP4 (Enter = automático):", parent=self.root) or ""

        def _tarea():
            cmd = [sys.executable, "-X", "utf8", str(RUTA_CREAR_SHORT_FF), "--juego", juego, "--voz", modo_voz]
            if idea_txt:
                cmd += ["--idea", idea_txt]
            else:
                cmd += ["--guion", guion_code or "F1"]
            if game_dir:
                cmd += ["--gameplay", game_dir]
            if usar_ia:
                cmd += ["--ia"]
            if nombre.strip():
                cmd += ["--salida", nombre.strip()]
            self.escribir_pantalla("🎬 Generando video... (voz + escenas + subtítulos + montaje)")
            try:
                proc = subprocess.Popen(
                    cmd, cwd=str(CARPETA_PACK_VIRAL), stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                    text=True, encoding="utf-8", errors="replace", creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                )
            except Exception as e:
                self.escribir_pantalla(f"⚠️ No se pudo iniciar crear_short_ff.py: {e}")
                return
            buffer = []
            for linea in proc.stdout:
                linea = (linea or "").rstrip()
                if not linea:
                    continue
                buffer.append(linea)
                if any(t in linea for t in ("Guion", "Voz ", "Renderizando", "VIDEO", "LISTO", "ERROR", "AVISO", "Gameplay", "Escenas", "Clon", "clon", "personaje")):
                    self.escribir_pantalla(linea[:200])
            rc = proc.wait()
            if rc == 0:
                videos = sorted((CARPETA_MACRA / "videos_creados").glob("*.mp4"), key=lambda q: q.stat().st_mtime, reverse=True)
                ruta = str(videos[0]) if videos else ""
                self.escribir_pantalla(f"✅ Video listo: {ruta}")
                registrar_log(f"VIDEO VIRAL IA TODO EN UNO: {ruta} | {nom_j} | {que} | voz={modo_voz}")
                if ruta and self.pedir_confirmacion_ui("Video Viral IA listo", f"Guardado en:\n{ruta}\n\n¿Subirlo ahorita por tu navegador?"):
                    plat = self.pedir_texto_ui("¿A qué canal?", "Escribe: tiktok, youtube o instagram")
                    if plat in ("tiktok", "youtube", "instagram") and redes is not None:
                        redes.subir_por_pestana_navegador(
                            ruta, plat, CONFIG, preguntar_lo_hago_bro, confirmar_doble_critica,
                            self.pedir_texto_ui, registrar_log, self.escribir_pantalla, DETENER_EVENT
                        )
            else:
                self.escribir_pantalla(f"⚠️ El video no se generó (código {rc}). Últimas líneas:\n" + "\n".join(buffer[-4:]))

        self._correr_en_hilo(_tarea)

    # ==========================================================================
    # SELECCION MULTIPLE: una o varias carpetas de skill + ideas virales
    # ==========================================================================

    def _dialogo_multiseleccion(self, titulo, grupos, seleccionados=None):
        """Ventana modal con listas de seleccion MULTIPLE (clic = activar/desactivar; Ctrl/Shift = varias).
        grupos = [(etiqueta, [{"texto":..., "valor":...}, ...]), ...]. Devuelve lista de valores o None."""
        seleccionados = set(str(x) for x in (seleccionados or []))
        res = {"ok": False, "vals": []}
        top = tk.Toplevel(self.root)
        top.title(titulo)
        top.configure(bg="#11131a")
        top.attributes("-topmost", True)
        top.geometry("760x660+90+60")
        try:
            top.transient(self.root)
        except Exception:
            pass
        tk.Label(top, text="Selección múltiple: clic en cada elemento para elegir uno o varios (Ctrl/Shift también).",
                 font=("Segoe UI", 9, "bold"), bg="#11131a", fg="#80cbc4", anchor="w").pack(fill="x", padx=10, pady=(8, 2))
        listas = []
        for etiqueta, items in grupos:
            tk.Label(top, text=etiqueta, font=("Segoe UI", 9, "bold"), bg="#11131a", fg="#ffb300", anchor="w").pack(fill="x", padx=10, pady=(6, 1))
            marco = tk.Frame(top, bg="#11131a")
            marco.pack(fill="both", expand=True, padx=10)
            sb = tk.Scrollbar(marco, orient="vertical")
            lb = tk.Listbox(marco, selectmode="multiple", activestyle="none", bg="#0b0d12", fg="#e0e6ed",
                            selectbackground="#00b0ff", selectforeground="#000", font=("Consolas", 9),
                            yscrollcommand=sb.set, exportselection=False)
            sb.config(command=lb.yview)
            sb.pack(side="right", fill="y")
            lb.pack(side="left", fill="both", expand=True)
            for it in items:
                lb.insert("end", it["texto"])
                if str(it["valor"]) in seleccionados:
                    lb.selection_set("end")
            listas.append((lb, [it["valor"] for it in items]))

        def _agregar_carpeta():
            d = filedialog.askdirectory(title="Elige una carpeta de skill (con SKILL.md dentro)", parent=top)
            if not d:
                return
            base = Path(d)
            encontradas = []
            if (base / "SKILL.md").is_file():
                encontradas = [base]
            else:
                try:
                    encontradas = [h for h in sorted(base.iterdir()) if h.is_dir() and (h / "SKILL.md").is_file()]
                    if not encontradas and list(base.glob("*.json")):
                        encontradas = [base]
                except Exception:
                    encontradas = []
            if not encontradas:
                messagebox.showinfo("Sin skills", f"En esa carpeta no encontré SKILL.md ni skills JSON:\n{base}", parent=top)
                return
            lb, valores = listas[0]
            for ruta in encontradas:
                r = str(ruta.resolve())
                if r in valores:
                    continue
                txt = ""
                try:
                    txt = (ruta / "SKILL.md").read_text(encoding="utf-8", errors="replace")[:800]
                except Exception:
                    pass
                desc = ""
                if txt:
                    m = re.search(r"^description:\s*(.+)$", txt, re.M)
                    desc = (m.group(1).strip().strip('"\'') if m else "")[:60]
                lb.insert("end", f"📁 {ruta.name}  ({desc or 'agregada'})  ·  {r}")
                valores.append(r)

        def _aceptar():
            vals, vistos = [], set()
            for lb, valores in listas:
                for idx in lb.curselection():
                    v = valores[idx]
                    if v not in vistos:
                        vistos.add(v)
                        vals.append(v)
            res["vals"] = vals
            res["ok"] = True
            top.destroy()

        barra = tk.Frame(top, bg="#11131a", pady=6)
        barra.pack(fill="x", padx=10)
        tk.Button(barra, text="➕ Agregar carpeta de skill...", bg="#455a64", fg="white", font=("Segoe UI", 9, "bold"), relief="flat", padx=8, command=_agregar_carpeta).pack(side="left")
        tk.Button(barra, text="Cancelar", bg="#37474f", fg="white", font=("Segoe UI", 9, "bold"), relief="flat", padx=10, command=top.destroy).pack(side="right")
        tk.Button(barra, text="✅ Usar selección", bg="#00b0ff", fg="#000", font=("Segoe UI", 9, "bold"), relief="flat", padx=10, command=_aceptar).pack(side="right", padx=6)
        try:
            top.grab_set()
        except Exception:
            pass
        self.root.wait_window(top)
        return res["vals"] if res["ok"] else None

    def skill_elegir_skills_o_ideas(self):
        carpetas = listar_carpetas_skills()
        ideas = listar_ideas_virales()
        grupos = [
            (f"📁 Carpetas de SKILLS ({len(carpetas)}) — elige una o varias", carpetas),
            (f"💡 IDEAS virales del pack ({len(ideas)}) — elige una o varias", ideas),
        ]
        previas = list(CONFIG.get("skills_carpetas") or []) + list(CONFIG.get("ideas_elegidas") or [])
        res = self._dialogo_multiseleccion("Elegir Skills y/o Ideas", grupos, previas)
        if res is None:
            self.escribir_pantalla("Selección cancelada; se queda lo que ya tenías.")
            return
        carp, ide = [], []
        for v in res:
            if isinstance(v, str) and Path(v).is_dir():
                carp.append(v)
            else:
                ide.append(v)
        CONFIG["skills_carpetas"] = carp
        CONFIG["ideas_elegidas"] = ide
        guardar_config()
        self.escribir_pantalla(f"📁 Skills elegidas ({len(carp)}): " + (", ".join(Path(c).name for c in carp[:10]) or "ninguna"))
        self.escribir_pantalla(f"💡 Ideas elegidas ({len(ide)}): " + ("; ".join(i[:70] for i in ide[:4]) or "ninguna"))
        registrar_log(f"SELECCION SKILLS/IDEAS: {len(carp)} carpeta(s), {len(ide)} idea(s)")
        try:
            if macra_agent is not None and hasattr(macra_agent, "listar_todas_las_skills"):
                self.escribir_pantalla(f"🧠 El agente ahora ve {len(macra_agent.listar_todas_las_skills())} skills (incluye las elegidas).")
        except Exception:
            pass

    # ==========================================================================
    # SKILL: SHORT FREE FIRE AUTOMATICO (la IA hace todo con tu voz; tu pones el gameplay)
    # ==========================================================================

    def skill_short_ff_auto(self):
        est = detectar_shorts_ia()
        if not RUTA_CREAR_SHORT_FF.exists():
            self.escribir_pantalla("⚠️ Falta C:/MACRA/shorts_roblox_ia/PACK_VIRAL_MINECRAFT_ROBLOX_FREEFIRE/crear_short_ff.py")
            return
        if video_viral_pro is None:
            self.escribir_pantalla("⚠️ Falta C:/MACRA/video_viral_pro.py")
            return
        idea_sel = ""
        ideas_guardadas = [str(x) for x in (CONFIG.get("ideas_elegidas") or []) if str(x).strip()]
        if ideas_guardadas and messagebox.askyesno(
            "Idea elegida",
            "Tienes idea(s) elegidas en 'Elegir Skills / Ideas':\n\n• " + "\n• ".join(i[:110] for i in ideas_guardadas[:5])
            + "\n\n¿La IA escribe el guion completo con la primera idea?\n\nSí = usar esa idea (guion con IA)\nNo = escribir F1, F2, F3 o la ruta de un .txt",
            parent=self.root,
        ):
            idea_sel = ideas_guardadas[0].strip()
        if idea_sel:
            g = idea_sel
        else:
            g = self.pedir_texto_ui("Short Free Fire automatico", "¿Qué guion? Escribe F1, F2 o F3 (del pack) o la ruta de tu .txt (1a linea = titulo):")
            g = (g or "F1").strip() or "F1"
        if est["voz_clon_lista"]:
            detalle = f"Voz detectada: CLONADA de ti (muestra: {est['voz_muestra']})."
        elif not est["voz_muestra"]:
            detalle = "Voz detectada: edge-tts de respaldo (aun no hay muestra de tu voz en C:/MACRA/voz_clon/muestra)."
        else:
            detalle = "Voz detectada: edge-tts de respaldo (hay muestra pero falta el motor coqui-tts)."
        usar_clon = messagebox.askyesno(
            "Voz del Short",
            detalle + "\n\n¿Usar tu VOZ CLONADA?\n\nSí = clonar tu voz (si falta algo, usa edge de respaldo)\nNo = voz neuronal edge-tts",
            parent=self.root,
        )
        modo_voz = "clon" if usar_clon else "edge"
        game_dir = str(CARPETA_GAMEPLAY_FF)
        CARPETA_GAMEPLAY_FF.mkdir(parents=True, exist_ok=True)
        if messagebox.askyesno(
            "Gameplay de Free Fire",
            f"Clips en gameplay_ff: {len(est['gameplay_ff'])}" + (("\n" + ", ".join(est["gameplay_ff"][:5])) if est["gameplay_ff"] else "\n(sin clips: la IA dibuja las escenas)") + "\n\n¿Usar otra carpeta de clips?",
            parent=self.root,
        ):
            d = filedialog.askdirectory(title="Carpeta con tus clips de Free Fire", parent=self.root)
            if d:
                game_dir = d
        nombre = simpledialog.askstring("Nombre del video", "Nombre del MP4 (opcional; se guarda en videos_creados):", parent=self.root) or ""

        def _tarea():
            cmd = [sys.executable, "-X", "utf8", str(RUTA_CREAR_SHORT_FF)]
            cmd += (["--idea", g] if idea_sel else ["--guion", g])
            cmd += ["--voz", modo_voz, "--gameplay", game_dir]
            if nombre.strip():
                cmd += ["--salida", nombre.strip()]
            self.escribir_pantalla(f"🎬 Creando Short de Free Fire ({g}) con voz {modo_voz}...")
            try:
                proc = subprocess.Popen(
                    cmd, cwd=str(CARPETA_PACK_VIRAL), stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                    text=True, encoding="utf-8", errors="replace", creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                )
            except Exception as e:
                self.escribir_pantalla(f"⚠️ No se pudo iniciar crear_short_ff.py: {e}")
                return
            buffer = []
            for linea in proc.stdout:
                linea = (linea or "").rstrip()
                if not linea:
                    continue
                buffer.append(linea)
                if any(t in linea for t in ("Voz ", "Renderizando", "VIDEO", "LISTO", "ERROR", "AVISO", "Guion:", "Gameplay:", "Escenas:", "Clon", "clon")):
                    self.escribir_pantalla(linea[:200])
            rc = proc.wait()
            if rc == 0:
                videos = sorted((CARPETA_MACRA / "videos_creados").glob("*.mp4"), key=lambda q: q.stat().st_mtime, reverse=True)
                ruta = str(videos[0]) if videos else ""
                self.escribir_pantalla(f"✅ Short de Free Fire listo: {ruta}")
                registrar_log(f"SHORT FF AUTO: {ruta} | guion={g} voz={modo_voz}")
                if ruta and self.pedir_confirmacion_ui("Short de Free Fire listo", f"Guardado en:\n{ruta}\n\n¿Quieres subirlo ahorita por tu navegador?"):
                    plat = self.pedir_texto_ui("¿A qué canal?", "Escribe: tiktok, youtube o instagram")
                    if plat in ("tiktok", "youtube", "instagram") and redes is not None:
                        redes.subir_por_pestana_navegador(
                            ruta, plat, CONFIG, preguntar_lo_hago_bro, confirmar_doble_critica,
                            self.pedir_texto_ui, registrar_log, self.escribir_pantalla, DETENER_EVENT
                        )
            else:
                cola = "\n".join(buffer[-4:])
                self.escribir_pantalla(f"⚠️ El Short no se generó (código {rc}). Últimas líneas:\n{cola}")

        self._correr_en_hilo(_tarea)

    # ==========================================================================
    # SKILL: CLONAR MI VOZ (muestra + prueba con XTTS-v2)
    # ==========================================================================

    def skill_voz_clon(self):
        est = detectar_shorts_ia()
        self.escribir_pantalla(
            "🎙️ Mi Voz Clonada -> motor coqui-tts: " + ("✅ instalado" if est["voz_motor"] else "❌ falta (pip install coqui-tts)")
            + " | muestra: " + (est["voz_muestra"] or "❌ falta")
        )
        if not est["voz_muestra"]:
            if messagebox.askyesno(
                "Mi Voz Clonada",
                "Aún no hay muestra de tu voz.\n\n¿Elegir un audio que ya tengas (mp3/wav/m4a/ogg)?\n\nRecomendado: 10-30 seg hablando normal, sin música ni ruido.",
                parent=self.root,
            ):
                ruta = filedialog.askopenfilename(title="Tu muestra de voz", filetypes=[("Audio", "*.mp3 *.wav *.m4a *.ogg *.flac *.aac")])
                if ruta:
                    CARPETA_VOZ_CLON.mkdir(parents=True, exist_ok=True)
                    try:
                        for f in CARPETA_VOZ_CLON.iterdir():
                            if f.is_file() and f.suffix.lower() in EXT_AUDIO_MUESTRA:
                                f.unlink()
                    except Exception:
                        pass
                    shutil.copy2(ruta, CARPETA_VOZ_CLON / Path(ruta).name)
                    self.escribir_pantalla(f"✅ Muestra guardada: {Path(ruta).name}")
                    est = detectar_shorts_ia()
        if not est["voz_muestra"]:
            return
        if not est["voz_motor"]:
            self.escribir_pantalla("⚠️ Falta el motor. Ejecuta una vez: C:\\MACRA\\venv\\Scripts\\python.exe -m pip install coqui-tts")
            return
        texto = self.pedir_texto_ui("Probar mi voz clonada", "Escribe una frase para oírla con TU voz (la primera vez descarga el modelo ~1.8 GB y tarda):") or ""
        if not texto.strip():
            return

        def _tarea():
            vc = voz_clon
            if vc is None:
                try:
                    import importlib
                    vc = importlib.import_module("voz_clon")
                except Exception as e:
                    self.escribir_pantalla(f"⚠️ No se pudo cargar voz_clon.py: {e}")
                    return
            salida = str(CARPETA_MACRA / "voz_clon" / "prueba_voz.mp3")
            self.escribir_pantalla("🎙️ Generando prueba con tu muestra (la primera vez tarda por la descarga del modelo)...")
            ok = vc.clonar(texto.strip(), salida)
            if ok:
                self.escribir_pantalla(f"✅ Prueba lista: {salida}")
                registrar_log("VOZ CLONADA: prueba generada")
                try:
                    os.startfile(salida)
                except Exception:
                    pass
            else:
                self.escribir_pantalla("⚠️ No se pudo clonar la voz. Revisa los mensajes de arriba.")

        self._correr_en_hilo(_tarea)

    # ==========================================================================
    # PACK VIRAL (Minecraft / Roblox / Free Fire)
    # ==========================================================================

    def abrir_pack_viral(self):
        est = detectar_shorts_ia()
        for d in (CARPETA_GAMEPLAY_FF, CARPETA_VOZ_CLON):
            try:
                d.mkdir(parents=True, exist_ok=True)
            except Exception:
                pass
        carp = CARPETA_PACK_VIRAL if CARPETA_PACK_VIRAL.exists() else CARPETA_SHORTS_IA
        if carp.exists():
            try:
                os.startfile(str(carp))
            except Exception:
                pass
        self.escribir_pantalla(
            "📦 Pack Viral: " + ("✅" if est["pack_viral"] else "❌ falta")
            + " | guiones FF: " + ("✅" if est["guiones_ff"] else "❌")
            + " | prompts IA: " + ("✅" if est["prompts_ia"] else "❌")
            + " | kit Roblox: " + ("✅" if est["kit_roblox"] else "❌")
            + f" | clips FF: {len(est['gameplay_ff'])}"
            + " | muestra voz: " + (est["voz_muestra"] or "falta")
        )

    def skill_gestionar_skills(self):
        if macra_agent is None:
            return
        op = simpledialog.askstring("MACRA Skills", "1 = Instalar desde GitHub\n2 = Carpeta C:/MACRA/skills\n3 = Elegir una o varias carpetas de skill / ideas", parent=self.root)
        if op == "1":
            url = simpledialog.askstring("GitHub", "Pega el link de GitHub:", parent=self.root)
            if url:
                self._correr_en_hilo(lambda: self.escribir_pantalla(macra_agent.instalar_skill_desde_github(url, preguntar_lo_hago_bro, registrar_log, self.escribir_pantalla)[1]))
        elif op == "2":
            os.startfile(str(CARPETA_SKILLS))
        elif op == "3":
            self.skill_elegir_skills_o_ideas()

    def skill_agente_visual(self):
        if not hasattr(vision, "pedir_siguiente_paso_agente"):
            return
        sel = simpledialog.askstring("Agente Visual", "1 = Premiere | 2 = CapCut | 3 = Filmora | 4 = After Effects", parent=self.root)
        mapa = {"1": "Premiere", "2": "CapCut", "3": "Filmora", "4": "After Effects"}
        programa = mapa.get((sel or "").strip())
        if not programa:
            return
        objetivo = simpledialog.askstring("Objetivo", "¿Qué hacemos en el editor?", parent=self.root)
        if not objetivo:
            return
        if "macra mira" not in (simpledialog.askstring("Permiso", "Escribe: MACRA mira y haz click", parent=self.root) or "").lower():
            return
        piloto = messagebox.askyesno("Piloto", "¿Piloto automático (hasta 12 pasos; paras con 🛑 PARAR)?", parent=self.root)

        def _tarea():
            historial = []
            cmd_perm = "MACRA mira y MACRA haz click y MACRA escribe esto"
            conf_paso = None if piloto else preguntar_lo_hago_bro
            for paso in range(1, 13):
                if DETENER_EVENT.is_set():
                    break
                dec = vision.pedir_siguiente_paso_agente(objetivo, programa, historial, CONFIG)
                accion = dec.get("accion", "error")
                self.escribir_pantalla(f"👀 [{paso}/12] {accion} -> {dec.get('razon','')}")
                if accion in ("error", "terminado"):
                    break
                if accion == "click":
                    manos.hacer_click(cmd_perm, dec.get("x"), dec.get("y"), 1, "left", conf_paso, registrar_log, None)
                elif accion == "escribir":
                    manos.escribir_texto(cmd_perm, dec.get("texto", ""), dec.get("enter", False), False, conf_paso, registrar_log, None)
                elif accion == "atajo":
                    manos.presionar_atajo(cmd_perm, dec.get("teclas", []), conf_paso, registrar_log, None)
                time.sleep(1.1)

        self._correr_en_hilo(_tarea)

    def skill_config_canales(self):
        can = CONFIG.setdefault("canales", {})
        for campo, titulo in [("marca", "Marca"), ("youtube", "YouTube"), ("tiktok", "TikTok"), ("instagram", "Instagram")]:
            val = simpledialog.askstring("Canal", f"{titulo}\nActual: {can.get(campo, '')}", parent=self.root)
            if val is not None and val.strip():
                can[campo] = val.strip()
        guardar_config()
        self.escribir_pantalla("📣 Canales actualizados.")

    def skill_dividir_personaje_ps(self):
        img = filedialog.askopenfilename(title="Elige personaje", initialdir=str(CARPETA_MACRA / "imagenes"), filetypes=[("Imágenes", "*.png *.jpg")])
        if img:
            self._correr_en_hilo(lambda: subprocess.Popen([buscar_photoshop_exe(), "-r", _generar_scripts_ps_ae(img, self.escribir_pantalla)[0]]))

    def skill_animar_rig_ae(self):
        img = filedialog.askopenfilename(title="Elige personaje", initialdir=str(CARPETA_MACRA / "imagenes"), filetypes=[("Imágenes", "*.png *.jpg")])
        if img:
            def _t():
                _, ruta_ae, _ = _generar_scripts_ps_ae(img, self.escribir_pantalla)
                with open(ruta_ae, "r", encoding="utf-8") as f:
                    after_effects.enviar_orden_puente("ae", f.read(), log_fn=registrar_log)
            self._correr_en_hilo(_t)

    def skill_vision_en_vivo(self):
        if hasattr(vision, "abrir_pantalla_en_vivo"):
            vision.abrir_pantalla_en_vivo(self.root, CONFIG, 2.5, True)

    def skill_diagnosticar_error(self):
        if hasattr(vision, "diagnosticar_error_en_pantalla"):
            self._correr_en_hilo(lambda: self.escribir_pantalla(vision.diagnosticar_error_en_pantalla(CONFIG, preguntar_lo_hago_bro, registrar_log, self.escribir_pantalla)))

    def skill_video_imagenes(self):
        if redes is not None:
            self._correr_en_hilo(lambda: redes.crear_video_desde_imagenes(str(CARPETA_MACRA / "imagenes"), True, 3.0, "", "", confirmar_fn=preguntar_lo_hago_bro, log_fn=registrar_log, progreso_fn=self.escribir_pantalla))

    def skill_subir_navegador(self):
        if redes is not None:
            vid = filedialog.askopenfilename(title="Video", initialdir=str(CARPETA_MACRA / "videos_creados"), filetypes=[("Videos", "*.mp4")])
            plat = (simpledialog.askstring("Canal", "youtube | tiktok | instagram", parent=self.root) or "").lower().strip()
            if vid and plat in ("youtube", "tiktok", "instagram"):
                self._correr_en_hilo(lambda: redes.subir_por_pestana_navegador(vid, plat, CONFIG, preguntar_lo_hago_bro, confirmar_doble_critica, self.pedir_texto_ui, registrar_log, self.escribir_pantalla, DETENER_EVENT))

    def skill_youtube_todo_junto(self):
        if redes is not None:
            vid = filedialog.askopenfilename(title="Video crudo", filetypes=[("Videos", "*.mp4")])
            if vid:
                self._correr_en_hilo(lambda: redes.flujo_todo_junto_youtube(vid, True, "", "", "private", CONFIG, preguntar_lo_hago_bro, confirmar_doble_critica, registrar_log, self.escribir_pantalla))

    def skill_auto_editar(self):
        vid = filedialog.askopenfilename(title="Video a editar", filetypes=[("Videos", "*.mp4")])
        if vid and editor_video:
            self._correr_en_hilo(lambda: editor_video.auto_editar_sin_silencios(vid, Path(vid).stem + "_edit.mp4", 0.03, True, CONFIG.get("carpeta_ae", ""), preguntar_lo_hago_bro, registrar_log, self.escribir_pantalla))

    def skill_mirar_pantalla(self):
        self._correr_en_hilo(lambda: self.escribir_pantalla(vision.mirar_pantalla("MACRA mira", CONFIG, preguntar_lo_hago_bro, registrar_log, self.escribir_pantalla) or ""))

    def skill_abrir_app(self):
        app = simpledialog.askstring("Abrir", "¿Qué app abrimos?", parent=self.root)
        if app:
            lista = buscar_apps_instaladas(app)
            if lista and preguntar_lo_hago_bro(f"Abrir '{lista[0]['nombre']}'"):
                os.startfile(lista[0]["destino"])

    def skill_conector_adobe(self):
        op = simpledialog.askstring("Adobe", "1 = Instalar | 2 = AE | 3 = Premiere", parent=self.root)
        if op == "1":
            self._correr_en_hilo(lambda: after_effects.instalar_conectores_adobe(preguntar_lo_hago_bro, registrar_log, lambda m: self.escribir_pantalla(m)))

    # ==========================================================================
    # SKILL: LIMPIAR PC / APPS QUE NO USO / RENDIMIENTO
    # ==========================================================================

    def skill_limpiar_pc(self):
        if optimizador_pc is None:
            messagebox.showerror("MACRA", "No se encontro C:/MACRA/optimizador_pc.py", parent=self.root)
            return
        self.escribir_pantalla("🧹 Abriendo MACRA Limpieza y Rendimiento (PC)...")
        def _t():
            try:
                optimizador_pc.panel_pc(parent=self.root, progreso_fn=lambda m: self.escribir_pantalla("🧹 " + str(m)))
            except Exception as e:
                self.escribir_pantalla(f"[ERROR limpiar PC]: {e}")
        threading.Thread(target=_t, daemon=True).start()

    def _comando_limpieza(self, low, msg):
        """Comandos rapidos de limpieza/rendimiento escritos en el chat de MACRA."""
        if optimizador_pc is None:
            return "No se encontro optimizador_pc.py en C:/MACRA."
        try:
            if low.startswith(("desinstalar ", "quitar app ", "borrar app ", "eliminar app ")):
                nombre = msg
                for pre in ("desinstalar ", "quitar app ", "borrar app ", "eliminar app "):
                    if low.startswith(pre):
                        nombre = msg[len(pre):].strip()
                        break
                app = optimizador_pc.buscar_app(nombre)
                if not app:
                    return f"No encontre ninguna app instalada que se llame o contenga '{nombre}'. Escribe 'apps instaladas' para ver la lista."
                detalle = f"¿Desinstalar '{app['nombre']}' ({optimizador_pc._fmt_mb(app.get('tamano_mb'))})?"
                if not self.pedir_confirmacion_ui("Desinstalar app", detalle + "\n\nSe abrira el desinstalador (algunas apps piden confirmar en su propia ventana)."):
                    return "Va, no la desinstalo."
                ok, m = optimizador_pc.desinstalar_app(app, silencioso=True)
                return m
            if any(k in low for k in ("apps instaladas", "aplicaciones instaladas", "apps pesadas", "que apps tengo")):
                apps = optimizador_pc.listar_apps()
                total = sum(float(a.get("tamano_mb") or 0) for a in apps)
                lineas = [f"Tienes {len(apps)} apps instaladas (~{optimizador_pc._fmt_mb(total)}). Las mas pesadas:"]
                for a in apps[:12]:
                    lineas.append(f"  • {a['nombre']} ({optimizador_pc._fmt_mb(a.get('tamano_mb'))})")
                lineas.append("\nAbre '🧹 Limpiar PC / Apps' para ver la lista completa y desinstalar lo que ya no uses, o escribe: desinstalar <nombre>")
                return "\n".join(lineas)
            if any(k in low for k in ("mis apps que no uso", "apps que no uso", "candidatas", "apps viejas")):
                cands = optimizador_pc.candidatas_a_quitar()
                lineas = [f"Apps grandes o viejas para revisar ({len(cands)}):"]
                for a in cands[:15]:
                    lineas.append(f"  • {a['nombre']} ({optimizador_pc._fmt_mb(a.get('tamano_mb'))}) - {a['motivo']}")
                lineas.append("\nNo desinstalo nada sin tu permiso: dime 'desinstalar <nombre>' o abre el panel 🧹.")
                return "\n".join(lineas)
            if any(k in low for k in ("rendimiento", "estado del pc", "como esta mi pc", "como está mi pc", "memoria ram", "cpu", "optimizar pc", "acelera mi pc", "laguea")):
                est = optimizador_pc.estado_sistema()
                lineas = [
                    f"📊 Estado de tu PC:",
                    f"  CPU: {est.get('cpu_pct')}%  |  RAM: {est.get('ram_usada_gb')}/{est.get('ram_total_gb')} GB ({est.get('ram_pct')}%)",
                    f"  Disco: libre {est.get('disco_libre_gb')} GB de {est.get('disco_total_gb')} GB (usado {est.get('disco_usado_pct')}%)",
                    f"  Encendido hace {est.get('uptime_h')} h  |  Procesos: {est.get('num_procesos')}",
                    "Procesos que mas RAM gastan:",
                ]
                for p in optimizador_pc.procesos_pesados(6):
                    lineas.append(f"  • {p['nombre']} - {p['ram_mb']} MB (PID {p['pid']})")
                lineas.append("\nAbre '🧹 Limpiar PC / Apps' para cerrar procesos, quitar programas de inicio y limpiar temporales.")
                return "\n".join(lineas)
            if any(k in low for k in ("programas de inicio", "inicio de windows", "arranque")):
                ini = optimizador_pc.listar_inicio()
                lineas = [f"Programas que arrancan con Windows ({len(ini)}):"]
                for a in ini[:15]:
                    lineas.append(f"  • [{a['origen']}] {a['nombre']}")
                lineas.append("\nEn el panel 🧹 puedes quitar del arranque los que no necesites (con respaldo para restaurarlos).")
                return "\n".join(lineas)
            if any(k in low for k in ("limpiar pc", "limpiar mi pc", "liberar espacio", "limpiar temporales", "limpiar mi compu", "limpieza")):
                est = optimizador_pc.tamano_temporales_estimado(3)
                resp = (f"Puedes liberar ~{est.get('total_mb', 0)} MB en temporales de mas de 3 dias. "
                        "Te abro el panel 🧹 en la pestana 'Limpiar' para que le des al boton (ahí tambien puedes vaciar la papelera).")
                self.root.after(0, self.skill_limpiar_pc)
                return resp
            # palabras sueltas relacionadas: abrir panel
            if any(k in low for k in ("limpiar", "limpieza", "optimizar", "rendimiento")):
                self.root.after(0, self.skill_limpiar_pc)
                return "Te abrí el panel 🧹 MACRA Limpieza y Rendimiento."
        except Exception as e:
            return f"[Error limpieza PC]: {e}"
        return ""

    def abrir_carpeta_videos_creados(self):
        carp = CARPETA_MACRA / "videos_creados"
        carp.mkdir(parents=True, exist_ok=True)
        os.startfile(str(carp))

    def abrir_config_api(self):
        key = simpledialog.askstring("API", "Pega tu API Key de Gemini:", parent=self.root)
        if key:
            CONFIG["ai_provider"] = "gemini"
            CONFIG["ai_api_key"] = key.strip()
            CONFIG["ai_model"] = "gemini-3.6-flash"
            guardar_config()
        self.actualizar_estado_api()

    def escuchar_voz(self):
        def _t():
            txt = voz.escuchar()
            if txt:
                self.root.after(0, lambda: (self.entrada_chat.delete(0, "end"), self.entrada_chat.insert(0, txt), self.enviar_chat()))
        self._correr_en_hilo(_t)

    def enviar_chat(self):
        msg = self.entrada_chat.get().strip()
        if not msg:
            return
        self.entrada_chat.delete(0, "end")
        self.escribir_pantalla(f"\nYosef: {msg}")

        def _tarea():
            low = msg.lower()
            if optimizador_pc is not None and any(k in low for k in (
                "limpiar", "limpieza", "liberar espacio", "temporales", "desinstalar", "quitar app",
                "borrar app", "eliminar app", "apps instaladas", "aplicaciones instaladas",
                "apps que no uso", "candidatas", "apps viejas", "rendimiento", "estado del pc",
                "como esta mi pc", "como está mi pc", "optimizar pc", "laguea", "programas de inicio",
                "inicio de windows", "arranque", "memoria ram", "que apps tengo", "apps pesadas",
            )):
                resp = self._comando_limpieza(low, msg)
                if resp:
                    self.escribir_pantalla(f"MACRA: {resp}")
                    registrar_log(f"CHAT-LIMPIEZA: Yosef='{msg[:50]}' | MACRA='{resp[:60]}'")
                    if MODO_VOZ:
                        voz.hablar(resp[:400], usar_voz=True)
                    return
            if any(k in low for k in ("elegir skill", "elegir skills", "carpeta de skill", "carpetas de skill", "seleccionar skill", "seleccionar skills", "elegir idea", "elegir ideas", "seleccionar idea", "seleccionar ideas", "ideas virales", "elegir carpeta")):
                resp = "📁 Te abro la selección múltiple de carpetas de skill e ideas virales."
                self.escribir_pantalla(f"MACRA: {resp}")
                registrar_log(f"CHAT-SELECCION: Yosef='{msg[:50]}' | {resp[:60]}")
                self.root.after(0, self.skill_elegir_skills_o_ideas)
                return
            if any(k in low for k in ("short ff", "short de free fire", "short free fire", "short automatico", "short automático", "shorts automaticos", "shorts automáticos", "short con mi voz", "short con mi voz clonada", "video viral ia", "video viral todo en uno", "haz el video", "hazme el video", "has el video", "haz un video", "video con mi voz")):
                resp = "🎬 Te abro 'Video Viral IA (todo en uno)': te pide personajes, juego, idea/guion, gameplay y voz, y hace el video."
                self.escribir_pantalla(f"MACRA: {resp}")
                registrar_log(f"CHAT-VIDEO-IA: Yosef='{msg[:50]}' | {resp[:60]}")
                self.root.after(0, self.skill_video_viral_ia_todo)
                return
            if any(k in low for k in ("clona mi voz", "clonar mi voz", "clonar voz", "voz clonada", "mi voz clonada", "copia mi voz", "copiar mi voz")):
                resp = "🎙️ Te abro 'Clonar Mi Voz' (prueba o cambia tu muestra de voz)."
                self.escribir_pantalla(f"MACRA: {resp}")
                registrar_log(f"CHAT-VOZ: Yosef='{msg[:50]}' | {resp[:60]}")
                self.root.after(0, self.skill_voz_clon)
                return
            if any(k in low for k in ("pack viral", "shorts virales", "pack de shorts", "shorts de minecraft", "shorts de roblox", "guiones de free fire", "guiones virales")):
                resp = "📦 Te abro el Pack Viral (Minecraft, Roblox, Free Fire)."
                self.escribir_pantalla(f"MACRA: {resp}")
                registrar_log(f"CHAT-PACK: Yosef='{msg[:50]}' | {resp[:60]}")
                self.root.after(0, self.abrir_pack_viral)
                return
            if anime_ia is not None and any(k in low for k in (
                "anime ia", "anime con ia", "video anime", "anime viral", "animar anime", "anime gratis",
                "anime original", "hazme un anime", "crea un anime", "genera un anime",
            )):
                gk = "shonen"
                for _k, _al in (("shojo", ("romance", "shojo", "amor")), ("isekai", ("isekai", "otro mundo")),
                                ("mecha", ("mecha", "robot")), ("mahou", ("magica", "mágica", "magical")),
                                ("cyberpunk", ("cyberpunk", "neon", "neón")), ("terror", ("terror", "miedo", "misterio")),
                                ("deportes", ("deporte", "basquet", "futbol", "fútbol")),
                                ("fantasia", ("fantasia", "fantasía", "dragon", "dragón"))):
                    if any(a in low for a in _al):
                        gk = _k
                        break
                idea = msg.split(":", 1)[1].strip() if ":" in msg else msg
                self.escribir_pantalla(f"MACRA: 🌸 Anime IA ({anime_ia.GENEROS[gk]['nombre']}): guion + imagenes Pollinations + "
                                       "animacion LTX/WAN gratis + voz + subtitulos...")
                registrar_log(f"CHAT-ANIME-IA: Yosef='{msg[:50]}' | genero={gk}")

                def _chat_anime(gk=gk, idea=idea):
                    salida = anime_ia.generar_video_anime_ia(
                        genero=gk, idea=idea, escenas=3, usar_ia=True, config_ia=CONFIG,
                        progreso_fn=self.escribir_pantalla, log_fn=registrar_log, detener_event=DETENER_EVENT
                    )
                    if salida:
                        self.escribir_pantalla(f"📂 Video guardado en: {salida}")
                        self.escribir_pantalla("💡 Para elegir genero, escenas, voz o animar tu propia imagen usa el boton '🌸 Anime IA'.")
                    else:
                        self.escribir_pantalla("❌ Anime IA no pudo terminar el video; mira los avisos de arriba.")

                self._correr_en_hilo(_chat_anime)
                return
            if historias_animadas is not None and any(k in low for k in (
                "historia animada", "historias animadas", "video animado", "animar historia",
                "roblox animado", "minecraft animado", "estilo anime", "higgsfield",
                "personajes animados", "en este mundo", "en este pueblo", "en esta escuela", "en esta isla",
                "mi crush", "de tu crush", "crush", "storytime",
            )):
                est = self._estilo_historia_de_texto(low)
                tema = msg.split(":", 1)[1].strip() if ":" in msg else msg
                self.escribir_pantalla(f"MACRA: 🎮 Generando historia animada ({est}) con mi motor 2.5D: guion + voz + subtitulos + SFX...")
                registrar_log(f"CHAT-HISTORIA-ANIMADA: Yosef='{msg[:50]}' | estilo={est}")

                def _chat_ha():
                    salida = historias_animadas.generar_historia_animada(
                        estilo=est, tema=tema, duracion=45, usar_ia=True, config_ia=CONFIG,
                        progreso_fn=self.escribir_pantalla, log_fn=registrar_log, detener_event=DETENER_EVENT
                    )
                    if salida:
                        self.escribir_pantalla(f"📂 Video guardado en: {salida}")
                        self.escribir_pantalla("💡 Para cambiar estilo, voz o duración usa el botón '🎮 Historia Animada'.")

                self._correr_en_hilo(_chat_ha)
                return
            if any(p in low for p in ("en este pueblo", "que pasaria si", "qué pasaría si", "crush", "minecraft", "roblox", "free fire")):
                juego = "minecraft" if "minecraft" in low else ("roblox" if "roblox" in low else "freefire")
                if historia_viral is not None:
                    def _chat_viral():
                        carp_p = CARPETA_MACRA / "personajes"
                        carp_p.mkdir(parents=True, exist_ok=True)
                        hay_p = [f for f in carp_p.iterdir() if f.suffix.lower() in (".png", ".jpg", ".jpeg", ".webp")]
                        rutas_p = None
                        if not hay_p:
                            sel_p = filedialog.askopenfilenames(title="Elige imágenes de PGAMPLEYS y MACRA_GAMER", filetypes=[("Imágenes", "*.png *.jpg")])
                            if sel_p:
                                for sp in sel_p:
                                    shutil.copy2(sp, carp_p / Path(sp).name)
                                rutas_p = [str(carp_p / Path(sp).name) for sp in sel_p]
                        historia_viral.renderizar_video_viral(
                            juego, msg, rutas_p, None, "", CONFIG,
                            confirmar_fn=preguntar_lo_hago_bro, log_fn=registrar_log,
                            progreso_fn=self.escribir_pantalla, detener_event=DETENER_EVENT
                        )
                    self._correr_en_hilo(_chat_viral)
                return

            if macra_agent is not None and self.modo_agente_skills.get():
                resp = macra_agent.ejecutar_modo_agente(
                    msg, HISTORIAL_CHAT, CONFIG,
                    confirmar_fn=preguntar_lo_hago_bro, log_fn=registrar_log,
                    progreso_fn=self.escribir_pantalla, detener_event=DETENER_EVENT
                )
                HISTORIAL_CHAT.append({"role": "user", "content": msg})
                HISTORIAL_CHAT.append({"role": "assistant", "content": resp[:1500]})
            else:
                resp = responder_chat(msg)

            self.escribir_pantalla(f"MACRA: {resp}")
            registrar_log(f"CHAT: Yosef='{msg[:50]}' | MACRA='{resp[:50]}'")
            if MODO_VOZ:
                voz.hablar(resp, usar_voz=True)

        self._correr_en_hilo(_tarea)


def main():
    global HUD_APP
    inicializar_entorno()
    root = tk.Tk()
    HUD_APP = MacraHUD(root)
    root.mainloop()


if __name__ == "__main__":
    main()