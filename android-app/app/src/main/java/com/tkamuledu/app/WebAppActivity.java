package com.tkamuledu.app;

import android.Manifest;
import android.app.Activity;
import android.content.ActivityNotFoundException;
import android.content.ClipData;
import android.content.ContentResolver;
import android.content.ContentValues;
import android.content.Context;
import android.content.Intent;
import android.content.pm.PackageManager;
import android.graphics.Bitmap;
import android.net.Uri;
import android.os.Build;
import android.os.Bundle;
import android.os.Environment;
import android.print.PrintAttributes;
import android.print.PrintManager;
import android.provider.MediaStore;
import android.util.Base64;
import android.view.View;
import android.webkit.CookieManager;
import android.webkit.JavascriptInterface;
import android.webkit.PermissionRequest;
import android.webkit.RenderProcessGoneDetail;
import android.webkit.ValueCallback;
import android.webkit.WebChromeClient;
import android.webkit.WebResourceError;
import android.webkit.WebResourceRequest;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.widget.FrameLayout;
import android.widget.ProgressBar;
import android.widget.Toast;

import androidx.core.content.FileProvider;
import androidx.webkit.WebViewCompat;
import androidx.webkit.WebViewFeature;

import org.json.JSONArray;
import org.json.JSONObject;

import java.io.File;
import java.io.FileOutputStream;
import java.io.OutputStream;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.HashSet;
import java.util.List;
import java.util.Locale;
import java.util.Set;

/** The platform inside the app's own WebView, for phones where Chrome can't open it. */
public class WebAppActivity extends Activity {

    private static final Set<String> HOSTS = new HashSet<>(Arrays.asList(
            "tkamuledu.com", "www.tkamuledu.com", "luayhameed333-glitch.github.io"));
    private static final Set<String> ORIGINS = new HashSet<>(Arrays.asList(
            "https://tkamuledu.com", "https://www.tkamuledu.com", "https://luayhameed333-glitch.github.io"));

    private static final int REQ_FILE = 11;
    private static final int REQ_PERMS = 12;

    private WebView web;
    private ProgressBar progress;
    private View offline;
    private FrameLayout fullscreen;
    private View customView;
    private WebChromeClient.CustomViewCallback customCallback;

    private ValueCallback<Uri[]> fileCallback;
    private Uri cameraUri;
    private PermissionRequest pendingRequest;
    private boolean docStartScript;
    private volatile String currentUrl = "";
    private String failedUrl;

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        setContentView(R.layout.activity_web);
        web = findViewById(R.id.web);
        progress = findViewById(R.id.progress);
        offline = findViewById(R.id.offline);
        fullscreen = findViewById(R.id.fullscreen);
        findViewById(R.id.retry).setOnClickListener(v -> {
            offline.setVisibility(View.GONE);
            String u = failedUrl != null ? failedUrl : StartActivity.START_URL;
            failedUrl = null;
            web.loadUrl(u);
        });

        setUpWebView();

