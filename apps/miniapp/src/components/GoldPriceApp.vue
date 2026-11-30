<script setup lang="ts">
import { computed, onMounted } from "vue";

import GoldAlertForm from "./GoldAlertForm.vue";
import { formatGoldTime, goldMarkets, useDomesticGoldPrices, useGoldPrice } from "../composables/useGoldPrice";
import { useTheme } from "../composables/useTheme";

const { themeClass } = useTheme();
const { quote, loading, error, refresh, copySource } = useGoldPrice();
const { market, quotes, note, loading: domesticLoading, error: domesticError, refresh: refreshDomestic, copyQuoteSource } = useDomesticGoldPrices();

const products = computed(() => market.value === "spot" ? ["国际现货黄金"] : quotes.value.map(row => row.name));
const titles = { spot: "现货报价明细", bank: "银行投资金条", jewelry: "品牌工艺金", recycling: "黄金回收" };
const commonSource = computed(() => {
  const first = quotes.value[0];
  return first && quotes.value.every(row => row.source_url === first.source_url) ? first : null;
});

function refreshMarkets() {
  void refresh();
  void refreshDomestic();
}
onMounted(refreshMarkets);
</script>

<template>
  <view :class="['gold-page', themeClass]">
    <view class="gold-content">
      <view class="spot-card">
        <image class="spot-art" src="/static/gold/bullion.jpg" mode="aspectFill" aria-hidden="true" />
        <view class="spot-shade" />
        <view class="spot-body">
          <view class="spot-top">
            <text class="pair">XAU / CNY</text>
            <button class="refresh" :disabled="loading || domesticLoading" @click="refreshMarkets">
              {{ loading || domesticLoading ? '刷新中' : '刷新行情' }}
            </button>
          </view>
          <text class="spot-title">国际现货黄金</text>
          <view class="price-line">
            <text class="spot-price">{{ quote?.price_per_gram || '—' }}</text>
            <text class="spot-unit">元/克</text>
          </view>
          <text class="spot-time">{{ quote ? formatGoldTime(quote.quoted_at) + ' 北京时间' : loading ? '正在读取报价…' : '暂无现货报价' }}</text>
          <text v-if="quote && (quote.stale || error)" class="cache-flag">缓存报价</text>
        </view>
      </view>
      <text v-if="error" class="notice" role="alert">{{ error }}</text>

      <view class="market-tabs" aria-label="报价分类">
        <button v-for="item in goldMarkets" :key="item.id"
          :class="['market-tab', { active: item.id === market }]"
          :aria-pressed="item.id === market" @click="market = item.id">{{ item.label }}</button>
      </view>

      <GoldAlertForm :title="titles[market]" :market="market" :products="products" />

      <template v-if="market === 'spot'">
        <view v-if="quote" class="quote-sheet">
          <view class="sheet-row">
            <text class="label">每金衡盎司</text>
            <text class="ounce-price"><text class="currency">¥</text>{{ quote.price_per_troy_ounce }}</text>
          </view>
          <view class="sheet-row">
            <text class="label">上次抓取</text>
            <view class="align-right">
              <text class="value">{{ formatGoldTime(quote.fetched_at) }}</text>
              <text class="meta">北京时间</text>
            </view>
          </view>
          <view class="sheet-row">
            <text class="label">数据来源</text>
            <button class="source-button" @click="copySource">{{ quote.source }} · 复制链接</button>
          </view>
        </view>
        <text class="footnote">现货市场参考价。金条、首饰和回收成交价以商家报价为准。</text>
      </template>
      <template v-else>
        <view v-if="quotes.length" class="quote-sheet">
          <view class="table-head">
            <text>{{ market === 'jewelry' ? '品牌 / 报价日期' : '品种 / 报价日期' }}</text>
            <text>参考价（元/克）</text>
          </view>
          <view v-for="row in quotes" :key="row.name" class="sheet-row domestic-row">
            <view class="product">
              <text class="product-name">{{ row.name }}</text>
              <text class="meta">{{ row.quote_date }}{{ row.stale || domesticError ? ' · 缓存报价' : '' }}</text>
            </view>
            <view class="align-right">
              <text class="row-price">{{ row.price_per_gram }}</text>
              <button v-if="!commonSource" class="row-source" :aria-label="row.name + '，复制报价来源'" @click="copyQuoteSource(row)">复制来源</button>
            </view>
          </view>
        </view>
        <text v-else-if="!domesticError" class="notice">{{ domesticLoading ? '正在读取报价…' : '该分类暂未取得有效报价。' }}</text>
        <text v-if="domesticError" class="notice" role="alert">{{ domesticError }}</text>
        <view v-if="quotes.length" class="attribution">
          <text>数据来源 · 汇率表</text>
          <button v-if="commonSource" class="source-button" @click="copyQuoteSource(commonSource)">复制来源链接</button>
        </view>
        <text class="footnote">{{ note }}</text>
      </template>
    </view>
  </view>
</template>

