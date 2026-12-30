# MACRA GAMER (Android) + MACRA PC (limpieza y rendimiento)

## 1) PC (Windows) — ya funciona
Desde el HUD de MACRA (`Abrir_MACRA.bat`) botón **🧹 Limpiar PC / Apps**, o por consola:

```
cd C:\MACRA
.\venv\Scripts\python optimizador_pc.py panel        (ventana gráfica)
.\venv\Scripts\python optimizador_pc.py estado       (CPU, RAM, disco, procesos pesados)
.\venv\Scripts\python optimizador_pc.py apps         (todas las apps instaladas por tamaño)
.\venv\Scripts\python optimizador_pc.py candidatas   (grandes o viejas, para revisar)
.\venv\Scripts\python optimizador_pc.py inicio       (programas que arrancan con Windows)
.\venv\Scripts\python optimizador_pc.py desinstalar "BlueStacks"
.\venv\Scripts\python optimizador_pc.py limpiar --dias 3
```

También funciona escribiéndole al chat de MACRA: "limpiar pc", "apps instaladas",
"desinstalar <app>", "rendimiento", "liberar espacio", "programas de inicio".

- Desinstalar: lanza el desinstalador oficial de cada app (algunas abren su propio asistente).
- Quitar del arranque: guarda respaldo en `C:\MACRA\respaldos_pc` y se puede restaurar desde el panel.
- Limpiar: solo temporales con +3 días y papelera. No toca documentos personales.
- Los .bat de `C:\MACRA\tools\downloads` (JDK y Android tools) se pueden borrar después de compilar el APK para recuperar ~330 MB.

## 2) Android — APK: `MACRA_GAMER.apk`
Instalar en el Android:
1. Pasar `MACRA_GAMER.apk` al celular (USB, WhatsApp a ti mismo, Drive, etc.).
2. Abrirlo y permitir "Instalar apps desconocidas" para la app con la que lo abras.
3. Al abrir MACRA GAMER: "Permiso de uso" -> activar **MACRA GAMER** en Ajustes de acceso al uso.
4. Pestaña **Apps** -> "Sin usar +30 días" o "Grandes" -> Desinstalar (Android pide confirmar).
5. Pestaña **Inicio**: RAM, almacenamiento, batería, "Liberar memoria", accesos a ajustes.

Qué hace de verdad: lee apps instaladas y su tamaño, muestra última vez de uso, abre el
desinstalador del sistema, lee RAM/almacenamiento/batería y pide a Android liberar apps en
segundo plano. No usa "mods" ni permisos raros (sin accesibilidad, sin root).

### Nuevo en v2.4.4 (29/12/2026) - Honestidad del boost, barrita mas chica, Performance Stats, widget y lo util de 2 TikToks
- **Pedido:** "todo lo que viene de lo app alo siguiente haslo igual para macra" (2 TikToks: @jarvy.wc y @alexandre7ff) + los pendientes de la barrita lateral chiquita y de que el Boost no prometa lo que Android no deja.
- **Barrita lateral mas chica (`PanelService.crearPestana`):** ahora es una linea blanca de **3 x 22 dp** (antes 4 x 34 dp), radio 1.5 dp, a **1 dp del borde izquierdo**; el area tactil discreta mide 22 x 40 dp. Igual que el video: pegada a la izquierda, sin texto ni fondo, se arrastra solo en vertical y un toque abre/cierra el panel.
- **Boost honesto (`BoostUtil.java`):**
  - **Refresco:** se intenta fijar `min_refresh_rate`/`peak_refresh_rate` y se **comprueba con read-back**; si Android 17 lo bloquea (lo normal en una app normal) se guarda `gb_hz_soportado=false`, la UI dice "no fijado: se fija por ADB/MACRA PC" y el servicio **ya no lo reintenta cada 8 s**.
  - **Wi-Fi:** `asegurarWifiJuego` pide `WIFI_MODE_FULL_LOW_LATENCY` y comprueba `isHeld()`; si el cel no lo retiene, usa `WIFI_MODE_FULL_HIGH_PERF` y reporta el modo real (`wifiBajaLatencia`, `wifiLock`, `wifiModo`). Si ninguno se sostiene, `gb_wifi_ok=false` y no se reaplica el boost cada 8 s por su culpa.
  - **Estado y notificacion:** `estadoBoostJuego` expone `hzSoportado`, `wifiLock`, `wifiModo`; nuevo `resumenBoostJuego(ctx)` arma el texto real y `BoostJuegoService` solo re-notifica si cambio algo. `estado()`/`MainActivity.estado()` agregan **CPU real** (`/proc/stat`) y **datos B/s** (`TrafficStats`).
