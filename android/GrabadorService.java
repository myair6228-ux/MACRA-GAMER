package com.macra.mobile;

import android.app.Activity;
import android.app.Notification;
import android.app.NotificationChannel;
import android.app.NotificationManager;
import android.app.PendingIntent;
import android.app.Service;
import android.content.ContentValues;
import android.content.Context;
import android.content.Intent;
import android.content.pm.ServiceInfo;
import android.hardware.display.DisplayManager;
import android.hardware.display.VirtualDisplay;
import android.media.MediaRecorder;
import android.media.projection.MediaProjection;
import android.media.projection.MediaProjectionManager;
import android.net.Uri;
import android.os.Build;
import android.os.Environment;
import android.os.Handler;
import android.os.IBinder;
import android.os.Looper;
import android.os.ParcelFileDescriptor;
import android.provider.MediaStore;
import android.util.DisplayMetrics;
import android.view.WindowManager;
import android.widget.Toast;

import java.io.File;
import java.text.SimpleDateFormat;
import java.util.Date;
import java.util.Locale;

/**
 * MACRA Grabador: graba la pantalla del cel (video H.264, sin audio) usando MediaProjection,
 * la API oficial de Android. El usuario da permiso con el diálogo del sistema cada vez.
 * Sirve para grabar tus partidas con un toque desde COMMANDS -> Grabar (en el panel flotante).
 * No usa root, ni accesibilidad, ni graba en secreto: Android siempre avisa con su ícono.
 */
public class GrabadorService extends Service {

    public static final String ACCION_START = "com.macra.mobile.GRABAR_START";
    public static final String ACCION_STOP = "com.macra.mobile.GRABAR_STOP";
    public static final String EXTRA_RESULT = "resultCode";
    public static final String EXTRA_DATA = "data";
    public static final String CANAL = "macra_grabador";
    public static final int NOTIF_ID = 7703;

    private static volatile boolean activo = false;
    private static volatile String archivoActual = "";

    private MediaRecorder rec;
    private MediaProjection proj;
    private VirtualDisplay vd;
    private ParcelFileDescriptor pfd;
    private Uri uriSalida;
    private boolean deteniendo = false;

    public static boolean estaActivo() {
        return activo;
    }

    public static String archivoActual() {
        return archivoActual == null ? "" : archivoActual;
    }

    @Override
    public void onCreate() {
        super.onCreate();
        crearCanal();
    }

    @Override
    public IBinder onBind(Intent intent) {
        return null;
    }

    private void crearCanal() {
        try {
            if (Build.VERSION.SDK_INT >= 26) {
                NotificationManager nm = (NotificationManager) getSystemService(NOTIFICATION_SERVICE);
                if (nm != null) {
                    NotificationChannel ch = new NotificationChannel(CANAL, "MACRA Grabador de pantalla",
                            NotificationManager.IMPORTANCE_LOW);
                    ch.setDescription("Muestra cuando MACRA está grabando la pantalla (video)");
                    ch.setShowBadge(false);
                    nm.createNotificationChannel(ch);
                }
            }
        } catch (Throwable ignored) { }
    }

    private Notification construirNotificacion() {
        Intent abrir = new Intent(this, MainActivity.class);
        abrir.setFlags(Intent.FLAG_ACTIVITY_SINGLE_TOP | Intent.FLAG_ACTIVITY_CLEAR_TOP);
        PendingIntent piAbrir = PendingIntent.getActivity(this, 5, abrir,
                PendingIntent.FLAG_UPDATE_CURRENT | PendingIntent.FLAG_IMMUTABLE);
        Intent parar = new Intent(this, GrabadorService.class);
        parar.setAction(ACCION_STOP);
        PendingIntent piParar = PendingIntent.getService(this, 6, parar,
                PendingIntent.FLAG_UPDATE_CURRENT | PendingIntent.FLAG_IMMUTABLE);
        Notification.Builder b;
        if (Build.VERSION.SDK_INT >= 26) b = new Notification.Builder(this, CANAL);
        else b = new Notification.Builder(this);
        b.setContentTitle("⏺ MACRA Grabando pantalla")
                .setContentText("Toca «Detener» aquí o en el panel flotante para guardar el video")
                .setSmallIcon(android.R.drawable.ic_media_play)
                .setOngoing(true)
                .setContentIntent(piAbrir)
                .addAction(new Notification.Action.Builder(
                        android.R.drawable.ic_media_pause, "Detener", piParar).build());
        if (Build.VERSION.SDK_INT >= 26) b.setChannelId(CANAL);
        return b.build();
    }

