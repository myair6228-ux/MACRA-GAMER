package com.macra.mobile;

import android.app.Notification;
import android.app.NotificationChannel;
import android.app.NotificationManager;
import android.app.PendingIntent;
import android.app.Service;
import android.content.Context;
import android.content.Intent;
import android.content.pm.ServiceInfo;
import android.os.Build;
import android.os.Handler;
import android.os.IBinder;
import android.os.Looper;

/**
 * MACRA Boost de juego activo (v2.4.3): "que no se desoptimice".
 *
 * Servicio en primer plano que mantiene aplicado el boost de JUEGO mientras juegas. Cada 8 s
 * revisa si Android/Samsung deshizo algo (procesador mejorado, sin desenfoques, ahorro de bateria
 * apagado, animaciones en 0 y, solo si la app pudo fijarlo de verdad, el refresco maximo) y lo
 * vuelve a aplicar. No se cierra solo: sigue hasta que el usuario toca "Quitar boost" en la
 * notificacion o "Quitar boost de juego" en la app (entonces restaura todo como estaba).
 * Si Android lo mata, START_STICKY lo vuelve a crear.
 */
public class BoostJuegoService extends Service {

    public static final String CANAL = "macra_boost_juego";
    public static final int NOTIF_ID = 7703;
    public static final String ACCION_PARAR = "com.macra.mobile.PARAR_BOOST_JUEGO";
    public static final long INTERVALO_MS = 8000L;

    private Handler handler;
    private Runnable ciclo;
    private volatile boolean vivo = false;
    private String ultimoTexto = "";

    /** Arranca (o vuelve a avisar) al servicio del boost de juego. */
    public static void iniciar(Context c) {
        try {
            Context app = c.getApplicationContext();
            Intent i = new Intent(app, BoostJuegoService.class);
            if (Build.VERSION.SDK_INT >= 26) app.startForegroundService(i);
            else app.startService(i);
        } catch (Throwable ignored) { }
    }

    /** Detiene el servicio sin restaurar (el llamador ya restauro con BoostUtil.restaurarBoostJuego). */
    public static void detener(Context c) {
        try {
            Context app = c.getApplicationContext();
            app.stopService(new Intent(app, BoostJuegoService.class));
        } catch (Throwable ignored) { }
    }

    public static boolean estaActivo(Context c) {
        return BoostUtil.boostJuegoActivo(c);
    }

    @Override
    public void onCreate() {
        super.onCreate();
        handler = new Handler(Looper.getMainLooper());
    }

    @Override
    public IBinder onBind(Intent intent) {
        return null;
    }

    @Override
    public int onStartCommand(Intent intent, int flags, int startId) {
        String accion = intent != null ? intent.getAction() : null;
        if (ACCION_PARAR.equals(accion)) {
            pararYRestaurar();
            return START_NOT_STICKY;
        }
        if (!BoostUtil.boostJuegoActivo(this)) {
            // Arranque espurio (p. ej. tras reiniciar el cel sin boost activo): no molestar.
            pararSilencioso();
            return START_NOT_STICKY;
        }
        try {
            Notification n = construirNotificacion("Manteniendo tu juego optimizado");
            if (Build.VERSION.SDK_INT >= 34) {
                startForeground(NOTIF_ID, n, ServiceInfo.FOREGROUND_SERVICE_TYPE_SPECIAL_USE);
            } else {
                startForeground(NOTIF_ID, n);
            }
        } catch (Throwable t) {
            try {
                startForeground(NOTIF_ID, construirNotificacion("Manteniendo tu juego optimizado"));
            } catch (Throwable t2) {
                pararSilencioso();
                return START_NOT_STICKY;
            }
        }
        vivo = true;
        if (ciclo == null) {
            ciclo = new Runnable() {
                @Override
                public void run() {
                    if (!vivo) return;
                    try { ejecutarCiclo(); } catch (Throwable ignored) { }
                    if (vivo && handler != null && ciclo != null) {
                        handler.postDelayed(ciclo, INTERVALO_MS);
                    }
                }
            };
        }
        if (handler != null) {
            handler.removeCallbacks(ciclo);
            handler.postDelayed(ciclo, INTERVALO_MS);
        }
        return START_STICKY;
    }

