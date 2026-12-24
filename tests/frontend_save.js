// Runs the page's own save of a panel. Each case on stdin is what the page loaded ("profile", "overrides", "general")
// and which card becomes the panel's own ("own") or which fields change ("change"); prints the settings it sends.
// Used by test_frontend_save.py.
const fs = require("fs");
const vm = require("vm");

const context = vm.createContext({
  HTMLElement: class {},
  customElements: { get: () => undefined, define: () => {} },
  console: { info: () => {} },
  clearTimeout,
  setTimeout: () => 0,
  setInterval: () => 0,
});
const source = fs.readFileSync(process.argv[2], "utf8");
const { CARDS, Editor } = vm.runInContext(`${source}\n;({ CARDS, Editor: NSPanelEasyEditor });`, context);

const run = async ({ profile = {}, overrides = {}, general = [], own, change = {} }) => {
  let sent = null;
  const answers = {
    "nspanel_easy/profiles": { profiles: [] },
    "nspanel_easy/page/settings": { custom_roomcontrol: general },
    "nspanel_easy/panel/get": { profile, overrides, effective: { ...profile, ...overrides } },
  };
  const editor = new Editor();
  let toast = "";
  Object.assign(editor, { _mode: "panel", _id: "x", _pv: {}, _render: () => {}, _refresh: () => {} });
  editor._main = { _t: (key, vars) => `${key} ${vars?.error ?? ""}`, _toast: (text) => (toast = text) };
  editor._ws = async (msg) => {
    if (answers[msg.type]) return answers[msg.type];
    sent = msg.set;
    return { profile, overrides: { ...overrides, ...sent }, effective: { ...profile, ...overrides, ...sent } };
  };
  await editor._load();
  if (editor._error) throw new Error(editor._error);
  for (const key of CARDS.find((c) => c.id === own)?.keys || []) editor._own.add(key);
  for (const [key, values] of Object.entries(change)) {
    const field = CARDS.flatMap((c) => c.fields).find((f) => f.key === key);
    for (const value of values) field.set(editor._draft, value);
  }
  await editor._save();
  if (!toast.startsWith("saved_panel")) throw new Error(toast);
  return sent;
};

(async () => {
  const cases = JSON.parse(fs.readFileSync(0, "utf8"));
  const results = [];
  for (const item of cases || CARDS.map((card) => ({ own: card.id }))) results.push(await run(item));
  process.stdout.write(JSON.stringify(results));
})();
