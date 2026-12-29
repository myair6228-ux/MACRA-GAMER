package com.macra.mobile;

import android.app.Notification;
import android.app.NotificationChannel;
import android.app.NotificationManager;
import android.app.PendingIntent;
import android.app.Service;
import android.content.Context;
import android.content.Intent;
import android.content.SharedPreferences;
import android.content.pm.ServiceInfo;
import android.content.res.ColorStateList;
import android.content.res.Configuration;
import android.graphics.Canvas;
import android.graphics.Matrix;
import android.graphics.SweepGradient;
import android.graphics.Color;
import android.graphics.Paint;
import android.graphics.PixelFormat;
import android.graphics.Rect;
import android.graphics.Typeface;
import android.graphics.drawable.GradientDrawable;
import android.os.Build;
import android.os.Handler;
import android.os.IBinder;
import android.os.Looper;
import android.provider.Settings;
import android.util.DisplayMetrics;
import android.util.TypedValue;
import android.view.Gravity;
import android.view.MotionEvent;
import android.view.View;
import android.view.WindowManager;
import android.view.animation.DecelerateInterpolator;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.SeekBar;
import android.widget.TextView;
import android.widget.Toast;

import org.json.JSONArray;
import org.json.JSONObject;

/**
 * MACRA Panel de juego flotante (estilo Game Assistant de OPPO Reno 6 / Game Space).
 *
 * - Barrita "handle" v2.4.2 (como el video de Instagram): una linea blanca delgada y corta,
 *   discreta, SIEMPRE pegada al borde IZQUIERDO de la pantalla, sin texto ni fondo. Se desliza
 *   solo en vertical por ese borde. Requiere permiso de
 *   "Aparecer sobre otras apps" / SYSTEM_ALERT_WINDOW, que el usuario concede a mano.
 * - Al tocarla se abren los paneles laterales tipo command center (v2.4.0):
 *   izquierda = HYPER MODE (juego elegido, reloj de sesion, medidor de temperatura, minigrafica,
 *   bloques SESION/BATERIA/REFRESCO y stats);
 *   derecha = COMMANDS (Boost, Mira, Foco, Ahorro con confirmacion, Grabar pantalla, Filtro calido,
 *   Pantalla, Estado, Entrenar, Sensi, sliders de mira/filtro, Cerrar sesion). En horizontal se abren
 *   los dos; en vertical va todo en un solo panel desplazable. Al girar la pantalla NO se cierran.
 * - La barrita SIEMPRE queda pegada al borde IZQUIERDO; arrastrarla solo la mueve en vertical.
 * - Es un panel legitimo de rendimiento: NO lee toques dentro de juegos, NO inyecta gestos,
 *   NO modifica ajustes del juego ni usa accesibilidad/root.
 */
public class PanelService extends Service {

    public static final String CANAL = "macra_panel_juego";
    public static final int NOTIF_ID = 7702;
    public static final String ACCION_PARAR = "com.macra.mobile.PARAR_PANEL_JUEGO";

    private static final String PREFS = "macra_panel_flotante";
    private static final String CLAVE_ACTIVO = "activo";
    private static final String CLAVE_HUD = "hud";
    private static final String CLAVE_HUD_ESTILO = "hud_estilo";
    private static final String CLAVE_HUD_COLOR = "hud_color";
    private static final String CLAVE_HUD_TAM = "hud_tam";
    private static final String CLAVE_HUD_OPAC = "hud_opac";
    private static final String CLAVE_LADO = "lado_derecha";
    private static final String CLAVE_Y = "pestana_y";
    private static final String CLAVE_FILTRO_NIVEL = "filtro_nivel";
    private static final String PREFS_GAMER = "macra_gamer";

    private WindowManager wm;
    private Handler h;
    private View pestana;
    private EntrenoOverlay entreno;
    private String juegoSensi = null;
    private android.view.ViewGroup panel;
    private View panelDer;
    private View hud;
    private WindowManager.LayoutParams lpPestana;
    private WindowManager.LayoutParams lpPanel;
    private WindowManager.LayoutParams lpPanelDer;
    private boolean panelAbierto = false;
    private boolean panelPrincipalAbierto = false;
    private boolean ahorroActivo = false;
    private boolean focoActivo = false;
    private boolean confirmAhorro = false;
    private long sesionInicio = 0;
    private GaugeTempView gaugeTemp;
    private SparkView sparkTemp;
    private TextView txtReloj;
    private TextView btnFoco;
    private TextView btnAhorro;
    private TextView lblTam;
    private TextView lblOpac;
    private SeekBar seekTam;
    private SeekBar seekOpac;
    private SeekBar seekFiltro;
    private TextView lblFiltro;
    private TextView btnFiltro;
    private TextView btnGrabar;
    private TextView chipLive;
    private TextView txtChipActivas;
    private TextView txtCabJuego;
    private TextView statSesion;
    private TextView statBat;
    private TextView statHz;
    private View filtroView;
    private WindowManager.LayoutParams lpFiltro;
    private boolean filtroActivo = false;
    private float hzActual = 0f;
    private final java.util.ArrayList<Float> histTemp = new java.util.ArrayList<Float>();
    private boolean hudActivo = false;
    /** La pestana y el panel SIEMPRE van pegados al borde IZQUIERDO (estilo OPPO Reno 6 Lite). */
    private final boolean ladoDerecha = false;
    private int hudEstiloActual = 0;
    private String hudFirmaActual = "";
    private volatile boolean vivo = false;
    private TextView txtStats;
    private TextView txtRes;
    private TextView btnBoost;
    private TextView btnHud;
    private Runnable tick;

    public static boolean estaActivo(Context c) {
        try {
            SharedPreferences p = c.getSharedPreferences(PREFS, Context.MODE_PRIVATE);
            return p.getBoolean(CLAVE_ACTIVO, false);
        } catch (Throwable t) {
            return false;
        }
    }

    public static void marcarActivo(Context c, boolean activo) {
        try {
            c.getSharedPreferences(PREFS, Context.MODE_PRIVATE)
                    .edit().putBoolean(CLAVE_ACTIVO, activo).apply();
        } catch (Throwable ignored) { }
    }

    public static boolean hudPreferido(Context c) {
        try {
            return c.getSharedPreferences(PREFS, Context.MODE_PRIVATE).getBoolean(CLAVE_HUD, false);
        } catch (Throwable t) {
            return false;
        }
    }

    public static void guardarHud(Context c, boolean activo) {
        try {
            c.getSharedPreferences(PREFS, Context.MODE_PRIVATE)
                    .edit().putBoolean(CLAVE_HUD, activo).apply();
        } catch (Throwable ignored) { }
    }

    /** Mira (Crosshair Studio MACRA): estilo 0 aro+marcas, 1 punto, 2 cruz, 3 semi-cruz, 4 chevron, 5 aro+punto. */
    public static final int HUD_ESTILOS = 6;

    public static int hudEstilo(Context c) {
        try {
            int v = c.getSharedPreferences(PREFS, Context.MODE_PRIVATE).getInt(CLAVE_HUD_ESTILO, 0);
            return v < 0 ? 0 : (Math.min(v, HUD_ESTILOS - 1));
        } catch (Throwable t) {
            return 0;
        }
    }

    public static void guardarHudEstilo(Context c, int estilo) {
        try {
            int v = estilo < 0 ? 0 : Math.min(estilo, HUD_ESTILOS - 1);
            c.getSharedPreferences(PREFS, Context.MODE_PRIVATE)
                    .edit().putInt(CLAVE_HUD_ESTILO, v).apply();
        } catch (Throwable ignored) { }
    }

    /** Color de la mira (ARGB). Por defecto cian MACRA. */
    public static int hudColor(Context c) {
        try {
            return c.getSharedPreferences(PREFS, Context.MODE_PRIVATE).getInt(CLAVE_HUD_COLOR, 0xFF2FD8FF);
        } catch (Throwable t) {
            return 0xFF2FD8FF;
        }
    }

    public static void guardarHudColor(Context c, int color) {
        try {
            int rgb = color & 0x00FFFFFF;
            c.getSharedPreferences(PREFS, Context.MODE_PRIVATE)
                    .edit().putInt(CLAVE_HUD_COLOR, 0xFF000000 | rgb).apply();
        } catch (Throwable ignored) { }
    }

    /** Tamano de la mira en porcentaje (60 a 160). */
    public static int hudTam(Context c) {
        try {
            int v = c.getSharedPreferences(PREFS, Context.MODE_PRIVATE).getInt(CLAVE_HUD_TAM, 100);
            return Math.max(60, Math.min(160, v));
        } catch (Throwable t) {
            return 100;
        }
    }

    public static void guardarHudTam(Context c, int tam) {
        try {
            int v = Math.max(60, Math.min(160, tam));
            c.getSharedPreferences(PREFS, Context.MODE_PRIVATE)
                    .edit().putInt(CLAVE_HUD_TAM, v).apply();
        } catch (Throwable ignored) { }
    }

    /** Opacidad de la mira en porcentaje (30 a 100). */
    public static int hudOpac(Context c) {
        try {
            int v = c.getSharedPreferences(PREFS, Context.MODE_PRIVATE).getInt(CLAVE_HUD_OPAC, 90);
            return Math.max(30, Math.min(100, v));
        } catch (Throwable t) {
            return 90;
        }
    }

    public static void guardarHudOpac(Context c, int opac) {
        try {
            int v = Math.max(30, Math.min(100, opac));
            c.getSharedPreferences(PREFS, Context.MODE_PRIVATE)
                    .edit().putInt(CLAVE_HUD_OPAC, v).apply();
        } catch (Throwable ignored) { }
    }

    private static String firmaHud(Context c) {
        return hudEstilo(c) + "|" + hudColor(c) + "|" + hudTam(c) + "|" + hudOpac(c);
    }

    private int dp(float v) {
        return (int) (v * getResources().getDisplayMetrics().density + 0.5f);
    }

