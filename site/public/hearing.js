import { getJSON, clock, minutes, pct, who, tagFor, el, summary } from "./common.js";

const params = new URLSearchParams(location.search);
const slug = params.get("h");
const startAt = Number(params.get("t")) || 0;
const d = await getJSON(`/data/${slug}.json`);
const S = summary(d);
const role = (id) => (d.people[id] ? d.people[id].role : "unknown");
const isWitness = (id) => role(id) === "witness";
const many = Object.values(d.people).filter((p) => p.role === "witness").length > 1;
const W = many ? "the witnesses" : "the witness";
const Wcap = many ? "Witnesses" : "Witness";
const house = d.chamber === "house";
const Q = house ? "representatives" : "senators";
const Q1 = house ? "representative" : "senator";
const Q1cap = house ? "Representative" : "Senator";

document.title = `${S.wit.map((w) => who(d, w)).join(", ")} · Hearing stats`;
document.getElementById("title").textContent = S.wit.map((w) => who(d, w)).join(", ");
document.getElementById("meta").append(
  `${d.title} · ${d.committee} · ${d.date} · `,
  el("a", { href: `https://www.youtube.com/watch?v=${d.source.id}`, target: "_blank", rel: "noopener" }, `Video (${d.source.publisher})`),
  " · ",
  el("a", { href: `/data/${slug}.json`, download: `${slug}.json` }, "Data"),
);

for (const n of d.notes || []) document.getElementById("meta").after(el("p", { class: "note" }, n));

document.getElementById("numbers").append(
  ...[
    [pct(S.share), `of question time was ${W}`],
    [S.byQ, `times ${Q} interrupted ${W}`],
    [S.byW, `times ${W} interrupted a ${Q1}`],
    [S.rounds, "questioning rounds"],
  ].map(([n, l]) => el("div", {}, el("b", {}, String(n)), el("span", {}, l))),
);

let player = null;
let pending = null;
window.onYouTubeIframeAPIReady = () => {
  player = new YT.Player("player", {
    videoId: d.source.id,
    playerVars: { start: Math.floor((d.offset || 0) + startAt), rel: 0, playsinline: 1 },
    events: { onReady: () => pending != null && seek(pending) },
  });
};
if (window.YT && YT.Player) window.onYouTubeIframeAPIReady();

function seek(t) {
  t = Math.max(0, t);
  const u = new URL(location.href);
  u.searchParams.set("t", Math.floor(t));
  history.replaceState(null, "", u);
  if (!player || !player.seekTo) return (pending = t);
  player.seekTo((d.offset || 0) + Math.max(0, t), true);
  player.playVideo();
}

const colour = (id) =>
  isWitness(id) ? "var(--witness)" : role(id) === "chair" ? "var(--chair)" : role(id) === "unknown" ? "transparent" : "var(--questioner)";

const tl = document.getElementById("timeline");
tl.style.position = "relative";
for (const t of d.turns) {
  tl.append(el("i", {
    style: `position:absolute;left:${(t.s / d.duration) * 100}%;width:${Math.max(0.05, ((t.e - t.s) / d.duration) * 100)}%;background:${colour(t.p)}`,
    title: `${who(d, t.p)} ${clock(t.s)}`,
  }));
}
const head = el("b", { class: "head" });
tl.append(head);
const ticks = document.getElementById("ticks");
tl.addEventListener("click", (e) => {
  const r = tl.getBoundingClientRect();
  seek(((e.clientX - r.left) / r.width) * d.duration);
});
document.getElementById("legend").append(
  ...[["var(--witness)", Wcap], ["var(--questioner)", house ? "Representatives" : "Senators"], ["var(--chair)", "Chair"], ["var(--mark)", "Interruption"]].map(([c, l]) =>
    el("span", {}, el("i", { style: `background:${c}` }), l),
  ),
);

const cols = [
  [Q1cap, (r) => who(d, r.questioner), false],
  [`${Q1cap} talk`, (r) => r.questioner_seconds, true],
  ["Witness talk", (r) => r.witness_seconds, true],
  ["Witness share", (r) => r.witness_seconds / (r.witness_seconds + r.questioner_seconds || 1), true],
  [`Cut off ${many ? "witnesses" : "witness"}`, (r) => r.interruptions_by_questioner, true],
  [`Cut off by ${many ? "witnesses" : "witness"}`, (r) => r.interruptions_of_questioner, true],
];
let sortKey = -1, sortDir = 1;
const table = document.getElementById("rounds");

