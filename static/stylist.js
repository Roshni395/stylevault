import { $, api, el, fillSelect, itemById, refreshItems, sendJSON, state } from "./api.js";

const SLOT_LABELS = {
  outfit_ids: "Outfit", footwear_ids: "Footwear", jewellery_ids: "Jewellery", makeup_ids: "Makeup", accessory_ids: "Accessories",
};
const handlers = {};

export function onLookAction(name, handler) {
  handlers[name] = handler;
}

function thumbnails(look) {
  return Object.keys(SLOT_LABELS).flatMap((slot) =>
    look[slot].map((id) => itemById(id)).filter(Boolean).map((item) =>
      el("figure", {}, el("img", { src: `/api/items/${item.id}/image`, alt: item.name }), el("figcaption", {}, `${SLOT_LABELS[slot]}: ${item.name}`))));
}

function lookCard(look, index) {
  const action = (label, name) => el("button", { className: "btn small ghost", textContent: label, onclick: () => handlers[name]?.(look) });
  const worn = el("button", { className: "btn small", textContent: "Mark worn" });
  worn.onclick = async () => {
    await api(`/api/looks/${look.id}/worn`, { method: "POST" });
    await refreshItems();
    worn.textContent = "Marked as worn ✓";
    worn.disabled = true;
  };
  return el("article", { className: "card look" },
    el("h2", {}, `${index + 1}. ${look.title}`),
    el("div", { className: "thumbs" }, thumbnails(look)),
    el("p", {}, el("strong", {}, "Why: "), look.why),
    el("p", {}, el("strong", {}, "Makeup: "), look.makeup_look),
    el("p", {}, el("strong", {}, "Hair: "), look.hair),
    el("div", { className: "actions" }, action("Board", "board"), action("Makeup preview", "makeup"), action("Poses", "poses"), worn));
}

async function suggest(event) {
  event.preventDefault();
  const form = event.target;
  const msg = $("#stylist-msg");
  const body = Object.fromEntries(["description", "occasion", "time_of_day", "setting", "weather", "vibe"].map((k) => [k, form[k].value]));
  msg.textContent = state.status.llm ? "Thinking… the local model can take up to a minute." : "Working it out…";
  try {
    await refreshItems();
    const result = await sendJSON("/api/stylist", "POST", body);
    msg.textContent = result.message || `Suggested by the ${result.source === "llm" ? "AI stylist" : "rule-based stylist"}.`;
    $("#looks").replaceChildren(...result.looks.map(lookCard));
  } catch (err) {
    msg.textContent = err.message;
  }
}

export function initStylist() {
  const form = $("#event-form");
  fillSelect(form.occasion, ["", ...Object.keys(state.taxonomy.occasions)]);
  form.occasion.options[0].textContent = "auto-detect";
  fillSelect(form.time_of_day, state.taxonomy.times_of_day, "evening");
  form.onsubmit = suggest;
}
