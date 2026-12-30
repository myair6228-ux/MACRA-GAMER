package com.macra.mobile;

import android.app.ActivityManager;
import android.app.NotificationManager;
import android.app.usage.UsageEvents;
import android.app.usage.UsageStatsManager;
import android.content.ContentResolver;
import android.content.Context;
import android.content.Intent;
import android.content.IntentFilter;
import android.content.SharedPreferences;
import android.content.pm.ApplicationInfo;
import android.content.pm.PackageManager;
import android.content.pm.ResolveInfo;
import android.net.TrafficStats;
import android.net.Uri;
import android.net.wifi.WifiManager;
import android.os.BatteryManager;
import android.os.Build;
import android.os.Environment;
import android.os.StatFs;
import android.os.SystemClock;
import android.provider.Settings;
import android.view.Display;
import android.view.WindowManager;

import org.json.JSONObject;

import java.io.BufferedReader;
import java.io.File;
import java.io.FileReader;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;

/**
 * Logica de HYPER BOOST y estado compartida por la actividad principal, el Panel flotante
 * y el Vigilante. Sin root: le pide a Android cerrar apps de usuario que de verdad estan en
 * segundo plano, apaga animaciones (si hay WRITE_SECURE_SETTINGS, guardando antes las que
 * tenias para restaurarlas tal cual), limpia la cache propia de MACRA y mide tiempo, RAM
 * liberada y RAM Plus (swap/ZRAM).
 *
 * v2.0.0 (estilo Hyper Mode de Hypra / X-Boost de Game Space):
 * - Detecta la app/juego en PRIMER PLANO con UsageStats (si hay permiso de uso) para NO
 *   tocar lo que estas usando; si no, protege lanzador, teclado, MACRA y procesos visibles.
 * - Apps en 2do plano = las usadas en los ultimos 30 min que ya no estan al frente +
 *   procesos en segundo plano que reporte Android. Solo a esas les pide cerrar.
 * - Foco (No molestar): activa/restaura el filtro de interrupciones si el usuario dio
 *   acceso de politicas de notificacion (el "bloqueo de notificaciones" de los videos).
 * No puede matar apps del sistema ni forzar cierres que Android no permita sin ADB/root.
 */
public final class BoostUtil {

    private static final String PREFS = "macra_boost";
    private static final String[] CLAVES_ANIM = {"window_animation_scale", "transition_animation_scale", "animator_duration_scale"};

    private BoostUtil() { }

    public static long[] memoria(Context c) {
        long[] r = new long[]{0, 0};
        try {
            ActivityManager am = (ActivityManager) c.getSystemService(Context.ACTIVITY_SERVICE);
            ActivityManager.MemoryInfo mi = new ActivityManager.MemoryInfo();
            am.getMemoryInfo(mi);
            r[0] = mi.totalMem;
            r[1] = mi.availMem;
        } catch (Throwable ignored) { }
        return r;
    }

    /** /proc/meminfo: {MemTotal, MemAvailable, SwapTotal, SwapFree} en KB (0 si no se puede). */
    private static long[] meminfo() {
        long[] r = new long[]{0, 0, 0, 0};
        BufferedReader br = null;
        try {
            br = new BufferedReader(new FileReader("/proc/meminfo"));
            String l;
            while ((l = br.readLine()) != null) {
                if (l.startsWith("MemTotal:")) r[0] = kb(l);
                else if (l.startsWith("MemAvailable:")) r[1] = kb(l);
                else if (l.startsWith("SwapTotal:")) r[2] = kb(l);
                else if (l.startsWith("SwapFree:")) r[3] = kb(l);
            }
        } catch (Throwable ignored) {
        } finally {
            try { if (br != null) br.close(); } catch (Throwable ignored) { }
        }
        return r;
    }

    private static long kb(String linea) {
        try {
            String[] p = linea.trim().split("\\s+");
            return Long.parseLong(p[1]);
        } catch (Throwable t) {
            return 0;
        }
    }

    public static JSONObject bateria(Context c) {
        JSONObject o = new JSONObject();
        try {
            Intent b = c.registerReceiver(null, new IntentFilter(Intent.ACTION_BATTERY_CHANGED));
            if (b != null) {
                int lvl = b.getIntExtra(BatteryManager.EXTRA_LEVEL, -1);
                int sc = b.getIntExtra(BatteryManager.EXTRA_SCALE, 100);
                int temp = b.getIntExtra(BatteryManager.EXTRA_TEMPERATURE, -1);
                int st = b.getIntExtra(BatteryManager.EXTRA_STATUS, -1);
                o.put("pct", (lvl >= 0 && sc > 0) ? Math.round(100f * lvl / sc) : -1);
                o.put("tempC", temp > 0 ? Math.round(temp / 10.0 * 10) / 10.0 : -1);
                o.put("cargando", st == BatteryManager.BATTERY_STATUS_CHARGING
                        || st == BatteryManager.BATTERY_STATUS_FULL);
            }
        } catch (Throwable ignored) { }
        return o;
    }

    public static JSONObject almacenamiento(Context c) {
        JSONObject o = new JSONObject();
        try {
            StatFs sf = new StatFs(Environment.getDataDirectory().getPath());
            long total = sf.getBlockCountLong() * sf.getBlockSizeLong();
            long libre = sf.getAvailableBlocksLong() * sf.getBlockSizeLong();
            o.put("totalGb", Math.round(total / 1073741824.0 * 10) / 10.0);
            o.put("libreGb", Math.round(libre / 1073741824.0 * 10) / 10.0);
            o.put("pct", total > 0 ? Math.round(100.0 * (total - libre) / total) : 0);
        } catch (Throwable ignored) { }
        return o;
    }

