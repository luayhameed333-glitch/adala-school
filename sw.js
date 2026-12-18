/* تكامل — عامل الخدمة v6: المنصة تفتح فوراً من النسخة المحفوظة بالموبايل، والنسخة الجديدة تنزل بالخلفية (تشتغل بالفتحة الجاية أو بزر «تحديث»). */
const CACHE="adala-v6",
  ROOT=new URL("./",self.location).href,
  SHELL_KEY=new URL("./index.html",self.location).href,
  ROOT_PATH=new URL(ROOT).pathname,
  FONTS=["fonts/tajawal-400.woff2","fonts/tajawal-500.woff2","fonts/tajawal-700.woff2","fonts/tajawal-800.woff2","fonts/amiri-700.woff2"],
  STATIC=["./manifest.webmanifest","./icon-192.png","./icon-512.png"].concat(FONTS.map(f=>"./"+f));
function okShell(r,txt){return r&&r.ok&&(!r.type||r.type==="basic"||r.type==="default")&&/text\/html/i.test(r.headers.get("content-type")||"text/html")&&txt.length>200000&&txt.slice(-400).indexOf("</html>")>=0}
function hashOf(s){let h=2166136261;for(let i=0;i<s.length;i++){h^=s.charCodeAt(i);h=Math.imul(h,16777619)}return (h>>>0).toString(36)+"."+s.length}
async function putShell(c,r,txt){const h=new Headers(r.headers);h.set("content-type","text/html; charset=utf-8");h.delete("content-length");h.delete("content-encoding");h.set("x-tk-h",hashOf(txt));await c.put(SHELL_KEY,new Response(txt,{status:200,statusText:"OK",headers:h}))}
let shellBusy=null;
function refreshShell(notify){
  if(shellBusy)return shellBusy;
  shellBusy=(async()=>{const c=await caches.open(CACHE),old=await c.match(SHELL_KEY);
    const r=await fetch(ROOT,{cache:"no-cache",credentials:"same-origin"});
    const txt=await r.clone().text();
    if(!okShell(r,txt))return old||r;
    const changed=!old||old.headers.get("x-tk-h")!==hashOf(txt);
    if(changed){await putShell(c,r,txt);if(old&&notify){const ws=await self.clients.matchAll({type:"window"});ws.forEach(w=>{try{w.postMessage({tk:"upd"})}catch(e){}})}}
    return changed?await c.match(SHELL_KEY):old;
  })().finally(()=>{shellBusy=null});
  return shellBusy;
}
self.addEventListener("install",t=>{t.waitUntil((async()=>{const c=await caches.open(CACHE);
  /* مكتبات Firebase المحفوظة من النسخة السابقة تنتقل كما هي حتى ما تنزل من جديد */
  try{for(const k of await caches.keys()){if(k===CACHE||k==="tk-plan"||!/^adala-/.test(k))continue;const o=await caches.open(k);for(const q of await o.keys()){if(/gstatic\.com|cdnjs\.cloudflare\.com/.test(q.url)){const m=await o.match(q);if(m)await c.put(q,m)}}}}catch(e){}
  await c.addAll(STATIC);
  await refreshShell(false);
  if(!await c.match(SHELL_KEY))throw new Error("shell");
  await self.skipWaiting();
})())});
self.addEventListener("activate",t=>{t.waitUntil(caches.keys().then(t=>Promise.all(t.filter(t=>t!==CACHE&&t!=="tk-plan").map(t=>caches.delete(t)))).then(()=>self.clients.claim()).then(()=>self.clients.matchAll({type:"window"})).then(t=>Promise.all(t.map(t=>t.navigate(t.url).catch(()=>{})))).catch(()=>{}))});
function swr(t,e){return caches.match(e).then(h=>{const n=fetch(e).then(r=>{if(r&&r.ok){const x=r.clone();caches.open(CACHE).then(c=>c.put(e,x))}return r}).catch(()=>h);if(h){t.waitUntil(n.then(()=>{},()=>{}));return h}return n})}
function netFirst(e,fb){return fetch(e).then(r=>{if(r&&r.ok){const x=r.clone();caches.open(CACHE).then(c=>c.put(e,x))}return r}).catch(()=>caches.match(e).then(h=>h||(fb?caches.open(CACHE).then(c=>c.match(SHELL_KEY)):void 0)).then(h=>h||Response.error()))}
self.addEventListener("fetch",t=>{const e=t.request;if("GET"!==e.method)return;const n=new URL(e.url);
  if(e.headers.has("range")||/\.(mp4|webm|apk)$/i.test(n.pathname))return;
  if(/googleapis\.com$|firebaseio\.com$/.test(n.hostname)&&!n.hostname.startsWith("fonts."))return;
  const same=n.origin===location.origin;
  /* واجهة المنصة نفسها (/ أو index.html بأي رابط ?s= ?tl= ?code=…): من النسخة المحفوظة فوراً، والتحديث بالخلفية */
  if(e.mode==="navigate"&&same&&(n.pathname===ROOT_PATH||n.pathname===ROOT_PATH+"index.html")){
    t.respondWith((async()=>{const h=await (await caches.open(CACHE)).match(SHELL_KEY);
      /* التحديث يبدأ بعد 3 ثواني حتى ما يزاحم تحميل بيانات المدرسة بالنت الضعيف */
      if(h){t.waitUntil(new Promise(z=>setTimeout(z,3000)).then(()=>refreshShell(true)).catch(()=>{}));return h}
      try{const r=await refreshShell(false);if(r)return r.redirected?new Response(await r.blob(),{status:r.status,headers:r.headers}):r}catch(x){}
      return fetch(e).catch(()=>Response.error())})());return}
  if(e.mode==="navigate"){t.respondWith(netFirst(e,same));return}
  /* مكتبات بإصدار ثابت بالرابط (Firebase 10.12.2، jsQR 1.4.0…) ما تتغير: من المحفوظ مباشرة بدون تنزيل بالخلفية بكل فتحة */
  if(!same){if(/gstatic\.com$|cdnjs\.cloudflare\.com$/.test(n.hostname)&&/\/\d+\.\d+\.\d+\//.test(n.pathname))t.respondWith(caches.match(e).then(h=>h||fetch(e).then(r=>{if(r&&r.ok){const x=r.clone();caches.open(CACHE).then(c=>c.put(e,x))}return r})));else if(/gstatic\.com|cdnjs\.cloudflare\.com|fonts\.googleapis\.com/.test(n.hostname))t.respondWith(swr(t,e));return}
  /* طلب يريد النسخة الحية صراحةً (مثل فحص بوابة المطور) */
  if(e.cache==="no-store"||e.cache==="reload"||e.cache==="no-cache"){t.respondWith(netFirst(e,false));return}
  if(/\/fonts\/[^/]+\.woff2$|\/jsqr\.js$/.test(n.pathname)){t.respondWith(caches.match(e).then(h=>h||fetch(e).then(r=>{if(r&&r.ok){const x=r.clone();caches.open(CACHE).then(c=>c.put(e,x))}return r})));return}
  if(/\.(png|jpe?g|webp|svg|ico|gif|webmanifest)$/i.test(n.pathname)){t.respondWith(swr(t,e));return}
  t.respondWith(netFirst(e,false))});
self.addEventListener("push",t=>{let e={};try{const n=t.data?t.data.json():{};e=Object.assign({},n.notification||{},n.data||{})}catch(n){e={body:t.data?t.data.text():""}}const n=e.title||"ثانوية العدالة للبنين";t.waitUntil(self.registration.showNotification(n,{body:e.body||"",icon:"icon-192.png",dir:"rtl",lang:"ar",tag:e.tag||void 0,renotify:!!e.tag,data:{url:e.url||"./"}}))}),self.addEventListener("notificationclick",t=>{t.notification.close();const R=new URL("./",self.location).href,e=(function(){const u=new URL(t.notification.data&&t.notification.data.url||"./",R);u.searchParams.set("nf","1");return u.href})();t.waitUntil(self.clients.matchAll({type:"window",includeUncontrolled:!0}).then(t=>{for(const n of t)if(n.url.startsWith(R)&&"focus"in n)return n.navigate(e).catch(()=>{}),n.focus();return self.clients.openWindow(e)}))});
/* مذكرة المدرس: تذكير قبل الموعد بيوم عبر المزامنة الدورية (إذا سمح نظام الهاتف) */
self.addEventListener("periodicsync",t=>{if(t.tag!=="tk-plan")return;t.waitUntil((async()=>{try{const c=await caches.open("tk-plan"),u=new URL("__tk_plan.json",self.registration.scope).href,r=await c.match(u);if(!r)return;const o=await r.json(),its=o.items||[],sent=o.sent||{},d=new Date,iso=x=>{const y=new Date(x.getTime()-x.getTimezoneOffset()*6e4);return y.toISOString().slice(0,10)},t0=iso(d),t1=iso(new Date(d.getTime()+864e5));let ch=0;for(const i of its){let w="";if(i.d===t1)w="غداً";else if(i.d===t0&&d.getHours()<12)w="اليوم";if(!w)continue;const k=i.id+"@"+i.d+"@"+w;if(sent[k])continue;sent[k]=Date.now();ch=1;await self.registration.showNotification("تذكير من مذكرتي: "+w,{body:i.title+"\n"+(i.body||""),icon:"icon-192.png",dir:"rtl",lang:"ar",tag:"tkp-"+i.id,data:{url:"./"}})}if(ch){const lim=Date.now()-1296e6;for(const k in sent)if(sent[k]<lim)delete sent[k];await c.put(u,new Response(JSON.stringify({items:its,sent}),{headers:{"content-type":"application/json"}}))}}catch(e){}})())});
