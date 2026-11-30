interface PrivacyApi {
  getPrivacySetting?: (options: {
    success: (result: { needAuthorization: boolean }) => void;
    fail: () => void;
  }) => void;
  requirePrivacyAuthorize?: (options: {
    success: () => void;
    fail: (reason: unknown) => void;
  }) => void;
}

export function ensurePrivacyAuthorization() {
  const privacyApi = uni as unknown as PrivacyApi;
  return new Promise<void>((resolve, reject) => {
    function requestAuthorization() {
      if (privacyApi.requirePrivacyAuthorize) {
        privacyApi.requirePrivacyAuthorize({ success: resolve, fail: reject });
      } else {
        // The sensitive API can trigger WeChat's official prompt on its own.
        resolve();
      }
    }

    if (!privacyApi.getPrivacySetting) {
      requestAuthorization();
      return;
    }

    privacyApi.getPrivacySetting({
      success(setting) {
        if (setting.needAuthorization) requestAuthorization();
        else resolve();
      },
      fail: requestAuthorization,
    });
  });
}