    /** Resumen en vivo para el panel flotante (estilo monitor X-Arena: RAM, RAM Plus, bateria, Hz). */
    public static JSONObject estado(Context c) {
        JSONObject o = new JSONObject();
        try {
            long[] m = memoria(c);
            o.put("ramTotalMb", Math.round(m[0] / 1048576.0));
            o.put("ramLibreMb", Math.round(m[1] / 1048576.0));
            o.put("ramPct", m[0] > 0 ? Math.round(100.0 * (m[0] - m[1]) / m[0]) : 0);
            try {
                long[] mi = meminfo();
                long swapUsadoKb = Math.max(0, mi[2] - mi[3]);
                o.put("swapUsadoMb", Math.round(swapUsadoKb / 1024.0));
                o.put("swapTotalMb", Math.round(mi[2] / 1024.0));
                if (mi[1] > 0) o.put("ramDisponibleMb", Math.round(mi[1] / 1024.0));
            } catch (Throwable ignored) { }
            try {
                WindowManager wm = (WindowManager) c.getSystemService(Context.WINDOW_SERVICE);
                Display d = wm != null ? wm.getDefaultDisplay() : null;
                if (d != null) o.put("refrescoHz", Math.round(d.getRefreshRate() * 10) / 10.0);
            } catch (Throwable ignored) { }
            try { o.put("bateria", bateria(c)); } catch (Throwable ignored) { }
            try { o.put("almacenamiento", almacenamiento(c)); } catch (Throwable ignored) { }
            try { o.put("ahorroBateria", ahorroBateriaActivo(c)); } catch (Throwable ignored) { }
            try { o.put("cpuPct", cpuPct()); } catch (Throwable ignored) { }
            try { o.put("redBps", redBps()); } catch (Throwable ignored) { }
        } catch (Throwable ignored) { }
        return o;
    }

    // ------------------------------------------------------------------ rendimiento en vivo (v2.4.4)
    // Datos reales para la tarjeta estilo "Performance Stats" de los videos: uso de CPU leido de
    // /proc/stat, velocidad de datos del cel con TrafficStats. GPU no se puede leer sin root:
    // la UI lo muestra como N/A, no se inventa.

    private static long[] cpuPrev = null; // {total, idle}
    private static long redPrevBytes = -1, redPrevMs = 0;

    private static long[] leerCpu() {
        BufferedReader br = null;
        try {
            br = new BufferedReader(new FileReader("/proc/stat"));
            String l = br.readLine();
            if (l == null || !l.startsWith("cpu ")) return null;
            String[] p = l.trim().split("\\s+");
            long total = 0, idle = 0;
            for (int i = 1; i < p.length && i <= 8; i++) {
                long v = Long.parseLong(p[i]);
                total += v;
                if (i == 4 || i == 5) idle += v; // idle + iowait
            }
            return new long[]{total, idle};
        } catch (Throwable t) {
            return null;
        } finally {
            try { if (br != null) br.close(); } catch (Throwable ignored) { }
        }
    }

    /** Uso real de CPU del cel (0-100 %), medido entre dos lecturas de /proc/stat; -1 si no se puede. */
    public static synchronized int cpuPct() {
        try {
            long[] a = leerCpu();
            if (a == null) return -1;
            if (cpuPrev == null) {
                try { Thread.sleep(150); } catch (InterruptedException ignored) { }
                long[] b = leerCpu();
                if (b == null) return -1;
                cpuPrev = b;
                long dt = b[0] - a[0], di = b[1] - a[1];
                if (dt <= 0) return -1;
                return Math.max(0, Math.min(100, (int) Math.round(100.0 * (dt - di) / dt)));
            }
            long dt = a[0] - cpuPrev[0], di = a[1] - cpuPrev[1];
            cpuPrev = a;
            if (dt <= 0) return -1;
            return Math.max(0, Math.min(100, (int) Math.round(100.0 * (dt - di) / dt)));
        } catch (Throwable t) { return -1; }
    }

    /** Velocidad de datos del cel (Wi-Fi + movil) en bytes/s desde la llamada anterior; 0 la primera vez. */
    public static synchronized long redBps() {
        try {
            long b = TrafficStats.getTotalRxBytes() + TrafficStats.getTotalTxBytes();
            long now = SystemClock.elapsedRealtime();
            if (b < 0) return 0;
            long rate = 0;
            if (redPrevBytes >= 0 && now > redPrevMs) {
                rate = Math.max(0, (b - redPrevBytes) * 1000L / (now - redPrevMs));
            }
            redPrevBytes = b;
            redPrevMs = now;
            return rate;
        } catch (Throwable t) { return 0; }
    }

    // ------------------------------------------------------------------ animaciones

    private static float leerAnim(ContentResolver cr, String clave) {
        try { return Settings.Global.getFloat(cr, clave, 1.0f); } catch (Throwable t) { return 1.0f; }
    }

    public static boolean ponerAnimaciones(Context c, float v) {
        try {
            ContentResolver cr = c.getContentResolver();
            for (String k : CLAVES_ANIM) Settings.Global.putFloat(cr, k, v);
            return true;
        } catch (Throwable t) {
            return false;
        }
    }

    /** Guarda las animaciones que tenia el usuario antes de apagarlas (solo la primera vez). */
    private static void guardarAnimacionesPrevias(Context c) {
        try {
            SharedPreferences sp = c.getSharedPreferences(PREFS, Context.MODE_PRIVATE);
            if (sp.getBoolean("anim_guardadas", false)) return;
            ContentResolver cr = c.getContentResolver();
            SharedPreferences.Editor e = sp.edit();
            for (String k : CLAVES_ANIM) e.putFloat("prev_" + k, leerAnim(cr, k));
            e.putBoolean("anim_guardadas", true).apply();
        } catch (Throwable ignored) { }
    }

    /** Regresa las animaciones a como estaban antes del boost (1.0 si no habia respaldo). */
    public static boolean restaurarAnimaciones(Context c) {
        try {
            SharedPreferences sp = c.getSharedPreferences(PREFS, Context.MODE_PRIVATE);
            boolean hay = sp.getBoolean("anim_guardadas", false);
            ContentResolver cr = c.getContentResolver();
            for (String k : CLAVES_ANIM) {
                float v = hay ? sp.getFloat("prev_" + k, 1.0f) : 1.0f;
                Settings.Global.putFloat(cr, k, v);
            }
            sp.edit().putBoolean("anim_guardadas", false).apply();
            return true;
        } catch (Throwable t) {
            return false;
        }
    }

    public static boolean puedeEscribirAjustes(Context c) {
        try {
            ContentResolver cr = c.getContentResolver();
            float actual = leerAnim(cr, CLAVES_ANIM[0]);
            Settings.Global.putFloat(cr, CLAVES_ANIM[0], actual);
            return true;
        } catch (Throwable t) {
            return false;
        }
    }

    // ------------------------------------------------------------------ Boost de JUEGO (v2.4.3)
    // Optimizacion REAL del juego, no solo RAM: fuerza el refresco maximo de la pantalla,
    // quita desenfoques, apaga el ahorro de bateria (que baja CPU/GPU), activa el
    // "Procesamiento mejorado" de Samsung (sem_enhanced_cpu_responsiveness=1), pone las
    // animaciones en 0 y sujeta un WifiLock de baja latencia. Guarda los valores originales
    // y los restaura tal cual. "No se desoptimiza": BoostJuegoService y el panel lo vuelven
    // a aplicar si Android/Samsung revierte algo, hasta que el usuario quite el boost.

