import { $, el, getJSON, state } from "./api.js";
import { initActions } from "./actions.js";
import { initCoach } from "./posecoach.js";
import { initProfile } from "./profile.js";
import { initStylist } from "./stylist.js";
import { initWardrobe } from "./wardrobe.js";

function renderStatus() {
  const s = state.status;
  const badge = (label, on) => el("span", { className: "badge" + (on ? " on" : ""), title: on ? "active" : "not available" }, label);
  $("#status").replaceChildren(
    badge("CLIP tagging", s.clip), badge("Background removal", s.rembg),
    badge(`Stylist: ${s.stylist_mode === "llm" ? s.llm_model : "rules"}`, s.llm), badge("Try-on", s.tryon));
}

function initTabs() {
  document.querySelectorAll("#tabs button").forEach((button) => {
    button.onclick = () => {
      document.querySelectorAll("#tabs button, .tab").forEach((n) => n.classList.remove("active"));
      button.classList.add("active");
      $(`#${button.dataset.tab}`).classList.add("active");
      document.dispatchEvent(new CustomEvent("tab-shown", { detail: button.dataset.tab }));
    };
  });
}

[state.taxonomy, state.status] = await Promise.all([getJSON("/api/taxonomy"), getJSON("/api/status")]);
renderStatus();
initTabs();
await initWardrobe();
await initProfile();
initStylist();
initActions();
initCoach();
document.body.dataset.ready = "1";
