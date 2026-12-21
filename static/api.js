export const $ = (selector, root = document) => root.querySelector(selector);

export function el(tag, props = {}, ...children) {
  const node = Object.assign(document.createElement(tag), props);
  for (const child of children.flat()) {
    node.append(child instanceof Node ? child : document.createTextNode(child ?? ""));
  }
  return node;
}

export async function api(path, options = {}) {
  const res = await fetch(path, options);
  if (!res.ok) {
    const detail = await res.json().catch(() => ({}));
    throw new Error(detail.detail || `${res.status} ${res.statusText}`);
  }
  return res;
}

export const getJSON = async (path) => (await api(path)).json();

export const sendJSON = async (path, method, body) =>
  (await api(path, { method, headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) })).json();

export function fillSelect(select, values, selected) {
  select.replaceChildren(...values.map((v) => el("option", { value: v, textContent: v, selected: v === selected })));
}

export const state = { taxonomy: null, status: null, items: [] };

export async function refreshItems() {
  state.items = await getJSON("/api/items");
  return state.items;
}

export const itemById = (id) => state.items.find((i) => i.id === id);
