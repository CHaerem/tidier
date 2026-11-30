// What the command bar shows for what you type. Pure functions only, loaded by the
// bar's page and by the unit tests: the page ranks on every key press, so a key
// press needs no round trip to the background.
//
// There is no fuzzy matching on purpose. Every letter of a word you type stands next
// to each other in what it finds, so a result never makes you wonder why it is there;
// one or two letters must start a word, or nearly everything would match them.

const BAR_ROWS = 10; // what fits in the bar (--bar-rows, commandbar.css); it never changes size
const SHORT_TOKEN = 3; // shorter than this, a word only matches at the start of a word
const GOOD_MATCH = 500; // from here a result is what you meant, not just a match in the middle of a word

// How a word was found, in the title or in the address.
const AT_MIDDLE = 1, AT_WORD = 2, AT_START = 3;
const TITLE_SCORE = [0, 300, 800, 1000];
const ADDRESS_SCORE = [0, 200, 500, 600];
// The gaps above are larger than these together, so a better kind of match always wins
// and these only order results that matched about as well.
const HERE_BONUS = 120, RECENT_BONUS = 60, RECENT_HALF_LIFE_MS = 24 * 3600e3;
// A title that is exactly what you typed is what you meant, wherever it is: more than this
// space and recent use together.
const EXACT_BONUS = HERE_BONUS + RECENT_BONUS + 30;
// What is not open comes after what is, but can pass a weak match among the open tabs.
const NOT_OPEN = new Set(["history", "bookmark", "archived", "closed"]);
const NOT_OPEN_PENALTY = 150;
const KIND_BONUS = { tab: 30, essential: 30, folder: 25, command: 20, repo: 15, bookmark: 10, history: 5, archived: 5, closed: 5 };

