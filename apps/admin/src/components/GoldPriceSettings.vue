<script setup lang="ts">
import { ElMessage } from "element-plus";
import { onMounted } from "vue";

import {
  MAX_FETCH_INTERVAL,
  MIN_FETCH_INTERVAL,
  useGoldPriceConfig,
} from "../composables/useGoldPriceConfig";

const props = defineProps<{ token: string }>();
const emit = defineEmits<{ sessionExpired: [] }>();
const { interval, savedInterval, loading, saving, error, canSave, load, save } = useGoldPriceConfig(
  () => props.token,
  () => emit("sessionExpired"),
);

onMounted(load);

async function submit() {
  if (await save()) ElMessage.success("金价抓取频率已更新");
}
</script>

<template>
  <section class="workspace-section" v-loading="loading">
    <div class="panel-surface config-panel">
      <h2 class="section-title">金价抓取频率</h2>
      <p class="section-copy">设置国际现货、银行投资金条、品牌工艺金和回收报价的抓取间隔。</p>
      <el-alert v-if="error" :title="error" type="error" :closable="false" show-icon />
      <el-form v-if="savedInterval !== undefined" label-position="top" @submit.prevent="submit">
        <el-form-item label="抓取间隔（秒）">
          <el-input-number
            v-model="interval"
            :min="MIN_FETCH_INTERVAL"
            :max="MAX_FETCH_INTERVAL"
            :precision="0"
            :disabled="saving"
          />
          <p class="field-help">可设置 30 至 86400 秒，保存后立即按新间隔调度。</p>
        </el-form-item>
        <el-button type="primary" native-type="submit" :disabled="!canSave" :loading="saving">保存频率</el-button>
      </el-form>
      <el-button v-else-if="error" @click="load">重新读取</el-button>
    </div>
  </section>
</template>
