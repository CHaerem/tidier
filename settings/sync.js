// The settings page's part for sync across machines and spaces hidden on this one
// (sync.js, hiddenspaces.js in the background). Uses $ and el from settings.js.

const syncKB = bytes => Math.ceil(bytes / 1024);
const syncCount = (n, one, many) => `${n} ${n === 1 ? one : many}`;
const SYNC_KIND_NAMES = { essentials: ["essential", "essentials"], folders: ["folder", "folders"], saved: ["saved tab", "saved tabs"] };
const syncTell = msg => browser.runtime.sendMessage(msg);

function drawSyncState(r) {
  $("sync-on").checked = r.on;
  const state = $("sync-state"), left = $("sync-left");
  state.hidden = !r.on;
  state.className = r.problem ? "notice" : "hint";
  // Tidier cannot see whether this Firefox is signed in: what it needs is said with what is used.
  state.textContent = r.problem ? `Stopped: ${r.problem}`
    : r.waiting ? "Waiting for the setup from your other machines. Nothing goes from here until it has come."
    : `${syncKB(r.bytes)} KB of ${syncKB(r.limit)} KB in use.`;
  // What does not fit is said plainly: it is here, and not on your other machines.
  left.hidden = !r.left.length;
  if (r.left.length) {
    const counts = Object.entries(SYNC_KIND_NAMES).map(([kind, [one, many]]) => [r.left.filter(l => l.kind === kind).length, one, many])
      .filter(([n]) => n).map(([n, one, many]) => syncCount(n, one, many));
    const names = r.left.slice(0, 5).map(l => l.title).join(", ");
    left.className = "notice";
    left.textContent = `${counts.join(" and ")} did not fit, and stay on this machine only: ${names}${r.left.length > 5 ? ", …" : ""}`;
  }
}

// --- Which setup to keep, when it is turned on ---------------------------------------
// A setup in words: "12 essentials, 3 folders and 40 saved tabs, in Work, Private and Elvia".
function setupInWords(n) {
  const parts = Object.entries(SYNC_KIND_NAMES).filter(([kind]) => n[kind]).map(([kind, [one, many]]) => syncCount(n[kind], one, many));
  if (n.rules) parts.push(syncCount(n.rules, "rule", "rules"));
  const spaces = !n.spaces.length ? "" : `, in ${n.spaces.length > 4 ? `${n.spaces.slice(0, 4).join(", ")}, …` : andList(n.spaces)}`; // (andList: settings.js)
  return (parts.length ? andList(parts) : "nothing yet") + spaces;
}

// How long ago, roughly: a machine says it is there at most once an hour (sync.js).
function syncAgo(at) {
  const hours = (Date.now() - at) / 3600e3;
  if (hours < 1) return "within the last hour";
  if (hours < 24) return `${Math.round(hours)} ${Math.round(hours) === 1 ? "hour" : "hours"} ago`;
  const days = Math.round(hours / 24);
  return days === 1 ? "yesterday" : `${days} days ago`;
}

function syncWay(id, title, hint, way) {
  const button = el("button", { id, textContent: title });
  button.onclick = () => startSync(way);
  return el("div", { className: "way" }, button, el("p", { className: "hint", textContent: hint }));
}

async function startSync(way) {
  $("sync-choice").hidden = true;
  const state = $("sync-state");
  state.hidden = false;
  state.className = "hint";
  state.textContent = way === "theirs" ? "Taking the setup from your other machines…" : "Putting together what is here and what your other machines have…";
  drawSync(await syncTell({ type: "sync:turn", on: true, way }));
}

// Asked only when there is something to lose: a machine with nothing of its own simply joins.
async function askHowToStart() {
  const a = await syncTell({ type: "sync:ask" });
  if (!a.hasHere) return startSync("together");
  $("sync-on").checked = false; // on once a way is chosen
  const from = a.machines.length ? ` (${a.machines.map(m => `${m.name}, last seen ${syncAgo(m.at)}`).join("; ")})` : "";
  const cancel = el("button", { className: "quiet", id: "sync-cancel", textContent: "Cancel" });
  cancel.onclick = () => { $("sync-choice").hidden = true; };
  const parts = a.hasThere ? [
    el("h3", { textContent: "Your other machines already have a setup" }),
    el("p", { textContent: `On your other machines${from}: ${setupInWords(a.there)}.` }),
    el("p", { textContent: `Here: ${setupInWords(a.here)}.` }),
    syncWay("sync-theirs", "Use the setup from my other machines", "This machine becomes like them. A copy of what is here is made first.", "theirs"),
    syncWay("sync-together", "Put the two together", "Each keeps what it has and gets the other's.", "together"),
  ] : [
    el("h3", { textContent: "Nothing has come from your other machines yet" }),
    el("p", { textContent: `Here: ${setupInWords(a.here)}. Firefox Sync can take some minutes to bring theirs.` }),
    syncWay("sync-theirs", "Wait for the setup from my other machines", "Then this machine becomes like them. A copy of what is here is made first.", "theirs"),
    syncWay("sync-together", "Start with what is here", "Your other machines get it when they turn this on.", "together"),
  ];
  $("sync-choice").replaceChildren(...parts, cancel);
  $("sync-choice").hidden = false;
}

