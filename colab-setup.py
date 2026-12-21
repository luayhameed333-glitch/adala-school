# -*- coding: utf-8 -*-
# منصة تكامل التربوية — إنشاء قاعدة بيانات مدرسة جديدة من Google Colab
# Takamul Educational Platform — create a school's Firebase project from Google Colab.
# يشتغل داخل حساب المدير نفسه، وبصلاحية Colab من جوجل. ما يحفظ أي إذن ولا يرسله لأي جهة.
# It runs in the principal's own Colab session with his own Google credentials.
# Nothing is stored or sent anywhere except Google's own APIs; the final link carries
# only the public web config of the new Firebase app.

import base64, json, os, re, secrets, string, sys, time, urllib.request

SITE = "https://tkamuledu.com/"
RULES_SRC = "https://luayhameed333-glitch.github.io/adala-school/setup.html"
LOCATION = "me-central1"
STATE = "/content/tk_colab_state.json"
VER = "c7"

try:
    import requests
except Exception:  # pragma: no cover
    os.system("pip -q install requests")
    import requests

try:
    from IPython.display import display, HTML, clear_output
except Exception:  # pragma: no cover
    display = HTML = clear_output = None


# ---------------------------------------------------------------- عرض
STEPS = [
    ("project", "إنشاء مشروع خاص بالمدرسة في حسابك"),
    ("apis", "تشغيل خدمات Firebase وقاعدة البيانات وتسجيل الدخول"),
    ("firebase", "تفعيل Firebase على المشروع"),
    ("db", "إنشاء قاعدة البيانات"),
    ("rules", "نشر قواعد الحماية"),
    ("app", "تجهيز إعدادات الاتصال"),
    ("auth", "تفعيل حسابات الإدارة والمدرسين"),
    ("push", "تجهيز مركز إشعارات خاص بالمدرسة"),
    ("register", "تسجيل المدرسة على المنصة وإعطاؤها رقم"),
]
_note = [""]


def show(st, cur=None, bad=None, extra=""):
    if not display:
        print(cur or "", bad or "", extra)
        return
    rows = []
    for k, t in STEPS:
        if k == bad:
            ic, col = "!", "#c0392b"
        elif k in st.get("done", []):
            ic, col = "✓", "#1f8a4c"
        elif k == cur:
            ic, col = "◌", "#c9a227"
        else:
            ic, col = "•", "#9aa0b8"
        rows.append(
            f'<div style="display:flex;gap:10px;align-items:center;padding:6px 0;border-top:1px solid #e3e5ef">'
            f'<span style="flex:none;width:26px;height:26px;border-radius:50%;background:{col};color:#fff;'
            f'display:flex;align-items:center;justify-content:center;font-weight:700">{ic}</span>'
            f"<span>{t}</span></div>"
        )
    note = (
        f'<div style="background:#fff6e0;color:#6b4a00;padding:10px;border-radius:10px;margin-top:8px">{_note[0]}</div>'
        if _note[0]
        else ""
    )
    clear_output(wait=True)
    display(
        HTML(
            '<div dir="rtl" style="font-family:system-ui,Tahoma,sans-serif;font-size:16px;line-height:1.8;'
            'max-width:560px;background:#fbf7ec;color:#1d2140;border-radius:14px;padding:14px">'
            '<div style="font-weight:800;font-size:18px;color:#242b57">منصة تكامل التربوية — إنشاء مدرسة جديدة</div>'
            '<div style="color:#6b7090;font-size:14px">لا تغلق الصفحة. يستغرق الأمر دقيقتين إلى خمس دقائق.</div>'
            + "".join(rows)
            + note
            + extra
            + "</div>"
        )
    )


def note(st, cur, txt):
    _note[0] = txt
    show(st, cur)


# ---------------------------------------------------------------- الحالة
def load():
    try:
        with open(STATE) as f:
            return json.load(f)
    except Exception:
        return {}


def save(st):
    try:
        with open(STATE, "w") as f:
            json.dump(st, f)
    except Exception:
        pass


# ---------------------------------------------------------------- الإذن
_creds = [None]


def token():
    c = _creds[0]
    if c is None:
        try:
            from google.colab import auth as _a

            _a.authenticate_user()
        except Exception as e:
            raise Fatal(
                "ما تمت الموافقة على الدخول بحساب Google. اضغط ▶ مرة ثانية واضغط «السماح» أو «Allow» وكمّل.",
                str(e),
            )
        import google.auth
        from google.auth.transport.requests import Request

        c, _ = google.auth.default(scopes=["https://www.googleapis.com/auth/cloud-platform"])
        c.refresh(Request())
        _creds[0] = c
        _find_email(c)
    if not c.valid:
        from google.auth.transport.requests import Request

        c.refresh(Request())
    return c.token


# 16 كانون الأول: لؤي طلب الحساب ينختار مرة وحدة بالبداية (Allow)، وكل رابط بعده (Firebase وغيره) ينفتح على نفس الحساب تلقائياً
ACCT = [""]


def _find_email(c):
    em = ""
    try:
        r = requests.get("https://oauth2.googleapis.com/tokeninfo", params={"access_token": c.token}, timeout=20)
        em = (r.json() or {}).get("email", "") or ""
    except Exception:
        em = ""
    if not em:
        try:
            import subprocess

            em = subprocess.run(["gcloud", "config", "get-value", "account"], capture_output=True, text=True, timeout=30).stdout.strip()
        except Exception:
            em = ""
    if "@" in em:
        ACCT[0] = em


def acct_url(url):
    em = ACCT[0]
    if not em:
        return url
    from urllib.parse import quote

    return url + ("&" if "?" in url else "?") + "authuser=" + quote(em)