    /** Tamano real de la pantalla ahora mismo (cambia al girar; no depende de las metricas viejas del servicio). */
    private int[] pantalla() {
        int[] r = new int[2];
        try {
            if (wm != null) {
                if (Build.VERSION.SDK_INT >= 30) {
                    Rect b = wm.getCurrentWindowMetrics().getBounds();
                    if (b.width() > 0 && b.height() > 0) {
                        r[0] = b.width();
                        r[1] = b.height();
                        return r;
                    }
                } else if (wm.getDefaultDisplay() != null) {
                    DisplayMetrics m = new DisplayMetrics();
                    wm.getDefaultDisplay().getRealMetrics(m);
                    if (m.widthPixels > 0 && m.heightPixels > 0) {
                        r[0] = m.widthPixels;
                        r[1] = m.heightPixels;
                        return r;
                    }
                }
            }
        } catch (Throwable ignored) { }
        DisplayMetrics m = getResources().getDisplayMetrics();
        r[0] = m.widthPixels;
        r[1] = m.heightPixels;
        return r;
    }

    @Override
    public void onConfigurationChanged(Configuration nueva) {
        super.onConfigurationChanged(nueva);
        if (pestana == null || lpPestana == null || wm == null) return;
        try {
            int[] s = pantalla();
            int w = lpPestana.width, hh = lpPestana.height;
            lpPestana.x = ladoDerecha ? Math.max(0, s[0] - w) : 0;
            lpPestana.y = Math.max(dp(44), Math.min(Math.max(dp(44), s[1] - hh - dp(28)), lpPestana.y));
            wm.updateViewLayout(pestana, lpPestana);
            if (panelAbierto) {
                if (panelPrincipalAbierto) {
                    // El panel principal NO se cierra al girar: se rehace con el nuevo tamano
                    // (en horizontal se abren los dos paneles; en vertical uno solo con todo).
                    try { if (panel != null) wm.removeView(panel); } catch (Throwable ignored) { }
                    try { if (panelDer != null) wm.removeView(panelDer); } catch (Throwable ignored) { }
                    panel = null;
                    panelDer = null;
                    limpiarRefsPaneles();
                    panelAbierto = false;
                    mostrarPanel();
                } else {
                    quitarPanel();
                }
            }
            if (filtroView != null && lpFiltro != null) {
                lpFiltro.width = WindowManager.LayoutParams.MATCH_PARENT;
                lpFiltro.height = WindowManager.LayoutParams.MATCH_PARENT;
                try { wm.updateViewLayout(filtroView, lpFiltro); } catch (Throwable ignored) { }
            }
        } catch (Throwable ignored) { }
    }

    @Override
    public void onCreate() {
        super.onCreate();
        h = new Handler(Looper.getMainLooper());
        wm = (WindowManager) getSystemService(WINDOW_SERVICE);
    }

    @Override
    public IBinder onBind(Intent intent) {
        return null;
    }

    @Override
    public int onStartCommand(Intent intent, int flags, int startId) {
        if (intent != null && ACCION_PARAR.equals(intent.getAction())) {
            pararTodo();
            return START_NOT_STICKY;
        }
        Notification n = construirNotificacion();
        try {
            if (Build.VERSION.SDK_INT >= 34) {
                startForeground(NOTIF_ID, n, ServiceInfo.FOREGROUND_SERVICE_TYPE_SPECIAL_USE);
            } else {
                startForeground(NOTIF_ID, n);
            }
        } catch (Throwable t) {
            try { startForeground(NOTIF_ID, n); } catch (Throwable t2) {
                marcarActivo(this, false);
                stopSelf();
                return START_NOT_STICKY;
            }
        }

        if (Build.VERSION.SDK_INT >= 23 && !Settings.canDrawOverlays(this)) {
            Toast.makeText(this, "Falta el permiso «Aparecer sobre otras apps» para el panel flotante", Toast.LENGTH_LONG).show();
            marcarActivo(this, false);
            try { stopForeground(true); } catch (Throwable ignored) { }
            stopSelf();
            return START_NOT_STICKY;
        }

        marcarActivo(this, true);
        vivo = true;
        if (sesionInicio == 0) sesionInicio = System.currentTimeMillis();
        if (pestana == null) {
            try {
                crearPestana();
            } catch (Throwable t) {
                Toast.makeText(this, "No se pudo mostrar el panel flotante: " + t.getMessage(), Toast.LENGTH_LONG).show();
                pararTodo();
                return START_NOT_STICKY;
            }
        }
        if (hudPreferido(this) && hud == null) {
            try { mostrarHud(); } catch (Throwable ignored) { }
        }
        iniciarTick();
        // START_STICKY: si Android mata el servicio por memoria, lo vuelve a crear solo.
        return START_STICKY;
    }

    @Override
    public void onTaskRemoved(Intent rootIntent) {
        // Si cierras MACRA desde Recientes, el panel flotante sigue vivo (servicio en primer plano).
        super.onTaskRemoved(rootIntent);
        try {
            if (vivo && h != null) iniciarTick();
        } catch (Throwable ignored) { }
    }

    private void pararTodo() {
        vivo = false;
        sesionInicio = 0;
        quitarFiltroView();
        quitarPanel();
        quitarHud(false);
        if (entreno != null) {
            try { entreno.cerrarSilencioso(); } catch (Throwable ignored) { }
            entreno = null;
        }
        if (h != null && tick != null) {
            try { h.removeCallbacks(tick); } catch (Throwable ignored) { }
        }
        try {
            if (pestana != null && wm != null) wm.removeView(pestana);
        } catch (Throwable ignored) { }
        pestana = null;
        marcarActivo(this, false);
        try { stopForeground(true); } catch (Throwable ignored) { }
        stopSelf();
    }

    @Override
    public void onDestroy() {
        vivo = false;
        sesionInicio = 0;
        quitarFiltroView();
        quitarPanel();
        quitarHud(false);
        if (entreno != null) {
            try { entreno.cerrarSilencioso(); } catch (Throwable ignored) { }
            entreno = null;
        }
        try {
            if (pestana != null && wm != null) wm.removeView(pestana);
        } catch (Throwable ignored) { }
        pestana = null;
        marcarActivo(this, false);
        if (h != null && tick != null) {
            try { h.removeCallbacks(tick); } catch (Throwable ignored) { }
        }
        super.onDestroy();
    }

    // ------------------------------------------------------------------ pestana lateral

    private void guardarPosicion() {
        try {
            int y = lpPestana != null ? lpPestana.y : -1;
            getSharedPreferences(PREFS, MODE_PRIVATE).edit()
                    .putBoolean(CLAVE_LADO, ladoDerecha)
                    .putInt(CLAVE_Y, y)
                    .apply();
        } catch (Throwable ignored) { }
    }

    /**
     * Barrita lateral v2.4.2 (como el video de Instagram): una linea blanca DELGADA y CORTA
     * pegada al borde IZQUIERDO de la pantalla, sin texto ni fondo (solo ~4 x 34 dp visibles;
     * antes era una lengueta de 32 x 102 dp con ⚡ y MACRA). Se arrastra solo por ese borde
     * (vertical) y tocarla abre/cierra el panel lateral, que entra desde la izquierda.
     */
    private void crearPestana() {
        final int[] pant = pantalla();
        final int w = dp(26);   // area tactil discreta (la linea visible mide dp(4) de ancho)
        final int hh = dp(52);  // alto del area tactil (la linea visible mide dp(34) de alto)
        SharedPreferences prefs = getSharedPreferences(PREFS, MODE_PRIVATE);
        int yGuardado = prefs.getInt(CLAVE_Y, -1);
        int minY = dp(44);
        int maxY = Math.max(minY, pant[1] - hh - dp(28));
        int yIni = yGuardado >= 0 ? yGuardado : (int) (pant[1] * 0.36f);
        yIni = Math.max(minY, Math.min(maxY, yIni));

        LinearLayout caja = new LinearLayout(this);
        caja.setOrientation(LinearLayout.VERTICAL);
        caja.setGravity(Gravity.CENTER_VERTICAL);
        caja.setPadding(dp(2), 0, 0, 0); // la linea queda pegada al borde izquierdo
        caja.setBackgroundColor(Color.TRANSPARENT);

        // La "barrita": linea blanca vertical, delgada, corta y con puntas redondeadas.
        View linea = new View(this);
        GradientDrawable fondo = new GradientDrawable(GradientDrawable.Orientation.TOP_BOTTOM,
                new int[]{0xF2FFFFFF, 0xD9FFFFFF});
        fondo.setCornerRadius(dp(2));
        linea.setBackground(fondo);
        caja.addView(linea, new LinearLayout.LayoutParams(dp(4), dp(34)));

        lpPestana = new WindowManager.LayoutParams(
                w, hh,
                Build.VERSION.SDK_INT >= 26 ? WindowManager.LayoutParams.TYPE_APPLICATION_OVERLAY
                        : WindowManager.LayoutParams.TYPE_PHONE,
                WindowManager.LayoutParams.FLAG_NOT_FOCUSABLE,
                PixelFormat.TRANSLUCENT);
        lpPestana.gravity = Gravity.TOP | Gravity.START;
        lpPestana.x = ladoDerecha ? Math.max(0, pant[0] - w) : 0;
        lpPestana.y = yIni;

        caja.setOnTouchListener(new View.OnTouchListener() {
            private float downX, downY;
            private int iniX, iniY;
            private boolean movio;

            @Override
            public boolean onTouch(View v, MotionEvent e) {
                switch (e.getActionMasked()) {
                    case MotionEvent.ACTION_DOWN:
                        downX = e.getRawX();
                        downY = e.getRawY();
                        iniX = lpPestana.x;
                        iniY = lpPestana.y;
                        movio = false;
                        return true;
                    case MotionEvent.ACTION_MOVE: {
                        float dx = e.getRawX() - downX;
                        float dy = e.getRawY() - downY;
                        if (Math.abs(dx) > dp(5) || Math.abs(dy) > dp(5)) movio = true;
                        if (movio) {
                            int[] m = pantalla();
                            int minY = dp(44);
                            int maxY = Math.max(minY, m[1] - hh - dp(28));
                            lpPestana.y = Math.max(minY, Math.min(maxY, iniY + (int) dy));
                            // La pestana SIEMPRE queda pegada al borde IZQUIERDO; solo se mueve en vertical.
                            lpPestana.x = 0;
                            try { wm.updateViewLayout(v, lpPestana); } catch (Throwable ignored) { }
                        }
                        return true;
                    }
                    case MotionEvent.ACTION_UP:
                        if (!movio) {
                            alternarPanel();
                        } else {
                            // Solo se desliza en vertical por el borde izquierdo; los paneles NO se cierran.
                            guardarPosicion();
                        }
                        return true;
                    case MotionEvent.ACTION_CANCEL:
                        return true;
                }
                return false;
            }
        });

        wm.addView(caja, lpPestana);
        pestana = caja;
    }

