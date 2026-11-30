<script setup lang="ts">
import { computed, nextTick, onMounted, ref } from "vue";

import {
  copyOilSource,
  formatCents,
  formatOilChange,
  formatOilTime,
  fuelName,
  useOilPrice,
} from "../composables/useOilPrice";
import { useTheme } from "../composables/useTheme";

type Panel = "calculator" | "history" | "grades" | "pending";

const props = defineProps<{ canSetHome?: boolean }>();
const emit = defineEmits<{ (event: "set-home"): void }>();

const { themeClass } = useTheme();
const {
  snapshot,
  options,
  selectionIndex,
  selection,
  selectCity,
  region,
  current,
  quotes,
  quote,
  selectedGrade,
  liters,
  estimate,
  loading,
  error,
  refresh,
} = useOilPrice();

const panel = ref<Panel | null>(null);
const panelTitles: Record<Panel, string> = {
  calculator: "加油计算器",
  history: "调价记录",
  grades: "全部油号",
  pending: "待生效油价",
};
const commonGrades = ["92", "95", "0"];
const volumes = [30, 40, 50];
const outcomes = { up: "上调", down: "下调", unchanged: "搁浅" };
const outcomeStyles = { up: "rise", down: "fall", unchanged: "" };
const mainQuotes = computed(() => {
  const available = quotes.value.filter((item) => commonGrades.includes(item.grade));
  return available.length ? available : quotes.value.slice(0, 3);
});
const octane98 = computed(() => quotes.value.find((item) => item.grade === "98"));
const hasMoreGrades = computed(() => quotes.value.length > mainQuotes.value.length);
const nextWindow = computed(() =>
  snapshot.value?.next_window ? `${snapshot.value.next_window} 24:00` : "待公布",
);

// #ifdef H5
const sheet = ref<HTMLElement | { $el: HTMLElement } | null>(null);
let returnFocus: HTMLElement | null = null;

function sheetElement() {
  return sheet.value instanceof HTMLElement ? sheet.value : sheet.value?.$el;
}
// #endif

function handleSheetKey(event: KeyboardEvent) {
  // #ifdef H5
  if (event.key === "Escape") {
    event.preventDefault();
    closePanel();
    return;
  }
  if (event.key !== "Tab") return;
  const controls = Array.from(
    sheetElement()?.querySelectorAll<HTMLElement>(
      'button:not([disabled]), input:not([disabled]), [tabindex="0"]',
    ) ?? [],
  ).filter((element) => element.getClientRects().length > 0);
  const first = controls[0];
  const last = controls[controls.length - 1];
  const active = document.activeElement;
  if (
    !first ||
    (event.shiftKey && (active === first || active === sheetElement())) ||
    (!event.shiftKey && active === last)
  ) {
    event.preventDefault();
    (event.shiftKey ? last : first)?.focus();
  }
  // #endif
}

function handleButtonKey(event: KeyboardEvent) {
  // #ifdef H5
  if (event.key !== "Enter" && event.key !== " ") return;
  const target = event.target;
  if (target instanceof HTMLElement && target.matches('[role="button"]:not(button)')) {
    event.preventDefault();
    target.click();
  }
  // #endif
}

function openPanel(next: Panel) {
  // #ifdef H5
  if (!panel.value && document.activeElement instanceof HTMLElement) {
    returnFocus = document.activeElement;
  }
  // #endif
  panel.value = next;
  // #ifdef H5
  void nextTick(() => sheetElement()?.focus());
  // #endif
}

function closePanel(restoreFocus = true) {
  if (panel.value === null) return;
  panel.value = null;
  // #ifdef H5
  const trigger = returnFocus;
  returnFocus = null;
  if (restoreFocus) void nextTick(() => trigger?.focus());
  // #endif
}

function openCalculator(grade: string) {
  selectedGrade.value = grade;
  openPanel("calculator");
}

function showTools() {
  const actions: Array<{ label: string; run: () => void }> = [];
  if (quote.value) actions.push({ label: "加油计算", run: () => openPanel("calculator") });
  if (snapshot.value) actions.push({ label: "调价记录", run: () => openPanel("history") });
  if (hasMoreGrades.value) actions.push({ label: "全部油号", run: () => openPanel("grades") });
  actions.push({ label: "刷新油价", run: refresh });
  if (props.canSetHome) actions.push({ label: "设为首页", run: () => emit("set-home") });

  uni.showActionSheet({
    itemList: actions.map((action) => action.label),
    success: ({ tapIndex }) => actions[tapIndex]?.run(),
  });
}

