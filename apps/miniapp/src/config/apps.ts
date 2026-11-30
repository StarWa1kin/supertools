export interface ToolApp {
  id: string;
  name: string;
  description: string;
  icon: string;
  route: string;
  enabled: boolean;
  featured: boolean;
  order: number;
  releaseStage: "released" | "internal";
  status: string;
  statusClass: string;
}

export const toolApps: ToolApp[] = [
  {
    id: "codex-watch",
    name: "Codex 情报",
    description: "追踪指定公开账号，提取额度调整与重置信号。",
    icon: "/static/apps/codex-watch.svg",
    route: "/pages/codex-watch/index",
    enabled: true,
    featured: true,
    order: 10,
    releaseStage: "released",
    status: "待接入数据源",
    statusClass: "bg-acid",
  },
  {
    id: "video-parser",
    name: "视频解析",
    description: "下载无水印的视频",
    icon: "/static/apps/video-parser.svg",
    route: "/pages/video-parser/index",
    enabled: true,
    featured: true,
    order: 20,
    releaseStage: "released",
    status: "三平台可用",
    statusClass: "bg-acid",
  },
  {
    id: "hand-banner",
    name: "手持弹幕",
    description: "输入一句话，横屏循环滚动播放。",
    icon: "/static/apps/hand-banner.svg",
    route: "/pages/hand-banner/index",
    enabled: true,
    featured: true,
    order: 30,
    releaseStage: "released",
    status: "随时开播",
    statusClass: "bg-acid",
  },
  {
    id: "border-watermark",
    name: "边框水印",
    description: "给照片添加高级边框、品牌标识和拍摄参数。",
    icon: "/static/apps/border-watermark.svg",
    route: "/pages/border-watermark/index",
    enabled: true,
    featured: true,
    order: 40,
    releaseStage: "released",
    status: "已上线",
    statusClass: "bg-acid",
  },
  {
    id: "gold-price",
    name: "今日金价",
    description: "查看国际金价、银行金条、品牌首饰与黄金回收报价。",
    icon: "/static/apps/gold-price.svg",
    route: "/pages/gold-price/index",
    enabled: true,
    featured: true,
    order: 50,
    releaseStage: "released",
    status: "四类报价",
    statusClass: "bg-acid",
  },
  {
    id: "oil-price",
    name: "今日油价",
    description: "查当地成品油价、调价时间和加油费用。",
    icon: "/static/apps/oil-price.svg",
    route: "/pages/oil-price/index",
    enabled: true,
    featured: true,
    order: 60,
    releaseStage: "released",
    status: "地区油价",
    statusClass: "bg-acid",
  },
];

export function getEnabledApps(apps: ToolApp[] = toolApps) {
  return apps
    .filter((app) => app.enabled)
    .sort((left, right) => left.order - right.order);
}

export function getFeaturedApps(apps: ToolApp[] = toolApps) {
  return getEnabledApps(apps).filter((app) => app.featured);
}

export function isAppAvailable(
  app: ToolApp,
  production = import.meta.env.PROD,
) {
  return app.enabled && (!production || app.releaseStage === "released");
}
