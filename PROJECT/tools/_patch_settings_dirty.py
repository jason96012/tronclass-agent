#!/usr/bin/env python3
"""把 settings 的 PAGE_JS_POST 寫進 migrate_shell_page.py（一次性工具腳本）。"""
import pathlib

HELPER = r'''
    /* SETTINGS_DIRTY_V1：個人設定是「每張卡片各自儲存」的頁面。
       只有含儲存鈕的卡片（semesterApply／gsApply／digestSave／penTestApply／
       seoSubmit）在按下儲存前才有未儲存變更；主題、字級那類即時套用的控制項
       不該觸發離頁詢問（它們已寫進 localStorage，離開也不會掉資料）。
       儲存成功以卡片自己的訊息節點（*Msg，class 帶 ok／good）為準，
       失敗（bad）時維持 dirty，使用者才不會以為存好了。 */
    const SAVE_SELECTOR = '#semesterApply,#gsApply,#digestSave,#penTestApply,#seoSubmit';
    const MSG_SELECTOR = '[id$="Msg"]';
    let settingsDirtyFlag = false;
    function markSettingsDirty(event) {
      const el = event.target;
      if (!el || !el.closest) return;
      const sec = el.closest('section');
      if (!sec || !sec.querySelector(SAVE_SELECTOR)) return;
      settingsDirtyFlag = true;
    }
    function settingsSavedWatched(mutations) {
      for (const m of mutations) {
        const node = m.target;
        const host = node.nodeType === 1 ? node : node.parentElement;
        if (!host || !host.closest || !host.closest(MSG_SELECTOR)) continue;
        if (/(^|\s)(ok|good)(\s|$)/.test(host.className || '')) {
          settingsDirtyFlag = false;
          return;
        }
      }
    }
    const settingsObserver = new MutationObserver(settingsSavedWatched);
    settingsObserver.observe(root, {
      subtree: true, attributes: true, attributeFilter: ['class'],
      childList: true, characterData: true,
    });
    root.addEventListener('input', markSettingsDirty, { signal });
    root.addEventListener('change', markSettingsDirty, { signal });
    const settingsDirty = () => settingsDirtyFlag;
'''

PAGE_JS_POST_BLOCK = '''PAGE_JS_POST = {
    "settings": [
        # 1) 生命週期：真的回報「未儲存變更」
        ("      dirty() { return false; },",
         "      dirty() { return settingsDirty(); },"),
        # 2) dirty 追蹤 + 儲存成功觀察者（插在 clearLifecycle 之後，同一 scope）
        ("    function clearLifecycle() { /* 由各頁補上（timer／observer） */ }",
         "    function clearLifecycle() { /* 由各頁補上（timer／observer） */ }"
         + _SETTINGS_HELPER),
        # 3) dispose 要把 observer 一起收掉（避免卸載後還在監聽）
        ("      dispose() { disposed = true; clearLifecycle(); },",
         "      dispose() {\\n"
         "        disposed = true;\\n"
         "        settingsDirtyFlag = false;\\n"
         "        settingsObserver.disconnect();\\n"
         "        clearLifecycle();\\n"
         "      },"),
    ],
}


'''


def main() -> int:
    p = pathlib.Path(__file__).with_name("migrate_shell_page.py")
    s = p.read_text()
    if '"settings": [' in s.split("PAGE_HTML_POST = {")[0]:
        print("settings 的 PAGE_JS_POST 已存在，中止")
        return 1
    block = PAGE_JS_POST_BLOCK.replace("_SETTINGS_HELPER", repr(HELPER))
    # 只取出 "settings": [ ... ], 這一段
    i = block.index('    "settings": [')
    j = block.index("    ],\n}", i) + len("    ],\n")
    block_entries = block[i:j]
    # 插進既有的 PAGE_JS_POST 開頭
    s = s.replace("PAGE_JS_POST = {\n", "PAGE_JS_POST = {\n" + block_entries, 1)
    p.write_text(s)
    print("PAGE_JS_POST 已插入")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
