import { readFile } from "node:fs/promises";

class Element {
  constructor(src) { this.src = src; this.props = {}; this.kids = []; this.loops = []; }
  child(value) { this.kids.push(value); return this; }
  children(values) { this.kids.push(...values); return this; }
  loop(property, options) { this.loops.push({ property, ...options }); return this; }
  size_full() { this.props.full = true; return this; }
  w_full() { this.props.wFull = true; return this; }
}
for (const method of ["absolute", "left", "top", "w", "h", "bg", "opacity", "overflow_hidden", "id",
  "cursor_pointer", "on_click", "flex", "flex_row", "flex_col", "justify_center", "justify_between",
  "items_center", "px", "rounded", "text_color", "text_size", "whitespace_nowrap", "relative"]) {
  Element.prototype[method] = function (value = true) { this.props[method] = value; return this; };
}
export const div = () => new Element();
export const image = (src) => new Element(src);
export const theme = () => ({ accent: "#f2c14e" });

// Only host packages are doubled; draw.js and all its relative dependencies run unchanged.
export async function loadScene(url) {
  const source = (await readFile(url, "utf8"))
    .replace(/from "(?:gpui-kit|herdr)"/g, `from ${JSON.stringify(import.meta.url)}`)
    .replace(/from "(\.\/[^\"]+)"/g, (_, path) => `from ${JSON.stringify(new URL(path, url).href)}`);
  return (await import(`data:text/javascript;base64,${Buffer.from(source).toString("base64")}`)).scene;
}

const intersect = (a, b) => ({
  left: Math.max(a.left, b.left), top: Math.max(a.top, b.top),
  right: Math.min(a.right, b.right), bottom: Math.min(a.bottom, b.bottom),
});

// Resolve absolute children, size_full, inherited opacity and overflow clips in art pixels.
export function flatten(elements, W, H, P) {
  const out = [], viewport = { left: 0, top: 0, right: W, bottom: H };
  const visit = (node, parent, clip, opacity, ancestors) => {
    if (!(node instanceof Element)) return;
    const p = node.props;
    const x = parent.x + (p.left ?? 0) / P, y = parent.y + (p.top ?? 0) / P;
    const w = p.w === undefined ? (p.full || p.wFull ? parent.w : 0) : p.w / P;
    const h = p.h === undefined ? (p.full ? parent.h : 0) : p.h / P;
    const bounds = { left: x, top: y, right: x + w, bottom: y + h };
    const row = { node, x, y, w, h, opacity: opacity * (p.opacity ?? 1), visible: intersect(bounds, clip), ancestors };
    out.push(row);
    const childClip = p.overflow_hidden ? intersect(clip, bounds) : clip;
    for (const child of node.kids) visit(child, row, childClip, row.opacity, [...ancestors, node]);
  };
  for (const element of elements) visit(element, { x: 0, y: 0, w: W, h: H }, viewport, 1, []);
  return out;
}
