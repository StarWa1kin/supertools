<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, ref, watch } from "vue";
import type { GoldMarket } from "../api/goldPrice";
import { useGoldAlert } from "../composables/useGoldAlert";

const props = defineProps<{ title: string; market: GoldMarket; products: string[] }>();
const open = ref(false);
const directions = ["below", "above"] as const;
const selected = ref("");
const product = computed(() => props.products.includes(selected.value) ? selected.value : props.products[0] || "");
const { target, direction, message, busy, available, prepare, subscribe } = useGoldAlert();

// #ifdef H5
const dialog = ref<HTMLDialogElement>();
let previousOverflow: string | undefined;
function unlockPage() {
  if (previousOverflow === undefined) return;
  document.documentElement.style.overflow = previousOverflow;
  previousOverflow = undefined;
}
onBeforeUnmount(unlockPage);
// #endif

async function show() {
  if (open.value || busy.value) return;
  open.value = true;
  void prepare();
  // #ifdef H5
  await nextTick();
  if (!open.value || !dialog.value) return;
  dialog.value.showModal();
  previousOverflow = document.documentElement.style.overflow;
  document.documentElement.style.overflow = "hidden";
  // #endif
}

function dismiss() {
  // #ifdef H5
  dialog.value?.close();
  unlockPage();
  // #endif
  open.value = false;
}

watch(() => props.market, () => {
  dismiss();
  selected.value = "";
  target.value = "";
});

function choose(event: { detail: { value: string | number } }) {
  selected.value = props.products[Number(event.detail.value)] || "";
  message.value = "";
}

function setDirection(value: typeof directions[number]) {
  direction.value = value;
  message.value = "";
}
</script>

<template>
  <view class="section">
    <view class="section-head">
      <text class="section-title">{{ title }}</text>
      <button class="alert-toggle" aria-haspopup="dialog" :aria-expanded="open" :disabled="busy" @click="show">
        <text class="bell" aria-hidden="true" />到价提醒
      </button>
    </view>
    <!-- #ifdef H5 -->
    <dialog v-if="open" ref="dialog" class="dialog-host" aria-label="金价到价提醒" @cancel.prevent="dismiss">
    <!-- #endif -->
    <view v-if="open" class="modal-layer">
      <view class="scrim" aria-hidden="true" @click="dismiss" @touchmove.stop.prevent />
      <view class="glass-panel" aria-role="dialog">
        <view class="modal-head">
          <view class="modal-title">
            <view class="bell-medallion" aria-hidden="true"><text class="bell" /></view>
            <text>金价到价提醒</text>
          </view>
          <button class="close" aria-label="关闭提醒设置" @click="dismiss">×</button>
        </view>
        <scroll-view scroll-y class="modal-scroll" @touchmove.stop>
          <view class="form-content">
            <text class="field-label">提醒品种</text>
            <!-- #ifdef H5 -->
            <select v-model="selected" class="product-field native-select" aria-label="提醒品种"
              :disabled="busy || products.length < 2" @change="message = ''">
              <option v-if="!selected" value="" hidden>{{ product || '等待行情列表' }}</option>
              <option v-for="name in products" :key="name" :value="name">{{ name }}</option>
            </select>
            <!-- #endif -->
            <!-- #ifndef H5 -->
            <picker :range="products" :value="products.indexOf(product)" :disabled="busy || products.length < 2" @change="choose">
              <view class="product-field">
                <text>{{ product || '等待行情列表' }}</text><text v-if="products.length > 1" aria-hidden="true">⌄</text>
              </view>
            </picker>
            <!-- #endif -->
            <view class="direction">
              <button v-for="item in directions" :key="item" :disabled="busy" :aria-pressed="direction === item"
                :class="['direction-button', { chosen: direction === item }]" @click="setDirection(item)">
                {{ item === 'above' ? '达到或高于' : '达到或低于' }}
              </button>
            </view>
            <text class="field-label">目标价</text>
            <view class="amount-field">
              <text class="yen">¥</text>
              <input v-model="target" :disabled="busy" class="amount-input" type="digit" maxlength="12"
                placeholder="输入金额" :cursor-spacing="24" aria-label="目标价，人民币元每克" />
              <text class="unit">元/克</text>
            </view>
            <text class="help">满足条件后微信提醒一次。再次订阅同品种、同方向会更新目标价。</text>
            <text v-if="message" class="feedback" role="status">{{ message }}</text>
            <button class="subscribe" :disabled="!available || !product" :loading="busy" @click="subscribe(market, product)">授权并订阅</button>
          </view>
        </scroll-view>
      </view>
    </view>
    <!-- #ifdef H5 -->
    </dialog>
    <!-- #endif -->
  </view>
</template>

<style scoped>
.section { margin: 23px 0 13px; color: var(--gold-text); }
.section-head, .alert-toggle, .product-field, .amount-field, .direction, .modal-title, .modal-head {
  display: flex; align-items: center;
}
.section-head, .modal-head, .product-field { justify-content: space-between; gap: 10px; }
.section-title { font-family: "Songti SC", "STSong", serif; font-size: 22px; font-weight: 650; letter-spacing: .035em; }
.alert-toggle, .close, .direction-button, .subscribe { margin: 0; border: 0; }
.alert-toggle::after, .close::after, .direction-button::after, .subscribe::after { border: 0; }
.alert-toggle { gap: 7px; padding: 0 12px; border-radius: 18px; background: var(--gold-wash); color: var(--gold-accent); font-size: 12px; line-height: 36px; }
.bell { position: relative; width: 11px; height: 11px; border: 1.5px solid currentColor; border-radius: 7px 7px 2px 2px; }
.bell::after { content: ""; position: absolute; left: 2px; right: 2px; bottom: -4px; height: 2px; border-radius: 50%; background: currentColor; }

