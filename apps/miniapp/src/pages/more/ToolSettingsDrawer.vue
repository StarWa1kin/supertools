<script setup lang="ts">
import { nextTick, onMounted, onUnmounted } from "vue";

import {
  APP_LAYOUT_ROW_HEIGHT,
  useAppLayoutDrag,
} from "../../composables/useAppLayoutDrag";
import type { AppLayoutEntry } from "../../composables/useMoreApps";

const props = defineProps<{
  apps: AppLayoutEntry[];
  canReset: boolean;
}>();
const emit = defineEmits<{
  (event: "close"): void;
  (event: "visibility", appId: string): void;
  (event: "move", appId: string, target: number): void;
  (event: "reset"): void;
}>();

const { drag, startDrag, updateDrag, endDrag, cancelDrag, rowOffset } =
  useAppLayoutDrag(() => props.apps.length);

function drop(identifier: number, y: number) {
  const result = endDrag(identifier, y);
  if (result) emit("move", result.appId, result.to);
}

// #ifdef H5
function grabPointer(event: PointerEvent, appId: string, index: number) {
  if (event.button !== 0) return;
  const handle = event.currentTarget as HTMLElement;
  if (startDrag(event.pointerId, appId, index, event.clientY)) {
    handle.setPointerCapture(event.pointerId);
  }
}

function moveWithKey(event: KeyboardEvent, index: number, direction: -1 | 1) {
  const target = index + direction;
  if (drag.value || target < 0 || target >= props.apps.length) return;
  const handle = event.currentTarget as HTMLElement;
  emit("move", props.apps[index].id, target);
  void nextTick(() => handle.focus());
}

function handleDrawerKeys(event: KeyboardEvent) {
  if (event.key === "Escape") {
    event.preventDefault();
    emit("close");
    return;
  }
  if (event.key !== "Tab") return;
  const controls = document.querySelectorAll<HTMLElement>(
    '#tool-settings-drawer [tabindex="0"]:not([disabled])',
  );
  const first = controls[0];
  const last = controls[controls.length - 1];
  if (event.shiftKey ? document.activeElement === first : document.activeElement === last) {
    event.preventDefault();
    (event.shiftKey ? last : first)?.focus();
  }
}

let previousOverflow = "";
onMounted(() => {
  previousOverflow = document.documentElement.style.overflow;
  document.documentElement.style.overflow = "hidden";
  document.querySelector<HTMLElement>(".tool-settings-drawer__done")?.focus();
  document.addEventListener("keydown", handleDrawerKeys);
});
onUnmounted(() => {
  document.documentElement.style.overflow = previousOverflow;
  document.removeEventListener("keydown", handleDrawerKeys);
});
// #endif

// #ifndef H5
function grabTouch(event: TouchEvent, appId: string, index: number) {
  const touch = event.changedTouches[0];
  if (touch) startDrag(touch.identifier, appId, index, touch.clientY);
}

function trackTouch(event: TouchEvent) {
  for (const touch of Array.from(event.changedTouches)) {
    updateDrag(touch.identifier, touch.clientY);
  }
}

function dropTouch(event: TouchEvent) {
  for (const touch of Array.from(event.changedTouches)) {
    drop(touch.identifier, touch.clientY);
  }
}

function cancelTouch(event: TouchEvent) {
  for (const touch of Array.from(event.changedTouches)) cancelDrag(touch.identifier);
}
// #endif
</script>

