// Small pictures beside what you change on the settings page, so that a setting shows what it
// does before you go and look: Tidier's sidebar in a space's colour, with the bar of the spaces
// shown on this machine; and what becomes of a tab left alone. Drawn from what the page
// already has (spaces.js, settings.js), and again as it changes. Uses $ and el from settings.js.

// --- The sidebar, in miniature ----------------------------------------------------------
// The space it shows is the one under the pointer or the keyboard in a list of spaces, and
// otherwise the space of this window, as the sidebar beside the page has it.
let miniSpaces = [];
let miniPointed = null;

function drawSpaceMini(spaces = miniSpaces) {
  miniSpaces = spaces;
  const box = $("space-mini");
  if (!box || !spaces.length) return;
  const shownHere = id => !state?.order?.length || state.order.includes(id);
  const inBar = inBarOrder(spaces).filter(s => shownHere(s.id));
  const windowSpace = document.documentElement.dataset.space;
  const s = spaces.find(x => x.id === miniPointed) ?? spaces.find(x => x.id === windowSpace) ?? inBar[0] ?? spaces[0];
  const tile = () => el("span", { className: "mini-tile" });
  const row = width => el("span", { className: "mini-row" }, el("span", { className: "mini-dot" }), el("span", { className: "mini-line", style: `width:${width}%` }));
  const bar = el("div", { className: "mini-bar" }, ...inBar.map(x => {
    return el("span", { className: "mini-space" + (x.id === s.id ? " on" : "") }, spaceMark(x)); // spaces.js
  }));
  const side = el("div", { className: "mini-side own-accent" + (shownHere(s.id) ? "" : " away") },
    el("div", { className: "mini-tiles" }, tile(), tile(), tile()),
    el("span", { className: "mini-folder" }, el("span", { className: "mini-line", style: "width:46%" })),
    row(70), row(56), el("span", { className: "mini-gap" }), row(64), row(48), row(58),
    bar);
  side.style.setProperty("--accent", s.colour);
  const name = nameIcon(s.name).rest || s.name; // emoji.js: its icon is on the bar
  box.replaceChildren(side, el("span", { className: "mini-caption", textContent: shownHere(s.id) ? name : `${name}: not shown here` }));
}

// The space a line is about, in the list of spaces or in Shown here.
const miniSpaceOf = target => target?.closest?.("[data-space]")?.dataset.space ?? target?.closest?.("[data-mini-space]")?.dataset.miniSpace ?? null;
for (const list of ["spaces", "spaces-here"]) {
  const point = e => { const id = miniSpaceOf(e.target); if (id && id !== miniPointed) { miniPointed = id; drawSpaceMini(); } };
  const leave = () => { if (!$(list).matches(":hover") && !$(list).contains(document.activeElement)) { miniPointed = null; drawSpaceMini(); } };
  $(list).addEventListener("pointerover", point);
  $(list).addEventListener("focusin", point);
  $(list).addEventListener("pointerleave", leave);
  $(list).addEventListener("focusout", () => setTimeout(leave));
}

// --- What becomes of a tab left alone ---------------------------------------------------
// Three steps along a line: in use, unloaded after so many hours, closed into the archive
// after so many. One that is never done (0) is left out, and one that comes after the other
// cannot happen (a tab closed before it would be unloaded) and is left out too.
const miniHours = h => (h === 1 ? "1 hour" : h < 1 ? `${Math.round(h * 60)} minutes` : `${h} hours`);
function drawTabsMini() {
  const box = $("tabs-mini");
  if (!box) return;
  const unload = Number($("unload-hours").value) || 0, archive = Number($("archive-hours").value) || 0;
  const step = (kind, label) => el("div", { className: "mini-step " + kind }, el("span", { className: "mini-tab" }, el("span", { className: "mini-dot" }), el("span", { className: "mini-line" })), el("span", { className: "mini-caption", textContent: label }));
  const steps = [step("in-use", "In use")];
  if (unload > 0 && (!archive || unload < archive)) steps.push(step("unloaded", `Unloaded after ${miniHours(unload)}`));
  steps.push(archive > 0 ? step("archived", `Closed after ${miniHours(archive)}, kept in the archive`) : step("kept", "Never closed"));
  box.replaceChildren(...steps.flatMap((x, i) => (i ? [el("span", { className: "mini-arrow" }), x] : [x])));
}
for (const id of ["unload-hours", "archive-hours"]) $(id).addEventListener("input", drawTabsMini);

// (The page may have drawn itself before this file was read: settings.js and spaces.js ask
// for these through globalThis, which has them only from now on.)
if (isolated) drawSpaceMini(isolated.spaces);
if (state) drawTabsMini();