// Accents and case do not matter. NFKD takes the accent off å and é, but ø, æ and their
// like are letters of their own to Unicode, and Norwegian titles are full of them:
// "sorlandet" must find "Sørlandet", as "pa" finds "på".
const OWN_LETTERS = { ø: "o", æ: "ae", œ: "oe", ß: "ss", đ: "d", ł: "l", ı: "i", þ: "th", ð: "d" };
const plain = text => String(text ?? "").toLowerCase().normalize("NFKD").replace(/\p{M}/gu, "").replace(/[øæœßđłıþð]/g, c => OWN_LETTERS[c]);
const isWordChar = char => /[\p{L}\p{N}]/u.test(char);
const bareAddress = url => String(url ?? "").replace(/^[a-z][a-z0-9+.-]*:\/\/(www\.)?/i, "");
const siteOf = url => bareAddress(url).split(/[/?#]/)[0];

function matchIn(word, text) {
  let best = 0;
  for (let at = text.indexOf(word); at >= 0; at = text.indexOf(word, at + 1)) {
    if (at === 0) return AT_START;
    if (!isWordChar(text[at - 1])) best = AT_WORD;
    else best ||= AT_MIDDLE;
  }
  return best === AT_MIDDLE && word.length < SHORT_TOKEN ? 0 : best;
}

// How well `item` matches: every word must be found, in its title or its address.
function matchScore(words, phrase, item) {
  const title = plain(item.title), address = plain(bareAddress(item.url));
  let total = 0;
  for (const word of words) {
    const best = Math.max(TITLE_SCORE[matchIn(word, title)], ADDRESS_SCORE[matchIn(word, address)]);
    if (!best) return 0;
    total += best;
  }
  let score = total / words.length;
  if (words.length > 1 && matchIn(phrase, title) >= AT_WORD) score += 100; // the words as you typed them
  if (title === phrase) score += EXACT_BONUS;
  return score;
}

// A command that closes tabs (`careful`, from commandbar.js) is never the row a plain
// Enter takes because of a short word that happens to be in its name: "tab" + Enter must
// not clear six tabs. It counts as found as soon as its first word is typed in full
// ("clear", "close"); before that it comes after everything else.
function heldBack(item, phrase) {
  if (!item.careful) return false;
  const title = plain(item.title), first = title.split(/\s+/)[0];
  return !(title.startsWith(phrase) && phrase.length >= first.length);
}

// The address without what makes no difference to which page it is, to tell doubles.
function sameAddressKey(url) {
  return plain(bareAddress(url)).replace(/#.*$/, "").replace(/\/$/, "");
}

// Items are { kind, title, url, here (in the active space), lastUsed, current (the tab
// you are on) }. Returns those that match, best first, each with its `match` and `score`.
function rankResults(query, items, now = Date.now()) {
  const phrase = plain(query).trim();
  const words = phrase.split(/\s+/).filter(Boolean);
  if (!words.length) return [];
  const results = [];
  for (const item of items) {
    const match = matchScore(words, phrase, item);
    if (!match) continue;
    let score = match + (KIND_BONUS[item.kind] ?? 0);
    const open = !NOT_OPEN.has(item.kind);
    // The tab you are on is the one you are least likely to be looking for.
    if (item.here && !item.current) score += HERE_BONUS;
    if (item.lastUsed && !item.current) {
      const age = Math.max(0, now - item.lastUsed);
      score += (open ? RECENT_BONUS : RECENT_BONUS / 2) * 2 ** (-age / RECENT_HALF_LIFE_MS);
    }
    if (!open) score -= NOT_OPEN_PENALTY;
    results.push({ ...item, match, score, held: heldBack(item, phrase) });
  }
  // On an equal score, the commands in the order commandbar.js gives them (going and making
  // before closing), not by their names: alphabetically "Clear" came before "New tab".
  results.sort((a, b) => a.held - b.held || b.score - a.score || (b.lastUsed ?? 0) - (a.lastUsed ?? 0) || (a.order ?? 1e9) - (b.order ?? 1e9) || String(a.title).localeCompare(String(b.title)));
  // An address that is open is not shown again from history, bookmarks or what was closed.
  const seen = new Set(results.filter(r => !NOT_OPEN.has(r.kind) && r.url).map(r => sameAddressKey(r.url)));
  return results.filter(r => {
    if (!NOT_OPEN.has(r.kind) || !r.url) return true;
    const key = sameAddressKey(r.url);
    if (seen.has(key)) return false;
    seen.add(key);
    return true;
  });
}

// The address `text` means, or null when it does not look like one. Without a list of
// real domains "node.js" looks like one too, so the search for it is always one row down.
function addressFrom(text) {
  const t = String(text ?? "").trim();
  if (!t || /\s/.test(t)) return null;
  const parsed = url => { try { return /^https?:$/.test(new URL(url).protocol) ? new URL(url).href : null; } catch (e) { return null; } };
  if (/^https?:\/\//i.test(t)) return parsed(t);
  const [, host, port, rest] = /^([^/?#:@]+|\[[0-9a-f:]+\])(:\d+)?([/?#].*)?$/i.exec(t) ?? [];
  if (!host) return null; // an email address, about:config, mailto:
  const local = /^localhost$/i.test(host) || /^\d{1,3}(\.\d{1,3}){3}$/.test(host) || host.startsWith("[");
  const dotted = /^([\p{L}\p{N}-]+\.)+\p{L}{2,}$/u.test(host) || /^([\p{L}\p{N}-]+\.)+xn--[a-z0-9-]+$/i.test(host);
  const named = /^[\p{L}\p{N}-]+$/u.test(host) && !/^\d+$/.test(host) && (port || rest === "/"); // wiki:8080, wiki/
  if (!local && !dotted && !named) return null;
  return parsed(`${local ? "http" : "https"}://${t}`);
}

// With nothing typed: every tab at once, as the one place to go from (once a desk of its own,
// as Zigzag has). Each space under a row with its name, the space you are in first, then the
// others in the bar's order; in each, its tabs and essentials, the one used last first (the tab
// you are on is the one you are least likely to be looking for). A space's row goes there.
// Commands come after all of them: typing finds them sooner. Before all of it, a few that fit
// what just happened (`suggested`: Undo, the tab closed a moment ago, duplicates, a page off its
// saved address), marked as such; what is found only by typing (`typed`) is not listed.
// `spaces` as the bar has them, in its order; `space`, the one you are in.
const BAR_SUGGESTED = 3;
function emptyResults(items, spaces = [], space = null) {
  const commands = items.filter(i => i.kind === "command" && !i.typed).sort((a, b) => !!a.careful - !!b.careful); // the background gives them most used first
  const suggested = commands.filter(c => c.suggested).slice(0, BAR_SUGGESTED);
  const tabs = items.filter(i => (i.kind === "tab" || i.kind === "essential") && !i.current);
  const order = [...spaces.filter(s => s.id === space), ...spaces.filter(s => s.id !== space)];
  const home = t => (order.some(o => o.id === t.space) ? t.space : space); // a tab without a container is the space you are in's
  const rows = order.flatMap(s => {
    const own = tabs.filter(t => home(t) === s.id).sort((a, b) => (b.lastUsed ?? 0) - (a.lastUsed ?? 0));
    return [{ kind: "space", id: `space:${s.id}`, title: s.name, space: s.id, count: own.length, here: s.id === space }, ...own];
  });
  return [...suggested.map(c => ({ ...c, suggestedNow: true })), ...(rows.some(r => r.kind !== "space") ? rows : []), ...commands.filter(c => !suggested.includes(c))];
}

// All the rows for what is typed, and an engine's first when the text names one.
// `engine` is the name of Firefox's search engine, when the bar may know it; `engines` are
// those a shortcut can name (engines.js).
function resultsFor(query, items, { tail = [], now = Date.now(), engine = null, engines = [], spaces = [], space = null } = {}) {
  const text = String(query ?? "").trim();
  if (!text) return emptyResults(items, spaces, space);
  const rows = plainResults(text, items, { tail, now, engine });
  const shortcut = shortcutIn(query, engines);
  if (shortcut?.search) return makeRoom([shortcut.search, ...rows]);
  if (shortcut?.first) return makeRoom([...shortcut.offers, ...rows]);
  if (shortcut) {
    const after = rows.findIndex(r => r.id === "search") + 1;
    return makeRoom([...rows.slice(0, after), ...shortcut.offers, ...rows.slice(after)]);
  }
  return rows;
}

// Rows put in among the others make room by the last of what was found: what you typed
// itself (an address, a search, an engine) and the row asking for more stay.
const KEPT_ROWS = new Set(["search", "address", "engine", "ask"]);
function makeRoom(rows) {
  const out = [...rows];
  for (let i = out.length - 1; out.length > BAR_ROWS && i >= 0; i--) if (!KEPT_ROWS.has(out[i].kind)) out.splice(i, 1);
  return out.slice(0, BAR_ROWS);
}

// An address first, unless that very page is the best match; a search first when nothing
// matches well, and always there at the end.
function plainResults(text, items, { tail, now, engine }) {
  const ranked = rankResults(text, items, now);
  const url = addressFrom(text);
  const search = { kind: "search", id: "search", title: engine ? `Search ${engine} for “${text}”` : `Search for “${text}”`, query: text };
  const top = ranked[0];
  const go = url && { kind: "address", id: "address", title: `Go to ${text}`, url };
  if (go && top?.url && sameAddressKey(top.url) === sameAddressKey(url) && !NOT_OPEN.has(top.kind)) {
    return [...ranked.slice(0, BAR_ROWS - 2 - tail.length), go, search, ...tail].slice(0, BAR_ROWS);
  }
  if (go) return [go, ...ranked.slice(0, BAR_ROWS - 2 - tail.length), search, ...tail];
  if (!top || top.match < GOOD_MATCH || top.held) return [search, ...ranked.slice(0, BAR_ROWS - 1 - tail.length), ...tail];
  return [...ranked.slice(0, BAR_ROWS - 1 - tail.length), search, ...tail];
}

// What ⇥ puts in the field: the site while you are still typing its name, else the whole
// address without its scheme, or the title of what has no address.
function completionFor(row, text) {
  if (row.kind === "search") return text;
  if (!row.url) return row.title;
  const typed = plain(text).trim(), site = siteOf(row.url);
  return typed && plain(site).startsWith(typed) ? site : bareAddress(row.url);
}
