<script setup lang="ts">
import {
  onHide,
  onShareAppMessage,
  onShareTimeline,
  onShow,
} from "@dcloudio/uni-app";
import { computed, nextTick, onMounted, onUnmounted, ref } from "vue";

import ToolAppIcon from "../../components/ToolAppIcon.vue";
import ThemeSwitcher from "../../components/ThemeSwitcher.vue";
import { useApiEnvSwitch } from "../../composables/useApiEnvSwitch";
import { useMoreApps } from "../../composables/useMoreApps";
import { createPageShare } from "../../composables/usePageShare";
import { useTheme } from "../../composables/useTheme";
import { usePrimaryApp } from "../../composables/usePrimaryApp";
import { isAppAvailable, type ToolApp } from "../../config/apps";
import OrganizeButton from "./OrganizeButton.vue";
import ToolSettingsDrawer from "./ToolSettingsDrawer.vue";

const {
  visibleApps,
  layoutApps,
  hasCustomLayout,
  toggleAppVisibility,
  moveApp,
  resetLayout,
} = useMoreApps();
const settingsOpen = ref(false);
const availableCount = computed(
  () => visibleApps.value.filter((app) => isAppAvailable(app)).length,
);
const developingCount = computed(
  () => visibleApps.value.length - availableCount.value,
);
const { themeClass } = useTheme();
const { primaryAppId, refreshPrimaryApp, setPrimaryApp } = usePrimaryApp();
const { apiEnvSwitchable, apiEnvLabel, openApiEnvSwitcher } = useApiEnvSwitch();
let suppressNextOpen = false;

const pageShare = createPageShare({
  title: "奇思妙箱｜简单好用的随身工具箱",
  path: "/pages/more/index",
});
onShareAppMessage(pageShare.shareAppMessage);
onShareTimeline(pageShare.shareTimeline);
onShow(pageShare.showShareMenu);

function appIsAvailable(app: ToolApp) {
  return isAppAvailable(app);
}

function reportSaveResult(saved: boolean) {
  if (!saved) {
    uni.showToast({ title: "工具布局保存失败，请重试", icon: "none" });
  }
}

function saveMove(appId: string, target: number) {
  reportSaveResult(moveApp(appId, target));
}

function closeSettings() {
  settingsOpen.value = false;
  // #ifdef H5
  void nextTick(() => document.querySelector<HTMLElement>(".tool-settings-trigger")?.focus());
  // #endif
}

// #ifdef H5
function handleButtonKey(event: KeyboardEvent) {
  if (event.key !== "Enter" && event.key !== " ") return;
  const target = event.target;
  if (
    target instanceof HTMLElement &&
    target.matches(':is([role="button"], [role="switch"]):not(button):not([disabled])') &&
    target.closest(".more-page")
  ) {
    event.preventDefault();
    if (!event.repeat) target.click();
  }
}

onMounted(() => document.addEventListener("keydown", handleButtonKey));
onUnmounted(() => document.removeEventListener("keydown", handleButtonKey));
// #endif

function openApp(app: ToolApp) {
  if (suppressNextOpen) {
    suppressNextOpen = false;
    return;
  }

  if (!appIsAvailable(app)) {
    uni.showToast({ title: `「${app.name}」仍在开发中`, icon: "none" });
    return;
  }

  uni.navigateTo({ url: app.route });
}

function choosePrimaryApp(app: ToolApp) {
  if (settingsOpen.value || !appIsAvailable(app)) return;

  suppressNextOpen = true;

  void uni
    .showModal({
      title: "设为首页主应用",
      content: `以后打开 Supertools，将优先展示「${app.name}」。`,
      confirmText: "设为首页",
      cancelText: "取消",
    })
    .then(({ confirm }) => {
      if (!confirm || !setPrimaryApp(app.id)) return;
      uni.showToast({ title: `首页已设为${app.name}`, icon: "none" });
    })
    .finally(() => {
      setTimeout(() => {
        suppressNextOpen = false;
      }, 300);
    });
}

onShow(refreshPrimaryApp);
onHide(() => { settingsOpen.value = false; });
</script>

