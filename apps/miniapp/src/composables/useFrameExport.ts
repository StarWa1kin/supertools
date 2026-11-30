import { ref, type ComponentPublicInstance } from "vue";

import { createFrameZip } from "../utils/frameZip";
import { describeFrameError } from "./useFramePhotos";
import { drawFrame, frameCanvasToFile, getFrameCanvas, type FrameCanvas, type FrameFileType } from "./frameCanvas";
import { createFrameComposition, type FramePhoto } from "./frameComposition";
import { sanitizeBorderWatermarkSettings, type BorderWatermarkSettings } from "./borderWatermark";

function downloadBlob(data: Blob, name: string) {
  const href = URL.createObjectURL(data);
  const link = document.createElement("a");
  link.href = href;
  link.download = name;
  document.body.appendChild(link);
  link.click();
  link.remove();
  setTimeout(() => URL.revokeObjectURL(href), 30_000);
}

function encodeFrame(canvas: FrameCanvas, type: FrameFileType) {
  return new Promise<Blob>((resolve, reject) => {
    (canvas as HTMLCanvasElement).toBlob((blob) => blob ? resolve(blob) : reject(new Error("图片编码失败")),
      type === "jpg" ? "image/jpeg" : "image/png", 0.96);
  });
}

function saveToAlbum(filePath: string) {
  return new Promise<void>((resolve, reject) => {
    uni.saveImageToPhotosAlbum({ filePath, success: () => resolve(), fail: reject });
  });
}

export function useFrameExport(canvasId: string, component: ComponentPublicInstance | undefined) {
  const exporting = ref(false);

  async function exportFrames(
    targets: readonly FramePhoto[], album: readonly FramePhoto[], settings: BorderWatermarkSettings,
    fileType: FrameFileType, maxEdge: number,
  ) {
    if (exporting.value || !targets.length) return false;
    exporting.value = true;
    const style = sanitizeBorderWatermarkSettings(settings);
    let saved = 0;
    let canvas: FrameCanvas | undefined;
    try {
      uni.showLoading({ title: "正在生成照片", mask: true });
      // #ifdef H5
      canvas = document.createElement("canvas");
      const files: { name: string; data: Blob }[] = [];
      const stem = `supertools-frame-${Date.now()}`;
      // #endif
      // #ifndef H5
      canvas = await getFrameCanvas(canvasId, component);
      // #endif
      for (const [index, photo] of targets.entries()) {
        uni.showLoading({ title: `正在生成 ${index + 1}/${targets.length}`, mask: true });
        await drawFrame(canvas, createFrameComposition(photo, album, style, maxEdge));
        // #ifdef H5
        files.push({ name: `${stem}-${index + 1}.${fileType}`, data: await encodeFrame(canvas, fileType) });
        // #endif
        // #ifndef H5
        await saveToAlbum(await frameCanvasToFile(canvas, fileType));
        saved += 1;
        // #endif
      }
      // #ifdef H5
      if (files.length === 1) downloadBlob(files[0].data, files[0].name);
      else downloadBlob(await createFrameZip(files), `${stem}.zip`);
      saved = files.length;
      // #endif
      uni.hideLoading();
      // #ifdef H5
      uni.showToast({ title: `已生成 ${saved} 张`, icon: "success" });
      // #endif
      // #ifndef H5
      uni.showToast({ title: `已保存 ${saved} 张`, icon: "success" });
      // #endif
      return true;
    } catch (reason) {
      const details = /auth|authorize|permission/i.test(describeFrameError(reason))
        ? "请在小程序设置中允许保存到相册，再重试。"
        : "请尝试 2048 像素导出，或检查选入的照片能否正常打开。";
      uni.hideLoading();
      uni.showModal({ title: "导出未完成", content: saved ? `已保存 ${saved} 张。${details}` : details, showCancel: false });
      return false;
    } finally {
      if (canvas) canvas.width = canvas.height = 1;
      exporting.value = false;
    }
  }

  return { exporting, exportFrames };
}
