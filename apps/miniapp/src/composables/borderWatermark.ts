import { computed, reactive } from "vue";

import {
  framePresets,
  getBrandLogo,
  getFramePreset,
  type BrandLogoId,
  type FramePreset,
} from "../config/borderWatermark";

const STORAGE_KEY = "supertools.border-watermark.settings.v2";
const LIBRARY_KEY = "supertools.border-watermark.templates.v1";
export const MAX_FRAME_PHOTOS = 9;
export const MAX_FRAME_EDGE = 4096;

export const photoFields = ["model", "capturedAt", "location", "focalLength", "aperture", "shutter", "iso"] as const;
export type PhotoField = (typeof photoFields)[number];
export type PhotoFields = Record<PhotoField, string>;

export interface BorderWatermarkSettings {
  presetId: FramePreset["id"];
  brandId: BrandLogoId;
  framePercent: number;
  cornerRadius: number;
  signature: string;
  title: string;
  brandMode: "auto" | "manual" | "hidden" | "image";
  logoPath: string;
  frameColor: string;
  textColor: string;
  font: "sans" | "serif" | "mono";
  textScale: number;
  opacity: number;
  showModel: boolean;
  showDate: boolean;
  showLocation: boolean;
  showParameters: boolean;
}

export const defaultBorderWatermarkSettings: BorderWatermarkSettings = {
  presetId: "gallery",
  brandId: "apple",
  framePercent: 0,
  cornerRadius: 0,
  signature: "",
  title: "",
  brandMode: "auto",
  logoPath: "",
  frameColor: "",
  textColor: "",
  font: "sans",
  textScale: 100,
  opacity: 90,
  showModel: true,
  showDate: true,
  showLocation: false,
  showParameters: true,
};

export interface SavedFrameTemplate {
  id: string;
  name: string;
  settings: BorderWatermarkSettings;
}

function clamp(value: unknown, min: number, max: number, fallback: number) {
  const parsed = Number(value);
  return Number.isFinite(parsed) ? Math.min(max, Math.max(min, parsed)) : fallback;
}

function cleanText(value: unknown, maxLength: number) {
  if (typeof value !== "string") return "";
  return value.replace(/[\r\n]+/g, " ").replace(/\s{2,}/g, " ").trim().slice(0, maxLength);
}

function cleanColor(value: unknown) {
  return typeof value === "string" && /^#[0-9a-f]{6}$/i.test(value) ? value : "";
}

export function sanitizeBorderWatermarkSettings(
  value: Partial<BorderWatermarkSettings> | null | undefined,
): BorderWatermarkSettings {
  const source = value ?? {};
  const presetId = getFramePreset(source.presetId ?? "gallery").id;
  const brandId = getBrandLogo(source.brandId ?? "apple").id;

  return {
    presetId,
    brandId,
    framePercent: clamp(source.framePercent, 0, 18, getFramePreset(presetId).defaultFrame),
    cornerRadius: clamp(source.cornerRadius, 0, 40, 0),
    signature: source.brandMode === undefined && source.signature === "SUPERTOOLS STUDIO" ? "" : cleanText(source.signature, 40),
    title: cleanText(source.title, 48),
    brandMode: source.brandMode === "manual" || source.brandMode === "hidden" || source.brandMode === "image"
      ? source.brandMode : "auto",
    logoPath: typeof source.logoPath === "string" ? source.logoPath : "",
    frameColor: cleanColor(source.frameColor),
    textColor: cleanColor(source.textColor),
    font: source.font === "serif" || source.font === "mono" ? source.font : "sans",
    textScale: clamp(source.textScale, 70, 150, 100),
    opacity: clamp(source.opacity, 5, 100, 90),
    showModel: source.showModel !== false,
    showDate: source.showDate !== false,
    showLocation: source.showLocation === true,
    showParameters:
      typeof source.showParameters === "boolean" ? source.showParameters : true,
  };
}