<style scoped>
.gold-page {
  --gold-paper: #f8f5ee;
  --gold-glass-solid: #faf5eb;
  --gold-glass-tint: rgba(255, 248, 231, .73);
  --gold-glass-field: rgba(255, 254, 247, .48);
  --gold-glass-track: rgba(114, 91, 50, .12);
  --gold-surface: #fffcf6;
  --gold-text: #27231e;
  --gold-muted: #70695e;
  --gold-rule: #d9d2c4;
  --gold-accent: #795424;
  --gold-wash: #f0eadc;
  min-height: 100vh;
  padding: 16px 16px 44px;
  background: var(--gold-paper);
  color: var(--gold-text);
}
.gold-page.theme-dark {
  --gold-glass-solid: #312e29;
  --gold-glass-tint: rgba(41, 38, 33, .86);
  --gold-glass-field: rgba(30, 29, 27, .54);
  --gold-glass-track: rgba(222, 199, 157, .13);
  --gold-paper: #191917;
  --gold-surface: #22221f;
  --gold-text: #f6f0e4;
  --gold-muted: #c0b8a8;
  --gold-rule: #49463e;
  --gold-accent: #edc780;
  --gold-wash: #343025;
}
.gold-page.theme-blue {
  --gold-glass-solid: #eef3f6;
  --gold-glass-tint: rgba(229, 240, 247, .79);
  --gold-glass-field: rgba(250, 253, 255, .52);
  --gold-glass-track: rgba(66, 91, 116, .12);
  --gold-paper: #eff3f5;
  --gold-surface: #fbfcfc;
  --gold-text: #202d36;
  --gold-muted: #586875;
  --gold-rule: #c9d4da;
  --gold-wash: #e6eced;
}
.gold-content { max-width: 620px; margin: 0 auto; }
.spot-card { position: relative; overflow: hidden; border-radius: 16px; background: #15130f; color: #fff9ec; }
.spot-art, .spot-shade { position: absolute; inset: 0; width: 100%; height: 100%; }
.spot-shade { background: linear-gradient(90deg, rgba(14,13,11,.64), rgba(14,13,11,.28) 55%, transparent 82%); }
.spot-body { position: relative; padding: 18px 20px 22px; }
.spot-top, .sheet-row, .table-head, .attribution { display: flex; align-items: center; justify-content: space-between; gap: 10px; }
.pair { color: #ead2a2; font-size: 11px; font-weight: 650; letter-spacing: .18em; }
.refresh, .market-tab, .source-button, .row-source { margin: 0; padding: 0; border: 0; border-radius: 0; background: transparent; }
.refresh::after, .market-tab::after, .source-button::after, .row-source::after { border: 0; }
.refresh { color: #f7e9cc; border-radius: 18px; padding: 2px 12px; background: #2f291fe6; border: 1px solid #796747; font-size: 11px; line-height: 26px; }
.spot-title { display: block; margin-top: 18px; font-family: "Songti SC", "STSong", serif; font-size: 22px; letter-spacing: .05em; }
.price-line { display: flex; align-items: baseline; gap: 8px; margin: 4px 0 14px; }
.spot-price, .row-price, .ounce-price { font-family: Georgia, "Times New Roman", serif; font-variant-numeric: lining-nums tabular-nums; }
.spot-price { font-size: clamp(42px, 13vw, 62px); letter-spacing: -.045em; line-height: 1.1; }
.spot-unit { font-size: 12px; color: #eadaba; }
.spot-time { font-size: 11px; color: #e1d6bd; }
.cache-flag { display: inline-block; margin-left: 6px; color: #ffe5a5; font-size: 10px; }
.market-tabs { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); border-bottom: 1px solid var(--gold-rule); margin-top: 12px; }
.market-tab { position: relative; width: 100%; padding: 15px 0; color: var(--gold-muted); font-size: 13px; line-height: 20px; }
.market-tab.active { font-weight: 700; color: var(--gold-text); }
.market-tab.active::before { content: ""; position: absolute; bottom: 0; left: 28%; right: 28%; height: 3px; background: var(--gold-accent); border-radius: 2px; }
.quote-sheet { padding: 0 16px; border: 1px solid var(--gold-rule); border-radius: 12px; background: var(--gold-surface); }
.sheet-row { min-height: 60px; padding: 12px 0; }
.sheet-row + .sheet-row, .table-head + .sheet-row { border-top: 1px solid var(--gold-rule); }
.label, .product-name { font-size: 14px; line-height: 1.5; }
.align-right { text-align: right; }
.value { font-size: 13px; font-variant-numeric: tabular-nums; }
.ounce-price { font-size: 26px; letter-spacing: -.04em; }
.currency { margin-right: 3px; font-size: 17px; }
.source-button, .row-source { color: var(--gold-accent); line-height: 32px; font-size: 12px; }
.table-head { padding: 12px 0; color: var(--gold-muted); font-size: 11px; }
.product { flex: 1; min-width: 0; }
.product-name { font-weight: 620; }
.meta { display: block; margin-top: 4px; color: var(--gold-muted); font-size: 11px; }
.row-price { font-size: 26px; line-height: 1.15; }
.row-source { margin-left: auto; font-size: 11px; line-height: 24px; }
.footnote, .attribution, .notice { color: var(--gold-muted); font-size: 12px; line-height: 1.65; }
.footnote, .notice { display: block; margin: 14px 2px 0; }
.attribution { margin: 8px 2px 0; }
.attribution + .footnote { margin-top: 2px; }
</style>