onMounted(refresh);
defineExpose({ refresh, closePanel });
</script>

<template>
  <view :class="['oil-page', themeClass]" @keydown="handleButtonKey">
    <view class="oil-content mx-auto" :aria-hidden="!!panel">
      <view class="flex items-center justify-between gap-3">
        <view class="flex min-w-0 items-center gap-2">
          <image class="oil-icon" src="/static/apps/oil-price.svg" mode="aspectFit" />
          <view>
            <text class="oil-title block font-700">成品油价</text>
            <text class="oil-muted block text-xs">最高零售价 · 元/升</text>
          </view>
        </view>
        <picker
          v-if="selection"
          mode="selector"
          :range="options"
          range-key="label"
          :value="selectionIndex"
          @change="selectCity(Number($event.detail.value))"
        >
          <view class="oil-control font-700" role="button" tabindex="0" aria-label="切换城市">
            {{ selection.label }} <text class="oil-chevron oil-chevron--down" />
          </view>
        </picker>
      </view>

      <view class="oil-board">
        <template v-if="current">
          <view v-if="region?.stale || error || loading || region?.price_zone" class="oil-board-status">
            <text v-if="region?.price_zone">{{ region.price_zone }}</text>
            <text v-if="loading" role="status">正在刷新…</text>
            <text v-else-if="region?.stale || error" class="oil-stale" role="status">缓存价格 · 待更新</text>
          </view>
          <view class="oil-prices">
            <button
              v-for="item in mainQuotes"
              :key="item.grade"
              class="oil-price"
              role="button"
              tabindex="0"
              :aria-label="`${fuelName(item.grade)} ${formatCents(item.cents_per_liter)} 元/升，点击计算`"
              @click="openCalculator(item.grade)"
            >
              <text class="oil-grade block font-700">{{ fuelName(item.grade) }}</text>
              <text class="oil-amount block font-700">{{ formatCents(item.cents_per_liter) }}</text>
              <text
                :class="[
                  'oil-delta block',
                  (item.change_cents_per_liter ?? 0) > 0 ? 'rise' :
                    (item.change_cents_per_liter ?? 0) < 0 ? 'fall' : 'oil-muted',
                ]"
              >{{ formatOilChange(item.change_cents_per_liter) }}</text>
            </button>
          </view>
          <view class="oil-board-footer flex items-center justify-between gap-2">
            <text class="oil-muted text-xs">{{ formatOilTime(current.effective_at) }} 生效</text>
            <button class="oil-text-button" role="button" tabindex="0" :aria-label="`复制${region?.source_name ?? ''}公告`" @click="copyOilSource(current.source_url)">
              复制公告
            </button>
          </view>
        </template>
        <view v-else class="oil-empty flex items-center justify-between gap-2">
          <text class="oil-muted text-sm" role="status">
            {{ loading ? '正在读取油价…' : error ? '油价读取失败' : '暂无已生效价格' }}
          </text>
          <button v-if="!loading" class="oil-text-button" role="button" tabindex="0" @click="refresh">刷新</button>
        </view>
      </view>

      <view v-if="snapshot" class="oil-events">
        <button
          v-if="octane98"
          class="oil-event"
          role="button"
          tabindex="0"
          @click="openCalculator('98')"
        >
          <view class="oil-event-end">
            <text class="font-700">98 号汽油</text>
            <text v-if="octane98.market" class="oil-muted text-xs">市场参考</text>
          </view>
          <view class="oil-event-end">
            <text class="font-700">{{ formatCents(octane98.cents_per_liter) }} 元/升</text>
            <text class="oil-chevron" />
          </view>
        </button>
        <view v-else-if="current" class="oil-event">
          <text class="font-700">98 号汽油</text>
          <text class="oil-muted text-xs">暂无参考价</text>
        </view>
        <button class="oil-event" role="button" tabindex="0" @click="openPanel('history')">
          <text class="font-700">下次调价</text>
          <view class="oil-event-end">
            <text class="oil-muted text-xs">{{ snapshot.next_window ? '预计 ' : '' }}{{ nextWindow }}</text>
            <text class="oil-chevron" />
          </view>
        </button>
        <button v-if="region?.pending" class="oil-event" role="button" tabindex="0" @click="openPanel('pending')">
          <text class="font-700">新价格待生效</text>
          <view class="oil-event-end">
            <text class="oil-muted text-xs">{{ formatOilTime(region.pending.effective_at) }}</text>
            <text class="oil-chevron" />
          </view>
        </button>
      </view>

      <text v-if="current" class="oil-note oil-muted block text-xs">实际成交价以加油站为准。</text>
    </view>

    <button class="oil-fab" role="button" tabindex="0" aria-label="油价工具" :aria-hidden="!!panel" @click="showTools">
      <view class="oil-fab-icon" aria-hidden="true">
        <view /><view /><view /><view />
      </view>
      <text>工具</text>
    </button>

    <view v-if="panel" class="oil-overlay">
      <view class="oil-backdrop" aria-hidden="true" @click="closePanel()" @touchmove.stop.prevent />
      <view
        ref="sheet"
        class="oil-sheet"
        role="dialog"
        aria-modal="true"
        :aria-label="panelTitles[panel]"
        tabindex="-1"
        @keydown="handleSheetKey"
      >
        <view class="oil-sheet-header flex items-center justify-between gap-3">
          <text class="oil-title font-700">{{ panelTitles[panel] }}</text>
          <button class="oil-control oil-close" role="button" tabindex="0" @click="closePanel()">关闭</button>
        </view>

        <scroll-view scroll-y class="oil-sheet-scroll">
          <view v-if="panel === 'calculator' && quote" class="oil-sheet-content">
            <view class="flex items-center justify-between gap-2">
              <text class="oil-muted text-sm">
                {{ quote.market ? `${quote.market.scope}参考价` : selection?.label }} · {{ formatCents(quote.cents_per_liter) }} 元/升
              </text>
              <picker
                mode="selector"
                :range="quotes.map((item) => fuelName(item.grade))"
                :value="quotes.findIndex((item) => item.grade === quote?.grade)"
                @change="selectedGrade = quotes[Number($event.detail.value)]?.grade ?? selectedGrade"
              >
                <view class="oil-control font-700" role="button" tabindex="0" aria-label="选择油号">
                  {{ fuelName(quote.grade) }} <text class="oil-chevron oil-chevron--down" />
                </view>
              </picker>
            </view>
            <view class="oil-volume flex items-center gap-2">
              <view class="oil-control oil-input flex min-w-0 flex-1">
                <input v-model="liters" class="min-w-0 flex-1" type="digit" maxlength="6" aria-label="加油升数" />
                <text class="oil-muted">升</text>
              </view>
              <button v-for="volume in volumes" :key="volume" class="oil-control" role="button" tabindex="0" @click="liters = String(volume)">
                {{ volume }} L
              </button>
            </view>
            <view v-if="estimate" class="oil-estimate flex items-end justify-between gap-2">
              <view>
                <text class="oil-muted block text-xs">预计总价</text>
                <text class="oil-total block font-700">¥{{ formatCents(estimate.total) }}</text>
              </view>
              <text v-if="estimate.difference !== null" class="text-sm">
                {{ estimate.difference === 0 ? '与上期相同' : `比上期${estimate.difference > 0 ? '多' : '少'}花 ¥${formatCents(Math.abs(estimate.difference))}` }}
              </text>
            </view>
            <text v-else class="oil-muted block text-sm">请输入 0.01–999.99 升，最多两位小数。</text>
            <view v-if="quote.market" class="oil-market-source flex items-center justify-between gap-2">
              <text class="oil-muted text-xs">
                {{ quote.market.source_name }} · {{ formatOilTime(quote.market.fetched_at) }} 采集
              </text>
              <button class="oil-text-button" role="button" tabindex="0" @click="copyOilSource(quote.market.source_url)">
                复制报价来源
              </button>
            </view>
          </view>

          <view v-else-if="panel === 'history' && snapshot" class="oil-sheet-content">
            <view class="oil-sheet-summary">
              <text class="text-sm font-700">全国调价</text>
              <text v-if="snapshot.national_stale || error" class="oil-muted text-xs">数据待更新</text>
            </view>
            <text v-if="!snapshot.history.length" class="oil-muted block text-sm">暂无调价记录</text>
            <view v-for="item in snapshot.history" :key="item.announced_on" class="oil-list-row">
              <view>
                <view class="flex items-baseline gap-2">
                  <text class="font-700">{{ item.announced_on }}</text>
                  <text :class="['text-xs font-700', outcomeStyles[item.outcome]]">{{ outcomes[item.outcome] }}</text>
                </view>
                <text v-if="item.outcome !== 'unchanged'" class="oil-muted block text-xs">
                  汽油 {{ Math.abs(item.gasoline_yuan_per_ton) }} · 柴油 {{ Math.abs(item.diesel_yuan_per_ton) }} 元/吨
                </text>
              </view>
              <button class="oil-text-button" role="button" tabindex="0" :aria-label="`复制 ${item.announced_on} 调价公告`" @click="copyOilSource(item.source_url)">
                复制公告
              </button>
            </view>
          </view>

          <view v-else-if="panel === 'grades'" class="oil-sheet-content">
            <text class="oil-muted block text-xs">{{ selection?.label }} · 元/升</text>
            <button v-for="item in quotes" :key="item.grade" class="oil-list-row oil-grade-row" role="button" tabindex="0" @click="openCalculator(item.grade)">
              <text class="font-700">{{ fuelName(item.grade) }}</text>
              <view class="oil-event-end">
                <view class="oil-grade-value">
                  <text class="block font-700">{{ formatCents(item.cents_per_liter) }}</text>
                  <text class="oil-muted block text-xs">{{ item.market ? '市场参考' : formatOilChange(item.change_cents_per_liter) }}</text>
                </view>
                <text class="oil-chevron" />
              </view>
            </button>
          </view>

          <view v-else-if="panel === 'pending' && region?.pending" class="oil-sheet-content">
            <view class="oil-sheet-summary">
              <text class="oil-muted text-xs">{{ formatOilTime(region.pending.effective_at) }} 起</text>
              <button class="oil-text-button" role="button" tabindex="0" @click="copyOilSource(region.pending.source_url)">复制公告</button>
            </view>
            <view v-for="item in region.pending.prices" :key="item.grade" class="oil-list-row">
              <text>{{ fuelName(item.grade) }}</text>
              <text class="font-700">{{ formatCents(item.cents_per_liter) }} 元/升</text>
            </view>
          </view>
        </scroll-view>
      </view>
    </view>
  </view>
