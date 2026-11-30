import { request } from "./client";

export interface GoldPriceQuote {
  symbol: "XAU";
  currency: "CNY";
  price_per_gram: string;
  price_per_troy_ounce: string;
  quoted_at: string;
  fetched_at: string;
  source: string;
  source_url: string;
  stale: boolean;
}

export function fetchLatestGoldPrice() {
  return request<GoldPriceQuote>({ url: "/api/v1/gold-price/latest" });
}

export type DomesticCategory = "bank" | "jewelry" | "recycling";

export interface DomesticGoldQuote {
  category: DomesticCategory;
  name: string;
  price_per_gram: string;
  quote_date: string;
  fetched_at: string;
  source_url: string;
  stale: boolean;
}

export function fetchDomesticGoldPrices() {
  return request<DomesticGoldQuote[]>({ url: "/api/v1/gold-price/domestic" });
}

export type GoldMarket = DomesticCategory | "spot";
export type AlertDirection = "above" | "below";

export function getGoldAlertConfig() {
  return request<{ template_id: string | null }>({ url: "/api/v1/gold-price/reminder/config" });
}

export function subscribeGoldAlert(data: {
  code: string; template_id: string; category: GoldMarket; name: string;
  direction: AlertDirection; target: string;
}) {
  return request<{ subscribed: boolean }>({ url: "/api/v1/gold-price/subscriptions", method: "POST", data });
}