    private void alternarPanel() {
        if (panelAbierto) quitarPanel();
        else mostrarPanel();
    }

    private void limpiarRefsPaneles() {
        txtStats = null;
        txtRes = null;
        btnBoost = null;
        btnHud = null;
        btnFoco = null;
        btnAhorro = null;
        gaugeTemp = null;
        sparkTemp = null;
        txtReloj = null;
        lblTam = null;
        lblOpac = null;
        seekTam = null;
        seekOpac = null;
        seekFiltro = null;
        lblFiltro = null;
        btnFiltro = null;
        btnGrabar = null;
        chipLive = null;
        txtChipActivas = null;
        txtCabJuego = null;
        statSesion = null;
        statBat = null;
        statHz = null;
        confirmAhorro = false;
    }

    private void quitarFiltroView() {
        try { if (filtroView != null && wm != null) wm.removeView(filtroView); } catch (Throwable ignored) { }
        filtroView = null;
        filtroActivo = false;
    }

    private void quitarPanel() {
        if (entreno != null) {
            try { entreno.cerrarSilencioso(); } catch (Throwable ignored) { }
            entreno = null;
        }
        quitarFiltroView();
        final View p = panel, pd = panelDer;
        panel = null;
        panelDer = null;
        limpiarRefsPaneles();
        panelAbierto = false;
        panelPrincipalAbierto = false;
        animarSalida(p, false);
        animarSalida(pd, true);
    }

    private void animarSalida(final View v, boolean derecha) {
        if (v == null || wm == null) return;
        try {
            float destino = derecha ? v.getWidth() : -v.getWidth();
            if (destino == 0f) {
                wm.removeView(v);
                return;
            }
            v.animate().translationX(destino).setDuration(170).withEndAction(new Runnable() {
                @Override
                public void run() {
                    try { wm.removeView(v); } catch (Throwable ignored) { }
                }
            }).start();
        } catch (Throwable t) {
            try { wm.removeView(v); } catch (Throwable ignored) { }
        }
    }

    // ------------------------------------------------------------------ HUD (punto de mira)

    private void mostrarHud() {
        if (hud != null || wm == null) return;
        hudEstiloActual = hudEstilo(this);
        hudFirmaActual = firmaHud(this);
        CrosshairView c = new CrosshairView(this, hudEstiloActual, hudColor(this), hudTam(this), hudOpac(this));
        WindowManager.LayoutParams lp = new WindowManager.LayoutParams(
                dp(64), dp(64),
                Build.VERSION.SDK_INT >= 26 ? WindowManager.LayoutParams.TYPE_APPLICATION_OVERLAY
                        : WindowManager.LayoutParams.TYPE_PHONE,
                WindowManager.LayoutParams.FLAG_NOT_TOUCHABLE
                        | WindowManager.LayoutParams.FLAG_NOT_FOCUSABLE
                        | WindowManager.LayoutParams.FLAG_LAYOUT_IN_SCREEN,
                PixelFormat.TRANSLUCENT);
        lp.gravity = Gravity.CENTER;
        try {
            wm.addView(c, lp);
            hud = c;
            hudActivo = true;
            guardarHud(this, true);
        } catch (Throwable ignored) { }
        actualizarBtnHud();
    }

    /** Quita la mira de la pantalla. Si guardarPref=false (apagar el panel, cambiar de estilo)
     *  respeta lo que eligio el usuario en la pestana Gamer. */
    private void quitarHud(boolean guardarPref) {
        if (hud != null && wm != null) {
            try { wm.removeView(hud); } catch (Throwable ignored) { }
        }
        hud = null;
        hudActivo = false;
        hudFirmaActual = "";
        if (guardarPref) guardarHud(this, false);
        actualizarBtnHud();
    }

    /** Mantiene la mira sincronizada con la pestana Gamer (preferencia + estilo). */
    private void sincronizarHud() {
        if (wm == null) return;
        boolean pref = hudPreferido(this);
        if (pref && hud == null) {
            try { mostrarHud(); } catch (Throwable ignored) { }
        } else if (!pref && hud != null) {
            quitarHud(false);
        } else if (pref && hud != null && !firmaHud(this).equals(hudFirmaActual)) {
            quitarHud(false);
            try { mostrarHud(); } catch (Throwable ignored) { }
        }
    }

    private void actualizarBtnHud() {
        if (btnHud != null) {
            btnHud.setText(hudActivo ? "🎯 Mira: ON" : "🎯 Mira: OFF");
            estiloToggle(btnHud, hudActivo);
        }
    }

    /** Mira flotante estilo Crosshair Studio MACRA: 6 formas, color, tamano y opacidad. */
    private static class CrosshairView extends View {
        private final Paint p = new Paint(Paint.ANTI_ALIAS_FLAG);
        private final int estilo;
        private final float esc;

        CrosshairView(Context c, int estilo, int color, int tam, int opac) {
            super(c);
            this.estilo = estilo;
            this.esc = Math.max(0.6f, Math.min(1.6f, tam / 100f));
            float dens = getResources().getDisplayMetrics().density;
            int alfa = Math.round(255f * Math.max(0.3f, Math.min(1f, opac / 100f)));
            p.setColor((color & 0x00FFFFFF) | (alfa << 24));
            p.setStrokeWidth(Math.max(1.6f, dens * 1.7f * Math.min(1.25f, esc)));
            p.setStrokeCap(Paint.Cap.ROUND);
            p.setStrokeJoin(Paint.Join.ROUND);
            p.setStyle(estilo == 1 ? Paint.Style.FILL : Paint.Style.STROKE);
        }

        @Override
        protected void onDraw(Canvas cv) {
            float w = getWidth(), hgt = getHeight();
            float cx = w / 2f, cy = hgt / 2f;
            float m = Math.min(w, hgt);
            float R = Math.min(m * 0.44f, m * 0.36f * esc + m * 0.06f);
            switch (estilo) {
                case 1:
                    cv.drawCircle(cx, cy, Math.max(2.2f, m * 0.085f * esc), p);
                    return;
                case 2: {
                    float gap = R * 0.18f;
                    cv.drawLine(cx - R, cy, cx - gap, cy, p);
                    cv.drawLine(cx + gap, cy, cx + R, cy, p);
                    cv.drawLine(cx, cy - R, cx, cy - gap, p);
                    cv.drawLine(cx, cy + gap, cx, cy + R, p);
                    return;
                }
                case 3: {
                    float gap = R * 0.2f;
                    cv.drawLine(cx - R, cy, cx - gap, cy, p);
                    cv.drawLine(cx + gap, cy, cx + R, cy, p);
                    cv.drawLine(cx, cy - gap, cx, cy - R, p);
                    return;
                }
                case 4: {
                    float R2 = R * 0.78f;
                    cv.drawLine(cx - R2, cy + R2 * 0.45f, cx, cy - R2 * 0.45f, p);
                    cv.drawLine(cx, cy - R2 * 0.45f, cx + R2, cy + R2 * 0.45f, p);
                    Paint.Style antes = p.getStyle();
                    p.setStyle(Paint.Style.FILL);
                    cv.drawCircle(cx, cy + R2 * 0.02f, Math.max(1.6f, m * 0.045f * esc), p);
                    p.setStyle(antes);
                    return;
                }
                case 5: {
                    float r = R * 0.72f;
                    cv.drawCircle(cx, cy, r, p);
                    Paint.Style antes = p.getStyle();
                    p.setStyle(Paint.Style.FILL);
                    cv.drawCircle(cx, cy, Math.max(1.8f, r * 0.16f), p);
                    p.setStyle(antes);
                    return;
                }
                default: {
                    float r = R * 0.62f;
                    float gap = r * 0.32f;
                    cv.drawCircle(cx, cy, r, p);
                    cv.drawLine(cx - r * 1.28f, cy, cx - gap, cy, p);
                    cv.drawLine(cx + gap, cy, cx + r * 1.28f, cy, p);
                    cv.drawLine(cx, cy - r * 1.28f, cx, cy - gap, p);
                    cv.drawLine(cx, cy + gap, cx, cy + r * 1.28f, p);
                    Paint.Style antes = p.getStyle();
                    p.setStyle(Paint.Style.FILL);
                    cv.drawCircle(cx, cy, Math.max(1.5f, r * 0.13f), p);
                    p.setStyle(antes);
                }
            }
        }
    }

    // ------------------------------------------------------------------ panel lateral

    private GradientDrawable fondo(int colorArriba, int colorAbajo, int stroke, float radioDp) {
        GradientDrawable g = new GradientDrawable(GradientDrawable.Orientation.TL_BR,
                new int[]{colorArriba, colorAbajo});
        g.setCornerRadius(dp(radioDp));
        if (stroke != 0) g.setStroke(dp(1), stroke);
        return g;
    }

    private TextView texto(String s, float sp, int color, boolean bold) {
        TextView t = new TextView(this);
        t.setText(s);
        t.setTextSize(TypedValue.COMPLEX_UNIT_SP, sp);
        t.setTextColor(color);
        if (bold) t.setTypeface(Typeface.DEFAULT_BOLD);
        return t;
    }

    private TextView boton(String s, int colorA, int colorB, int colorTexto, int stroke, View.OnClickListener click) {
        TextView b = texto(s, 13, colorTexto, true);
        b.setGravity(Gravity.CENTER);
        b.setPadding(dp(10), dp(11), dp(10), dp(11));
        b.setBackground(fondo(colorA, colorB, stroke, 14));
        b.setClickable(true);
        b.setFocusable(true);
        b.setOnClickListener(click);
        return b;
    }