- **Performance Stats en vivo (`index.html`, pestana Gamer):** tarjeta con CPU, RAM, almacenamiento, **GPU N/A** (sin root no se puede y no se inventa), temperatura, bateria, datos B/s y ping/jitter TCP, con botones "Medir ping real" y "Abrir juego". Se refresca cada 2.5 s sin repintar.
- **Lo util de los 2 TikToks (pestana Gamer, tarjeta "Los 2 TikToks nuevos"):**
  - **Video 1 @jarvy.wc ("Quita el Lag con este truco"; musica "ominous" de insensible):** pasos del truco de **Registro del sistema** (activar "Registrar aplicaciones depurables", en Categorias marcar solo `freq: CPU Frequency` e `idle: CPU Idle`, desmarcar `gfx` y `hal`) + **veredicto honesto**: es logging de depuracion de Android, no da FPS extra y puede costar; MACRA **no lo activa por ti**; boton para abrir Opciones de desarrollador.
  - **Video 2 @alexandre7ff ("Como quitar el lag y tener mas fluidez en Free Fire"):** **checklist de 8 pasos** dentro de Free Fire (idioma y sincronizacion, notificaciones, HUD 3/4 personalizado, controles, sensibilidad, graficos/descargas "Sin descargas", privacidad y "antes de entrar a jugar") que se guarda en `localStorage` (`macra_ff_pasos`). MACRA no toca los ajustes del juego. Se aclara que la app del video trae VPN/"Optimizador de red" con servidores y que **MACRA no hace VPN**; su "Optimizador de red" es ping TCP real y "Mis juegos" es el selector con iconos reales + "Optimizar y jugar"/"Abrir".
- **Widget de pantalla de inicio (`MacraWidget.java` + `res/layout/widget_macra.xml`, `res/drawable/widget_fondo.xml`, `res/xml/widget_macra_info.xml`):** muestra RAM, bateria/temperatura y si el Boost de juego esta activo; se actualiza al abrir la app y en cada ciclo del servicio; al tocarlo abre MACRA.
- **Textos honestos (`index.html`, `PanelService.lanzarBoost`):** se quitaron "Hz fijos"/"se mantiene fijo"; el resultado, la tarjeta del boost, la comparativa, la guia y la notificacion dicen que el refresco se fija por ADB/MACRA PC y el Wi-Fi solo si el cel lo concede. Version visible v2.4.4.
- **MACRA PC (`optimizador_pc.py`):** `android_refresco_set` y `android_refresco_reset` fijan el refresco al maximo del panel por ADB en el turbo de juego (`android_boost`) y lo restauran en `android_game_reset` ("Restaurar juego"), guardando los valores originales en `macra_refresco_original.json`.
- **Limites honestos:** sin root/ADB la app no baja resolucion interna ni fuerza FPS por juego; GPU N/A; no hace VPN; el refresco fijo global es por ADB. El truco de "Registro del sistema" no da FPS extra.
- **APK:** `MACRA_GAMER.apk` (versionCode **19** / versionName **2.4.4**, 180,979 bytes, SHA-256 `4E0C932BE06B65C3AEC2865B88901AF8CF98FDA1E472B671F2C8F35A1712DB40`). Se quitaron los respaldos `index.html.bak_*` de `assets/` (ya no se empaquetan dentro del APK).
- **Pruebas:** `test_220.py` actualizado a v2.4.4 (mock honesto con Hz bloqueado, checks de Performance Stats, TikTok card, checklist y toast sin "Hz fijos") -> **0 fallos, 0 errores JS** (`test_244_out.txt`).
- **Pendiente en dispositivo:** el Galaxy A07 (`R8YY822CNMY`) estaba desconectado al compilar (`adb devices` solo mostraba `emulator-5562 offline`). Falta instalarlo con `adb -s R8YY822CNMY install -r MACRA_GAMER.apk`, probar el boost en vivo (verificar Wi-Fi con `dumpsys wifi`, confirmar que ya no dice Hz fijos), capturar la barrita vertical/horizontal y medir FPS reales en Free Fire MAX.

