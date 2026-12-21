(function () {
  if (window.__tkApk) return;
  window.__tkApk = 1;
  try { sessionStorage.setItem('tk_in_apk', '1'); } catch (e) {}
  var B = window.TkAndroid;
  if (!B) return;

  function toData(blob) {
    return new Promise(function (res, rej) {
      var r = new FileReader();
      r.onload = function () { res(String(r.result)); };
      r.onerror = function () { rej(r.error); };
      r.readAsDataURL(blob);
    });
  }

  function saveUrl(href, name) {
    return fetch(href).then(function (r) { return r.blob(); }).then(function (b) {
      return toData(b).then(function (d) { B.save(name || 'file', b.type || '', d); });
    }).catch(function () {});
  }
  window.__tkSaveUrl = saveUrl;

  try {
    navigator.canShare = function (d) {
      return !!d && (!!(d.files && d.files.length) || !!d.text || !!d.url || !!d.title);
    };
    navigator.share = function (d) {
      d = d || {};
      var files = d.files ? Array.prototype.slice.call(d.files) : [];
      return Promise.all(files.map(function (f) {
        return toData(f).then(function (u) { return { name: f.name || 'file', type: f.type || '', data: u }; });
      })).then(function (list) {
        B.share(JSON.stringify({ title: d.title || '', text: d.text || '', url: d.url || '', files: list }));
      });
    };
  } catch (e) {}

  try {
    window.print = function () { try { B.print(document.title || ''); } catch (e) {} };
  } catch (e) {}

  function isLocal(h) { return h.indexOf('blob:') === 0 || h.indexOf('data:') === 0; }

  var origClick = HTMLAnchorElement.prototype.click;
  HTMLAnchorElement.prototype.click = function () {
    var h = this.href || '';
    if (isLocal(h) && this.hasAttribute('download')) {
      saveUrl(h, this.getAttribute('download') || 'file');
      return;
    }
    return origClick.apply(this, arguments);
  };

  document.addEventListener('click', function (e) {
    var t = e.target;
    var a = t && t.closest ? t.closest('a[download]') : null;
    if (!a) return;
    var h = a.href || '';
    if (isLocal(h)) {
      e.preventDefault();
      saveUrl(h, a.getAttribute('download') || 'file');
    }
  }, true);
})();
