<script setup lang="ts">
defineProps<{ expanded: boolean }>();
defineEmits<{ (event: "toggle"): void }>();

const toothAngles = [0, 45, 90, 135, 180, 225, 270, 315];
</script>

<template>
  <button
    class="tool-settings-trigger"
    hover-class="tool-settings-trigger--pressed"
    :hover-start-time="0"
    :hover-stay-time="60"
    role="button"
    tabindex="0"
    aria-label="工具设置"
    aria-haspopup="dialog"
    :aria-expanded="expanded"
    @click="$emit('toggle')"
  >
    <view class="tool-settings-trigger__gear" aria-hidden="true">
      <view
        v-for="angle in toothAngles"
        :key="angle"
        class="tool-settings-trigger__teeth"
        :style="{ '--tooth-angle': `${angle}deg` }"
      />
      <view class="tool-settings-trigger__wheel" />
    </view>
  </button>
</template>

<style scoped>
.tool-settings-trigger {
  position: fixed;
  right: var(--settings-trigger-right);
  bottom: calc(var(--window-bottom, env(safe-area-inset-bottom, 0px)) + 28rpx);
  z-index: 8;
  display: grid;
  width: var(--settings-trigger-size);
  height: var(--settings-trigger-size);
  place-items: center;
  margin: 0;
  padding: 0;
  border: 0;
  background: transparent;
  color: var(--color-ink);
  transition: transform 150ms var(--organize-ease);
}

.tool-settings-trigger__gear {
  position: relative;
  display: grid;
  width: 66rpx;
  height: 66rpx;
  place-items: center;
  transform: rotate(-10deg);
  transition: transform 180ms var(--organize-ease);
}

.tool-settings-trigger__teeth {
  position: absolute;
  top: 50%;
  left: 50%;
  width: 12rpx;
  height: 10rpx;
  border-radius: 2rpx;
  background: currentColor;
  transform: translate(-50%, -50%) rotate(var(--tooth-angle)) translateY(-23rpx);
}

.tool-settings-trigger__wheel {
  box-sizing: border-box;
  width: 44rpx;
  height: 44rpx;
  border: 10rpx solid currentColor;
  border-radius: 50%;
}

.tool-settings-trigger--pressed,
.tool-settings-trigger:active {
  transform: scale(0.95);
}

.tool-settings-trigger--pressed .tool-settings-trigger__gear,
.tool-settings-trigger:active .tool-settings-trigger__gear {
  transform: rotate(19deg);
}

@media (prefers-reduced-motion: reduce) {
  .tool-settings-trigger,
  .tool-settings-trigger__gear {
    transition: none;
  }

  .tool-settings-trigger--pressed,
  .tool-settings-trigger:active,
  .tool-settings-trigger--pressed .tool-settings-trigger__gear,
  .tool-settings-trigger:active .tool-settings-trigger__gear {
    transform: none;
  }
}
</style>