/* #ifdef H5 */
.dialog-host { position: fixed; inset: 0; width: 100%; height: 100%; max-width: none; max-height: none; margin: 0; padding: 0; border: 0; background: transparent; overflow: hidden; color: inherit; }
.dialog-host::backdrop { background: transparent; }
/* #endif */
.modal-layer {
  position: fixed; inset: 0; z-index: 900; display: flex; align-items: center; justify-content: center;
  padding: max(16px, env(safe-area-inset-top)) 16px max(16px, env(safe-area-inset-bottom));
}
.scrim { position: absolute; inset: 0; background: rgba(24, 21, 18, .38); touch-action: none; animation: glass-fade 160ms ease-out; }
.glass-panel {
  position: relative; display: flex; flex-direction: column; width: 100%; max-width: 408px; max-height: 100%;
  overflow: hidden; border-radius: 28px; color: var(--gold-text);
  background: linear-gradient(150deg, rgba(255,255,255,.24), transparent 33%, rgba(236,200,141,.12) 89%), var(--gold-glass-solid);
  border: 1px solid rgba(255,255,255,.78);
  box-shadow: inset 0 1px 1px rgba(255,255,255,.85), inset 0 -2px 4px rgba(226,200,161,.36), 0 18px 58px rgba(15,13,10,.28);
  animation: glass-appear 190ms cubic-bezier(.2,.8,.2,1);
}
@supports ((backdrop-filter: blur(1px)) or (-webkit-backdrop-filter: blur(1px))) {
  .glass-panel {
    background-color: var(--gold-glass-tint);
    -webkit-backdrop-filter: blur(23px) saturate(145%);
    backdrop-filter: blur(23px) saturate(145%);
  }
}
.modal-head { flex: none; padding: 18px 14px 12px 20px; }
.modal-title { gap: 10px; font-family: "Songti SC", "STSong", serif; font-size: 22px; font-weight: 650; }
.bell-medallion {
  display: flex; align-items: center; justify-content: center; width: 34px; height: 34px; border-radius: 50%;
  color: var(--gold-accent); background: linear-gradient(135deg,#fff8,#e8bd6629); box-shadow: inset 0 0 0 1px #fff6;
}
.close { width: 44px; height: 44px; padding: 0; font: 25px/44px sans-serif; border-radius: 50%; background: transparent; color: var(--gold-text); }
.close:active { background: var(--gold-wash); }
.modal-scroll { min-height: 0; overflow-y: auto; overscroll-behavior: contain; }
.form-content { padding: 0 20px 22px; }
.field-label, .unit, .help, .feedback { font-size: 12px; line-height: 1.6; }
.field-label { display: block; margin-bottom: 5px; font-weight: 600; }
.unit, .help { color: var(--gold-muted); }
.product-field, .amount-field {
  width: 100%; box-sizing: border-box; border-radius: 13px; padding: 0 13px;
  border: 1px solid var(--gold-rule); background: var(--gold-glass-field);
}
.product-field { min-height: 44px; font-size: 15px; font-weight: 600; }
.native-select { display: block; color: var(--gold-text); font-family: inherit; opacity: 1; }
.direction { gap: 4px; margin: 15px 0; padding: 4px; border-radius: 24px; background: var(--gold-glass-track); }
.direction-button { flex: 1; padding: 0 4px; border-radius: 20px; background: transparent; color: var(--gold-text); font-size: 13px; line-height: 38px; }
.direction-button.chosen { background: var(--gold-glass-solid); font-weight: 650; box-shadow: inset 0 1px 1px #fff7, 0 1px 4px #0002; }
.amount-field { gap: 8px; min-height: 54px; }
.amount-field:focus-within { border-color: var(--gold-accent); }
.yen { font-size: 24px; font-family: Georgia, serif; }
.amount-input { flex: 1; min-width: 0; height: 46px; color: var(--gold-text); font-size: 22px; }
.help, .feedback { display: block; margin-top: 10px; }
.feedback { color: var(--gold-accent); }
.subscribe { width: 100%; margin-top: 16px; border-radius: 24px; background: var(--gold-text); color: var(--gold-paper); font-size: 15px; line-height: 46px; }
.subscribe[disabled] { background: var(--gold-glass-track); color: var(--gold-muted); }
@keyframes glass-appear { from { opacity: 0; transform: translateY(8px) scale(.985); } to { opacity: 1; transform: none; } }
@keyframes glass-fade { from { opacity: 0; } to { opacity: 1; } }
@media (prefers-reduced-motion: reduce) { .scrim, .glass-panel { animation: none; } }
@media (prefers-reduced-transparency: reduce), (prefers-contrast: more) {
  .glass-panel { background: var(--gold-glass-solid); -webkit-backdrop-filter: none; backdrop-filter: none; border-color: var(--gold-rule); }
}
</style>
