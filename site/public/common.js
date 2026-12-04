export const getJSON = (url) => fetch(url).then((r) => r.json());

export function clock(t) {
  t = Math.max(0, Math.floor(t));
  const h = Math.floor(t / 3600), m = Math.floor((t % 3600) / 60), s = t % 60;
  const mm = String(m).padStart(h ? 2 : 1, "0"), ss = String(s).padStart(2, "0");
  return h ? `${h}:${mm}:${ss}` : `${mm}:${ss}`;
}

export function minutes(sec) {
  return sec < 60 ? `${Math.round(sec)} s` : `${(sec / 60).toFixed(1)} min`;
}

export const pct = (x) => `${Math.round(x * 100)}%`;

export function who(data, id) {
  const p = data.people[id];
  return p ? p.name : "Unidentified";
}

export function tagFor(p) {
  return p && p.party ? `${p.party}-${p.state}` : "";
}

export function el(tag, attrs = {}, ...kids) {
  const e = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) {
    if (k === "on") for (const [ev, fn] of Object.entries(v)) e.addEventListener(ev, fn);
    else if (k === "class") e.className = v;
    else if (k === "style") e.style.cssText = v;
    else e.setAttribute(k, v);
  }
  for (const k of kids.flat()) if (k != null) e.append(k);
  return e;
}

export function summary(data) {
  const wit = Object.keys(data.people).filter((k) => data.people[k].role === "witness");
  const isW = (id) => wit.includes(id);
  let qs = 0, ws = 0;
  for (const r of data.rounds) {
    qs += r.questioner_seconds;
    ws += r.witness_seconds;
  }
  const byQ = data.interruptions.filter((x) => isW(x.of) && !isW(x.by)).length;
  const byW = data.interruptions.filter((x) => isW(x.by)).length;
  return { wit, share: ws / (ws + qs || 1), byQ, byW, rounds: data.rounds.length };
}
