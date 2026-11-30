import { afterEach, describe, expect, it, vi } from "vitest";

import { pickPhotos } from "../src/utils/photoPicker";

const selectedPhoto = { tempFilePath: "wxfile://test.jpg", size: 120 };

interface Callbacks<T = void> {
  success: (value: T) => void;
  fail: (reason: unknown) => void;
}

function mockWeChat({
  needsPrivacy = false,
  albumAuthorized = "authorized",
  cameraAuthorized = "authorized",
  chooseError,
}: {
  needsPrivacy?: boolean;
  albumAuthorized?: string;
  cameraAuthorized?: string;
  chooseError?: { errno?: number; errMsg: string };
} = {}) {
  const platform = {
    getPrivacySetting: vi.fn(({ success }: Callbacks<{ needAuthorization: boolean }>) => success({ needAuthorization: needsPrivacy })),
    requirePrivacyAuthorize: vi.fn(({ success }: Callbacks) => success()),
    getAppAuthorizeSetting: vi.fn(() => ({ albumAuthorized, cameraAuthorized })),
    chooseMedia: vi.fn(({ success, fail }: Callbacks<{ tempFiles: typeof selectedPhoto[] }>) => {
      if (chooseError) fail(chooseError);
      else success({ tempFiles: [selectedPhoto] });
    }),
    showModal: vi.fn(async (_options: { title: string; content: string; cancelText?: string }) => ({ confirm: false, cancel: true })),
    openAppAuthorizeSetting: vi.fn(({ success }: Callbacks) => success()),
    authorize: vi.fn(),
  };
  vi.stubGlobal("uni", platform);
  return platform;
}

afterEach(() => vi.unstubAllGlobals());

describe("WeChat photo picker", () => {
  it("gets privacy consent and checks host permission before opening the picker", async () => {
    const platform = mockWeChat({ needsPrivacy: true, albumAuthorized: "not determined" });
    let acceptPrivacy!: () => void;
    platform.requirePrivacyAuthorize.mockImplementation(({ success }) => { acceptPrivacy = success; });

    const pending = pickPhotos(6);
    expect(platform.getAppAuthorizeSetting).not.toHaveBeenCalled();
    expect(platform.chooseMedia).not.toHaveBeenCalled();
    acceptPrivacy();

    await expect(pending).resolves.toEqual([selectedPhoto]);
    expect(platform.getAppAuthorizeSetting).toHaveBeenCalledOnce();
    expect(platform.chooseMedia).toHaveBeenCalledWith(expect.objectContaining({
      count: 6, mediaType: ["image"], sizeType: ["original"], sourceType: ["album", "camera"],
    }));
    expect(platform.authorize).not.toHaveBeenCalled();
  });

  it("uses the same checks for a logo while allowing only album selection", async () => {
    const platform = mockWeChat();

    await expect(pickPhotos(1, true)).resolves.toEqual([selectedPhoto]);
    expect(platform.requirePrivacyAuthorize).not.toHaveBeenCalled();
    expect(platform.getAppAuthorizeSetting).toHaveBeenCalledOnce();
    expect(platform.chooseMedia).toHaveBeenCalledWith(expect.objectContaining({ count: 1, sourceType: ["album"] }));
  });

  it("tries the official prompt after a failed consent lookup and stops when declined", async () => {
    const platform = mockWeChat();
    platform.getPrivacySetting.mockImplementation(({ fail }) => fail({ errMsg: "getPrivacySetting:fail" }));
    platform.requirePrivacyAuthorize.mockImplementation(({ fail }) => fail({ errno: 104 }));

    await expect(pickPhotos(1, true)).resolves.toEqual([]);
    expect(platform.getAppAuthorizeSetting).not.toHaveBeenCalled();
    expect(platform.chooseMedia).not.toHaveBeenCalled();
    expect(platform.showModal).toHaveBeenCalledWith(expect.objectContaining({ title: "需要同意隐私保护指引" }));
  });

  it("opens the phone's WeChat settings after confirmed album denial", async () => {
    const platform = mockWeChat({ albumAuthorized: "denied" });
    platform.showModal.mockResolvedValue({ confirm: true, cancel: false });

    await expect(pickPhotos(1, true)).resolves.toEqual([]);
    expect(platform.showModal).toHaveBeenCalledWith(expect.objectContaining({
      title: "微信相册权限未开启", cancelText: "取消",
    }));
    expect(platform.openAppAuthorizeSetting).toHaveBeenCalledOnce();
    expect(platform.chooseMedia).not.toHaveBeenCalled();
  });

  it("offers camera as a fallback when the main photo entry can take a picture", async () => {
    const platform = mockWeChat({ albumAuthorized: "denied" });

    await expect(pickPhotos(4)).resolves.toEqual([selectedPhoto]);
    expect(platform.showModal).toHaveBeenCalledWith(expect.objectContaining({ cancelText: "改用相机" }));
    expect(platform.chooseMedia).toHaveBeenCalledWith(expect.objectContaining({ sourceType: ["camera"] }));
    expect(platform.openAppAuthorizeSetting).not.toHaveBeenCalled();
  });

  it("works with older WeChat APIs and normalizes legacy selected file data", async () => {
    const chooseImage = vi.fn(({ success }) => success({ tempFilePaths: ["wxfile://test.jpg"], tempFiles: [{ size: 120 }] }));
    vi.stubGlobal("uni", { chooseImage });

    await expect(pickPhotos(1, true)).resolves.toEqual([selectedPhoto]);
    expect(chooseImage).toHaveBeenCalledWith(expect.objectContaining({ sourceType: ["album"], sizeType: ["original"] }));
  });

  it("tells the user about a missing platform privacy declaration instead of opening settings", async () => {
    const platform = mockWeChat({ chooseError: { errno: 112, errMsg: "chooseMedia:fail" } });

    await expect(pickPhotos(1)).resolves.toEqual([]);
    expect(platform.showModal).toHaveBeenCalledWith(expect.objectContaining({ content: expect.stringContaining("隐私指引尚未声明") }));
    expect(platform.openAppAuthorizeSetting).not.toHaveBeenCalled();
  });

  it("handles native album rejection even when the host cannot report permissions", async () => {
    const platform = mockWeChat({ chooseError: { errMsg: "chooseMedia:fail album permission denied" } });
    platform.getAppAuthorizeSetting.mockImplementation(() => { throw new Error("unsupported"); });
    platform.showModal.mockResolvedValue({ confirm: true, cancel: false });
    platform.openAppAuthorizeSetting.mockImplementation(({ fail }) => fail({ errMsg: "openAppAuthorizeSetting:fail" }));

    await expect(pickPhotos(1, true)).resolves.toEqual([]);
    expect(platform.chooseMedia).toHaveBeenCalledOnce();
    expect(platform.openAppAuthorizeSetting).toHaveBeenCalledOnce();
    expect(platform.showModal).toHaveBeenLastCalledWith(expect.objectContaining({
      title: "请打开手机设置",
      content: expect.stringContaining("允许访问照片"),
    }));
  });

  it("closes quietly when the user cancels the native picker", async () => {
    const platform = mockWeChat({ chooseError: { errMsg: "chooseMedia:fail cancel" } });

    await expect(pickPhotos(1)).resolves.toEqual([]);
    expect(platform.showModal).not.toHaveBeenCalled();
  });
});