class ApiError(Exception):
    def __init__(self, status, body, url):
        err = (body or {}).get("error") or {}
        msg = err.get("message") if isinstance(err, dict) else str(err)
        super().__init__(msg or ("HTTP %s" % status))
        self.status, self.body, self.url = status, body, url
        self.text = json.dumps(body, ensure_ascii=False)[:1500]


class Fatal(Exception):
    def __init__(self, ar, tech=""):
        super().__init__(ar)
        self.ar, self.tech = ar, tech


QP = {"pid": "", "mode": "auto"}  # x-goog-user-project handling


def _bad_qp(e):
    t = e.text
    return e.status in (400, 403) and (
        "USER_PROJECT_DENIED" in t
        or "serviceusage.services.use" in t
        or (QP["pid"] and QP["pid"] in t and ("SERVICE_DISABLED" in t or "has not been used" in t))
    )


def _need_qp(e):
    t = e.text
    return e.status in (400, 403) and re.search(r"quota project|requires a quota|USER_PROJECT|764086051850|32555940559", t, re.I)


def api(method, url, body=None, qp=True):
    use = qp and QP["pid"] and QP["mode"] != "off"
    for attempt in range(2):
        h = {"Authorization": "Bearer " + token(), "Content-Type": "application/json"}
        if use:
            h["x-goog-user-project"] = QP["pid"]
        try:
            r = requests.request(method, url, headers=h, data=None if body is None else json.dumps(body), timeout=60)
        except Exception as ex:
            e = ApiError(0, {"error": {"message": "network: %s" % ex}}, url)
            e.network = True
            raise e
        try:
            j = r.json()
        except Exception:
            j = {}
        if r.ok:
            return j
        e = ApiError(r.status_code, j, url)
        if attempt == 0 and use and _bad_qp(e):
            use = False
            continue
        if attempt == 0 and not use and qp and QP["pid"] and _need_qp(e):
            use = True
            continue
        raise e


OPST = {3: 400, 5: 404, 6: 409, 7: 403, 8: 429, 9: 400, 10: 409, 14: 503, 4: 504, 16: 401}


def wait_op(base, op, limit=240):
    if not op or op.get("done"):
        if op and op.get("error"):
            raise ApiError(OPST.get(op["error"].get("code"), 500), {"error": op["error"]}, base)
        return (op or {}).get("response", op)
    t0, d = time.time(), 1.5
    while time.time() - t0 < limit:
        time.sleep(d)
        d = min(d * 1.5, 6)
        o = api("GET", base + op["name"])
        if o.get("done"):
            if o.get("error"):
                raise ApiError(OPST.get(o["error"].get("code"), 500), {"error": o["error"]}, base)
            return o.get("response") or {}
    raise ApiError(504, {"error": {"message": "timeout"}}, base)


def is_temp(e):
    if isinstance(e, Fatal) or getattr(e, "status", None) == 401:
        return False
    if getattr(e, "network", False):
        return True
    s = getattr(e, "status", None)
    if s in (404, 409, 429, 500, 502, 503, 504):
        return True
    if s == 403:
        return not re.search(r"Tos|terms of service", str(e), re.I)
    return False


def retry(st, cur, fn, limit=240):
    t0, n, d = time.time(), 0, 5
    while True:
        try:
            r = fn()
            if _note[0]:
                note(st, cur, "")
            return r
        except Exception as e:
            if not is_temp(e) or time.time() - t0 + d > limit:
                raise
            n += 1
            if n >= 2 or getattr(e, "status", 0) == 403:
                note(st, cur, "ننتظر جوجل يفعّل الخدمة على المشروع الجديد، وهذا طبيعي بالدقائق الأولى. لا تغلق الصفحة… (المحاولة %d)" % (n + 1))
            time.sleep(max(d, 30) if getattr(e, "status", 0) == 429 else d)
            d = min(d + 2.5, 12)


# ---------------------------------------------------------------- الخطوات
CRM = "https://cloudresourcemanager.googleapis.com/v3/"
SU = "https://serviceusage.googleapis.com/v1/"
FB = "https://firebase.googleapis.com/v1beta1/"
FS = "https://firestore.googleapis.com/v1/"
IAM = "https://iam.googleapis.com/v1/"


def rand_id():
    a = string.ascii_lowercase + string.digits
    return "tkamul-" + "".join(secrets.choice(a) for _ in range(6))


def _reuse_project(st):
    """إذا ضاعت حالة Colab (انقطع التشغيل)، نرجع لمشروع Takamul سابق بنفس الحساب ما انسجل بعد بالمنصة، بدل ما نسوي مشروع جديد."""
    try:
        from urllib.parse import quote
        r = api("GET", CRM + "projects:search?query=" + quote("labels.tkamul:colab state:ACTIVE"), qp=False)
        ps = [p for p in (r.get("projects") or []) if str(p.get("projectId", "")).startswith("tkamul-")]
        if not ps:
            return
        used = set()
        g = requests.get(CENTER_DOCS + "schools", params={"pageSize": 500, "mask.fieldPaths": "cfg.projectId"}, timeout=30)
        if not g.ok:
            return
        for d in (_cj(g).get("documents") or []):
            v = ((((d.get("fields") or {}).get("cfg") or {}).get("mapValue") or {}).get("fields") or {}).get("projectId") or {}
            if v.get("stringValue"):
                used.add(v["stringValue"])
        ps = [p for p in ps if p["projectId"] not in used]
        if ps:
            ps.sort(key=lambda p: p.get("createTime", ""), reverse=True)
            st["projectId"] = ps[0]["projectId"]
            st["reused"] = True
            save(st)
    except Exception:
        pass