### Nuevo en v2.4.3 (29/12/2026) - El Boost ahora optimiza el JUEGO de verdad y no deja que se desoptimice
- **Pedido:** "hay que hacer realidad que el boost funcione y no dejar que se des optimice lo de optimizar … es optimizar el juego no la ram ni en segundo plano".
- **Antes (v2.4.2):** el Boost solo cerraba apps de usuario en 2º plano, borraba la caché propia y apagaba animaciones; el resto (refresco, ahorro, etc.) quedaba manual.
- **Ahora (`BoostUtil.aplicarBoostJuego`, `revisarYReaplicarBoostJuego`, `estadoBoostJuego`, `restaurarBoostJuego`):** al tocar **⚡ HYPER BOOST** / **Boost + Jugar** / el Boost del panel flotante, MACRA aplica y guarda los valores originales para restaurarlos tal cual:
  - **Refresco máximo fijo:** `settings system min_refresh_rate` y `peak_refresh_rate` = Hz máximo real del panel (90 en el A07; se lee con `Display.getSupportedModes`). La UI muestra también los Hz reales actuales (`hzActual`).
  - **Sin desenfoques:** `global disable_window_blurs = 1`.
  - **Procesador al máximo (Samsung):** `global sem_enhanced_cpu_responsiveness = 1` (solo si el fabricante es Samsung).
  - **Ahorro de batería apagado:** `global low_power = 0` (evita que Android limite CPU/GPU).
  - **Animaciones en 0** (como antes, con respaldo).
  - **Wi-Fi de baja latencia:** `WifiLock` `WIFI_MODE_FULL_LOW_LATENCY` (API 29+; permisos nuevos `ACCESS_WIFI_STATE` y `CHANGE_WIFI_STATE`, normales).
- **Que no se desoptimice (`BoostJuegoService` nuevo):** servicio en primer plano (notificación fija con acción **Quitar boost**). Cada **8 s** revisa si Android/Samsung revirtió algo y lo vuelve a aplicar; sobrevive reinicios (`BootReceiver` lo levanta si el boost sigue activo) y no se cierra solo. Al quitarlo (notificación, botón “🛡️ Quitar boost de juego y restaurar todo” o tarjeta del Booster) se **restaura todo** como estaba.
- **Vigilante (`BoostService`):** ahora llama `BoostUtil.boost(ctx, false)`: ya **no enciende** el boost de juego por su cuenta; si el usuario lo tiene activo, solo lo mantiene aplicado.
- **UI (`index.html`):** Booster con tarjeta **🎮 Boost de juego real** (refresco máximo, CPU al máximo, desenfoques/animaciones, ahorro, Wi-Fi, estado ACTIVO/apagado y botón Quitar), resultado del Hyper Boost con “Boost de juego” y “Refresco fijado”, guía actualizada (v2.4.3), comparativa y textos del turbo PC aclarando qué hace la app sola y qué sigue necesitando ADB.
- **Límites honestos:** sin root/ADB la app **no** baja resolución interna ni fuerza FPS por juego ni compila el juego (`cmd game set --downscale/--fps`, `cmd game mode performance`, `cmd package compile -m speed-profile -f`): eso sigue en MACRA PC por USB (“Boost Android + turbo juego”). El refresco es global para todo el cel mientras el boost está activo, no por app. No se promete FPS: lo que se muestra es el estado real de cada ajuste.
- **APK:** `MACRA_GAMER.apk` (versionCode **18** / versionName **2.4.3**, 168,468 bytes, SHA-256 `BC26F1D57D7D6730FD6FC02A3A652BBC174E097FCB36F1D5ED87034D45BC33C1`). Compilada y probada; **pendiente de instalar en el A07** (cuando esté conectado).
- **Pruebas:** `test_220.py` actualizado a v2.4.3 (mock con `juego` y `quitarBoostJuego`; checks de tarjeta, 90 Hz, quitar y restaurar) → **0 fallos, 0 errores JS** (`test_243_out.txt`).

