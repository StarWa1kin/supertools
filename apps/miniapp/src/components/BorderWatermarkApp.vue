<script setup lang="ts">
import { computed, getCurrentInstance, nextTick, onMounted, onUnmounted, ref, watch } from "vue";

import {
  MAX_FRAME_EDGE, MAX_FRAME_PHOTOS, resolvePhotoFields, sanitizeBorderWatermarkSettings, useBorderWatermark, type PhotoField,
} from "../composables/borderWatermark";
import { drawFrame, getFrameCanvas, storeFrameLogo, type FrameCanvas, type FrameFileType } from "../composables/frameCanvas";
import { createFrameComposition, type FramePhoto } from "../composables/frameComposition";
import { useFrameExport } from "../composables/useFrameExport";
import { describeFrameError, pickFrameImages, useFramePhotos } from "../composables/useFramePhotos";
import { useTheme } from "../composables/useTheme";
import { brandLogoPacks, framePresets, type BrandLogoId, type FramePreset, type TemplateGroup } from "../config/borderWatermark";
import { ensurePrivacyAuthorization } from "../utils/privacy";

type EditorTab = "templates" | "frame" | "mark" | "metadata";
type Collection = "all" | TemplateGroup | "favorites" | "personal";
type RangeField = "framePercent" | "cornerRadius" | "textScale" | "opacity";
type ColorField = "frameColor" | "textColor";
type SliderEvent = { detail: { value: number } };

const demoPath = "/static/frame-demo.jpg";
const demo: FramePhoto = {
  path: demoPath, width: 960, height: 640, make: "FUJIFILM",
  fields: resolvePhotoFields({
    model: "X-T5", capturedAt: "2026.10.18 17:42", focalLength: "35mm",
    aperture: "f/5.6", shutter: "1/250", iso: "ISO400",
  }, {}),
};

const tabs: { id: EditorTab; name: string }[] = [
  { id: "templates", name: "模板" }, { id: "frame", name: "边框" },
  { id: "mark", name: "水印" }, { id: "metadata", name: "参数" },
];
const collections: { id: Collection; name: string }[] = [
  { id: "all", name: "全部" }, { id: "camera", name: "相机" }, { id: "frames", name: "相框" },
  { id: "creative", name: "创意" }, { id: "favorites", name: "收藏" }, { id: "personal", name: "我的模板" },
];
const frameRanges: { key: RangeField; label: string; min: number; max: number; unit: string }[] = [
  { key: "framePercent", label: "留白宽度", min: 0, max: 18, unit: "%" },
  { key: "cornerRadius", label: "照片圆角", min: 0, max: 40, unit: "" },
];
const markRanges: { key: RangeField; label: string; min: number; max: number; unit: string }[] = [
  { key: "textScale", label: "文字大小", min: 70, max: 150, unit: "%" },
  { key: "opacity", label: "叠印不透明度", min: 5, max: 100, unit: "%" },
];
const colors = ["#ffffff", "#f5ebd7", "#d5d9d1", "#20231f", "#292332", "#714c36"];
const fontOptions = [{ id: "sans", name: "无衬线" }, { id: "serif", name: "衬线" }, { id: "mono", name: "等宽" }] as const;
const photoInputs: { key: PhotoField; label: string; max: number }[] = [
  { key: "model", label: "设备型号", max: 40 }, { key: "capturedAt", label: "拍摄时间", max: 24 },
  { key: "focalLength", label: "焦距", max: 12 }, { key: "aperture", label: "光圈", max: 12 },
  { key: "shutter", label: "快门", max: 12 }, { key: "iso", label: "感光度", max: 12 },
  { key: "location", label: "拍摄坐标", max: 48 },
];
const fieldToggles = [
  { key: "showModel", label: "设备型号" }, { key: "showDate", label: "拍摄时间" },
  { key: "showParameters", label: "曝光参数" }, { key: "showLocation", label: "拍摄坐标" },
] as const;

