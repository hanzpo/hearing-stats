import { getJSON, el, pct, summary } from "./common.js";

const list = document.getElementById("list");
const idx = await getJSON("/data/index.json");
for (const h of idx) {
  const d = await getJSON(`/data/${h.slug}.json`);
  const s = summary(d);
  list.append(
    el("li", {},
      el("a", { href: `/hearing.html?h=${h.slug}` },
        el("div", { class: "title" }, h.witnesses.join(", ")),
        el("div", {}, h.title),
        el("div", { class: "nums" },
          `${h.date} · Witness spoke ${pct(s.share)} of question time · ${s.byQ} interruptions by senators · ${s.byW} by the witness`),
      ),
    ),
  );
}