    private static final String[] CLAVES_JUEGO_SYSTEM = {"min_refresh_rate", "peak_refresh_rate"};
    private static final String[] CLAVES_JUEGO_GLOBAL = {"disable_window_blurs", "sem_enhanced_cpu_responsiveness", "low_power"};
    private static final int WIFI_NINGUNO = 0, WIFI_ALTO_RENDIMIENTO = 3, WIFI_BAJA_LATENCIA = 4;
    private static WifiManager.WifiLock wifiJuego;
    private static int wifiModo = WIFI_NINGUNO;

    public static boolean esSamsung() {
        try {
            String m = Build.MANUFACTURER;
            return m != null && m.toLowerCase().contains("samsung");
        } catch (Throwable t) { return false; }
    }

    /** Refresco maximo que soporta la pantalla (p. ej. 90.0 en el A07). */
    public static float hzMaximos(Context c) {
        try {
            WindowManager wm = (WindowManager) c.getSystemService(Context.WINDOW_SERVICE);
            Display d = wm != null ? wm.getDefaultDisplay() : null;
            if (d == null) return 0f;
            float max = 0f;
            Display.Mode[] modos = d.getSupportedModes();
            if (modos != null) {
                for (Display.Mode m : modos) if (m != null && m.getRefreshRate() > max) max = m.getRefreshRate();
            }
            if (max <= 0f) {
                try { max = d.getMode().getRefreshRate(); } catch (Throwable ignored) { }
            }
            return Math.round(max * 10f) / 10f;
        } catch (Throwable t) { return 0f; }
    }

    /** Refresco que la pantalla esta usando ahora mismo (Hz reales que reporta Android). */
    public static float hzActual(Context c) {
        try {
            WindowManager wm = (WindowManager) c.getSystemService(Context.WINDOW_SERVICE);
            Display d = wm != null ? wm.getDefaultDisplay() : null;
            if (d == null) return 0f;
            return Math.round(d.getRefreshRate() * 10f) / 10f;
        } catch (Throwable t) { return 0f; }
    }

    private static float leerFloatSistema(ContentResolver cr, String key, float def) {
        try {
            String v = Settings.System.getString(cr, key);
            if (v == null || v.trim().isEmpty()) return def;
            return Float.parseFloat(v.trim());
        } catch (Throwable t) { return def; }
    }

    private static int leerIntGlobal(ContentResolver cr, String key, int def) {
        try { return Settings.Global.getInt(cr, key, def); } catch (Throwable t) { return def; }
    }

    private static void guardarOriginalesJuego(Context c) {
        try {
            SharedPreferences sp = c.getSharedPreferences(PREFS, Context.MODE_PRIVATE);
            if (sp.getBoolean("gb_guardado", false)) return;
            ContentResolver cr = c.getContentResolver();
            SharedPreferences.Editor e = sp.edit();
            for (String k : CLAVES_JUEGO_SYSTEM) e.putString("gb_sys_" + k, Settings.System.getString(cr, k));
            for (String k : CLAVES_JUEGO_GLOBAL) e.putString("gb_glob_" + k, Settings.Global.getString(cr, k));
            e.putBoolean("gb_guardado", true).apply();
        } catch (Throwable ignored) { }
    }

    private static void restaurarClave(ContentResolver cr, boolean sistema, String key, String orig) {
        try {
            if (orig == null) {
                try { cr.delete(sistema ? Settings.System.getUriFor(key) : Settings.Global.getUriFor(key), null, null); }
                catch (Throwable ignored) { }
                try {
                    if (sistema) Settings.System.putString(cr, key, null);
                    else Settings.Global.putString(cr, key, null);
                } catch (Throwable ignored) { }
            } else if (sistema) Settings.System.putString(cr, key, orig);
            else Settings.Global.putString(cr, key, orig);
        } catch (Throwable ignored) { }
    }

    /**
     * Sujeta un WifiLock. v2.4.4: primero pide el de baja latencia (Android 10+); si el sistema no
     * lo concede (en el A07 lo registraba pero no lo retenia), usa el de alto rendimiento clasico.
     * Devuelve el modo que de verdad quedo sujeto (WIFI_*), comprobado con isHeld().
     */
    private static int asegurarWifiJuego(Context c) {
        try {
            if (wifiJuego != null && wifiJuego.isHeld()) return wifiModo;
            soltarWifiJuego();
            Context app = c.getApplicationContext();
            WifiManager wm = (WifiManager) app.getSystemService(Context.WIFI_SERVICE);
            if (wm == null) return WIFI_NINGUNO;
            if (Build.VERSION.SDK_INT >= 29) {
                try {
                    WifiManager.WifiLock wl = wm.createWifiLock(WifiManager.WIFI_MODE_FULL_LOW_LATENCY, "macra:juego_baja_latencia");
                    wl.setReferenceCounted(false);
                    wl.acquire();
                    if (wl.isHeld()) {
                        wifiJuego = wl;
                        wifiModo = WIFI_BAJA_LATENCIA;
                        return wifiModo;
                    }
                    try { wl.release(); } catch (Throwable ignored) { }
                } catch (Throwable ignored) { }
            }
            try {
                WifiManager.WifiLock wl = wm.createWifiLock(WifiManager.WIFI_MODE_FULL_HIGH_PERF, "macra:juego_alto_rendimiento");
                wl.setReferenceCounted(false);
                wl.acquire();
                if (wl.isHeld()) {
                    wifiJuego = wl;
                    wifiModo = WIFI_ALTO_RENDIMIENTO;
                    return wifiModo;
                }
                try { wl.release(); } catch (Throwable ignored) { }
            } catch (Throwable ignored) { }
            return WIFI_NINGUNO;
        } catch (Throwable t) { return WIFI_NINGUNO; }
    }

    private static void soltarWifiJuego() {
        try { if (wifiJuego != null) wifiJuego.release(); } catch (Throwable ignored) { }
        wifiJuego = null;
        wifiModo = WIFI_NINGUNO;
    }

