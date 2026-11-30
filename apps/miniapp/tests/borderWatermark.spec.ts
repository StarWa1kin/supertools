import { describe, expect, it } from "vitest";

import {
  defaultBorderWatermarkSettings,
  formatParameterLine,
  inferCameraBrand,
  resolvePhotoFields,
  sanitizeBorderWatermarkSettings,
} from "../src/composables/borderWatermark";
import { coverCrop, createFrameComposition, type FramePhoto } from "../src/composables/frameComposition";
import {
  brandLogoPacks,
  framePresets,
  getBrandLogo,
  getFramePreset,
} from "../src/config/borderWatermark";

describe("border watermark settings", () => {
  it("ships the requested brand logo packs", () => {
    expect(brandLogoPacks.map((brand) => brand.id)).toEqual(
      expect.arrayContaining(["apple", "canon", "sony"]),
    );
    expect(brandLogoPacks.filter((brand) => brand.asset)).toHaveLength(3);
  });

  it("keeps frame and brand lookups on a safe default", () => {
    expect(getFramePreset("missing" as never).id).toBe(framePresets[0].id);
    expect(getBrandLogo("missing" as never).id).toBe(brandLogoPacks[0].id);
  });

  it("sanitizes stored values and clamps visual controls", () => {
    expect(
      sanitizeBorderWatermarkSettings({
        presetId: "missing" as never,
        brandId: "missing" as never,
        framePercent: 99,
        cornerRadius: -8,
        signature: "  MY   STUDIO\n2026  ",
        showParameters: false,
      }),
    ).toMatchObject({
      presetId: "gallery",
      brandId: "apple",
      framePercent: 18,
      cornerRadius: 0,
      signature: "MY STUDIO 2026",
      showParameters: false,
    });
  });

  it("builds a compact camera parameter line", () => {
    const settings = { showParameters: true, focalLength: "24mm", aperture: "f/1.8", shutter: "1/60", iso: "ISO200" };
    expect(formatParameterLine(settings)).toBe(
      "24mm f/1.8 1/60 ISO200",
    );
    expect(
      formatParameterLine({
        ...settings,
        showParameters: false,
      }),
    ).toBe("");
  });

  it("preserves old styles without reusing sample metadata", () => {
    const legacy = { presetId: "noir" as const, signature: "SUPERTOOLS STUDIO", model: "iPhone 17 Pro", framePercent: 9 };
    const style = sanitizeBorderWatermarkSettings(legacy);
    expect(style).toMatchObject({ presetId: "noir", signature: "", framePercent: 9, brandMode: "auto", showLocation: false });
    expect(style).not.toHaveProperty("model");
  });
});

function photo(path: string, width: number, height: number, fields: Partial<FramePhoto["fields"]> = {}): FramePhoto {
  return { path, width, height, fields: resolvePhotoFields(fields, {}), make: "" };
}

describe("border watermark composition", () => {
  it("keeps manual edits and intentional blanks local to their own photo", () => {
    const first = photo("first", 2400, 1600, { model: "Canon EOS R5", focalLength: "50mm", location: "GPS" });
    first.fields = resolvePhotoFields(first.fields, { focalLength: "", model: "Edited Canon" });
    const second = photo("second", 1600, 2400, { model: "Nikon Zf", focalLength: "35mm" });
    const empty = photo("empty", 1000, 1000);
    const style = { ...defaultBorderWatermarkSettings, brandMode: "manual" as const, brandId: "sony" as const };
    expect(createFrameComposition(first, [first, second], style).caption).toMatchObject({
      model: "Edited Canon", brand: "SONY", parameters: "", location: "",
    });
    expect(createFrameComposition(second, [first, second], style).caption).toMatchObject({
      model: "Nikon Zf", brand: "SONY", parameters: "35mm",
    });
    expect(createFrameComposition(empty, [empty], defaultBorderWatermarkSettings)).toMatchObject({
      hasCaption: false, captionHeight: 0, caption: { brand: "", model: "", parameters: "" },
    });
    expect(inferCameraBrand("Panasonic", "DC-S5M2")).toBe("lumix");
  });

  it("shares layout proportions across different export limits and honors edge limits", () => {
    const original = photo("portrait", 6000, 9000, { model: "X-T5" });
    const style = { ...defaultBorderWatermarkSettings, presetId: "paper" as const, framePercent: 10 };
    const preview = createFrameComposition(original, [original], style, 1200);
    const output = createFrameComposition(original, [original], style);
    expect(Math.max(output.width, output.height)).toBe(4096);
    expect(output.width * output.height).toBeLessThanOrEqual(12_000_000);
    expect(preview.rawWidth).toBe(output.rawWidth);
    expect(preview.height / preview.width).toBeCloseTo(output.height / output.width, 2);
    expect(preview.tiles).toEqual(output.tiles);
  });

  it("builds a stable collage and fills the last row with an odd photo count", () => {
    const album = [photo("first", 2200, 1800), photo("second", 1600, 2400), photo("third", 900, 900)];
    const style = { ...defaultBorderWatermarkSettings, presetId: "collage" as const, framePercent: 4 };
    const frame = createFrameComposition(album[1], album, style);
    expect(frame).toEqual(createFrameComposition(album[0], album, style));
    expect(frame.tiles.map((tile) => tile.photo.path)).toEqual(["first", "second", "third"]);
    expect(frame.tiles[2].width).toEqual(album[0].width);
    expect(frame.tiles[2].y).toBeGreaterThan(frame.tiles[1].y + frame.tiles[1].height);
    expect(coverCrop(album[1], { width: 900, height: 450 })).toEqual({ x: 0, y: 800, width: 1600, height: 800 });
  });
});
