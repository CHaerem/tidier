// Compact mode for each window (compact.js): Tidier's real background scripts on the fake
// Firefox. What a window with the mark draws is the dotfiles' stylesheet, for the smoke test.
import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { FakeFirefox, wait } from "./fake_firefox.mjs";

const C1 = "firefox-container-1";
const manifest = JSON.parse(readFileSync(new URL("../manifest.json", import.meta.url), "utf8"));
const commandsOf = (over = {}) => Object.entries(manifest.commands).map(([name, c]) => ({ name, description: c.description, shortcut: over[name] ?? "" }));

async function start(ff) {
  const x = ff.boot();
  x.b.runtime.onStartup.fire({});
  await wait(1200);
  for (let i = 0; i < 300 && !x.started(); i++) await wait(1000);
  await wait(1000);
  return x;
}
function twoWindows(ff) {
  ff.identities = { [C1]: { name: "Personal", colorCode: "#37adff" } };
  const a = ff.addWindow({ focused: true }), b = ff.addWindow();
  ff.addTab(a.id, { url: "https://a.example/", cookieStoreId: C1, active: true });
  ff.addTab(b.id, { url: "https://b.example/", cookieStoreId: C1, active: true });
  return { a, b };
}
const compactLook = (ff, w) => !!ff.themes?.[w.id]?.images?.theme_frame;

test("⌘S makes only its own window compact, and again shows it", async () => {
  const ff = new FakeFirefox();
  const { a, b } = twoWindows(ff);
  const x = await start(ff);
  assert.equal(compactLook(ff, a) || compactLook(ff, b), false);
  x.js("toggleCompact")(a.id);
  await wait(500);
  assert.equal(compactLook(ff, a), true, "the window's theme has the picture its stylesheet looks for");
  assert.equal(compactLook(ff, b), false, "the other window is as it was");
  assert.equal(ff.themes[a.id].colors.frame, ff.themes[b.id].colors.frame, "and in the same tint");
  x.js("toggleCompact")(a.id);
  await wait(500);
  assert.equal(compactLook(ff, a), false);
  x.kill();
});

test("a compact window is compact again after a restart, and a new window is not", async () => {
  const ff = new FakeFirefox();
  const { a, b } = twoWindows(ff);
  const x = await start(ff);
  await x.js("toggleCompact")(b.id);
  await wait(500);
  x.kill();
  ff.themes = {}; // Firefox keeps no theme for a window over a restart
  const y = await start(ff);
  assert.equal(compactLook(ff, b), true);
  assert.equal(compactLook(ff, a), false);
  const c = ff.addWindow();
  ff.addTab(c.id, { url: "https://c.example/", cookieStoreId: C1, active: true });
  y.b.windows.onCreated.fire({ id: c.id, type: "normal", incognito: false });
  await wait(1500);
  assert.equal(compactLook(ff, c), false);
  y.kill();
});

test("⌘S is given to compact mode, and is not shown as Tidier's while the dotfiles still move Firefox's bookmarks toolbar key onto it", async () => {
  const listed = async firefoxKeys => {
    const ff = new FakeFirefox();
    ff.commands = commandsOf();
    const w = ff.addWindow({ focused: true });
    ff.addTab(w.id, { url: "https://a.example/", active: true, cookieStoreId: C1 });
    ff.managed = { firefoxKeys };
    const x = await start(ff);
    ff.commands = commandsOf(ff.commandsSet);
    const working = await x.js("workingShortcuts")(ff.commands, "mac");
    x.kill();
    return { given: ff.commandsSet?.compact, working: working.get("compact") };
  };
  const before = await listed({ key_savePage: {}, viewBookmarksToolbarKb: { modifiers: "accel", key: "S" } });
  assert.equal(before.given, "Ctrl+S");
  assert.equal(before.working, undefined, "Firefox's moved key comes first");
  const after = await listed({ key_savePage: {}, viewBookmarksToolbarKb: {} });
  assert.equal(after.working, "Ctrl+S");
});