// --- Which machines sync, and what this one does with each space -----------------------
function drawMachines(r) {
  const box = $("sync-machines");
  box.hidden = !r.on;
  if (!r.on) return;
  const name = el("input", { type: "text", id: "machine-name", value: r.me.named ? r.me.name : "", placeholder: r.me.name, disabled: r.me.declared, maxLength: 40,
    title: r.me.declared ? "Named by this machine's setup" : "" });
  name.onchange = async () => drawSync(await syncTell({ type: "sync:name", name: name.value }));
  const others = r.machines.filter(m => !m.here);
  box.replaceChildren(
    el("h3", { textContent: "Machines" }),
    el("label", { className: "line" }, el("span", { textContent: "This machine is called" }), name),
    ...(others.length ? others.map(m => el("p", { className: "line", textContent: `${m.name}: last seen ${syncAgo(m.at)}` }))
      : [el("p", { className: "hint", textContent: "No other machine yet." })]),
  );
}

// Each space: whether it shows on this machine, and, with sync on, whether it is shared with
// the others. One list, so that what this machine does with a space is read in one place.
function drawSpacesHere(r) {
  const box = $("spaces-here");
  box.hidden = r.spaces.length < (r.on ? 1 : 2);
  if (box.hidden) return;
  const showing = r.spaces.filter(s => !s.hidden).length;
  const rows = inBarOrder(r.spaces).map(s => {
    const dot = el("span", { className: "dot", ariaHidden: "true", style: `color:${s.color}` });
    // Hidden for a reason this page cannot undo: it says which, instead of offering a tick.
    const why = s.declared ? "hidden by this machine's setup" : s.keptBy ? `hidden, as ${s.keptBy} keeps it to itself` : null;
    let shown;
    if (why) shown = el("span", { className: "line why", title: s.keptBy ? "Only that machine can share it" : "Hidden on this machine by its setup" }, dot, el("span", { className: "label-text", textContent: `${s.name}: ${why}` }));
    else {
      const last = !s.hidden && showing < 2; // a window needs a space to show
      const tick = el("input", { type: "checkbox", checked: !s.hidden, disabled: last, title: last ? "A window needs a space to show" : "" });
      tick.onchange = async () => { drawSync(await syncTell({ type: "sync:hide", space: s.id, hidden: !tick.checked })); refresh(); }; // (refresh: the bar's order, settings.js)
      shown = el("label", { className: "line" }, tick, dot, el("span", { className: "label-text", textContent: last ? `${s.name} (a window needs one space to show)` : s.name }));
    }
    let row = shown;
    if (r.on) {
      const share = el("input", { type: "checkbox", checked: !s.keptHere && !s.keptBy, disabled: !!s.keptBy, ariaLabel: `Share ${s.name} with my other machines` });
      share.onchange = async () => drawSync(await syncTell({ type: "sync:keep", space: s.id, keep: !share.checked }));
      row = el("div", { className: "space-here" }, shown, el("label", { className: "shared" }, share));
    }
    row.dataset.miniSpace = s.id; // the sidebar in miniature shows the space you point at (miniatures.js)
    return row;
  });
  box.replaceChildren(
    el("div", { className: "space-here heads" }, el("h3", { textContent: "Shown here" }), ...(r.on ? [el("h3", { className: "shared", textContent: "Shared" })] : [])),
    ...rows,
    el("p", { className: "hint", textContent: r.on ? "A space not shown gets no tabs here. Nothing in a space not shared goes to your other machines, and they hide it." : "A space not shown gets no tabs here. Nothing in it is deleted." }),
  );
}

function drawSync(r) {
  if (!r) return;
  drawSyncState(r);
  drawMachines(r);
  drawSpacesHere(r);
}
const refreshSync = async () => drawSync(await syncTell({ type: "sync:get" }));

$("sync-on").onchange = async e => {
  if (e.target.checked) return askHowToStart();
  $("sync-choice").hidden = true;
  drawSync(await syncTell({ type: "sync:turn", on: false }));
};

// What changes while the page is open, by a round in the background or on another machine.
const SYNC_DRAWN_FROM = ["syncState", "hiddenSpaces", "spacesKeptElsewhere", "unsharedSpaces", "machineName"];
browser.storage.onChanged.addListener((changes, area) => {
  if (area === "sync" || SYNC_DRAWN_FROM.some(k => k in changes)) refreshSync();
  // A page left open must not save an old list of rules over one that came from another machine.
  if ("rules" in changes) refresh();
});
// Spaces made, changed or deleted, here or by another part of Tidier: every list on the page follows.
for (const event of ["onCreated", "onUpdated", "onRemoved"]) browser.contextualIdentities[event].addListener(() => { refreshSync(); refresh(); });
refreshSync();