    /**
     * Aplica el boost de JUEGO. Devuelve JSON con lo aplicado; si no hay WRITE_SECURE_SETTINGS
     * devuelve aplicado=false sin romper nada.
     *
     * v2.4.4 (honesto): el refresco se intenta fijar, pero Android 13+ bloquea que una app normal
     * escriba min_refresh_rate/peak_refresh_rate (solo ADB/shell puede). Aqui se comprueba de
     * verdad con read-back y se guarda "gb_hz_soportado": si el sistema lo bloquea, NO se marca
     * como fijado ni se reintenta cada 8 s. El resto de ajustes si se aplican y se verifican.
     */
    public static JSONObject aplicarBoostJuego(Context c) {
        JSONObject o = new JSONObject();
        try {
            boolean puede = puedeEscribirAjustes(c);
            o.put("escrituraOk", puede);
            if (!puede) { o.put("aplicado", false); return o; }
            ContentResolver cr = c.getContentResolver();
            SharedPreferences sp = c.getSharedPreferences(PREFS, Context.MODE_PRIVATE);
            guardarOriginalesJuego(c);
            guardarAnimacionesPrevias(c);
            boolean anim = ponerAnimaciones(c, 0.0f);
            float hz = hzMaximos(c);
            boolean hzOk = false;
            boolean hzBloqueado = false;
            if (hz >= 50f) {
                String hzTxt = (hz == Math.round(hz)) ? String.valueOf(Math.round(hz)) : String.valueOf(hz);
                try {
                    Settings.System.putString(cr, "peak_refresh_rate", hzTxt);
                    Settings.System.putString(cr, "min_refresh_rate", hzTxt);
                } catch (Throwable tBloq) {
                    hzBloqueado = true; // p. ej. "You cannot keep your settings in the secure settings"
                }
                if (!hzBloqueado) {
                    try {
                        String min = Settings.System.getString(cr, "min_refresh_rate");
                        String peak = Settings.System.getString(cr, "peak_refresh_rate");
                        hzOk = min != null && peak != null
                                && hzTxt.equals(min.trim()) && hzTxt.equals(peak.trim());
                    } catch (Throwable ignored) { }
                }
            }
            sp.edit().putBoolean("gb_hz_soportado", hzOk).apply();
            boolean blurOk = false;
            try { Settings.Global.putInt(cr, "disable_window_blurs", 1); blurOk = leerIntGlobal(cr, "disable_window_blurs", 0) == 1; } catch (Throwable ignored) { }
            boolean enhOk = false;
            if (esSamsung()) {
                try { Settings.Global.putInt(cr, "sem_enhanced_cpu_responsiveness", 1); enhOk = leerIntGlobal(cr, "sem_enhanced_cpu_responsiveness", 0) == 1; } catch (Throwable ignored) { }
            }
            boolean ahorroOk = false;
            try { Settings.Global.putInt(cr, "low_power", 0); ahorroOk = leerIntGlobal(cr, "low_power", 1) == 0; } catch (Throwable ignored) { }
            int wifi = asegurarWifiJuego(c);
            sp.edit().putBoolean("gb_wifi_ok", wifi != WIFI_NINGUNO).apply();
            sp.edit().putBoolean("gb_activo", true).apply();
            o.put("aplicado", true);
            o.put("animacionesOk", anim);
            o.put("hzMax", hz);
            o.put("hzForzado", hzOk);
            o.put("hzSoportado", hzOk);
            o.put("hzBloqueadoPorAndroid", hzBloqueado);
            o.put("blurOff", blurOk);
            o.put("enhanced", enhOk);
            o.put("ahorroApagado", ahorroOk);
            o.put("wifiBajaLatencia", wifi == WIFI_BAJA_LATENCIA);
            o.put("wifiLock", wifi != WIFI_NINGUNO);
            o.put("wifiModo", wifi == WIFI_BAJA_LATENCIA ? "low_latency" : (wifi == WIFI_ALTO_RENDIMIENTO ? "high_perf" : ""));
        } catch (Throwable t) {
            try { o.put("aplicado", false); o.put("error", String.valueOf(t.getMessage())); } catch (Exception ignored) { }
        }
        return o;
    }

    public static boolean boostJuegoActivo(Context c) {
        try { return c.getSharedPreferences(PREFS, Context.MODE_PRIVATE).getBoolean("gb_activo", false); }
        catch (Throwable t) { return false; }
    }

    /**
     * "No dejar que se desoptimice": revisa si Android/Samsung deshizo algun ajuste del boost de
     * juego y, si hace falta, lo vuelve a aplicar. Solo escribe cuando algo cambio.
     */
    public static boolean revisarYReaplicarBoostJuego(Context c) {
        try {
            if (!boostJuegoActivo(c)) return false;
            if (!puedeEscribirAjustes(c)) return false;
            ContentResolver cr = c.getContentResolver();
            SharedPreferences sp = c.getSharedPreferences(PREFS, Context.MODE_PRIVATE);
            boolean falta = false;
            for (String k : CLAVES_ANIM) if (leerAnim(cr, k) > 0.01f) { falta = true; break; }
            // v2.4.4: el refresco solo se revisa si de verdad la app pudo fijarlo (read-back OK).
            // En Android 17 una app normal no puede escribirlo: no se reintenta cada 8 s.
            if (sp.getBoolean("gb_hz_soportado", false)) {
                float hz = hzMaximos(c);
                if (hz >= 50f) {
                    float min = leerFloatSistema(cr, "min_refresh_rate", -1f);
                    float peak = leerFloatSistema(cr, "peak_refresh_rate", -1f);
                    if (min + 0.5f < hz || peak + 0.5f < hz) falta = true;
                }
            }
            if (leerIntGlobal(cr, "disable_window_blurs", 0) != 1) falta = true;
            if (esSamsung() && leerIntGlobal(cr, "sem_enhanced_cpu_responsiveness", 0) != 1) falta = true;
            if (leerIntGlobal(cr, "low_power", 0) != 0) falta = true;
            // Solo cuenta como "falta" el Wi-Fi si antes si se pudo sujetar (si el sistema no lo
            // concede, no tiene caso reaplicar el boost cada 8 s por su culpa).
            if (sp.getBoolean("gb_wifi_ok", false) && (wifiJuego == null || !wifiJuego.isHeld())) falta = true;
            if (!falta) return false;
            JSONObject r = aplicarBoostJuego(c);
            return r.optBoolean("aplicado", false);
        } catch (Throwable t) { return false; }
    }