def s_project(st):
    if not st.get("projectId"):
        _reuse_project(st)
        if st.get("projectId"):
            return
    for _ in range(4):
        pid = st.get("projectId") or rand_id()
        try:
            op = api("POST", CRM + "projects", {"projectId": pid, "displayName": "Takamul " + pid[-6:], "labels": {"tkamul": "colab"}}, qp=False)
            st["projectId"] = pid
            save(st)
            wait_op(CRM, op)
            return
        except ApiError as e:
            if e.status == 409 and st.get("projectId") == pid:
                try:
                    api("GET", CRM + "projects/" + pid, qp=False)
                    return
                except ApiError:
                    st["projectId"] = ""
                    save(st)
                    continue
            if e.status == 409:
                st["projectId"] = ""
                continue
            if re.search(r"project quota|too many projects|exceeded your allotted project quota", str(e) + e.text, re.I):
                raise Fatal("حساب Google هذا وصل الحد الأعلى لعدد المشاريع. استعمل حساب Gmail آخر للمدرسة، أو احذف مشروعاً قديماً ما تحتاجه، ثم اضغط ▶ مرة ثانية.", e.text)
            if re.search(r"Tos|terms of service", str(e) + e.text, re.I):
                raise Fatal("حسابك يحتاج يوافق على شروط Google Cloud مرة وحدة. افتح الرابط (ينفتح على نفس حساب المدرسة)، ووافق على الشروط إذا طلعت، ثم ارجع واضغط ▶ مرة ثانية:<br>"
                    '<a href="%s" target="_blank">console.cloud.google.com</a>' % acct_url("https://console.cloud.google.com/"), e.text)
            raise
    raise ApiError(409, {"error": {"message": "could not pick a free project id"}}, "project")


SERVICES = [
    "firebase.googleapis.com",
    "firestore.googleapis.com",
    "firebaserules.googleapis.com",
    "identitytoolkit.googleapis.com",
    "securetoken.googleapis.com",
    "fcm.googleapis.com",
    "fcmregistrations.googleapis.com",
    "firebaseinstallations.googleapis.com",
    "iam.googleapis.com",
    "iamcredentials.googleapis.com",
    "sts.googleapis.com",
    "apikeys.googleapis.com",
    "cloudresourcemanager.googleapis.com",
]


def s_apis(st):
    pid = st["projectId"]

    def go():
        op = api("POST", SU + "projects/%s/services:batchEnable" % pid, {"serviceIds": SERVICES})
        wait_op(SU, op, 180)

    retry(st, "apis", go, 300)


def _svc_off(e):
    # الخدمة مفعّلة توّاً على المشروع الجديد وجوجل بعده ما نشرها (تأخير طبيعي لدقائق)
    t = str(e) + getattr(e, "text", "")
    return getattr(e, "status", 0) in (403, 400) and re.search(r"SERVICE_DISABLED|has not been used in project|it is disabled|accessNotConfigured", t, re.I) and not re.search(r"Tos|terms of service", t, re.I)


def s_firebase(st):
    pid = st["projectId"]
    url = FB + "projects/" + pid
    try:
        api("GET", url)
        return
    except ApiError as e:
        if e.status == 401:
            raise
    t0, n, nudged = time.time(), 0, False
    while True:
        try:
            op = api("POST", url + ":addFirebase", {})
            wait_op(FB, op)
            note(st, "firebase", "")
            return
        except ApiError as e:
            if e.status == 409 or re.search(r"already exists|ALREADY_EXISTS", str(e)):
                return
            n += 1
            if _svc_off(e) and time.time() - t0 < 420:
                # نعيد تفعيل خدمة Firebase (ما تضر إذا مفعّلة) وننتظر جوجل ينشرها
                if not nudged:
                    nudged = True
                    try:
                        api("POST", SU + "projects/%s/services/firebase.googleapis.com:enable" % pid, {})
                    except ApiError:
                        pass
                note(st, "firebase", "ننتظر جوجل يكمّل تشغيل خدمة Firebase على المشروع الجديد، وهذا طبيعي بالدقائق الأولى. لا تغلق الصفحة… (%d ثانية)" % int(time.time() - t0))
                time.sleep(15)
            elif re.search(r"Tos|terms of service", str(e) + e.text, re.I) or (e.status == 403 and not _svc_off(e) and n >= 3):
                raise Fatal(
                    "باقي خطوة وحدة من جوجل: افتح الرابط هذا (ينفتح على نفس حساب المدرسة)، وإذا طلعت شروط Firebase أشّر على «I accept» واضغط Continue، ثم ارجع هنا واضغط ▶ مرة ثانية:<br>"
                    '<a href="%s" target="_blank">console.firebase.google.com</a>' % acct_url("https://console.firebase.google.com/?forceCheckTos=true"),
                    e.text,
                )
            elif _svc_off(e):
                raise Fatal("جوجل بعده ما كمّل تشغيل خدمة Firebase على المشروع. انتظر دقيقتين واضغط ▶ مرة ثانية، والعمل يكمل من نفس الخطوة.", e.text)
            elif e.status == 429 or re.search(r"RESOURCE_EXHAUSTED|Provision requests|rate limit", str(e), re.I):
                for t in range(65, 0, -1):
                    if t % 5 == 0:
                        note(st, "firebase", "جوجل يحدّد عدد المدارس اللي تنشأ بنفس الوقت، فننتظر %d ثانية ونكمل وحدنا." % t)
                    time.sleep(1)
                note(st, "firebase", "")
            elif is_temp(e) and n < 6:
                time.sleep(12)
            else:
                raise
            try:
                api("GET", url)
                note(st, "firebase", "")
                return
            except ApiError:
                pass


def s_db(st):
    pid = st["projectId"]

    def go():
        try:
            op = api("POST", FS + "projects/%s/databases?databaseId=%%28default%%29" % pid, {"locationId": LOCATION, "type": "FIRESTORE_NATIVE"})
            wait_op(FS, op)
        except ApiError as e:
            if e.status == 409 or re.search(r"already exists", str(e), re.I):
                return
            raise

    retry(st, "db", go, 300)


