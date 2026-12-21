import { $, api, fillSelect, getJSON, sendJSON, state } from "./api.js";

const csv = (text) => text.split(",").map((s) => s.trim()).filter(Boolean);

function showPhoto(which, available) {
  const img = $(`#photo-${which}`);
  if (available) img.src = `/api/profile/photo/${which}?t=${Date.now()}`;
  else img.removeAttribute("src");
}

export async function loadProfile() {
  const profile = await getJSON("/api/profile");
  const form = $("#profile-form");
  fillSelect(form.undertone, state.taxonomy.undertones, profile.undertone);
  form.styles.value = profile.styles.join(", ");
  form.avoid.value = profile.avoid.join(", ");
  form.note.value = profile.note;
  showPhoto("body", profile.has_body);
  showPhoto("face", profile.has_face);
  return profile;
}

export async function initProfile() {
  await loadProfile();
  $("#profile-form").onsubmit = async (event) => {
    event.preventDefault();
    const form = event.target;
    await sendJSON("/api/profile", "PUT", {
      undertone: form.undertone.value, styles: csv(form.styles.value), avoid: csv(form.avoid.value), note: form.note.value,
    });
    $("#profile-msg").textContent = "Saved.";
  };
  document.querySelectorAll("input[data-photo]").forEach((input) => {
    input.onchange = async () => {
      const which = input.dataset.photo;
      const body = new FormData();
      body.append("file", input.files[0]);
      await api(`/api/profile/photo/${which}`, { method: "POST", body });
      showPhoto(which, true);
      input.value = "";
    };
  });
}
