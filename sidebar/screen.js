// Which screen this window is on, for a site's zoom per screen (screenzoom.js): Firefox
// tells an extension where a window is, but nothing of the screens. Said as the sidebar
// starts, and again when the window is resized, which moving it to another screen of
// another size is; only when it has changed.
let screenSaid = "";
function sayScreen() {
  const now = { left: screen.left, top: screen.top, width: screen.width, height: screen.height }, text = JSON.stringify(now);
  if (text === screenSaid) return;
  screenSaid = text;
  sidebarWindow.then(windowId => port.postMessage({ type: "screen", windowId, screen: now }));
}
sayScreen();
addEventListener("resize", sayScreen);
