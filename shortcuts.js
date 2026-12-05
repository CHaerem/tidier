// What Tidier can do from a key, in one table, shared with the command bar: each
// command has a name (the one in manifest.json), a label (the manifest's description,
// which Firefox's own page shows too; a unit test keeps the two the same), the key
// Tidier gives it (keys-commands.js) and an action that takes the window. The keys are
// changed on the settings page.
//
// Arc's keys, where Firefox lets an extension have them. "Ctrl" means ⌘ on a Mac, as
// Firefox writes it, and "MacCtrl" means ⌃. The keys are given at the first start
// (keys-commands.js), not in the manifest: there a key some other command already has is
// left out rather than doubled, and the settings page can give them all back.
//
// - ⌥⌘ and an arrow, Arc's next and previous tab and space, cannot be had: Firefox's
//   tab box takes them first (ShortcutUtils.getSystemActionForEvent), and about:keyboard
//   has no say over it. So ⌃⌘ and an arrow, one finger along.
// - ⌘1 to ⌘9, ⌘D and ⇧⌘C work once Firefox's own keys are cleared in about:keyboard
//   (customKeys.json in the dotfiles). Firefox's key on a letter comes first, and an
//   extension's never acts. On a digit both act when the keyboard is in a page: an
//   extension's key acts on keydown, but the page's process has by then also been sent the
//   keypress, and Firefox's key acts when that comes back.
// - Copying the address works in any window of Firefox's, a small or a private one too.

// It says so, as Arc does, on the page itself: from the keys nothing else shows that it worked.
async function copyUrl(windowId) {
  const [tab] = await browser.tabs.query({ active: true, windowId });
  if (!tab || !isWeb(tab.url)) return;
  await navigator.clipboard.writeText(tab.url);
  await sayDone(windowId, tab.id, "Address copied"); // pagenote.js
}

// Through the queue: selecting a placeholder pulls its real tab in, which changes the
// tabs, so a key held down must see the outcome of the press before it.
const inQueue = fn => windowId => serial(() => fn(windowId));

// A key held down repeats, and Firefox does not tell a command so. Going through tabs may
// go on; what makes something may not, or a long press of ⌥⌘N is a row of folders, and one
// of ⌘D pins and unpins the tab, opening and closing its copies in every window. No
// key-up reaches an extension, so a press counts only after a pause since the last one.
// A Mac starts repeating within a second unless set otherwise, and each repeat counts
// as the last press, so a key held for as long as you like is one press.
const KEY_PAUSE_MS = 1000;
function oncePerPress(fn) {
  let last = -Infinity;
  return windowId => {
    const now = performance.now(), repeat = now - last < KEY_PAUSE_MS;
    last = now;
    return repeat ? Promise.resolve() : serial(() => fn(windowId));
  };
}

const ORDINAL = ["first", "second", "third", "fourth", "fifth", "sixth", "seventh", "eighth", "ninth"];

// What the sidebar has selected, else the tab you are on (barPickedTabs, commandbar.js),
// for a command that acts on tabs. One list, so that it acts once.
async function pickedIn(windowId) {
  const tabs = await browser.tabs.query({ windowId });
  return (await barPickedTabs(windowId, tabs.find(t => t.active), tabs)).map(t => t.id);
}
const onPicked = (action, more = {}) => async windowId => {
  const tabIds = await pickedIn(windowId); // not in the queue: the sidebar answers at once
  await serial(() => tabAction(windowId, { action, tabIds, ...more })); // tabactions.js
};

// A folder's menu, for the folder of the selection, else of the tab you are on (folderCommand,
// listactions.js), and a space's, for the space this window shows.
const onFolder = action => async windowId => {
  const tabIds = await pickedIn(windowId);
  await serial(() => folderCommand(windowId, tabIds, action));
};
const onSpace = action => inQueue(w => spaceAction(w, { action, space: activeSpace.get(w) }));