<template>
  <view class="tool-settings-layer">
    <view
      class="tool-settings-backdrop"
      aria-hidden="true"
      @click="$emit('close')"
      @touchmove.stop.prevent
    />
    <view
      id="tool-settings-drawer"
      class="tool-settings-drawer"
      role="dialog"
      aria-modal="true"
      aria-label="工具设置"
      :style="{ '--tool-row-height': `${APP_LAYOUT_ROW_HEIGHT}px` }"
    >
      <view class="tool-settings-drawer__header">
        <view class="tool-settings-drawer__copy">
          <text class="tool-settings-drawer__title">工具设置</text>
          <text class="tool-settings-drawer__hint">拖动把手排序，点开关显示或隐藏</text>
        </view>
        <button
          class="tool-settings-drawer__done"
          role="button"
          tabindex="0"
          @click="$emit('close')"
        >
          完成
        </button>
      </view>
      <scroll-view
        class="tool-settings-drawer__scroll"
        :scroll-y="!drag"
        :style="{ height: `min(${APP_LAYOUT_ROW_HEIGHT * apps.length}px, calc(100vh - var(--window-bottom, 0px) - 155px))` }"
      >
        <view
          v-for="(app, index) in apps"
          :key="app.id"
          :class="[
            'tool-layout-row',
            {
              'tool-layout-row--dragging': drag?.from === index,
              'tool-layout-row--displaced': drag && drag.from !== index,
            },
          ]"
          :style="drag ? { transform: `translateY(${rowOffset(index)}px)` } : undefined"
        >
          <!-- #ifdef H5 -->
          <div
            v-if="apps.length > 1"
            class="tool-layout-row__handle"
            role="slider"
            tabindex="0"
            :aria-label="`${app.name}的顺序`"
            aria-orientation="vertical"
            :aria-valuemin="1"
            :aria-valuemax="apps.length"
            :aria-valuenow="index + 1"
            aria-keyshortcuts="ArrowUp ArrowDown"
            @pointerdown="grabPointer($event, app.id, index)"
            @pointermove="updateDrag($event.pointerId, $event.clientY)"
            @pointerup="drop($event.pointerId, $event.clientY)"
            @pointercancel="cancelDrag($event.pointerId)"
            @lostpointercapture="cancelDrag($event.pointerId)"
            @keydown.up.prevent="moveWithKey($event, index, -1)"
            @keydown.down.prevent="moveWithKey($event, index, 1)"
          >
            <span class="tool-layout-row__dots" aria-hidden="true" />
          </div>
          <!-- #endif -->
          <!-- #ifndef H5 -->
          <view
            v-if="apps.length > 1"
            class="tool-layout-row__handle"
            :aria-label="`拖动调整${app.name}的顺序`"
            @touchstart.stop="grabTouch($event, app.id, index)"
            @touchmove.stop.prevent="trackTouch"
            @touchend.stop="dropTouch"
            @touchcancel="cancelTouch"
          >
            <view class="tool-layout-row__dots" />
          </view>
          <!-- #endif -->
          <image
            class="tool-layout-row__icon"
            :src="app.icon"
            mode="aspectFit"
            aria-hidden="true"
          />
          <text class="tool-layout-row__name">{{ app.name }}</text>
          <button
            :class="['tool-layout-switch', { 'tool-layout-switch--on': app.visible }]"
            role="switch"
            tabindex="0"
            :disabled="!!drag"
            :aria-label="`显示${app.name}`"
            :aria-checked="app.visible"
            @click="$emit('visibility', app.id)"
          >
            <view class="tool-layout-switch__track" aria-hidden="true">
              <view class="tool-layout-switch__thumb" />
            </view>
          </button>
        </view>
      </scroll-view>
      <view class="tool-settings-drawer__footer">
        <button
          class="tool-settings-drawer__reset"
          role="button"
          :tabindex="canReset && !drag ? 0 : -1"
          :disabled="!canReset || !!drag"
          @click="$emit('reset')"
        >
          恢复默认
        </button>
      </view>
    </view>
  </view>
</template>

<style scoped>
.tool-settings-layer {
  position: fixed;
  z-index: 20;
  inset: 0 0 var(--window-bottom, 0px);
  display: flex;
  align-items: flex-end;
  justify-content: center;
}

.tool-settings-backdrop {
  position: absolute;
  inset: 0;
  background: rgba(12, 15, 13, 0.54);
}

.tool-settings-drawer {
  position: relative;
  width: 100%;
  max-width: 560px;
  padding: 0 14px max(10px, env(safe-area-inset-bottom, 0px));
  overflow: hidden;
  border: 1px solid var(--color-soft-border);
  border-bottom: 0;
  border-radius: 26px 26px 0 0;
  background: var(--color-surface);
  color: var(--color-ink);
  box-shadow: 0 -10px 30px var(--color-shadow-soft);
  animation: tool-drawer-in 200ms cubic-bezier(0.32, 0.72, 0, 1) both;
}