    /** Estado del boost de juego para la UI (activo y qué sigue aplicado de verdad). */
    public static JSONObject estadoBoostJuego(Context c) {
        JSONObject o = new JSONObject();
        try {
            SharedPreferences sp = c.getSharedPreferences(PREFS, Context.MODE_PRIVATE);
            ContentResolver cr = c.getContentResolver();
            boolean activo = sp.getBoolean("gb_activo", false);
            boolean puede = puedeEscribirAjustes(c);
            float hz = hzMaximos(c);
            boolean hzFijado = false;
            if (hz >= 50f) {
                try {
                    hzFijado = leerFloatSistema(cr, "min_refresh_rate", -1f) + 0.5f >= hz
                            && leerFloatSistema(cr, "peak_refresh_rate", -1f) + 0.5f >= hz;
                } catch (Throwable ignored) { }
            }
            boolean wifiSujeto = wifiJuego != null && wifiJuego.isHeld();
            o.put("activo", activo);
            o.put("puede", puede);
            o.put("hzMax", hz);
            o.put("samsung", esSamsung());
            o.put("juego", sp.getString("gb_juego", ""));
            o.put("hzActual", hzActual(c));
            o.put("hzSoportado", sp.getBoolean("gb_hz_soportado", false));
            o.put("hzFijado", hzFijado);
            o.put("hzForzado", activo && hzFijado);
            if (activo && puede) {
                boolean animOk = true;
                for (String k : CLAVES_ANIM) if (leerAnim(cr, k) > 0.01f) { animOk = false; break; }
                o.put("animacionesOk", animOk);
                o.put("blurOff", leerIntGlobal(cr, "disable_window_blurs", 0) == 1);
                o.put("enhanced", esSamsung() && leerIntGlobal(cr, "sem_enhanced_cpu_responsiveness", 0) == 1);
                o.put("ahorroApagado", leerIntGlobal(cr, "low_power", 1) == 0);
                o.put("wifiBajaLatencia", wifiSujeto && wifiModo == WIFI_BAJA_LATENCIA);
                o.put("wifiLock", wifiSujeto);
                o.put("wifiModo", wifiSujeto ? (wifiModo == WIFI_BAJA_LATENCIA ? "low_latency" : "high_perf") : "");
            }
        } catch (Throwable e) {
            try { o.put("error", String.valueOf(e.getMessage())); } catch (Exception ignored) { }
        }
        return o;
    }

    /** Texto corto y verdadero de lo que esta aplicado (para notificacion y toasts). */
    public static String resumenBoostJuego(Context c) {
        try {
            JSONObject e = estadoBoostJuego(c);
            if (!e.optBoolean("activo", false)) return "Boost de juego apagado";
            StringBuilder b = new StringBuilder();
            if (e.optBoolean("enhanced", false)) b.append("procesador al máximo, ");
            if (e.optBoolean("blurOff", false)) b.append("sin desenfoques, ");
            if (e.optBoolean("ahorroApagado", false)) b.append("ahorro apagado, ");
            if (e.optBoolean("animacionesOk", false)) b.append("animaciones en 0, ");
            if (e.optBoolean("hzForzado", false)) b.append("refresco fijado a ").append(Math.round(e.optDouble("hzMax", 0))).append(" Hz, ");
            if (e.optBoolean("wifiBajaLatencia", false)) b.append("Wi-Fi baja latencia, ");
            else if (e.optBoolean("wifiLock", false)) b.append("Wi-Fi alto rendimiento, ");
            String s = b.toString();
            if (s.endsWith(", ")) s = s.substring(0, s.length() - 2);
            return s.isEmpty() ? "activo" : s;
        } catch (Throwable t) { return "activo"; }
    }

    /** Restaura TODO lo que toco el boost de juego (animaciones, Hz, blur, procesador, ahorro, Wi-Fi). */
    public static JSONObject restaurarBoostJuego(Context c) {
        JSONObject o = new JSONObject();
        try {
            SharedPreferences sp = c.getSharedPreferences(PREFS, Context.MODE_PRIVATE);
            ContentResolver cr = c.getContentResolver();
            boolean puede = puedeEscribirAjustes(c);
            // Solo restauramos animaciones si habia un respaldo guardado: asi llamar dos veces
            // "Quitar boost" no pisa las animaciones originales con 1.0.
            boolean anim = sp.getBoolean("anim_guardadas", false) ? restaurarAnimaciones(c) : true;
            boolean restaurado = false;
            if (puede && sp.getBoolean("gb_guardado", false)) {
                for (String k : CLAVES_JUEGO_SYSTEM) restaurarClave(cr, true, k, sp.getString("gb_sys_" + k, null));
                for (String k : CLAVES_JUEGO_GLOBAL) restaurarClave(cr, false, k, sp.getString("gb_glob_" + k, null));
                sp.edit().putBoolean("gb_guardado", false).apply();
                restaurado = true;
            }
            soltarWifiJuego();
            sp.edit().putBoolean("gb_activo", false).remove("gb_juego")
                    .putBoolean("gb_hz_soportado", false).putBoolean("gb_wifi_ok", false).apply();
            o.put("ok", anim || restaurado);
            o.put("ajustesRestaurados", restaurado);
            o.put("animaciones", Math.round(leerAnim(cr, CLAVES_ANIM[0]) * 100) / 100.0);
        } catch (Throwable t) {
            try { o.put("ok", false); o.put("error", String.valueOf(t.getMessage())); } catch (Exception ignored) { }
        }
        return o;
    }

    // ------------------------------------------------------------------ Ahorro de bateria (rendimiento)
    // Android baja el rendimiento del CPU/GPU cuando el "ahorro de bateria" esta encendido (en
    // el A07 de prueba estaba en 1). Con WRITE_SECURE_SETTINGS (ADB una vez) MACRA puede
    // leerlo y, solo si el usuario lo pide, apagarlo antes de jugar y volver a prenderlo.
    // Solo toca la clave global "low_power": no cambia nada mas del sistema.

    public static boolean ahorroBateriaActivo(Context c) {
        try {
            return Settings.Global.getInt(c.getContentResolver(), "low_power", 0) != 0;
        } catch (Throwable t) {
            return false;
        }
    }

