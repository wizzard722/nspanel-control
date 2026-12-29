// Drives the page's own code of the screen for the custom firmware (ADR 0045) without a browser: what taps on places
// make of the settings. Used by test_frontend_screen.py.
const assert = require("node:assert/strict");
const fs = require("fs");
const vm = require("vm");

const context = vm.createContext({ HTMLElement: class {}, customElements: { get: () => undefined, define: () => {} }, console: { info: () => {} }, clearTimeout, setTimeout: () => 0 });
const Editor = vm.runInContext(`${fs.readFileSync(process.argv[2], "utf8")}\n;NSPanelEasyEditor`, context);
const plain = (v) => JSON.parse(JSON.stringify(v)); // out of the other context

const PARTS = {
  rooms: 1,
  parts: [
    {
      part: "room", title: "Kantoor", pages: [1], left_out: 0,
      items: [
        { key: "light:", hidden: false, name: "Lampen", tile: { entity: "light.all", name: "" } },
        { key: "switch:_dim", hidden: false, name: "Dim", tile: { entity: "switch.dim", name: "Dim" } },
        { key: "switch:gone", hidden: false, away: true },
        { key: "switch:_manual", hidden: true, name: "Overnemen", tile: { entity: "switch.manual", name: "Overnemen" } },
      ],
    },
    { part: "house", title: "Huis", pages: [2], left_out: 0, items: [{ key: "switch:vacation", hidden: false, name: "Vakantie", tile: { entity: "switch.vacation", name: "Vakantie", confirm: true } }] },
  ],
};
const open = (profile = {}, overrides = {}, rc = { rooms: 1, parts: [] }) => {
  const e = new Editor();
  const effective = { ...profile, ...overrides };
  e._main = { _panels: [{ entry_id: "x", profile_id: "p", custom: true, area_id: "a" }], _panelById: () => ({}), _versions: () => "", _t: (k) => k, _toast: (t) => (e.toast = t) };
  Object.assign(e, { _mode: "panel", _id: "x", _page: "home", _part: 0, _slot: null, _open: new Set(), _pvFirmware: null, _query: "", _scope: "panel", _rc: rc, _profiles: [] });
  Object.assign(e, { _hass: { states: {}, entities: {}, devices: {}, areas: {}, user: { is_admin: true } }, _data: { profile_id: "p", profile, overrides }, _base: plain(effective), _draft: plain(effective) });
  Object.assign(e, { _baseOwn: new Set(Object.keys(overrides)), _own: new Set(Object.keys(overrides)), _paint: () => {}, _render: () => {}, _refresh: () => e._touch(), _schedulePreview: () => {} });
  return e;
};
const buttons = (e, n = 1) => plain(e._draft.button_pages[n - 1].buttons).map((b) => b.entity ?? null);

// Choosing: the place is filled and the next empty one is up; a gap stays a gap
let e = open();
e._addPage("b");
assert.equal(e._page, "b1");
e._putItem("light.a");
assert.equal(e._slot, 1);
e._slot = 7;
e._putItem("light.b");
assert.deepEqual(buttons(e), ["light.a", null, null, null, null, null, null, "light.b"]);
assert.deepEqual([...e._own], ["button_pages"]);

// Choosing one that is on the page already moves it; moving swaps; the last place emptied is trimmed
e._slot = 1;
e._putItem("light.b");
assert.deepEqual(buttons(e), ["light.a", "light.b"]);
e._moveItem(0, 1);
assert.deepEqual(buttons(e), ["light.b", "light.a"]);
e._moveItem(0, 6);
assert.deepEqual([buttons(e), e._part], [[null, "light.a", null, null, null, null, "light.b"], 1]);
e._removeItem(6);
e._removeItem(1);
assert.deepEqual(buttons(e), []);
assert.equal(e._pageNow().id, "b1"); // the emptied page stays in sight

// Pages: a second one, and the first away
e._addPage("b");
e._putItem("light.c");
e._openPage("b1");
e._dropPage();
assert.deepEqual([e._ownPages("b"), buttons(e)], [1, ["light.c"]]);
for (const id of ["timer", "stopwatch", "wakeups"]) e._addPage(id);
assert.deepEqual(plain(e._pageList().map((p) => p.id)), ["home", "b1", "timer", "stopwatch", "wakeups"]);
e._openPage("timer");
e._dropPage();
assert.equal(e._draft.custom_timer, false);