function drawRounds() {
  const rows = [...d.rounds].sort((a, b) => {
    const f = sortKey < 0 ? (r) => r.s : cols[sortKey][1];
    const x = f(a), y = f(b);
    return (x < y ? -1 : x > y ? 1 : 0) * sortDir;
  });
  table.replaceChildren(
    el("thead", {}, el("tr", {}, cols.map(([h, , num], i) =>
      el("th", {
        class: num ? "num" : "",
        on: { click: () => { sortDir = sortKey === i ? -sortDir : i === 0 ? 1 : -1; sortKey = i; drawRounds(); } },
      }, h + (sortKey === i ? (sortDir > 0 ? " ↑" : " ↓") : "")),
    ))),
    el("tbody", {}, rows.map((r) => {
      const p = d.people[r.questioner];
      const share = cols[3][1](r);
      return el("tr", { on: { click: () => seek(r.s) } },
        el("td", { class: "name" }, who(d, r.questioner), " ", el("span", { class: "party" }, tagFor(p)),
          r.note ? el("div", { class: "note" }, r.note) : null),
        el("td", { class: "num" }, minutes(r.questioner_seconds)),
        el("td", { class: "num" }, minutes(r.witness_seconds)),
        el("td", {}, el("div", { class: "share" },
          el("div", { class: "bar" }, el("i", { style: `width:${share * 100}%` })),
          el("span", {}, pct(share)))),
        el("td", { class: "num" }, String(r.interruptions_by_questioner)),
        el("td", { class: "num" }, String(r.interruptions_of_questioner)),
      );
    })),
  );
}
drawRounds();

const tally = (list, key) => {
  const m = new Map();
  for (const x of list) {
    const k = key(x);
    if (!m.has(k)) m.set(k, { id: k, n: 0, t: x.t });
    m.get(k).n++;
  }
  return [...m.values()].sort((a, b) => b.n - a.n || who(d, a.id).localeCompare(who(d, b.id)));
};
const named = (id) => [who(d, id), tagFor(d.people[id])];
const namedAt = (id, t) => [...named(id), clock(t)];
const roundShare = (r) => r.witness_seconds / (r.witness_seconds + r.questioner_seconds || 1);
const asked = d.turns.filter((t) => t.s >= d.questioning_start);
const longest = (f) => asked.filter(f).sort((a, b) => (b.e - b.s) - (a.e - a.s));

const cards = [
  [`Interrupted ${W} most`,
    tally(d.interruptions.filter((x) => isWitness(x.of) && !isWitness(x.by)), (x) => x.by)
      .map((x) => [...named(x.id), null, String(x.n), x.t - 4])],
  [`Interrupted most by ${W}`,
    tally(d.interruptions.filter((x) => isWitness(x.by)), (x) => x.of)
      .map((x) => [...named(x.id), null, String(x.n), x.t - 4])],
  ["Least witness time in a round",
    [...d.rounds].sort((a, b) => roundShare(a) - roundShare(b))
      .map((r) => [...namedAt(r.questioner, r.s), pct(roundShare(r)), r.s])],
  ["Most witness time in a round",
    [...d.rounds].sort((a, b) => roundShare(b) - roundShare(a))
      .map((r) => [...namedAt(r.questioner, r.s), pct(roundShare(r)), r.s])],
  ["Longest witness answers",
    longest((t) => isWitness(t.p)).map((t) => [...namedAt(t.p, t.s), minutes(t.e - t.s), t.s])],
  [`Longest ${Q1} turns`,
    longest((t) => !isWitness(t.p) && d.people[t.p]).map((t) => [...namedAt(t.p, t.s), minutes(t.e - t.s), t.s])],
];

document.getElementById("highlights").append(...cards.filter(([, rows]) => rows.length).map(([title, rows]) =>
  el("div", { class: "card" },
    el("h3", {}, title),
    el("ol", {}, rows.slice(0, 3).map(([label, party, at, val, t]) =>
      el("li", { on: { click: () => seek(t) } },
        el("span", { class: "label" }, label, party ? " " : null, party ? el("span", { class: "party" }, party) : null),
        at ? el("span", { class: "at" }, at) : null,
        el("span", { class: "val" }, val)))))));

const words = (text) => text.split(/\s+/).filter(Boolean);
const lastTurn = (p, t) => {
  let best = null;
  for (const x of d.turns) if (x.p === p && x.s < t && (!best || x.s > best.s)) best = x;
  return best;
};
const nearTurn = (p, t) => {
  let best = null;
  for (const x of d.turns) if (x.p === p && Math.abs(x.s - t) < 2 && (!best || Math.abs(x.s - t) < Math.abs(best.s - t))) best = x;
  return best;
};
function context(x) {
  const a = lastTurn(x.of, x.t), b = nearTurn(x.by, x.t);
  const lines = [];
  if (a) { const w = words(a.text); lines.push(`${who(d, x.of)}: “${w.length > 12 ? "… " : ""}${w.slice(-12).join(" ")}”`); }
  if (b) { const w = words(b.text); lines.push(`${who(d, x.by)}: “${w.slice(0, 12).join(" ")}${w.length > 12 ? " …" : ""}”`); }
  return lines;
}