    public static JSONObject setAhorroBateria(Context c, boolean activar) {
        JSONObject o = new JSONObject();
        try {
            if (!puedeEscribirAjustes(c)) {
                o.put("ok", false);
                o.put("necesitaPermiso", true);
                o.put("activo", ahorroBateriaActivo(c));
                o.put("error", "Falta el permiso WRITE_SECURE_SETTINGS (conecta por USB y concédelo con MACRA PC)");
                return o;
            }
            Settings.Global.putInt(c.getContentResolver(), "low_power", activar ? 1 : 0);
            boolean ahora = ahorroBateriaActivo(c);
            o.put("ok", ahora == activar);
            o.put("activo", ahora);
            o.put("escrituraOk", true);
            if (ahora != activar) o.put("error", "Android no aplicó el cambio (revisa que no esté bloqueado por el fabricante)");
        } catch (Throwable t) {
            try {
                o.put("ok", false);
                o.put("activo", ahorroBateriaActivo(c));
                o.put("error", String.valueOf(t.getMessage()));
            } catch (Exception ignored) { }
        }
        return o;
    }

    // ------------------------------------------------------------------ Foco (No molestar)
    // Equivale al "bloqueo de notificaciones" de X-Boost / Focus de Hypra. Requiere que el
    // usuario conceda acceso a politicas de notificacion (Ajustes > Acceso especial).

    public static JSONObject focoEstado(Context c) {
        JSONObject o = new JSONObject();
        try {
            NotificationManager nm = (NotificationManager) c.getSystemService(Context.NOTIFICATION_SERVICE);
            boolean policy = Build.VERSION.SDK_INT < 23 || nm.isNotificationPolicyAccessGranted();
            int filtro = nm.getCurrentInterruptionFilter();
            SharedPreferences sp = c.getSharedPreferences(PREFS, Context.MODE_PRIVATE);
            o.put("policy", policy);
            o.put("activo", filtro != NotificationManager.INTERRUPTION_FILTER_ALL);
            o.put("filtro", filtro);
            o.put("guardado", sp.getBoolean("foco_guardado", false));
        } catch (Throwable t) {
            try { o.put("policy", false); o.put("activo", false); o.put("error", String.valueOf(t.getMessage())); } catch (Exception ignored) { }
        }
        return o;
    }

    /**
     * Activa "No molestar" (solo prioridad: alarmas/llamadas segun tu configuracion) guardando
     * el filtro que tenias; al desactivarlo lo devuelve tal cual. Nunca lo hace sin que lo pidas.
     */
    public static JSONObject foco(Context c, boolean activar) {
        JSONObject o = new JSONObject();
        try {
            NotificationManager nm = (NotificationManager) c.getSystemService(Context.NOTIFICATION_SERVICE);
            if (Build.VERSION.SDK_INT >= 23 && !nm.isNotificationPolicyAccessGranted()) {
                o.put("ok", false);
                o.put("necesitaPermiso", true);
            } else {
                SharedPreferences sp = c.getSharedPreferences(PREFS, Context.MODE_PRIVATE);
                if (activar) {
                    if (!sp.getBoolean("foco_guardado", false)) {
                        int prev = nm.getCurrentInterruptionFilter();
                        sp.edit().putInt("foco_prev", prev).putBoolean("foco_guardado", true).apply();
                    }
                    nm.setInterruptionFilter(NotificationManager.INTERRUPTION_FILTER_PRIORITY);
                } else {
                    int prev = sp.getBoolean("foco_guardado", false)
                            ? sp.getInt("foco_prev", NotificationManager.INTERRUPTION_FILTER_ALL)
                            : NotificationManager.INTERRUPTION_FILTER_ALL;
                    nm.setInterruptionFilter(prev);
                    sp.edit().putBoolean("foco_guardado", false).apply();
                }
                o.put("ok", true);
            }
        } catch (Throwable t) {
            try { o.put("ok", false); o.put("error", String.valueOf(t.getMessage())); } catch (Exception ignored) { }
        }
        JSONObject e = focoEstado(c);
        java.util.Iterator<String> it = e.keys();
        while (it.hasNext()) {
            String k = it.next();
            try { if (!o.has(k)) o.put(k, e.opt(k)); } catch (Throwable ignored) { }
        }
        return o;
    }

    // ------------------------------------------------------------------ cache propia

    public static long borrarCache(Context c) {
        long liberado = 0;
        try { liberado += borrarDentro(c.getCacheDir()); } catch (Throwable ignored) { }
        try { liberado += borrarDentro(c.getExternalCacheDir()); } catch (Throwable ignored) { }
        return liberado;
    }

    private static long borrarDentro(File dir) {
        long total = 0;
        if (dir == null || !dir.exists()) return 0;
        File[] hijos = dir.listFiles();
        if (hijos == null) return 0;
        for (File f : hijos) {
            try {
                if (f.isDirectory()) {
                    total += borrarDentro(f);
                    f.delete();
                } else {
                    long t = f.length();
                    if (f.delete()) total += t;
                }
            } catch (Throwable ignored) { }
        }
        return total;
    }

    // ------------------------------------------------------------------ proteccion y deteccion

    /** App que esta al frente segun UsageStats (necesita permiso de uso). "" si no se sabe. */
    private static String appEnPrimerPlano(Context c) {
        try {
            UsageStatsManager usm = (UsageStatsManager) c.getSystemService(Context.USAGE_STATS_SERVICE);
            if (usm == null) return "";
            long now = System.currentTimeMillis();
            UsageEvents ev = usm.queryEvents(now - 60L * 60 * 1000, now);
            if (ev == null) return "";
            Map<String, Integer> tipo = new HashMap<String, Integer>();
            Map<String, Long> ts = new HashMap<String, Long>();
            UsageEvents.Event e = new UsageEvents.Event();
            long pantallaApagada = 0, pantallaEncendida = 0;
            while (ev.hasNextEvent()) {
                ev.getNextEvent(e);
                int t = e.getEventType();
                String pkg = e.getPackageName();
                if (t == UsageEvents.Event.MOVE_TO_FOREGROUND) {
                    if (pkg != null) { tipo.put(pkg, t); ts.put(pkg, e.getTimeStamp()); }
                } else if (t == UsageEvents.Event.MOVE_TO_BACKGROUND) {
                    if (pkg != null) { tipo.put(pkg, t); ts.put(pkg, e.getTimeStamp()); }
                } else if (t == UsageEvents.Event.SCREEN_NON_INTERACTIVE) {
                    if (e.getTimeStamp() > pantallaApagada) pantallaApagada = e.getTimeStamp();
                } else if (t == UsageEvents.Event.SCREEN_INTERACTIVE) {
                    if (e.getTimeStamp() > pantallaEncendida) pantallaEncendida = e.getTimeStamp();
                }
            }
            if (pantallaApagada > pantallaEncendida) return "";
            String mejor = "";
            long mejorTs = -1;
            for (Map.Entry<String, Integer> en : tipo.entrySet()) {
                if (en.getValue() == null || en.getValue() != UsageEvents.Event.MOVE_TO_FOREGROUND) continue;
                Long t = ts.get(en.getKey());
                long v = t != null ? t : 0;
                if (v > mejorTs) { mejorTs = v; mejor = en.getKey(); }
            }
            return mejor;
        } catch (Throwable t) {
            return "";
        }
    }