    @Override
    public int onStartCommand(Intent intent, int flags, int startId) {
        String acc = intent != null ? intent.getAction() : null;
        if (ACCION_STOP.equals(acc)) {
            detenerYParar(true);
            return START_NOT_STICKY;
        }
        if (!ACCION_START.equals(acc)) {
            stopSelf();
            return START_NOT_STICKY;
        }
        if (activo) return START_NOT_STICKY;
        int rc = intent.getIntExtra(EXTRA_RESULT, Activity.RESULT_CANCELED);
        Intent data;
        try {
            data = intent.getParcelableExtra(EXTRA_DATA);
        } catch (Throwable t) {
            data = null;
        }
        if (rc != Activity.RESULT_OK || data == null) {
            Toast.makeText(this, "Grabación cancelada: falta el permiso de captura", Toast.LENGTH_SHORT).show();
            stopSelf();
            return START_NOT_STICKY;
        }
        Notification n = construirNotificacion();
        try {
            if (Build.VERSION.SDK_INT >= 34) {
                startForeground(NOTIF_ID, n, ServiceInfo.FOREGROUND_SERVICE_TYPE_MEDIA_PROJECTION);
            } else {
                startForeground(NOTIF_ID, n);
            }
        } catch (Throwable t) {
            Toast.makeText(this, "No se pudo iniciar la grabación: " + t.getMessage(), Toast.LENGTH_LONG).show();
            stopSelf();
            return START_NOT_STICKY;
        }
        try {
            iniciarGrabacion(rc, data);
        } catch (Throwable t) {
            Toast.makeText(this, "No se pudo grabar: " + t.getMessage(), Toast.LENGTH_LONG).show();
            detenerYParar(false);
        }
        return START_NOT_STICKY;
    }