### Nuevo en v2.4.2 (29/12/2026) — Barrita de la izquierda chiquita y discreta (como el video de Instagram)
- **Pedido:** «lo de la barrita de la izquierda hay que hacerlo chiquito, mira cómo está en el video y hay que hacerlo así».
- **Barrita nueva (`PanelService.crearPestana`):** antes era una lengüeta de **32 × 102 dp** con degradado azul→morado, borde blanco, **⚡** y la palabra **MACRA** en vertical. Ahora es una **línea blanca delgada y corta** (4 × 34 dp visibles, puntas redondeadas, sin texto ni fondo) pegada al borde **izquierdo**, como el handle del video; el área para tocarla/arrastrarla mide 26 × 52 dp. Sigue **siempre pegada al borde izquierdo**, solo se desliza en vertical, al tocarla abre/cierra el panel y moverla **no** lo cierra. Sin cambios en los paneles HYPER MODE / COMMANDS ni en lo demás.
- **Textos actualizados:** avisos y guía dentro de la app ahora dicen «barrita blanca del borde izquierdo» en lugar de «pestaña ⚡»; notificación del panel también.
- **APK:** `MACRA_GAMER.apk` (versionCode **17** / versionName **2.4.2**, 160,276 bytes, SHA-256 `4209265EFE6A48EBB6F1A3A044637BB6B99C9E9CCC1686C6D6D9A29540131483`). Compilada y probada; pendiente de instalar en el A07 (cuando esté conectado).
- **Pruebas:** `test_220.py` actualizado a v2.4.2 (hero + texto de la barrita) → **0 fallos, 0 errores JS** (`test_242_out.txt`).

### Nuevo en v2.4.1 (27/12/2026) — La app ahora se llama MACRA GAMER (nombre nuevo para encontrarla fácil)
- **Nombre nuevo:** la app se llama **MACRA GAMER** (etiqueta en Android, título y cabecera: «MACRA GAMER», repo de GitHub **`MACRA-GAMER`**) porque había muchas páginas llamadas «MACRA». El paquete interno sigue siendo `com.macra.mobile`, así que **se instala encima de la versión anterior sin perder datos**.
- **APK:** `MACRA_GAMER.apk` (versionCode **16** / versionName **2.4.1**, 160,276 bytes, SHA-256 `96CE98EA8F77BF8906A1311B037044C48754AC4716E65B923C068C3B33A5D405`). Compilada y probada; pendiente de instalar en el A07.
- **Repo nuevo:** https://github.com/myair6228-ux/MACRA-GAMER (el link viejo de GitHub redirige solo). Búscalo como **«MACRA GAMER github»** o **«MACRA GAMER PGAMPLEYS»**.
- **Textos de la guía actualizados:** el resumen de Hypra en la pestaña Guía ya refleja lo de v2.4 (grabar pantalla, filtro cálido, ping TCP real, Tune your setup) y sus límites honestos.
- **Pruebas:** `test_220.py` actualizado a v2.4.1 → **0 fallos, 0 errores JS**.

