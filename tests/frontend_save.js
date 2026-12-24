// Runs the page's own save for each settings card, made a panel's own with nothing set in the profile.
// Prints {card id: the settings it sends}. Used by test_frontend_save.py.
const fs = require("fs");
const vm = require("vm");

const context = vm.createContext({
  HTMLElement: class {},
  customElements: { get: () => undefined, define: () => {} },
  console: { info: () => {} },
});
const source = fs.readFileSync(process.argv[2], "utf8");
const { CARDS, Editor } = vm.runInContext(`${source}\n;({ CARDS, Editor: NSPanelEasyEditor });`, context);

(async () => {
  const sent = {};
  for (const card of CARDS) {
    const editor = new Editor();
    Object.assign(editor, { _mode: "panel", _id: "x", _draft: {}, _base: {}, _baseOwn: new Set(), _own: new Set(card.keys) });
    editor._refresh = editor._render = editor._schedulePreview = () => {};
    editor._main = { _t: (key, vars) => `${key} ${vars?.error ?? ""}`, _toast: (text) => (editor.toast = text) };
    editor._ws = async (msg) => {
      sent[card.id] = msg.set;
      return { effective: msg.set, overrides: msg.set };
    };
    await editor._save();
    if (!editor.toast.startsWith("saved_panel")) throw new Error(`${card.id}: ${editor.toast}`);
  }
  process.stdout.write(JSON.stringify(sent));
})();