def school_rules():
    html = urllib.request.urlopen(RULES_SRC + "?ck=%d" % time.time(), timeout=30).read().decode("utf-8")
    m = re.search(r'SCHOOL_RULES\s*=\s*("(?:[^"\\]|\\.)*")', html)
    if not m:
        raise Fatal("تعذّر تحميل قواعد الحماية من موقع المنصة. تأكد من الإنترنت واضغط ▶ مرة ثانية.", "rules source")
    rules = json.loads(m.group(1).replace("\\'", "'"))
    if "service cloud.firestore" not in rules:
        raise Fatal("قواعد الحماية غير صحيحة. أبلغ مطوّر المنصة.", "rules parse")
    return rules


def s_rules(st):
    pid = st["projectId"]
    base = "https://firebaserules.googleapis.com/v1/projects/" + pid
    rules = school_rules()

    def go():
        rs = api("POST", base + "/rulesets", {"source": {"files": [{"name": "firestore.rules", "content": rules}]}})
        rel = {"name": "projects/%s/releases/cloud.firestore" % pid, "rulesetName": rs["name"]}
        try:
            api("POST", base + "/releases", rel)
        except ApiError as e:
            if e.status != 409:
                raise
            api("PATCH", base + "/releases/cloud.firestore", {"release": rel})

    retry(st, "rules", go)


def s_app(st):
    pid = st["projectId"]
    if not st.get("appId"):
        apps = [a for a in (retry(st, "app", lambda: api("GET", FB + "projects/%s/webApps" % pid)).get("apps") or []) if a.get("state") != "DELETED"]
        if apps:
            st["appId"] = apps[0]["appId"]
        else:
            def mk():
                op = api("POST", FB + "projects/%s/webApps" % pid, {"displayName": "Takamul"})
                return wait_op(FB, op)

            st["appId"] = retry(st, "app", mk)["appId"]
        save(st)
    c = retry(st, "app", lambda: api("GET", FB + "projects/%s/webApps/%s/config" % (pid, st["appId"])))
    sender = c.get("messagingSenderId") or ""
    if not sender:
        try:
            sender = str(api("GET", CRM + "projects/" + pid, qp=False).get("name", "")).split("/")[1]
        except Exception:
            pass
    st["cfg"] = {
        "apiKey": c.get("apiKey", ""),
        "authDomain": c.get("authDomain") or pid + ".firebaseapp.com",
        "projectId": c.get("projectId") or pid,
        "storageBucket": c.get("storageBucket") or pid + ".firebasestorage.app",
        "messagingSenderId": sender,
        "appId": c.get("appId") or st["appId"],
    }
    if not st["cfg"]["apiKey"]:
        raise ApiError(500, {"error": {"message": "web app config has no apiKey yet"}}, "config")
    save(st)


def s_auth(st):
    pid = st["projectId"]
    st["authManual"] = False
    try:
        op = api(
            "POST",
            "https://firebase.googleapis.com/v1alpha/firebase:provisionFirebaseApp",
            {"parent": "projects/" + pid, "appNamespace": st["appId"], "webInput": {}, "firebaseAuthInput": {"emailAuthProviderMode": "PROVIDER_ENABLED"}},
        )
        wait_op(FB, op, 180)
        return
    except ApiError as e:
        if e.status == 401:
            raise
        st["authErr1"] = str(e)[:300]
    try:
        retry(
            st,
            "auth",
            lambda: api(
                "PATCH",
                "https://identitytoolkit.googleapis.com/admin/v2/projects/%s/config?updateMask=signIn.email.enabled,signIn.email.passwordRequired" % pid,
                {"signIn": {"email": {"enabled": True, "passwordRequired": True}}},
            ),
            30,
        )
        return
    except ApiError as e:
        if e.status == 401:
            raise
        st["authErr2"] = str(e)[:300]
    st["authManual"] = True
    save(st)


def p_retry(fn, t0, limit=90):
    s, d = time.time(), 3
    while True:
        try:
            return fn()
        except ApiError as e:
            if e.status == 401 or (e.status == 400 and not re.search(r"does not exist|not found|propagat", str(e), re.I)) or time.time() - t0 + d > 150 or time.time() - s + d > limit:
                raise
            time.sleep(d)
            d = min(d + 2, 8)


