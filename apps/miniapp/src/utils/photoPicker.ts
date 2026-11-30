import { ensurePrivacyAuthorization } from "./privacy";

type PhotoSource = "album" | "camera";
type SystemPermission = PhotoSource | "media";

interface SelectedPhoto {
  tempFilePath: string;
  size: number;
}

interface MediaPicker {
  chooseMedia?: (options: {
    count: number;
    mediaType: ["image"];
    sizeType: ["original"];
    sourceType: PhotoSource[];
    success: (result: { tempFiles: SelectedPhoto[] }) => void;
    fail: (reason: unknown) => void;
  }) => void;
}

function invokePhotoPicker(count: number, sourceType: PhotoSource[]): Promise<SelectedPhoto[]> {
  return new Promise((resolve, reject) => {
    // #ifdef MP-WEIXIN
    const mediaApi = uni as MediaPicker;
    if (mediaApi.chooseMedia) {
      mediaApi.chooseMedia({
        count, sourceType, mediaType: ["image"], sizeType: ["original"],
        success: (result) => resolve(result.tempFiles),
        fail: reject,
      });
      return;
    }
    // #endif

    uni.chooseImage({
      count, sourceType, sizeType: ["original"],
      success(result) {
        const paths = Array.isArray(result.tempFilePaths) ? result.tempFilePaths : [result.tempFilePaths];
        const files = Array.isArray(result.tempFiles) ? result.tempFiles : [result.tempFiles];
        resolve(paths.map((path, index) => ({ tempFilePath: path, size: Number(files[index]?.size ?? 0) })));
      },
      fail: reject,
    });
  });
}

function describePickerError(reason: unknown) {
  const native = typeof reason === "object" && reason !== null
    ? reason as { errno?: unknown; errMsg?: unknown }
    : undefined;
  return {
    code: Number(native?.errno),
    message: typeof native?.errMsg === "string" ? native.errMsg : String(reason ?? ""),
  };
}

function showPhotoHint(title: string, content: string) {
  uni.showModal({ title, content, showCancel: false, fail: () => undefined });
}

function showPrivacyHint(reason: unknown) {
  const { code, message } = describePickerError(reason);
  if (code === 112 || /not declared|未声明/i.test(message)) {
    showPhotoHint("暂时无法选择照片", "小程序的隐私指引尚未声明选图用途，请联系管理员。");
    return;
  }
  if (code === 103 || code === 104 || /deny|denied|disagree|not authorized|not agree|cancel|拒绝|未同意/i.test(message)) {
    showPhotoHint("需要同意隐私保护指引", "选择照片前，请在微信弹出的隐私保护提示中阅读并同意指引。");
    return;
  }
  showPhotoHint("暂时无法确认隐私授权", "请稍后再试，或更新微信后重试。");
}

// #ifdef MP-WEIXIN
function getHostPermissions() {
  try {
    return uni.getAppAuthorizeSetting?.();
  } catch {
    // Some runtimes cannot report OS permissions. The native picker can still ask.
    return undefined;
  }
}

async function offerSystemSettings(permission: SystemPermission, canUseCamera = false) {
  const access = permission === "album" ? "照片" : permission === "camera" ? "相机" : "照片或相机";
  const manualPath = `请在手机系统设置中找到微信，允许访问${access}后返回重试。`;
  const choice = await uni.showModal({
    title: permission === "album" ? "微信相册权限未开启" : "微信权限受限",
    content: canUseCamera ? `${manualPath}也可改用相机拍照。` : manualPath,
    confirmText: "去设置",
    cancelText: canUseCamera ? "改用相机" : "取消",
  });
  if (choice.cancel) return canUseCamera;
  if (!choice.confirm) return false;

  try {
    if (typeof uni.openAppAuthorizeSetting !== "function") throw new Error("系统设置入口不可用");
    await new Promise<void>((resolve, reject) => {
      uni.openAppAuthorizeSetting({ success: () => resolve(), fail: reject });
    });
  } catch {
    showPhotoHint("请打开手机设置", manualPath);
  }
  return false;
}

async function pickWeChatPhotos(count: number, sources: PhotoSource[]) {
  try {
    await ensurePrivacyAuthorization();
  } catch (reason) {
    showPrivacyHint(reason);
    return [];
  }

  const permissions = getHostPermissions();
  let sourceType = sources;
  if (permissions?.albumAuthorized === "denied") {
    const useCamera = await offerSystemSettings("album", sources.includes("camera") && permissions.cameraAuthorized !== "denied");
    if (!useCamera) return [];
    sourceType = ["camera"];
  }

  try {
    return await invokePhotoPicker(count, sourceType);
  } catch (reason) {
    const { code, message } = describePickerError(reason);
    if (code === 112 || code === 104 || /privacy|not declared|隐私/i.test(message)) {
      showPrivacyHint(reason);
    } else if (/\bcancell?ed\b|\bcancel\b|取消/i.test(message)) {
      return [];
    } else if (code === 103 || /permission|auth|denied|拒绝|权限/i.test(message)) {
      let permission: SystemPermission = "media";
      if (!sourceType.includes("album") || /camera|相机|摄像/i.test(message)) {
        permission = "camera";
      } else if (sourceType.length === 1 || /album|相册/i.test(message) || getHostPermissions()?.albumAuthorized === "denied") {
        permission = "album";
      }
      await offerSystemSettings(permission);
    } else {
      showPhotoHint("无法选择照片", "请重新选择照片，或检查微信的照片访问权限。");
    }
    return [];
  }
}
// #endif

export function pickPhotos(count: number, albumOnly = false): Promise<SelectedPhoto[]> {
  const sources: PhotoSource[] = albumOnly ? ["album"] : ["album", "camera"];
  // #ifdef MP-WEIXIN
  return pickWeChatPhotos(count, sources);
  // #endif

  // #ifndef MP-WEIXIN
  return invokePhotoPicker(count, sources).catch((reason) => {
    if (!/cancel|取消/i.test(describePickerError(reason).message)) {
      showPhotoHint("无法选择照片", "请重新选择照片。");
    }
    return [];
  });
  // #endif
}
