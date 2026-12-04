import { getJSON, el, pct } from "./common.js";

const list = document.getElementById("list");
const idx = await getJSON("/data/index.json");
list.append(...idx.map((h) =>
  el("li", {},
    el("a", { href: `/hearing.html?h=${h.slug}` },
      el("div", { class: "title" }, h.witnesses.join(", ")),
      el("div", {}, h.title),
      el("div", { class: "nums" },
        `${h.date} · ${h.witnesses.length > 1 ? "Witnesses" : "Witness"} spoke ${pct(h.share)} of question time · ${h.by_questioners} interruptions by ${h.chamber === "house" ? "representatives" : "senators"} · ${h.by_witness} by ${h.witnesses.length > 1 ? "witnesses" : "the witness"}`),
    ),
  ),
));
