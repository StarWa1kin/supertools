import { afterEach, describe, expect, it, vi } from "vitest";
import { getGoldAlertConfig, subscribeGoldAlert } from "../src/api/goldPrice";
import { requestWechatSubscription } from "../src/api/wechatSubscription";
import { useGoldAlert, validTarget } from "../src/composables/useGoldAlert";

vi.mock("../src/api/goldPrice", () => ({ getGoldAlertConfig: vi.fn(), subscribeGoldAlert: vi.fn() }));
vi.mock("../src/api/wechatSubscription", () => ({ requestWechatSubscription: vi.fn() }));
afterEach(() => { vi.resetAllMocks(); vi.unstubAllGlobals(); });

describe("gold alert target in yuan per gram", () => {
  it("accepts positive amounts at cent precision", () => {
    for (const text of ["0.01", "800", "800.50", "100000"]) expect(validTarget(text)).toBe(true);
  });
  it("rejects missing, negative and out-of-range prices", () => {
    for (const text of ["", "0", "-1", "1e3", "5.123", "100000.01"]) expect(validTarget(text)).toBe(false);
  });
  it("only registers the selected item after explicit WeChat acceptance", async () => {
    vi.mocked(getGoldAlertConfig).mockResolvedValue({ template_id: "gold" });
    vi.mocked(requestWechatSubscription)
      .mockResolvedValueOnce({ gold: "reject" }).mockResolvedValueOnce({ gold: "accept" });
    vi.mocked(subscribeGoldAlert).mockResolvedValue({ subscribed: true });
    const login = vi.fn().mockResolvedValue({ code: "login-code" });
    vi.stubGlobal("uni", { login });
    const state = useGoldAlert();
    await state.prepare();
    state.target.value = "998.01";
    await state.subscribe("jewelry", "周六福");
    expect(login).not.toHaveBeenCalled();
    expect(subscribeGoldAlert).not.toHaveBeenCalled();
    await state.subscribe("jewelry", "周六福");
    expect(subscribeGoldAlert).toHaveBeenCalledWith({
      category: "jewelry", name: "周六福", target: "998.01", direction: "below",
      code: "login-code", template_id: "gold",
    });
  });
});