    @SuppressWarnings("deprecation")
    private void iniciarGrabacion(int rc, Intent data) throws Exception {
        MediaProjectionManager mpm = (MediaProjectionManager) getSystemService(Context.MEDIA_PROJECTION_SERVICE);
        if (mpm == null) throw new Exception("MediaProjection no disponible");
        proj = mpm.getMediaProjection(rc, data);
        if (proj == null) throw new Exception("Sin permiso de captura");

        int w, h;
        WindowManager wm = (WindowManager) getSystemService(Context.WINDOW_SERVICE);
        if (Build.VERSION.SDK_INT >= 30) {
            android.graphics.Rect b = wm.getMaximumWindowMetrics().getBounds();
            w = b.width();
            h = b.height();
        } else {
            DisplayMetrics dm = new DisplayMetrics();
            wm.getDefaultDisplay().getRealMetrics(dm);
            w = dm.widthPixels;
            h = dm.heightPixels;
        }
        w += (w & 1);
        h += (h & 1);
        int dpi = getResources().getDisplayMetrics().densityDpi;

        String ts = new SimpleDateFormat("yyyyMMdd_HHmmss", Locale.US).format(new Date());
        String nombre = "Grabacion_" + ts + ".mp4";
        String rutaVisible;
        File archivo = null;
        if (Build.VERSION.SDK_INT >= 29) {
            ContentValues cv = new ContentValues();
            cv.put(MediaStore.Video.Media.DISPLAY_NAME, nombre);
            cv.put(MediaStore.Video.Media.MIME_TYPE, "video/mp4");
            cv.put(MediaStore.Video.Media.RELATIVE_PATH, Environment.DIRECTORY_MOVIES + "/MACRA");
            cv.put(MediaStore.Video.Media.IS_PENDING, 1);
            uriSalida = getContentResolver().insert(MediaStore.Video.Media.EXTERNAL_CONTENT_URI, cv);
            if (uriSalida == null) throw new Exception("No se pudo crear el archivo de video");
            pfd = getContentResolver().openFileDescriptor(uriSalida, "w");
            if (pfd == null) throw new Exception("No se pudo abrir el video");
            rutaVisible = Environment.DIRECTORY_MOVIES + "/MACRA/" + nombre;
        } else {
            File dir = new File(getExternalFilesDir(Environment.DIRECTORY_MOVIES), "MACRA");
            if (!dir.exists()) dir.mkdirs();
            archivo = new File(dir, nombre);
            uriSalida = null;
            rutaVisible = archivo.getAbsolutePath();
        }
        archivoActual = rutaVisible;

        if (Build.VERSION.SDK_INT >= 31) rec = new MediaRecorder(this);
        else rec = new MediaRecorder();
        rec.setVideoSource(MediaRecorder.VideoSource.SURFACE);
        rec.setOutputFormat(MediaRecorder.OutputFormat.MPEG_4);
        rec.setVideoEncoder(MediaRecorder.VideoEncoder.H264);
        rec.setVideoSize(w, h);
        rec.setVideoFrameRate(30);
        rec.setVideoEncodingBitRate(8000000);
        if (Build.VERSION.SDK_INT >= 29) rec.setOutputFile(pfd.getFileDescriptor());
        else rec.setOutputFile(archivo.getAbsolutePath());
        rec.prepare();

        proj.registerCallback(new MediaProjection.Callback() {
            @Override
            public void onStop() {
                detenerYParar(false);
            }
        }, new Handler(Looper.getMainLooper()));

        android.view.Surface sup = rec.getSurface();
        vd = proj.createVirtualDisplay("MACRA_Grab", w, h, dpi,
                DisplayManager.VIRTUAL_DISPLAY_FLAG_AUTO_MIRROR, sup, null, null);
        rec.start();
        activo = true;
    }

    private void detenerYParar(boolean avisar) {
        if (deteniendo) return;
        deteniendo = true;
        boolean estaba = activo;
        activo = false;
        String ruta = archivoActual;
        try {
            if (rec != null) {
                boolean okStop = false;
                try { rec.stop(); okStop = true; } catch (Throwable ignored) { }
                try { rec.reset(); } catch (Throwable ignored) { }
                try { rec.release(); } catch (Throwable ignored) { }
                rec = null;
                if (!okStop) {
                    // Un clip demasiado corto puede fallar al cerrar: se borra para no dejar un archivo roto.
                    try {
                        if (uriSalida != null) getContentResolver().delete(uriSalida, null, null);
                        else if (ruta != null && ruta.length() > 0) new File(ruta).delete();
                    } catch (Throwable ignored) { }
                    if (estaba) {
                        try { Toast.makeText(this, "Clip demasiado corto: no se guardó", Toast.LENGTH_SHORT).show(); } catch (Throwable ignored) { }
                    }
                    estaba = false;
                }
            }
        } catch (Throwable ignored) { }
        try { if (pfd != null) pfd.close(); } catch (Throwable ignored) { }
        pfd = null;
        if (uriSalida != null) {
            try {
                ContentValues cv = new ContentValues();
                cv.put(MediaStore.Video.Media.IS_PENDING, 0);
                getContentResolver().update(uriSalida, cv, null, null);
            } catch (Throwable ignored) { }
            uriSalida = null;
        }
        try { if (vd != null) vd.release(); } catch (Throwable ignored) { }
        vd = null;
        try { if (proj != null) proj.stop(); } catch (Throwable ignored) { }
        proj = null;
        try { stopForeground(true); } catch (Throwable ignored) { }
        if (avisar && estaba) {
            try {
                Toast.makeText(this, "Grabación guardada: " + ruta, Toast.LENGTH_LONG).show();
            } catch (Throwable ignored) { }
        }
        stopSelf();
    }

    @Override
    public void onDestroy() {
        if (!deteniendo) detenerYParar(false);
        super.onDestroy();
    }
}