// The weather page is there by itself, as soon as there is weather, until it is removed
e = open();
e._hass.states["weather.home"] = {};
assert.deepEqual(plain(e._pageList().map((p) => p.id)), ["home", "weather"]);
e._openPage("weather");
e._dropPage();
assert.deepEqual([e._draft.custom_weather, e._pageList().length, [...e._own]], [false, 1, ["custom_weather"]]);
e._addPage("weather");
assert.equal(e._pageNow().id, "weather");

// The utilities page is only there for who uses it already; removing it keeps its values
e = open({ utilities: { enabled: true, groups: { grid: { value1: "sensor.a" } } } });
e._openPage("utilities");
e._dropPage();
assert.deepEqual(plain([e._draft.utilities, e._pageList().length]), [{ enabled: false, groups: { grid: { value1: "sensor.a" } } }, 1]);

// The buttons under the screen: tapped in the drawing on any page; the bars have a way back for who switched them off
const X = (name) => vm.runInContext(name, context);
e = open({ hardware: { bars_pages: ["qrcode"], left: { entity: "light.a", name: "Bureau" } }, relay1_entity: "switch.r1" });
assert.ok(/data-v="left"[^>]*><b>Bureau<.*data-v="right"[^>]*><b>/s.test(e._xStage()));
const sideOf = (slot, page = "home") => ((e._page = page), (e._slot = slot), e._xSide());
const { bars } = X("X_HARDWARE");
assert.ok(!bars.get(e._draft) && sideOf("left").includes('data-xf="hw:bars"'));
bars.set(e._draft, true);
assert.deepEqual(plain(e._draft.hardware.bars_pages), ["home", "qrcode"]);
assert.ok(!sideOf("left").includes('data-xf="hw:bars"'));

// Fields the custom firmware has no use for are only there while they have a value
const fieldOf = (card, key) => X(`"${card}:" + CARDS.find((c) => c.id === "${card}").fields.findIndex((f) => f.key === "${key}")`);
assert.ok(sideOf("left").includes(fieldOf("panel_parts", "relay1_entity")) && !sideOf("right").includes("panel_parts:"));
assert.ok(!sideOf(null, "climate").includes(fieldOf("custom", "custom_thermostat_relay")));
e._draft.custom_thermostat_relay = 1;
assert.ok(sideOf(null, "climate").includes(fieldOf("custom", "custom_thermostat_relay")));
const extra = (button) => ((e._draft.hardware.left = button), ["state_entity", "hold_select", "double_click_action"].filter((k) => sideOf("left").includes(`left:${k}"`)));
const ACTIONS = [{ action: "light.toggle" }];
assert.deepEqual(extra({ entity: "light.a" }), []);
assert.deepEqual(extra({ state_entity: "light.b", double_click_action: ACTIONS }), ["state_entity", "double_click_action"]);
assert.deepEqual(extra({ hold_select: "custom", hold_action: ACTIONS }), []);
assert.deepEqual(extra({ hold_select: "custom" }), ["hold_select"]);
assert.deepEqual(extra({ hold_action: ACTIONS }), ["hold_select"]);

// "On hold" follows the own actions; a stored choice that says something else stays as it is
const edit = (before, key, value) => {
  const s = { hardware: { left: before } };
  X("keyField")("left", key).set(s, value);
  return plain(s.hardware.left);
};
assert.deepEqual(edit(undefined, "entity", "light.a"), { entity: "light.a" });
assert.deepEqual(edit({}, "hold_action", ACTIONS), { hold_action: ACTIONS, hold_select: "custom" });
assert.deepEqual(edit({ hold_select: "custom", hold_action: ACTIONS }, "hold_action", []), {});
assert.deepEqual(edit({ hold_select: "custom" }, "name", "A"), { hold_select: "custom", name: "A" });

// Every setting is on the screen once, whatever is tapped
e = open({ button_pages: [{ buttons: [{ entity: "light.a" }] }] });
const whole = [...e._renderCustom("").matchAll(/data-field="([^"]+)"/g)].map((m) => m[1]);
assert.equal(new Set(whole).size, whole.length);
for (const slot of ["left", "right", "in", "qr", "alarm", "chips", null])
  for (const [, field] of sideOf(slot).matchAll(/data-field="([^"]+)"/g)) assert.ok(!whole.includes(field), field);