</template>

<style scoped>
.oil-page {
  --oil-edge: var(--window-bottom, env(safe-area-inset-bottom, 0px));
  --oil-divider: var(--color-fog);
  --oil-action: #214a3e;
  --oil-action-text: #f5fff0;
  --oil-muted: #5a6057;
  --oil-up: #a13725;
  min-height: calc(100vh - var(--window-top, 0px) - var(--window-bottom, 0px));
  padding: 0 32rpx;
}
.oil-page.theme-blue { --oil-muted: #4e657d; --oil-action: #183e72; --oil-up: #af3946; }
.oil-page.theme-dark { --oil-muted: #a5b2b9; --oil-action: #b8e7ce; --oil-action-text: #173d30; --oil-up: var(--color-signal); }
.oil-content { max-width: 680px; padding: 44rpx 0 144rpx; }
.oil-icon { width: 66rpx; height: 66rpx; border-radius: 17rpx; flex: none; }
.oil-title { font-size: 38rpx; line-height: 1.2; }
.oil-muted { color: var(--oil-muted); }
.oil-board, .oil-events {
  margin-top: 26rpx;
  border: 1px solid var(--oil-divider);
  border-radius: 24rpx;
  background: var(--color-surface);
}
.oil-board-status {
  display: flex;
  justify-content: space-between;
  gap: 12rpx;
  padding: 18rpx 24rpx 0;
  color: var(--oil-muted);
  font-size: 23rpx;
}
.oil-stale { color: var(--oil-muted); }
.oil-prices { display: flex; padding: 26rpx 6rpx; }
.oil-price {
  flex: 1;
  min-width: 0;
  padding: 4rpx 0;
  background: transparent;
  color: var(--color-ink);
  line-height: 1.3;
  text-align: center;
}
.oil-price + .oil-price { border-left: 1px solid var(--oil-divider); border-radius: 0; }
.oil-grade { font-size: 24rpx; }
.oil-amount, .oil-total {
  font-size: 54rpx;
  letter-spacing: -0.055em;
  font-variant-numeric: tabular-nums;
}
.oil-delta { font-size: 20rpx; }
.oil-board-footer, .oil-empty { padding: 0 24rpx; min-height: 76rpx; }
.oil-board-footer { border-top: 1px solid var(--oil-divider); }
.oil-event, .oil-list-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  width: 100%;
  min-height: max(44px, 90rpx);
  gap: 16rpx;
  line-height: 1.35;
}
.oil-event {
  padding: 12rpx 24rpx;
  background: transparent;
  color: var(--color-ink);
  font-size: 27rpx;
  text-align: left;
}
.oil-event + .oil-event, .oil-list-row + .oil-list-row {
  border-top: 1px solid var(--oil-divider);
  border-radius: 0;
}
.oil-event-end { display: flex; align-items: center; gap: 13rpx; }
.oil-chevron {
  width: 10rpx;
  height: 10rpx;
  flex: none;
  border-right: 2rpx solid currentColor;
  border-top: 2rpx solid currentColor;
  opacity: 0.62;
  transform: rotate(45deg);
}
.oil-chevron--down { margin-top: -4rpx; transform: rotate(135deg); }
.oil-note { margin: 20rpx 2rpx 0; }
.oil-control, .oil-text-button {
  display: flex;
  align-items: center;
  justify-content: center;
  min-height: 72rpx;
  gap: 12rpx;
  color: var(--color-ink);
  font-size: 24rpx;
  line-height: 1.2;
}
.oil-control {
  padding: 0 18rpx;
  border-radius: 16rpx;
  background: var(--color-subtle);
  white-space: nowrap;
}
.oil-text-button { padding: 0; background: transparent; color: var(--oil-muted); }
.oil-control, .oil-text-button, .oil-price, .oil-event, .oil-grade-row, .oil-fab { margin: 0; }
.oil-control::after, .oil-text-button::after, .oil-price::after, .oil-event::after,
.oil-grade-row::after, .oil-fab::after { border: 0; }
.oil-price:active, .oil-event:active, .oil-grade-row:active { background: var(--color-subtle); }
.oil-price:focus-visible, .oil-event:focus-visible, .oil-fab:focus-visible { outline-offset: -4px; }
.rise { color: var(--oil-up); }
.fall { color: var(--color-moss); }
.oil-fab {
  position: fixed;
  right: max(32rpx, calc((100vw - 680px) / 2));
  bottom: calc(var(--oil-edge) + 28rpx);
  z-index: 8;
  display: flex;
  align-items: center;
  gap: 14rpx;
  min-height: max(44px, 88rpx);
  padding: 0 28rpx;
  border-radius: 100rpx;
  background: var(--oil-action);
  color: var(--oil-action-text);
  box-shadow: 0 10rpx 28rpx var(--color-shadow-soft);
  font-size: 27rpx;
  font-weight: 700;
  line-height: 1;
  transition: transform 140ms cubic-bezier(0.23, 1, 0.32, 1);
}
.oil-fab:active { transform: scale(0.97); }
.oil-fab-icon { display: grid; grid-template-columns: repeat(2, 7rpx); gap: 4rpx; }
.oil-fab-icon view { height: 7rpx; border-radius: 2rpx; background: currentColor; }
.oil-overlay {
  position: fixed;
  z-index: 10;
  top: 0;
  right: 0;
  bottom: var(--window-bottom, 0px);
  left: 0;
  display: flex;
  align-items: flex-end;
  justify-content: center;
}
.oil-backdrop { position: absolute; inset: 0; background: rgba(15, 22, 18, 0.46); }
.oil-sheet {
  position: relative;
  box-sizing: border-box;
  width: 100%;
  max-width: 680px;
  padding: 16rpx 28rpx max(24rpx, env(safe-area-inset-bottom, 0px));
  border-radius: 30rpx 30rpx 0 0;
  outline: none;
  background: var(--color-surface);
  box-shadow: 0 -10rpx 38rpx var(--color-shadow-soft);
  animation: oil-sheet-in 210ms cubic-bezier(0.32, 0.72, 0, 1) both;
}
.oil-sheet-header { min-height: 86rpx; }
.oil-close { min-height: 64rpx; }
.oil-sheet-scroll { width: 100%; max-height: 56vh; }
.oil-sheet-content { padding-top: 12rpx; }
.oil-volume { margin: 20rpx 0; }
.oil-input { gap: 8rpx; }
.oil-estimate { border-top: 1px solid var(--oil-divider); padding-top: 18rpx; }
.oil-market-source { margin-top: 12rpx; }
.oil-sheet-summary { display: flex; align-items: center; justify-content: space-between; gap: 16rpx; margin-bottom: 6rpx; }
.oil-list-row { padding: 8rpx 0; font-size: 26rpx; }
.oil-grade-row { background: transparent; color: var(--color-ink); text-align: left; }
.oil-grade-value { text-align: right; }
@keyframes oil-sheet-in {
  from { opacity: 0; transform: translateY(24rpx); }
  to { opacity: 1; transform: translateY(0); }
}
@media (prefers-reduced-motion: reduce) {
  .oil-fab { transition: none; }
  .oil-fab:active { transform: none; }
  .oil-sheet { animation: none; }
}
</style>
