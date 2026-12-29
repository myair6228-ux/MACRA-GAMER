package com.macra.mobile;

import android.content.BroadcastReceiver;
import android.content.Context;
import android.content.Intent;
import android.os.Build;
import android.provider.Settings;

/**
 * Al reiniciar el telefono volvemos a levantar lo que el usuario dejo activo:
 *  - el "Vigilante" (booster en segundo plano),
 *  - el boost de JUEGO activo (v2.4.3, para que no se desoptimice), y
 *  - el panel flotante de juego (si estaba activo y tiene permiso de "Aparecer sobre otras apps").
 */
public class BootReceiver extends BroadcastReceiver {
    @Override
    public void onReceive(Context context, Intent intent) {
        try {
            if (intent == null || !Intent.ACTION_BOOT_COMPLETED.equals(intent.getAction())) return;
            if (BoostService.estaActivo(context)) {
                Intent i = new Intent(context, BoostService.class);
                if (Build.VERSION.SDK_INT >= 26) context.startForegroundService(i); else context.startService(i);
            }
        } catch (Throwable ignored) { }
        try {
            if (BoostUtil.boostJuegoActivo(context)) BoostJuegoService.iniciar(context);
        } catch (Throwable ignored) { }
        try {
            if (PanelService.estaActivo(context)
                    && (Build.VERSION.SDK_INT < 23 || Settings.canDrawOverlays(context))) {
                Intent p = new Intent(context, PanelService.class);
                if (Build.VERSION.SDK_INT >= 26) context.startForegroundService(p); else context.startService(p);
            }
        } catch (Throwable ignored) { }
    }
}
