import { computed, ref } from "vue";

import { getEnabledApps, type ToolApp } from "../config/apps";

const STORAGE_KEY = "supertools.more-apps";

interface MoreAppPreferences {
  order: string[];
  hiddenIds: string[];
}

export interface AppLayoutEntry extends ToolApp {
  visible: boolean;
}

function defaultPreferences(): MoreAppPreferences {
  return { order: [], hiddenIds: [] };
}

function readPreferences(enabledIds: ReadonlySet<string>): MoreAppPreferences {
  try {
    const stored: unknown = uni.getStorageSync(STORAGE_KEY);
    if (!stored || typeof stored !== "object") return defaultPreferences();

    const { order, hiddenIds } = stored as Partial<MoreAppPreferences>;
    const knownIds = (ids: unknown) =>
      Array.isArray(ids)
        ? [
            ...new Set(
              ids.filter(
                (id): id is string => typeof id === "string" && enabledIds.has(id),
              ),
            ),
          ]
        : [];

    return { order: knownIds(order), hiddenIds: knownIds(hiddenIds) };
  } catch {
    return defaultPreferences();
  }
}

export function useMoreApps() {
  const enabledApps = getEnabledApps();
  const enabledIds = new Set(enabledApps.map((app) => app.id));
  const preferences = ref(readPreferences(enabledIds));

  const orderedApps = computed(() => {
    const order = preferences.value.order;
    const positions = new Map(order.map((id, index) => [id, index]));
    return [...enabledApps].sort(
      (left, right) =>
        (positions.get(left.id) ?? order.length) -
        (positions.get(right.id) ?? order.length),
    );
  });
  const hiddenIds = computed(() => new Set(preferences.value.hiddenIds));
  const visibleApps = computed(() =>
    orderedApps.value.filter((app) => !hiddenIds.value.has(app.id)),
  );
  const layoutApps = computed<AppLayoutEntry[]>(() =>
    orderedApps.value.map((app) => ({
      ...app,
      visible: !hiddenIds.value.has(app.id),
    })),
  );
  const hasCustomLayout = computed(
    () => preferences.value.order.length > 0 || hiddenIds.value.size > 0,
  );

  function savePreferences(next: MoreAppPreferences) {
    try {
      uni.setStorageSync(STORAGE_KEY, next);
    } catch {
      return false;
    }
    preferences.value = next;
    return true;
  }

  function toggleAppVisibility(appId: string) {
    if (!enabledIds.has(appId)) return true;
    const nextHiddenIds = new Set(hiddenIds.value);
    if (!nextHiddenIds.delete(appId)) nextHiddenIds.add(appId);
    return savePreferences({ ...preferences.value, hiddenIds: [...nextHiddenIds] });
  }

  function moveApp(appId: string, targetIndex: number) {
    const order = orderedApps.value.map((app) => app.id);
    const currentIndex = order.indexOf(appId);
    if (
      currentIndex < 0 ||
      currentIndex === targetIndex ||
      !Number.isInteger(targetIndex) ||
      targetIndex < 0 ||
      targetIndex >= order.length
    ) return true;

    order.splice(currentIndex, 1);
    order.splice(targetIndex, 0, appId);
    return savePreferences({ ...preferences.value, order });
  }

  function resetLayout() {
    return savePreferences(defaultPreferences());
  }

  return {
    visibleApps,
    layoutApps,
    hasCustomLayout,
    toggleAppVisibility,
    moveApp,
    resetLayout,
  };
}
