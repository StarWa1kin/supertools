import { request } from "./client";

export interface FuelQuote {
  grade: string;
  cents_per_liter: number;
  change_cents_per_liter: number | null;
}

export interface MarketFuelQuote {
  cents_per_liter: number;
  source_name: string;
  source_url: string;
  scope: string;
  fetched_at: string;
}

export interface OilPricePeriod {
  announced_on: string;
  effective_at: string;
  source_url: string;
  prices: FuelQuote[];
}

export interface OilRegion {
  id: string;
  province: string;
  cities: string[];
  price_zone: string | null;
  source_name: string;
  current: OilPricePeriod | null;
  pending: OilPricePeriod | null;
  checked_at: string | null;
  stale: boolean;
  market_98_by_city?: Record<string, MarketFuelQuote>;
}

export interface OilAdjustment {
  announced_on: string;
  effective_at: string;
  source_url: string;
  outcome: "up" | "down" | "unchanged";
  gasoline_yuan_per_ton: number;
  diesel_yuan_per_ton: number;
}

export interface OilPriceSnapshot {
  regions: OilRegion[];
  history: OilAdjustment[];
  next_window: string | null;
  national_stale: boolean;
}

export function fetchOilPrices() {
  return request<OilPriceSnapshot>({ url: "/api/v1/oil-price/snapshot", method: "GET" });
}