    /** Apps de usuario que se usaron en los ultimos 30 min y ya no estan al frente. */
    private static Set<String> appsEnSegundoPlano(Context c, String frente, Set<String> prot) {
        Set<String> bg = new HashSet<String>();
        try {
            UsageStatsManager usm = (UsageStatsManager) c.getSystemService(Context.USAGE_STATS_SERVICE);
            if (usm != null) {
                long now = System.currentTimeMillis();
                UsageEvents ev = usm.queryEvents(now - 30L * 60 * 1000, now);
                if (ev != null) {
                    Map<String, Integer> tipo = new HashMap<String, Integer>();
                    UsageEvents.Event e = new UsageEvents.Event();
                    while (ev.hasNextEvent()) {
                        ev.getNextEvent(e);
                        int t = e.getEventType();
                        String pkg = e.getPackageName();
                        if (pkg == null) continue;
                        if (t == UsageEvents.Event.MOVE_TO_FOREGROUND || t == UsageEvents.Event.MOVE_TO_BACKGROUND) {
                            tipo.put(pkg, t);
                        }
                    }
                    for (Map.Entry<String, Integer> en : tipo.entrySet()) {
                        String p = en.getKey();
                        if (en.getValue() != null && en.getValue() == UsageEvents.Event.MOVE_TO_BACKGROUND
                                && p != null && !p.equals(frente) && !prot.contains(p)) {
                            bg.add(p);
                        }
                    }
                }
            }
        } catch (Throwable ignored) { }
        // Respaldo: procesos en 2do plano que Android quiera reportar (en Android moderno suele
        // incluir solo los propios; por eso la deteccion principal es UsageStats).
        try {
            ActivityManager am = (ActivityManager) c.getSystemService(Context.ACTIVITY_SERVICE);
            if (am != null) {
                List<ActivityManager.RunningAppProcessInfo> procs = am.getRunningAppProcesses();
                if (procs != null) for (ActivityManager.RunningAppProcessInfo p : procs) {
                    if (p == null || p.processName == null) continue;
                    if (!prot.contains(p.processName) && p.importance > ActivityManager.RunningAppProcessInfo.IMPORTANCE_VISIBLE) {
                        bg.add(p.processName);
                    }
                }
            }
        } catch (Throwable ignored) { }
        return bg;
    }

    /**
     * Paquetes que NO se tocan: MACRA, el lanzador, el teclado, la app/juego en primer plano
     * (detectada por uso) y todo lo visible (importancia <= IMPORTANCE_VISIBLE).
     */
    private static Set<String> protegidos(Context c, ActivityManager am, String frente) {
        Set<String> prot = new HashSet<String>();
        try {
            prot.add(c.getPackageName());
            if (frente != null && frente.length() > 0) prot.add(frente);
            PackageManager pm = c.getPackageManager();
            try {
                Intent home = new Intent(Intent.ACTION_MAIN);
                home.addCategory(Intent.CATEGORY_HOME);
                ResolveInfo ri = pm.resolveActivity(home, PackageManager.MATCH_DEFAULT_ONLY);
                if (ri != null && ri.activityInfo != null && ri.activityInfo.packageName != null) {
                    prot.add(ri.activityInfo.packageName);
                }
            } catch (Throwable ignored) { }
            try {
                String ime = Settings.Secure.getString(c.getContentResolver(), Settings.Secure.DEFAULT_INPUT_METHOD);
                if (ime != null && ime.contains("/")) prot.add(ime.substring(0, ime.indexOf('/')));
            } catch (Throwable ignored) { }
            try {
                List<ActivityManager.RunningAppProcessInfo> procs = am.getRunningAppProcesses();
                if (procs != null) {
                    for (ActivityManager.RunningAppProcessInfo p : procs) {
                        if (p == null || p.processName == null) continue;
                        if (p.importance <= ActivityManager.RunningAppProcessInfo.IMPORTANCE_VISIBLE) {
                            prot.add(p.processName);
                        }
                    }
                }
            } catch (Throwable ignored) { }
        } catch (Throwable ignored) { }
        return prot;
    }

    private static Set<String> procesosCorriendo(ActivityManager am) {
        Set<String> s = new HashSet<String>();
        try {
            List<ActivityManager.RunningAppProcessInfo> procs = am.getRunningAppProcesses();
            if (procs != null) for (ActivityManager.RunningAppProcessInfo p : procs) {
                if (p != null && p.processName != null) s.add(p.processName);
            }
        } catch (Throwable ignored) { }
        return s;
    }

    private static String nombrePaquete(Context c, String pkg) {
        if (pkg == null || pkg.length() == 0) return "";
        try {
            PackageManager pm = c.getPackageManager();
            return pm.getApplicationLabel(pm.getApplicationInfo(pkg, 0)).toString();
        } catch (Throwable t) {
            return pkg;
        }
    }

    /**
     * HYPER BOOST completo. Devuelve JSON con lo medido antes/despues.
     * - Detecta la app/juego en primer plano y solo pide cerrar apps de usuario que de verdad
     *   estan en 2do plano (usadas en los ultimos 30 min y ya no al frente, o procesos de fondo).
     * - Guarda las animaciones actuales y las pone en 0 si hay WRITE_SECURE_SETTINGS.
     * - Limpia la cache propia de MACRA y suelta memoria de su propio proceso.
     * - Mide tiempo real, RAM liberada y RAM Plus (ZRAM/swap) usada.
     *
     * v2.4.3: ademas aplica el boost de JUEGO real (refresco maximo, sin desenfoques, CPU al
     * maximo en Samsung, ahorro apagado, animaciones 0 y Wi-Fi de baja latencia) y arranca
     * BoostJuegoService para que se mantenga aplicado hasta que el usuario lo quite.
     * boost(ctx, false) es el camino del Vigilante: no enciende el boost de juego solo.
     */
    public static JSONObject boost(Context ctx) {
        return boost(ctx, true);
    }

