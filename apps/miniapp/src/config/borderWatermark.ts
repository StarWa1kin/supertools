export type BrandLogoId =
  | "apple" | "canon" | "sony" | "leica" | "nikon" | "fujifilm"
  | "hasselblad" | "ricoh" | "lumix" | "olympus" | "dji" | "custom";
export type WatermarkLayout =
  | "classic" | "center" | "plain" | "card" | "film" | "editorial" | "overlay" | "collage";
export type TemplateGroup = "camera" | "frames" | "creative";

export interface BrandLogoPack {
  id: BrandLogoId;
  name: string;
  shortName: string;
  asset?: string;
}

export interface FramePreset {
  id: "gallery" | "noir" | "paper" | "mono" | "center" | "white" | "black" | "postcard" | "overlay" | "collage";
  name: string;
  background: string;
  foreground: string;
  muted: string;
  defaultFrame: number;
  layout: WatermarkLayout;
  group: TemplateGroup;
}

export const brandLogoPacks: BrandLogoPack[] = [
  {
    id: "apple",
    name: "Apple",
    shortName: "APPLE",
    asset: "/static/brand-logos/apple.svg",
  },
  {
    id: "canon",
    name: "Canon",
    shortName: "Canon",
    asset: "/static/brand-logos/canon.jpg",
  },
  {
    id: "sony",
    name: "Sony",
    shortName: "SONY",
    asset: "/static/brand-logos/sony.svg",
  },
  ...([
    ["leica", "Leica"], ["nikon", "Nikon"], ["fujifilm", "FUJIFILM"],
    ["hasselblad", "Hasselblad"], ["ricoh", "RICOH"], ["lumix", "LUMIX"],
    ["olympus", "OLYMPUS"], ["dji", "DJI"],
  ] as const).map(([id, name]) => ({ id, name, shortName: name })),
  {
    id: "custom",
    name: "纯文字",
    shortName: "STUDIO",
  },
];

export const framePresets: FramePreset[] = [
  {
    id: "gallery",
    name: "画廊白",
    background: "#f7f5ef",
    foreground: "#171713",
    muted: "#77746c",
    defaultFrame: 0,
    layout: "classic",
    group: "camera",
  },
  {
    id: "noir",
    name: "暗房黑",
    background: "#111111",
    foreground: "#f5f2e9",
    muted: "#8e8b84",
    defaultFrame: 7,
    layout: "classic",
    group: "camera",
  },
  {
    id: "paper",
    name: "暖相纸",
    background: "#e9deca",
    foreground: "#2c261e",
    muted: "#857968",
    defaultFrame: 10,
    layout: "card",
    group: "frames",
  },
  {
    id: "mono",
    name: "银盐灰",
    background: "#d7d8d5",
    foreground: "#20211f",
    muted: "#6d706b",
    defaultFrame: 6,
    layout: "film",
    group: "creative",
  },
  {
    id: "center", name: "居中铭牌",
    background: "#faf8f1", foreground: "#282822", muted: "#67675e",
    defaultFrame: 4, layout: "center", group: "camera",
  },
  {
    id: "white", name: "纯净白边",
    background: "#ffffff", foreground: "#181818", muted: "#676767",
    defaultFrame: 6, layout: "plain", group: "frames",
  },
  {
    id: "black", name: "纯净黑边",
    background: "#11151a", foreground: "#ffffff", muted: "#a8acb3",
    defaultFrame: 6, layout: "plain", group: "frames",
  },
  {
    id: "postcard", name: "旅行明信片",
    background: "#f7ebd8", foreground: "#482c24", muted: "#765648",
    defaultFrame: 6, layout: "editorial", group: "creative",
  },
  {
    id: "overlay", name: "透明叠印",
    background: "#171915", foreground: "#ffffff", muted: "#ffffff",
    defaultFrame: 0, layout: "overlay", group: "creative",
  },
  {
    id: "collage", name: "双列相册",
    background: "#f2f1e9", foreground: "#24261d", muted: "#676a55",
    defaultFrame: 4, layout: "collage", group: "creative",
  },
];

export function getBrandLogo(id: BrandLogoId) {
  return brandLogoPacks.find((brand) => brand.id === id) ?? brandLogoPacks[0];
}

export function getFramePreset(id: FramePreset["id"]) {
  return framePresets.find((preset) => preset.id === id) ?? framePresets[0];
}
