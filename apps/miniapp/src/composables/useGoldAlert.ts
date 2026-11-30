import { computed, ref } from "vue";
import { getGoldAlertConfig, subscribeGoldAlert, type AlertDirection, type GoldMarket } from "../api/goldPrice";
import { requestWechatSubscription } from "../api/wechatSubscription";

export function validTarget(value: string) {
  return /^\d+(\.\d{1,2})?$/.test(value) && Number(value) > 0 && Number(value) <= 100000;
}

export function useGoldAlert() {
  const target = ref("");
  const direction = ref<AlertDirection>("below");
  const template = ref("");
  const message = ref("");
  const busy = ref(false);
  const available = computed(() => Boolean(template.value) && !busy.value);

  async function prepare() {
    message.value = "";
    // #ifdef MP-WEIXIN
    busy.value = true;
    try {
      template.value = (await getGoldAlertConfig()).template_id || "";
      if (!template.value) message.value = "金价提醒尚未配置微信订阅模板或小程序凭据。";
    } catch {
      template.value = "";
      message.value = "提醒配置读取失败，请重新打开提醒设置。";
    } finally {
      busy.value = false;
    }
    // #endif
    // #ifndef MP-WEIXIN
    message.value = "请在微信小程序内授权订阅。";
    // #endif
  }

  async function subscribe(category: GoldMarket, name: string) {
    if (!available.value || !name) return;
    const price = target.value.trim();
    if (!validTarget(price)) {
      message.value = "请输入大于 0、最高 100000 元的目标价，最多两位小数。";
      return;
    }
    // #ifdef MP-WEIXIN
    busy.value = true;
    message.value = "";
    const templateId = template.value;
    const condition = direction.value;
    try {
      const permission = await requestWechatSubscription(templateId);
      if (permission[templateId] !== "accept") {
        message.value = "未获订阅授权。可再次授权，或在右上角「设置 → 订阅消息」中开启。";
        return;
      }
      const login = await uni.login({ provider: "weixin" });
      if (!login.code) throw new Error("微信登录失败，请重试。");
      const result = await subscribeGoldAlert({
        code: login.code, template_id: templateId, category, name, direction: condition, target: price,
      });
      if (!result.subscribed) throw new Error("订阅未成功，请重试。");
      message.value = `已订阅：${name}${condition === "above" ? "达到或高于" : "达到或低于"} ${price} 元/克时提醒一次。`;
    } catch (cause) {
      message.value = cause instanceof Error ? cause.message : "订阅未完成，请稍后再试。";
    } finally {
      busy.value = false;
    }
    // #endif
  }

  return { target, direction, message, busy, available, prepare, subscribe };
}