    private LinearLayout.LayoutParams ancho(int topDp) {
        LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(
                LinearLayout.LayoutParams.MATCH_PARENT, LinearLayout.LayoutParams.WRAP_CONTENT);
        lp.setMargins(0, dp(topDp), 0, 0);
        return lp;
    }

    private boolean esDosPaneles() {
        int[] p = pantalla();
        return p[0] > p[1] && p[0] >= dp(600);
    }

    /** Fondo oscuro tipo command center (negro con borde rojo). La izquierda redondea a la
     *  derecha y la derecha redondea a la izquierda, como los paneles laterales del juego. */
    private GradientDrawable fondoDer(boolean derecha) {
        GradientDrawable g = new GradientDrawable(GradientDrawable.Orientation.TL_BR,
                new int[]{0xF210111C, 0xF5070710});
        float r = dp(24), z = 0;
        if (derecha) g.setCornerRadii(new float[]{r, r, z, z, z, z, r, r});
        else g.setCornerRadii(new float[]{z, z, r, r, r, r, z, z});
        g.setStroke(dp(1), 0xCCFF2D44);
        return g;
    }

    private TextView chip(String s, int colorTxt, int colorBg, int stroke) {
        TextView c = texto(s, 8.5f, colorTxt, true);
        c.setPadding(dp(8), dp(4), dp(8), dp(4));
        c.setBackground(fondo(colorBg, colorBg, stroke, 20));
        c.setGravity(Gravity.CENTER);
        return c;
    }

    private LinearLayout.LayoutParams peso(int topDp, int leftDp, int rightDp) {
        LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(0, LinearLayout.LayoutParams.WRAP_CONTENT, 1f);
        lp.setMargins(dp(leftDp), dp(topDp), dp(rightDp), 0);
        return lp;
    }

    private TextView botonPanel(String s, boolean on, View.OnClickListener click) {
        TextView b = texto(s, 11.5f, on ? 0xFFFFFFFF : 0xFFC9D1E6, true);
        b.setGravity(Gravity.CENTER);
        b.setPadding(dp(3), dp(7), dp(3), dp(7));
        b.setBackground(on ? fondo(0xFF3A0D18, 0xFF220812, 0xFFFF3B4E, 13)
                : fondo(0xFF141826, 0xFF0C0F1A, 0xFF2B3248, 13));
        b.setClickable(true);
        b.setFocusable(true);
        b.setOnClickListener(click);
        return b;
    }

    private void estiloToggle(TextView b, boolean on) {
        try {
            b.setBackground(on ? fondo(0xFF3A0D18, 0xFF220812, 0xFFFF3B4E, 13)
                    : fondo(0xFF141826, 0xFF0C0F1A, 0xFF2B3248, 13));
            b.setTextColor(on ? 0xFFFFFFFF : 0xFFC9D1E6);
        } catch (Throwable ignored) { }
    }

    private void tintSeek(SeekBar sb) {
        try {
            sb.setProgressTintList(ColorStateList.valueOf(0xFFFF3B4E));
            sb.setThumbTintList(ColorStateList.valueOf(0xFFFF3B4E));
            sb.setProgressBackgroundTintList(ColorStateList.valueOf(0xFF2B3248));
        } catch (Throwable ignored) { }
    }

    /** Reloj de temperatura con arco rojo/naranja (estilo panel de stats del reel de Hypra,
     *  dibujado desde cero con Paint de Android, sin copiar recursos de nadie). */
    private static class GaugeTempView extends View {
        private final Paint p = new Paint(Paint.ANTI_ALIAS_FLAG);
        private final float d;
        private float temp = -1f;

        GaugeTempView(Context c, float density) {
            super(c);
            d = density;
        }

        void setTemp(float t) {
            temp = t;
            invalidate();
        }

        @Override
        protected void onDraw(Canvas cv) {
            int w = getWidth(), h = getHeight();
            if (w <= 0 || h <= 0) return;
            float cx = w / 2f, cy = h * 0.56f;
            float R = Math.min(w * 0.40f, h * 0.44f);
            android.graphics.RectF oval = new android.graphics.RectF(cx - R, cy - R, cx + R, cy + R);
            p.setStyle(Paint.Style.STROKE);
            p.setStrokeCap(Paint.Cap.ROUND);
            p.setStrokeWidth(7f * d);
            p.setShader(null);
            p.setColor(0x26FFFFFF);
            cv.drawArc(oval, 140, 260, false, p);
            float frac = temp <= 0 ? 0.28f : Math.max(0.06f, Math.min(1f, (temp - 20f) / 30f));
            SweepGradient sg = new SweepGradient(cx, cy,
                    new int[]{0xFFFFC23D, 0xFFFF7A3D, 0xFFFF2D4E}, new float[]{0f, 0.55f, 1f});
            Matrix m = new Matrix();
            m.setRotate(140, cx, cy);
            sg.setLocalMatrix(m);
            p.setShader(sg);
            p.setStrokeWidth(9f * d);
            cv.drawArc(oval, 140, 260 * frac, false, p);
            p.setShader(null);
            p.setStyle(Paint.Style.FILL);
            p.setTextAlign(Paint.Align.CENTER);
            p.setTypeface(Typeface.DEFAULT_BOLD);
            p.setColor(0xFFFFFFFF);
            p.setTextSize(25f * d);
            String ts = temp > 0 ? String.format(java.util.Locale.US, "%.1f°C", temp) : "--.-°C";
            cv.drawText(ts, cx, cy + 8f * d, p);
            p.setTypeface(Typeface.DEFAULT);
            p.setTextSize(8f * d);
            p.setColor(0xFF8B93A8);
            cv.drawText("TEMPERATURA", cx, cy + 24f * d, p);
        }
    }

    /** Minigrafica de la temperatura (ultimos ~40 s) en rojo. */
    private static class SparkView extends View {
        private final Paint p = new Paint(Paint.ANTI_ALIAS_FLAG);
        private final java.util.ArrayList<Float> datos;

        SparkView(Context c, java.util.ArrayList<Float> datos) {
            super(c);
            this.datos = datos;
        }

        @Override
        protected void onDraw(Canvas cv) {
            int w = getWidth(), h = getHeight();
            if (w <= 0 || h <= 0) return;
            float pad = h * 0.16f;
            p.setStyle(Paint.Style.STROKE);
            p.setStrokeWidth(Math.max(1.6f, h * 0.055f));
            p.setStrokeCap(Paint.Cap.ROUND);
            p.setStrokeJoin(Paint.Join.ROUND);
            p.setColor(0xFFFF3B4E);
            if (datos.size() < 2) {
                cv.drawLine(pad, h * 0.55f, w - pad, h * 0.55f, p);
                return;
            }
            float min = Float.MAX_VALUE, max = -Float.MAX_VALUE;
            for (int i = 0; i < datos.size(); i++) {
                float v = datos.get(i);
                if (v < min) min = v;
                if (v > max) max = v;
            }
            if (max - min < 1f) max = min + 1f;
            android.graphics.Path pa = new android.graphics.Path();
            float lx = pad, ly = h - pad;
            for (int i = 0; i < datos.size(); i++) {
                float x = pad + (w - 2 * pad) * i / (datos.size() - 1f);
                float y = (h - pad) - (h - 2 * pad) * ((datos.get(i) - min) / (max - min));
                if (i == 0) pa.moveTo(x, y);
                else pa.lineTo(x, y);
                lx = x;
                ly = y;
            }
            cv.drawPath(pa, p);
            p.setStyle(Paint.Style.FILL);
            cv.drawCircle(lx, ly, Math.max(2f, h * 0.08f), p);
        }
    }

