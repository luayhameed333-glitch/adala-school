package com.tkamuledu.app;

import android.app.Activity;
import android.content.Intent;
import android.content.SharedPreferences;
import android.net.Uri;
import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;

import androidx.browser.customtabs.CustomTabColorSchemeParams;
import androidx.browser.customtabs.CustomTabsCallback;
import androidx.browser.trusted.TrustedWebActivityIntentBuilder;

import com.google.androidbrowserhelper.trusted.TwaLauncher;
import com.google.androidbrowserhelper.trusted.TwaProviderPicker;

/**
 * Opens the platform in Chrome (Trusted Web Activity) when a TWA browser answers quickly,
 * and in the app's own WebView when there is no such browser, it does not answer,
 * or the previous Chrome launch never loaded the page.
 */
public class StartActivity extends Activity {

    static final String START_URL = "https://tkamuledu.com/";
    static final String PREFS = "tk_start";
    private static final long BIND_TIMEOUT_MS = 4500;
    private static final long WEBVIEW_STICKY_MS = 3L * 24 * 60 * 60 * 1000;

    private final Handler handler = new Handler(Looper.getMainLooper());
    private TwaLauncher launcher;
    private boolean launched;
    private boolean fellBack;

    private final Runnable timeout = new Runnable() {
        @Override public void run() {
            if (launched || isFinishing()) return;
            fallBack(true);
        }
    };

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        if (savedInstanceState != null && savedInstanceState.getBoolean("launched")) {
            // Coming back after the process was recreated behind the TWA.
            finish();
            return;
        }

        SharedPreferences p = getSharedPreferences(PREFS, MODE_PRIVATE);
        long now = System.currentTimeMillis();

        // Last time Chrome was asked to open the page and never reported loading anything.
        if (p.getBoolean("twa_pending", false)) {
            p.edit().putBoolean("twa_pending", false).putLong("webview_until", now + WEBVIEW_STICKY_MS).apply();
        }
        if (now < p.getLong("webview_until", 0)) {
            openWebView();
            return;
        }

        TwaProviderPicker.Action action;
        try {
            action = TwaProviderPicker.pickProvider(getPackageManager());
        } catch (RuntimeException e) {
            action = null;
        }
        if (action == null || action.launchMode != TwaProviderPicker.LaunchMode.TRUSTED_WEB_ACTIVITY
                || action.provider == null) {
            openWebView();
            return;
        }

        int navy = 0xFF26305C;
        TrustedWebActivityIntentBuilder builder = new TrustedWebActivityIntentBuilder(Uri.parse(START_URL))
                .setDefaultColorSchemeParams(new CustomTabColorSchemeParams.Builder()
                        .setToolbarColor(navy)
                        .setNavigationBarColor(navy)
                        .build());

        CustomTabsCallback callback = new CustomTabsCallback() {
            @Override
            public void onNavigationEvent(int navigationEvent, Bundle extras) {
                // Any event (page started, finished, failed, tab shown) means Chrome is alive.
                getSharedPreferences(PREFS, MODE_PRIVATE).edit().putBoolean("twa_pending", false).apply();
            }
        };

        try {
            launcher = new TwaLauncher(this, action.provider);
            handler.postDelayed(timeout, BIND_TIMEOUT_MS);
            launcher.launch(builder, callback, null, new Runnable() {
                @Override public void run() {
                    if (fellBack) return;
                    launched = true;
                    handler.removeCallbacks(timeout);
                    getSharedPreferences(PREFS, MODE_PRIVATE).edit().putBoolean("twa_pending", true).apply();
                }
            }, (context, twaBuilder, providerPackage, completionCallback) -> fallBack(false));
        } catch (RuntimeException e) {
            fallBack(false);
        }
    }

    private void fallBack(boolean timedOut) {
        if (fellBack) return;
        fellBack = true;
        handler.removeCallbacks(timeout);
        if (launcher != null) {
            try { launcher.destroy(); } catch (RuntimeException ignored) { }
            launcher = null;
        }
        if (timedOut) {
            getSharedPreferences(PREFS, MODE_PRIVATE).edit()
                    .putLong("webview_until", System.currentTimeMillis() + WEBVIEW_STICKY_MS).apply();
        }
        openWebView();
    }

    private void openWebView() {
        Intent i = new Intent(this, WebAppActivity.class);
        i.setData(Uri.parse(START_URL));
        startActivity(i);
        overridePendingTransition(0, 0);
        finish();
    }

    @Override
    protected void onRestart() {
        super.onRestart();
        // The user came back from the Chrome window: close the splash.
        if (launched) finish();
    }

    @Override
    protected void onSaveInstanceState(Bundle outState) {
        super.onSaveInstanceState(outState);
        outState.putBoolean("launched", launched);
    }

    @Override
    protected void onDestroy() {
        handler.removeCallbacks(timeout);
        if (launcher != null) {
            try { launcher.destroy(); } catch (RuntimeException ignored) { }
        }
        super.onDestroy();
    }
}