export function formatParameterLine(settings: Pick<PhotoFields, "focalLength" | "aperture" | "shutter" | "iso"> & { showParameters: boolean }) {
  if (!settings.showParameters) return "";
  return [settings.focalLength, settings.aperture, settings.shutter, settings.iso]
    .filter(Boolean)
    .join(" ");
}

export function inferCameraBrand(make: string, model: string): BrandLogoId | undefined {
  const camera = `${make} ${model}`;
  if (/iphone|apple/i.test(camera)) return "apple";
  if (/panasonic|lumix/i.test(camera)) return "lumix";
  if (/olympus|om system|om digital/i.test(camera)) return "olympus";
  return brandLogoOrder.find((id) => new RegExp(`\\b${id}\\b`, "i").test(camera));
}

const brandLogoOrder = ["canon", "sony", "leica", "nikon", "fujifilm", "hasselblad", "ricoh", "dji"] as const;

export function resolvePhotoFields(metadata: Partial<PhotoFields> | null, edits: Partial<PhotoFields>): PhotoFields {
  return Object.fromEntries(photoFields.map((field) => [
    field, cleanText(edits[field] ?? metadata?.[field], field === "location" ? 48 : 40),
  ])) as PhotoFields;
}

export function useBorderWatermark() {
  const settings = reactive<BorderWatermarkSettings>({ ...defaultBorderWatermarkSettings });
  const library = reactive<{ favorites: FramePreset["id"][]; templates: SavedFrameTemplate[] }>({
    favorites: [], templates: [],
  });

  function restore() {
    const stored = uni.getStorageSync(STORAGE_KEY);
    if (stored && typeof stored === "object") Object.assign(settings, sanitizeBorderWatermarkSettings(stored));
    const storedLibrary = uni.getStorageSync(LIBRARY_KEY) as Partial<typeof library> | undefined;
    if (Array.isArray(storedLibrary?.favorites)) {
      library.favorites = framePresets.filter((preset) => storedLibrary?.favorites?.includes(preset.id)).map((preset) => preset.id);
    }
    if (storedLibrary && Array.isArray(storedLibrary.templates)) {
      library.templates = storedLibrary.templates.filter((item) => item?.id && typeof item.name === "string").slice(0, 12)
        .map((item) => ({ ...item, settings: sanitizeBorderWatermarkSettings(item.settings) }));
    }
  }

  function save() {
    const sanitized = sanitizeBorderWatermarkSettings(settings);
    uni.setStorageSync(STORAGE_KEY, sanitized);
    return sanitized;
  }

  function applyPreset(presetId: FramePreset["id"]) {
    const preset = getFramePreset(presetId);
    settings.presetId = preset.id;
    settings.framePercent = preset.defaultFrame;
    settings.frameColor = "";
    settings.textColor = "";
    save();
  }

  function persistLibrary() {
    uni.setStorageSync(LIBRARY_KEY, { favorites: library.favorites, templates: library.templates });
  }

  function toggleFavorite(id: FramePreset["id"]) {
    const index = library.favorites.indexOf(id);
    if (index < 0) library.favorites.push(id);
    else library.favorites.splice(index, 1);
    persistLibrary();
  }

  function saveTemplate(name: string) {
    const title = cleanText(name, 24);
    if (!title || library.templates.length >= 12) return false;
    library.templates.unshift({ id: String(Date.now()), name: title, settings: sanitizeBorderWatermarkSettings(settings) });
    persistLibrary();
    return true;
  }

  function applyTemplate(template: SavedFrameTemplate) {
    Object.assign(settings, template.settings);
    save();
  }

  function removeTemplate(id: string) {
    library.templates = library.templates.filter((template) => template.id !== id);
    persistLibrary();
  }

  return {
    settings,
    preset: computed(() => getFramePreset(settings.presetId)),
    library,
    restore,
    save,
    applyPreset,
    toggleFavorite,
    saveTemplate,
    applyTemplate,
    removeTemplate,
  };
}