const { themeClass } = useTheme();
const { settings, preset, library, restore, save, applyPreset, toggleFavorite, saveTemplate, applyTemplate, removeTemplate } = useBorderWatermark();
const { photos, selectedId, current, fields, picking, ready, choosePhotos, toFramePhoto, removePhoto, updatePhotoField, resetPhotoFields } = useFramePhotos();

const component = getCurrentInstance();
const proxy = component?.proxy ?? undefined;
const previewId = "watermark-preview-" + component?.uid;
const exportId = "watermark-export-" + component?.uid;
const { exporting, exportFrames } = useFrameExport(exportId, proxy);
const activeTab = ref<EditorTab>("templates");
const collection = ref<Collection>("all");
const previewFailed = ref(false);
const exportOpen = ref(false);
const format = ref<FrameFileType>("jpg");
const edge = ref(MAX_FRAME_EDGE);
const customLogoBusy = ref(false);
const templateName = ref("");
const system = uni.getSystemInfoSync();
const viewportWidth = ref(system.windowWidth);
const viewportHeight = ref(system.windowHeight);

const currentIndex = computed(() => photos.value.findIndex((photo) => photo.id === selectedId.value) + 1);
const photoAlbum = computed(() => photos.value.map(toFramePhoto));
const sourcePhoto = computed(() => current.value ? toFramePhoto(current.value) : demo);
const isCollage = computed(() => preset.value.layout === "collage" && photos.value.length > 1);
const photoCount = computed(() => photos.value.length);
const demoSettings = computed(() => current.value ? settings : {
  ...settings,
  title: settings.title || (preset.value.layout === "editorial" ? "海岸漫游" : ""),
  signature: settings.signature || (preset.value.layout === "card" || preset.value.layout === "overlay" ? "COASTAL NOTES" : ""),
});
const preview = computed(() => createFrameComposition(sourcePhoto.value, current.value ? photoAlbum.value : [demo, demo, demo], sanitizeBorderWatermarkSettings(demoSettings.value), 1200));
const previewSize = computed(() => {
  const maxWidth = Math.max(60, Math.min(732, viewportWidth.value - 56));
  const maxHeight = Math.max(160, Math.min(450, viewportHeight.value * 0.54));
  const scale = Math.min(maxWidth / preview.value.width, maxHeight / preview.value.height);
  return { width: Math.round(preview.value.width * scale) + "px", height: Math.round(preview.value.height * scale) + "px" };
});
const availablePresets = computed(() => framePresets.filter((item) => {
  if (collection.value === "all") return true;
  if (collection.value === "favorites") return library.favorites.includes(item.id);
  return item.group === collection.value;
}));
const metadataStatus = computed(() => {
  switch (current.value?.metadataStatus) {
    case "reading": return "正在读取拍摄信息…";
    case "found": return "已读取原图拍摄信息，可逐张修改。";
    case "empty": return "这张照片没有可读取的拍摄信息，可以手动填写。";
    case "error": return "拍摄信息读取失败，可以手动填写。";
    default: return "选入照片后可自动读取和修改拍摄信息。";
  }
});
const markMode = computed(() => settings.brandMode === "manual" ? settings.brandId : settings.brandMode);

let previewCanvas: Promise<FrameCanvas> | undefined;
let paintRevision = 0;
let resizeListening = false;
let mounted = false;

async function paintPreview() {
  if (!mounted) return;
  const revision = ++paintRevision;
  const composition = preview.value;
  const isCurrent = () => revision === paintRevision;
  try {
    await nextTick();
    previewCanvas ??= getFrameCanvas(previewId, proxy).catch(async () => {
      await new Promise((resolve) => setTimeout(resolve, 90));
      return getFrameCanvas(previewId, proxy);
    });
    await drawFrame(await previewCanvas, composition, isCurrent);
    if (isCurrent()) previewFailed.value = false;
  } catch {
    if (isCurrent()) {
      previewFailed.value = true;
      previewCanvas = undefined;
    }
  }
}

function onResize(event: { size: { windowWidth: number; windowHeight: number } }) {
  viewportWidth.value = event.size.windowWidth;
  viewportHeight.value = event.size.windowHeight;
}

