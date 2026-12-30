package com.macra.mobile;

import android.app.PendingIntent;
import android.appwidget.AppWidgetManager;
import android.appwidget.AppWidgetProvider;
import android.content.ComponentName;
import android.content.Context;
import android.content.Intent;
import android.widget.RemoteViews;

import org.json.JSONObject;

import java.util.Locale;

/**
 * Widget de pantalla de inicio (v2.4.4): stats reales de MACRA Gamer (RAM, bateria, temperatura y
 * si el Boost de juego esta activo). Tocarlo abre la app. Se actualiza al abrir la app, al
 * agregarlo y en cada ciclo del Boost de juego (cada 8 s mientras este activo).
 */
public class MacraWidget extends AppWidgetProvider {

    @Override
    public void onUpdate(Context context, AppWidgetManager appWidgetManager, int[] appWidgetIds) {
        try { actualizar(context); } catch (Throwable ignored) { }
    }

    @Override
    public void onEnabled(Context context) {
        try { actualizar(context); } catch (Throwable ignored) { }
    }

    /** Vuelve a pintar todos los widgets de MACRA con los datos del momento (si hay alguno). */
    public static void actualizar(Context c) {
        try {
            Context ctx = c.getApplicationContext();
            AppWidgetManager aw = AppWidgetManager.getInstance(ctx);
            if (aw == null) return;
            int[] ids = aw.getAppWidgetIds(new ComponentName(ctx, MacraWidget.class));
            if (ids == null || ids.length == 0) return;
            JSONObject e = BoostUtil.estado(ctx);
            JSONObject j = BoostUtil.estadoBoostJuego(ctx);
            JSONObject bat = e.optJSONObject("bateria");
            int ram = e.optInt("ramPct", 0);
            int libre = e.optInt("ramLibreMb", 0);
            int batPct = bat != null ? bat.optInt("pct", -1) : -1;
            double temp = bat != null ? bat.optDouble("tempC", -1) : -1;
            boolean boost = j.optBoolean("activo", false);
            String juego = j.optString("juego", "");
            String boostTxt = boost
                    ? ("⚡ Boost de juego ACTIVO" + (juego.length() > 0 ? " · " + juego : ""))
                    : "Boost de juego apagado";
            String batTxt = (batPct >= 0 ? batPct + "%" : "—")
                    + (temp > 0 ? " · " + String.format(Locale.US, "%.1f", temp) + " °C" : "");
            PendingIntent pi = null;
            try {
                Intent abrir = new Intent(ctx, MainActivity.class);
                abrir.setFlags(Intent.FLAG_ACTIVITY_NEW_TASK | Intent.FLAG_ACTIVITY_SINGLE_TOP);
                pi = PendingIntent.getActivity(ctx, 41, abrir,
                        PendingIntent.FLAG_UPDATE_CURRENT | PendingIntent.FLAG_IMMUTABLE);
            } catch (Throwable ignored) { }
            for (int id : ids) {
                try {
                    RemoteViews rv = new RemoteViews(ctx.getPackageName(), R.layout.widget_macra);
                    rv.setTextViewText(R.id.wRam, "RAM " + ram + "% · " + libre + " MB libres");
                    rv.setTextViewText(R.id.wBat, "Batería " + batTxt);
                    rv.setTextViewText(R.id.wBoost, boostTxt);
                    rv.setTextColor(R.id.wBoost, boost ? 0xFF39FF88 : 0xFFB8C7E0);
                    if (pi != null) rv.setOnClickPendingIntent(R.id.wRaiz, pi);
                    aw.updateAppWidget(id, rv);
                } catch (Throwable ignored) { }
            }
        } catch (Throwable ignored) { }
    }
}
