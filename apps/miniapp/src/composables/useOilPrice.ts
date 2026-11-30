import { computed, ref } from "vue";

import {
  fetchOilPrices,
  type FuelQuote,
  type MarketFuelQuote,
  type OilPriceSnapshot,
} from "../api/oilPrice";

const REGION_KEY = "supertools.oil-price.city";

export function fuelName(grade: string) {
  const kind = Number(grade) <= 0 ? "柴油" : "汽油";
  return `${grade} 号${kind}`;
}

export function formatCents(cents: number) {
  return (cents / 100).toFixed(2);
}

export function formatOilTime(chinaTime: string) {
  return chinaTime.slice(0, 16).replace("T", " ");
}

export function formatOilChange(cents: number | null) {
  if (cents === null) return "暂无上期价格";
  if (cents === 0) return "持平";
  return `${cents > 0 ? "+" : "−"}${formatCents(Math.abs(cents))} 元/升`;
}

export function calculateFuelCost(quote: FuelQuote | undefined, liters: string) {
  if (!quote || !/^\d{1,3}(?:\.\d{0,2})?$/.test(liters)) return null;
  const hundredths = Math.round(Number(liters) * 100);
  if (hundredths <= 0) return null;

  const total = Math.round((quote.cents_per_liter * hundredths) / 100);
  const previous = quote.change_cents_per_liter === null
    ? null
    : Math.round(((quote.cents_per_liter - quote.change_cents_per_liter) * hundredths) / 100);
  return { total, difference: previous === null ? null : total - previous };
}

export function copyOilSource(url: string) {
  uni.setClipboardData({ data: url });
}

export function useOilPrice() {
  const snapshot = ref<OilPriceSnapshot | null>(null);
  const selected = ref<string>(uni.getStorageSync(REGION_KEY) || "");
  const selectedGrade = ref("92");
  const liters = ref("40");
  const loading = ref(false);
  const error = ref(false);

  const options = computed(() =>
    (snapshot.value?.regions ?? []).flatMap((region) =>
      region.cities.map((city) => ({
        id: `${region.id}:${city}`,
        label: city,
        region,
      })),
    ),
  );
  const selectionIndex = computed(() =>
    Math.max(0, options.value.findIndex((option) => option.id === selected.value)),
  );
  const selection = computed(() => options.value[selectionIndex.value]);
  const region = computed(() => selection.value?.region);
  const current = computed(() => region.value?.current);
  const quotes = computed<(FuelQuote & { market?: MarketFuelQuote })[]>(() => {
    const official = current.value?.prices ?? [];
    const city = selection.value?.label;
    const market = city ? region.value?.market_98_by_city?.[city] : undefined;
    if (!market || official.some((price) => price.grade === "98")) return official;
    return [
      ...official,
      {
        grade: "98",
        cents_per_liter: market.cents_per_liter,
        change_cents_per_liter: null,
        market,
      },
    ];
  });
  const quote = computed(() =>
    quotes.value.find((price) => price.grade === selectedGrade.value) ?? quotes.value[0],
  );
  const estimate = computed(() => calculateFuelCost(quote.value, liters.value));

  function selectCity(index: number) {
    const option = options.value[index];
    if (!option) return;
    selected.value = option.id;
    uni.setStorageSync(REGION_KEY, option.id);
  }

  async function refresh() {
    if (loading.value) return;
    loading.value = true;
    error.value = false;
    try {
      snapshot.value = await fetchOilPrices();
    } catch {
      error.value = true;
    } finally {
      loading.value = false;
    }
  }

  return {
    snapshot,
    options,
    selectionIndex,
    selection,
    selectCity,
    region,
    current,
    quotes,
    quote,
    selectedGrade,
    liters,
    estimate,
    loading,
    error,
    refresh,
  };
}