onMounted(() => {
  mounted = true;
  restore();
  void paintPreview();
  if (typeof uni.onWindowResize === "function") {
    uni.onWindowResize(onResize);
    resizeListening = true;
  }
});
onUnmounted(() => {
  mounted = false;
  paintRevision += 1;
  if (resizeListening && typeof uni.offWindowResize === "function") uni.offWindowResize(onResize);
});
watch(preview, paintPreview, { flush: "post" });

function selectPreset(id: FramePreset["id"]) {
  if (settings.presetId !== id) applyPreset(id);
}

function updateRange(field: RangeField, event: SliderEvent, commit = false) {
  settings[field] = event.detail.value;
  if (commit) save();
}

function editPhotoField(field: PhotoField, event: unknown) {
  const value = (event as { detail?: { value?: unknown } }).detail?.value;
  if (typeof value === "string") updatePhotoField(field, value);
}

function setColor(field: ColorField, color: string) {
  settings[field] = color;
  save();
}

function setBrandMode(mode: "auto" | "hidden" | "image" | BrandLogoId) {
  if (mode === "auto" || mode === "hidden" || mode === "image") settings.brandMode = mode;
  else {
    settings.brandMode = "manual";
    settings.brandId = mode;
  }
  save();
}

async function chooseLogo() {
  if (customLogoBusy.value || picking.value) return;
  customLogoBusy.value = true;
  try {
    // #ifdef MP-WEIXIN
    await ensurePrivacyAuthorization();
    // #endif
    const [file] = await pickFrameImages(1, true);
    if (!file) return;
    settings.logoPath = await storeFrameLogo(file.tempFilePath, file.size);
    setBrandMode("image");
  } catch (error) {
    const message = describeFrameError(error);
    if (!/cancel/i.test(message)) uni.showToast({ title: message.includes("2 MB") ? message : "无法导入这张标识图片", icon: "none" });
  } finally {
    customLogoBusy.value = false;
  }
}

function saveNamedTemplate() {
  if (!templateName.value.trim()) return;
  if (!saveTemplate(templateName.value)) {
    uni.showToast({ title: "最多保存 12 个模板", icon: "none" });
    return;
  }
  templateName.value = "";
  uni.showToast({ title: "模板已保存", icon: "success" });
}

function deleteTemplate(id: string, name: string) {
  uni.showModal({
    title: "删除模板", content: "要删除「" + name + "」吗？",
    success: ({ confirm }) => { if (confirm) removeTemplate(id); },
  });
}

function toggleExport() {
  if (!photoCount.value) {
    void choosePhotos();
    return;
  }
  exportOpen.value = !exportOpen.value;
}

async function runExport(all = false) {
  if (!current.value || !ready.value) return;
  const album = photoAlbum.value;
  const targets = all && !isCollage.value ? album : [sourcePhoto.value];
  if (await exportFrames(targets, album, settings, format.value, edge.value)) exportOpen.value = false;
}

watch(photoCount, (count) => { if (!count) exportOpen.value = false; });
</script>