// Home: what is put on a place stays there, gaps too; the indoor temperature has a place like the values
const shown = (e) => plain(e._items()).map((i) => (i?.indoor ? "in" : (i?.entity ?? null)));
e = open({ home_values: [{ entity: "sensor.a", graph: true }, { entity: "sensor.b" }] });
assert.deepEqual(shown(e), ["in", "sensor.a", "sensor.b", null, null]);
e._moveItem(1, 4);
assert.deepEqual(shown(e), ["in", null, "sensor.b", null, "sensor.a"]);
assert.deepEqual(plain(e._draft.home_values), [{ entity: "sensor.b" }, { entity: "sensor.a", graph: true }]);
assert.deepEqual(plain(e._draft.custom_home_places), [0, -1, 1, -1, 2]);
assert.deepEqual([...e._xStage().matchAll(/class="x-place empty[^>]*data-v="(\d)"/g)].map((m) => m[1]), ["1", "3"]);
e._slot = 3;
e._putItem("sensor.c");
assert.deepEqual(shown(e), ["in", null, "sensor.b", "sensor.c", "sensor.a"]);
e._removeItem(2);
assert.deepEqual([shown(e), e._slot], [["in", null, null, "sensor.c", "sensor.a"], 2]);
e._removeItem(0);
assert.equal(e._draft.show_indoor_temp, false);
for (const entity of ["sensor.d", "sensor.e", "sensor.f"]) {
  e._slot = e._items().indexOf(null);
  e._putItem(entity);
}
assert.deepEqual(shown(e), ["sensor.d", "sensor.e", "sensor.f", "sensor.c", "sensor.a"]);
assert.equal(e._slot, null); // full
// A value that went away elsewhere leaves its place empty, a new one takes the first free place
e._draft.home_values = [{ entity: "sensor.x" }];
e._draft.custom_home_places = [-1, 3, 7];
assert.deepEqual(shown(e), ["sensor.x", null, null, null, null]);

// RoomControl's page: moving and hiding is stored by key, with the keys that are away
e = open({}, {}, PARTS);
e._openPage("room0");
assert.deepEqual(plain(e._pageList().map((p) => p.id)), ["home", "room0", "house0"]);
e._moveItem(0, 1);
assert.deepEqual(plain(e._draft.custom_roomcontrol_layout), { hidden: [], order: { room: ["switch:_dim", "light:", "switch:gone", "switch:_manual"] } });
e = open({ custom_roomcontrol_layout: { hidden: ["switch:_manual"] } }, {}, PARTS);
e._openPage("room0");
e._removeItem(1);
assert.deepEqual(plain(e._draft.custom_roomcontrol_layout.hidden), ["switch:_manual", "switch:_dim"]);
// A hidden button on an empty place comes back; anything else makes the page the person's own
e = open({ custom_roomcontrol_layout: { hidden: ["switch:_manual"] } }, {}, PARTS);
e._openPage("room0");
e._slot = 2;
e._putItem("switch.manual");
assert.deepEqual(plain(e._draft.custom_roomcontrol_layout.hidden), []);
e = open({ custom_roomcontrol_layout: { hidden: ["switch:_manual"] } }, {}, PARTS);
e._openPage("room0");
e._slot = 3;
e._putItem("switch.vacation");
assert.deepEqual(plain(e._draft.button_pages), [
  { label: "Kantoor", buttons: [{ entity: "light.all" }, { entity: "switch.dim", name: "Dim" }, {}, { entity: "switch.vacation", name: "Vakantie", confirm: true }] },
]);
assert.deepEqual(plain(e._draft.custom_roomcontrol_layout.hidden), ["switch:_manual", "light:", "switch:_dim"]);
// Not for a profile of several rooms: every room has its own buttons there
e = open({}, {}, { ...PARTS, rooms: 2 });
e._openPage("room0");
e._slot = 3;
e._putItem("switch.vacation");
assert.deepEqual([e.toast, e._draft.button_pages], ["x_rc_rooms", undefined]);

// No lock to choose from
e = open();
e._hass.states = { "lock.door": { state: "locked", attributes: {} }, "light.a": { state: "on", attributes: {} } };
e._hass.entities = { "lock.door": { area_id: "a" }, "light.a": { area_id: "a" } };
e._addPage("b");
assert.deepEqual(plain(e._choices(e._pageNow())), [{ title: "x_g_lights", items: [{ entity: "light.a", place: 0 }] }]);
// Everything of the room is in the list, on every page; what belongs to a device itself comes last
for (const [entity, more] of [["sensor.t", {}], ["camera.c", {}], ["sensor.rssi", { entity_category: "diagnostic" }], ["sensor.hidden", { hidden: true }]]) {
  e._hass.states[entity] = { state: "1", attributes: {} };
  e._hass.entities[entity] = { area_id: "a", ...more };
}
const titles = () => plain(e._choices(e._pageNow())).map((g) => g.title);
assert.deepEqual(titles(), ["x_g_lights", "x_g_values", "x_g_other", "x_g_device"]);
e._page = "home";
assert.deepEqual(titles(), ["x_g_values", "x_g_lights", "x_g_other", "x_g_device"]);
// RoomControl is on top, if it is there
e._hass.states["switch.rc_dim"] = { state: "off", attributes: {} };
e._hass.entities["switch.rc_dim"] = { area_id: "a", platform: "roomcontrol" };
assert.deepEqual(titles(), ["x_g_roomcontrol", "x_g_values", "x_g_lights", "x_g_other", "x_g_device"]);
// A new state is no new list: drawing it again sends the person who is choosing back to the top
for (const slot of [0, null]) {
  e._slot = slot;
  e._draft.home_values = [null, { entity: "sensor.t" }];
  const before = e._xSide();
  assert.ok(before.includes('data-xstate="sensor.t"') || slot === 0);
  for (const entity of ["sensor.t", "light.a"]) e._hass.states[entity] = { ...e._hass.states[entity], state: "2" };
  assert.equal(e._xSide(), before);
  for (const entity of ["sensor.t", "light.a"]) e._hass.states[entity] = { ...e._hass.states[entity], state: "1" };
}
e._query = "door";
assert.deepEqual(plain(e._choices(e._pageNow())), []);

// Saving for the whole profile: only what changed goes there, and the panel follows it again
(async () => {
  e = open({ custom_theme: "linen", custom_sleep_s: 60 }, { custom_theme: "polder", chips: [] });
  const sent = [];
  e._ws = async (msg) => (sent.push(plain(msg)), { profile_id: "p", profile: {}, overrides: {}, effective: {} });
  e._draft.custom_theme = "dunes";
  e._touch();
  e._scope = "profile";
  await e._save();
  assert.deepEqual(sent, [
    { type: "nspanel_easy/profiles/save", profile_id: "p", settings: { custom_theme: "dunes" } },
    { type: "nspanel_easy/panel/overrides", entry_id: "x", set: {}, reset: ["custom_theme"] },
  ]);
  // The first look is the home page, also when there are pages of buttons
  e = open({ button_pages: [{ label: "", buttons: [{ entity: "light.a" }] }] });
  Object.assign(e, { _page: null, _rc: undefined });
  e._ws = async (msg) => (msg.type.endsWith("roomcontrol") ? PARTS : { page: msg.page });
  await e._loadStage();
  assert.deepEqual([e._pageNow().id, e._drawn.key, plain(e._kept)], ["home", "home:0", {}]);
  // Back to the profile's setting is a reset, not a copy
  e = open({ custom_theme: "linen" }, { custom_theme: "polder" });
  e._follow.add("custom_theme");
  e._draft.custom_theme = "linen";
  e._touch();
  assert.deepEqual([[...e._own], e.dirty], [[], true]);
})();

// A closed group names its panels, so a panel that moved to another profile is not out of sight
const Page = vm.runInContext("NSPanelEasyPanel", context);
const group = { name: "Boven", panels: [{ name: "Werkkamer", overrides: [] }, { name: "Hal", overrides: [] }] };
const page = { _t: (k) => k, _count: (k) => k, _ago: () => "", _groupBy: "profile", _renderPanel: (p) => p.name };
assert.match(Page.prototype._renderGroup.call(page, "p", group, false, true), /Werkkamer, Hal/);
