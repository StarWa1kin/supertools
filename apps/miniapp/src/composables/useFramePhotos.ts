import { computed, ref } from "vue";

import { ensurePrivacyAuthorization } from "../utils/privacy";
import { MAX_FRAME_PHOTOS, resolvePhotoFields, type PhotoField, type PhotoFields } from "./borderWatermark";
import type { FramePhoto } from "./frameComposition";
import { readPhotoMetadata, type PhotoMetadata } from "./photoMetadata";

interface SelectedFile {
  tempFilePath: string;
  size: number;
}

interface MediaPicker {
  chooseMedia?: (options: {
    count: number;
    mediaType: ["image"];
    sizeType: ["original"];
    sourceType: Array<"album" | "camera">;
    success: (result: { tempFiles: SelectedFile[] }) => void;
    fail: (reason: unknown) => void;
  }) => void;
}

interface EditorPhoto {
  id: number;
  path: string;
  width: number;
  height: number;
  metadata: PhotoMetadata | null;
  metadataStatus: "reading" | "found" | "empty" | "error";
  edits: Partial<PhotoFields>;
}

export function pickFrameImages(count: number, albumOnly = false): Promise<SelectedFile[]> {
  const sourceType: Array<"album" | "camera"> = albumOnly ? ["album"] : ["album", "camera"];
  return new Promise((resolve, reject) => {
    // #ifdef MP-WEIXIN
    const mediaApi = uni as MediaPicker;
    if (mediaApi.chooseMedia) {
      mediaApi.chooseMedia({ count, sourceType, mediaType: ["image"], sizeType: ["original"],
        success: (result) => resolve(result.tempFiles), fail: reject });
      return;
    }
    // #endif

    uni.chooseImage({ count, sourceType, sizeType: ["original"],
      success(result) {
        const paths = Array.isArray(result.tempFilePaths) ? result.tempFilePaths : [result.tempFilePaths];
        const files = Array.isArray(result.tempFiles) ? result.tempFiles : [result.tempFiles];
        resolve(paths.map((path, index) => ({ tempFilePath: path, size: Number(files[index]?.size ?? 0) })));
      }, fail: reject,
    });
  });
}

export function describeFrameError(reason: unknown) {
  if (reason && typeof reason === "object" && "errMsg" in reason) return String(reason.errMsg);
  return reason instanceof Error ? reason.message : String(reason ?? "");
}

export function useFramePhotos() {
  const photos = ref<EditorPhoto[]>([]);
  const selectedId = ref<number>();
  const picking = ref(false);
  const ready = ref(true);
  const current = computed(() => photos.value.find((photo) => photo.id === selectedId.value));
  const fields = computed(() => resolvePhotoFields(current.value?.metadata ?? null, current.value?.edits ?? {}));
  let nextId = 0;

  function toFramePhoto(photo: EditorPhoto): FramePhoto {
    return { path: photo.path, width: photo.width, height: photo.height, make: photo.metadata?.make ?? "", fields: resolvePhotoFields(photo.metadata, photo.edits) };
  }

  async function choosePhotos() {
    if (picking.value || !ready.value || photos.value.length >= MAX_FRAME_PHOTOS) return;
    picking.value = true;
    try {
      // #ifdef MP-WEIXIN
      await ensurePrivacyAuthorization();
      // #endif
      const capacity = MAX_FRAME_PHOTOS - photos.value.length;
      const files = await pickFrameImages(capacity);
      if (!files.length) return;

      ready.value = false;
      let firstAdded = true;
      let skipped = 0;
      for (const file of files.slice(0, capacity)) {
        const path = file.tempFilePath;
        let info: UniApp.GetImageInfoSuccessData;
        try {
          info = await new Promise((resolve, reject) => uni.getImageInfo({ src: path, success: resolve, fail: reject }));
          if (!(info.width > 0 && info.height > 0)) throw new Error("照片尺寸无效");
        } catch {
          skipped += 1;
          continue;
        }

        const id = ++nextId;
        photos.value.push({ id, path, width: info.width, height: info.height, metadata: null, metadataStatus: "reading", edits: {} });
        if (firstAdded) {
          selectedId.value = id;
          firstAdded = false;
        }
        try {
          const metadata = await readPhotoMetadata(path);
          const photo = photos.value.find((item) => item.id === id);
          if (photo) {
            photo.metadata = metadata;
            photo.metadataStatus = metadata ? "found" : "empty";
          }
        } catch {
          const photo = photos.value.find((item) => item.id === id);
          if (photo) photo.metadataStatus = "error";
        }
      }
      if (skipped) uni.showToast({ title: `${skipped} 张照片无法读取`, icon: "none" });
    } catch (reason) {
      const message = describeFrameError(reason);
      if (!/cancel/i.test(message)) uni.showModal({ title: "无法选择照片", content: /privacy|auth|declare/i.test(message)
        ? "请同意微信的隐私保护提示，并在设置中检查相册权限。" : "请检查相册权限，或重新选择照片。", showCancel: false });
    } finally {
      ready.value = true;
      picking.value = false;
    }
  }

  function removePhoto(id: number) {
    const index = photos.value.findIndex((photo) => photo.id === id);
    if (index === -1) return;
    photos.value.splice(index, 1);
    if (selectedId.value === id) selectedId.value = photos.value[Math.min(index, photos.value.length - 1)]?.id;
  }

  function updatePhotoField(field: PhotoField, value: string) {
    if (current.value) current.value.edits[field] = value;
  }

  function resetPhotoFields() {
    if (current.value) current.value.edits = {};
  }

  return { photos, selectedId, current, fields, picking, ready, choosePhotos, toFramePhoto, removePhoto, updatePhotoField, resetPhotoFields };
}
