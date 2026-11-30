import { ref } from "vue";

export const APP_LAYOUT_ROW_HEIGHT = 54;

interface DragState {
  identifier: number;
  appId: string;
  from: number;
  to: number;
  originY: number;
  offset: number;
}

export function useAppLayoutDrag(appCount: () => number) {
  const drag = ref<DragState | null>(null);

  function startDrag(identifier: number, appId: string, index: number, y: number) {
    if (drag.value || appCount() < 2) return false;
    drag.value = { identifier, appId, from: index, to: index, originY: y, offset: 0 };
    return true;
  }

  function updateDrag(identifier: number, y: number) {
    const state = drag.value;
    if (!state || state.identifier !== identifier) return;

    const height = APP_LAYOUT_ROW_HEIGHT;
    const firstOffset = -state.from * height;
    const lastOffset = (appCount() - 1 - state.from) * height;
    state.offset = Math.max(firstOffset, Math.min(lastOffset, y - state.originY));
    state.to = Math.round(state.from + state.offset / height);
  }

  function endDrag(identifier: number, y: number) {
    if (drag.value?.identifier !== identifier) return;
    updateDrag(identifier, y);
    const { appId, from, to } = drag.value;
    drag.value = null;
    if (from !== to) return { appId, to };
  }

  function cancelDrag(identifier: number) {
    if (drag.value?.identifier === identifier) drag.value = null;
  }

  function rowOffset(index: number) {
    const state = drag.value;
    if (!state) return 0;
    if (index === state.from) return state.offset;
    if (index > state.from && index <= state.to) return -APP_LAYOUT_ROW_HEIGHT;
    if (index < state.from && index >= state.to) return APP_LAYOUT_ROW_HEIGHT;
    return 0;
  }

  return { drag, startDrag, updateDrag, endDrag, cancelDrag, rowOffset };
}
