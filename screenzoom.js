// A site's zoom for each screen. Firefox keeps a page's zoom per site, the same on every
// screen, and screens of different sizes want different zooms: Slack larger on a big
// screen than on the laptop's. Since a page is loaded once and comes into the window you
// use (pull.js), a zoom per screen is a zoom per window, which Firefox cannot give.
//
// What you set with ⌘+ and ⌘− (or ⌘0) is kept for the site and the screen its window is
// on, and set again whenever a tab of that site is selected in a window on that screen. A
// screen you have not zoomed the site on gets the zoom the site had before you first did:
// that one was the same everywhere. A site you have never zoomed is left to Firefox.
//
// An extension can only zoom the way Firefox does, for the whole site (a zoom of the tab
// alone is refused, bug 1319387): the other tabs of that site follow, which with one loaded
// copy of each page is what you see anyway.
//
// Firefox has no way to say which screen a window is on. A sidebar knows its own (its
// page's `screen`) and says so (sidebar/screen.js); a window is then on the screen that
// holds its middle, from what Firefox says of its place, so a window without a sidebar, or
// moved since its sidebar spoke, is placed too.
const screenZoom = storedValue("screenZoom", () => ({})); // { [host]: { base, screens: { [screen]: zoom } } }
const screensSeen = new Map(); // screen -> { left, top, width, height }, as the sidebars said them
const sidebarScreen = new Map(); // windowId -> the screen its sidebar said last
// Not yours, and not kept: the zoom Tidier has just set, and any change for a moment after the
// tab went to another page, where Firefox puts on the site's own zoom.
const zoomSetHere = new Map(); // tabId -> the zoom Tidier set, until Firefox says it
const NEW_PAGE_ZOOM_MS = 1500;
const newPageUntil = new Map(); // tabId -> time

const screenName = s => `${s.width}x${s.height}@${s.left},${s.top}`;
const zoomSite = url => { try { const u = new URL(url); return /^https?:$/.test(u.protocol) ? u.hostname : null; } catch { return null; } };
const sameZoom = (a, b) => Math.abs(a - b) < 0.005;

// What a sidebar says of its screen. A window that has come to another one gets its
// site's zoom for that screen at once.
function screenSeen(windowId, s) {
  if (!s || ![s.left, s.top, s.width, s.height].every(Number.isFinite) || s.width <= 0 || s.height <= 0) return;
  const name = screenName(s);
  screensSeen.set(name, { left: s.left, top: s.top, width: s.width, height: s.height });
  const before = sidebarScreen.get(windowId);
  sidebarScreen.set(windowId, name);
  if (before && before !== name) browser.tabs.query({ windowId, active: true }).then(([tab]) => tab && zoomForScreen(tab)).catch(() => {});
}

async function screenOf(windowId) {
  const w = await browser.windows.get(windowId).catch(() => null);
  if (Number.isFinite(w?.left) && Number.isFinite(w?.width)) {
    const x = w.left + w.width / 2, y = w.top + w.height / 2;
    for (const [name, r] of screensSeen) if (x >= r.left && x < r.left + r.width && y >= r.top && y < r.top + r.height) return name;
  }
  return sidebarScreen.get(windowId) ?? null;
}

// The site's zoom for the screen this tab's window is on, if you have zoomed the site.
async function zoomForScreen(tab) {
  const site = zoomSite(tab.url);
  const kept = site && (await screenZoom.get())[site];
  if (!kept) return;
  const screen = await screenOf(tab.windowId);
  if (!screen) return;
  const want = kept.screens[screen] ?? kept.base;
  const now = await browser.tabs.getZoom(tab.id).catch(() => null);
  if (now === null || sameZoom(now, want)) return;
  zoomSetHere.set(tab.id, want);
  await browser.tabs.setZoom(tab.id, want).catch(() => zoomSetHere.delete(tab.id));
}

// Yours: in the selected tab of the window you are in. Firefox says it of every tab of the
// site, once for each of them.
async function zoomChanged({ tabId, oldZoomFactor, newZoomFactor }) {
  const setHere = zoomSetHere.get(tabId);
  zoomSetHere.delete(tabId);
  if ((setHere !== undefined && sameZoom(setHere, newZoomFactor)) || Date.now() < (newPageUntil.get(tabId) ?? 0)) return;
  const tab = await browser.tabs.get(tabId).catch(() => null);
  if (!tab?.active || tab.windowId !== focusedWindowId) return;
  const site = zoomSite(tab.url), screen = site && await screenOf(tab.windowId);
  if (!screen) return;
  const all = await screenZoom.get();
  const kept = all[site] ?? { base: oldZoomFactor, screens: {} };
  if (kept.screens[screen] !== undefined && sameZoom(kept.screens[screen], newZoomFactor)) return;
  screenZoom.set({ ...all, [site]: { ...kept, screens: { ...kept.screens, [screen]: newZoomFactor } } });
}

browser.tabs.onZoomChange?.addListener(zoomChanged);
browser.tabs.onActivated.addListener(({ tabId }) => browser.tabs.get(tabId).then(zoomForScreen, () => {}));
// A page selected as it arrives from another window is selected first in some moves.
browser.tabs.onAttached.addListener(tabId => browser.tabs.get(tabId).then(tab => tab.active && zoomForScreen(tab), () => {}));
browser.tabs.onUpdated.addListener((tabId, change, tab) => {
  newPageUntil.set(tabId, Date.now() + NEW_PAGE_ZOOM_MS);
  if (tab.active) zoomForScreen(tab);
}, { properties: ["url"] });
browser.tabs.onRemoved.addListener(tabId => { newPageUntil.delete(tabId); zoomSetHere.delete(tabId); });
browser.windows.onRemoved.addListener(windowId => sidebarScreen.delete(windowId));
