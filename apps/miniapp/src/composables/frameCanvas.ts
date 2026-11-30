import type { ComponentPublicInstance } from "vue";

import { coverCrop, type FrameComposition, type FrameRect } from "./frameComposition";

interface CanvasImage {
  src: string;
  width: number;
  height: number;
  naturalWidth?: number;
  naturalHeight?: number;
  onload: (() => void) | null;
  onerror: (() => void) | null;
}

export interface FrameCanvas {
  width: number;
  height: number;
  getContext(type: "2d"): CanvasRenderingContext2D | null;
  createImage?: () => CanvasImage;
}

export type FrameFileType = "jpg" | "png";

declare const wx: {
  canvasToTempFilePath(options: {
    canvas: FrameCanvas; width: number; height: number; destWidth: number; destHeight: number;
    fileType: FrameFileType; quality: number;
    success: (result: { tempFilePath: string }) => void; fail: (reason: unknown) => void;
  }): void;
};

export function getFrameCanvas(id: string, component: ComponentPublicInstance | undefined): Promise<FrameCanvas> {
  // #ifdef H5
  const host = document.getElementById(id);
  if (!host) return Promise.reject(new Error("画布尚未加载"));
  const canvas = host.querySelector("canvas") ?? document.createElement("canvas");
  Object.assign(canvas.style, { display: "block", width: "100%", height: "100%" });
  if (!canvas.parentElement) host.appendChild(canvas);
  return Promise.resolve(canvas);
  // #endif

  // #ifdef MP-WEIXIN
  return new Promise((resolve, reject) => {
    uni.createSelectorQuery().in(component).select(`#${id}`).node((result: { node?: FrameCanvas } | null) => {
      const canvas = result?.node;
      if (canvas) resolve(canvas);
      else reject(new Error("画布尚未加载"));
    }).exec();
  });
  // #endif

  // #ifndef H5 || MP-WEIXIN
  return Promise.reject(new Error("当前平台不支持边框水印画布"));
  // #endif
}

const imageCaches = new WeakMap<FrameCanvas, Map<string, Promise<CanvasImage>>>();

function loadFrameImage(canvas: FrameCanvas, path: string): Promise<CanvasImage> {
  const cache = imageCaches.get(canvas) ?? new Map<string, Promise<CanvasImage>>();
  imageCaches.set(canvas, cache);
  const cached = cache.get(path);
  if (cached) return cached;

  const pending = new Promise<CanvasImage>((resolve, reject) => {
    const image = canvas.createImage?.() ?? new Image() as unknown as CanvasImage;
    image.onload = () => {
      image.onload = image.onerror = null;
      resolve(image);
    };
    image.onerror = () => {
      image.onload = image.onerror = null;
      reject(new Error("图片无法解码"));
    };
    image.src = path;
  });
  if (cache.size >= 3) cache.delete(cache.keys().next().value as string);
  cache.set(path, pending);
  void pending.catch(() => { if (cache.get(path) === pending) cache.delete(path); });
  return pending;
}

function imageSize(image: CanvasImage) {
  return { width: image.naturalWidth || image.width, height: image.naturalHeight || image.height };
}

function clipRounded(ctx: CanvasRenderingContext2D, rect: FrameRect, radius: number) {
  const { x, y, width, height } = rect;
  const r = Math.min(radius, width / 2, height / 2);
  ctx.beginPath();
  ctx.moveTo(x + r, y);
  ctx.arcTo(x + width, y, x + width, y + height, r);
  ctx.arcTo(x + width, y + height, x, y + height, r);
  ctx.arcTo(x, y + height, x, y, r);
  ctx.arcTo(x, y, x + width, y, r);
  ctx.closePath();
  ctx.clip();
}

const fonts = { sans: "sans-serif", serif: "serif", mono: "monospace" };