<template>
  <view :class="['frame-editor', themeClass]">
    <view class="editor-shell">
      <view class="editor-header">
        <text class="editor-subtitle">给照片加上边框、署名和拍摄信息</text>
        <button class="primary-button header-action" :disabled="exporting || picking || customLogoBusy" @click="toggleExport">
          {{ photos.length ? '导出' : '选择照片' }}
        </button>
      </view>

      <view v-if="exportOpen" class="export-panel">
        <view class="section-heading">
          <text class="section-title">{{ isCollage ? '导出拼图' : '导出照片' }}</text>
          <button class="text-button" @click="exportOpen = false">收起</button>
        </view>
        <view class="option-row">
          <text>格式</text>
          <view class="pills">
            <button :class="['pill', { 'pill-on': format === 'jpg' }]" @click="format = 'jpg'">JPG</button>
            <button :class="['pill', { 'pill-on': format === 'png' }]" @click="format = 'png'">PNG</button>
          </view>
        </view>
        <view class="option-row">
          <text>长边上限</text>
          <view class="pills">
            <button :class="['pill', { 'pill-on': edge === MAX_FRAME_EDGE }]" @click="edge = MAX_FRAME_EDGE">4096 像素</button>
            <button :class="['pill', { 'pill-on': edge === 2048 }]" @click="edge = 2048">2048 像素</button>
          </view>
        </view>
        <view class="export-actions">
          <button :class="photoCount > 1 && !isCollage ? 'secondary-button' : 'primary-button'" :disabled="exporting || !ready" @click="runExport()">
            {{ isCollage ? '保存拼图' : photoCount === 1 ? '保存照片' : '仅当前照片' }}
          </button>
          <button v-if="photoCount > 1 && !isCollage" class="primary-button" :disabled="exporting || !ready" @click="runExport(true)">全部 {{ photoCount }} 张</button>
        </view>
      </view>

      <view class="stage">
        <view class="stage-heading">
          <text>{{ current ? '实时预览' : '示例预览' }}</text>
          <text>{{ current ? (isCollage ? (photoCount + ' 张拼图') : (currentIndex + ' / ' + photoCount)) : preset.name }}</text>
        </view>
        <view class="stage-body">
          <!-- #ifdef MP-WEIXIN -->
          <canvas :id="previewId" type="2d" :style="previewSize" class="preview-canvas" aria-label="边框水印预览" />
          <!-- #endif -->
          <!-- #ifdef H5 -->
          <view :id="previewId" :style="previewSize" class="preview-canvas" role="img" aria-label="边框水印预览" />
          <!-- #endif -->
          <view v-if="previewFailed" class="preview-warning">
            <text>暂时无法绘制预览</text>
            <button class="text-button" @click="paintPreview">重试</button>
          </view>
        </view>
        <view v-if="!current" class="stage-footer">
          <text>最多支持 {{ MAX_FRAME_PHOTOS }} 张照片 · 在本机处理</text>
        </view>
      </view>

      <scroll-view v-if="photos.length" class="photo-strip" scroll-x>
        <view class="photo-strip-inner">
          <view v-for="(photo, index) in photos" :key="photo.id" class="photo-item">
            <button :class="['photo-thumb', { 'photo-selected': photo.id === selectedId }]" :aria-label="'选择照片 ' + (index + 1)" @click="selectedId = photo.id">
              <image :src="photo.path" mode="aspectFill" />
            </button>
            <button class="photo-remove" :aria-label="'移除照片 ' + (index + 1)" :disabled="exporting" @click="removePhoto(photo.id)">×</button>
          </view>
          <button v-if="photoCount < MAX_FRAME_PHOTOS" class="photo-add" aria-label="添加照片" :disabled="picking || customLogoBusy || exporting" @click="choosePhotos">＋</button>
        </view>
      </scroll-view>

      <view class="workspace">
        <view class="editor-tabs">
          <button v-for="tab in tabs" :key="tab.id" :class="['tab-button', { 'tab-on': activeTab === tab.id }]" :aria-pressed="activeTab === tab.id" @click="activeTab = tab.id">{{ tab.name }}</button>
        </view>

        <view v-if="activeTab === 'templates'" class="panel">
          <scroll-view class="collection-strip" scroll-x>
            <view class="pills collection-pills">
              <button v-for="item in collections" :key="item.id" :class="['pill', { 'pill-on': collection === item.id }]" :aria-pressed="collection === item.id" @click="collection = item.id">{{ item.name }}</button>
            </view>
          </scroll-view>

          <view v-if="collection === 'personal'" class="personal-templates">
            <view class="template-form">
              <input v-model="templateName" aria-label="模板名称" maxlength="24" placeholder="给当前样式取个名字" confirm-type="done" @confirm="saveNamedTemplate" />
              <button class="primary-button" :disabled="!templateName.trim()" @click="saveNamedTemplate">保存</button>
            </view>
            <text v-if="!library.templates.length" class="helper">保存当前边框、水印和文字设置，下次可直接套用。</text>
            <view v-for="item in library.templates" :key="item.id" class="saved-template">
              <button class="saved-template-name" @click="applyTemplate(item)">{{ item.name }}</button>
              <button class="text-button" @click="deleteTemplate(item.id, item.name)">删除</button>
            </view>
          </view>
          <text v-else-if="!availablePresets.length" class="helper empty-collection">点击模板右上角的星标，即可加入收藏。</text>
          <view v-else class="template-grid">
            <view v-for="item in availablePresets" :key="item.id" class="template-item">
              <button :class="['template-card', { 'template-on': settings.presetId === item.id }]" :aria-pressed="settings.presetId === item.id" @click="selectPreset(item.id)">
                <view :class="['template-art', 'art-' + item.layout]" :style="{ backgroundColor: item.background, color: item.foreground }">
                  <image :src="demoPath" mode="aspectFill" />
                  <image v-if="item.layout === 'collage'" :src="demoPath" mode="aspectFill" />
                  <view v-if="item.layout !== 'plain'" class="template-lines"><view /><view /></view>
                </view>
                <text class="template-name">{{ item.name }}</text>
              </button>
              <button :class="['favorite-button', { 'favorite-on': library.favorites.includes(item.id) }]" :aria-label="(library.favorites.includes(item.id) ? '取消收藏 ' : '收藏 ') + item.name" @click="toggleFavorite(item.id)">
                {{ library.favorites.includes(item.id) ? '★' : '☆' }}
              </button>
            </view>
          </view>
        </view>

        <view v-else-if="activeTab === 'frame'" class="panel controls">
          <view v-for="range in frameRanges" :key="range.key" class="range-row">
            <view class="section-heading"><text>{{ range.label }}</text><text>{{ settings[range.key] }}{{ range.unit }}</text></view>
            <slider :value="settings[range.key]" :min="range.min" :max="range.max" active-color="#557b52" :block-size="18" :aria-label="range.label" @changing="updateRange(range.key, $event)" @change="updateRange(range.key, $event, true)" />
          </view>
          <view class="control-group">
            <text class="section-title">边框颜色</text>
            <view class="color-options">
              <button :class="['pill',{ 'pill-on': !settings.frameColor }]" @click="setColor('frameColor', '')">模板默认</button>
              <button v-for="color in colors" :key="color" :class="['color-button', { 'color-on': settings.frameColor === color }]" :aria-label="'边框颜色 ' + color" :style="{ backgroundColor: color }" @click="setColor('frameColor', color)" />
            </view>
          </view>
        </view>

        <view v-else-if="activeTab === 'mark'" class="panel controls">
          <text v-if="preset.layout === 'plain'" class="helper">当前模板只添加边框。切换其他模板即可显示文字或标识。</text>
          <view class="control-group">
            <text class="section-title">相机或个人标识</text>
            <view class="pills">
              <button :class="['pill', { 'pill-on': markMode === 'auto' }]" @click="setBrandMode('auto')">自动识别</button>
              <button :class="['pill', { 'pill-on': markMode === 'hidden' }]" @click="setBrandMode('hidden')">隐藏标识</button>
              <button v-if="settings.logoPath" :class="['pill', { 'pill-on': markMode === 'image' }]" @click="setBrandMode('image')">我的标识</button>
              <button class="pill" :disabled="customLogoBusy || picking" @click="chooseLogo">上传图片</button>
            </view>
            <scroll-view class="brand-strip" scroll-x>
              <view class="pills brand-pills">
                <button v-for="brand in brandLogoPacks.filter((item) => item.id !== 'custom')" :key="brand.id" :class="['pill', { 'pill-on': markMode === brand.id }]" @click="setBrandMode(brand.id)">{{ brand.name }}</button>
              </view>
            </scroll-view>
          </view>
          <view class="input-group">
            <label class="input-row"><text>标题</text><input v-model="settings.title" maxlength="48" placeholder="如：海岸漫游" @blur="save()" /></label>
            <label class="input-row"><text>摄影署名</text><input v-model="settings.signature" maxlength="40" placeholder="如：Photo by Lin" @blur="save()" /></label>
          </view>
          <view class="control-group">
            <text class="section-title">字体</text>
            <view class="pills">
              <button v-for="font in fontOptions" :key="font.id" :class="['pill', { 'pill-on': settings.font === font.id }]" @click="settings.font = font.id; save()">{{ font.name }}</button>
            </view>
          </view>
          <view class="control-group">
            <text class="section-title">文字颜色</text>
            <view class="color-options">
              <button :class="['pill',{ 'pill-on': !settings.textColor }]" @click="setColor('textColor', '')">模板默认</button>
              <button v-for="color in colors" :key="color" :class="['color-button', { 'color-on': settings.textColor === color }]" :aria-label="'文字颜色 ' + color" :style="{ backgroundColor: color }" @click="setColor('textColor', color)" />
            </view>
          </view>
          <template v-for="range in markRanges" :key="range.key">
            <view v-if="range.key !== 'opacity' || preset.layout === 'overlay'" class="range-row">
              <view class="section-heading"><text>{{ range.label }}</text><text>{{ settings[range.key] }}{{ range.unit }}</text></view>
              <slider :value="settings[range.key]" :min="range.min" :max="range.max" active-color="#557b52" :block-size="18" :aria-label="range.label" @changing="updateRange(range.key, $event)" @change="updateRange(range.key, $event, true)" />
            </view>
          </template>
        </view>

        <view v-else class="panel controls">
          <view class="section-heading">
            <text class="section-title">显示在照片上</text>
            <button v-if="current" class="text-button" @click="resetPhotoFields">恢复原图参数</button>
          </view>
          <view class="pills">
            <button v-for="item in fieldToggles" :key="item.key" :class="['pill', { 'pill-on': settings[item.key] }]" :aria-pressed="settings[item.key]" @click="settings[item.key] = !settings[item.key]; save()">{{ item.label }}</button>
          </view>
          <text class="helper">{{ metadataStatus }}</text>
          <view v-if="current" :key="current.id" class="input-group">
            <label v-for="item in photoInputs" :key="item.key" class="input-row">
              <text>{{ item.label }}</text>
              <input :value="fields[item.key]" :maxlength="item.max" placeholder="未填写" @input="editPhotoField(item.key, $event)" />
            </label>
          </view>
        </view>
      </view>
    </view>
    <!-- #ifdef MP-WEIXIN -->
    <canvas :id="exportId" type="2d" class="export-canvas" />
    <!-- #endif -->
  </view>