### Nuevo en v2.4.0 (27/12/2026) — Todo lo gratis del reel de Hypra, con marca propia MACRA (panel + Gamer)
- **APK:** `MACRA_GAMER.apk` (versionCode **15** / versionName **2.4.0**, 160,276 bytes, SHA-256 `E7A26724BBCF1DDA9ADDBB1C0E87513152186B6AD2FA2B5EDBA9B1836928CE36`). Compilada y probada; pendiente de instalar en el A07.
- **Pestaña arreglada (bug):** antes, al arrastrar la pestaña ⚡ se iba al borde derecho y, al soltarla, cerraba los paneles. Ahora **siempre queda pegada al borde IZQUIERDO** (solo se mueve en vertical) y **moverla ya no cierra los paneles**.
- **Panel izquierdo (HYPER MODE):** subtítulo con el **juego elegido** en Gamer, chip **● LIVE** que cambia a **● REC** al grabar, reloj de sesión junto al subtítulo, gauge de temperatura, minigráfica y **3 bloques: SESIÓN / BATERÍA / REFRESCO**, además de RAM, RAM Plus y ahorro.
- **Panel derecho (COMMANDS):** chip con **contador de activas** (p. ej. «1 ACTIVA»), y grid de 2 columnas: Boost | Mira, Foco | Ahorro, **Grabar | Filtro**, **Pantalla | Estado**, Entrenar | Sensi; sliders de tamaño/opacidad de la mira e **intensidad del filtro (0–45 %)**; botón rojo **Cerrar sesión** y **Apagar panel**.
  - **Grabar:** grabador propio con **MediaProjection** (permiso oficial de Android): video H.264 **sin audio** en `Movies/MACRA/Grabacion_AAAAMMDD_HHMMSS.mp4`; notificación con «Detener»; se detiene también desde el panel; el chip pasa a ● REC. Android siempre muestra su aviso de captura.
  - **Filtro:** capa de color **cálida** translúcida que no recibe toques, regulable y reversible (se quita al cerrar sesión/apagar panel o cerrar la app). Es una capa suave, **no** un filtro GPU.
  - **Pantalla:** toast con los **Hz reales** y abre los ajustes de pantalla del cel (no fuerza 120 Hz).
  - **Estado:** abre MACRA en **Inicio** (RAM, almacenamiento, batería y temperatura en vivo).
- **Gamer v2.4.0:**
  - **🧰 Tune your setup:** **Crosshair** (abre Mira), **Sound tuning** (tonos de prueba izquierda/centro/derecha con WebAudio + volumen multimedia real del cel + abrir ajustes de sonido), **Network check** (ping TCP real: 3 conexiones cronometradas a 1.1.1.1:443; si falla, 8.8.8.8:53; muestra ms, mín/máx, jitter y veredicto) y **Practice** (abre Warm-up).
  - **Overlay de optimización:** ahora muestra **«Pantalla a XX Hz detectada ✓»** con los Hz reales del celular, como el reel.
  - `guardarJuego(pkg, nombre)` guarda el juego elegido para el subtítulo del panel y para volver a él tras grabar.
- **Pruebas:** `test_220.py` (Playwright/Edge) actualizado a v2.4.0; cubre Tune your setup (volumen, tonos L/C/R, ping 42 ms, Crosshair, Practice), guardarJuego, overlay con Hz, textos nuevos del panel, comparativa nueva y todo lo anterior. `build_apk.py` OK (versionCode 15 / 2.4.0).
- **Honestidad:** reproduce las ideas y el layout del reel con implementación y marca propias MACRA (no se copió código, arte, logo, nombre ni capturas de Hypra). Sin root, sin accesibilidad y sin pagos. No se puede sin root: EQ del sistema, filtros GPU reales, Replay Vault, grabación con audio interno ni ping dentro del juego; MACRA no lo finge.

### Nuevo en v2.3.0 (26/12/2026) — Paneles laterales estilo command center + selector de juegos con imágenes
- **⚡ Paneles flotantes nuevos (PanelService):** al tocar la pestaña ⚡ (borde **izquierdo**) se abren:
  - **HYPER MODE (izquierda):** medidor de temperatura con arco rojo/naranja, minigráfica de los últimos ~40 s, reloj de sesión, chips «Live stats / Live monitor» y stats en vivo (RAM, RAM Plus, pantalla Hz, batería, ahorro).
  - **COMMANDS IN-GAME (derecha):** Boost, Mira ON/OFF, Foco ON/OFF, Ahorro ON/OFF (**toca dos veces para confirmar**, reversible), Entrenar, Sensi 0–200 %, sliders de **tamaño** y **opacidad** de la mira, botón rojo **Cerrar sesión** y **Apagar panel**.
  - En **horizontal** se abren los dos paneles a la vez (stats a la izquierda, comandos a la derecha); en **vertical** va todo en un solo panel desplazable. **Al girar la pantalla ya no se cierra**: se rehace al nuevo tamaño. Si el contenido no cabe, el panel tiene scroll y los botones siempre quedan accesibles.
  - Estética oscura con acentos rojos, hecha con vistas nativas de Android (Paint/Canvas propios): sin código, arte, logo ni nombre de Hypra.
