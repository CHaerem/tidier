#!/usr/bin/python3
"""Pictures of what Tidier draws, for working on its look.

    nice -n 19 taskpolicy -b tools/shoot.py FOLDER                     # everything, two minutes (one without taskpolicy)
    nice -n 19 taskpolicy -b tools/shoot.py FOLDER --only hover,menu   # only names with these words in them

It starts the test Firefox (tests/testfirefox.py: headless, a
throwaway profile, never your own Firefox) from the folder this file is in, so a
worktree shoots its own code. It fills it with made-up tabs, none of them yours,
and writes PNGs at twice the size, as on a Retina screen:

    sidebar-SPACE-WIDTH-SCHEME   the sidebar per space, at 220, 300 and 480 px, light and dark
                                 (menu-space-colour: a space's Colour list)
    window-SPACE-SCHEME          the whole window around it, with userChrome.css
    hover-*, menu-*, state-*     one thing at a time (hover-space: the gear for the settings shows too), at 300 px, light and dark (state-folder-icons: folders
                                 with icons of their own; -away-mark: the line at the list's edge when the tab
                                 you are on is out of view; -restart-line: Firefox must be started again;
                                 -live-kinds: an issue and a feed's entry in a live folder;
                                 state-saved-tab-unloaded
                                 with the mouse where it clicked; state-swipe: a third of the way through
                                 a swipe on the trackpad to the next space; -saved-tab-away: a saved tab
                                 off the page it was saved on; -essential-away: an essential off its own)
    keys-*                       with the keyboard in the sidebar, for real: the cursor, a menu by key
    state-essentials-N-WIDTH     one, two and three essentials, at each width
    bar-empty-, bar-typed-, bar-shortcut-, bar-engine-SCHEME   the command bar's page
    window-no-container-, window-sidebar-closed-, window-bar-SCHEME   where the window meets other things
    settings-SCHEME              the settings page
    settings-in-full-SCHEME      with everything it can show, made up; -narrow- as narrow as it can be

Runs at the same time are fine: each takes the first free port from 5100 up. To add
a picture, add a step to STEPS at the end.

The sidebar in the pictures is the real one in the real window, not its page in a
tab. A page in a tab would list itself as a tab of the space, take the selection
away from the tab that has it, and never show an empty list; and a sidebar follows
the window's light or dark, not the setting for web pages. Firefox can draw any
part of its own window (WebDriver:TakeScreenshot in the chrome context), and a mouse
moved there reaches the page in the sidebar as a real one, so :hover and the right
clicks are real. What cannot be had for real is marked "by hand" below.

The tabs are real too: pages from the test Firefox's little server (PAGES), each
with its title and an icon as a data: URL, so what the sidebar shows comes through
Tidier itself. A feature that adds to the view shows up here by itself.
"""
import argparse
import base64
import fcntl
import html
import json
import os
import socket
import sys
import tempfile
import time
import urllib.parse

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tests"))
import testfirefox  # noqa: E402
from testfirefox import TestFirefox  # noqa: E402

WIDTHS = (220, 300, 480)
WIDTH = 300  # of the pictures of one thing at a time
WINDOW = (1400, 900)  # the sidebar is this high, less the toolbar above it
SCHEMES = ("light", "dark")
FIRST_PORT = 5100