function drawCaption(ctx: CanvasRenderingContext2D, frame: FrameComposition, logo?: CanvasImage) {
  const { layout, caption: c, rawWidth: width, base, captionHeight, imageBottom, foreground, muted, font, textScale } = frame;
  if (!frame.hasCaption || layout === "plain") return;

  const inset = frame.margin + base * 0.038;
  const innerWidth = width - 2 * inset;
  const center = width / 2;
  const right = width - inset;
  const top = imageBottom;
  const title = c.title || c.model;
  const details = [c.date, c.location, c.signature].filter(Boolean).join("  ·  ");

  function text(value: string, x: number, y: number, size: number, maxWidth: number, options: {
    weight?: number; color?: string; align?: CanvasTextAlign; family?: string;
  } = {}) {
    if (!value || maxWidth <= 0) return;
    ctx.fillStyle = options.color ?? foreground;
    ctx.textAlign = options.align ?? "left";
    ctx.textBaseline = "middle";
    ctx.font = `${options.weight ?? 400} ${Math.max(1, size * base * textScale).toFixed(2)}px ${options.family ?? fonts[font]}`;
    ctx.fillText(value, x, y, maxWidth);
  }

  function mark(x: number, y: number, available: number, align: CanvasTextAlign) {
    if (!logo) {
      text(c.brand, x, y, 0.024, available, { weight: 700, align });
      return;
    }
    const size = imageSize(logo);
    const height = base * 0.041 * textScale;
    const factor = Math.min(height / size.height, available / size.width);
    const w = size.width * factor;
    const h = size.height * factor;
    const left = align === "center" ? x - w / 2 : align === "right" ? x - w : x;
    if (c.logoBadge) {
      const pad = base * 0.005;
      ctx.fillStyle = "#fff";
      ctx.fillRect(left - pad, y - h / 2 - pad, w + pad * 2, h + pad * 2);
    }
    ctx.drawImage(logo as unknown as CanvasImageSource, left, y - h / 2, w, h);
  }

  if (layout === "overlay") {
    const primary = title || c.signature;
    const lines = [c.model !== primary ? c.model : "", c.parameters, c.date, c.location, c.signature !== primary ? c.signature : ""]
      .filter(Boolean).join("  ·  ");
    const y = imageBottom - base * 0.052;
    ctx.save();
    ctx.globalAlpha = frame.opacity;
    ctx.shadowColor = "rgba(0, 0, 0, 0.8)";
    ctx.shadowBlur = Math.max(1, base * 0.008 * frame.scale);
    text(primary, inset, lines ? y - base * 0.036 : y, 0.034, innerWidth * 0.76, { weight: 700 });
    text(lines, inset, y, 0.02, innerWidth * 0.76);
    mark(right, y, innerWidth * 0.19, "right");
    ctx.restore();
    return;
  }

  if (layout === "classic") {
    const identity = [c.model !== title ? c.model : "", c.date, c.signature].filter(Boolean).join("  ·  ");
    const rightLines = [c.parameters, c.location].filter(Boolean);
    const hasMark = Boolean(logo || c.brand);
    const hasRight = hasMark || rightLines.length > 0;
    const primaryWidth = innerWidth * (hasRight ? 0.46 : 1);
    const leftY = top + captionHeight * (identity && title ? 0.37 : 0.5);
    text(title || identity, inset, leftY, 0.029, primaryWidth, { weight: 700 });
    if (title) text(identity, inset, top + captionHeight * 0.67, 0.019, primaryWidth, { color: muted });
    const markX = rightLines.length ? inset + innerWidth * 0.56 : right;
    mark(markX, top + captionHeight * 0.5, innerWidth * 0.19, rightLines.length ? "center" : "right");
    const paramsX = inset + innerWidth * (hasMark ? 0.68 : 0.54);
    if (hasMark && rightLines.length) {
      ctx.fillStyle = muted;
      ctx.fillRect(paramsX - base * 0.018, top + captionHeight * 0.27, Math.max(1, base * 0.0015), captionHeight * 0.46);
    }
    text(rightLines[0] ?? "", paramsX, top + captionHeight * (rightLines.length === 2 ? 0.37 : 0.5), 0.023, right - paramsX, { weight: 600 });
    text(rightLines[1] ?? "", paramsX, top + captionHeight * 0.67, 0.017, right - paramsX, { color: muted });
    return;
  }

  if (layout === "film") {
    const line = [title, c.model !== title ? c.model : "", c.parameters, details].filter(Boolean).join("  /  ");
    const hasMark = Boolean(logo || c.brand);
    text(line, inset, top + captionHeight * 0.52, 0.023, innerWidth * (hasMark ? 0.72 : 1), { family: "monospace", weight: 600 });
    mark(right, top + captionHeight * 0.52, innerWidth * 0.22, "right");
    return;
  }

  if (layout === "center" || layout === "card") {
    const main = layout === "card" ? c.title || c.signature || c.model : title;
    const line = [c.model !== main ? c.model : "", c.parameters, c.date, c.location, c.signature !== main ? c.signature : ""].filter(Boolean).join("  ·  ");
    const hasMark = Boolean(logo || c.brand);
    mark(center, top + captionHeight * (main || line ? 0.25 : 0.5), innerWidth * 0.31, "center");
    text(main, center, top + captionHeight * (hasMark ? 0.56 : line ? 0.37 : 0.5), layout === "card" ? 0.046 : 0.035, innerWidth, { align: "center", weight: 700 });
    text(line, center, top + captionHeight * (main || hasMark ? 0.79 : 0.5), 0.02, innerWidth, { align: "center", color: muted });
    return;
  }

  const line = [c.model !== title ? c.model : "", c.parameters, details].filter(Boolean).join("  ·  ");
  text(title, inset, top + captionHeight * (line ? 0.38 : 0.5), layout === "editorial" ? 0.055 : 0.038, innerWidth * 0.7, { weight: 700, family: layout === "editorial" && font === "sans" ? "serif" : undefined });
  text(line, inset, top + captionHeight * (title ? 0.73 : 0.5), 0.02, innerWidth * 0.74, { color: muted });
  mark(right, top + captionHeight * 0.52, innerWidth * 0.2, "right");
}