- **🎮 Gamer v2.3.0 (interfaz command center):**
  - **Selector de juegos con las imágenes reales:** `juegos()` ahora devuelve el icono de cada app (PNG base64, 64 dp) y la pestaña Gamer muestra una cuadrícula de juegos instalados con su icono, nombre y tamaño; si un juego no tiene icono, usa iniciales.
  - **Optimizar y jugar:** tarjeta del juego elegido con anillo rojo + pantalla de optimización a pantalla completa (anillo de progreso, % y checks: Hyper Boost, Foco, panel flotante, abrir juego). Botón **Solo optimizar**.
  - Tarjetas de rendimiento/panel/entreno/comparativa con estilo oscuro y rojo; la tabla comparativa se actualizó con los paneles nuevos.
- **Pruebas:** `test_220.py` (Playwright/Edge): **0 fallos, 0 errores JS**; cubre icono real + respaldo, selector, Solo optimizar, capa de optimización con anillo, apertura del juego, Foco, panel, comparativa y todo lo anterior. `build_apk.py` OK (versionCode 14 / 2.3.0).
- **Que no se detenga:** el panel corre como servicio en primer plano con START_STICKY; si cierras MACRA desde Recientes el panel sigue (onTaskRemoved); al volver a abrir MACRA se vuelve a levantar si Android lo cerró; tras reiniciar el cel también se reinicia si estaba activo.
- **Instalada en el A07** (R8YY822CNMY). Nota: se publica directo como v2.3.0 (los cambios de v2.2.1 —panel a la izquierda y ajuste a pantalla— quedan incluidos aquí).

### Nuevo en v2.2.0 (25/12/2026) — MACRA Gamer más completo
- **🎮 Gamer rediseñado con 3 secciones:** **Centro** (Cockpit, ahorro de batería, panel lateral derecho, entreno y comparativa), **Mira** y **Warm-up**. Arriba, hero con anillos de batería, RAM y ahorro.
- **🎯 Mira personalizable de verdad:** 6 formas (Aro+marcas, Punto, Cruz, Semi-cruz, Chevron, Aro+punto), 6 colores (cian, rojo, verde, blanco, amarillo, morado), tamaño 60–160 % y opacidad 30–100 %, con vista previa en vivo y botón Restablecer. Se aplica al instante en la ventana flotante (prefs `hud_color`, `hud_tam`, `hud_opac`) y la mira se recrea sola al cambiar cualquier valor.
- **⚡ Warm-up:** prueba de reflejos de 6 rondas con promedio y récord local, rutina de manos/muñeca de 2 min y respiración 4-6.
- Interfaz y funciones propias de MACRA: no se copió código, arte ni marca de otras apps.

### Nuevo en v2.1.0 (25/12/2026)
- **🎮 Pestaña Gamer (estilo Hyper Mode de Hypra – For Gamers, sin cuenta ni suscripción):**
  - **🚀 Cockpit:** elige tu juego, marca Foco (No molestar) y/o Panel lateral, y un toque
    hace Hyper Boost + Foco + enciende el panel si está permitido + abre el juego.
  - **🔋 Ahorro de batería:** lee `low_power`; con WRITE_SECURE_SETTINGS y confirmación lo
    apaga para jugar (más rendimiento) y lo puede volver a encender. En el A07 se comprobó que
    cambiar `low_power` cambia `mSettingBatterySaverEnabled` al instante.
  - **🎯 Mira flotante Crosshair Studio MACRA:** aro con marcas, punto o cruz; centrada,
    encima de los juegos y sin recibir toques. Si la enciendes sin panel, MACRA enciende el
    panel.
  - **⚡ Panel lateral fijo al borde DERECHO (estilo OPPO Reno 6 Lite):** la pestaña ⚡ ya no
    se puede pasar a la izquierda; el panel entra desde la derecha y muestra RAM, RAM Plus,
    Hz, batería, temperatura y si el ahorro de batería está activo.
  - **Tarjeta Hypra vs MACRA:** qué sí se copió y qué no se puede sin root (EQ de audio del
    sistema, señales de sonido, filtros de color, grabación/replay, ping del juego).
