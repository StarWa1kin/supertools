# Supertools

面向微信小程序的轻量工具集合。前端基于 UniApp、Vue 3、TypeScript 和 UnoCSS，服务端基于 Python、FastAPI 与 Pydantic。

## 项目结构

```text
apps/
  admin/    # Codex 情报管理端
  miniapp/  # 微信小程序与 H5 前端
  server/   # FastAPI 服务
docs/       # 接口与架构文档
```

首期包含 Codex 额度情报监控和公开视频链接解析两个工具。视频解析已经支持抖音、快手和小红书的公开视频及图文内容，并通过受控流式中转向小程序提供预览和相册保存能力。

## 本地开发

```bash
pnpm install
pnpm dev:admin
pnpm dev:h5
pnpm dev:miniapp
```

后端需要先安装 [uv](https://docs.astral.sh/uv/)，然后执行：

```bash
cd apps/server
uv sync --dev
uv run fastapi dev
```

### 小程序接口环境

| 命令 | 连接的 API | 配置文件 |
| --- | --- | --- |
| `pnpm dev:miniapp` / `pnpm dev:h5` | 本地 `http://127.0.0.1:8000` | `.env.development`（个人覆盖写 `.env.development.local`） |
| `pnpm dev:miniapp:remote` / `pnpm dev:h5:remote` | 线上 `https://api.devhooks.cn` | `.env.remote` |
| `pnpm build:miniapp` | 线上，必须为 HTTPS，否则构建失败 | `.env.production` |

以上文件都在 `apps/miniapp/` 下，只能放 `VITE_` 公开地址。开发版和体验版小程序可在「更多」页长按底部状态栏，在 `.env` 配置的预设（本地、局域网、线上）之间切换，切换后自动重启到首页；正式版忽略该设置。

真机调试时手机访问不到 `127.0.0.1`：在 `.env.development.local` 中填写电脑的局域网地址（可参考 `.env.example`），用 `uv run fastapi dev app/main.py --host 0.0.0.0` 启动后端，并在真机调试面板中打开「开发调试」以允许非合法域名。

API 文档位于 `http://127.0.0.1:8000/docs`。复制前后端 `.env.example` 为 `.env` 后再修改本地配置，禁止提交真实密钥。

Codex 情报管理端默认位于 `http://127.0.0.1:5174`，开发账号为 `admin`、密码为 `come2u`。部署前必须通过 `ADMIN_USERNAME`、`ADMIN_PASSWORD` 和 `ADMIN_TOKEN_SECRET` 更换默认凭据。

视频解析接口及生产配置说明见 [`docs/video-parser.md`](docs/video-parser.md)。正式微信小程序需要将自有 HTTPS API 域名加入 request、downloadFile 和媒体访问域名配置；生产环境必须替换 `VIDEO_MEDIA_SIGNING_SECRET`。

视频解析统一由独立的 media-parser 服务完成（通过 `MEDIA_PARSER_BASE_URL` 配置），
服务端不再内置平台解析逻辑。同级目录的本地服务可用 `sh scripts/dev-media-parser.sh` 启动，
配置与字段适配说明见 [`docs/video-parser.md`](docs/video-parser.md#本地接入-media-parser)。

「今日金价」从 Gold API 的公开报价接口采集国际现货黄金（XAU），展示人民币元/克参考价。接口为 `GET /api/v1/gold-price/latest`，默认每 300 秒抓取一次。登录管理后台后，可在「运维中心 → 今日金价」保存 30 至 86400 秒的抓取间隔，即时生效并在重启后保留。`GOLD_PRICE_FETCH_INTERVAL_SECONDS` 设置首次运行的默认间隔，`GOLD_PRICE_DATA_DIR` 保存报价及已保存的配置。采集失败时保留上次报价并标记为缓存数据。

银行投资金条、品牌工艺金和黄金回收通过 `GET /api/v1/gold-price/domestic` 返回，与国际金价共用抓取频率。每条记录包含分类、产品或品牌、人民币元/克价格、来源标注的报价日期、抓取时间和原始链接。工艺金采用品牌按克黄金首饰参考价，银行金条采用各产品的参考售价，回收按成色列示。来源为[汇率表公开金价行情](https://www.huilvbiao.com/gold)。

「今日油价」首批覆盖北京、上海、广州、深圳、成都、杭州、重庆、武汉、南京、苏州。广州和深圳使用广东省价表，南京和苏州使用江苏省价表，成都使用四川一价区。小程序「更多」中可打开工具，浮动「工具」菜单可以展开全部油号、查看调价记录或设为首页。接口为 `GET /api/v1/oil-price/snapshot`，返回各地当前生效及待生效的最高零售价、全国调价记录和预计下次窗口。服务默认每 30 分钟同步发改委公告或政府门户转载，采集失败时继续提供最近一期并标记更新状态。`OIL_PRICE_SYNC_ENABLED`、`OIL_PRICE_SYNC_INTERVAL_SECONDS` 和 `OIL_PRICE_DATA_DIR` 可配置后台同步与缓存目录。

98 号汽油市场参考价来自[极数本源今日油价接口](https://apizero.cn/aidocs/oil-price-forecast)。服务每 6 小时批量查询一次，对照当地生效的 92、95 号汽油和 0 号柴油官方价表，匹配后展示参考价和采集时间。缓存超过 24 小时后停止展示参考价。设置 `OIL_PRICE_MARKET_ENABLED=false` 可关闭此数据源。

### 金价到价提醒

在「今日金价」切换到所需分类，点「设置提醒」，选择品种、方向和每克目标价，再点「授权并订阅」。服务端会在订阅后的采集周期检查有效报价，达到或高于、达到或低于都包含等于目标价。微信授权一次提醒一次，同品种同方向重新订阅即更新目标价。

服务端使用管理后台「Codex 情报 → 提醒配置」保存的同一小程序 AppID 和 AppSecret。金价提醒独立使用微信公众平台选用的单次订阅模板。在服务端环境配置 `GOLD_REMINDER_TEMPLATE_ID`，并按实际模板设置商品名称（`GOLD_REMINDER_PRODUCT_KEY`，thing 类型）、每克价格（`GOLD_REMINDER_PRICE_KEY`，amount 类型）和提醒时间（`GOLD_REMINDER_TIME_KEY`，time 类型）。重启服务后生效。提醒授权通过微信小程序完成，通知进入「服务通知」，点击打开金价页。

## Docker 服务器部署

仓库已提供 `docker-compose.yml`，用于部署 Python API 和管理端。复制 `.env.production.example` 为服务器上的 `.env.production`，替换生产密钥后执行：

```bash
docker compose --env-file .env.production build --pull
docker compose --env-file .env.production up -d
docker compose --env-file .env.production ps
```

Python API 默认仅绑定宿主机 `127.0.0.1:8000`，管理端默认仅绑定 `127.0.0.1:8080`，分别由 `api.devhooks.cn` 和 `admin.devhooks.cn` 的宿主机 Nginx 反向代理。HTTPS、小程序 API 配置、更新和备份步骤见 [`docs/deployment.md`](docs/deployment.md)。小程序代码不包含在服务器 Compose 部署中。
1
