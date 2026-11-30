import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { APP_LAYOUT_ROW_HEIGHT, useAppLayoutDrag } from "../src/composables/useAppLayoutDrag";
import { useMoreApps } from "../src/composables/useMoreApps";
import { getEnabledApps } from "../src/config/apps";

const defaultOrder = getEnabledApps().map((app) => app.id);
const [first, second, third, ...rest] = defaultOrder;
type MoreApps = ReturnType<typeof useMoreApps>;

function visibleIds(layout: MoreApps) {
  return layout.visibleApps.value.map((app) => app.id);
}

describe("more page app preferences", () => {
  let stored: unknown;
  const setStorageSync = vi.fn((_key: string, value: unknown) => {
    stored = value;
  });

  beforeEach(() => {
    stored = undefined;
    vi.stubGlobal("uni", { getStorageSync: () => stored, setStorageSync });
  });

  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it("persists visibility and ordering while keeping hidden apps recoverable", () => {
    const layout = useMoreApps();
    const last = defaultOrder[defaultOrder.length - 1];
    layout.toggleAppVisibility(second);
    layout.moveApp(last, 0);
    const middle = defaultOrder.slice(2, -1);
    expect(visibleIds(layout)).toEqual([last, first, ...middle]);

    const reopened = useMoreApps();
    expect(visibleIds(reopened)).toEqual([last, first, ...middle]);
    expect(reopened.layoutApps.value[2]).toMatchObject({ id: second, visible: false });
    reopened.toggleAppVisibility(second);
    expect(visibleIds(reopened)).toEqual([last, first, second, ...middle]);
  });

  it("supports hiding every app and restoring defaults", () => {
    const layout = useMoreApps();
    layout.moveApp(first, 1);
    for (const id of defaultOrder) layout.toggleAppVisibility(id);
    expect(visibleIds(useMoreApps())).toEqual([]);
    expect(layout.hasCustomLayout.value).toBe(true);

    layout.resetLayout();
    expect(layout.hasCustomLayout.value).toBe(false);
    expect(visibleIds(useMoreApps())).toEqual(defaultOrder);
  });

  it("ignores stale ids and duplicates and includes enabled apps missing from storage", () => {
    stored = { order: [second, "removed", second, null], hiddenIds: [first, "removed"] };
    const layout = useMoreApps();
    expect(visibleIds(layout)).toEqual([second, third, ...rest]);
    expect(layout.layoutApps.value[1]).toMatchObject({ id: first, visible: false });

    stored = { order: "invalid", hiddenIds: null };
    expect(visibleIds(useMoreApps())).toEqual(defaultOrder);
  });

  it("keeps the saved layout when a write fails or a move has an invalid target", () => {
    const layout = useMoreApps();
    layout.moveApp("missing", 1);
    layout.moveApp(first, -1);
    layout.moveApp(first, 0.5);
    layout.moveApp(first, defaultOrder.length);
    layout.moveApp(first, 0);
    expect(stored).toBeUndefined();

    setStorageSync.mockImplementationOnce(() => {
      throw new Error("Storage unavailable");
    });
    expect(layout.moveApp(first, 1)).toBe(false);
    expect(visibleIds(layout)).toEqual(defaultOrder);
  });

  it("applies the new position of a hidden app when it becomes visible again", () => {
    const layout = useMoreApps();
    layout.toggleAppVisibility(second);

    layout.moveApp(second, 0);

    expect(visibleIds(layout)).toEqual([first, third, ...rest]);
    layout.toggleAppVisibility(second);
    expect(visibleIds(layout)).toEqual([second, first, third, ...rest]);
  });
});

describe("tool settings drawer sorting", () => {
  it("shifts only the rows passed during the drag and clamps the destination", () => {
    const drag = useAppLayoutDrag(() => 5);
    const height = APP_LAYOUT_ROW_HEIGHT;
    drag.startDrag(1, first, 1, 100);
    drag.updateDrag(1, 100 + height * 2);
    expect([0, 1, 2, 3, 4].map(drag.rowOffset)).toEqual([0, height * 2, -height, -height, 0]);
    expect(drag.endDrag(1, 100 + height * 10)).toEqual({ appId: first, to: 4 });
    expect(drag.rowOffset(1)).toBe(0);
  });

  it("keeps the active pointer and ignores drops after cancellation", () => {
    const drag = useAppLayoutDrag(() => 3);
    drag.startDrag(1, first, 2, 100);
    expect(drag.startDrag(2, second, 1, 100)).toBe(false);
    drag.updateDrag(2, 0);
    expect(drag.rowOffset(2)).toBe(0);
    drag.updateDrag(1, 46);
    expect(drag.rowOffset(1)).toBe(APP_LAYOUT_ROW_HEIGHT);
    drag.cancelDrag(1);
    expect(drag.endDrag(1, 0)).toBeUndefined();
  });
});
