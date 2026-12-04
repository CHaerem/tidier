// A site's zoom for each screen (screenzoom.js): Tidier's real background scripts on a
// fake Firefox, which zooms per site as Firefox does. Whether a real sidebar's `screen`
// follows its window to another screen is for a Mac with two screens.
import { test } from "node:test";
import assert from "node:assert/strict";
import { FakeFirefox, wait } from "./fake_firefox.mjs";

const C1 = "firefox-container-1";
const LAPTOP = { left: 0, top: 0, width: 1512, height: 982 };
const BIG = { left: 1512, top: 0, width: 2560, height: 1440 };

async function start() {
  const ff = new FakeFirefox();
  const laptop = ff.addWindow({ focused: true, left: 0, top: 30, width: 1400, height: 900 });
  const big = ff.addWindow({ left: 1600, top: 30, width: 2400, height: 1300 });
  const chat = ff.addTab(laptop.id, { url: "https://chat.example/", cookieStoreId: C1, active: true });
  const other = ff.addTab(big.id, { url: "https://other.example/", cookieStoreId: C1, active: true });
  const x = ff.boot();
  x.b.runtime.onStartup.fire();
  await wait(1200);
  for (let i = 0; i < 300 && !x.started(); i++) await wait(1000);
  await wait(1000);
  const sidebar = (w, screen) => {
    const heard = [];
    x.b.runtime.onConnect.fire({ name: "sidebar", sender: { id: "tidier" }, onMessage: { addListener: f => heard.push(f) }, onDisconnect: { addListener() {} }, postMessage() {} });
    heard.forEach(f => f({ type: "screen", windowId: w.id, screen }));
    heard.forEach(f => f({ type: "hello", windowId: w.id }));
  };
  sidebar(laptop, LAPTOP);
  sidebar(big, BIG);
  return { ff, x, laptop, big, chat, other };
}

// You zoom the page in the window you are in (⌘+): Firefox, not Tidier.
const youZoom = async (x, tab, zoom) => { await x.b.tabs.setZoom(tab.id, zoom); await wait(500); };
// The page comes into the other window and is selected there, as a pull brings it (pull.js).
async function bringTo(ff, x, tab, w) {
  ff.focused = w.id;
  x.b.windows.onFocusChanged.fire(w.id);
  await x.b.tabs.move(tab.id, { windowId: w.id, index: -1 });
  await x.b.tabs.update(tab.id, { active: true });
  await wait(500);
}
const zoomOf = (ff, tab) => ff.zoomOf(ff.tabs.get(tab.id));

test("a site zoomed on one screen has that zoom there, and its own zoom on the other", async () => {
  const { ff, x, laptop, big, chat } = await start();
  await bringTo(ff, x, chat, big);
  await youZoom(x, chat, 1.3);
  await bringTo(ff, x, chat, laptop);
  assert.equal(zoomOf(ff, chat), 1, "the zoom the site had before, on the screen you have not zoomed it on");
  await bringTo(ff, x, chat, big);
  assert.equal(zoomOf(ff, chat), 1.3);
  await youZoom(x, chat, 1.5);
  await bringTo(ff, x, chat, laptop);
  await youZoom(x, chat, 0.9);
  await bringTo(ff, x, chat, big);
  assert.equal(zoomOf(ff, chat), 1.5, "each screen keeps what you set there last");
  await bringTo(ff, x, chat, laptop);
  assert.equal(zoomOf(ff, chat), 0.9);
  x.kill();
});

test("a site never zoomed is left as Firefox has it, and Tidier's own zoom is not taken for yours", async () => {
  const { ff, x, laptop, big, chat, other } = await start();
  ff.zooms = { "other.example": 1.1 }; // set in Firefox before
  await bringTo(ff, x, other, laptop);
  await bringTo(ff, x, other, big);
  assert.equal(zoomOf(ff, other), 1.1);
  assert.ok(!ff.log.some(l => l[0] === "zoom"), "nothing set");
  await bringTo(ff, x, chat, big);
  await youZoom(x, chat, 1.3);
  await bringTo(ff, x, chat, laptop); // Tidier sets 1 here
  await bringTo(ff, x, chat, big);
  assert.equal(zoomOf(ff, chat), 1.3, "the 1 Tidier set on the laptop's screen did not become the big screen's");
  x.kill();
});

test("a zoom in a window you are not in is not kept", async () => {
  const { ff, x, big, chat } = await start();
  ff.focused = big.id;
  x.b.windows.onFocusChanged.fire(big.id);
  await x.b.tabs.setZoom(chat.id, 2); // selected in the laptop's window, which you are not in now
  await wait(500);
  assert.equal(JSON.stringify(await x.js("screenZoom").get()), "{}");
  x.kill();
});

test("a window that comes to another screen gets the site's zoom for it", async () => {
  const { ff, x, big, chat } = await start();
  await bringTo(ff, x, chat, big);
  await youZoom(x, chat, 1.3);
  // The window is dragged to the laptop's screen, and its sidebar says so.
  Object.assign(ff.wins.get(big.id), { left: 50, top: 40, width: 1200, height: 800 });
  const heard = [];
  x.b.runtime.onConnect.fire({ name: "sidebar", sender: { id: "tidier" }, onMessage: { addListener: f => heard.push(f) }, onDisconnect: { addListener() {} }, postMessage() {} });
  heard.forEach(f => f({ type: "hello", windowId: big.id }));
  heard.forEach(f => f({ type: "screen", windowId: big.id, screen: LAPTOP }));
  await wait(500);
  assert.equal(zoomOf(ff, chat), 1);
  x.kill();
});
