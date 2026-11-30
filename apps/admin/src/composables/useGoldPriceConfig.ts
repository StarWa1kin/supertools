import { computed, ref } from "vue";

import { ApiError, getGoldPriceConfig, saveGoldPriceConfig } from "../api";

export const MIN_FETCH_INTERVAL = 30;
export const MAX_FETCH_INTERVAL = 86400;

export function useGoldPriceConfig(getToken: () => string, expireSession: () => void) {
  const interval = ref<number>();
  const savedInterval = ref<number>();
  const loading = ref(false);
  const saving = ref(false);
  const error = ref("");
  const canSave = computed(() => {
    const value = interval.value;
    return savedInterval.value !== undefined && value !== undefined && value !== savedInterval.value
      && Number.isInteger(value) && value >= MIN_FETCH_INTERVAL && value <= MAX_FETCH_INTERVAL;
  });

  function reportError(cause: unknown) {
    if (cause instanceof ApiError && cause.status === 401) expireSession();
    error.value = cause instanceof ApiError ? cause.message : "网络连接失败，请稍后再试";
  }

  async function load() {
    loading.value = true;
    error.value = "";
    try {
      const config = await getGoldPriceConfig(getToken());
      interval.value = savedInterval.value = config.fetch_interval_seconds;
    } catch (cause) {
      reportError(cause);
    } finally {
      loading.value = false;
    }
  }

  async function save() {
    if (!canSave.value || interval.value === undefined || saving.value) return false;
    saving.value = true;
    error.value = "";
    try {
      const config = await saveGoldPriceConfig(getToken(), { fetch_interval_seconds: interval.value });
      interval.value = savedInterval.value = config.fetch_interval_seconds;
      return true;
    } catch (cause) {
      reportError(cause);
      return false;
    } finally {
      saving.value = false;
    }
  }

  return { interval, savedInterval, loading, saving, error, canSave, load, save };
}
