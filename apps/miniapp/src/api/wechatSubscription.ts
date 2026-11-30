export function requestWechatSubscription(templateId: string) {
  return new Promise<Record<string, string>>((resolve, reject) => {
    uni.requestSubscribeMessage({
      tmplIds: [templateId],
      success(result) {
        resolve(result as unknown as Record<string, string>);
      },
      fail: reject,
    });
  });
}
