import { getJSON, el } from "./common.js";

const box = document.getElementById("hashes");
const idx = await getJSON("/data/index.json");
for (const h of idx) {
  const d = await getJSON(`/data/${h.slug}.json`);
  box.append(el("h2", {}, `${h.witnesses.join(", ")}, ${h.date}`));
  const dl = el("dl", { class: "rules" });
  for (const [stage, files] of Object.entries(d.manifest)) {
    for (const [f, hash] of Object.entries(files)) {
      dl.append(el("dt", {}, `${stage}: ${f}`), el("dd", { class: "hash" }, hash));
    }
  }
  box.append(el("p", { class: "note" }, `Source: ${d.source.publisher} video ${d.source.id}`), dl);
}
