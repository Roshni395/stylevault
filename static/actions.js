import { $, el } from "./api.js";
import { openMakeupPreview } from "./makeup.js";
import { openCoach } from "./posecoach.js";
import { onLookAction } from "./stylist.js";

export function showDialog(...content) {
  $("#view-body").replaceChildren(...content);
  $("#view-dialog").showModal();
}

export function initActions() {
  onLookAction("board", (look) => {
    const src = `/api/looks/${look.id}/board.png`;
    showDialog(el("img", { src, alt: "Outfit board", style: "width:100%" }),
      el("a", { href: src, download: `${look.title}.png`, className: "btn small", textContent: "Download board" }));
  });
  onLookAction("makeup", (look) => openMakeupPreview(look, showDialog));
  onLookAction("poses", async (look) => {
    await openCoach(look);
    $('#tabs [data-tab="coach"]').click();
  });
}
