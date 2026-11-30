import { afterEach, describe, expect, it, vi } from "vitest";

import { ApiRequestError } from "../src/api/client";
import { fetchDomesticGoldPrices, fetchLatestGoldPrice } from "../src/api/goldPrice";
import { formatGoldTime, useDomesticGoldPrices, useGoldPrice } from "../src/composables/useGoldPrice";

vi.mock("../src/api/goldPrice", () => ({ fetchLatestGoldPrice: vi.fn(), fetchDomesticGoldPrices: vi.fn() }));
const fetchQuote = vi.mocked(fetchLatestGoldPrice);

afterEach(() => fetchQuote.mockReset());

describe("gold price", () => {
  it("shows only the selected market, keeping similarly named brands separate", async () => {
    const base = { price_per_gram: "999", quote_date: "2026-11-30", fetched_at: "", source_url: "", stale: true };
    vi.mocked(fetchDomesticGoldPrices).mockResolvedValueOnce([
      { ...base, category: "jewelry", name: "周大福" }, { ...base, category: "jewelry", name: "周六福" },
      { ...base, category: "bank", name: "工商银行如意金条" },
    ]);
    const state = useDomesticGoldPrices();
    await state.refresh();
    state.market.value = "jewelry";
    expect(state.quotes.value.map(row => row.name)).toEqual(["周大福", "周六福"]);
    state.market.value = "bank";
    expect(state.quotes.value.map(row => row.name)).toEqual(["工商银行如意金条"]);
    state.market.value = "recycling";
    expect(state.quotes.value).toEqual([]);
  });
  it("converts the quote timestamp to Beijing time and handles invalid data", () => {
    expect(formatGoldTime("2026-11-30T16:43:30Z")).toBe("2026-12-01 00:43:30");
    expect(formatGoldTime("invalid")).toBe("—");
  });

  it("keeps the last quote when a refresh fails", async () => {
    const quote = {
      symbol: "XAU",
      currency: "CNY",
      price_per_gram: "800.00",
      price_per_troy_ounce: "24882.78",
      quoted_at: "2026-11-30T16:43:30Z",
      fetched_at: "2026-11-30T16:44:00Z",
      source: "Gold API",
      source_url: "https://gold-api.com/assets/gold",
      stale: false,
    } as const;
    fetchQuote.mockResolvedValueOnce(quote).mockRejectedValueOnce(new ApiRequestError("采集失败"));
    const state = useGoldPrice();

    await Promise.all([state.refresh(), state.refresh()]);
    expect(fetchQuote).toHaveBeenCalledTimes(1);
    expect(state.quote.value).toEqual(quote);

    await state.refresh();
    expect(state.quote.value).toEqual(quote);
    expect(state.error.value).toBe("采集失败");
    expect(state.loading.value).toBe(false);
  });
});