- **Guía actualizada:** la sección de Hypra ahora describe lo que hay en la pestaña Gamer y
  sus límites.

### Nuevo en v2.0.0 (25/12/2026)
- **🎲 Sensi y botón de disparo ALEATORIOS para cualquier dispositivo:** en **Pro** pulsa
  **“🎲 Generar sensi y botón aleatorios”**. MACRA usa las pulgadas, Hz y ancho real en dp de
  tu pantalla para variar al azar la sensibilidad de todos los juegos (base ±5 %, límites
  20–200 %) y el tamaño del botón de disparo (±2 puntos del recomendado por pantalla, límites
  42–68 %). **Free Fire** parte de la receta de la nueva actualización del TikTok de
  **@jonaxx.tiii**: **General 170 · Mira de Punto Rojo 80 · Mira 2x 191 · Mira 4x 179**
  (Mira Francotirador y Botón de Cámara 360° en 0), multiplicada por el factor de tu
  pantalla. Cada toque da otra combinación; se ve en Pro y en la ventana flotante (pestaña de
  sensibilidad, que ahora recarga la variante al cambiar de juego). “Volver a la base de mi
  dispositivo” o “Quitar aleatorio” regresan al cálculo normal. El botón aleatorio se usa en
  el entrenamiento y en la ventana flotante. Incluye **“🖥️ Abrir ajustes de pantalla”** (tip
  del video: sube la tasa de refresco si tu cel lo permite).
- **⚡ HYPER BOOST (estilo Hyper Mode de Hypra / X-Boost):** el botón y los textos ahora se
  llaman Hyper Boost. Detecta con el permiso de uso qué app/juego está en **primer plano** y
  no lo toca; solo pide cerrar apps de usuario que de verdad están en 2º plano (usadas en los
  últimos 30 min y ya no al frente, o procesos de fondo), protegiendo MACRA, lanzador,
  teclado y lo visible. Guarda/restaura animaciones, limpia la caché de MACRA y mide tiempo,
  RAM liberada y RAM Plus (swap). El resultado muestra la app protegida y si la detección fue
  por uso o por procesos.
- **🎯 Foco antes de jugar (No molestar):** el “bloqueo de notificaciones” de esos videos,
  hecho con la API de Android: con permiso de “No molestar” activa **solo prioridad** y al
  quitarlo deja el filtro **como estaba** (guarda el anterior). No bloquea llamadas por sí
  solo ni enciende ahorro de batería; algunas apps con permiso de interrupciones podrían
  seguir sonando.
- **Guía actualizada con los videos nuevos:** explica qué se tomó de **Hypra – For Gamers**, **Game Space X-Boost**, la app con **Shizuku** (motor OpenGL/Vulkan, Hz y DPI
  por app) y **AxManager** (Void RAM, Tactil Pro, Game Scale), con sus enlaces, y qué no
  puede hacer MACRA sin root/Shizuku/ADB (bajar resolución, DPI/Hz por app, filtro de
  texturas, “acelerar la red”, macros de toques/sound boosting). **No es aimbot/hack** y
  MACRA no cambia ajustes del juego, DPI, resolución ni Hz por app.

### Nuevo en v1.5.0 / v1.6.0 / v1.7.0 / v1.8.0 / v1.9.0
- **Sensi y botón de disparo según tu dispositivo (v1.9.0):** MACRA lee las pulgadas, Hz y
  ancho real de tu pantalla (más modelo, SoC y RAM) y genera con eso la sensibilidad de cada
  juego (la base se multiplica por un factor de pantalla/refresco y luego por lo que entrenas)
  y el tamaño recomendado del botón de disparo (52% a 393 dp; en el A07 salió 59%). Puedes
  deslizar el tamaño a mano o volver al automático; se ve en la pestaña Pro y en la ventana
  flotante. Sin Francotirador ni Mira libre/cámara, escala 0–200%.
- **Booster más fino (v1.9.0):** ahora protege tu juego/app visible, el lanzador y el teclado
  (solo pide cerrar apps de usuario que de verdad están en 2º plano), guarda tus animaciones
  antes de apagarlas para que “Restaurar animaciones” las deje como estaban, limpia la caché
  de MACRA y mide tiempo, RAM liberada y RAM Plus (swap) antes/después.