<template>
  <view :class="['more-page', themeClass]">
    <view class="more-header">
      <view class="more-header__orbit" />
      <text class="eyebrow">Pocket utility desk</text>
      <view class="more-title" aria-label="少一点步骤，快一点答案。">
        <view class="more-title__line">
          <text class="more-title__lead">少</text>
          <text class="more-title__phrase">一点步骤</text>
          <text class="more-title__punctuation">，</text>
        </view>
        <view class="more-title__line more-title__line--answer">
          <text class="more-title__lead">快</text>
          <text class="more-title__phrase more-title__phrase--answer">一点答案</text>
          <text class="more-title__punctuation">。</text>
        </view>
      </view>
      <text class="more-description">
        『奇思妙箱』把零散但高频的需求，收进一个轻量工具台。
      </text>
    </view>

    <view class="appearance-panel">
      <view class="appearance-panel__heading">
        <text class="appearance-panel__title">外观</text>
        <text class="appearance-panel__meta">THEME</text>
      </view>
      <ThemeSwitcher />
    </view>

    <OrganizeButton
      v-if="layoutApps.length"
      :expanded="settingsOpen"
      @toggle="settingsOpen = true"
    />

    <view v-if="visibleApps.length" class="app-grid" aria-label="显示的工具">
      <view
        v-for="(app, index) in visibleApps"
        :key="app.id"
        :class="[
          'app-launcher',
          {
            'app-launcher--primary':
              appIsAvailable(app) && primaryAppId === app.id,
            'app-launcher--unavailable': !appIsAvailable(app),
          },
        ]"
        :style="{ animationDelay: `${Math.min(index, 5) * 40}ms` }"
        :hover-class="appIsAvailable(app) ? 'app-launcher--pressed' : 'none'"
        :hover-start-time="0"
        :hover-stay-time="60"
        role="button"
        :tabindex="appIsAvailable(app) ? 0 : -1"
        :aria-label="app.name"
        :aria-disabled="!appIsAvailable(app)"
        @click="openApp(app)"
        @longpress="choosePrimaryApp(app)"
      >
        <view class="app-icon-wrap">
          <view class="app-icon-art">
            <ToolAppIcon :app="app" />
          </view>
          <text
            v-if="appIsAvailable(app) && primaryAppId === app.id"
            class="primary-badge"
            >首页</text
          >
          <text v-if="!appIsAvailable(app)" class="development-badge">
            {{ app.status }}
          </text>
        </view>
        <text class="app-launcher__name">{{ app.name }}</text>
      </view>
    </view>

    <view v-else class="empty-state">
      <text class="empty-state__title">
        {{ layoutApps.length ? "工具已全部隐藏" : "还没有可用工具" }}
      </text>
      <text v-if="layoutApps.length" class="empty-state__detail">
        点右下角的齿轮，重新显示工具。
      </text>
    </view>

    <text v-if="availableCount" class="launcher-hint">
      长按应用图标，可设为首页主应用
    </text>

    <view class="library-footer" @longpress="openApiEnvSwitcher">
      <view class="library-footer__line" />
      <text v-if="developingCount > 0">
        {{ availableCount }} READY / {{ developingCount }} IN DEV
      </text>
      <text v-else>{{ visibleApps.length }} APPS / READY</text>
      <text v-if="apiEnvSwitchable" class="library-footer__api">
        API · {{ apiEnvLabel }}
      </text>
    </view>
    <ToolSettingsDrawer
      v-if="settingsOpen"
      :apps="layoutApps"
      :can-reset="hasCustomLayout"
      @close="closeSettings"
      @move="saveMove"
      @visibility="reportSaveResult(toggleAppVisibility($event))"
      @reset="reportSaveResult(resetLayout())"
    />
  </view>
</template>

<style scoped>
.more-page {
  --more-content-width: 720px;
  --settings-trigger-size: max(48px, 96rpx);
  --settings-trigger-right: max(32rpx, calc((100vw - var(--more-content-width)) / 2));
  --organize-ease: cubic-bezier(0.23, 1, 0.32, 1);
  position: relative;
  min-height: 100vh;
  overflow: hidden;
  padding: calc(var(--status-bar-height, 0px) + 96rpx) 32rpx 180rpx;
  background-color: var(--color-page);
  color: var(--color-ink);
}

.more-header {
  position: relative;
  z-index: 1;
  width: 100%;
  max-width: var(--more-content-width);
  margin: 0 auto;
  padding: 0 8rpx;
}

.more-header__orbit {
  position: absolute;
  top: -56rpx;
  right: -176rpx;
  width: 352rpx;
  height: 352rpx;
  border: 1px solid currentColor;
  border-radius: 50%;
  opacity: 0.12;
  pointer-events: none;
}

.more-title {
  display: flex;
  align-items: flex-start;
  flex-direction: column;
  margin-top: 26rpx;
  padding-bottom: 8rpx;
}

.more-title__line {
  display: flex;
  align-items: baseline;
  font-family: "Songti SC", "STSong", serif;
  line-height: 0.94;
  opacity: 0;
  transform: translateY(18rpx);
  animation: title-arrive 560ms cubic-bezier(0.22, 1, 0.36, 1) forwards;
}

.more-title__line--answer {
  position: relative;
  margin-top: 14rpx;
  margin-left: 54rpx;
  animation-delay: 80ms;
}

.more-title__line--answer::after {
  position: absolute;
  right: 18rpx;
  bottom: -16rpx;
  width: 122rpx;
  height: 3rpx;
  background: var(--color-signal);
  content: "";
  opacity: 0.72;
  transform: rotate(-2deg);
}

.more-title__lead,
.more-title__phrase,
.more-title__punctuation {
  display: block;
}

.more-title__lead {
  margin-right: 10rpx;
  font-size: 112rpx;
  font-weight: 900;
  letter-spacing: -0.1em;
  line-height: 0.78;
  text-shadow: 5rpx 6rpx 0 var(--color-shadow-soft);
}