def push_setup(st):
    t0 = time.time()
    pid = st["projectId"]
    sp = "projects/" + pid
    sa = "tkamul-push@%s.iam.gserviceaccount.com" % pid
    num = str(p_retry(lambda: api("GET", CRM + sp), t0).get("name", "")).split("/")[1]
    if not num.isdigit():
        raise Exception("no project number")
    pool = sp + "/locations/global/workloadIdentityPools/tkamul-staff"

    def mk_sa():
        try:
            api("POST", IAM + sp + "/serviceAccounts", {"accountId": "tkamul-push", "serviceAccount": {"displayName": "Takamul push (send only)", "description": "يرسل إشعارات المدرسة فقط (Firebase Cloud Messaging)"}})
        except ApiError as e:
            if e.status != 409:
                raise

    p_retry(mk_sa, t0)

    def bind_fcm():
        pol = api("POST", CRM + sp + ":getIamPolicy", {"options": {"requestedPolicyVersion": 3}})
        mem, role = "serviceAccount:" + sa, "roles/firebasecloudmessaging.admin"
        b = pol.setdefault("bindings", [])
        x = next((i for i in b if i.get("role") == role and not i.get("condition")), None)
        if x and mem in x.get("members", []):
            return
        if x:
            x.setdefault("members", []).append(mem)
        else:
            b.append({"role": role, "members": [mem]})
        pol["version"] = 3
        api("POST", CRM + sp + ":setIamPolicy", {"policy": pol, "updateMask": "bindings,etag,version"})

    p_retry(bind_fcm, t0)

    def mk_pool():
        try:
            op = api("POST", IAM + sp + "/locations/global/workloadIdentityPools?workloadIdentityPoolId=tkamul-staff", {"displayName": "Takamul staff", "description": "حسابات كادر المدرسة"})
            wait_op(IAM, op, 60)
        except ApiError as e:
            if e.status != 409:
                raise

    p_retry(mk_pool, t0)

    def mk_prov():
        try:
            op = api(
                "POST",
                IAM + pool + "/providers?workloadIdentityPoolProviderId=firebase",
                {
                    "displayName": "Takamul staff login",
                    "attributeMapping": {"google.subject": "assertion.sub"},
                    "attributeCondition": "assertion.firebase.sign_in_provider == 'password'",
                    "oidc": {"issuerUri": "https://securetoken.google.com/" + pid, "allowedAudiences": [pid]},
                },
            )
            wait_op(IAM, op, 60)
        except ApiError as e:
            if e.status != 409:
                raise

    p_retry(mk_prov, t0)
    member = "principalSet://iam.googleapis.com/projects/%s/locations/global/workloadIdentityPools/tkamul-staff/*" % num

    def bind_wif():
        pol = api("POST", IAM + sp + "/serviceAccounts/%s:getIamPolicy" % sa, {})
        role = "roles/iam.workloadIdentityUser"
        b = pol.setdefault("bindings", [])
        x = next((i for i in b if i.get("role") == role and not i.get("condition")), None)
        if x and member in x.get("members", []):
            return
        if x:
            x.setdefault("members", []).append(member)
        else:
            b.append({"role": role, "members": [member]})
        api("POST", IAM + sp + "/serviceAccounts/%s:setIamPolicy" % sa, {"policy": pol})

    p_retry(bind_wif, t0)
    try:
        push_key(st)
    except Exception:
        pass
    aud = "//iam.googleapis.com/projects/%s/locations/global/workloadIdentityPools/tkamul-staff/providers/firebase" % num
    p_retry(
        lambda: api(
            "PATCH",
            FS + sp + "/databases/(default)/documents/config/push",
            {"fields": {"mode": {"stringValue": "wif"}, "sa": {"stringValue": sa}, "aud": {"stringValue": aud}, "at": {"integerValue": str(int(time.time() * 1000))}}},
        ),
        t0,
    )


def push_key(st):
    key = (st.get("cfg") or {}).get("apiKey")
    if not key:
        return
    ak = "https://apikeys.googleapis.com/v2/"
    try:
        n = api("GET", ak + "keys:lookupKey?keyString=" + key)
    except Exception:
        return
    if not n.get("name"):
        return
    r = api("GET", ak + n["name"])
    tg = (r.get("restrictions") or {}).get("apiTargets")
    if not tg:
        return
    have = [t.get("service") for t in tg]
    add = [s for s in ("fcmregistrations.googleapis.com", "firebaseinstallations.googleapis.com") if s not in have]
    if not add:
        return
    rs = dict(r["restrictions"])
    rs["apiTargets"] = tg + [{"service": s} for s in add]
    wait_op(ak, api("PATCH", ak + n["name"] + "?updateMask=restrictions", {"restrictions": rs}), 30)


def s_push(st):
    err = None
    t0 = time.time()
    for a in range(2):
        try:
            note(st, "push", "نجهّز مركز الإشعارات الخاص بالمدرسة… لا تغلق الصفحة.")
            push_setup(st)
            st["push"], st["pushErr"] = "wif", ""
            save(st)
            note(st, "push", "")
            return
        except Exception as e:
            err = e
            st["pushErr"] = str(e)[:300]
            save(st)
            if getattr(e, "status", 0) == 401:
                break
            if a < 1:
                time.sleep(10)
    note(st, "push", "")
    try:
        api(
            "PATCH",
            FS + "projects/%s/databases/(default)/documents/config/push" % st["projectId"],
            {"fields": {"mode": {"stringValue": "center"}, "err": {"stringValue": ("%s %s" % (getattr(err, "status", ""), err))[:500]}, "at": {"integerValue": str(int(time.time() * 1000))}}},
        )
    except Exception:
        pass
    # المدرسة تشتغل بمركز الإشعارات العام، ونكمل
    st["push"] = "center"
    save(st)


# ---------------------------------------------------------------- التسجيل على المنصة (بدون الرجوع لصفحة الإعداد)
CENTER_KEY = "AIzaSyD6BdKnPY5KjdDdOtFPv6OrB6gerhSQa7c"
CENTER_DOCS = FS + "projects/tkamul-center/databases/(default)/documents/"
SCHOOL_ALIAS = {"1"}


def _cj(r):
    try:
        return r.json()
    except Exception:
        return {}


def _cerr(r, what):
    j = _cj(r)
    e = ApiError(r.status_code, j, what)
    return e


def _center_token():
    r = requests.post("https://identitytoolkit.googleapis.com/v1/accounts:signUp?key=" + CENTER_KEY, json={"returnSecureToken": True}, timeout=30)
    if not r.ok:
        raise _cerr(r, "center-anon")
    return r.json()["idToken"]


def _auth_probe(cfg):
    """يرجع '' إذا تسجيل الدخول بالإيميل مفعّل، 'AUTH' إذا مو مفعّل، أو نص خطأ مؤقت."""
    try:
        r = requests.post(
            "https://identitytoolkit.googleapis.com/v1/accounts:signInWithPassword?key=" + cfg["apiKey"],
            json={"email": "tkamul-check@tkamul.app", "password": "x-check-0", "returnSecureToken": False},
            timeout=30,
        )
    except Exception as ex:
        return "net: %s" % ex
    m = str((_cj(r).get("error") or {}).get("message", ""))
    if re.search(r"PASSWORD_LOGIN_DISABLED|OPERATION_NOT_ALLOWED|CONFIGURATION_NOT_FOUND", m):
        return "AUTH"
    if re.search(r"API key not valid|API_KEY", m, re.I):
        return "key: " + m
    return ""


