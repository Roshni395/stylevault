import { $, api, el, fillSelect, refreshItems, sendJSON, state } from "./api.js";

let filter = "";
let editing = null;

export function swatches(colours) {
  return colours.map((c) => el("span", { className: "swatch", style: `background:${c.hex}`, title: c.name }));
}

function renderFilter() {
  const kinds = ["", ...Object.keys(state.taxonomy.categories)];
  $("#kind-filter").replaceChildren(
    ...kinds.map((k) =>
      el("button", {
        className: "chip" + (k === filter ? " active" : ""),
        textContent: k || "all",
        onclick: () => { filter = k; renderFilter(); renderGrid(); },
      })));
}

function renderGrid() {
  const items = state.items.filter((i) => !filter || i.kind === filter);
  $("#grid").replaceChildren(
    ...items.map((item) =>
      el("div", { className: "tile", onclick: () => openEditor(item) },
        el("img", { src: `/api/items/${item.id}/image`, alt: item.name, loading: "lazy" }),
        el("div", {}, item.name, el("small", {}, `${item.category} · ${item.times_worn}× worn`), swatches(item.colours)))));
  if (!items.length) $("#grid").replaceChildren(el("p", { className: "note" }, "Nothing here yet. Add some photos."));
}

function openEditor(item) {
  editing = item;
  const form = $("#edit-form");
  const { categories, occasions, patterns, seasons } = state.taxonomy;
  fillSelect(form.kind, Object.keys(categories), item.kind);
  const fillCategories = (kind, selected) => fillSelect(form.category, Object.keys(categories[kind]), selected);
  fillCategories(item.kind, item.category);
  form.kind.onchange = () => fillCategories(form.kind.value);
  fillSelect(form.pattern, patterns, item.pattern);
  fillSelect(form.season, seasons, item.season);
  form.occasions.replaceChildren(...Object.keys(occasions).map((o) =>
    el("option", { value: o, textContent: o, selected: item.occasions.includes(o) })));
  form.name.value = item.name;
  form.formality.value = item.formality;
  form.shade.value = item.shade || "#000000";
  form.notes.value = item.notes;
  $("#edit-dialog").showModal();
}

async function saveEdit(event) {
  const form = $("#edit-form");
  if (event.submitter?.value !== "save" || !editing) return;
  const body = {
    name: form.name.value, kind: form.kind.value, category: form.category.value, pattern: form.pattern.value,
    occasions: [...form.occasions.selectedOptions].map((o) => o.value), formality: Number(form.formality.value),
    season: form.season.value, notes: form.notes.value,
  };
  if (form.kind.value === "makeup") body.shade = form.shade.value;
  try {
    await sendJSON(`/api/items/${editing.id}`, "PATCH", body);
    await refreshItems();
    renderGrid();
  } catch (err) {
    alert(err.message);
  }
}

async function deleteEditing() {
  if (!editing || !confirm(`Delete "${editing.name}"?`)) return;
  await api(`/api/items/${editing.id}`, { method: "DELETE" });
  $("#edit-dialog").close();
  await refreshItems();
  renderGrid();
}

async function upload(files) {
  if (!files.length) return;
  const msg = $("#upload-msg");
  msg.textContent = `Processing ${files.length} photo(s)… this can take a while on CPU.`;
  const body = new FormData();
  [...files].forEach((f) => body.append("files", f));
  if ($("#upload-kind").value) body.append("kind", $("#upload-kind").value);
  try {
    const result = await (await api("/api/items", { method: "POST", body })).json();
    const notes = [`Added ${result.items.length} item(s).`, ...result.errors];
    if (!result.ml.clip) notes.push("CLIP isn't installed, so please set the category and tags by hand (click an item).");
    if (!result.ml.rembg && $("#upload-kind").value !== "makeup") notes.push("rembg isn't installed, so backgrounds were kept.");
    msg.textContent = notes.join(" ");
  } catch (err) {
    msg.textContent = err.message;
  }
  await refreshItems();
  renderGrid();
}

export async function initWardrobe() {
  fillSelect($("#upload-kind"), ["", ...Object.keys(state.taxonomy.categories)]);
  $("#upload-kind").options[0].textContent = "kind: auto";
  $("#upload-files").onchange = (e) => { upload(e.target.files); e.target.value = ""; };
  $("#edit-form").addEventListener("submit", saveEdit);
  $("#delete-item").onclick = deleteEditing;
  await refreshItems();
  renderFilter();
  renderGrid();
}
