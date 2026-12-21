package com.tkamuledu.app;

import android.content.Context;

import java.io.ByteArrayOutputStream;
import java.io.InputStream;

/** The small script (assets/shim.js) that adds share, save and print to the page inside the WebView. */
final class Shim {
    private Shim() { }

    private static String cached;

    static synchronized String js(Context c) {
        if (cached != null) return cached;
        try (InputStream is = c.getAssets().open("shim.js")) {
            ByteArrayOutputStream bos = new ByteArrayOutputStream();
            byte[] buf = new byte[8192];
            int n;
            while ((n = is.read(buf)) > 0) bos.write(buf, 0, n);
            cached = bos.toString("UTF-8");
        } catch (Exception e) {
            cached = "try{sessionStorage.setItem('tk_in_apk','1')}catch(e){}";
        }
        return cached;
    }
}
