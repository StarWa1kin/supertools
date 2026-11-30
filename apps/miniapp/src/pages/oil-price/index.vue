<script setup lang="ts">
import { onHide, onShareAppMessage, onShareTimeline, onShow } from "@dcloudio/uni-app";
import { ref } from "vue";

import OilPriceApp from "../../components/OilPriceApp.vue";
import { createPageShare } from "../../composables/usePageShare";
import { usePrimaryApp } from "../../composables/usePrimaryApp";

const app = ref<InstanceType<typeof OilPriceApp> | null>(null);
const { primaryAppId, refreshPrimaryApp, setPrimaryApp } = usePrimaryApp();
const pageShare = createPageShare({
  title: "今日油价｜奇思妙箱",
  path: "/pages/oil-price/index",
});
onShareAppMessage(pageShare.shareAppMessage);
onShareTimeline(pageShare.shareTimeline);
onShow(() => {
  pageShare.showShareMenu();
  refreshPrimaryApp();
  void app.value?.refresh();
});
onHide(() => app.value?.closePanel(false));

function makeHome() {
  if (setPrimaryApp("oil-price")) uni.switchTab({ url: "/pages/index/index" });
}
</script>

<template>
  <OilPriceApp ref="app" :can-set-home="primaryAppId !== 'oil-price'" @set-home="makeHome" />
</template>