.tool-settings-drawer__header {
  display: flex;
  min-height: 76px;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  padding: 8px 6px;
}

.tool-settings-drawer__copy {
  display: flex;
  min-width: 0;
  flex-direction: column;
  gap: 4px;
}

.tool-settings-drawer__title {
  font-size: 21px;
  font-weight: 800;
}

.tool-settings-drawer__hint {
  font-size: 12px;
  line-height: 1.45;
  opacity: 0.72;
}

.tool-settings-drawer__done,
.tool-settings-drawer__reset {
  display: flex;
  min-height: 44px;
  align-items: center;
  justify-content: center;
  margin: 0;
  padding: 0 14px;
  border-radius: 14px;
  font-size: 14px;
  font-weight: 700;
  line-height: 1.2;
  white-space: nowrap;
}

.tool-settings-drawer__done {
  background: var(--color-ink);
  color: var(--color-page);
}

.tool-settings-drawer__scroll {
  width: 100%;
  border-radius: 16px;
  background: var(--color-panel);
  overscroll-behavior: contain;
}

.tool-layout-row {
  position: relative;
  display: flex;
  height: var(--tool-row-height);
  align-items: center;
  gap: 10px;
  padding-right: 6px;
}

.tool-layout-row + .tool-layout-row {
  border-top: 1px solid var(--color-soft-border);
}

.tool-layout-row--dragging {
  z-index: 2;
  border-radius: 14px;
  background: var(--color-subtle);
  box-shadow: 0 4px 14px var(--color-shadow-soft);
}

.tool-layout-row--displaced {
  transition: transform 130ms var(--organize-ease);
}

.tool-layout-row__handle,
.tool-layout-switch {
  display: grid;
  width: 44px;
  height: 44px;
  flex: none;
  place-items: center;
}

.tool-layout-row__handle {
  cursor: grab;
  touch-action: none;
  user-select: none;
}

.tool-layout-row--dragging .tool-layout-row__handle {
  cursor: grabbing;
}

.tool-layout-row__dots {
  width: 14px;
  height: 21px;
  background: radial-gradient(circle, currentColor 1.3px, transparent 1.8px) 0 0 / 7px 7px;
  opacity: 0.58;
}

.tool-layout-row__icon {
  width: 34px;
  height: 34px;
  flex: none;
  border: 1px solid var(--color-soft-border);
  border-radius: 9px;
}

.tool-layout-row__name {
  min-width: 0;
  flex: 1;
  overflow: hidden;
  font-size: 15px;
  font-weight: 650;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.tool-layout-switch {
  width: 52px;
  margin: 0;
  padding: 0;
  background: transparent;
}

.tool-layout-switch__track {
  display: flex;
  width: 38px;
  height: 22px;
  align-items: center;
  padding: 0 2px;
  border: 1px solid var(--color-soft-border);
  border-radius: 999px;
  background: var(--color-subtle);
}

.tool-layout-switch__thumb {
  width: 16px;
  height: 16px;
  border-radius: 50%;
  background: var(--color-ink);
  transition: transform 140ms var(--organize-ease);
}

.tool-layout-switch--on .tool-layout-switch__track {
  border-color: #1a2117;
  background: var(--color-acid);
}

.tool-layout-switch--on .tool-layout-switch__thumb {
  background: #1a2117;
  transform: translateX(16px);
}

.tool-settings-drawer__footer {
  display: flex;
  justify-content: flex-end;
  padding-top: 5px;
}

.tool-settings-drawer__reset {
  background: transparent;
  color: var(--color-ink);
  font-size: 12px;
}

.tool-settings-drawer__reset[disabled] {
  background: transparent;
  color: var(--color-placeholder);
}

@keyframes tool-drawer-in {
  from { opacity: 0; transform: translateY(22px); }
  to { opacity: 1; transform: translateY(0); }
}

@media (prefers-reduced-motion: reduce) {
  .tool-settings-drawer { animation: none; }
  .tool-layout-row--displaced,
  .tool-layout-switch__thumb { transition: none; }
}
</style>