def _fval(v):
    if isinstance(v, bool):
        return {"booleanValue": v}
    if isinstance(v, int):
        return {"integerValue": str(v)}
    if isinstance(v, dict):
        return {"mapValue": {"fields": {k: _fval(x) for k, x in v.items()}}}
    return {"stringValue": str(v)}


def _reserve_code(tok):
    # 19 كانون الأول: beginTransaction على المركز صار يرجع 403 لحسابات المدارس، فالحجز صار بدون معاملة:
    # نقرأ العداد، نلكه أول رقم فارغ، ونكتب العداد بشرط ما تغيّر من وقت القراءة (updateTime)، وإذا تغيّر نعيد.
    h = {"Authorization": "Bearer " + tok}
    for _ in range(8):
        r = requests.get(CENTER_DOCS + "meta/counter", headers=h, timeout=30)
        if r.status_code == 404:
            old, n, pre = None, 1, {"exists": False}
        elif r.ok:
            j = _cj(r)
            old = int(((j.get("fields") or {}).get("n") or {}).get("integerValue") or 1)
            n, pre = old, {"updateTime": j.get("updateTime")}
        else:
            raise _cerr(r, "center-counter")
        for _ in range(50):
            n += 1
            if str(n) in SCHOOL_ALIAS:
                continue
            r = requests.get(CENTER_DOCS + "schools/%d" % n, timeout=30)
            if r.status_code == 404:
                break
            if not r.ok:
                raise _cerr(r, "center-school")
        w = {"update": {"name": "projects/tkamul-center/databases/(default)/documents/meta/counter",
                        "fields": {"n": {"integerValue": str(n)}, "at": {"integerValue": str(int(time.time() * 1000))}}},
             "currentDocument": pre}
        r = requests.post(CENTER_DOCS[:-1] + ":commit", headers=h, json={"writes": [w]}, timeout=30)
        if r.ok:
            return str(n)
        if r.status_code in (400, 409, 412) and re.search(r"FAILED_PRECONDITION|ALREADY_EXISTS|ABORTED|base version", r.text):
            time.sleep(1.5)
            continue
        raise _cerr(r, "center-commit")
    raise ApiError(409, {"error": {"message": "counter busy"}}, "center")


def s_register(st):
    cfg = st["cfg"]
    # فحص سريع: قاعدة البيانات وقواعدها جاهزة، وتسجيل الدخول بالإيميل مفعّل
    t0 = time.time()
    while True:
        a = _auth_probe(cfg)
        if a == "AUTH":
            st["authManual"] = True
            save(st)
            url = acct_url("https://console.firebase.google.com/project/%s/authentication/providers" % st["projectId"])
            raise Fatal(
                "باقي خطوة وحدة: اضغط الرابط، وإذا طلع <b>Get started</b> اضغطه، واختر <b>Email/Password</b> وفعّل أول خيار <b>Enable</b> واضغط <b>Save</b>. "
                "بعدها ارجع هنا واضغط ▶ مرة ثانية."
                '<a href="%s" target="_blank" style="display:block;text-align:center;background:#c9a227;color:#1d2140;font-weight:800;padding:12px;border-radius:12px;margin-top:10px;text-decoration:none">فتح صفحة تسجيل الدخول</a>' % url,
                "auth provider off",
            )
        if not a or time.time() - t0 > 150:
            break
        note(st, "register", "ننتظر جوجل يفعّل مفتاح الاتصال الجديد… لا تغلق الصفحة.")
        time.sleep(8)
    st["authManual"] = False
    note(st, "register", "")

    def go():
        tok = _center_token()
        h = {"Authorization": "Bearer " + tok}
        for _ in range(4):
            code = st.get("regCode")
            if not code:
                code = _reserve_code(tok)
                st["regCode"] = code
                save(st)
            w = {"update": {"name": "projects/tkamul-center/databases/(default)/documents/schools/" + code,
                            "fields": {"cfg": _fval(cfg), "name": {"stringValue": st["name"]}, "at": {"integerValue": str(int(time.time() * 1000))}}},
                 "currentDocument": {"exists": False}}
            r = requests.post(CENTER_DOCS[:-1] + ":commit", headers=h, json={"writes": [w]}, timeout=30)
            if r.ok:
                st["code"] = code
                save(st)
                return
            # الرقم انحجز لمدرسة ثانية؟ نتأكد إذا هي مدرستنا نفسها (محاولة سابقة نجحت)
            g = requests.get(CENTER_DOCS + "schools/" + code, timeout=30)
            if g.ok:
                pid = (((((_cj(g).get("fields") or {}).get("cfg") or {}).get("mapValue") or {}).get("fields") or {}).get("projectId") or {}).get("stringValue")
                if pid == st["projectId"]:
                    st["code"] = code
                    save(st)
                    return
                st["regCode"] = ""
                save(st)
                continue
            raise _cerr(r, "center-register")
        raise ApiError(409, {"error": {"message": "could not register"}}, "center")

    retry(st, "register", go, 120)


RUN = {"project": s_project, "apis": s_apis, "firebase": s_firebase, "db": s_db, "rules": s_rules, "app": s_app, "auth": s_auth, "push": s_push, "register": s_register}


def _esc(t):
    return str(t).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;")