# --- Icons: drawn here, the kinds a browser meets -----------------------------------
def svg(body, bg=None):
    tile = f'<rect width="32" height="32" rx="7" fill="{bg}"/>' if bg else ""
    return "data:image/svg+xml," + urllib.parse.quote(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 32 32">{tile}{body}</svg>')


def line(path, color="#fff"):
    return f'<g fill="none" stroke="{color}" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round">{path}</g>'


ICONS = {
    # Coloured tiles, as most apps have.
    "mail": svg(line('<rect x="7" y="10" width="18" height="13" rx="2"/><path d="M8 12l8 6 8-6"/>'), "#e5484d"),
    "calendar": svg(line('<rect x="8" y="9" width="16" height="15" rx="2"/><path d="M8 14h16M12 7v4M20 7v4"/>'), "#3e63dd"),
    "chat": svg(line('<path d="M7 9h18v11H14l-5 4v-4H7z"/>'), "#30a46c"),
    "music": svg(line('<path d="M13 22V10l11-2v12"/><circle cx="10.5" cy="22" r="2.5"/><circle cx="21.5" cy="20" r="2.5"/>'), "#d6409f"),
    "photos": svg('<circle cx="12" cy="12" r="5" fill="#ffc53d"/><circle cx="20" cy="12" r="5" fill="#46a758" opacity=".85"/><circle cx="12" cy="20" r="5" fill="#e5484d" opacity=".85"/><circle cx="20" cy="20" r="5" fill="#3e63dd" opacity=".85"/>', "#fff"),
    "map": svg(line('<path d="M16 7a6.5 6.5 0 0 1 6.5 6.5C22.5 18 16 25 16 25s-6.5-7-6.5-11.5A6.5 6.5 0 0 1 16 7z"/><circle cx="16" cy="13.5" r="2"/>'), "#12a594"),
    "notes": svg(line('<path d="M10 7h12v18H10zM13 12h6M13 16h6M13 20h4"/>', "#5b4a00"), "#ffd60a"),
    "bank": svg(line('<path d="M7 13l9-6 9 6M9 13v8M16 13v8M23 13v8M7 24h18"/>'), "#0d74ce"),
    "code": svg(line('<path d="M12 10l-6 6 6 6M20 10l6 6-6 6"/>'), "#24292f"),
    "board": svg('<rect x="7" y="8" width="5" height="16" rx="1.5" fill="#fff"/><rect x="13.5" y="8" width="5" height="10" rx="1.5" fill="#fff"/><rect x="20" y="8" width="5" height="13" rx="1.5" fill="#fff"/>', "#0052cc"),
    "chart": svg('<rect x="8" y="17" width="4" height="7" rx="1" fill="#fff"/><rect x="14" y="12" width="4" height="12" rx="1" fill="#fff"/><rect x="20" y="8" width="4" height="16" rx="1" fill="#fff"/>', "#7c66dc"),
    "video": svg('<rect x="6" y="10" width="14" height="12" rx="2.5" fill="#fff"/><path d="M21 15l5-3.5v9L21 17z" fill="#fff"/>', "#2d8cff"),
    "docs": svg(line('<path d="M10 7h8l5 5v13H10zM18 7v5h5M13 17h7M13 21h7"/>'), "#4285f4"),
    "terminal": svg(line('<path d="M9 11l5 5-5 5M16 22h7"/>', "#7ee787"), "#0d1117"),
    "design": svg('<circle cx="12" cy="11" r="4" fill="#f24e1e"/><circle cx="20" cy="11" r="4" fill="#ff7262"/><circle cx="12" cy="21" r="4" fill="#0acf83"/><circle cx="20" cy="16" r="4" fill="#1abcfe"/>', "#1e1e1e"),
    "people": svg(line('<circle cx="16" cy="12" r="4.5"/><path d="M8 25c0-5 3.5-7 8-7s8 2 8 7"/>'), "#e93d82"),
    # Without a tile, as many sites have: these meet the sidebar's own colour.
    "star": svg('<path d="M16 5l3.4 7.2 7.8 1-5.7 5.4 1.5 7.8-7-3.8-7 3.8 1.5-7.8L4.8 13.2l7.8-1z" fill="#f5a623"/>'),
    "book": svg(line('<path d="M16 9c-3-2-7-2-10-1v16c3-1 7-1 10 1 3-2 7-2 10-1V8c-3-1-7-1-10 1zM16 9v16"/>', "#b5651d")),
    "globe": svg(line('<circle cx="16" cy="16" r="10"/><path d="M6 16h20M16 6c-6 6-6 14 0 20M16 6c6 6 6 14 0 20"/>', "#2b7fff")),
    # All black, and all white: the two that vanish in one of the schemes.
    "black": svg('<circle cx="16" cy="16" r="11" fill="#000"/><path d="M12 22V10l8 12V10" fill="none" stroke="#fff" stroke-width="2.4" stroke-linejoin="round"/>'),
    "white": svg('<path d="M23 20a10 10 0 0 1-11-14 11 11 0 1 0 14 14 10 10 0 0 1-3 0z" fill="#fff"/>'),
    "mark": svg('<path fill-rule="evenodd" d="M16 5a11 11 0 1 0 0 22 11 11 0 0 0 0-22zm0 5.500a5.500 5.500 0 1 1 0 11 5.500 5.500 0 0 1 0-11z" fill="#000"/>'),  # black, with nothing else in it, as GitHub's and many others are
}


# --- What is in the test Firefox ----------------------------------------------------
pages = 0


def T(title, icon=None, off=False, on=False, sound=None):
    """A tab: `off` unloaded, `on` the selected tab of its space, `sound` "playing" or "muted"."""
    global pages
    pages += 1
    path = f"/shoot/{pages}"
    link = f'<link rel="icon" href="{ICONS[icon]}">' if icon else ""
    testfirefox.PAGES[path] = (f'<!doctype html><meta charset="utf-8"><meta name="color-scheme" content="light dark"><title>{html.escape(title)}</title>{link}'
                               f'<body style="font: 15px system-ui; margin: 14vh auto; max-width: 520px; color: GrayText">{html.escape(title)}</body>')
    return {"title": title, "path": path, "icon": bool(icon), "off": off, "on": on, "sound": sound}


LONG_TITLE = "Why a long title should fade out quietly: a very long article, with a subtitle as well, that goes on well past the width of even the widest sidebar there is"

SPACES = [
    {"ctx": 1, "slug": "personal", "name": "Personal",  # a little of everything; the selected tab is in a folder, with a long title
     "essentials": [T("Mail", "mail"), T("Calendar", "calendar"), T("Messages", "chat", off=True), T("Music", "music", sound="playing"),
                    T("Photos", "photos", off=True), T("Notes", "notes", off=True), T("Maps", "map", off=True)],
     "folders": [
         {"name": "Home", "tabs": [T("Moving checklist", "notes"), T("Sofa, three seats, oak legs", "star", off=True), T("Electricity prices this week", "chart", off=True)]},
         {"name": "Reading", "tabs": [T(LONG_TITLE, "book", on=True), T("The calm web: an essay", "black", off=True)]},
         {"name": "Trip to Lofoten", "closed": True, "tabs": [T("Ferry timetable", "globe", off=True), T("Sommerferie på Sørlandet: reiseplan", "map", off=True), T("Cabins by the sea", "star", off=True)]},
     ],
     "tabs": [T("Weather for Oslo", "white"), T("Cinnamon buns: a recipe", "star", off=True), T("Podcast: slow radio", "music", sound="muted"), T("Morning radio", "music", sound="playing"),
              T("A page with no icon at all"), T("Another with no icon, unloaded", off=True), T("Accounts and savings", "bank", off=True)]},
    {"ctx": 2, "slug": "work", "name": "Work",  # many essentials, a long list that scrolls, and the selected tab is an essential
     "essentials": [T("Mail", "mail"), T("Calendar", "calendar"), T("Chat", "chat", on=True), T("Board", "board"), T("Docs", "docs", off=True), T("Code", "code", off=True),
                    T("Calls", "video", off=True), T("Design", "design", off=True), T("Numbers", "chart", off=True), T("People", "people", off=True), T("Terminal", "terminal", off=True), T("Wiki", "book", off=True)],
     "folders": [
         {"name": "Sprint 46", "tabs": [T("Sign-in is slow in the morning", "code"), T("Board: sprint 46", "board"), T("Release notes draft", "docs", off=True), T("Support queue", "people", off=True)]},
         {"name": "New joiners", "closed": True, "tabs": [T("Welcome pack", "docs", off=True), T("Laptop setup", "terminal", off=True), T("Who is who", "people", off=True), T("Holiday policy", "docs", off=True), T("Expenses", "chart", off=True)]},
     ],
     "live": {"name": "Pull requests", "items": [("app", 4821, "Fix the flaky sign-in test by waiting for the redirect to finish"), ("app", 4817, "Smaller images on the start page"), ("docs", 233, "Explain the new release flow")]},
     "tabs": [T("Roadmap for next year", "docs"), T("Design review notes", "design"), T("Incident 2291: what happened and what we changed afterwards", "code"), T("Budget 2027", "chart", off=True),
              T("Interview plan", "people", off=True), T("Team photo", "photos", off=True), T("Office map, third floor", "map", off=True), T("Style guide", "book"), T("API reference: sessions", "code", off=True),
              T("Staging", "globe"), T("Logs from last night", "terminal", off=True), T("Customer call, Tuesday", "video", off=True), T("Retro notes", "notes", off=True), T("Who owns what", "board", off=True),
              T("Quarterly numbers", "chart", off=True), T("Pricing page, new draft", "docs", off=True), T("Search: how to rotate keys", "globe", off=True), T("Security checklist", "black", off=True),
              T("Meeting room booking", "calendar", off=True), T("Translations, Norwegian", "docs", off=True), T("Old wiki page, no icon", off=True), T("Status page", "star"), T("Travel request", "people", off=True),
              T("Monitoring: the last 24 hours", "chart", off=True), T("Onboarding feedback", "notes", off=True), T("Printer setup", "globe", off=True)]},
    {"ctx": 3, "slug": "studio", "name": "Studio",  # few of everything, and a selected ordinary tab
     "essentials": [T("Design", "design"), T("Notes", "notes", off=True), T("Music", "music", off=True)],
     "folders": [{"name": "Ideas", "closed": True, "tabs": [T("Colour palettes", "star", off=True), T("Sketches", "design", off=True)]}],
     "tabs": [T("Type specimen", "book"), T("Grid systems", "design", on=True), T("Sidebars I like", "globe", off=True)]},
]
EMPTY = {"ctx": 4, "slug": "travel", "name": "Travel"}  # nothing in it, until the pictures of empty spaces

testfirefox.SEED_TABS = "return 1;"  # no test tabs: the ones above


# --- Scripts in the chrome and in the sidebar's page ---------------------------------
CHROME = """
  const {setTimeout: sT} = ChromeUtils.importESModule("resource://gre/modules/Timer.sys.mjs");
  const wait = ms => new Promise(r => sT(r, ms));
  const w = Services.wm.getMostRecentWindow("navigator:browser"), gB = w.gBrowser;
  const byUrl = url => gB.tabs.find(t => t.linkedBrowser.currentURI.spec === url);
"""

# The page in the sidebar has no window handle for Marionette, but a frame script can
# run in it (Firefox loads its own into every sidebar, webext-panels.js).
IN_SIDEBAR = CHROME + """
  const [prelude, body, bodyArgs] = args;
  const panel = () => w.document.getElementById("sidebar").contentDocument?.getElementById("webext-panels-browser");
  for (let i = 0; i < 200 && !panel()?.currentURI?.spec.endsWith("/sidebar/sidebar.html"); i++) await wait(50);
  const inner = panel();
  if (!inner) return {error: "no sidebar"};
  const mm = inner.messageManager, reply = "tidier-shoot:" + Math.random();
  const answer = new Promise(res => { const listener = {receiveMessage(msg) { mm.removeMessageListener(reply, listener); res(msg.data); }}; mm.addMessageListener(reply, listener); });
  const script = `(async args => { ${prelude} ${body} })(${JSON.stringify(bodyArgs)}).then(
    value => sendAsyncMessage(${JSON.stringify(reply)}, {value: value ?? null}), err => sendAsyncMessage(${JSON.stringify(reply)}, {error: String(err)}))`;
  mm.loadFrameScript("data:application/javascript;charset=utf-8," + encodeURIComponent(script), false);
  return answer;
"""

PAGE = """
  const page = content.wrappedJSObject, doc = page.document;
  const sleep = ms => new Promise(r => content.setTimeout(r, ms));
  const frame = () => Promise.race([new Promise(r => content.requestAnimationFrame(r)), sleep(200)]);  // a timer in a sidebar takes a few times longer than asked
  const clone = o => page.JSON.parse(JSON.stringify(o));
  const until = async (test, what, ms = 15000) => { for (const t0 = Date.now(); !test(); await sleep(50)) if (Date.now() - t0 > ms) throw new Error("waited in vain for " + what); };
  // Talking to Tidier the way the sidebar does (sidebar-view.js), with the view it sends.
  const connect = async () => {
    const port = page.browser.runtime.connect(clone({name: "sidebar"}));
    let view = null;
    port.onMessage.addListener(Components.utils.exportFunction(v => { view = JSON.parse(JSON.stringify(v)); }, content));
    port.postMessage(clone({type: "hello", windowId: (await page.browser.windows.getCurrent()).id}));
    await until(() => view, "the sidebar's view");
    return {send: msg => port.postMessage(clone(msg)), view: () => view, close: () => port.disconnect()};
  };
"""


def in_sidebar(m, body, *args):
    """Run `body`, the body of an async function, in the sidebar's page."""
    reply = m.js(IN_SIDEBAR, PAGE, body, list(args))
    if "error" in reply:
        raise RuntimeError(f"In the sidebar: {reply['error']}")
    return reply["value"]


# --- Filling it -------------------------------------------------------------------------
def all_tabs(space):
    return [*space["essentials"], *(t for f in space["folders"] for t in f["tabs"]), *space["tabs"]]


def on_tab(space):
    return next(t for t in all_tabs(space) if t["on"])


def select(m, tab, ctx):
    """Select a tab; the space follows it. Waits until the sidebar shows that space."""
    m.js(CHROME + "gB.selectedTab = byUrl(args[0]); return 1;", m.pages + tab["path"])
    in_sidebar(m, """await until(() => doc.documentElement.dataset.space === args[0], "the space " + args[0]);""", f"firefox-container-{ctx}")


def fill(m):
    # Names that read like a real setup; the colours stay, and tidier.css goes by the container.
    in_sidebar(m, """for (const [ctx, name] of args[0]) await page.browser.contextualIdentities.update("firefox-container-" + ctx, clone({name}));""",
               [[s["ctx"], s["name"]] for s in [*SPACES, EMPTY]])
    # All the pages, in the order they are shown, each in its space.
    tabs = [{"url": m.pages + t["path"], "title": t["title"], "icon": t["icon"], "ctx": s["ctx"]} for s in SPACES for t in all_tabs(s)]
    left = m.js(CHROME + """const [tabs] = args;
      for (const t of tabs) { gB.addTrustedTab(t.url, {userContextId: t.ctx, inBackground: true}); await wait(15); }
      const unready = () => tabs.filter(t => { const tab = byUrl(t.url); return !tab || tab.label !== t.title || (t.icon && !tab.image); }).map(t => t.title);
      for (let i = 0; i < 400 && unready().length; i++) await wait(50);
      return unready();""", tabs)
    if left:
        print(f"(not ready in time: {left})", flush=True)
    # Essentials, one at a time so they keep their order, and the tab Firefox started with gone.
    m.js(CHROME + """for (const url of args[0]) { gB.pinTab(byUrl(url)); await wait(60); }
      gB.selectedTab = byUrl(args[1]); await wait(300);
      for (const t of [...gB.tabs]) if (!t.userContextId) gB.removeTab(t);
      await wait(300); return 1;""", [m.pages + t["path"] for s in SPACES for t in s["essentials"]], m.pages + on_tab(SPACES[0])["path"])
    for space in SPACES:
        select(m, on_tab(space), space["ctx"])
        make_folders(m, space)
    # What takes the tab to be loaded first: unloaded tabs, and marks for sound. (Nothing
    # plays: Firefox is told the tab is playing, as the page itself would have it told.)
    m.js(CHROME + """const [off, playing, muted] = args;
      for (const url of off) gB.discardBrowser(byUrl(url));
      for (const url of playing) { const t = byUrl(url); t.setAttribute("soundplaying", "true"); gB._tabAttrModified(t, ["soundplaying"]); }
      for (const url of muted) byUrl(url).toggleMuteAudio();
      await wait(500); return 1;""",
         *[[m.pages + t["path"] for s in SPACES for t in all_tabs(s) if test(t)]
           for test in (lambda t: t["off"], lambda t: t["sound"] == "playing", lambda t: t["sound"] == "muted")])


def make_folders(m, space):
    in_sidebar(m, """const [folders, ctx, base] = args;
      const port = await connect(), cookieStoreId = "firefox-container-" + ctx;
      const tabs = await page.browser.tabs.query(clone({}));
      const idOf = path => { const t = [...tabs].find(t => t.url === base + path); if (!t) throw new Error("no tab " + path); return t.id; };
      const folder = name => port.view().folders.find(f => f.name === name);
      for (const f of folders) {
        port.send({type: "newFolder", space: cookieStoreId, name: f.name});
        await until(() => folder(f.name), "the folder " + f.name);
        const key = folder(f.name).key;
        // A tab Tidier has not got to yet does not move, so this is tried until it has.
        const inside = () => folder(f.name).tabs.length === f.tabs.length;
        for (let i = 0; i < 40 && !inside(); i++) {
          const moved = new Set(folder(f.name).tabs.map(t => t.id));
          for (const t of f.tabs) if (!moved.has(idOf(t.path))) port.send({type: "moveTab", tabId: idOf(t.path), folder: key, before: null});
          await sleep(250);
        }
        if (!inside()) throw new Error("the tabs of " + f.name + " did not go in");
        if (f.closed) port.send({type: "foldFolder", key, collapsed: true});
      }
      await sleep(100);
      port.close();""", space["folders"], space["ctx"], m.pages)
    if space.get("live"):
        make_live_folder(m, space)


def make_live_folder(m, space, more=()):
    """A live folder, through the stand-in for the search (fake_github_host.py), so its
    tabs are the real placeholders Tidier makes for a pull request. Their icon is GitHub's own.
    `more`: what else the helper answers with, as it is (an issue, a feed's entry)."""
    live = space["live"]
    json.dump({"folders": [{"id": "shoot", "name": live["name"], "container": f"firefox-container-{space['ctx']}"}],
               "items": {"shoot": [{"url": f"https://example.org/?pr={number}", "title": title, "number": number, "repo": repo} for repo, number, title in live["items"]] + list(more)}},
              open(m.fake_prs, "w"))
    in_sidebar(m, """const [name, count] = args, port = await connect();
      await page.browser.runtime.sendMessage(clone({type: "refreshLiveFolders"}));
      await until(() => port.view().folders.find(f => f.name === name)?.tabs.length === count, "the live folder");
      await sleep(1000);  // the placeholders ask to be unloaded
      port.close();""", live["name"], len(live["items"]) + len(more))


# --- Pictures ---------------------------------------------------------------------------
# Firefox draws its whole window at once, but then leaves out what is see-through in the
# sidebar's page (the dimmed icons of unloaded tabs), unless the part drawn starts where
# the sidebar does. So the sidebar is drawn on its own as well, and put on top.
WHOLE_WINDOW = CHROME + """
  const scale = w.devicePixelRatio, drawn = w.browsingContext.currentWindowGlobal;
  const draw = rect => drawn.drawSnapshot(rect, scale, "rgb(255,255,255)");
  const box = w.document.getElementById("sidebar").getBoundingClientRect();
  const all = await draw(new w.DOMRect(0, 0, w.innerWidth, w.innerHeight)), sidebar = await draw(new w.DOMRect(box.x, box.y, box.width, box.height));
  const canvas = w.document.createElementNS("http://www.w3.org/1999/xhtml", "canvas");
  canvas.width = all.width;
  canvas.height = all.height;
  const context = canvas.getContext("2d");
  context.drawImage(all, 0, 0);
  context.drawImage(sidebar, box.x * scale, box.y * scale);
  return canvas.toDataURL("image/png").split(",")[1];
"""


# The window has its own transitions (userChrome.css), and it shows at the sidebar's
# corners, where Firefox rounds the sidebar off. These too are taken to their end.
WINDOW_AT_REST = CHROME + """
  for (const doc of [w.document, w.document.getElementById("sidebar").contentDocument]) {
    for (const a of doc.getAnimations()) { try { a.finish(); } catch (e) {} }
  }
  return 1;
"""


# Firefox says that an add-on hides tabs, in a note that hangs from the toolbar over the
# top of the sidebar, and comes back as tabs are hidden. A picture cannot show the note,
# only the button it lights up; and it takes the mouse from what is under it.
CLOSE_FIREFOX_MENUS = CHROME + """
  const open = [...w.document.querySelectorAll("panel, menupopup")].filter(p => p.state !== "closed");
  for (const p of open) p.hidePopup();
  if (open.length) await wait(100);
  return 1;
"""


class Camera:
    def __init__(self, m, out, only):
        self.m, self.out, self.only = m, out, only
        self.current = None
        self.count = 0

    def wanted(self, name):
        """Is this picture, or (without a scheme in `name`) either of its two, asked for?"""
        names = [name] if name.endswith(SCHEMES) else [f"{name}-{scheme}" for scheme in SCHEMES]
        return not self.only or any(word in n for word in self.only for n in names)

    def scheme(self, name):
        """The window, and with it the sidebar, follows the system's light or dark; web pages
        and the settings page their own setting. Both, so they agree. The window and the
        page hear of it a moment later, and nothing in the page changes but the colours."""
        if name == self.current:
            return
        dark = name == "dark"
        self.m.js(CHROME + """const [dark] = args;
          Services.prefs.setIntPref("ui.systemUsesDarkTheme", dark ? 1 : 0);
          Services.prefs.setIntPref("layout.css.prefers-color-scheme.content-override", dark ? 0 : 1);
          for (let i = 0; i < 100 && w.matchMedia("(prefers-color-scheme: dark)").matches !== dark; i++) await wait(20);
          return 1;""", dark)
        in_sidebar(self.m, """await until(() => content.matchMedia("(prefers-color-scheme: dark)").matches === args[0], "the colour scheme");""", dark)
        self.current = name

    def width(self, px):
        self.m.js(CHROME + """w.document.getElementById("sidebar-box").style.width = args[0] + "px"; return 1;""", px)
        in_sidebar(self.m, """await until(() => content.innerWidth === args[0], "the sidebar to be " + args[0] + " wide");""", px)

    def settle(self):
        """Until the page has stopped changing: transitions taken to their end (their last
        step is what is being looked at, not the wait), every icon ready to draw, nothing
        different for a few looks in a row. Not for ever: something may never stop moving."""
        in_sidebar(self.m, """let last = doc.documentElement.outerHTML, same = 0;
          for (let i = 0; i < 60 && same < 2; i++) {
            await frame();
            for (const a of doc.getAnimations()) { try { a.finish(); } catch (e) {} }
            const now = doc.documentElement.outerHTML;
            same = now === last && [...doc.images].every(img => img.complete) ? same + 1 : 0;
            last = now;
          }
          for (const img of doc.images) await img.decode().catch(() => {});""")

    def write(self, name, png):
        with open(os.path.join(self.out, name + ".png"), "wb") as f:
            f.write(base64.b64decode(png))
        self.count += 1

    def shoot(self, name, whole_window=False):
        """A picture of the sidebar (or the whole window) in both schemes, the one it is in now first."""
        for scheme in sorted(SCHEMES, key=lambda s: s != self.current):
            full = f"{name}-{scheme}"
            if not self.wanted(full):
                continue
            self.scheme(scheme)
            self.settle()
            if whole_window:
                self.m.js(CLOSE_FIREFOX_MENUS)
            self.m.js(WINDOW_AT_REST)
            if whole_window:
                self.write(full, self.m.js(WHOLE_WINDOW))
            else:
                found = self.m.cmd("WebDriver:FindElement", {"using": "css selector", "value": "#sidebar"})
                self.write(full, self.m.cmd("WebDriver:TakeScreenshot", {"id": next(iter(found.values())), "full": False, "scroll": False}))

    def sidebar_box(self):
        return self.m.js(CHROME + """return w.document.getElementById("sidebar").getBoundingClientRect().toJSON();""")

    def mouse(self, x, y, *then):
        self.m.js(CLOSE_FIREFOX_MENUS)
        self.m.cmd("WebDriver:PerformActions", {"actions": [{"type": "pointer", "id": "mouse", "parameters": {"pointerType": "mouse"}, "actions": [
            {"type": "pointerMove", "x": int(x), "y": int(y), "duration": 0, "origin": "viewport"}, *then]}]})

    def mouse_away(self):
        self.mouse(WINDOW[0] * 2 / 3, WINDOW[1] / 2)  # over the page

    def point_at(self, selector):
        """The mouse on the first element this finds in the sidebar; where it is, or None."""
        at = in_sidebar(self.m, """const e = doc.querySelector(args[0]); if (!e) return null;
          const r = e.getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 2];""", selector)
        if not at:
            print(f"(nothing in the sidebar is {selector}: no picture of it)", flush=True)
            return None
        box = self.sidebar_box()
        x, y = box["x"] + at[0], box["y"] + at[1]
        # Twice at most: what only shows when its row is under the mouse, like a close
        # button, cannot be under the mouse until the second move.
        for nudge in (0, 1):
            self.mouse(x + nudge, y)
            if in_sidebar(self.m, """for (let i = 0; i < 15; i++) { if (doc.querySelector(args[0]).matches(":hover")) return true; await sleep(40); } return false;""", selector):
                return x, y
        print(f"(the mouse does not reach {selector}: its picture shows it without)", flush=True)
        return x, y

    def right_click(self, x, y):
        """A right click there; whether it opened Tidier's own small menu."""
        self.mouse(x, y, {"type": "pointerDown", "button": 2}, {"type": "pointerUp", "button": 2})
        self.m.cmd("WebDriver:ReleaseActions")
        return in_sidebar(self.m, """for (let i = 0; i < 25; i++) { const menu = doc.getElementById("menu"); if (menu && !menu.hidden) return true; await sleep(40); } return false;""")

    def close_menus(self):
        """Tidier's own, and any of Firefox's, such as its tab menu."""
        in_sidebar(self.m, """doc.body.click();""")
        self.m.js(CLOSE_FIREFOX_MENUS)


def check_shown(m, space):
    """That the pictures show what is in the space, and no leftover. A note, not a failure:
    the sidebar's parts may change while this file does not."""
    shown = in_sidebar(m, """const n = selector => doc.querySelectorAll(selector).length, notice = id => { const e = doc.getElementById(id); return e && !e.hidden ? e.textContent.trim() : ""; };
      return {essentials: n("#essentials .tile"), folders: n("#tabs .folder"), notices: notice("problem") + notice("hiding")};""")
    folders = len(space["folders"]) + (1 if space.get("live") else 0)
    if shown["essentials"] != len(space["essentials"]) or shown["folders"] != folders or shown["notices"]:
        print(f"(in {space['slug']}: {shown}, with {len(space['essentials'])} essentials and {folders} folders put in)", flush=True)


def by_hand(m, selector, cls):
    """The class on what would have it during a drag or with the keys: a real drag needs a
    drag session, which a headless Firefox does not start, and keys the sidebar in focus."""
    in_sidebar(m, """const e = doc.querySelector(args[0]); if (e) e.classList.toggle(args[1]);""", selector, cls)


def fold(m, closed):
    in_sidebar(m, """const port = await connect(), [closed] = args;
      for (const f of port.view().folders) if (f.name in closed) port.send({type: "foldFolder", key: f.key, collapsed: closed[f.name]});
      await until(() => port.view().folders.every(f => !(f.name in closed) || f.collapsed === closed[f.name]), "folders to fold");
      port.close();""", closed)


PERSONAL, WORK, STUDIO = SPACES
ROW = "#tabs .row.tab:not(.active):not(.unloaded)"
FOLDER_HEAD = "#tabs .folder .head"


def space_by_space(cam):
    for space in SPACES:
        select(cam.m, on_tab(space), space["ctx"])
        check_shown(cam.m, space)
        for px in WIDTHS:
            cam.width(px)
            cam.shoot(f"sidebar-{space['slug']}-{px}")
        cam.width(WIDTH)
        cam.shoot(f"window-{space['slug']}", whole_window=True)


def hover(cam):
    select(cam.m, on_tab(PERSONAL), PERSONAL["ctx"])
    for name, selector in (("row", ROW), ("row-unloaded", "#tabs .row.tab.unloaded"), ("row-selected", "#tabs .row.tab.active"), ("close", ROW + " .close"),
                           ("folder", FOLDER_HEAD), ("tile", "#essentials .tile:not(.active)"), ("new-tab", "#new-tab"), ("new-folder", "#new-folder"), ("space", "#spaces .space:not(.active)"), ("settings", "#open-settings")):
        if cam.wanted(f"hover-{name}") and cam.point_at(selector):
            cam.shoot(f"hover-{name}")
    cam.mouse_away()


def hover_more(cam):
    """What only shows under the mouse on some rows: a playing tab's mark stepping aside, and a menu's item."""
    select(cam.m, on_tab(PERSONAL), PERSONAL["ctx"])
    if cam.wanted("hover-row-sound") and cam.point_at('#tabs .row.tab:has(.sound[title="Mute"])'):
        cam.shoot("hover-row-sound")
    cam.mouse_away()
    at = cam.wanted("hover-menu-item") and cam.point_at(FOLDER_HEAD)
    if at and cam.right_click(*at):
        box, item = cam.sidebar_box(), in_sidebar(cam.m, """const r = doc.querySelector("#menu .item").getBoundingClientRect(); return [r.left + 30, r.top + 12];""")
        cam.mouse(box["x"] + item[0], box["y"] + item[1])
        cam.shoot("hover-menu-item")
    cam.close_menus()
    cam.mouse_away()


def menus(cam):
    select(cam.m, on_tab(PERSONAL), PERSONAL["ctx"])
    # A tab's menu may be Firefox's own, which is no part of the window a picture can show.
    for name, selector in (("menu-folder", FOLDER_HEAD), ("menu-tab", ROW)):
        at = cam.wanted(name) and cam.point_at(selector)
        if at and cam.right_click(*at):
            cam.shoot(name)
        cam.close_menus()
        cam.mouse_away()
    # Where a menu stands: clear of what it is about. On a tile, which has no text, below it;
    # on another space's dot, above the bar, starting with the space's name; and a list that
    # replaces a menu, where the menu was. At the narrowest width too, where room is short.
    for px in (WIDTH, 220):
        cam.width(px)
        for name, selector in (("menu-tile", "#essentials .tile:not(.active)"), ("menu-space", "#spaces .space:not(.active)"), ("menu-tab", ROW)):
            if px != WIDTH:
                name += f"-{px}"
            elif name == "menu-tab":
                continue  # above
            at = cam.wanted(name) and cam.point_at(selector)
            if at and cam.right_click(*at):
                cam.shoot(name)
            cam.close_menus()
            cam.mouse_away()
    cam.width(WIDTH)
    # A space's Colour: the field for any colour, and the list, in the menu's place.
    at = cam.wanted("menu-space-colour") and cam.point_at("#spaces .space.active")
    if at and cam.right_click(*at):
        in_sidebar(cam.m, """[...doc.querySelectorAll("#menu .item")].find(b => b.textContent === "Colour")?.click();""")
        cam.shoot("menu-space-colour")
    cam.close_menus()
    cam.mouse_away()
    at = cam.wanted("menu-tab-move-list") and cam.point_at(ROW)
    if at and cam.right_click(*at):
        in_sidebar(cam.m, """[...doc.querySelectorAll("#menu .item")].find(b => b.textContent === "Move to space")?.click();""")
        cam.shoot("menu-tab-move-list")
    cam.close_menus()
    cam.mouse_away()
    select(cam.m, on_tab(STUDIO), STUDIO["ctx"])
    if cam.wanted("menu-list"):  # on the empty part of the list
        box = cam.sidebar_box()
        if cam.right_click(box["x"] + WIDTH / 2, box["y"] + box["height"] * 2 / 3):
            cam.shoot("menu-list")
        cam.close_menus()
        cam.mouse_away()


def more_menus(cam):
    """More, opened in place: on a tab, its Sort in it, on a folder and on a space's dot."""
    select(cam.m, on_tab(PERSONAL), PERSONAL["ctx"])
    into = """for (const label of args) { const b = [...doc.querySelectorAll("#menu .item:not(.back)")].find(i => i.textContent.startsWith(label)); if (!b) return false; b.click(); await sleep(80); } return true;"""
    for name, selector, labels in (("menu-more-tab", ROW, ["More"]), ("menu-more-sort", ROW, ["More", "Sort"]),
                                   ("menu-more-folder", FOLDER_HEAD, ["More"]), ("menu-more-space", "#spaces .space.active", ["More"])):
        at = cam.wanted(name) and cam.point_at(selector)
        if at and cam.right_click(*at) and in_sidebar(cam.m, into, *labels):
            cam.mouse_away()
            cam.shoot(name)
        cam.close_menus()
        cam.mouse_away()


def folders_closed(cam):
    """Every folder closed, with the selected tab in one of them."""
    select(cam.m, on_tab(PERSONAL), PERSONAL["ctx"])
    fold(cam.m, {f["name"]: True for f in PERSONAL["folders"]})
    cam.shoot("state-folders-closed")
    fold(cam.m, {f["name"]: bool(f.get("closed")) for f in PERSONAL["folders"]})


def live_closed(cam):
    """A live folder has its own icon, which has to say open or closed as well."""
    select(cam.m, on_tab(WORK), WORK["ctx"])
    fold(cam.m, {WORK["live"]["name"]: True})
    cam.shoot("state-live-folder-closed")
    fold(cam.m, {WORK["live"]["name"]: False})


def live_kinds(cam):
    """What a live folder's rows can be besides a pull request: an issue, and a feed's entry."""
    select(cam.m, on_tab(WORK), WORK["ctx"])
    make_live_folder(cam.m, WORK, [
        {"url": "https://example.org/?issue=311", "title": "The start page is slow on a phone", "number": 311, "repo": "app", "what": "issue"},
        {"url": "https://example.org/?story=1", "title": "What changed in the release this week", "what": "feed"}])
    cam.shoot("state-live-kinds")
    make_live_folder(cam.m, WORK)


def folder_rename(cam):
    m = cam.m
    select(m, on_tab(PERSONAL), PERSONAL["ctx"])
    in_sidebar(m, """doc.querySelector(args[0]).dispatchEvent(new page.MouseEvent("dblclick", clone({bubbles: true})));""", FOLDER_HEAD)  # without the two clicks before it, which fold
    cam.shoot("state-folder-rename")
    in_sidebar(m, """doc.querySelector("#tabs input").dispatchEvent(new page.KeyboardEvent("keydown", clone({key: "Escape", bubbles: true})));""")


def marks(cam):
    select(cam.m, on_tab(PERSONAL), PERSONAL["ctx"])
    for name, selector, cls in (("drop-between", ROW, "drop-after"), ("drop-into-folder", FOLDER_HEAD, "drop-into"), ("drop-on-essentials", "#essentials", "drop-into"), ("keyboard-cursor", ROW, "cursor")):
        by_hand(cam.m, selector, cls)
        cam.shoot(f"state-{name}")
        by_hand(cam.m, selector, cls)
    # While a tab is dragged, the place on the bar for a new space after the last dot; with
    # the tab over it, lit. (By hand: what a drag shows, as the sidebar marks it, drag.js.)
    for name, lit in (("drop-new-space", False), ("drop-new-space-over", True)):
        if not cam.wanted(f"state-{name}"):
            continue
        in_sidebar(cam.m, """doc.documentElement.dataset.dragging = "tab"; const plus = doc.querySelector(".new-space");
          if (plus) { plus.hidden = false; plus.classList.toggle("drop-into", args[0]); }""", lit)
        cam.shoot(f"state-{name}")
        in_sidebar(cam.m, """delete doc.documentElement.dataset.dragging; const plus = doc.querySelector(".new-space");
          if (plus) { plus.hidden = true; plus.classList.remove("drop-into"); }""")


def keys(m, *keys_down):
    """Real key presses, to wherever the keyboard is: with keyboard_in_sidebar, the sidebar."""
    acts = [{"type": "keyDown", "value": k} for k in keys_down] + [{"type": "keyUp", "value": k} for k in reversed(keys_down)]
    m.cmd("WebDriver:PerformActions", {"actions": [{"type": "key", "id": "kb", "actions": acts}]})
    m.cmd("WebDriver:ReleaseActions")


def keyboard_in_sidebar(m):
    m.js(CHROME + """w.focus(); const outer = w.SidebarController.browser; outer.focus(); await wait(100);
      outer.contentDocument.getElementById("webext-panels-browser").focus(); await wait(300); return 1;""")


def keyboard(cam):
    """For real, with the keyboard in the sidebar: the cursor on a row (its one ring), on a
    tile, and a menu opened from the keys (⇧F10), its first item with the keyboard."""
    m = cam.m
    if not cam.wanted("keys-"):
        return
    select(m, on_tab(PERSONAL), PERSONAL["ctx"])
    cam.mouse_away()
    keyboard_in_sidebar(m)
    DOWN, HOME, F10, SHIFT, ESC = "\ue015", "\ue011", "\ue03a", "\ue008", "\ue00c"
    keys(m, DOWN)
    keys(m, DOWN)
    cam.shoot("keys-cursor-row")
    keys(m, SHIFT, F10)
    in_sidebar(m, """await until(() => !doc.getElementById("menu").hidden, "the menu");""")
    cam.shoot("keys-menu")
    keys(m, ESC)
    keys(m, HOME)
    cam.shoot("keys-cursor-tile")
    in_sidebar(m, """doc.activeElement?.blur();""")


def agent_note(cam):
    """By hand: the note an agent left on a tab in For you, on its own line under the title
    (sidebar/agent.js draws it from the view; an agent is not run here)."""
    select(cam.m, on_tab(PERSONAL), PERSONAL["ctx"])
    in_sidebar(cam.m, """const row = doc.querySelector("#tabs .folder .tab"); if (!row) return;
      const note = doc.createElement("span"); note.className = "agent-note";
      note.textContent = "I compared the three offers; this one has the shortest notice period and no fee.";
      row.querySelector(".title").after(note); row.classList.add("noted");""")
    cam.shoot("state-agent-note")
    in_sidebar(cam.m, """const row = doc.querySelector("#tabs .tab.noted"); row?.querySelector(".agent-note")?.remove(); row?.classList.remove("noted");""")


def notices(cam):
    """By hand, with made-up words: the real ones take a fault."""
    select(cam.m, on_tab(PERSONAL), PERSONAL["ctx"])
    in_sidebar(cam.m, """doc.getElementById("hiding").hidden = false; doc.getElementById("ask-hiding").hidden = false;
      doc.getElementById("problem").hidden = false; doc.querySelector("#problem .text").textContent = 'Live folder "Pull requests" is not updating: GitHub wants you to sign in again (gh auth login)';""")
    cam.shoot("state-notices")
    in_sidebar(cam.m, """doc.getElementById("hiding").hidden = true; doc.getElementById("ask-hiding").hidden = true; doc.getElementById("problem").hidden = true;""")


def space_rename(cam):
    """The line with the space's name as a box, as Rename in a space's menu makes it."""
    select(cam.m, on_tab(PERSONAL), PERSONAL["ctx"])
    in_sidebar(cam.m, """page.openSpaceBox(doc.documentElement.dataset.space);""")
    cam.shoot("state-space-rename")
    in_sidebar(cam.m, """doc.querySelector(".space-box")?.dispatchEvent(new page.KeyboardEvent("keydown", clone({key: "Escape", bubbles: true})));""")


def quiet_lines(cam):
    """The quiet line with Undo over the end of the list, and an agent's line under it. By
    hand, with made-up words: the real ones take a close and an agent at work. Also narrow,
    where the words fade out."""
    select(cam.m, on_tab(PERSONAL), PERSONAL["ctx"])
    for px, text, agent in ((WIDTH, "2 tabs closed", "Agent: read the page Weather for Oslo"),
                            (220, "Studio: calendar.example.org always opens here", "Agent: left you a tab from calendar.example.org")):
        in_sidebar(cam.m, """const [text, agent] = args;
          doc.querySelector("#note .text").textContent = text; doc.querySelector("#note .act").hidden = false; doc.getElementById("note").classList.add("shown");
          const line = doc.getElementById("agent-line"); line.hidden = false; line.querySelector(".agent-action").textContent = agent;""", text, agent)
        cam.width(px)
        cam.shoot("state-quiet-lines" + ("" if px == WIDTH else f"-{px}"))
    cam.width(WIDTH)
    in_sidebar(cam.m, """doc.getElementById("note").classList.remove("shown"); doc.getElementById("agent-line").hidden = true;""")


def picked(cam):
    """Three of today's tabs picked, and then carried over a folder: the drop's mark must not
    read as one more picked row. By hand: a drag needs a drag session."""
    select(cam.m, on_tab(PERSONAL), PERSONAL["ctx"])
    pick = """for (const r of [...doc.querySelectorAll("#tabs > .row.tab")].slice(1, 4)) r.classList.toggle("picked", args[0]);"""
    in_sidebar(cam.m, pick, True)
    cam.shoot("state-picked")
    in_sidebar(cam.m, """doc.body.classList.add("carrying"); doc.querySelector(args[0]).classList.add("drop-into");""", FOLDER_HEAD)
    cam.shoot("state-picked-drop")
    in_sidebar(cam.m, """doc.body.classList.remove("carrying"); doc.querySelector(args[0]).classList.remove("drop-into");""", FOLDER_HEAD)
    in_sidebar(cam.m, pick, False)


def bar_marks(cam):
    """What a space's dot can say besides its colour: sound (Personal plays), and by hand news
    (Work), an agent at work and a tab it left you (Studio). Also as it is while a tab is
    dragged, with the place to drop it for a new space, under the pointer."""
    select(cam.m, on_tab(PERSONAL), PERSONAL["ctx"])
    marks = """const dot = ctx => doc.querySelector(`#spaces .space[data-space="firefox-container-${ctx}"]`), [on] = args;
      dot(2).classList.toggle("news", on); dot(3).classList.toggle("agent-active", on); dot(3).classList.toggle("agent-left", on);
      const drop = doc.querySelector(".new-space"); drop.hidden = !on; drop.classList.toggle("drop-into", on);"""
    in_sidebar(cam.m, marks, True)
    for px in (220, WIDTH):
        cam.width(px)
        cam.shoot(f"state-bar-marks-{px}")
    in_sidebar(cam.m, marks, False)


def little_window(cam):
    """A small window's row above the bar, by hand (a real one takes a link from another app),
    at rest and with the pointer on it, at the widths where Keep has least room."""
    select(cam.m, on_tab(PERSONAL), PERSONAL["ctx"])
    in_sidebar(cam.m, """doc.getElementById("little").append(page.littleRow(clone({id: -1, title: "Ferry timetable, summer 2027", space: "Personal", icon: args[0]})));""", ICONS["globe"])
    cam.shoot("state-little-window")
    for px in (220, WIDTH, 480):
        cam.width(px)
        if cam.point_at("#little .row"):
            cam.shoot(f"hover-little-window-{px}")
    cam.mouse_away()
    cam.width(WIDTH)
    in_sidebar(cam.m, """doc.getElementById("little").replaceChildren();""")


def archived(cam):
    """Tidier's own list of what was closed and archived, over the list. Two tabs are closed
    for it, so this comes after the other pictures of Personal."""
    m = cam.m
    select(m, on_tab(PERSONAL), PERSONAL["ctx"])
    gone = [m.pages + t["path"] for t in PERSONAL["tabs"] if t["title"] in ("Cinnamon buns: a recipe", "Accounts and savings")]
    m.js(CHROME + """for (const url of args[0]) gB.removeTab(byUrl(url)); await wait(1500); return 1;""", gone)
    in_sidebar(m, """page.openArchived(); await until(() => doc.querySelector("#archived.open .rows .row"), "archived rows");""")
    cam.shoot("state-archived")
    if cam.point_at("#archived .rows .row"):
        cam.shoot("hover-archived-row")
    cam.mouse_away()
    in_sidebar(m, """page.closeArchived();""")


# The command bar is a panel of Firefox's in the window (commandbar.js), which Firefox draws
# apart from the window: a picture of the window does not have it. Its page is drawn by
# itself (bar-*), and laid over the window's picture where the panel stands (window-bar-*),
# with the panel's corners and shadow drawn by hand.
# Marionette cannot be pointed at a panel's page, nor do the keys it sends reach one: both
# go through the page's own process.
BAR_PANEL = CHROME + """
  const bar = () => { const b = [...w.document.querySelectorAll("panel browser")].find(b => (b.currentURI?.spec || "").includes("/commandbar/commandbar.html")), p = b?.closest("panel");
    return p && p.state === "open" ? {panel: p, browser: b} : null; };
  const inBar = source => { const mm = bar().browser.messageManager, id = "shoot:bar:" + Math.random();
    const got = new Promise(r => mm.addMessageListener(id, function heard(msg) { mm.removeMessageListener(id, heard); r(msg.data); }));
    mm.loadFrameScript("data:," + encodeURIComponent("(async () => { const doc = content.document; " + source + " })().then(v => sendAsyncMessage(" + JSON.stringify(id) + ", v ?? null), e => sendAsyncMessage(" + JSON.stringify(id) + ", {error: String(e)}));"), false);
    return Promise.race([got, wait(4000).then(() => ({error: "no answer"}))]); };
  const drawBar = async () => { const b = bar().browser, box = b.getBoundingClientRect();
    return b.browsingContext.currentWindowGlobal.drawSnapshot(new w.DOMRect(0, 0, box.width, box.height), w.devicePixelRatio, "rgb(255,255,255)"); };
  const png = bitmapOrCanvas => { if (bitmapOrCanvas.toDataURL) return bitmapOrCanvas.toDataURL("image/png").split(",")[1];
    const c = w.document.createElementNS("http://www.w3.org/1999/xhtml", "canvas"); c.width = bitmapOrCanvas.width; c.height = bitmapOrCanvas.height; c.getContext("2d").drawImage(bitmapOrCanvas, 0, 0); return png(c); };
"""


def open_bar(cam):
    """The bar, opened by its key in the main window; whether it came, with its rows and the keyboard."""
    m = cam.m
    select(m, on_tab(PERSONAL), PERSONAL["ctx"])
    # (Firefox opens no second panel beside its own note about hidden tabs.)
    m.js(CHROME + """w.document.getElementById("extension-notification-panel")?.hidePopup?.();
      w.focus(); for (let i = 0; i < 100 && Services.focus.activeWindow !== w; i++) await wait(50); gB.selectedBrowser.focus(); await wait(200); return 1;""")
    keys = [{"type": "keyDown", "value": c} for c in ("", "", "k")] + [{"type": "keyUp", "value": c} for c in ("k", "", "")]
    m.cmd("WebDriver:PerformActions", {"actions": [{"type": "key", "id": "kb", "actions": keys}]})
    m.cmd("WebDriver:ReleaseActions")
    there = m.js(BAR_PANEL + """for (let i = 0; i < 100 && !bar(); i++) await wait(50);
      if (!bar()) return false;
      for (let i = 0; i < 100; i++) { const r = await inBar("return doc.hasFocus() && !!doc.documentElement.dataset.readyMs;"); if (r === true) break; await wait(50); }
      await wait(600); return true;""")
    if not there:
        print("(the command bar did not open: no pictures of it)", flush=True)
    return there


def close_bar(cam):
    cam.m.js(BAR_PANEL + """bar()?.panel.hidePopup(); for (let i = 0; i < 100 && bar(); i++) await wait(50); w.focus(); await wait(500); return 1;""")
    cam.current = None  # the scheme was set without the sidebar: the next picture sets it again


def bar_scheme(m, scheme):
    # Not cam.scheme: that waits in the sidebar, and the keyboard is the bar's now.
    m.js(BAR_PANEL + """const [dark] = args;
      Services.prefs.setIntPref("ui.systemUsesDarkTheme", dark ? 1 : 0);
      Services.prefs.setIntPref("layout.css.prefers-color-scheme.content-override", dark ? 0 : 1);
      for (let i = 0; i < 40 && (await inBar("return content.matchMedia('(prefers-color-scheme: dark)').matches;")) !== dark; i++) await wait(50);
      await wait(300); return 1;""", scheme == "dark")


def command_bar(cam):
    """The command bar, empty and with something typed, and a search shortcut offered and
    chosen, in both schemes. Each step's keys come after the one before."""
    m = cam.m
    if not cam.wanted("bar") or not open_bar(cam):
        return
    try:
        for step, keys in (("empty", []), ("typed", list("spa")), ("shortcut", ["Backspace"] * 3 + list("yt")), ("engine", ["Tab", *"lofi"])):
            if keys:
                m.js(BAR_PANEL + """await inBar(`const tip = Cc["@mozilla.org/text-input-processor;1"].createInstance(Ci.nsITextInputProcessor);
                  tip.beginInputTransactionForTests(content);
                  for (const key of ${JSON.stringify(args[0])}) {
                    const e = new content.KeyboardEvent("", {key, code: key.length > 1 ? key : "Key" + key.toUpperCase()}), flags = key.length > 1 ? tip.KEY_NON_PRINTABLE_KEY : 0;
                    tip.keydown(e, flags); tip.keyup(e, flags);
                  }`);
                  await wait(600); return 1;""", keys)
            for scheme in SCHEMES:
                name = f"bar-{step}-{scheme}"
                if not cam.wanted(name):
                    continue
                bar_scheme(m, scheme)
                cam.write(name, m.js(BAR_PANEL + "return png(await drawBar());"))
    finally:
        close_bar(cam)


# A window drawn as it is, sidebar or not: the command bar's own, or the main one with its
# sidebar closed. (WHOLE_WINDOW draws the sidebar again on top, which needs one.)
PLAIN_WINDOW = """
  const {setTimeout: sT} = ChromeUtils.importESModule("resource://gre/modules/Timer.sys.mjs");
  const wait = ms => new Promise(r => sT(r, ms));
  const [popup] = args;
  const w = [...Services.wm.getEnumerator("navigator:browser")].find(x => x.toolbar.visible !== popup);
  if (!w) return null;
  for (const a of w.document.getAnimations()) { try { a.finish(); } catch (e) {} }
  await wait(300);
  const shot = await w.browsingContext.currentWindowGlobal.drawSnapshot(new w.DOMRect(0, 0, w.innerWidth, w.innerHeight), w.devicePixelRatio, "rgb(255,255,255)");
  const canvas = w.document.createElementNS("http://www.w3.org/1999/xhtml", "canvas");
  canvas.width = shot.width; canvas.height = shot.height;
  canvas.getContext("2d").drawImage(shot, 0, 0);
  return canvas.toDataURL("image/png").split(",")[1];
"""


def window_edges(cam):
    """The window where the dotfiles' userChrome.css meets what is not an ordinary page: a page
    with no container selected (the settings page), the sidebar closed, and the command bar
    floating over the page."""
    m = cam.m
    select(m, on_tab(PERSONAL), PERSONAL["ctx"])
    # The settings page has no container: the window keeps the space's tint around it.
    m.js(CHROME + """const t = gB.addTrustedTab("moz-extension://" + JSON.parse(Services.prefs.getStringPref("extensions.webextensions.uuids"))[args[0]] + "/settings/settings.html", {inBackground: false});
      await wait(1500); return 1;""", testfirefox.EXT_ID)
    cam.shoot("window-no-container", whole_window=True)
    m.js(CHROME + """gB.removeTab(gB.tabs.find(t => t.linkedBrowser.currentURI.spec.endsWith("/settings/settings.html"))); await wait(300); return 1;""")
    select(m, on_tab(PERSONAL), PERSONAL["ctx"])
    # The command bar, floating in the window.
    if cam.wanted("window-bar"):
        bar_window(cam)
    sidebar_closed(cam)


def bar_window(cam):
    """The window with the bar floating in it, where the dotfiles' stylesheet puts it."""
    m = cam.m
    if not open_bar(cam):
        return
    try:
        for scheme in SCHEMES:
            if not cam.wanted(f"window-bar-{scheme}"):
                continue
            bar_scheme(m, scheme)
            window = m.js(WHOLE_WINDOW)
            # The panel's corners are Firefox's to draw, from what the stylesheet says of them,
            # and its shadow is the Mac's own: the corners read from the panel, and both drawn
            # here by hand.
            shot = m.js(BAR_PANEL + """const [window64] = args, scale = w.devicePixelRatio, {panel} = bar();
              const at = panel.getOuterScreenRect(), x = (at.x - w.mozInnerScreenX) * scale, y = (at.y - w.mozInnerScreenY) * scale;
              const style = w.getComputedStyle(panel), radius = (parseFloat(style.getPropertyValue("--panel-border-radius")) || 8) * scale;
              const page = await drawBar();
              const under = new w.Image(); under.src = "data:image/png;base64," + window64; await under.decode();
              const canvas = w.document.createElementNS("http://www.w3.org/1999/xhtml", "canvas"); canvas.width = under.width; canvas.height = under.height;
              const c = canvas.getContext("2d");
              c.drawImage(under, 0, 0);
              const shape = () => { c.beginPath(); c.roundRect(x, y, page.width, page.height, radius); };
              c.save(); c.shadowColor = "rgba(0,0,0,.25)"; c.shadowBlur = 40 * scale; c.shadowOffsetY = 12 * scale; c.fillStyle = "#fff"; shape(); c.fill(); c.restore();
              c.save(); shape(); c.clip(); c.drawImage(page, x, y); c.restore();
              return png(canvas);""", window)
            cam.write(f"window-bar-{scheme}", shot)
    finally:
        close_bar(cam)


def sidebar_closed(cam):
    """The sidebar closed (not compact mode): the toolbar goes back to the top."""
    m = cam.m
    for scheme in SCHEMES:
        if not cam.wanted(f"window-sidebar-closed-{scheme}"):
            continue
        cam.scheme(scheme)
        m.js(CHROME + """w.SidebarController.hide(); await wait(600); return 1;""")
        shot = m.js(PLAIN_WINDOW, False)
        m.js(CHROME + """await w.SidebarController.show("_6844a953-9931-4334-9ff6-257c246485cb_-sidebar-action"); for (let i = 0; i < 100 && !w.document.getElementById("sidebar").contentDocument?.getElementById("webext-panels-browser"); i++) await wait(100);
          await wait(1500); return 1;""")
        if shot:
            cam.write(f"window-sidebar-closed-{scheme}", shot)
    in_sidebar(m, """await until(() => doc.documentElement.dataset.space, "the sidebar again");""")


def scrolled(cam):
    select(cam.m, on_tab(WORK), WORK["ctx"])
    # With the scrollbar, as while you scroll: here it stays, unlike everywhere else (main).
    cam.m.js("""Services.prefs.setIntPref("ui.scrollbarFadeBeginDelay", 60000); return 1;""")
    in_sidebar(cam.m, """doc.getElementById("tabs").scrollTop = 420;""")
    cam.shoot("state-scrolled")
    cam.m.js("""Services.prefs.setIntPref("ui.scrollbarFadeBeginDelay", 0); return 1;""")
    in_sidebar(cam.m, """doc.getElementById("tabs").scrollTop = 0;""")


def folder_icons(cam):
    """Folders with icons of their own (an emoji their name starts with), one of them closed, beside
    one with the folder sign. Named back after."""
    if not cam.wanted("state-folder-icons"):
        return
    m = cam.m
    select(m, on_tab(PERSONAL), PERSONAL["ctx"])
    names = in_sidebar(m, """const port = await connect(), icons = ["📚", "🎧", "🧪"];
      const folders = port.view().folders.filter(f => !f.live), was = folders.map(f => [f.key, f.name]);
      folders.slice(0, 2).forEach((f, i) => port.send({type: "renameFolder", key: f.key, name: icons[i] + " " + f.name}));
      await until(() => doc.querySelectorAll("#tabs .folder .chevron.emoji").length >= Math.min(2, folders.length), "the folders' icons");
      port.close();
      return was;""")
    cam.shoot("state-folder-icons")
    in_sidebar(m, """const port = await connect();
      for (const [key, name] of args[0]) port.send({type: "renameFolder", key, name});
      await until(() => !doc.querySelector("#tabs .folder .chevron.emoji"), "the folders as they were");
      port.close();""", names)


def away_mark(cam):
    """The tab you are on, scrolled out of the part of the list you see: the line at the edge it
    lies beyond, in the space's colour."""
    if not cam.wanted("state-away-mark"):
        return
    select(cam.m, on_tab(WORK), WORK["ctx"])
    # (The tab you are on there can be an essential, which is always in view: so one in the list.)
    in_sidebar(cam.m, """const list = doc.getElementById("tabs"), port = await connect();
      if (!list.querySelector(".tab.active")) port.send({type: "select", tabId: Number(list.querySelector(".tab:not(.unloaded)").dataset.tab)});
      await until(() => list.querySelector(".tab.active"), "a tab in the list selected");
      port.close();
      const row = list.querySelector(".tab.active").getBoundingClientRect(), box = list.getBoundingClientRect();
      list.scrollTop += row.top < box.top + box.height / 2 ? row.bottom - box.top + 40 : -(box.bottom - row.top + 40);
      await until(() => !doc.getElementById("away-up").hidden || !doc.getElementById("away-down").hidden, "the line at the list's edge");""")
    cam.shoot("state-away-mark")
    # And at the other edge, with the list scrolled the other way from it.
    in_sidebar(cam.m, """const list = doc.getElementById("tabs"), up = !doc.getElementById("away-up").hidden;
      list.scrollTop = up ? 0 : list.scrollHeight;
      const row = list.querySelector(".tab.active").getBoundingClientRect(), box = list.getBoundingClientRect();
      if (row.bottom > box.top && row.top < box.bottom) list.scrollTop += up ? -(box.bottom - row.top + 40) : row.bottom - box.top + 40;
      await sleep(300);""")
    if in_sidebar(cam.m, """return !doc.getElementById("away-up").hidden || !doc.getElementById("away-down").hidden;"""):
        cam.shoot("state-away-mark-other-edge")
    in_sidebar(cam.m, """doc.getElementById("tabs").scrollTop = 0;""")


def restart_line(cam):
    """By hand: the line that says Firefox must be started again, which the real one takes a
    changed stylesheet and Tidier's helper program to show."""
    if not cam.wanted("state-restart-line"):
        return
    select(cam.m, on_tab(PERSONAL), PERSONAL["ctx"])
    in_sidebar(cam.m, """doc.getElementById("restart").hidden = false;""")
    cam.shoot("state-restart-line")
    in_sidebar(cam.m, """doc.getElementById("restart").hidden = true;""")


def swipe(cam):
    """A third of the way through a swipe on the trackpad to the next space: the list, and
    the space coming in beside it. Held there by hand: a real swipe ends when the fingers
    pause, so a wheel that goes one pixel to and fro keeps it going while it is looked at."""
    if not cam.wanted("state-swipe"):
        return
    m, box = cam.m, cam.sidebar_box()
    select(m, on_tab(WORK), WORK["ctx"])  # so the sidebar has drawn it, as it has when you swipe to it
    select(m, on_tab(PERSONAL), PERSONAL["ctx"])
    m.js(CHROME + """Services.prefs.setIntPref("ui.prefersReducedMotion", 0);
      w.__swipeHeld = true;
      (async () => { for (let d = 1; w.__swipeHeld; d = -d) { w.windowUtils.sendWheelEvent(args[0], args[1], d, 0, 0, 0, 0, 0, 0, 0); await wait(15); } })();
      await wait(200); return 1;""", box["x"] + box["width"] / 2, box["y"] + box["height"] / 2)
    try:
        in_sidebar(m, """const list = doc.getElementById("tabs");
          for (let i = 0; i < 12 + Math.round(content.innerWidth / 3); i++) {
            for (const t = content.performance.now(); content.performance.now() - t < 3;);
            list.dispatchEvent(new page.WheelEvent("wheel", clone({bubbles: true, deltaX: 1, deltaY: 0, deltaMode: 0})));
          }
          await until(() => doc.querySelector("#swipe .pane.next .list"), "the next space beside the list");""")
        cam.shoot("state-swipe")
    finally:
        m.js(CHROME + """w.__swipeHeld = false; Services.prefs.clearUserPref("ui.prefersReducedMotion"); return 1;""")
    in_sidebar(m, """await until(() => doc.getElementById("swipe").hidden, "the list back in its place");""")


def away(cam):
    """A saved tab that has been browsed on in, off the page it was saved on: the stroke before its
    title, and under the mouse the arrow over its icon that takes it back and the line that says
    closing only unloads it. Then an essential off its page: the stroke beside the icon of the tile
    you are on, and the arrow in the icon's place under the mouse. Taken back after."""
    essential_away(cam)
    if not (cam.wanted("state-saved-tab-away") or cam.wanted("hover-saved-tab-away")):
        return
    m, moving, elsewhere = cam.m, PERSONAL["folders"][0]["tabs"][0], PERSONAL["tabs"][0]
    select(m, on_tab(PERSONAL), PERSONAL["ctx"])
    tab = in_sidebar(m, """const t = (await page.browser.tabs.query(clone({windowId: (await page.browser.windows.getCurrent()).id}))).find(x => x.url === args[0]);
      await page.browser.tabs.update(t.id, clone({url: args[1] + "?elsewhere"}));
      await until(() => doc.querySelector(`#tabs .tab[data-tab="${t.id}"] .away`), "the saved tab off its page");
      doc.querySelector(`#tabs .tab[data-tab="${t.id}"]`).scrollIntoView(clone({block: "center"}));
      return t.id;""", m.pages + moving["path"], m.pages + elsewhere["path"])
    cam.shoot("state-saved-tab-away")
    if cam.wanted("hover-saved-tab-away") and cam.point_at(f'#tabs .tab[data-tab="{tab}"]'):
        cam.shoot("hover-saved-tab-away")
    cam.mouse_away()
    in_sidebar(m, """const port = await connect();
      port.send({type: "tabAction", action: "backToSaved", tabIds: [args[0]]});
      await until(() => !doc.querySelector(`#tabs .tab[data-tab="${args[0]}"] .away`), "the saved tab back on its page");
      port.close();""", tab)


def essential_away(cam):
    if not (cam.wanted("state-essential-away") or cam.wanted("hover-essential-away")):
        return
    m, mail, elsewhere = cam.m, PERSONAL["essentials"][0], PERSONAL["tabs"][0]
    select(m, on_tab(PERSONAL), PERSONAL["ctx"])
    tab = in_sidebar(m, """const t = (await page.browser.tabs.query(clone({windowId: (await page.browser.windows.getCurrent()).id, pinned: true}))).find(x => x.url === args[0]);
      await page.browser.tabs.update(t.id, clone({active: true}));
      await page.browser.tabs.update(t.id, clone({url: args[1] + "?elsewhere"}));
      await until(() => doc.querySelector(`#essentials .tile.active.away[data-tab="${t.id}"]`), "the essential off its page");
      return t.id;""", m.pages + mail["path"], m.pages + elsewhere["path"])
    cam.mouse_away()
    cam.shoot("state-essential-away")
    if cam.wanted("hover-essential-away") and cam.point_at(f'#essentials .tile[data-tab="{tab}"]'):
        cam.shoot("hover-essential-away")
    cam.mouse_away()
    in_sidebar(m, """const port = await connect();
      port.send({type: "tabAction", action: "backToSaved", tabIds: [args[0]]});
      await until(() => !doc.querySelector(`#essentials .tile.away[data-tab="${args[0]}"]`), "the essential back on its page");
      port.close();""", tab)
    select(m, on_tab(PERSONAL), PERSONAL["ctx"])


def under_the_hand(cam):
    """What a hand leaves for a moment: the quiet line in its room, and a saved tab just unloaded
    under the mouse. (A row that closes folds away in a moment: nothing of it stays to be shown.)"""
    m = cam.m
    select(m, on_tab(WORK), WORK["ctx"])
    if cam.wanted("state-quiet-line"):
        in_sidebar(m, """const port = await connect(), ids = port.view().tabs.filter(t => !t.active).slice(0, 2).map(t => t.id);
          for (const tabId of ids) port.send({type: "close", tabId});
          await until(() => port.view().note, "the quiet line");
          port.close();""")
        cam.shoot("state-quiet-line")
        in_sidebar(m, """const port = await connect(), n = port.view().tabs.length;
          port.send({type: "undo", note: port.view().note.id});
          await until(() => port.view().tabs.length === n + 2, "the tabs back");
          port.close();""")
    at = cam.wanted("state-saved-tab-unloaded") and cam.point_at("#tabs .folder .row.tab:not(.active):not(.unloaded) .close")
    if at:
        cam.mouse(*at, {"type": "pointerDown", "button": 0}, {"type": "pointerUp", "button": 0})
        cam.m.cmd("WebDriver:ReleaseActions")
        in_sidebar(m, """await until(() => doc.querySelector("#tabs .still-dim"), "the row unloaded");""")
        cam.mouse(*at)
        cam.shoot("state-saved-tab-unloaded")
    cam.mouse_away()


def empty_spaces(cam):
    """A space is without tabs for a moment only: going there opens a new tab, as does closing
    its last one. So this is what an empty space looks like in use."""
    m, ctx = cam.m, EMPTY["ctx"]
    in_sidebar(m, """doc.querySelector(`#spaces .space[data-space="${args[0]}"]`).click();
      await until(() => doc.documentElement.dataset.space === args[0] && doc.querySelector("#tabs .tab"), "the empty space");""", f"firefox-container-{ctx}")
    cam.shoot("state-empty-space")
    # No essentials: tabs, loaded and unloaded.
    urls = [m.pages + t["path"] for t in (T("Timetables", "globe"), T("Hotels near the station", "star"))]
    m.js(CHROME + """const [urls, ctx] = args;
      for (const url of urls) gB.addTrustedTab(url, {userContextId: ctx, inBackground: true});
      for (let i = 0; i < 100 && urls.some(u => !byUrl(u)?.image); i++) await wait(50);
      gB.discardBrowser(byUrl(urls[1])); await wait(300); return 1;""", urls, ctx)
    cam.shoot("state-no-essentials")
    # A tab dragged there: the space's name is where the first essential goes, and says so.
    if cam.wanted("state-drop-first-essential"):
        in_sidebar(m, """doc.documentElement.dataset.dragging = "tab";""")
        cam.shoot("state-drop-first-essential")
        in_sidebar(m, """doc.getElementById("space-name").classList.add("drop-into");""")
        cam.shoot("state-drop-first-essential-over")
        in_sidebar(m, """delete doc.documentElement.dataset.dragging; doc.getElementById("space-name").classList.remove("drop-into");""")
    # No tabs: only essentials, the selected one among them.
    m.js(CHROME + """const [urls, ctx] = args;
      gB.selectedTab = byUrl(urls[0]); await wait(200);
      for (const url of urls) { gB.pinTab(byUrl(url)); await wait(100); }
      for (const t of [...gB.tabs]) if (t.userContextId === ctx && !t.pinned) gB.removeTab(t);
      await wait(500); return 1;""", urls, ctx)
    cam.shoot("state-no-tabs")


def few_essentials(cam):
    """Three, two and one essentials, at every width. Goes on from empty_spaces: only the
    two essentials it left in that space, and tabs unpinned here stay in the list."""
    m, ctx = cam.m, EMPTY["ctx"]
    url = m.pages + T("Trains", "globe")["path"]
    m.js(CHROME + """const [url, ctx] = args; gB.addTrustedTab(url, {userContextId: ctx, inBackground: true});
      for (let i = 0; i < 100 && !byUrl(url)?.image; i++) await wait(50);
      gB.pinTab(byUrl(url)); await wait(400); return 1;""", url, ctx)
    for count in (3, 2, 1):
        for px in WIDTHS:
            cam.width(px)
            cam.shoot(f"state-essentials-{count}-{px}")
        m.js(CHROME + """const pinned = gB.tabs.filter(t => t.pinned && t.userContextId === args[0]);
          gB.unpinTab(pinned.at(-1)); await wait(400); return 1;""", ctx)
    cam.width(WIDTH)


def icons_that_vanish(cam):
    """All black and all white, loaded and unloaded, on the same list. Goes on from few_essentials."""
    m, ctx = cam.m, EMPTY["ctx"]
    tabs = (("A black mark", "mark", False), ("A black mark, unloaded", "mark", True), ("A white mark", "white", False), ("A white mark, unloaded", "white", True))
    urls = [(m.pages + T(title, icon)["path"], off) for title, icon, off in tabs]
    m.js(CHROME + """const [urls, ctx] = args;
      for (const [url] of urls) gB.addTrustedTab(url, {userContextId: ctx, inBackground: true});
      for (let i = 0; i < 100 && urls.some(([u]) => !byUrl(u)?.image); i++) await wait(50);
      for (const [url, off] of urls) if (off) gB.discardBrowser(byUrl(url));
      await wait(400); return 1;""", urls, ctx)
    cam.shoot("state-black-and-white-icons")


# What the page shows only now and then, with made-up words: a notice, the line after a move
# from Sidebery, what its export brought, a copy to take in.
SETTINGS_IN_FULL = """
  const $ = id => document.getElementById(id), add = (parent, tag, cls, text) => { const e = document.createElement(tag); e.className = cls; e.textContent = text; parent.append(e); return e; };
  add($("notices"), "p", "notice", "Tidier could not read the record of its folders, and is working from the copy made this morning.");
  $("allow-hiding").hidden = $("merge").hidden = false;
  // Right after moving over (aftermove.js), in a window that came over without the sidebar.
  $("moved-section").hidden = $("moved").hidden = $("moved-ask").hidden = $("windows-without").hidden = $("show-sidebar").hidden = false;
  $("windows-without-text").textContent = "This window does not show Tidier's sidebar yet, so not its list of tabs.";
  for (const text of ["Tidier now does what Sidebery did here, with its own sidebar, spaces and folders: 5 folders and 23 tabs came over, 2 of the folders closed, as in Sidebery. A copy of everything was taken first.",
                      "Sidebery is no longer needed: turn it off or remove it in about:addons."]) add($("moved"), "span", "note-line", text);
  $("sidebery-result").textContent = "Took in 2 rules and the order of 3 spaces.";
  for (const [name, on] of [["Personal: 7 essentials, 3 folders, 12 saved tabs", true], ["Work: 12 essentials, 2 folders, 30 saved tabs", false]]) {
    const line = add($("merge-spaces"), "label", "line", "");
    const box = document.createElement("input");
    box.type = "checkbox"; box.checked = on;
    line.append(box, name);
  }
  $("merge-result").textContent = "Took in 7 essentials, 3 folders and 12 saved tabs. Nothing here was removed.";
  document.querySelectorAll("details.folded").forEach(d => { d.open = true; }); // everything under Other settings, opened
  document.querySelectorAll("#spaces .space-card .more")[1]?.click(); // a space's More: its colour and icon, as the sidebar's
  // The miniatures: the sidebar as the second space has it, pointed at in the list, and a tab
  // that is unloaded before it is closed (typed, not saved).
  document.querySelectorAll("#spaces .space-card")[1]?.dispatchEvent(new PointerEvent("pointerover", { bubbles: true }));
  $("unload-hours").value = 3; $("unload-hours").dispatchEvent(new Event("input"));
  if ($("keys-extra").hidden) $("keys-more").click(); // the commands with no key, shown
  // Sync as it is with two other machines, one of which keeps a space to itself, and the question
  // turning it on asks, with a setup from another machine (made up, in this Firefox's own storage.sync).
  const W = window.wrappedJSObject ?? window, made = o => W.JSON.parse(JSON.stringify(o)), hours = h => Date.now() - h * 3600e3;
  const spaces = [...document.querySelectorAll("#spaces input[type=text]")].map(i => i.value);
  const syncOn = made({ on: true, waiting: false, problem: null, limit: 102400, bytes: 23000, left: [],
    me: { name: "Studio", named: true, declared: false },
    machines: [{ id: "a", name: "Studio", at: hours(0), here: true }, { id: "b", name: "Elvia Mac", at: hours(2), here: false }, { id: "c", name: "Laptop", at: hours(50), here: false }],
    spaces: spaces.map((name, i) => ({ id: "firefox-container-" + (i + 1), name, color: ["#37adff", "#ff9f00", "#51cd00", "#ff4bda"][i % 4],
      hidden: i === 2, declared: false, keptHere: i === 1, keptBy: i === 2 ? "Elvia Mac" : null })) });
  W.browser.storage.sync.set(made({ "1/m.0": [["s", "sw", 5, spaces[0] ?? "Work", "orange", "briefcase"]],
    "1/sw.0": [["e", "k1", 5, "https://jira.example/", "Jira"], ["e", "k2", 5, "https://mail.example/", "Mail"], ["f", "f1", 5, "Reading"]],
    "m/b": ["Elvia Mac", "mac", hours(2)] })).then(() => W.askHowToStart())
    .then(() => new Promise(done => setTimeout(done, 1500))).then(() => W.drawSync(syncOn)); // (after the page has drawn what that write told it)
  return 1;
"""


def settings(cam):
    """The settings page, in a tab as it always is, with something in its lists; and with
    everything it can show, also as narrow as it can be."""
    m = cam.m
    if not cam.wanted("settings"):
        return
    in_sidebar(m, """await page.browser.runtime.sendMessage(clone({type: "settings:rules", rules: [{url: "calendar.example.org", space: "firefox-container-2"}, {url: "/^https:\\\\/\\\\/shop\\\\./", space: "firefox-container-1"}]}));""")
    m.js(CHROME + """const uuid = JSON.parse(Services.prefs.getStringPref("extensions.webextensions.uuids"))[args[0]];
      gB.selectedTab = gB.addTrustedTab("moz-extension://" + uuid + "/settings/settings.html", {}); await wait(800); return 1;""", testfirefox.EXT_ID)
    def page():
        m.cmd("Marionette:SetContext", {"value": "content"})
        for handle in m.cmd("WebDriver:GetWindowHandles"):
            m.cmd("WebDriver:SwitchToWindow", {"handle": handle, "focus": False})
            if "/settings/settings.html" in m.cmd("WebDriver:GetCurrentURL"):
                return

    def pictures(name):
        for scheme in SCHEMES:
            if cam.wanted(f"{name}-{scheme}"):
                cam.scheme(scheme)
                time.sleep(0.4)
                page()
                cam.write(f"{name}-{scheme}", m.cmd("WebDriver:TakeScreenshot", {"full": True}))
                m.chrome()

    pictures("settings")
    page()
    m.js(SETTINGS_IN_FULL)
    time.sleep(2.5)
    m.chrome()
    pictures("settings-in-full")
    page()
    m.js("""document.body.style.maxWidth = "340px"; return 1;""")
    m.chrome()
    pictures("settings-narrow")


def little_window_real(cam):
    """A link from another app (the row by hand is little_window), in a small window of its own: its row above the bar, at
    rest and under the mouse, at each width. The link reaches Firefox as on a Mac, through
    its own command line handler."""
    select(cam.m, on_tab(PERSONAL), PERSONAL["ctx"])
    main_window = """const main = () => [...Services.wm.getEnumerator("navigator:browser")].find(x => x.toolbar.visible);"""
    cam.m.js(CHROME + main_window + """
      Cc["@mozilla.org/browser/final-clh;1"].getService(Ci.nsICommandLineHandler).handle(Cu.createCommandLine(["-url", args[0]], Services.dirsvc.get("CurWorkD", Ci.nsIFile), Ci.nsICommandLine.STATE_REMOTE_AUTO));
      for (let i = 0; i < 100 && ![...Services.wm.getEnumerator("navigator:browser")].some(x => !x.toolbar.visible); i++) await wait(50);
      await wait(1500); main().focus(); await wait(500); return 1;""", cam.m.pages + "/with-title?little")
    in_sidebar(cam.m, """await until(() => doc.querySelector("#little .little"), "the small window's row");""")
    for px in WIDTHS:
        cam.width(px)
        cam.mouse_away()
        cam.shoot(f"state-little-{px}")
        if cam.point_at("#little .little .keep"):
            cam.shoot(f"hover-little-{px}")
    cam.width(WIDTH)
    cam.mouse_away()
    cam.m.js(CHROME + main_window + """for (const x of [...Services.wm.getEnumerator("navigator:browser")]) if (!x.toolbar.visible) x.close();
      await wait(800); main().focus(); await wait(300); return 1;""")


def moved(cam):
    """Two tabs moved to another space: one line says where they went, with Undo, which takes them back."""
    select(cam.m, on_tab(PERSONAL), PERSONAL["ctx"])
    if not cam.wanted("state-moved"):
        return
    in_sidebar(cam.m, """const port = await connect(), [titles, to] = args;
      const ids = port.view().tabs.filter(t => titles.includes(t.title)).map(t => t.id);
      for (const id of ids) port.send({type: "moveToSpace", tabId: id, space: to, leaving: ids});
      await until(() => doc.querySelector("#note .text")?.textContent.includes("moved"), "the line");
      port.close();""", ["Weather for Oslo", "Podcast: slow radio"], f"firefox-container-{WORK['ctx']}")
    cam.mouse_away()
    cam.shoot("state-moved")
    in_sidebar(cam.m, """doc.querySelector("#note .act").click();
      await until(() => [...doc.querySelectorAll("#tabs .tab .title")].some(t => t.textContent === "Weather for Oslo"), "Undo");""")


def no_space(cam):
    """A page that cannot be in a space (the settings page) is listed in the one it was opened in only."""
    if not cam.wanted("state-no-space"):
        return
    select(cam.m, on_tab(STUDIO), STUDIO["ctx"])
    in_sidebar(cam.m, """await page.browser.runtime.openOptionsPage(); await until(() => [...doc.querySelectorAll("#tabs .tab .title")].some(t => /Tidier/.test(t.textContent)), "the settings page's row");""")
    cam.mouse_away()
    cam.shoot("state-no-space-here")
    cam.shoot("window-no-space", whole_window=True)
    select(cam.m, on_tab(PERSONAL), PERSONAL["ctx"])
    cam.shoot("state-no-space-elsewhere")
    cam.m.js(CHROME + """for (const t of gB.tabs.filter(t => t.linkedBrowser.currentURI.spec.includes("/settings/settings.html"))) gB.removeTab(t); await wait(500); return 1;""")


def placeholder_on_show(cam):
    """A second window left on a placeholder whose page is in the window you use: it says which page it stands for."""
    if not cam.wanted("window-placeholder"):
        return
    select(cam.m, on_tab(STUDIO), STUDIO["ctx"])
    for scheme in sorted(SCHEMES, key=lambda s: s != cam.current):
        cam.scheme(scheme)
        png = cam.m.js(CHROME + """const [page] = args, other = w.OpenBrowserWindow(); other.__shot = true;
          for (let i = 0; i < 100 && !(other.gBrowser && other.gBrowser.tabs.length > 20); i++) await wait(100);
          await wait(2500); w.focus(); await wait(800);
          const ghost = other.gBrowser.tabs.find(t => t.linkedBrowser.currentURI.spec.includes("ghost.html") && !t.pinned && t.label === page);
          other.gBrowser.selectedTab = ghost; await wait(2500);
          const scale = other.devicePixelRatio, drawn = other.browsingContext.currentWindowGlobal;
          const all = await drawn.drawSnapshot(new other.DOMRect(0, 0, other.innerWidth, other.innerHeight), scale, "rgb(255,255,255)");
          const canvas = other.document.createElementNS("http://www.w3.org/1999/xhtml", "canvas");
          canvas.width = all.width; canvas.height = all.height; canvas.getContext("2d").drawImage(all, 0, 0);
          const out = canvas.toDataURL("image/png").split(",")[1];
          other.close(); await wait(1500); w.focus(); await wait(300);
          return out;""", "Grid systems")
        cam.write(f"window-placeholder-{scheme}", png)


STEPS = (space_by_space, hover, hover_more, menus, more_menus, folders_closed, live_closed, folder_rename, marks, keyboard, agent_note, notices, space_rename, quiet_lines, picked, bar_marks,
         little_window, little_window_real, command_bar, window_edges, archived, scrolled, swipe, away, under_the_hand, folder_icons, away_mark, restart_line, live_kinds, empty_spaces, few_essentials, icons_that_vanish, settings,
         moved, no_space, placeholder_on_show)


def take_pictures(cam):
    # What says it is remote controlled would otherwise be in every picture of the window.
    cam.m.js(CHROME + """w.document.documentElement.removeAttribute("remotecontrol"); return 1;""")
    for step in STEPS:
        # The sidebar's parts are being worked on, which is why it is being looked at:
        # one that has changed costs its pictures, not the others'.
        try:
            step(cam)
        except RuntimeError as err:
            print(f"(no pictures from {step.__name__}: {err})", flush=True)
            cam.m.chrome()


# --- Starting ---------------------------------------------------------------------------
def take_port(first=FIRST_PORT):
    """The first free port from `first` up, kept for this run with a lock: two runs
    starting at the same moment would otherwise both find the same port free."""
    for port in range(first, first + 50):
        lock = open(os.path.join(tempfile.gettempdir(), f"tidier-shoot-{port}.lock"), "w")
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            lock.close()
            continue
        with socket.socket() as probe:
            if probe.connect_ex(("127.0.0.1", port)):
                return port, lock
        lock.close()
    raise SystemExit(f"No free port from {first} up")


def main():
    parser = argparse.ArgumentParser(description="Pictures of what Tidier draws.")
    parser.add_argument("folder", help="where the PNGs go")
    parser.add_argument("--port", type=int, help=f"the test Firefox's Marionette port (default: the first free from {FIRST_PORT} up)")
    parser.add_argument("--scale", default="2", help="device pixels per CSS pixel (default: 2)")
    parser.add_argument("--only", default="", help="only pictures with one of these words in the name, with commas: hover,settings,dark")
    args = parser.parse_args()
    os.makedirs(args.folder, exist_ok=True)
    only = [word for word in args.only.split(",") if word]
    port, lock = (args.port, None) if args.port else take_port()

    start = time.time()
    testfirefox.TEST_PREFS.update({
        "layout.css.devPixelsPerPx": args.scale,
        # What comes and goes by itself would make two runs differ: a scrollbar that shows
        # for a moment when a list changes size, and the blink of a caret.
        "ui.scrollbarFadeBeginDelay": 0, "ui.scrollbarFadeDuration": 0, "ui.caretBlinkTime": 0,
    })
    with TestFirefox(port=port) as m:
        m.cmd("WebDriver:SetWindowRect", {"width": WINDOW[0], "height": WINDOW[1]})
        fill(m)
        filled = time.time()
        cam = Camera(m, args.folder, only)
        take_pictures(cam)
    print(f"{cam.count} pictures in {os.path.abspath(args.folder)} ({filled - start:.0f} s to set up, {time.time() - filled:.0f} s of pictures)")


if __name__ == "__main__":
    main()