    public static JSONObject boost(Context ctx, boolean conJuego) {
        JSONObject o = new JSONObject();
        long t0 = SystemClock.elapsedRealtime();
        try {
            Context c = ctx.getApplicationContext();
            ActivityManager am = (ActivityManager) c.getSystemService(Context.ACTIVITY_SERVICE);
            long[] antes = memoria(c);
            long[] miAntes = meminfo();
            String frente = appEnPrimerPlano(c);
            Set<String> prot = protegidos(c, am, frente);
            Set<String> corriendo = procesosCorriendo(am);
            Set<String> enBg = appsEnSegundoPlano(c, frente, prot);
            PackageManager pm = c.getPackageManager();
            List<ApplicationInfo> apps = pm.getInstalledApplications(0);
            int revisadas = 0;
            int intentadas = 0;
            int sistemaSaltadas = 0;
            int protegidas = 0;
            for (int i = 0; i < apps.size(); i++) {
                ApplicationInfo ai = apps.get(i);
                if (ai == null || ai.packageName == null) continue;
                if (ai.packageName.equals(c.getPackageName())) continue;
                boolean sistema = (ai.flags & ApplicationInfo.FLAG_SYSTEM) != 0
                        || (ai.flags & ApplicationInfo.FLAG_UPDATED_SYSTEM_APP) != 0;
                if (sistema) { sistemaSaltadas++; continue; }
                revisadas++;
                if (prot.contains(ai.packageName)) { protegidas++; continue; }
                try {
                    boolean estaba = enBg.contains(ai.packageName) || corriendo.contains(ai.packageName);
                    if (estaba) {
                        am.killBackgroundProcesses(ai.packageName);
                        intentadas++;
                    }
                } catch (Throwable ignored) { }
            }
            // Boost de JUEGO v2.4.3: refresco maximo, procesador al maximo (Samsung), sin
            // desenfoques, ahorro de bateria apagado, animaciones en 0 y Wi-Fi de baja latencia.
            // (Antes solo apagaba animaciones; el resto era cerrar apps de fondo.)
            JSONObject juego;
            boolean anim;
            String nomJuego = "";
            if (conJuego) {
                juego = aplicarBoostJuego(c);
                anim = juego.optBoolean("animacionesOk", false);
                nomJuego = (frente != null && frente.length() > 0 && !frente.equals(c.getPackageName()))
                        ? nombrePaquete(c, frente) : "";
                if (nomJuego.length() > 0) {
                    try {
                        c.getSharedPreferences(PREFS, Context.MODE_PRIVATE).edit()
                                .putString("gb_juego", nomJuego).apply();
                    } catch (Throwable ignored) { }
                }
                // "Que no se desoptimice": BoostJuegoService mantiene aplicado el boost de juego.
                if (juego.optBoolean("aplicado", false)) BoostJuegoService.iniciar(c);
            } else {
                // Camino del Vigilante: NO enciende el boost de juego por su cuenta; solo lo
                // mantiene si el usuario lo dejo activo. Si no, solo animaciones (como antes).
                if (boostJuegoActivo(c)) {
                    revisarYReaplicarBoostJuego(c);
                    juego = estadoBoostJuego(c);
                    juego.put("aplicado", juego.optBoolean("activo", false));
                    nomJuego = juego.optString("juego", "");
                    anim = juego.optBoolean("animacionesOk", false);
                } else {
                    juego = new JSONObject();
                    boolean animOk = false;
                    try {
                        guardarAnimacionesPrevias(c);
                        animOk = ponerAnimaciones(c, 0.0f);
                    } catch (Throwable ignored) { }
                    anim = animOk;
                }
            }
            long cache = borrarCache(c);
            // Soltar lo que MACRA tiene en su propio proceso.
            try { System.gc(); } catch (Throwable ignored) { }
            try { Thread.sleep(500); } catch (Exception ignored) { }
            long[] desp = memoria(c);
            long[] miDesp = meminfo();
            long swapAntesKb = Math.max(0, miAntes[2] - miAntes[3]);
            long swapDespKb = Math.max(0, miDesp[2] - miDesp[3]);
            o.put("liberadoMb", Math.max(0, Math.round((desp[1] - antes[1]) / 1048576.0)));
            o.put("ramAntesPct", antes[0] > 0 ? Math.round(100.0 * (antes[0] - antes[1]) / antes[0]) : 0);
            o.put("ramDespuesPct", desp[0] > 0 ? Math.round(100.0 * (desp[0] - desp[1]) / desp[0]) : 0);
            o.put("ramLibreMb", Math.round(desp[1] / 1048576.0));
            o.put("ramLibreAntesMb", Math.round(antes[1] / 1048576.0));
            o.put("appsCerradas", intentadas);
            o.put("appsRevisadas", revisadas);
            o.put("appsProtegidas", protegidas);
            o.put("appsSistema", sistemaSaltadas);
            o.put("swapAntesMb", Math.round(swapAntesKb / 1024.0));
            o.put("swapDespuesMb", Math.round(swapDespKb / 1024.0));
            o.put("animacionesOk", anim);
            o.put("animacionesPrevias", anim);
            o.put("juegoOptimizado", juego.optBoolean("aplicado", false));
            o.put("hzMax", juego.optDouble("hzMax", 0));
            o.put("hzForzado", juego.optBoolean("hzForzado", false));
            o.put("hzSoportado", juego.optBoolean("hzSoportado", false));
            o.put("blurOff", juego.optBoolean("blurOff", false));
            o.put("enhanced", juego.optBoolean("enhanced", false));
            o.put("ahorroApagado", juego.optBoolean("ahorroApagado", false));
            o.put("wifiBajaLatencia", juego.optBoolean("wifiBajaLatencia", false));
            o.put("wifiLock", juego.optBoolean("wifiLock", false));
            o.put("juegoObjetivo", nomJuego);
            o.put("cacheMb", Math.round(cache / 1048576.0 * 10) / 10.0);
            o.put("escrituraOk", anim || puedeEscribirAjustes(c));
            o.put("appProtegida", nombrePaquete(c, frente));
            o.put("appProtegidaPkg", frente == null ? "" : frente);
            o.put("deteccion", (frente != null && frente.length() > 0) ? "uso" : "procesos");
            o.put("ms", SystemClock.elapsedRealtime() - t0);
        } catch (Throwable e) {
            try { o.put("error", String.valueOf(e.getMessage())); } catch (Exception ignored) { }
        }
        return o;
    }
}
