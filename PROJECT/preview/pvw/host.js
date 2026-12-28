
/* 宿主分頁切換：真實 dashboard 用 switchView()（數百行、含各分頁初始化）。
   這裡只做它在 shell 契約上的那一小部分 —— 換 .view 的 active 與 .tab 的
   active/hash —— 讓預覽可以驗收「回到宿主」的行為，不是重寫一份 dashboard。 */
(function () {
  function activate(view, push) {
    var target = document.getElementById('view-' + view);
    if (!target) return;
    document.querySelectorAll('.view').forEach(function (node) {
      node.classList.toggle('active', node === target);
    });
    document.querySelectorAll('.tab[data-view]').forEach(function (node) {
      node.classList.toggle('active', node.dataset.view === view);
    });
    if (push && location.hash !== '#' + view) history.pushState(null, '', '#' + view);
  }
  document.addEventListener('click', function (event) {
    var tab = event.target.closest && event.target.closest('.tab[data-view]');
    if (!tab) return;
    activate(tab.dataset.view, true);
  });
  var initial = (location.hash || '').replace('#', '');
  if (initial) activate(initial, false);
  function syncFromHash() {
    var view = (location.hash || '').replace('#', '');
    if (view) activate(view, false);
  }
  window.addEventListener('popstate', syncFromHash);
  /* 側欄是 <a href="/admin#accounts">，點擊只會換 hash 不會有 popstate；
     真實 dashboard 自己監聽 hash，這裡補上同語義的最小版本。 */
  window.addEventListener('hashchange', syncFromHash);
})();