def done_html(st):
    code, name = st["code"], st["name"]
    link = SITE + "?s=" + code
    warn = ""
    if st.get("push") != "wif":
        warn = ('<div style="background:#fff6e0;color:#6b4a00;padding:10px;border-radius:10px;margin-top:10px">'
                "مركز الإشعارات الخاص بالمدرسة ما اكتمل، والمدرسة تشتغل هسه بمركز الإشعارات العام. "
                "حتى نكمّله: اضغط ▶ مرة ثانية بعد دقيقتين.</div>")
    js = (
        "<script>(function(){try{var c=document.createElement('canvas');c.width=1080;c.height=1080;var n=c.getContext('2d');"
        "n.fillStyle='#1e2140';n.fillRect(0,0,1080,1080);n.direction='rtl';n.textAlign='center';"
        "n.fillStyle='#fff';n.font='bold 64px sans-serif';n.fillText(%s,540,220);"
        "n.fillStyle='#c9a227';n.font='bold 48px sans-serif';n.fillText('رقم المدرسة على منصة تكامل',540,340);"
        "n.fillStyle='#fff';n.fillRect(240,400,600,300);n.fillStyle='#2e3a8c';n.font='bold 220px sans-serif';n.fillText(%s,540,630);"
        "n.direction='ltr';n.fillStyle='#fff';n.font='44px sans-serif';n.fillText(%s,540,820);"
        "n.direction='rtl';n.fillStyle='#aab';n.font='36px sans-serif';n.fillText('أعطِ الرقم للكادر التدريسي',540,920);"
        "var u=c.toDataURL('image/png');var i=document.getElementById('tkimg');i.src=u;i.style.display='block';"
        "var a=document.getElementById('tksv');a.href=u;}catch(e){}})();</script>"
    ) % (json.dumps(name), json.dumps(code), json.dumps(link))
    return (
        '<div style="background:#e8f6ee;color:#14532d;padding:12px;border-radius:10px;margin-top:10px;font-size:17px">'
        "<b>تم إنشاء مدرستك ✓</b><br>«%s» جاهزة ومسجّلة على المنصة.</div>" % _esc(name)
        + warn
        + '<div style="margin-top:12px;color:#6b7090">رقم مدرستك:</div>'
        '<div style="font-size:64px;font-weight:900;color:#2e3a8c;text-align:center;letter-spacing:4px;background:#fff;border-radius:14px;padding:6px 0;margin:6px 0">%s</div>' % _esc(code)
        + '<div style="background:#fff6e0;color:#6b4a00;padding:10px;border-radius:10px">'
        "<b>احفظ الرقم هسه.</b> تحتاجه للكادر التدريسي ولأولياء الأمور. اضغط «حفظ صورة الرمز»، أو اضغط على الصورة تحت ضغطة طويلة واختار «حفظ الصورة». وتلكاه بعدين داخل حساب الإدارة بإعدادات المدرسة.</div>"
        '<a id="tksv" download="school-%s.png" href="#" style="display:block;text-align:center;background:#c9a227;color:#1d2140;font-weight:800;font-size:17px;padding:12px;border-radius:12px;margin-top:10px;text-decoration:none">حفظ صورة الرمز</a>' % _esc(code)
        + '<img id="tkimg" alt="" style="display:none;width:100%%;max-width:360px;margin:10px auto;border-radius:12px">'
        + '<a href="%s" target="_blank" style="display:block;text-align:center;background:#2f3a8f;color:#fff;font-weight:800;font-size:18px;padding:14px;border-radius:12px;margin-top:10px;text-decoration:none">افتح مدرستي ←</a>' % _esc(link)
        + '<div style="margin-top:8px;color:#6b7090;font-size:14px">رابط مدرستك: <span dir="ltr">%s</span><br>'
        "الخطوة التالية: «افتح مدرستي» ← «بوابة الإدارة المدرسية»، وأنشئ حساب الإدارة.</div>" % _esc(link)
        + '<div style="font-size:11px;color:#6b7090;direction:ltr;text-align:left;margin-top:6px">%s | %s | %s</div>' % (_esc(st["projectId"]), _esc(code), VER)
        + js
    )


def ask_name(st):
    g = globals()
    nm = ""
    for k in ("اسم_المدرسة", "SCHOOL_NAME", "school_name"):
        v = g.get(k)
        if isinstance(v, str) and v.strip():
            nm = v.strip()
            break
    while len(nm) < 3:
        if nm == "" and st.get("name") and not st.get("code"):
            return st["name"]
        show(st, extra='<div style="background:#fff6e0;color:#6b4a00;padding:12px;border-radius:10px;margin-top:10px">'
             "<b>اكتب اسم المدرسة</b> بالمربع اللي يطلع تحت، واضغط Enter أو زر الإرسال بالكيبورد.</div>")
        try:
            nm = input("اسم المدرسة: ").strip()
        except Exception:
            nm = ""
    return re.sub(r"\s+", " ", nm)[:80]


_DUPW = {"مدرسه", "مدارس", "ثانويه", "اعداديه", "متوسطه", "ابتداييه", "روضه", "بنين", "بنات", "لبنين", "لبنات",
         "مختلطه", "مسائيه", "صباحيه", "نموذجيه", "اهليه", "حكوميه"}


def _ncore(t):
    t = re.sub(r"[\u064B-\u065F\u0670\u0640]", "", str(t or ""))
    for a, b in (("أ", "ا"), ("إ", "ا"), ("آ", "ا"), ("ٱ", "ا"), ("ة", "ه"), ("ى", "ي"), ("ؤ", "و"), ("ئ", "ي")):
        t = t.replace(a, b)
    t = re.sub(r"[^\u0621-\u064Aa-zA-Z0-9]+", " ", t).lower()
    out = []
    for w in t.split():
        if len(w) > 3 and (w.startswith("ال") or w.startswith("لل")):
            w = w[2:]
        if w not in _DUPW:
            out.append(w)
    return out


def _sim(a, b):
    A, B = _ncore(a), _ncore(b)
    if not A or not B:
        return False
    x, y = (A, B) if len(A) <= len(B) else (B, A)
    return all(w in y for w in x) and (len(x) == len(y) or len("".join(x)) >= 4)


