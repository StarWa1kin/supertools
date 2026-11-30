import { computed, ref } from "vue";

import { ApiRequestError } from "../api/client";
import {
  fetchDomesticGoldPrices, fetchLatestGoldPrice,
  type DomesticCategory, type DomesticGoldQuote, type GoldPriceQuote,
} from "../api/goldPrice";

export const goldMarkets = [
  { id: "spot", label: "国际金价" },
  { id: "bank", label: "银行金条" },
  { id: "jewelry", label: "品牌工艺金" },
  { id: "recycling", label: "黄金回收" },
] as const;

const marketNotes: Record<DomesticCategory, string> = {
  bank: "各银行投资金条参考售价，按产品分别列示。",
  jewelry: "内地品牌按克黄金首饰参考价。工费及一口价款式以门店为准。",
  recycling: "按成色列示回收参考价，实际结算以检测结果和商家报价为准。",
};

export function useDomesticGoldPrices() {
  const market = ref<DomesticCategory | "spot">("spot");
  const rows = ref<DomesticGoldQuote[]>([]);
  const loading = ref(false);
  const error = ref("");
  const quotes = computed(() => rows.value.filter(row => row.category === market.value));
  const note = computed(() => market.value === "spot" ? "" : marketNotes[market.value]);

  async function refresh() {
    if (loading.value) return;
    loading.value = true;
    error.value = "";
    try {
      rows.value = await fetchDomesticGoldPrices();
    } catch {
      error.value = "暂时无法刷新国内报价，请稍后再试。";
    } finally {
      loading.value = false;
    }
  }

  function copyQuoteSource(row: DomesticGoldQuote) {
    uni.setClipboardData({ data: row.source_url });
  }
  return { market, quotes, note, loading, error, refresh, copyQuoteSource };
}

export function formatGoldTime(timestamp: string) {
  const utc = Date.parse(timestamp);
  if (!Number.isFinite(utc)) return "—";
  const beijing = new Date(utc + 8 * 60 * 60 * 1000);
  return beijing.toISOString().slice(0, 19).replace("T", " ");
}

export function useGoldPrice() {
  const quote = ref<GoldPriceQuote>();
  const loading = ref(false);
  const error = ref("");

  async function refresh() {
    if (loading.value) return;
    loading.value = true;
    error.value = "";
    try {
      quote.value = await fetchLatestGoldPrice();
    } catch (cause) {
      if (cause instanceof ApiRequestError && cause.code !== "network_error") {
        error.value = cause.message;
      } else {
        error.value = "暂时无法获取金价，请稍后再试";
      }
    } finally {
      loading.value = false;
    }
  }

  function copySource() {
    if (quote.value) uni.setClipboardData({ data: quote.value.source_url });
  }

  return { quote, loading, error, refresh, copySource };
}