    /** Crea una ventana de panel: izquierda (HYPER MODE) o derecha (COMMANDS).
     *  conComandos=true mete los atajos dentro de la misma ventana (modo vertical). */
    private void crearVentanaPanel(final boolean derecha, final boolean conComandos) {
        final ScrollView sc = new ScrollView(this);
        sc.setFillViewport(true);
        sc.setVerticalScrollBarEnabled(false);
        sc.setOverScrollMode(View.OVER_SCROLL_NEVER);
        sc.setBackground(fondoDer(derecha));
        sc.setElevation(dp(12));
        sc.setClipToPadding(true);
        sc.setPadding(dp(13), dp(11), dp(13), dp(12));

        LinearLayout caja = new LinearLayout(this);
        caja.setOrientation(LinearLayout.VERTICAL);

        if (!derecha) {
            LinearLayout cab = new LinearLayout(this);
            cab.setOrientation(LinearLayout.HORIZONTAL);
            cab.setGravity(Gravity.CENTER_VERTICAL);
            cab.addView(texto("HYPER MODE", 15, 0xFFFFFFFF, true),
                    new LinearLayout.LayoutParams(0, LinearLayout.LayoutParams.WRAP_CONTENT, 1f));
            chipLive = chip("● LIVE", 0xFFFF8A97, 0xFF2A0B12, 0xFF6E1B2A);
            cab.addView(chipLive,
                    new LinearLayout.LayoutParams(LinearLayout.LayoutParams.WRAP_CONTENT, LinearLayout.LayoutParams.WRAP_CONTENT));
            caja.addView(cab, ancho(0));

            LinearLayout subRow = new LinearLayout(this);
            subRow.setOrientation(LinearLayout.HORIZONTAL);
            subRow.setGravity(Gravity.CENTER_VERTICAL);
            txtCabJuego = texto("Tu sesión en vivo · MACRA", 9, 0xFF8B93A8, false);
            subRow.addView(txtCabJuego, new LinearLayout.LayoutParams(0, LinearLayout.LayoutParams.WRAP_CONTENT, 1f));
            txtReloj = texto("00:00", 10.5f, 0xFFC9D1E6, true);
            subRow.addView(txtReloj);
            caja.addView(subRow, ancho(2));

            gaugeTemp = new GaugeTempView(this, getResources().getDisplayMetrics().density);
            caja.addView(gaugeTemp, new LinearLayout.LayoutParams(LinearLayout.LayoutParams.MATCH_PARENT, dp(136)));

            sparkTemp = new SparkView(this, histTemp);
            LinearLayout.LayoutParams sp = new LinearLayout.LayoutParams(LinearLayout.LayoutParams.MATCH_PARENT, dp(28));
            sp.setMargins(dp(6), 0, dp(6), 0);
            caja.addView(sparkTemp, sp);

            LinearLayout statsRow = new LinearLayout(this);
            statsRow.setOrientation(LinearLayout.HORIZONTAL);
            statSesion = agregarStat(statsRow, "SESIÓN", "00:00");
            statBat = agregarStat(statsRow, "BATERÍA", "—");
            statHz = agregarStat(statsRow, "REFRESCO", "—");
            caja.addView(statsRow, ancho(8));

            LinearLayout chips = new LinearLayout(this);
            chips.setOrientation(LinearLayout.HORIZONTAL);
            chips.setGravity(Gravity.CENTER_VERTICAL);
            chips.addView(chip("● Live stats", 0xFFDDE3F2, 0xFF151826, 0xFF2B3248));
            LinearLayout.LayoutParams c2 = new LinearLayout.LayoutParams(LinearLayout.LayoutParams.WRAP_CONTENT, LinearLayout.LayoutParams.WRAP_CONTENT);
            c2.setMargins(dp(6), 0, 0, 0);
            chips.addView(chip("● Live monitor", 0xFFDDE3F2, 0xFF151826, 0xFF2B3248), c2);
            caja.addView(chips, ancho(6));

            txtStats = texto("Leyendo estado del teléfono…", 11, 0xFFDDE3F2, false);
            txtStats.setLineSpacing(dp(2), 1f);
            caja.addView(txtStats, ancho(8));

            txtRes = texto("", 11, 0xFF86EFAC, true);
            txtRes.setVisibility(View.GONE);
            caja.addView(txtRes, ancho(6));
        } else {
            LinearLayout cab = new LinearLayout(this);
            cab.setOrientation(LinearLayout.HORIZONTAL);
            cab.setGravity(Gravity.CENTER_VERTICAL);
            cab.addView(texto("COMMANDS", 15, 0xFFFFFFFF, true),
                    new LinearLayout.LayoutParams(0, LinearLayout.LayoutParams.WRAP_CONTENT, 1f));
            txtChipActivas = chip("0 ACTIVAS", 0xFFFF8A97, 0xFF2A0B12, 0xFF6E1B2A);
            cab.addView(txtChipActivas,
                    new LinearLayout.LayoutParams(LinearLayout.LayoutParams.WRAP_CONTENT, LinearLayout.LayoutParams.WRAP_CONTENT));
            caja.addView(cab, ancho(0));
            caja.addView(texto("Atajos sobre tu juego · sin salir de la partida", 9, 0xFF8B93A8, false), ancho(2));
        }

        if (conComandos) agregarComandos(caja);

        if (!derecha) {
            LinearLayout fila = new LinearLayout(this);
            fila.setOrientation(LinearLayout.HORIZONTAL);
            TextView btnOcultar = botonPanel("Ocultar", false, new View.OnClickListener() {
                @Override
                public void onClick(View v) { quitarPanel(); }
            });
            fila.addView(btnOcultar, peso(dp(10), 0, 4));
            TextView btnApagar = botonPanel("Apagar panel", false, new View.OnClickListener() {
                @Override
                public void onClick(View v) { pararTodo(); }
            });
            fila.addView(btnApagar, peso(dp(10), 4, 0));
            caja.addView(fila, ancho(0));
        } else {
            TextView btnFin = botonPanel("✕  Cerrar sesión", true, new View.OnClickListener() {
                @Override
                public void onClick(View v) { quitarPanel(); }
            });
            caja.addView(btnFin, ancho(12));
            TextView btnApagar = botonPanel("Apagar panel", false, new View.OnClickListener() {
                @Override
                public void onClick(View v) { pararTodo(); }
            });
            caja.addView(btnApagar, ancho(6));
        }

        sc.addView(caja, new ScrollView.LayoutParams(
                ScrollView.LayoutParams.MATCH_PARENT, ScrollView.LayoutParams.WRAP_CONTENT));

        // Tamano real: ancho fijo y alto = el del contenido, pero nunca mayor que la pantalla.
        int padH = dp(13) + dp(13), padV = dp(11) + dp(12);
        int[] pant = pantalla();
        int margen = dp(8);
        int anchoPanel = Math.min(dp(300), Math.max(dp(190), pant[0] - dp(46)));
        int maxAlto = Math.max(dp(220), pant[1] - 2 * margen);
        int altoContenido = 0;
        try {
            caja.measure(View.MeasureSpec.makeMeasureSpec(Math.max(dp(120), anchoPanel - padH), View.MeasureSpec.EXACTLY),
                    View.MeasureSpec.makeMeasureSpec(Math.max(dp(120), maxAlto - padV), View.MeasureSpec.AT_MOST));
            altoContenido = caja.getMeasuredHeight();
        } catch (Throwable ignored) { }
        int altoVentana = altoContenido > 0 ? Math.min(maxAlto, altoContenido + padV)
                : Math.min(maxAlto, dp(430));

        WindowManager.LayoutParams lp = new WindowManager.LayoutParams(
                anchoPanel, altoVentana,
                Build.VERSION.SDK_INT >= 26 ? WindowManager.LayoutParams.TYPE_APPLICATION_OVERLAY
                        : WindowManager.LayoutParams.TYPE_PHONE,
                WindowManager.LayoutParams.FLAG_NOT_FOCUSABLE,
                PixelFormat.TRANSLUCENT);
        lp.gravity = Gravity.TOP | (derecha ? Gravity.END : Gravity.START);
        lp.x = 0;
        int yPestana = lpPestana != null ? lpPestana.y : (int) (pant[1] * 0.36f);
        int y = yPestana - dp(90);
        lp.y = Math.max(margen, Math.min(y, Math.max(margen, pant[1] - altoVentana - margen)));
        sc.setTranslationX(derecha ? anchoPanel : -anchoPanel);
        try {
            wm.addView(sc, lp);
        } catch (Throwable t) {
            Toast.makeText(this, "No se pudo abrir el panel: " + t.getMessage(), Toast.LENGTH_SHORT).show();
            return;
        }
        if (derecha) {
            panelDer = sc;
            lpPanelDer = lp;
        } else {
            panel = sc;
            lpPanel = lp;
        }
    }

    private TextView agregarStat(LinearLayout fila, String label, String valor) {
        LinearLayout col = new LinearLayout(this);
        col.setOrientation(LinearLayout.VERTICAL);
        col.addView(texto(label, 7.5f, 0xFF8B93A8, true));
        TextView v = texto(valor, 15, 0xFFFFFFFF, true);
        col.addView(v);
        fila.addView(col, new LinearLayout.LayoutParams(0, LinearLayout.LayoutParams.WRAP_CONTENT, 1f));
        return v;
    }

    private String juegoSelNombre() {
        try {
            return getSharedPreferences(PREFS_GAMER, MODE_PRIVATE).getString("juego_nombre", "");
        } catch (Throwable t) {
            return "";
        }
    }

    private int filtroNivel() {
        try {
            int v = getSharedPreferences(PREFS, MODE_PRIVATE).getInt(CLAVE_FILTRO_NIVEL, 18);
            return Math.max(0, Math.min(45, v));
        } catch (Throwable t) {
            return 18;
        }
    }

    private void guardarFiltroNivel(int v) {
        try {
            getSharedPreferences(PREFS, MODE_PRIVATE).edit()
                    .putInt(CLAVE_FILTRO_NIVEL, Math.max(0, Math.min(45, v))).apply();
        } catch (Throwable ignored) { }
    }

    /** Filtro calido: una capa de color translucida que NO recibe toques. Suaviza el cansancio visual
     *  (no es un filtro de GPU ni cambia los colores reales del juego). Se puede quitar cuando quieras. */
    private void alternarFiltro() {
        filtroActivo = !filtroActivo;
        if (filtroActivo) {
            try {
                if (filtroView == null) {
                    View v = new View(this);
                    v.setClickable(false);
                    v.setFocusable(false);
                    lpFiltro = new WindowManager.LayoutParams(
                            WindowManager.LayoutParams.MATCH_PARENT, WindowManager.LayoutParams.MATCH_PARENT,
                            Build.VERSION.SDK_INT >= 26 ? WindowManager.LayoutParams.TYPE_APPLICATION_OVERLAY
                                    : WindowManager.LayoutParams.TYPE_PHONE,
                            WindowManager.LayoutParams.FLAG_NOT_FOCUSABLE
                                    | WindowManager.LayoutParams.FLAG_NOT_TOUCHABLE
                                    | WindowManager.LayoutParams.FLAG_LAYOUT_IN_SCREEN
                                    | WindowManager.LayoutParams.FLAG_LAYOUT_NO_LIMITS,
                            PixelFormat.TRANSLUCENT);
                    lpFiltro.gravity = Gravity.TOP | Gravity.START;
                    filtroView = v;
                    wm.addView(filtroView, lpFiltro);
                }
                aplicarColorFiltro();
                traerPanelesAlFrente();
            } catch (Throwable t) {
                filtroActivo = false;
                quitarFiltroView();
            }
        } else {
            quitarFiltroView();
        }
        actualizarBotonesPanel();
        try {
            Toast.makeText(this, filtroActivo
                    ? "🔳 Filtro cálido activado (capa suave; no cambia los colores reales del juego)"
                    : "Filtro desactivado", Toast.LENGTH_SHORT).show();
        } catch (Throwable ignored) { }
    }

    private void aplicarColorFiltro() {
        if (filtroView == null) return;
        float frac = filtroNivel() / 100f;
        int alpha = Math.max(0, Math.min(140, Math.round(frac * 255f)));
        filtroView.setBackgroundColor(Color.argb(alpha, 0xFF, 0x96, 0x40));
    }