def _dup_ok(st):
    """21 كانون الأول: قبل ما نسوي مشروع جديد، نتأكد ماكو مدرسة شغالة على المنصة بنفس الاسم (حتى ما تنسوي نفس المدرسة مرتين)."""
    try:
        g = requests.get(CENTER_DOCS + "schools", params={"pageSize": 500, "mask.fieldPaths": ["name", "deleted"]}, timeout=30)
        if not g.ok:
            return True
        names = []
        for d in (_cj(g).get("documents") or []):
            f = d.get("fields") or {}
            if (f.get("deleted") or {}).get("booleanValue"):
                continue
            nm = (f.get("name") or {}).get("stringValue") or ""
            if _sim(st.get("name", ""), nm):
                names.append(nm)
    except Exception:
        return True
    if not names:
        return True
    show(st, extra='<div style="background:#fff6e0;color:#6b4a00;padding:12px;border-radius:10px;margin-top:10px;font-size:15px">'
         "<b>انتبه: لا تنشئ نفس المدرسة مرتين.</b><br>على المنصة مدرسة مسجّلة باسم %s.<br>"
         "إذا هي مدرستك، لا تنشئ مدرسة جديدة: المدرسة الجديدة تطلع فارغة ومنفصلة، وما بيها طلاب مدرستك ولا الكادر. "
         "ادخل لمدرستك من تطبيق تكامل برقم المدرسة، وإذا ما تعرفه اسأل مدير المدرسة أو مطوّر المنصة.<br><br>"
         "<b>إذا هي مدرسة ثانية</b> اكتب 1 بالمربع تحت واضغط Enter. <b>وإذا هي مدرستك</b> اضغط Enter بدون ما تكتب شي.</div>"
         % " و".join("«%s»" % _esc(n) for n in names[:3]))
    try:
        a = input("مدرسة ثانية؟ اكتب 1: ").strip()
    except Exception:
        a = ""
    if a in ("1", "١"):
        st["dupOk"] = st.get("name", "")
        save(st)
        return True
    show(st, extra='<div style="background:#e8f6ee;color:#14532d;padding:12px;border-radius:10px;margin-top:10px">'
         "تمام، ما انسوّت مدرسة جديدة. ادخل لمدرستك من تطبيق تكامل برقم المدرسة.</div>")
    return False


def main():
    st = load()
    # 16 كانون الأول: لؤي طلب أول ما المدير يضغط ▶ يطلب منه اختيار الحساب مباشرة، قبل أي شي ثاني
    if _creds[0] is None:
        show(st, extra='<div style="background:#e8f0fe;color:#174ea6;padding:12px;border-radius:10px;margin-top:10px;font-size:16px">'
             "<b>اختار حساب Gmail المدرسة</b> من النافذة اللي تطلع هسه، واضغط <b>Allow</b> أو <b>السماح</b>.</div>")
        try:
            token()
        except Fatal as e:
            show(st, extra=f'<div style="background:#fdecea;color:#7d1f16;padding:12px;border-radius:10px;margin-top:10px">{e.ar}</div>')
            return
    typed = ask_name(st) if not st.get("code") else ""
    if st.get("code"):
        # مدرسة سابقة خلصت. إذا انكتب اسم مدرسة ثانية، نبدي مدرسة جديدة، وإلا نرجّع شاشة الرقم.
        g = globals()
        nm = str(g.get("اسم_المدرسة") or g.get("SCHOOL_NAME") or "").strip()
        if nm and re.sub(r"\s+", " ", nm)[:80] != st.get("name"):
            st = {}
            typed = re.sub(r"\s+", " ", nm)[:80]
    if not st.get("code"):
        st["name"] = typed or st.get("name", "")
    st.setdefault("done", [])
    if not st.get("projectId") and not st.get("code") and st.get("name") and st.get("dupOk") != st.get("name"):
        if not _dup_ok(st):
            return
    if st.get("push") == "center" and "push" in st["done"]:
        st["done"].remove("push")
    show(st, "project")
    token()
    if st.get("projectId"):
        try:
            api("GET", CRM + "projects/" + st["projectId"], qp=False)
        except ApiError as e:
            if e.status in (403, 404):
                st = {"done": [], "name": st.get("name", "")}
    for k, _ in STEPS:
        if k in st["done"]:
            if st.get("projectId"):
                QP["pid"] = st["projectId"]
            continue
        if k == "register" and st.get("code"):
            st["done"].append(k)
            continue
        show(st, k)
        try:
            RUN[k](st)
        except Fatal as e:
            save(st)
            show(st, bad=k, extra=f'<div style="background:#fdecea;color:#7d1f16;padding:12px;border-radius:10px;margin-top:10px">{e.ar}</div>'
                 f'<div style="font-size:11px;color:#6b7090;direction:ltr;text-align:left;word-break:break-all;margin-top:6px">{k} | {VER} | {st.get("projectId","")} | {e.tech[:400]}</div>')
            return
        except Exception as e:
            save(st)
            tech = getattr(e, "text", "") or str(e)
            show(st, bad=k, extra='<div style="background:#fdecea;color:#7d1f16;padding:12px;border-radius:10px;margin-top:10px">'
                 "صار خطأ بهذه الخطوة. اضغط ▶ مرة ثانية، والعمل يكمل من نفس الخطوة بدون ما يعيد اللي خلص. إذا تكرر، صوّر الشاشة وأرسلها لمطوّر المنصة.</div>"
                 f'<div style="font-size:11px;color:#6b7090;direction:ltr;text-align:left;word-break:break-all;margin-top:6px">{k} | {VER} | {st.get("projectId","")} | {getattr(e,"status","")} | {tech[:500]}</div>')
            return
        if k == "project":
            QP["pid"] = st["projectId"]
        st["done"].append(k)
        save(st)
    show(st, extra=done_html(st))


main()
