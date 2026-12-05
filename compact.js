// Compact mode for each window, as in Arc and Zen: ⌘S hides this window's sidebar and
// toolbar, which come over the page when the pointer reaches the window's left edge. The
// dotfiles' stylesheet (userChrome.css) draws it; Tidier says which windows are compact.
//
// Before, ⌘S was Firefox's own key for the bookmarks toolbar (always hidden), and that
// toolbar being "shown" was the switch: one setting of Firefox's, so every window followed.
// Nothing else per window can be seen by a stylesheet and set by an extension but the
// window's theme, which Tidier gives each window anyway (spacelook.js): a compact window's
// has an empty picture for the frame, which Firefox marks on the window ([lwtheme-image]).
// A window with no theme of Tidier's (a private one, or none with a space) cannot be compact.
//
// Kept with the window, so it is compact again after a restart (sessions). A new window is
// not compact.
const COMPACT_KEY = "compact";
const compactKnown = new Map(); // windowId -> whether it is compact
browser.windows.onRemoved.addListener(windowId => compactKnown.delete(windowId));

async function isCompact(windowId) {
  if (!compactKnown.has(windowId)) compactKnown.set(windowId, (await browser.sessions.getWindowValue(windowId, COMPACT_KEY).catch(() => false)) === true);
  return compactKnown.get(windowId);
}

async function toggleCompact(windowId) {
  const compact = !(await isCompact(windowId));
  compactKnown.set(windowId, compact);
  await browser.sessions.setWindowValue(windowId, COMPACT_KEY, compact).catch(() => {});
  const space = activeSpace.get(windowId);
  if (space) await tintWindow(windowId, space).catch(noteError); // spacelook.js
}