const COMMANDS = [
  { name: "next-tab", label: "Next tab", key: "Ctrl+MacCtrl+Down", action: inQueue(w => stepTab(w, 1)) },
  { name: "previous-tab", label: "Previous tab", key: "Ctrl+MacCtrl+Up", action: inQueue(w => stepTab(w, -1)) },
  { name: "next-space", label: "Next space", key: "Ctrl+MacCtrl+Right", action: inQueue(w => stepSpace(w, 1)) },
  { name: "previous-space", label: "Previous space", key: "Ctrl+MacCtrl+Left", action: inQueue(w => stepSpace(w, -1)) },
  { name: "toggle-essential", label: "Make this tab an essential, or not", key: "Ctrl+D", action: oncePerPress(toggleEssential) },
  { name: "new-folder", label: "New folder", key: "Ctrl+Alt+N", action: oncePerPress(newFolderHere) },
  // ⌘S, Arc's: compact mode for this window (compact.js). Firefox's ⌘S must be cleared for it,
  // and the dotfiles' about:keyboard (customKeys.json) does so.
  { name: "compact", label: "Hide this window's sidebar and toolbar, or show them (compact mode)", key: "Ctrl+S", action: oncePerPress(toggleCompact) },
  // Without a sidebar a window has no list of tabs at all: a key to bring it back.
  { name: "_execute_sidebar_action", label: "Show or hide Tidier's sidebar", key: "MacCtrl+Shift+S", action: () => browser.sidebarAction.toggle() },
  { name: "copy-url", label: "Copy the address of the current tab", key: "Ctrl+Shift+C", action: copyUrl, always: true },
  // ⌘, is Firefox's own settings, so Tidier's are next to it. In any window, as the gear by the spaces is.
  { name: "open-settings", label: "Open Tidier's settings", key: "Ctrl+Alt+Comma", action: () => browser.runtime.openOptionsPage(), always: true },
  ...ORDINAL.slice(0, 5).map((nth, i) => ({ name: `space-${i + 1}`, label: `Go to the ${nth} space`, key: `MacCtrl+${i + 1}`, action: inQueue(w => switchToNth(w, i)) })),
  ...ORDINAL.map((nth, i) => ({ name: `tab-${i + 1}`, label: `Go to the ${nth} tab of this space`, key: `Ctrl+${i + 1}`, action: inQueue(w => nthTab(w, i + 1)) })),
  // The command bar's keys, carried out by commandbar.js itself: also in the bar's own small
  // window, where its key closes it. ⇧⌘K, since Firefox keeps ⌘K and ⌘T for itself; ⌘T goes
  // to the bar as soon as Firefox lets go of it (customKeys.json in the dotfiles).
  { name: "command-bar", label: "Open or close the command bar", key: "Ctrl+Shift+K" },
  { name: "command-bar-t", label: "A second key for the command bar, such as ⌘T once Firefox lets go of it", key: "Ctrl+T" },
  // What the tab menu's More has (listactions.js). `key: ""`: listed on the settings page
  // with no key, for you to give one. Moving up and down is ⌥↑ and ⌥↓ in the sidebar too.
  { name: "sort-name", label: "Sort today's tabs or this folder by name", key: "", action: onPicked("sort", { by: "name" }) },
  { name: "sort-site", label: "Sort today's tabs or this folder by site", key: "", action: onPicked("sort", { by: "site" }) },
  { name: "sort-used", label: "Sort today's tabs or this folder by last use", key: "", action: onPicked("sort", { by: "used" }) },
  { name: "move-top", label: "Move to the top", key: "", action: onPicked("top") },
  { name: "move-bottom", label: "Move to the bottom", key: "", action: onPicked("bottom") },
  { name: "move-up", label: "Move up one place", key: "", action: onPicked("step", { by: -1 }) },
  { name: "move-down", label: "Move down one place", key: "", action: onPicked("step", { by: 1 }) },
  { name: "take-out", label: "Take out of its folder", key: "", action: onPicked("takeOut") },
  { name: "back-to-saved", label: "Back to saved address", key: "", action: onPicked("backToSaved") },
  { name: "save-here", label: "Save this address", key: "", action: onPicked("saveHere") },
  { name: "folder-from-selection", label: "New folder with these tabs", key: "", action: oncePerPress(async windowId => {
    const tabIds = await pickedIn(windowId);
    await tabAction(windowId, { action: "newFolder", tabIds, space: activeSpace.get(windowId) });
  }) },
  { name: "copy-markdown", label: "Copy as Markdown links", key: "", action: onPicked("copyMarkdown") },
  { name: "close-duplicates", label: "Close duplicate tabs", key: "", action: onPicked("closeDuplicates") },
  { name: "close-others", label: "Close other tabs", key: "", action: onPicked("closeOthers") },
  { name: "close-above", label: "Close tabs above", key: "", action: onPicked("closeAbove") },
  { name: "close-below", label: "Close tabs below", key: "", action: onPicked("closeBelow") },
  // Arc's ⌃Tab, which no extension can have: ⌃⌘, and ⌃⌘. (< and > on the same keys).
  { name: "recent-back", label: "Back to the tab used before", key: "Ctrl+MacCtrl+Comma", action: inQueue(w => stepRecent(w, 1)) },
  { name: "recent-forward", label: "Forward to the tab used after", key: "Ctrl+MacCtrl+Period", action: inQueue(w => stepRecent(w, -1)) },
  // What makes something, or loads every page of a folder or space again, is once per press:
  // a key held down would do it again and again.
  { name: "folder-new-tab", label: "New tab in this folder", key: "", action: oncePerPress(async w => folderCommand(w, await pickedIn(w), "newTab")) },
  { name: "folder-copy", label: "Copy this folder's addresses", key: "", action: onFolder("copy") },
  { name: "folder-copy-markdown", label: "Copy this folder as Markdown links", key: "", action: onFolder("copyMarkdown") },
  { name: "folder-reload", label: "Reload this folder", key: "", action: oncePerPress(async w => folderCommand(w, await pickedIn(w), "reload")) },
  { name: "folder-mute", label: "Mute this folder", key: "", action: onFolder("mute") },
  { name: "folder-unmute", label: "Unmute this folder", key: "", action: onFolder("unmute") },
  { name: "folder-unload", label: "Unload this folder", key: "", action: onFolder("unload") },
  { name: "folder-close", label: "Close this folder's tabs", key: "", action: onFolder("closeAll") },
  { name: "space-reload", label: "Reload this space", key: "", action: oncePerPress(w => spaceAction(w, { action: "reload", space: activeSpace.get(w) })) },
  { name: "space-mute", label: "Mute this space", key: "", action: onSpace("mute") },
  { name: "space-unmute", label: "Unmute this space", key: "", action: onSpace("unmute") },
  { name: "space-unload", label: "Unload this space", key: "", action: inQueue(w => unloadSpace(activeSpace.get(w), w)) },
  { name: "space-unload-others", label: "Unload the other spaces", key: "", action: inQueue(w => unloadOtherSpaces(activeSpace.get(w), w)) },
  { name: "folders-fold", label: "Close all folders, or open them", key: "", action: inQueue(w => toggleAllFolders(activeSpace.get(w))) },
  // Copy for Claude, carried out by bridge.js once turned on, with a key only if you give it one.
  { name: "claude-copy-page", label: "Copy this page for Claude (once turned on in Tidier's settings)" },
  { name: "claude-copy-tabs", label: "Copy this space's tabs for Claude (once turned on in Tidier's settings)" },
  { name: "claude-ask", label: "Ask Claude about this page (once turned on in Tidier's settings)" },
];

// _execute_sidebar_action never comes here: Firefox carries that one out itself.
browser.commands.onCommand.addListener(async (name, tab) => {
  trace(`key ${name}`); // common.js: whether a press reached Tidier at all (quick ⌃⌘↓ presses were seen lost)
  const command = COMMANDS.find(c => c.name === name);
  if (!command?.action) return; // (one with no action is carried out where it is made)
  // The command bar has the keyboard while it is open, but as a panel it is part of the
  // window, whose keys still reach Tidier: they would act under it, on what it was not opened for.
  if (barHasKeyboard()) return; // commandbar.js
  const windowId = tab?.windowId ?? (await browser.tabs.query({ active: true, currentWindow: true }))[0]?.windowId;
  const win = windowId !== undefined && await browser.windows.get(windowId).catch(() => null);
  // The keys work in any window of Firefox's, but a small window has no list and no spaces,
  // and a private window's tabs are none of Tidier's: as an essential, one would be in every window.
  if (win && ((win.type === "normal" && !win.incognito) || command.always)) await command.action(windowId).catch(err => console.error("Tidier:", name, err));
});