export async function drawFrame(canvas: FrameCanvas, frame: FrameComposition, isCurrent = () => true) {
  const firstImage = await loadFrameImage(canvas, frame.tiles[0].photo.path);
  const logo = frame.caption.logo && frame.layout !== "plain"
    ? await loadFrameImage(canvas, frame.caption.logo).catch(() => undefined) : undefined;
  if (!isCurrent()) return;

  canvas.width = frame.width;
  canvas.height = frame.height;
  const ctx = canvas.getContext("2d");
  if (!ctx) throw new Error("无法创建绘图上下文");
  ctx.scale(frame.width / frame.rawWidth, frame.height / frame.rawHeight);
  ctx.fillStyle = frame.background;
  ctx.fillRect(0, 0, frame.rawWidth, frame.rawHeight);

  for (const [index, tile] of frame.tiles.entries()) {
    const image = index === 0 ? firstImage : await loadFrameImage(canvas, tile.photo.path);
    if (!isCurrent()) return;
    const crop = coverCrop(imageSize(image), tile);
    ctx.save();
    if (frame.radius > 0) clipRounded(ctx, tile, frame.radius);
    ctx.drawImage(image as unknown as CanvasImageSource, crop.x, crop.y, crop.width, crop.height, tile.x, tile.y, tile.width, tile.height);
    ctx.restore();
  }
  drawCaption(ctx, frame, logo);
}

export function frameCanvasToFile(canvas: FrameCanvas, fileType: FrameFileType): Promise<string> {
  return new Promise((resolve, reject) => {
    const { width, height } = canvas;
    wx.canvasToTempFilePath({
      canvas, width, height, destWidth: width, destHeight: height, fileType, quality: 0.96,
      success: (result) => resolve(result.tempFilePath), fail: reject,
    });
  });
}

export async function storeFrameLogo(path: string, bytes: number) {
  // #ifdef H5
  const canvas = document.createElement("canvas");
  const image = await loadFrameImage(canvas, path);
  const size = imageSize(image);
  const scale = Math.min(1, 320 / Math.max(size.width, size.height));
  canvas.width = Math.max(1, Math.round(size.width * scale));
  canvas.height = Math.max(1, Math.round(size.height * scale));
  canvas.getContext("2d")?.drawImage(image as unknown as CanvasImageSource, 0, 0, canvas.width, canvas.height);
  return canvas.toDataURL("image/png");
  // #endif

  // #ifndef H5
  if (bytes > 2 * 1024 * 1024) throw new Error("请使用不超过 2 MB 的标识图片");
  return new Promise<string>((resolve, reject) => {
    uni.saveFile({ tempFilePath: path, success: (result) => resolve(result.savedFilePath), fail: reject });
  });
  // #endif
}
