<script setup lang="ts">
import { onShareAppMessage, onShareTimeline, onShow } from "@dcloudio/uni-app";

import GoldPriceApp from "../../components/GoldPriceApp.vue";
import { createPageShare } from "../../composables/usePageShare";

const pageShare = createPageShare({
  title: "今日金价｜奇思妙箱",
  path: "/pages/gold-price/index",
});
onShareAppMessage(pageShare.shareAppMessage);
onShareTimeline(pageShare.shareTimeline);
onShow(pageShare.showShareMenu);
</script>

<template>
  <GoldPriceApp />
</template>