- **Pestaña Entreno (v1.7.0):** entrenamiento de 3 rondas dentro de MACRA
  (reacción/precisión, seguimiento con Hz táctil y disparo con 2 dedos) y tarjeta
  **“🔥 Entrenamiento EN VIVO dentro de la ventana flotante”** con botón **“Preparar
  entrenamiento EN VIVO”** que enciende el panel lateral (o pide el permiso de overlay si
  falta). Guarda hasta 30 sesiones; con 1–2 sesiones el perfil se afina.
- **Sensibilidad perfecta (v1.7.0):** escala **0–200%** (mínimo 20%, máximo 200%), **sin
  Francotirador ni Mira libre/cámara**: solo las miras que se usan al disparar (Free
  Fire/Max: General, Punto rojo, Mira 2x, Mira 4x; PUBG/BGMI: Punto rojo, 2x, 3x, 4x, 6x;
  COD Mobile: Estándar, Punto rojo, 2x, 3x, 4x; Otro juego: General, Mira, Mira 2x). Los
  valores base (100–190%) se ajustan con tu precisión, seguimiento y multitouch según tus
  sesiones. Se copian a mano en el juego: MACRA no cambia los ajustes del juego ni es aimbot.
- **Panel lateral estilo OPPO Reno 6 (Game Assistant):** activalo en Entreno, Pro o Booster;
  pide el permiso "Aparecer sobre otras apps". Es una pestaña ⚡ pegada al borde de la
  pantalla (se arrastra por el borde y se puede pasar al lado izquierdo). Al tocarla entra un
  panel lateral con RAM, batería/temperatura, BOOST, **Ver mi sensibilidad (0–200%)** y
  **Entrenar EN VIVO aquí mismo**.
- **Entrenamiento EN VIVO DENTRO de la ventana flotante (v1.8.0):** con el panel activo, abre
  Free Fire u otro juego, toca la pestaña ⚡ → "🎯 Entrenar EN VIVO aquí mismo". Las 3 rondas
  se dibujan **en la misma ventana flotante del panel** (se agranda un poco, no se vuelve
  pantalla completa, no se cierra el panel y no se abre la app de MACRA). El juego sigue
  debajo sin pausarse; durante la ronda los toques dentro de la ventanita los recibe MACRA
  (fuera de ella el juego sigue recibiendo toques) y hay botón **SALIR** arriba. Al terminar:
  **“GUARDAR Y VER SENSIBILIDAD”** guarda la sesión y muestra la tabla de sensibilidad (con
  chips Free Fire / PUBG / COD / Otro) ahí mismo, sin salir del juego. El botón “🎚️ Ver mi
  sensibilidad (0–200%)” del panel también la muestra dentro de la ventana (ya no abre la app
  desde el juego). Mejor en la sala de entrenamiento o antes de entrar a partida, no en
  partida activa.
- **Booster:** la app, el Vigilante y el panel comparten la misma lógica y ahora miden el
  tiempo del boost.
- Tras actualizar, si quieres el panel: conecta el cel a la PC por USB, instala
  `mobile_app/MACRA_GAMER.apk` (`adb install -r`) y concede "Aparecer sobre otras apps"
  cuando lo pida (o en Ajustes → Apps → MACRA GAMER → Aparecer sobre otras apps).

Para recompilar tras cambios: doble clic a `C:\MACRA\mobile_app\compilar_apk.bat`
(usa JDK 17 + Android build-tools en `C:\MACRA\tools`, sin Android Studio ni Gradle).

## 3) iPhone (iOS)
Apple no permite que una app liste o desinstale otras apps. En iPhone se usa como guía
(Ajustes -> General -> Almacenamiento del iPhone). Una app nativa iOS requiere macOS + Xcode.

## 4) macOS
`optimizador_pc.py` incluye versión Mac (lista /Applications, mueve apps a la Papelera,
lista elementos de inicio, limpia Caches/Logs viejos y la Papelera). No se pudo probar aquí
porque esta PC es Windows.
