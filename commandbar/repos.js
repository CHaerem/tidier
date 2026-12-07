// A GitHub repository you work in, as a place of its own in the bar (githubrepos.js in the
// background finds them): its name and Enter goes there, ⇥ goes into it. Inside, its parts
// are rows, then its open pull requests from your live folders, what you type finds them and
// the tabs you have open in it, a number goes to that pull request, and the last two rows
// search its pull requests and its code.

const REPO_PLACES = [
  ["Pull requests", "/pulls"],
  ["Waiting for your review", "/pulls?q=" + encodeURIComponent("is:pr is:open review-requested:@me")],
  ["Issues", "/issues"],
  ["Actions", "/actions"],
  ["Code", ""],
];

// What a pull request in a live folder waits for (liveState, livefolders.js), said after its
// title as the sidebar's tooltip says it. Open, an issue and a feed's entry say nothing more.
const PR_NOTES = {
  review: "waits for your review", failing: "checks fail", conflict: "conflict", changes: "changes asked for",
  approved: "approved", running: "checks running", draft: "draft",
};
// Inside a repository with nothing typed, the pull requests most likely wanted first: what
// waits for you, then your own that something stops, and drafts last.
const PR_ORDER = ["review", "failing", "conflict", "changes", "approved", "running", "open", "draft"];
const prRank = row => { const i = PR_ORDER.indexOf(row.pr ?? "open"); return i < 0 ? PR_ORDER.indexOf("open") : i; };

const PR_NUMBER = /^#?(\d{1,7})$/;
// A pull request's or an issue's number in its address, within the repository at `base`.
const numberIn = (base, url) => (String(url ?? "").startsWith(base + "/") ? /^\/(?:pull|issues)\/(\d+)(?:[/?#]|$)/.exec(url.slice(base.length))?.[1] ?? null : null);

// Number `n` of `repo`: the tab you have of it, or its page. /pull/ is right for either kind:
// GitHub sends an issue's number on to /issues/.
function numberRow(repo, n, items, title = `${repo}#${n}`) {
  const base = `https://github.com/${repo}`;
  const open = items.find(i => (i.kind === "tab" || i.kind === "essential") && numberIn(base, i.url) === n);
  return open ?? { kind: "address", id: `repo-number:${repo}#${n}`, title, url: `${base}/pull/${n}` };
}

function repoRows(repo, text, items = [], now = Date.now()) {
  const base = `https://github.com/${repo}`, t = String(text ?? "").trim();
  const places = REPO_PLACES.map(([title, path]) => ({ kind: "address", id: `repo-place:${title}`, title, url: base + path }));
  const inIt = items.filter(i => i.kind !== "repo" && i.url && (i.url === base || i.url.startsWith(base + "/")));
  if (!t) {
    // Each pull request once, also when it is in two live folders.
    const prs = inIt.filter(i => i.kind === "tab" && /^\/pull\/\d+/.test(i.url.slice(base.length)))
      .filter((p, i, all) => all.findIndex(o => numberIn(base, o.url) === numberIn(base, p.url)) === i)
      .sort((a, b) => prRank(a) - prRank(b) || (b.lastUsed ?? 0) - (a.lastUsed ?? 0));
    return [...places, ...prs].slice(0, BAR_ROWS);
  }
  const n = PR_NUMBER.exec(t)?.[1];
  if (n) return [numberRow(repo, n, inIt, `#${n}`)];
  const prSearch = { kind: "search", id: "repo-pr-search", title: `Pull requests in ${repo} with “${t}”`, query: t, url: `${base}/pulls?q=${encodeURIComponent(`is:pr ${t}`)}` };
  const codeSearch = { kind: "search", id: "repo-search", title: `Search the code of ${repo} for “${t}”`, query: t, url: `https://github.com/search?q=${encodeURIComponent(`repo:${repo} ${t}`)}&type=code` };
  return [...[...rankResults(t, places, now), ...rankResults(t, inIt, now)].slice(0, BAR_ROWS - 2), prSearch, codeSearch];
}

// "tidier#26" or "acme/app#12" typed in the bar itself: that pull request (or
// issue), first. A name without its owner is one of your repositories (the bar's repo rows):
// the one named so, or else the one whose name starts so; with its owner, any repository.
const REPO_NUMBER = /^(?:([A-Za-z0-9-]+)\/)?([\w.-]+)#(\d{1,7})$/;
function repoNumberRow(text, items = []) {
  const [, owner, name, n] = REPO_NUMBER.exec(String(text ?? "").trim()) ?? [];
  if (!name || /^\.\.?$/.test(name)) return null;
  let repo = owner ? `${owner}/${name}` : null;
  if (!repo) {
    const repos = items.filter(i => i.kind === "repo" && typeof i.repo === "string");
    const short = r => r.repo.split("/")[1].toLowerCase(), want = name.toLowerCase();
    repo = (repos.find(r => short(r) === want) ?? repos.find(r => short(r).startsWith(want)))?.repo;
  }
  return repo ? numberRow(repo, n, items, `Go to ${repo}#${n}`) : null;
}

// A row from a live folder says what its pull request waits for.
function prNote(row) { return PR_NOTES[row?.pr] ?? null; }
