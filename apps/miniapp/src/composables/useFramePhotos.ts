import { computed, ref } from "vue";

import { pickPhotos } from "../utils/photoPicker";
import { MAX_FRAME_PHOTOS, resolvePhotoFields, type PhotoField, type PhotoFields } from "./borderWatermark";
import type { FramePhoto } from "./frameComposition";
import { readPhotoMetadata, type PhotoMetadata } from "./photoMetadata";

interface EditorPhoto {
  id: number;
  path: string;
  width: number;
  height: number;
  metadata: PhotoMetadata | null;
  metadataStatus: "reading" | "found" | "empty" | "error";
  edits: Partial<PhotoFields>;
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
      const capacity = MAX_FRAME_PHOTOS - photos.value.length;
      const files = await pickPhotos(capacity);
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
    } catch {
      uni.showToast({ title: "暂时无法导入照片，请重试", icon: "none" });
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