</template>

<style scoped>
.frame-editor { min-height: 100vh; }
.editor-shell { box-sizing: border-box; max-width: 788px; margin: 0 auto; padding: 30rpx 28rpx calc(48rpx + env(safe-area-inset-bottom)); }
.editor-header { display: flex; align-items: center; justify-content: space-between; gap: 20rpx; margin-bottom: 28rpx; }
.editor-subtitle { min-width: 0; font-size: 25rpx; line-height: 1.45; opacity: .72; }
button { min-width: 0; margin: 0; color: inherit; font: inherit; line-height: 1.2; }
button::after { border: 0; }
button[disabled] { opacity: .55; }
.primary-button, .secondary-button { display: flex; min-height: 70rpx; align-items: center; justify-content: center; padding: 0 25rpx; border: 1px solid var(--color-border); border-radius: 13rpx; font-size: 25rpx; font-weight: 750; }
.primary-button { background: var(--color-acid); color: #1a2116; }
.secondary-button { background: var(--color-surface); }
.header-action { flex: none; }

.stage { overflow: hidden; border: 1px solid var(--color-soft-border); border-radius: 22rpx; background: var(--color-subtle); }
.stage-heading, .stage-footer { display: flex; align-items: center; justify-content: space-between; padding: 16rpx 23rpx; font-size: 21rpx; font-weight: 600; }
.stage-heading text:last-child, .stage-footer text { opacity: .68; }
.stage-body { position: relative; display: flex; min-height: 110rpx; align-items: center; justify-content: center; padding: 5rpx 12rpx 13rpx; }
.stage-footer { padding-top: 3rpx; }
.preview-canvas { display: block; flex: none; max-width: 100%; background: var(--color-subtle); box-shadow: 0 8rpx 24rpx var(--color-shadow-soft); }
.preview-warning { position: absolute; inset: 0; display: flex; align-items: center; justify-content: center; flex-direction: column; gap: 10rpx; background: var(--color-subtle); font-size: 24rpx; }
.photo-strip, .collection-strip, .brand-strip { width: 100%; white-space: nowrap; }
.photo-strip { margin-top: 16rpx; }
.photo-strip-inner { display: inline-flex; align-items: center; gap: 14rpx; padding: 3rpx 6rpx 7rpx 2rpx; }
.photo-item { position: relative; width: 94rpx; height: 94rpx; flex: none; }
.photo-thumb, .photo-add { display: block; width: 94rpx; height: 94rpx; overflow: hidden; padding: 0; border: 2px solid transparent; border-radius: 12rpx; background: var(--color-subtle); }
.photo-thumb image { display: block; width: 100%; height: 100%; }
.photo-selected { border-color: var(--color-moss); }
.photo-add { flex: none; border: 1px dashed var(--color-soft-border); background: transparent; font-size: 40rpx; }
.photo-remove { position: absolute; top: 0; right: 0; width: 34rpx; height: 34rpx; padding: 0; border-radius: 0 10rpx 0 10rpx; background: rgba(20, 24, 19, .82); color: #fff; font-size: 26rpx; }

.workspace, .export-panel { margin-top: 24rpx; border: 1px solid var(--color-soft-border); border-radius: 22rpx; background: var(--color-panel); }
.editor-tabs { display: grid; grid-template-columns: repeat(4, 1fr); border-bottom: 1px solid var(--color-soft-border); }
.tab-button { position: relative; display: flex; min-height: 88rpx; align-items: center; justify-content: center; padding: 0; border-radius: 0; background: transparent; font-size: 27rpx; opacity: .62; }
.tab-on { font-weight: 750; opacity: 1; }
.tab-on::before { position: absolute; right: 27%; bottom: 0; left: 27%; height: 5rpx; border-radius: 4rpx; background: var(--color-moss); content: ""; }
.panel { padding: 20rpx; }
.collection-pills, .brand-pills { display: inline-flex !important; flex-wrap: nowrap !important; padding: 1px 2px 4px; }
.pills, .color-options { display: flex; align-items: center; flex-wrap: wrap; gap: 11rpx; }
.pill { display: inline-flex; min-height: 57rpx; flex: none; align-items: center; padding: 0 18rpx; border: 1px solid var(--color-soft-border); border-radius: 99px; background: var(--color-surface); font-size: 22rpx; white-space: nowrap; }
.pill-on { border-color: var(--color-moss); background: var(--color-moss); color: var(--color-surface); font-weight: 700; }
.template-grid { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 12rpx; margin-top: 15rpx; }
.template-item { position: relative; min-width: 0; }
.template-card { display: block; width: 100%; padding: 8rpx; border: 1px solid var(--color-soft-border); border-radius: 13rpx; background: var(--color-surface); text-align: left; }
.template-on { border-color: var(--color-moss); box-shadow: inset 0 0 0 1px var(--color-moss); }
.template-art { position: relative; display: flex; height: clamp(68px, 16vw, 116px); overflow: hidden; align-items: stretch; padding: 7rpx 7rpx 26rpx; border-radius: 5rpx; }
.template-art image { min-width: 0; height: 100%; flex: 1; }
.art-plain { padding: 13rpx; }
.art-card { padding: 15rpx 15rpx 36rpx; }
.art-film { padding-bottom: 20rpx; }
.art-editorial { padding-bottom: 34rpx; }
.art-overlay { padding: 0; }
.art-collage { column-gap: 5rpx; }
.template-lines { position: absolute; right: 10rpx; bottom: 8rpx; left: 10rpx; display: flex; justify-content: space-between; gap: 6rpx; color: inherit; }
.template-lines > view { width: 34%; height: 4rpx; border-radius: 99px; background: currentColor; opacity: .72; }
.art-center .template-lines, .art-card .template-lines { align-items: center; flex-direction: column; gap: 3rpx; }
.art-center .template-lines > view:last-child, .art-card .template-lines > view:last-child { width: 51%; opacity: .36; }
.art-editorial .template-lines { align-items: flex-start; flex-direction: column; }
.art-editorial .template-lines > view:first-child { width: 46%; height: 7rpx; }
.art-overlay .template-lines { bottom: 11rpx; color: #fff; }
.template-name { display: block; overflow: hidden; padding: 11rpx 3rpx 4rpx; font-size: 23rpx; font-weight: 650; text-overflow: ellipsis; white-space: nowrap; }
.favorite-button { position: absolute; top: 10rpx; right: 10rpx; display: flex; width: 45rpx; height: 45rpx; align-items: center; justify-content: center; padding: 0; border-radius: 8rpx; background: rgba(22, 25, 19, .75); color: #fff; font-size: 26rpx; }
.favorite-on { background: var(--color-acid); color: #202419; }

.controls, .control-group, .personal-templates { display: flex; flex-direction: column; gap: 18rpx; }
.control-group, .range-row { padding-bottom: 12rpx; border-bottom: 1px solid var(--color-soft-border); }
.range-row slider { margin: 12rpx 11rpx 3rpx; }
.section-heading, .option-row { display: flex; align-items: center; justify-content: space-between; gap: 13rpx; font-size: 25rpx; }
.section-title, .range-row .section-heading text:first-child { font-size: 25rpx; font-weight: 750; }
.color-button { width: 50rpx; height: 50rpx; padding: 0; border: 1px solid var(--color-soft-border); border-radius: 50%; }
.color-on { outline: 2px solid var(--color-moss); outline-offset: 2px; }
.input-group { overflow: hidden; border: 1px solid var(--color-soft-border); border-radius: 12rpx; background: var(--color-surface); }
.input-row { display: flex; min-height: 73rpx; align-items: center; justify-content: space-between; gap: 17rpx; padding: 0 16rpx; font-size: 24rpx; }
.input-row + .input-row { border-top: 1px solid var(--color-soft-border); }
.input-row > text { flex: none; }
.input-row input { min-width: 0; flex: 1; font-size: 24rpx; text-align: right; }
.helper { display: block; font-size: 22rpx; line-height: 1.5; opacity: .67; }
.empty-collection { margin-top: 26rpx; }
.text-button, .saved-template-name { overflow: hidden; padding: 10rpx 4rpx; background: transparent; color: var(--color-moss); font-size: 23rpx; font-weight: 700; text-overflow: ellipsis; white-space: nowrap; }
.personal-templates { margin-top: 18rpx; }
.template-form, .saved-template { display: flex; align-items: center; justify-content: space-between; gap: 15rpx; }
.template-form input { min-width: 0; min-height: 70rpx; flex: 1; padding: 0 15rpx; border: 1px solid var(--color-soft-border); border-radius: 12rpx; background: var(--color-surface); font-size: 24rpx; }
.saved-template { padding: 7rpx 2rpx; border-bottom: 1px solid var(--color-soft-border); }

.export-panel { display: flex; flex-direction: column; gap: 16rpx; margin: 0 0 20rpx; padding: 20rpx; }
.export-actions { display: flex; justify-content: flex-end; gap: 12rpx; }
.export-canvas { position: fixed; top: 0; left: -1000px; width: 1px; height: 1px; pointer-events: none; }

@media (min-width: 680px) {
  .editor-shell { padding-right: 20px; padding-left: 20px; }
  .template-grid { grid-template-columns: repeat(4, minmax(0, 1fr)); }
}
</style>