    /** El filtro se agrega debajo de los paneles: se re-colocan para que sigan legibles encima. */
    private void traerPanelesAlFrente() {
        try {
            if (panel != null && lpPanel != null) {
                panel.setTranslationX(0f);
                wm.removeView(panel);
                wm.addView(panel, lpPanel);
            }
        } catch (Throwable ignored) { }
        try {
            if (panelDer != null && lpPanelDer != null) {
                panelDer.setTranslationX(0f);
                wm.removeView(panelDer);
                wm.addView(panelDer, lpPanelDer);
            }
        } catch (Throwable ignored) { }
    }

    private void agregarComandos(LinearLayout caja) {
        if (!(caja instanceof LinearLayout)) return;
        LinearLayout filaTit = new LinearLayout(this);
        filaTit.setOrientation(LinearLayout.HORIZONTAL);
        filaTit.setGravity(Gravity.CENTER_VERTICAL);
        filaTit.addView(texto("ATAJOS EN JUEGO", 10, 0xFFFF8A97, true),
                new LinearLayout.LayoutParams(0, LinearLayout.LayoutParams.WRAP_CONTENT, 1f));
        if (txtChipActivas == null) {
            txtChipActivas = chip("0 ACTIVAS", 0xFFFF8A97, 0xFF2A0B12, 0xFF6E1B2A);
            filaTit.addView(txtChipActivas);
        }
        caja.addView(filaTit, ancho(8));

        // Fila 1: Boost | Mira
        LinearLayout r1 = new LinearLayout(this);
        r1.setOrientation(LinearLayout.HORIZONTAL);
        btnBoost = botonPanel("⚡ Boost", false, new View.OnClickListener() {
            @Override
            public void onClick(View v) { lanzarBoost(); }
        });
        r1.addView(btnBoost, peso(0, 0, 4));
        btnHud = botonPanel("🎯 Mira: OFF", false, new View.OnClickListener() {
            @Override
            public void onClick(View v) {
                if (hudActivo) quitarHud(true); else mostrarHud();
                actualizarBotonesPanel();
            }
        });
        r1.addView(btnHud, peso(0, 4, 0));
        caja.addView(r1, ancho(5));

        // Fila 2: Foco | Ahorro
        LinearLayout r2 = new LinearLayout(this);
        r2.setOrientation(LinearLayout.HORIZONTAL);
        btnFoco = botonPanel("🌙 Foco: OFF", false, new View.OnClickListener() {
            @Override
            public void onClick(View v) {
                confirmAhorro = false;
                actualizarBotonesPanel();
                final boolean activar = !focoActivo;
                new Thread(new Runnable() {
                    @Override
                    public void run() {
                        final JSONObject r = BoostUtil.foco(PanelService.this, activar);
                        if (h == null) return;
                        h.post(new Runnable() {
                            @Override
                            public void run() {
                                boolean ok = r.optBoolean("ok", false);
                                String msg;
                                if (ok) {
                                    msg = r.optBoolean("activo", false) ? "🌙 Foco (No molestar) activado"
                                            : "🌙 Foco desactivado (tu filtro quedó como estaba)";
                                } else if (r.optBoolean("necesitaPermiso", false)) {
                                    msg = "Foco: concede «No molestar» a MACRA desde la app";
                                } else {
                                    msg = "No se pudo cambiar Foco" + (r.has("error") ? ": " + r.optString("error") : "");
                                }
                                try { Toast.makeText(PanelService.this, msg, Toast.LENGTH_SHORT).show(); } catch (Throwable ignored) { }
                                actualizarStats();
                            }
                        });
                    }
                }).start();
            }
        });
        r2.addView(btnFoco, peso(0, 0, 4));
        btnAhorro = botonPanel("🔋 Ahorro: OFF", false, new View.OnClickListener() {
            @Override
            public void onClick(View v) {
                if (!confirmAhorro) {
                    confirmAhorro = true;
                    actualizarBotonesPanel();
                    try {
                        Toast.makeText(PanelService.this, ahorroActivo
                                ? "Toca otra vez para QUITAR el ahorro de batería (reversible)"
                                : "Toca otra vez para ACTIVAR el ahorro de batería (reversible)", Toast.LENGTH_SHORT).show();
                    } catch (Throwable ignored) { }
                    if (h != null) {
                        h.postDelayed(new Runnable() {
                            @Override
                            public void run() {
                                if (confirmAhorro) {
                                    confirmAhorro = false;
                                    actualizarBotonesPanel();
                                }
                            }
                        }, 4500);
                    }
                    return;
                }
                confirmAhorro = false;
                final boolean activar = !ahorroActivo;
                actualizarBotonesPanel();
                new Thread(new Runnable() {
                    @Override
                    public void run() {
                        final JSONObject r = BoostUtil.setAhorroBateria(PanelService.this, activar);
                        if (h == null) return;
                        h.post(new Runnable() {
                            @Override
                            public void run() {
                                boolean ok = r.optBoolean("ok", false);
                                String msg;
                                if (ok) {
                                    msg = activar ? "🔋 Ahorro de batería activado (gasta menos; baja rendimiento)"
                                            : "⚡ Ahorro de batería quitado (rendimiento completo)";
                                } else {
                                    msg = r.optString("error", "No se pudo cambiar el ahorro de batería");
                                }
                                try { Toast.makeText(PanelService.this, msg, Toast.LENGTH_LONG).show(); } catch (Throwable ignored) { }
                                actualizarStats();
                            }
                        });
                    }
                }).start();
            }
        });
        r2.addView(btnAhorro, peso(0, 4, 0));
        caja.addView(r2, ancho(5));

        // Fila 3: Grabar (MediaProjection con permiso del sistema) | Filtro calido
        LinearLayout r3 = new LinearLayout(this);
        r3.setOrientation(LinearLayout.HORIZONTAL);
        btnGrabar = botonPanel("⏺ Grabar", false, new View.OnClickListener() {
            @Override
            public void onClick(View v) {
                try {
                    if (GrabadorService.estaActivo()) {
                        Intent st = new Intent(PanelService.this, GrabadorService.class);
                        st.setAction(GrabadorService.ACCION_STOP);
                        startService(st);
                        Toast.makeText(PanelService.this, "Guardando grabación…", Toast.LENGTH_SHORT).show();
                    } else {
                        Intent req = new Intent(PanelService.this, MainActivity.class);
                        req.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK | Intent.FLAG_ACTIVITY_SINGLE_TOP | Intent.FLAG_ACTIVITY_CLEAR_TOP);
                        req.putExtra("macra_accion", "record");
                        startActivity(req);
                    }
                } catch (Throwable t) {
                    try { Toast.makeText(PanelService.this, "No se pudo abrir la grabación: " + t.getMessage(), Toast.LENGTH_SHORT).show(); } catch (Throwable ignored) { }
                }
            }
        });
        r3.addView(btnGrabar, peso(0, 0, 4));
        btnFiltro = botonPanel("🔳 Filtro: OFF", false, new View.OnClickListener() {
            @Override
            public void onClick(View v) { alternarFiltro(); }
        });
        r3.addView(btnFiltro, peso(0, 4, 0));
        caja.addView(r3, ancho(5));

