
/* 只用 TronclassWorkspace 的公開 API 觀察狀態，不碰任何內部變數。 */
(function () {
  var out = {
    route: document.getElementById('pvw-route'),
    mounted: document.getElementById('pvw-mounted'),
    url: document.getElementById('pvw-url'),
    dirty: document.getElementById('pvw-dirty'),
    count: document.getElementById('pvw-count'),
  };
  function render() {
    var api = window.TronclassWorkspace;
    if (!api) return;
    var current = api.current && api.current();
    out.route.textContent = current ? current.id : '—';
    out.mounted.textContent = (api.mounted && api.mounted()) || '（宿主）';
    out.url.textContent = location.pathname + location.hash;
    var view = document.querySelector('.view.active:not([hidden])');
    var tab = document.querySelector('.tab.active, .tab[data-view].active');
    out.dirty.textContent = current && current.dirty ? 'dirty' : 'clean';
    out.count.textContent = String(
      (document.querySelectorAll('aside.pvw-side a[aria-current]').length || 0)
    );
    void view; void tab;
  }
  /* 沙箱環境（origin 為 null）下，瀏覽器不允許解析同源網址、也不允許改寫
     history，控制器依設計不會啟動。與其讓驗收者以為壞了，不如直接講清楚。 */
  var sandboxed = (location.origin === 'null' || !window.TronclassWorkspace);
  function sandboxNotice() {
    if (!sandboxed) return;
    var box = document.createElement('p');
    box.className = 'pvw-note';
    box.setAttribute('data-preview-only', 'sandbox-notice');
    var tag = document.createElement('span');
    tag.className = 'tag';
    tag.textContent = 'SANDBOX';
    var text = document.createElement('span');
    text.textContent =
      '這個頁面被以 sandbox 開啟（origin = null）或沒有連到 fixture 伺服器，' +
      '因此導覽控制器不會啟動 —— 這是設計上的正確行為，不是壞掉。' +
      '請在有瀏覽器的機器上：python3 tools/build_navigation_preview.py，' +
      '再 python3 tools/preview_server.py，然後開 http://localhost:8787/ 。';
    box.append(tag, text);
    document.body.prepend(box);
  }
  sandboxNotice();

  function tick() { render(); }
  window.addEventListener('popstate', tick);
  document.addEventListener('click', function () { setTimeout(tick, 30); }, true);
  setInterval(tick, 400);
  tick();
})();
