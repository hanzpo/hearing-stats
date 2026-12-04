import { getJSON, el } from "./common.js";

const idx = await getJSON("/data/index.json");
const pts = (x) => `${(x * 100).toFixed(1)} points`;

const checked = idx.filter((h) => h.accuracy);
document.getElementById("accuracy").append(
  el("thead", {}, el("tr", {},
    el("th", {}, "Hearing"),
    el("th", { class: "num" }, "Official words"),
    el("th", { class: "num" }, "Our words"),
    el("th", { class: "num" }, "Largest share error"))),
  el("tbody", {}, checked.map((h) => el("tr", {},
    el("td", {}, el("a", { href: h.accuracy.official_transcript, target: "_blank", rel: "noopener" }, `${h.witnesses.join(", ")}, ${h.date}`)),
    el("td", { class: "num" }, h.accuracy.official_words.toLocaleString()),
    el("td", { class: "num" }, h.accuracy.our_words.toLocaleString()),
    el("td", { class: "num" }, pts(h.accuracy.max_error))))),
);

const box = document.getElementById("hashes");
for (const h of idx) {
  box.append(el("h2", {}, `${h.witnesses.join(", ")}, ${h.date}`));
  const dl = el("dl", { class: "rules" });
  for (const [stage, files] of Object.entries(h.manifest)) {
    for (const [f, hash] of Object.entries(files)) {
      dl.append(el("dt", {}, `${stage}: ${f}`), el("dd", { class: "hash" }, hash));
    }
  }
  box.append(el("p", { class: "note" }, `Source: ${h.source.publisher} video ${h.source.id}`), dl);
}