        // Fila 4: Pantalla (Hz + ajustes) | Estado (abre MACRA en Inicio)
        LinearLayout r4 = new LinearLayout(this);
        r4.setOrientation(LinearLayout.HORIZONTAL);
        TextView btnPantalla = botonPanel("🖥️ Pantalla", false, new View.OnClickListener() {
            @Override
            public void onClick(View v) {
                try {
                    String hz = hzActual > 0 ? (Math.round(hzActual) + " Hz") : "— Hz";
                    Toast.makeText(PanelService.this, "Pantalla " + hz + " · abriendo ajustes de pantalla", Toast.LENGTH_SHORT).show();
                    Intent i = new Intent(Settings.ACTION_DISPLAY_SETTINGS);
                    i.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
                    startActivity(i);
                } catch (Throwable ignored) { }
            }
        });
        r4.addView(btnPantalla, peso(0, 0, 4));
        TextView btnEstado = botonPanel("📊 Estado", false, new View.OnClickListener() {
            @Override
            public void onClick(View v) {
                try {
                    Intent i = new Intent(PanelService.this, MainActivity.class);
                    i.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK | Intent.FLAG_ACTIVITY_SINGLE_TOP | Intent.FLAG_ACTIVITY_CLEAR_TOP);
                    i.putExtra("abrir_tab", "inicio");
                    startActivity(i);
                } catch (Throwable ignored) { }
            }
        });
        r4.addView(btnEstado, peso(0, 4, 0));
        caja.addView(r4, ancho(5));

        // Fila 5: Entrenar | Sensi
        LinearLayout r5 = new LinearLayout(this);
        r5.setOrientation(LinearLayout.HORIZONTAL);
        TextView btnEnt = botonPanel("🎯 Entrenar", false, new View.OnClickListener() {
            @Override
            public void onClick(View v) { iniciarEntreno(); }
        });
        r5.addView(btnEnt, peso(0, 0, 4));
        TextView btnSen = botonPanel("🎚️ Sensi 0–200%", false, new View.OnClickListener() {
            @Override
            public void onClick(View v) { mostrarSensi(null); }
        });
        r5.addView(btnSen, peso(0, 4, 0));
        caja.addView(r5, ancho(5));

        lblTam = texto("Tamaño de mira · " + hudTam(this) + "%", 10, 0xFFC9D1E6, true);
        caja.addView(lblTam, ancho(9));
        seekTam = new SeekBar(this);
        seekTam.setMax(100);
        seekTam.setProgress(Math.max(0, Math.min(100, hudTam(this) - 60)));
        tintSeek(seekTam);
        seekTam.setOnSeekBarChangeListener(new SeekBar.OnSeekBarChangeListener() {
            @Override
            public void onProgressChanged(SeekBar sb, int p, boolean fromUser) {
                if (!fromUser) return;
                guardarHudTam(PanelService.this, 60 + p);
                if (lblTam != null) lblTam.setText("Tamaño de mira · " + (60 + p) + "%");
                sincronizarHud();
            }
            @Override public void onStartTrackingTouch(SeekBar sb) { }
            @Override public void onStopTrackingTouch(SeekBar sb) { }
        });
        caja.addView(seekTam, ancho(0));

        lblOpac = texto("Opacidad de mira · " + hudOpac(this) + "%", 10, 0xFFC9D1E6, true);
        caja.addView(lblOpac, ancho(3));
        seekOpac = new SeekBar(this);
        seekOpac.setMax(70);
        seekOpac.setProgress(Math.max(0, Math.min(70, hudOpac(this) - 30)));
        tintSeek(seekOpac);
        seekOpac.setOnSeekBarChangeListener(new SeekBar.OnSeekBarChangeListener() {
            @Override
            public void onProgressChanged(SeekBar sb, int p, boolean fromUser) {
                if (!fromUser) return;
                guardarHudOpac(PanelService.this, 30 + p);
                if (lblOpac != null) lblOpac.setText("Opacidad de mira · " + (30 + p) + "%");
                sincronizarHud();
            }
            @Override public void onStartTrackingTouch(SeekBar sb) { }
            @Override public void onStopTrackingTouch(SeekBar sb) { }
        });
        caja.addView(seekOpac, ancho(0));

        lblFiltro = texto("Filtro cálido · " + filtroNivel() + "%", 10, 0xFFC9D1E6, true);
        caja.addView(lblFiltro, ancho(3));
        seekFiltro = new SeekBar(this);
        seekFiltro.setMax(45);
        seekFiltro.setProgress(filtroNivel());
        tintSeek(seekFiltro);
        seekFiltro.setOnSeekBarChangeListener(new SeekBar.OnSeekBarChangeListener() {
            @Override
            public void onProgressChanged(SeekBar sb, int p, boolean fromUser) {
                if (!fromUser) return;
                guardarFiltroNivel(p);
                if (lblFiltro != null) lblFiltro.setText("Filtro cálido · " + p + "%");
                aplicarColorFiltro();
            }
            @Override public void onStartTrackingTouch(SeekBar sb) { }
            @Override public void onStopTrackingTouch(SeekBar sb) { }
        });
        caja.addView(seekFiltro, ancho(0));
    }

    private void mostrarPanel() {
        if (panel != null || panelDer != null) quitarPanel();
        if (sesionInicio == 0) sesionInicio = System.currentTimeMillis();
        panelPrincipalAbierto = true;
        boolean dos = esDosPaneles();
        try {
            crearVentanaPanel(false, !dos);
            if (dos) crearVentanaPanel(true, true);
        } catch (Throwable t) {
            try { if (panel != null) wm.removeView(panel); } catch (Throwable ignored) { }
            try { if (panelDer != null) wm.removeView(panelDer); } catch (Throwable ignored) { }
            panel = null;
            panelDer = null;
            panelPrincipalAbierto = false;
            Toast.makeText(this, "No se pudo abrir el panel: " + t.getMessage(), Toast.LENGTH_SHORT).show();
            return;
        }
        if (panel == null) {
            panelPrincipalAbierto = false;
            return;
        }
        panelAbierto = true;
        panel.animate().translationX(0f).setDuration(200).setInterpolator(new DecelerateInterpolator()).start();
        if (panelDer != null) {
            panelDer.animate().translationX(0f).setDuration(200).setInterpolator(new DecelerateInterpolator()).start();
        }
        actualizarStats();
        try {
            final ScrollView sc = (ScrollView) panel;
            sc.post(new Runnable() {
                @Override
                public void run() {
                    try { sc.scrollTo(0, 0); } catch (Throwable ignored) { }
                }
            });
        } catch (Throwable ignored) { }
    }

    /** Crea o reutiliza la MISMA ventana flotante del panel y mete dentro el entrenamiento o
     *  la sensibilidad. La ventana nunca se vuelve pantalla completa ni abre la app: el juego
     *  sigue debajo y no se pausa. */
    private void mostrarVentanaContenido(View contenido) {
        if (wm == null) return;
        if (panel != null) {
            try { wm.removeView(panel); } catch (Throwable ignored) { }
            panel = null;
        }
        if (panelDer != null) {
            try { wm.removeView(panelDer); } catch (Throwable ignored) { }
            panelDer = null;
        }
        limpiarRefsPaneles();
        panelPrincipalAbierto = false;
        LinearLayout caja = new LinearLayout(this);
        caja.setOrientation(LinearLayout.VERTICAL);
        caja.setElevation(dp(12));
        caja.setBackground(fondo(0xF212235A, 0xF2060E2A, 0xCC2FD8FF, 22));
        panel = caja;
        panel.setPadding(dp(8), dp(8), dp(8), dp(8));
        panel.setTranslationX(0f);
        panel.addView(contenido, new LinearLayout.LayoutParams(
                LinearLayout.LayoutParams.MATCH_PARENT, LinearLayout.LayoutParams.MATCH_PARENT));
        int[] pant = pantalla();
        int ancho = Math.min(dp(360), Math.max(dp(220), pant[0] - dp(36)));
        int alto = Math.min(dp(540), Math.max(dp(340), pant[1] - dp(72)));
        lpPanel = new WindowManager.LayoutParams();
        lpPanel.width = ancho;
        lpPanel.height = alto;
        lpPanel.type = Build.VERSION.SDK_INT >= 26
                ? WindowManager.LayoutParams.TYPE_APPLICATION_OVERLAY
                : WindowManager.LayoutParams.TYPE_PHONE;
        lpPanel.flags = WindowManager.LayoutParams.FLAG_NOT_FOCUSABLE;
        lpPanel.format = PixelFormat.TRANSLUCENT;
        lpPanel.gravity = Gravity.TOP | (ladoDerecha ? Gravity.END : Gravity.START);
        lpPanel.x = 0;
        lpPanel.y = Math.max(dp(28), (pant[1] - alto) / 2);
        try {
            wm.addView(panel, lpPanel);
        } catch (Throwable t) {
            panel = null;
            Toast.makeText(this, "No se pudo abrir la ventana flotante: " + t.getMessage(), Toast.LENGTH_LONG).show();
            return;
        }
        panelAbierto = true;
    }

    private void iniciarEntreno() {
        if (entreno != null) return;
        if (Build.VERSION.SDK_INT >= 23 && !Settings.canDrawOverlays(this)) {
            Toast.makeText(this, "Falta el permiso «Aparecer sobre otras apps» para entrenar en la ventana flotante", Toast.LENGTH_LONG).show();
            return;
        }
        entreno = new EntrenoOverlay(this, new EntrenoOverlay.Listener() {
            @Override
            public void alCerrarEntreno(final String resumen, final boolean guardada) {
                if (h == null) return;
                // Se difiere al siguiente ciclo para no quitar la vista en medio de su propio toque.
                h.post(new Runnable() {
                    @Override
                    public void run() {
                        entreno = null;
                        if (!vivo) return;
                        if (guardada) {
                            try {
                                Toast.makeText(PanelService.this, "✅ Perfil guardado · " + resumen, Toast.LENGTH_LONG).show();
                            } catch (Throwable ignored) { }
                            mostrarSensi(null);
                        } else {
                            mostrarPanel();
                        }
                    }
                });
            }
        });
        try {
            View v = entreno.crearVista();
            mostrarVentanaContenido(v);
        } catch (Throwable t) {
            entreno = null;
            Toast.makeText(this, "No se pudo iniciar el entrenamiento en la ventana: " + t.getMessage(), Toast.LENGTH_LONG).show();
            mostrarPanel();
        }
    }

    /** Muestra la sensibilidad perfecta (0-200%, sin Franco ni Mira libre/camara) en la
     *  ventana flotante, sin abrir la app ni salir del juego. */
    private void mostrarSensi(String juegoInicial) {
        if (wm == null) return;
        String juego = juegoInicial != null ? juegoInicial : juegoSensi;
        if (juego == null) {
            try {
                JSONObject cfg = new JSONObject(getSharedPreferences("macra_pro", MODE_PRIVATE).getString("cfg", "{}"));
                juego = cfg.optString("juego", "freefire");
            } catch (Throwable t) {
                juego = "freefire";
            }
        }
        boolean valido = false;
        for (String k : SensiCalc.ORDEN) {
            if (k.equals(juego)) { valido = true; break; }
        }
        if (!valido) juego = "freefire";
        juegoSensi = juego;
        SensiVista sv = new SensiVista(this, juego, new SensiVista.Listener() {
            @Override
            public void alElegirJuego(String clave) {
                juegoSensi = clave;
                guardarJuegoCfg(clave);
            }

            @Override
            public void alVolver() {
                mostrarPanel();
            }

            @Override
            public void alOcultar() {
                quitarPanel();
            }
        });
        try {
            if (entreno != null) {
                entreno.cerrarSilencioso();
                entreno = null;
            }
            mostrarVentanaContenido(sv);
        } catch (Throwable t) {
            Toast.makeText(this, "No se pudo mostrar la sensibilidad en la ventana: " + t.getMessage(), Toast.LENGTH_LONG).show();
            mostrarPanel();
        }
    }

    /** Guarda el juego elegido en la misma config que usa la pestana Pro (macra_pro.cfg). */
    private void guardarJuegoCfg(String clave) {
        try {
            SharedPreferences sp = getSharedPreferences("macra_pro", MODE_PRIVATE);
            JSONObject c;
            try { c = new JSONObject(sp.getString("cfg", "{}")); } catch (Throwable t) { c = new JSONObject(); }
            c.put("juego", clave);
            sp.edit().putString("cfg", c.toString()).apply();
        } catch (Throwable ignored) { }
    }

    private void lanzarBoost() {
        if (btnBoost == null) return;
        btnBoost.setEnabled(false);
        btnBoost.setText("⏳ …");
        new Thread(new Runnable() {
            @Override
            public void run() {
                final JSONObject r = BoostUtil.boost(getApplicationContext());
                if (h == null) return;
                h.post(new Runnable() {
                    @Override
                    public void run() {
                        boolean ok = !r.has("error");
                        String msg;
                        if (ok) {
                            msg = "✅ " + r.optInt("liberadoMb", 0) + " MB libres · RAM "
                                    + r.optInt("ramAntesPct", 0) + "% → " + r.optInt("ramDespuesPct", 0) + "%"
                                    + " · " + r.optInt("appsCerradas", 0) + " apps en 2º plano"
                                    + " · RAM Plus " + r.optInt("swapAntesMb", 0) + "→" + r.optInt("swapDespuesMb", 0) + " MB"
                                    + (r.optBoolean("juegoOptimizado", false)
                                        ? " · JUEGO: " + (r.optBoolean("hzForzado", false) ? Math.round(r.optDouble("hzMax", 0)) + " Hz fijos" : "optimizado")
                                          + (r.optBoolean("enhanced", false) ? ", CPU al máximo" : "")
                                          + (r.optBoolean("blurOff", false) ? ", sin desenfoques" : "")
                                          + " (se mantiene activo; quítalo en la app)"
                                        : "")
                                    + (r.optBoolean("animacionesOk", false) ? " · animaciones en 0" : "");
                        } else {
                            msg = "No se pudo: " + r.optString("error");
                        }
                        if (txtRes != null) {
                            txtRes.setVisibility(View.VISIBLE);
                            txtRes.setText(msg);
                        }
                        try { Toast.makeText(PanelService.this, msg, Toast.LENGTH_SHORT).show(); } catch (Throwable ignored) { }
                        if (btnBoost != null) {
                            btnBoost.setEnabled(true);
                            btnBoost.setText("⚡ Boost");
                        }
                        actualizarStats();
                    }
                });
            }
        }, "macra-panel-boost").start();
    }

    private void abrirPro() {
        try {
            Intent i = new Intent(this, MainActivity.class);
            i.setFlags(Intent.FLAG_ACTIVITY_NEW_TASK | Intent.FLAG_ACTIVITY_SINGLE_TOP | Intent.FLAG_ACTIVITY_CLEAR_TOP);
            i.putExtra("abrir_tab", "pro");
            startActivity(i);
            quitarPanel();
        } catch (Throwable ignored) { }
    }

    private void actualizarStats() {
        if (txtStats == null && statSesion == null && gaugeTemp == null && btnAhorro == null
                && btnFoco == null && chipLive == null) return;
        String s = "";
        String batPctTxt = "—";
        String hzTxt = "— Hz";
        float temp = -1f;
        try {
            JSONObject e = BoostUtil.estado(this);
            int ramPct = e.optInt("ramPct", 0);
            int libreMb = e.optInt("ramLibreMb", 0);
            int totalMb = e.optInt("ramTotalMb", 0);
            JSONObject bat = e.optJSONObject("bateria");
            String b = "—";
            if (bat != null) {
                int p = bat.optInt("pct", -1);
                double tt = bat.optDouble("tempC", -1);
                if (tt > 0) temp = (float) tt;
                if (p >= 0) {
                    batPctTxt = p + "%";
                    if (bat.optBoolean("cargando", false)) batPctTxt += " ⚡";
                }
                b = (p >= 0 ? p + "%" : "—") + (bat.optBoolean("cargando", false) ? " ⚡" : "");
                if (tt > 0) b += " · " + String.format(java.util.Locale.US, "%.1f", tt) + " °C";
            }
            if (temp > 0) {
                histTemp.add(temp);
                while (histTemp.size() > 40) histTemp.remove(0);
            }
            JSONObject alm = e.optJSONObject("almacenamiento");
            String al = alm != null ? ("Almacenamiento " + alm.optInt("pct", 0) + "% · " + alm.optDouble("libreGb", 0) + " GB libres") : "";
            long swap = e.optLong("swapUsadoMb", 0);
            double hz = e.optDouble("refrescoHz", 0);
            hzActual = (float) hz;
            hzTxt = hz > 0 ? (Math.round(hz) == hz ? String.valueOf(Math.round(hz)) : String.valueOf(hz)) + " Hz" : "— Hz";
            boolean ahorro = e.optBoolean("ahorroBateria", false);
            ahorroActivo = ahorro;
            s = "RAM " + ramPct + "% · " + libreMb + " de " + totalMb + " MB libres"
                    + (swap > 0 ? " · RAM Plus " + swap + " MB" : "") + "\n"
                    + "Pantalla " + hzTxt + " · Batería " + b + "\n"
                    + (ahorro ? "Ahorro de batería ACTIVADO (baja rendimiento)" : "Ahorro de batería desactivado")
                    + (al.isEmpty() ? "" : "\n" + al);
            try {
                JSONObject f = BoostUtil.focoEstado(this);
                focoActivo = f.optBoolean("activo", false);
            } catch (Throwable ignored) { }
        } catch (Throwable t) {
            s = "No se pudo leer RAM/batería";
        }
        if (txtStats != null) txtStats.setText(s);
        if (gaugeTemp != null) gaugeTemp.setTemp(temp);
        if (sparkTemp != null) sparkTemp.invalidate();
        if (statSesion != null || txtReloj != null) {
            long seg = sesionInicio > 0 ? Math.max(0, (System.currentTimeMillis() - sesionInicio) / 1000) : 0;
            String rr = String.format(java.util.Locale.US, "%02d:%02d", seg / 60, seg % 60);
            if (statSesion != null) statSesion.setText(rr);
            if (txtReloj != null) txtReloj.setText(rr);
        }
        if (statBat != null) statBat.setText(batPctTxt);
        if (statHz != null) statHz.setText(hzTxt);
        if (txtCabJuego != null) {
            String nj = juegoSelNombre();
            txtCabJuego.setText(nj.length() > 0 ? (nj + " · MACRA") : "Tu sesión en vivo · MACRA");
        }
        if (chipLive != null) chipLive.setText(GrabadorService.estaActivo() ? "● REC" : "● LIVE");
        actualizarBotonesPanel();
    }

    private void actualizarBotonesPanel() {
        if (btnHud != null) {
            btnHud.setText(hudActivo ? "🎯 Mira: ON" : "🎯 Mira: OFF");
            estiloToggle(btnHud, hudActivo);
        }
        if (btnFoco != null) {
            btnFoco.setText(focoActivo ? "🌙 Foco: ON" : "🌙 Foco: OFF");
            estiloToggle(btnFoco, focoActivo);
        }
        if (btnAhorro != null) {
            if (confirmAhorro) btnAhorro.setText(ahorroActivo ? "⚠️ ¿Quitar ahorro?" : "⚠️ ¿Activar ahorro?");
            else btnAhorro.setText(ahorroActivo ? "🔋 Ahorro: ON" : "🔋 Ahorro: OFF");
            estiloToggle(btnAhorro, ahorroActivo || confirmAhorro);
        }
        if (btnFiltro != null) {
            btnFiltro.setText(filtroActivo ? "🔳 Filtro: ON" : "🔳 Filtro: OFF");
            estiloToggle(btnFiltro, filtroActivo);
        }
        boolean rec = GrabadorService.estaActivo();
        if (btnGrabar != null) {
            btnGrabar.setText(rec ? "⏹ Parar REC" : "⏺ Grabar");
            estiloToggle(btnGrabar, rec);
        }
        if (txtChipActivas != null) {
            int n = (hudActivo ? 1 : 0) + (focoActivo ? 1 : 0) + (ahorroActivo ? 1 : 0)
                    + (filtroActivo ? 1 : 0) + (rec ? 1 : 0);
            txtChipActivas.setText(n + (n == 1 ? " ACTIVA" : " ACTIVAS"));
        }
    }

    private void iniciarTick() {
        if (tick == null) {
            tick = new Runnable() {
                @Override
                public void run() {
                    if (!vivo) return;
                    actualizarStats();
                    sincronizarHud();
                    if (h != null) h.postDelayed(this, 1000);
                }
            };
        }
        if (h != null) {
            h.removeCallbacks(tick);
            h.postDelayed(tick, 1000);
        }
    }

    // ------------------------------------------------------------------ notificacion

    private Notification construirNotificacion() {
        NotificationManager nm = (NotificationManager) getSystemService(NOTIFICATION_SERVICE);
        if (Build.VERSION.SDK_INT >= 26 && nm != null) {
            try {
                NotificationChannel ch = new NotificationChannel(CANAL, "MACRA Panel de juego",
                        NotificationManager.IMPORTANCE_LOW);
                ch.setDescription("Pestaña lateral flotante para boostear y ver el estado del cel sobre tus juegos.");
                ch.setShowBadge(false);
                nm.createNotificationChannel(ch);
            } catch (Throwable ignored) { }
        }
        Intent abrir = new Intent(this, MainActivity.class);
        abrir.setFlags(Intent.FLAG_ACTIVITY_SINGLE_TOP | Intent.FLAG_ACTIVITY_CLEAR_TOP);
        PendingIntent piAbrir = PendingIntent.getActivity(this, 3, abrir,
                PendingIntent.FLAG_UPDATE_CURRENT | PendingIntent.FLAG_IMMUTABLE);
        Intent parar = new Intent(this, PanelService.class);
        parar.setAction(ACCION_PARAR);
        PendingIntent piParar = PendingIntent.getService(this, 4, parar,
                PendingIntent.FLAG_UPDATE_CURRENT | PendingIntent.FLAG_IMMUTABLE);
        Notification.Builder b;
        if (Build.VERSION.SDK_INT >= 26) {
            b = new Notification.Builder(this, CANAL);
        } else {
            b = new Notification.Builder(this);
        }
        b.setContentTitle("MACRA Panel de juego activo")
                .setContentText("Toca la barrita blanca del borde izquierdo de la pantalla para boostear o abrir el entrenamiento Pro")
                .setSmallIcon(android.R.drawable.stat_notify_sync)
                .setOngoing(true)
                .setOnlyAlertOnce(true)
                .setContentIntent(piAbrir)
                .addAction(new Notification.Action.Builder(
                        android.R.drawable.ic_menu_close_clear_cancel, "Apagar panel", piParar).build());
        return b.build();
    }
}