const filters = [
  ["All", () => true],
  [`Of ${W}`, (x) => isWitness(x.of)],
  [`By ${W}`, (x) => isWitness(x.by)],
  ["By the chair", (x) => role(x.by) === "chair"],
];
let fIdx = 0;
const fbox = document.getElementById("filter");
const events = document.getElementById("events");
const involved = [...new Set(d.interruptions.flatMap((x) => [x.by, x.of]))]
  .filter((id) => d.people[id])
  .sort((a, b) => who(d, a).localeCompare(who(d, b)));
const personSel = el("select", { on: { change: () => drawEvents() } },
  el("option", { value: "" }, "Anyone"),
  involved.map((id) => el("option", { value: id }, who(d, id))));

function drawEvents() {
  const pid = personSel.value;
  const byPerson = (x) => !pid || x.by === pid || x.of === pid;
  fbox.replaceChildren(...filters.map(([l, fn], i) =>
    el("button", { class: i === fIdx ? "on" : "", on: { click: () => { fIdx = i; drawEvents(); } } },
      `${l} (${d.interruptions.filter((x) => fn(x) && byPerson(x)).length})`)), personSel);
  const shown = d.interruptions.filter((x) => filters[fIdx][1](x) && byPerson(x));
  events.replaceChildren(...shown.map((x) =>
    el("li", {},
      el("button", { on: { click: () => seek(x.t - 4) } }, clock(x.t)),
      el("div", {},
        el("div", {}, `${who(d, x.by)} interrupted ${who(d, x.of)}`),
        context(x).map((l) => el("div", { class: "quote" }, l))),
    )));
  if (!events.children.length) events.append(el("li", { class: "note" }, "None"));
  ticks.replaceChildren(...shown.map((x) => el("i", {
    style: `left:${(x.t / d.duration) * 100}%`,
    title: `${clock(x.t)} ${who(d, x.by)} interrupted ${who(d, x.of)}`,
    on: { click: () => seek(x.t - 4) },
  })));
}
drawEvents();

const intStarts = new Map(d.interruptions.map((x) => [`${x.by}@${Math.round(x.t)}`, x]));
const turnsBox = document.getElementById("turns");
const nodes = d.turns.map((t) => {
  let tag = null;
  for (let k = -1; k <= 1 && !tag; k++) {
    const x = intStarts.get(`${t.p}@${Math.round(t.s) + k}`);
    if (x) tag = el("span", { class: "tag" }, `interrupts ${who(d, x.of)}`);
  }
  const p = el("p", {}, t.text);
  const node = el("div", { class: `turn${isWitness(t.p) ? " witness" : ""}` },
    el("button", { class: "time", on: { click: () => seek(t.s) } }, clock(t.s)),
    el("span", { class: "who" }, who(d, t.p)),
    tag, p);
  node._text = t.text;
  node._p = p;
  return node;
});
turnsBox.append(...nodes);

const esc = (s) => s.replace(/[&<>]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;" })[c]);
const search = document.getElementById("search");
const speakerSel = document.getElementById("speaker");
const count = document.getElementById("count");
speakerSel.append(...[...new Set(d.turns.map((t) => t.p))]
  .filter((id) => d.people[id])
  .sort((a, b) => who(d, a).localeCompare(who(d, b)))
  .map((id) => el("option", { value: id }, who(d, id))));
function filterTurns() {
  const q = search.value.trim().toLowerCase();
  const sp = speakerSel.value;
  const re = q ? new RegExp(q.replace(/[.*+?^${}()|[\]\\]/g, "\\$&"), "gi") : null;
  let hits = 0;
  d.turns.forEach((t, i) => {
    const n = nodes[i];
    const hit = (!sp || t.p === sp) && (!q || n._text.toLowerCase().includes(q));
    n.hidden = !hit;
    if (hit) hits++;
    if (!re) n._p.textContent = n._text;
    else if (hit) n._p.innerHTML = esc(n._text).replace(re, (m) => `<mark>${m}</mark>`);
  });
  count.textContent = q || sp ? `${hits} ${hits === 1 ? "turn" : "turns"}` : "";
}
search.addEventListener("input", filterTurns);
speakerSel.addEventListener("change", filterTurns);

const box = document.getElementById("transcript");
let hovering = false;
box.addEventListener("mouseenter", () => (hovering = true));
box.addEventListener("mouseleave", () => (hovering = false));
let current = -1;
setInterval(() => {
  if (!player || !player.getCurrentTime || player.getPlayerState() !== 1) return;
  head.style.display = "block";
  const t = player.getCurrentTime() - (d.offset || 0);
  head.style.left = `${(t / d.duration) * 100}%`;
  let i = d.turns.findIndex((x) => x.e >= t);
  if (i < 0 || d.turns[i].s > t + 1) return;
  if (i === current) return;
  if (current >= 0) nodes[current].classList.remove("now");
  current = i;
  nodes[i].classList.add("now");
  if (!hovering && !nodes[i].hidden) box.scrollTo({ top: nodes[i].offsetTop - box.offsetTop - 60, behavior: "smooth" });
}, 500);