        if (savedInstanceState != null && web.restoreState(savedInstanceState) != null) {
            return;
        }
        web.loadUrl(startUrl(getIntent()));
    }

    private String startUrl(Intent intent) {
        Uri data = intent != null ? intent.getData() : null;
        if (data != null && "https".equals(data.getScheme()) && HOSTS.contains(data.getHost())) {
            return data.toString();
        }
        return StartActivity.START_URL;
    }

    @Override
    protected void onNewIntent(Intent intent) {
        super.onNewIntent(intent);
        Uri data = intent.getData();
        if (data != null && !data.toString().equals(StartActivity.START_URL)) {
            web.loadUrl(startUrl(intent));
        }
    }

    @SuppressWarnings("SetJavaScriptEnabled")
    private void setUpWebView() {
        WebSettings s = web.getSettings();
        s.setJavaScriptEnabled(true);
        s.setDomStorageEnabled(true);
        s.setDatabaseEnabled(true);
        s.setAllowFileAccess(false);
        s.setAllowContentAccess(false);
        s.setLoadWithOverviewMode(true);
        s.setUseWideViewPort(true);
        s.setTextZoom(100);
        s.setSupportZoom(false);
        s.setSupportMultipleWindows(false);
        s.setJavaScriptCanOpenWindowsAutomatically(true);
        s.setMediaPlaybackRequiresUserGesture(true);
        s.setMixedContentMode(WebSettings.MIXED_CONTENT_NEVER_ALLOW);
        s.setUserAgentString(s.getUserAgentString() + " TkamulApp/" + BuildConfigInfo.versionName(this));

        CookieManager cm = CookieManager.getInstance();
        cm.setAcceptCookie(true);
        cm.setAcceptThirdPartyCookies(web, true);

        web.addJavascriptInterface(new Bridge(), "TkAndroid");
        if (WebViewFeature.isFeatureSupported(WebViewFeature.DOCUMENT_START_SCRIPT)) {
            try {
                WebViewCompat.addDocumentStartJavaScript(web, Shim.js(this), ORIGINS);
                docStartScript = true;
            } catch (RuntimeException ignored) { }
        }

        web.setWebViewClient(new Client());
        web.setWebChromeClient(new Chrome());
        web.setDownloadListener((url, userAgent, contentDisposition, mimeType, length) -> {
            if (url == null) return;
            if (url.startsWith("blob:") || url.startsWith("data:")) {
                String name = android.webkit.URLUtil.guessFileName(url, contentDisposition, mimeType);
                web.evaluateJavascript("window.__tkSaveUrl&&window.__tkSaveUrl(" + JSONObject.quote(url) + ","
                        + JSONObject.quote(name) + ")", null);
            } else {
                openExternal(Uri.parse(url));
            }
        });
    }

    // ---------------------------------------------------------------- navigation

    private boolean ours(Uri u) {
        return u != null && "https".equals(u.getScheme()) && u.getHost() != null
                && HOSTS.contains(u.getHost().toLowerCase(Locale.ROOT));
    }

    /** Returns true when the WebView must not load the URL itself. */
    private boolean route(Uri u) {
        String scheme = u.getScheme() == null ? "" : u.getScheme().toLowerCase(Locale.ROOT);
        if (scheme.equals("https") || scheme.equals("http")) {
            if (ours(u)) return false;
            openExternal(u);
            return true;
        }
        if (scheme.equals("intent")) {
            try {
                Intent i = Intent.parseUri(u.toString(), Intent.URI_INTENT_SCHEME);
                i.addCategory(Intent.CATEGORY_BROWSABLE);
                i.setComponent(null);
                i.setSelector(null);
                try {
                    startActivity(i);
                } catch (ActivityNotFoundException e) {
                    String fb = i.getStringExtra("browser_fallback_url");
                    if (fb != null) {
                        Uri f = Uri.parse(fb);
                        if (ours(f)) web.loadUrl(fb); else openExternal(f);
                    } else {
                        toast(getString(R.string.no_app));
                    }
                }
            } catch (Exception e) {
                toast(getString(R.string.no_app));
            }
            return true;
        }
        if (scheme.equals("about") || scheme.equals("javascript") || scheme.equals("blob") || scheme.equals("data")) {
            return false;
        }
        openExternal(u);
        return true;
    }

    private void openExternal(Uri u) {
        try {
            Intent i = new Intent(Intent.ACTION_VIEW, u);
            i.addCategory(Intent.CATEGORY_BROWSABLE);
            startActivity(i);
        } catch (ActivityNotFoundException e) {
            toast(getString(R.string.no_app));
        } catch (RuntimeException e) {
            toast(getString(R.string.no_app));
        }
    }

    private class Client extends WebViewClient {
        @Override
        public boolean shouldOverrideUrlLoading(WebView view, WebResourceRequest request) {
            if (!request.isForMainFrame()) return false;
            return route(request.getUrl());
        }

        @Override
        @SuppressWarnings("deprecation")
        public boolean shouldOverrideUrlLoading(WebView view, String url) {
            return route(Uri.parse(url));
        }

        @Override
        public void onPageStarted(WebView view, String url, Bitmap favicon) {
            currentUrl = url == null ? "" : url;
            if (!docStartScript) view.evaluateJavascript(Shim.js(WebAppActivity.this), null);
        }

        @Override
        public void onPageFinished(WebView view, String url) {
            currentUrl = url == null ? "" : url;
            if (!docStartScript) view.evaluateJavascript(Shim.js(WebAppActivity.this), null);
            CookieManager.getInstance().flush();
        }

        @Override
        public void doUpdateVisitedHistory(WebView view, String url, boolean isReload) {
            currentUrl = url == null ? "" : url;
        }

        @Override
        public void onReceivedError(WebView view, WebResourceRequest request, WebResourceError error) {
            if (request.isForMainFrame()) showOffline(request.getUrl().toString());
        }

        @Override
        @SuppressWarnings("deprecation")
        public void onReceivedError(WebView view, int errorCode, String description, String failingUrl) {
            if (Build.VERSION.SDK_INT < 23) showOffline(failingUrl);
        }

        @Override
        public boolean onRenderProcessGone(WebView view, RenderProcessGoneDetail detail) {
            recreate();
            return true;
        }
    }

    private void showOffline(String url) {
        failedUrl = url;
        offline.setVisibility(View.VISIBLE);
    }

    private class Chrome extends WebChromeClient {
        @Override
        public void onProgressChanged(WebView view, int newProgress) {
            progress.setProgress(newProgress);
            progress.setVisibility(newProgress < 100 ? View.VISIBLE : View.GONE);
        }

        @Override
        public void onPermissionRequest(PermissionRequest request) {
            runOnUiThread(() -> handlePermission(request));
        }

        @Override
        public void onPermissionRequestCanceled(PermissionRequest request) {
            if (pendingRequest == request) pendingRequest = null;
        }

        @Override
        public boolean onShowFileChooser(WebView view, ValueCallback<Uri[]> callback, FileChooserParams params) {
            if (fileCallback != null) fileCallback.onReceiveValue(null);
            fileCallback = callback;
            return openChooser(params);
        }

        @Override
        public void onShowCustomView(View view, CustomViewCallback callback) {
            if (customView != null) { callback.onCustomViewHidden(); return; }
            customView = view;
            customCallback = callback;
            fullscreen.addView(view, new FrameLayout.LayoutParams(-1, -1));
            fullscreen.setVisibility(View.VISIBLE);
        }

        @Override
        public void onHideCustomView() {
            hideCustomView();
        }
    }

    private void hideCustomView() {
        if (customView == null) return;
        fullscreen.removeView(customView);
        fullscreen.setVisibility(View.GONE);
        customView = null;
        if (customCallback != null) customCallback.onCustomViewHidden();
        customCallback = null;
    }

    // ---------------------------------------------------------------- camera / microphone

    private void handlePermission(PermissionRequest request) {
        if (!ours(request.getOrigin())) { request.deny(); return; }
        List<String> needed = new ArrayList<>();
        for (String r : request.getResources()) {
            if (PermissionRequest.RESOURCE_VIDEO_CAPTURE.equals(r)) needed.add(Manifest.permission.CAMERA);
            if (PermissionRequest.RESOURCE_AUDIO_CAPTURE.equals(r)) needed.add(Manifest.permission.RECORD_AUDIO);
        }
        List<String> missing = new ArrayList<>();
        for (String p : needed) if (!granted(p)) missing.add(p);
        if (missing.isEmpty() || Build.VERSION.SDK_INT < 23) {
            grantWhatWeHave(request);
            return;
        }
        if (pendingRequest != null) pendingRequest.deny();
        pendingRequest = request;
        requestPermissions(missing.toArray(new String[0]), REQ_PERMS);
    }

    private void grantWhatWeHave(PermissionRequest request) {
        List<String> ok = new ArrayList<>();
        for (String r : request.getResources()) {
            if (PermissionRequest.RESOURCE_VIDEO_CAPTURE.equals(r) && granted(Manifest.permission.CAMERA)) ok.add(r);
            if (PermissionRequest.RESOURCE_AUDIO_CAPTURE.equals(r) && granted(Manifest.permission.RECORD_AUDIO)) ok.add(r);
        }
        if (ok.isEmpty()) request.deny(); else request.grant(ok.toArray(new String[0]));
    }

    private boolean granted(String p) {
        return Build.VERSION.SDK_INT < 23 || checkSelfPermission(p) == PackageManager.PERMISSION_GRANTED;
    }

    @Override
    public void onRequestPermissionsResult(int requestCode, String[] permissions, int[] grantResults) {
        super.onRequestPermissionsResult(requestCode, permissions, grantResults);
        if (requestCode == REQ_PERMS && pendingRequest != null) {
            PermissionRequest r = pendingRequest;
            pendingRequest = null;
            grantWhatWeHave(r);
        }
    }

    // ---------------------------------------------------------------- file picker

    private boolean openChooser(WebChromeClient.FileChooserParams params) {
        Intent pick;
        try {
            pick = params.createIntent();
        } catch (RuntimeException e) {
            pick = new Intent(Intent.ACTION_GET_CONTENT);
            pick.setType("*/*");
        }
        pick.addCategory(Intent.CATEGORY_OPENABLE);
        if (params.getMode() == WebChromeClient.FileChooserParams.MODE_OPEN_MULTIPLE) {
            pick.putExtra(Intent.EXTRA_ALLOW_MULTIPLE, true);
        }

        boolean wantsImage = false;
        String[] types = params.getAcceptTypes();
        if (types == null || types.length == 0) wantsImage = true;
        else for (String t : types) {
            if (t == null || t.isEmpty() || t.startsWith("image") || t.equals("*/*")) wantsImage = true;
        }

        cameraUri = null;
        Intent chooser = Intent.createChooser(pick, null);
        if (wantsImage && granted(Manifest.permission.CAMERA)) {
            try {
                File dir = new File(getCacheDir(), "camera");
                //noinspection ResultOfMethodCallIgnored
                dir.mkdirs();
                File f = new File(dir, "photo-" + System.currentTimeMillis() + ".jpg");
                cameraUri = FileProvider.getUriForFile(this, getPackageName() + ".files", f);
                Intent cam = new Intent(MediaStore.ACTION_IMAGE_CAPTURE);
                cam.putExtra(MediaStore.EXTRA_OUTPUT, cameraUri);
                cam.addFlags(Intent.FLAG_GRANT_WRITE_URI_PERMISSION | Intent.FLAG_GRANT_READ_URI_PERMISSION);
                cam.setClipData(ClipData.newRawUri("", cameraUri));
                chooser.putExtra(Intent.EXTRA_INITIAL_INTENTS, new Intent[]{cam});
            } catch (RuntimeException e) {
                cameraUri = null;
            }
        }
        try {
            startActivityForResult(chooser, REQ_FILE);
            return true;
        } catch (ActivityNotFoundException e) {
            fileCallback = null;
            return false;
        }
    }

    @Override
    protected void onActivityResult(int requestCode, int resultCode, Intent data) {
        super.onActivityResult(requestCode, resultCode, data);
        if (requestCode != REQ_FILE || fileCallback == null) return;
        Uri[] result = null;
        if (resultCode == RESULT_OK) {
            if (data != null && data.getClipData() != null) {
                ClipData c = data.getClipData();
                result = new Uri[c.getItemCount()];
                for (int i = 0; i < c.getItemCount(); i++) result[i] = c.getItemAt(i).getUri();
            } else if (data != null && data.getData() != null) {
                result = new Uri[]{data.getData()};
            } else if (cameraUri != null) {
                result = new Uri[]{cameraUri};
            }
        }
        fileCallback.onReceiveValue(result);
        fileCallback = null;
    }

    // ---------------------------------------------------------------- share / save / print

    /** Called from the page's JavaScript (see Shim). */
    class Bridge {
        private boolean fromUs() {
            return ours(Uri.parse(currentUrl));
        }

        @JavascriptInterface
        public void share(String json) {
            if (!fromUs()) return;
            try {
                JSONObject o = new JSONObject(json);
                String title = o.optString("title");
                String text = o.optString("text");
                String url = o.optString("url");
                StringBuilder body = new StringBuilder(text);
                if (!url.isEmpty() && !text.contains(url)) {
                    if (body.length() > 0) body.append('\n');
                    body.append(url);
                }
                JSONArray files = o.optJSONArray("files");
                ArrayList<Uri> uris = new ArrayList<>();
                String type = null;
                if (files != null) {
                    for (int i = 0; i < files.length(); i++) {
                        JSONObject f = files.getJSONObject(i);
                        File out = writeDataUrl(f.optString("name", "file"), f.optString("data"));
                        if (out == null) continue;
                        uris.add(FileProvider.getUriForFile(WebAppActivity.this, getPackageName() + ".files", out));
                        String t = mimeOf(f.optString("type"), out.getName());
                        type = type == null ? t : (type.equals(t) ? type : "*/*");
                    }
                }
                Intent send;
                if (uris.isEmpty()) {
                    send = new Intent(Intent.ACTION_SEND);
                    send.setType("text/plain");
                } else if (uris.size() == 1) {
                    send = new Intent(Intent.ACTION_SEND);
                    send.setType(type);
                    send.putExtra(Intent.EXTRA_STREAM, uris.get(0));
                    send.setClipData(ClipData.newRawUri("", uris.get(0)));
                } else {
                    send = new Intent(Intent.ACTION_SEND_MULTIPLE);
                    send.setType(type);
                    send.putParcelableArrayListExtra(Intent.EXTRA_STREAM, uris);
                    ClipData clip = ClipData.newRawUri("", uris.get(0));
                    for (int i = 1; i < uris.size(); i++) clip.addItem(new ClipData.Item(uris.get(i)));
                    send.setClipData(clip);
                }
                if (body.length() > 0) send.putExtra(Intent.EXTRA_TEXT, body.toString());
                if (!title.isEmpty()) send.putExtra(Intent.EXTRA_SUBJECT, title);
                send.addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION);
                Intent chooser = Intent.createChooser(send, getString(R.string.share_title));
                runOnUiThread(() -> {
                    try { startActivity(chooser); } catch (RuntimeException e) { toast(getString(R.string.no_app)); }
                });
            } catch (Exception ignored) { }
        }

        @JavascriptInterface
        public void save(String name, String type, String dataUrl) {
            if (!fromUs()) return;
            File out = writeDataUrl(name, dataUrl);
            if (out == null) return;
            String mime = mimeOf(type, out.getName());
            boolean saved = Build.VERSION.SDK_INT >= 29 && copyToDownloads(out, mime);
            Uri uri = FileProvider.getUriForFile(WebAppActivity.this, getPackageName() + ".files", out);
            runOnUiThread(() -> {
                if (saved) toast(getString(R.string.saved_downloads));
                Intent i;
                if (saved) {
                    i = new Intent(Intent.ACTION_VIEW);
                    i.setDataAndType(uri, mime);
                } else {
                    Intent send = new Intent(Intent.ACTION_SEND);
                    send.setType(mime);
                    send.putExtra(Intent.EXTRA_STREAM, uri);
                    send.setClipData(ClipData.newRawUri("", uri));
                    send.addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION);
                    i = Intent.createChooser(send, getString(R.string.share_title));
                }
                i.addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION);
                try { startActivity(i); } catch (RuntimeException ignored) { }
            });
        }

        @JavascriptInterface
        public void print(String title) {
            if (!fromUs()) return;
            runOnUiThread(() -> {
                try {
                    PrintManager pm = (PrintManager) getSystemService(Context.PRINT_SERVICE);
                    String job = (title == null || title.isEmpty()) ? getString(R.string.app_name) : title;
                    pm.print(job, web.createPrintDocumentAdapter(job), new PrintAttributes.Builder().build());
                } catch (RuntimeException e) {
                    toast(getString(R.string.no_app));
                }
            });
        }
    }

    private File writeDataUrl(String name, String dataUrl) {
        try {
            int comma = dataUrl.indexOf(',');
            if (comma < 0) return null;
            String head = dataUrl.substring(0, comma);
            String payload = dataUrl.substring(comma + 1);
            byte[] bytes = head.contains(";base64")
                    ? Base64.decode(payload, Base64.DEFAULT)
                    : Uri.decode(payload).getBytes("UTF-8");
            File dir = new File(getCacheDir(), "shared");
            //noinspection ResultOfMethodCallIgnored
            dir.mkdirs();
            File out = new File(dir, safeName(name));
            try (FileOutputStream fos = new FileOutputStream(out)) {
                fos.write(bytes);
            }
            return out;
        } catch (Exception e) {
            return null;
        }
    }

    private static String safeName(String name) {
        String n = name == null ? "" : name.replaceAll("[\\\\/:*?\"<>|\\p{Cntrl}]", "_").trim();
        if (n.isEmpty() || n.equals(".") || n.equals("..")) n = "file";
        if (n.length() > 120) n = n.substring(n.length() - 120);
        return n;
    }

    private static String mimeOf(String type, String name) {
        if (type != null && !type.isEmpty()) return type;
        String ext = name.contains(".") ? name.substring(name.lastIndexOf('.') + 1).toLowerCase(Locale.ROOT) : "";
        String m = android.webkit.MimeTypeMap.getSingleton().getMimeTypeFromExtension(ext);
        return m != null ? m : "application/octet-stream";
    }

    private boolean copyToDownloads(File src, String mime) {
        if (Build.VERSION.SDK_INT < 29) return false;
        try {
            ContentResolver cr = getContentResolver();
            ContentValues v = new ContentValues();
            v.put(MediaStore.MediaColumns.DISPLAY_NAME, src.getName());
            v.put(MediaStore.MediaColumns.MIME_TYPE, mime);
            v.put(MediaStore.MediaColumns.RELATIVE_PATH, Environment.DIRECTORY_DOWNLOADS + "/تكامل");
            Uri dest = cr.insert(MediaStore.Downloads.EXTERNAL_CONTENT_URI, v);
            if (dest == null) return false;
            try (OutputStream os = cr.openOutputStream(dest);
                 java.io.InputStream is = new java.io.FileInputStream(src)) {
                if (os == null) return false;
                byte[] buf = new byte[16384];
                int n;
                while ((n = is.read(buf)) > 0) os.write(buf, 0, n);
            }
            return true;
        } catch (Exception e) {
            return false;
        }
    }

    private void toast(String s) {
        runOnUiThread(() -> Toast.makeText(this, s, Toast.LENGTH_SHORT).show());
    }

    // ---------------------------------------------------------------- lifecycle

    @Override
    @SuppressWarnings("deprecation")
    public void onBackPressed() {
        if (customView != null) { hideCustomView(); return; }
        if (offline.getVisibility() == View.VISIBLE) { super.onBackPressed(); return; }
        if (web.canGoBack()) { web.goBack(); return; }
        super.onBackPressed();
    }

    @Override
    protected void onSaveInstanceState(Bundle outState) {
        super.onSaveInstanceState(outState);
        web.saveState(outState);
    }

    @Override
    protected void onPause() {
        web.onPause();
        CookieManager.getInstance().flush();
        super.onPause();
    }

    @Override
    protected void onResume() {
        super.onResume();
        web.onResume();
    }

    @Override
    protected void onDestroy() {
        if (pendingRequest != null) pendingRequest.deny();
        if (fileCallback != null) fileCallback.onReceiveValue(null);
        web.destroy();
        super.onDestroy();
    }
}