    private void ejecutarCiclo() {
        if (!BoostUtil.boostJuegoActivo(this)) {
            pararSilencioso();
            return;
        }
        boolean reaplicado = BoostUtil.revisarYReaplicarBoostJuego(this);
        try {
            NotificationManager nm = (NotificationManager) getSystemService(NOTIFICATION_SERVICE);
            // v2.4.4: el texto se arma con lo que de verdad esta aplicado (sin prometer Hz fijos
            // que Android no deje fijar) y solo se re-notifica si cambio algo.
            String txt = reaplicado
                    ? "Android había revertido ajustes: ya los volví a aplicar"
                    : "Activo: " + BoostUtil.resumenBoostJuego(this);
            if (!txt.equals(ultimoTexto)) {
                ultimoTexto = txt;
                nm.notify(NOTIF_ID, construirNotificacion(txt));
            }
        } catch (Throwable ignored) { }
        try { MacraWidget.actualizar(this); } catch (Throwable ignored) { }
    }

    private void pararYRestaurar() {
        vivo = false;
        try { BoostUtil.restaurarBoostJuego(this); } catch (Throwable ignored) { }
        pararSilencioso();
    }

    private void pararSilencioso() {
        vivo = false;
        try { if (handler != null && ciclo != null) handler.removeCallbacks(ciclo); } catch (Throwable ignored) { }
        try { stopForeground(true); } catch (Throwable ignored) { }
        stopSelf();
    }

    @Override
    public void onDestroy() {
        vivo = false;
        try {
            if (handler != null && ciclo != null) handler.removeCallbacks(ciclo);
            handler = null;
        } catch (Throwable ignored) { }
        super.onDestroy();
    }

    private Notification construirNotificacion(String texto) {
        NotificationManager nm = (NotificationManager) getSystemService(NOTIFICATION_SERVICE);
        if (Build.VERSION.SDK_INT >= 26 && nm != null) {
            try {
                NotificationChannel ch = new NotificationChannel(CANAL, "MACRA Boost de juego activo",
                        NotificationManager.IMPORTANCE_LOW);
                ch.setDescription("Mantiene aplicado lo que el cel permite: procesador al máximo (Samsung), sin desenfoques, ahorro apagado y animaciones en 0. Refresco máximo solo si el sistema deja fijarlo (por ADB).");
                ch.setShowBadge(false);
                nm.createNotificationChannel(ch);
            } catch (Throwable ignored) { }
        }
        Intent abrir = new Intent(this, MainActivity.class);
        abrir.setFlags(Intent.FLAG_ACTIVITY_SINGLE_TOP | Intent.FLAG_ACTIVITY_CLEAR_TOP);
        PendingIntent piAbrir = PendingIntent.getActivity(this, 5, abrir,
                PendingIntent.FLAG_UPDATE_CURRENT | PendingIntent.FLAG_IMMUTABLE);
        Intent parar = new Intent(this, BoostJuegoService.class);
        parar.setAction(ACCION_PARAR);
        PendingIntent piParar = PendingIntent.getService(this, 6, parar,
                PendingIntent.FLAG_UPDATE_CURRENT | PendingIntent.FLAG_IMMUTABLE);
        Notification.Builder b;
        if (Build.VERSION.SDK_INT >= 26) {
            b = new Notification.Builder(this, CANAL);
        } else {
            b = new Notification.Builder(this);
        }
        b.setContentTitle("MACRA Boost de juego activo")
                .setContentText(texto)
                .setSmallIcon(android.R.drawable.stat_notify_sync)
                .setOngoing(true)
                .setOnlyAlertOnce(true)
                .setContentIntent(piAbrir)
                .addAction(new Notification.Action.Builder(
                        android.R.drawable.ic_menu_close_clear_cancel, "Quitar boost", piParar).build());
        return b.build();
    }
}
