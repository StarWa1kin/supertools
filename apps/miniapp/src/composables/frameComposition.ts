import { getBrandLogo, getFramePreset, type WatermarkLayout } from "../config/borderWatermark";
import {
  formatParameterLine, inferCameraBrand, MAX_FRAME_EDGE, type BorderWatermarkSettings, type PhotoFields,
} from "./borderWatermark";

export interface FramePhoto {
  path: string;
  width: number;
  height: number;
  make: string;
  fields: PhotoFields;
}

export interface FrameRect {
  x: number;
  y: number;
  width: number;
  height: number;
}

interface FrameTile extends FrameRect {
  photo: FramePhoto;
}

const captionHeights: Record<WatermarkLayout, number> = {
  classic: 0.14, center: 0.17, plain: 0, card: 0.22,
  film: 0.095, editorial: 0.22, overlay: 0, collage: 0.15,
};

export function createFrameComposition(
  photo: FramePhoto,
  album: readonly FramePhoto[],
  settings: BorderWatermarkSettings,
  maxEdge = MAX_FRAME_EDGE,
) {
  const preset = getFramePreset(settings.presetId);
  const { layout } = preset;
  const source = layout === "collage" && album.length > 1 ? album : [photo];
  const anchor = source[0];
  const base = Math.min(anchor.width, anchor.height * 1.8);
  const margin = base * settings.framePercent / 100;
  const gap = base * 0.025;
  const { fields, make } = anchor;
  const brandId = settings.brandMode === "auto" ? inferCameraBrand(make, fields.model) : settings.brandId;
  const brand = brandId && brandId !== "custom" && (settings.brandMode === "auto" || settings.brandMode === "manual")
    ? getBrandLogo(brandId) : undefined;
  const logo = settings.brandMode === "image" ? settings.logoPath : brand?.asset;
  const model = settings.showModel ? fields.model : "";
  const date = settings.showDate ? fields.capturedAt : "";
  const location = settings.showLocation ? fields.location : "";
  const parameters = formatParameterLine({ ...fields, showParameters: settings.showParameters });
  const caption = { brand: brand?.shortName ?? "", logo, logoBadge: Boolean(brand?.asset), model, date, location, parameters,
    title: settings.title, signature: settings.signature };
  const hasCaption = Object.entries(caption).some(([key, value]) => key !== "logoBadge" && Boolean(value));
  const captionHeight = hasCaption ? base * captionHeights[layout] * Math.max(1, settings.textScale / 115) : 0;

  const collage = source.length > 1;
  const cell = (anchor.width - gap) / 2;
  const rowHeight = Math.max(cell * 0.72, anchor.width * 0.32);
  const rows = Math.ceil(source.length / 2);
  const contentHeight = collage ? rows * rowHeight + (rows - 1) * gap : anchor.height;
  const tiles: FrameTile[] = source.map((item, index) => ({
    photo: item,
    x: margin + (collage ? (index % 2) * (cell + gap) : 0),
    y: margin + (collage ? Math.floor(index / 2) * (rowHeight + gap) : 0),
    width: collage && !(index === source.length - 1 && index % 2 === 0) ? cell : anchor.width,
    height: collage ? rowHeight : anchor.height,
  }));
  const rawWidth = anchor.width + 2 * margin;
  const rawHeight = contentHeight + 2 * margin + captionHeight;
  const scale = Math.min(1, maxEdge / Math.max(rawWidth, rawHeight), Math.sqrt(12_000_000 / (rawWidth * rawHeight)));

  return {
    width: Math.max(1, Math.floor(rawWidth * scale)),
    height: Math.max(1, Math.floor(rawHeight * scale)),
    rawWidth, rawHeight, scale, tiles, base, margin, caption, captionHeight, layout,
    imageBottom: margin + contentHeight,
    hasCaption,
    background: settings.frameColor || preset.background,
    foreground: settings.textColor || preset.foreground,
    muted: settings.textColor || preset.muted,
    font: settings.font,
    textScale: settings.textScale / 100,
    opacity: settings.opacity / 100,
    radius: base * settings.cornerRadius / 1000,
  };
}

export type FrameComposition = ReturnType<typeof createFrameComposition>;

export function coverCrop(photo: Pick<FramePhoto, "width" | "height">, target: Pick<FrameRect, "width" | "height">): FrameRect {
  const ratio = target.width / target.height;
  const width = Math.min(photo.width, photo.height * ratio);
  const height = Math.min(photo.height, photo.width / ratio);
  return { x: (photo.width - width) / 2, y: (photo.height - height) / 2, width, height };
}