.more-title__phrase {
  font-size: 66rpx;
  font-weight: 700;
  letter-spacing: 0.035em;
}

.more-title__phrase--answer {
  font-weight: 800;
}

.more-title__punctuation {
  margin-left: -4rpx;
  color: var(--color-signal);
  font-size: 62rpx;
  font-weight: 800;
}

.more-description {
  display: block;
  margin-top: 20rpx;
  max-width: 560rpx;
  font-size: 28rpx;
  line-height: 1.6;
  opacity: 0.58;
}

.appearance-panel {
  display: flex;
  position: relative;
  z-index: 1;
  width: 100%;
  max-width: var(--more-content-width);
  min-height: 80rpx;
  margin: 42rpx auto 0;
  padding: 8rpx 4rpx 8rpx 8rpx;
  align-items: center;
  justify-content: space-between;
  border-top: 1px solid var(--color-soft-border);
  border-bottom: 1px solid var(--color-soft-border);
}

.appearance-panel__heading {
  display: flex;
  align-items: center;
  gap: 14rpx;
}

.appearance-panel__title {
  font-size: 26rpx;
  font-weight: 700;
}

.appearance-panel__meta {
  font-family: monospace;
  font-size: 18rpx;
  letter-spacing: 0.08em;
  opacity: 0.32;
}

.app-grid {
  position: relative;
  z-index: 1;
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  column-gap: 18rpx;
  row-gap: 50rpx;
  width: 100%;
  max-width: var(--more-content-width);
  margin: 36rpx auto 0;
}

.app-launcher {
  display: flex;
  min-width: 0;
  align-items: center;
  flex-direction: column;
  opacity: 0;
  transform: translateY(16rpx) scale(0.96);
  animation: app-arrive 360ms cubic-bezier(0.22, 1, 0.36, 1) forwards;
}

.app-icon-wrap {
  position: relative;
}

.app-icon-art {
  position: relative;
  transition: transform 180ms var(--organize-ease);
}

.primary-badge {
  position: absolute;
  right: -14rpx;
  bottom: -8rpx;
  display: flex;
  min-height: 34rpx;
  align-items: center;
  padding: 0 11rpx;
  border: 2rpx solid var(--color-page);
  border-radius: 999px;
  background: var(--color-ink);
  color: var(--color-page);
  font-size: 17rpx;
  font-weight: 800;
  line-height: 34rpx;
}

.development-badge {
  position: absolute;
  right: -16rpx;
  bottom: -8rpx;
  display: flex;
  min-height: 34rpx;
  align-items: center;
  padding: 0 11rpx;
  border: 2rpx solid var(--color-page);
  border-radius: 999px;
  background: #777771;
  color: #fff;
  font-size: 17rpx;
  font-weight: 800;
  line-height: 34rpx;
  letter-spacing: 0.04em;
}

.app-launcher--unavailable .app-icon-art {
  filter: grayscale(1);
  opacity: 0.42;
}

.app-launcher--unavailable .app-launcher__name {
  font-weight: 500;
  opacity: 0.38;
}

.app-launcher--primary .app-launcher__name {
  font-weight: 800;
}

.app-launcher--pressed .app-icon-art {
  transform: scale(0.95);
  transition-duration: 90ms;
}

.app-launcher__name {
  display: -webkit-box;
  width: 100%;
  margin-top: 16rpx;
  overflow: hidden;
  font-size: 24rpx;
  font-weight: 600;
  line-height: 1.25;
  text-align: center;
  letter-spacing: 0.01em;
  -webkit-box-orient: vertical;
  -webkit-line-clamp: 2;
}

.launcher-hint {
  display: block;
  margin: 34rpx auto 0;
  color: var(--color-ink);
  font-size: 21rpx;
  text-align: center;
  opacity: 0.4;
}

.empty-state {
  display: flex;
  margin-top: 50rpx;
  align-items: center;
  flex-direction: column;
  text-align: center;
}

.empty-state__title {
  font-weight: 700;
}

.empty-state__detail {
  max-width: 440rpx;
  margin-top: 12rpx;
  font-size: 24rpx;
  line-height: 1.6;
  opacity: 0.5;
}

.library-footer {
  position: absolute;
  right: calc(var(--settings-trigger-right) + var(--settings-trigger-size) + 24rpx);
  bottom: 130rpx;
  left: 40rpx;
  display: flex;
  align-items: center;
  gap: 20rpx;
  font-family: monospace;
  font-size: 20rpx;
  opacity: 0.35;
}

.library-footer__line {
  height: 1px;
  flex: 1;
  background: currentColor;
}

.library-footer__api {
  max-width: 50%;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

@keyframes app-arrive {
  to {
    opacity: 1;
    transform: translateY(0) scale(1);
  }
}

@keyframes title-arrive {
  to {
    opacity: 1;
    transform: translateY(0);
  }
}

@media (prefers-reduced-motion: reduce) {
  .more-title__line,
  .app-launcher {
    opacity: 1;
    transform: none;
    animation: none;
  }

  .app-launcher .app-icon-art {
    transform: none;
    transition: none;
  }
}
</style>
