import { describe, expect, it } from "vitest";

import {
  calculateFuelCost,
  formatOilChange,
  formatOilTime,
  fuelName,
} from "../src/composables/useOilPrice";

const quote = { grade: "92", cents_per_liter: 802, change_cents_per_liter: -35 };

describe("today's fuel prices", () => {
  it("estimates cost and savings with decimal volume", () => {
    expect(calculateFuelCost(quote, "50")).toEqual({ total: 40100, difference: -1750 });
    expect(calculateFuelCost(quote, "12.50")).toEqual({ total: 10025, difference: -438 });
  });

  it("accepts the minimum estimate and handles missing previous data", () => {
    expect(calculateFuelCost({ ...quote, change_cents_per_liter: null }, "0.01")).toEqual({
      total: 8,
      difference: null,
    });
    expect(calculateFuelCost(undefined, "40")).toBeNull();
  });

  it.each(["", "0", "-1", "2.001", "1000", "1e2", "Infinity"])(
    "rejects invalid volume %s",
    (volume) => expect(calculateFuelCost(quote, volume)).toBeNull(),
  );

  it("shows signed comparisons and keeps China time on every client", () => {
    expect(formatOilChange(-35)).toBe("−0.35 元/升");
    expect(formatOilChange(12)).toBe("+0.12 元/升");
    expect(formatOilChange(0)).toBe("持平");
    expect(formatOilChange(null)).toBe("暂无上期价格");
    expect(fuelName("-10")).toBe("-10 号柴油");
    expect(formatOilTime("2026-11-27T00:00:00+08:00")).toBe("2026-11-27 00:00");
  });
});
