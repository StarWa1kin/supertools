<script setup lang="ts">
import {
  onHide,
  onShareAppMessage,
  onShareTimeline,
  onShow,
} from "@dcloudio/uni-app";
import { ref } from "vue";

import CodexWatchApp from "../../components/CodexWatchApp.vue";
import BorderWatermarkApp from "../../components/BorderWatermarkApp.vue";
import GoldPriceApp from "../../components/GoldPriceApp.vue";
import HandBannerApp from "../../components/HandBannerApp.vue";
import OilPriceApp from "../../components/OilPriceApp.vue";
import VideoParserApp from "../../components/VideoParserApp.vue";
import { createPageShare } from "../../composables/usePageShare";
import { usePrimaryApp } from "../../composables/usePrimaryApp";

const { primaryApp, refreshPrimaryApp } = usePrimaryApp();
const oilPriceApp = ref<InstanceType<typeof OilPriceApp> | null>(null);

const pageShare = createPageShare({
  title: () => `${primaryApp.value.name}｜奇思妙箱`,
  path: "/pages/index/index",
});
onShareAppMessage(pageShare.shareAppMessage);
onShareTimeline(pageShare.shareTimeline);
onShow(pageShare.showShareMenu);

function refreshHome() {
  refreshPrimaryApp();
  uni.setNavigationBarTitle({ title: primaryApp.value.name });
  if (primaryApp.value.id === "oil-price") void oilPriceApp.value?.refresh();
}

refreshPrimaryApp();
onShow(refreshHome);
onHide(() => oilPriceApp.value?.closePanel(false));
</script>

<template>
  <CodexWatchApp v-if="primaryApp.id === 'codex-watch'" />
  <VideoParserApp v-else-if="primaryApp.id === 'video-parser'" />
  <HandBannerApp v-else-if="primaryApp.id === 'hand-banner'" />
  <BorderWatermarkApp v-else-if="primaryApp.id === 'border-watermark'" />
  <GoldPriceApp v-else-if="primaryApp.id === 'gold-price'" />
  <OilPriceApp v-else-if="primaryApp.id === 'oil-price'" ref="oilPriceApp" />
</template>
