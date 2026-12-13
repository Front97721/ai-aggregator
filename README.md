# AI 能力聚合 APP — MVP 代码骨架

依据《AI聚合APP-技术规格说明书》v1.0 生成的可运行代码。后端为 Python + FastAPI，前端为 uni-app + TypeScript。对话与文生图能力已对接**硅基流动 SiliconFlow**（OpenAI 兼容协议）。

**本项目不提供 Mock / 演示模式**：所有生成结果都来自真实大模型。未配置 API Key 时调用会明确返回 `PROVIDER_NOT_CONFIGURED`，不会返回假文本、假图片或 `cdn.example.com` 之类的假地址。真实运行所需的凭据见下一节。

前后端已在本机实测联调通过：首页 → 下拉模型选择器（读后端模型列表）→ 提交生成任务 → 轮询出结果；AI 助手页下拉选择模型后走 SSE 流式对话。

## 目录结构与文档对照

```
ai-aggregator/
├── schema.sql                   # 文档 5.1 六张表的 MySQL DDL（不预置演示账号）
├── providers.config.yaml        # 文档 4.3 模型与双轨路由配置
├── docker-compose.yml           # 本地 MySQL 8.0 + Redis
├── .env.example                 # 环境变量样例（复制为 .env，禁止入库）
├── requirements.txt
├── app/
│   ├── main.py                  # 文档 4.1 FastAPI 入口（含 CORS 中间件）
│   ├── config.py                # Pydantic Settings 配置加载
│   ├── database.py / models.py / schemas.py
│   ├── common/                  # errors(6.3) / deps / middleware / token_blacklist
│   ├── providers/               # 文档 4.2 Provider 抽象层 + 硅基流动真实实现
│   │   ├── base.py              # Provider / ProviderInput / ProviderOutput / ModelInfo
│   │   ├── registry.py          # get_provider / list_models / 动态自定义模型
│   │   ├── siliconflow_catalog.py # 硅基流动线上模型目录 + TTL 缓存
│   │   ├── text/siliconflow_text.py  # 真实对话 Provider（同步 + SSE 流式）
│   │   ├── image/siliconflow_image.py # 真实文生图 Provider（url / b64_json）
│   │   ├── storage.py           # 生成图片落盘 + 持久绝对地址
│   │   └── {text,image}/          # 真实 Provider 实现（无 Mock）
│   ├── domain/
│   │   ├── router/router.py     # 文档 4.3 双轨选择 + 故障转移
│   │   ├── tasks/state_machine.py # 文档 4.4 任务状态机
│   │   ├── billing/quota.py     # 文档 4.6 配额预扣/结算/回滚 + 并发控制
│   │   ├── moderation/          # 文档 4.5 输入输出双向审核
│   │   └── capabilities/        # 文档 5.2 能力标识 + 输入适配
│   ├── rag/                     # 文档 5.3 VectorStore 接口 + 本地/AnalyticDB 实现
│   ├── api/                     # 文档 6.2 全部接口
│   └── workers/                 # 文档 3.3 异步任务链路（Celery）
└── frontend/                    # uni-app + TypeScript 前端骨架
    ├── index.html               # H5 入口
    ├── vite.config.ts           # 注册 uni() 插件（uni-app 编译必需）
    ├── package.json / package-lock.json
    └── src/
        ├── manifest.json        # uni-app 应用配置（必须在 src 下）
        ├── pages.json           # 页面注册（首页为创作页）
        ├── main.ts              # createSSRApp + createApp 导出
        ├── App.vue              # 全局深色青绿主题与通用类
        ├── api/request.ts       # 请求封装 + JWT 注入 + 401 拦截 + 模型列表缓存
        ├── api/auth.ts          # 登录 / 注册 / 当前用户 / 退出登录
        ├── api/models.ts        # 供应商状态、线上模型目录、自定义模型本地持久化
        ├── utils/validate.ts    # 登录表单纯函数校验与账号脱敏
        ├── utils/model-ui.ts    # 下拉展示规则纯函数（图标 / 倍率 / 标签）
        ├── utils/stream.ts      # 文档 7.3 分端流式适配（H5/小程序/App）
        ├── utils/poller.ts      # 文档 7.2 三段式任务轮询
        ├── data/capabilities.ts # 能力清单（创作卡片/常用工具/工具分组共用）
        ├── components/
        │   ├── icons.ts         # 44 个线性 SVG 的 base64 图标库（含青绿选中态）
        │   ├── Icon.vue         # CSS 背景图图标组件（多端兼容）
        │   ├── TabBar.vue       # 自定义 5 项导航（中间凸起 AI 按钮）
        │   ├── ModelDropdown.vue# 下拉式模型选择器（设计稿形态：图标/倍率/标签/打勾）
        │   └── ModelSelector.vue# 旧版卡片式选择器（保留备用）
        └── pages/               # 5 个 Tab 页 + 能力执行页
            ├── create/          # 创作（首页）
            ├── tools/           # AI 工具（搜索 + 分类 + 分组）
            ├── assistant/       # AI 助手（真实 SSE 流式对话）
            ├── assets/          # 素材与作品
            ├── profile/         # 我的
            ├── task/            # 三段式能力执行页
            ├── chat/            # 备用简易对话页
            └── login/           # 登录 / 注册页（真实用户，协议正文可读）
```

## UI 框架（对应 5 张设计稿）

- **5 个 Tab 页面**：创作、工具、AI 助手、素材与作品、我的；底部为自定义 `TabBar.vue`，因原生 tabBar 无法还原中间凸起的 AI 按钮，故 `pages.json` 不配置 `tabBar`，各页面自行引入组件并用 `uni.redirectTo` 切换。
- **主题**：`App.vue` 全局 CSS 变量（深色 `#0b0f1a` 底 + 青绿 `#2fe0a8` 强调 + 紫/蓝辅助），通用类 `.page-shell` / `.card` / `.btn-primary` / `.chip` 等，页面只需组合。
- **图标**：`icons.ts` 把 44 个 24×24 线性 SVG 预编码为 base64 data URI（含下拉档位专用的闪电 / 圆环 / 钻石），`Icon.vue` 用 CSS 背景图渲染——uni-app 的 `<image>` 会规范化 `src`，data URI 会被改写，因此不能用 `<image>`。另附 `ICONS_TEAL` 选中态。
- **能力数据**：`data/capabilities.ts` 是唯一数据源，`enabled` 只标记已接入真实模型服务的能力（当前 2 项）；未接入项点击明确提示「暂未接入真实模型服务」，不发无效请求、不返回模拟结果。
- **真实联通**：AI 助手页复用 `stream.ts` 调后端 SSE 接口，结果卡片同步更新；创作/工具页点击已接入能力跳转 `task.vue` 三段式执行页。

## 登录与认证（已实现并实测）

- **登录页** `pages/login/login.vue`：登录 / 注册双 Tab，支持手机号或邮箱；密码显示切换、协议勾选（点击可读协议正文）、中文错误提示。不预置演示账号，首次使用切到「注册」创建真实账号。
- **表单校验**：`utils/validate.ts` 为纯函数（手机号正则、邮箱正则、密码 6–64 位、两次密码一致、账号脱敏），前后端口径一致，已跑 12 项确定性单测。
- **登录态链路**：`api/auth.ts` 调 `/auth/login`、`/auth/register`、`/auth/me`、`/auth/logout`；`api/request.ts` 统一注入 `Authorization: Bearer <JWT>`，401 时清本地 token 与用户缓存并跳登录页。
- **应用级守卫**：`App.vue` 的 `onShow` 检查 token，未登录直接 `reLaunch` 到登录页并带上原页面路径；登录页 `onLoad` 若已有 token 会先调 `/auth/me` 校验有效性，有效则直接进入应用。
- **退出登录**：「我的」页弹窗确认 → `POST /auth/logout`。JWT 携带 `jti`，服务端在 `common/token_blacklist.py`（单进程内存版）登记撤销，`get_current_user` 校验后该 token 及其业务请求立即 401；重复登出幂等。
- **真实数据展示**：「我的」页显示服务端用户（脱敏账号、ID、档位）与 `/me/quota` 的真实剩余额度及进度条。
- **错误码**：`INVALID_CREDENTIALS` / `INVALID_PARAMS` / `ACCOUNT_EXISTS` / `ACCOUNT_DISABLED` 均由后端统一映射，前端 `config.ts` 转中文提示，不展示后端英文细节。

## 真实运行：需要你提供什么

本项目**没有 Mock / 演示模式**。所有生成结果都来自真实大模型；未配置凭据时调用明确失败，绝不返回模拟结果。

### 必需（1 项，本机已配置）

| 项 | 值 | 创建入口 | 填到哪里 |
|----|----|----------|----------|
| 硅基流动 API Key | 新版密钥（`pk-` 开头，以控制台实际值为准） | `https://cloud.siliconflow.cn/account/ak`，创建**新版** API Key | `ai-aggregator/.env` 的 `SILICONFLOW_API_KEY=` |

> 本机 `.env` 已填入密钥（该文件被 gitignore 排除，不入库），重启后端即生效。密钥不要贴到聊天、不要提交到 Git。`/models/status` 只返回脱敏指纹 `pk-****后四位`。
> 硅基流动 2026-12-09 升级了密钥体系：旧版 Key 将于 2027-01-01 统一失效，请直接创建新版 Key。

填好后重启后端，以下能力立即走真实调用，前端与业务代码零改动：

- **AI 助手**：9 个对话模型，SSE 流式返回真实 token
- **文生图**：5 个图像模型，返回真实图片
- **自定义模型 / 线上目录**：`GET /models/remote` 拉取线上模型，自定义 ID 动态构造真实 Provider
- **文档向量**：`POST /embeddings`（`BAAI/bge-m3`），供 PDF 问答接入后使用

生成的图片由后端下载/解码后落到 `uploads/generated/`，通过 `PUBLIC_BASE_URL` 返回稳定绝对地址；不再使用带有效期的上游临时链接，也不会出现假 CDN 地址。

### 按需（要让更多能力真实时）

| 想真实化的能力 | 需要提供 | 当前状态 |
|----|----|----|
| 文生视频 / 图生视频 | 支持视频生成的供应商账号与可用模型 ID（硅基流动模型广场 `sub_type=text-to-video`） | 未接入，前端明确提示 |
| 语音转文字 / 配音 | 语音供应商密钥（如硅基流动 `SenseVoice-Small`） | 未接入，前端明确提示 |
| PDF 问答 / AI 生成 PPT | 上述 Key + `pypdf` 文档解析 + PPT 生成方案 | 未接入，不返回模拟答案 |
| 图片 / 文件长期存储 | 阿里云 OSS：`OSS_ACCESS_KEY_ID`、`OSS_ACCESS_KEY_SECRET`、`OSS_BUCKET`、`OSS_ENDPOINT`、`OSS_CDN_DOMAIN` | 未配置时落本机 `uploads/` |
| 阿里云生产部署 | RDS MySQL 8.0、Redis/Tair、ECS/ACK、SLB 域名、密钥管理服务 | 见「与生产环境的差异」 |

**当前真实能力清单**：`text.chat`（9 模型）、`image.text2img`（5 模型）。其余能力已从 `providers.config.yaml` 移除假供应商条目，前端点击明确提示，绝不会返回模拟结果。

## 硅基流动对接实现（已落地）

对话（`text.chat`）与文生图（`image.text2img`）按 OpenAI 兼容协议接入，用户可在下拉菜单里自行选择大模型；下拉形态对齐设计稿：图标 + 模型名 + 可选运营标签 + 右侧倍率 + 选中打勾。

**密钥脱敏与保护**

- `GET /models/status` 只返回脱敏指纹 `pk-****后四位`，用于确认密钥已生效；未配置时明确提示「调用会直接返回 PROVIDER_NOT_CONFIGURED 错误」。
- 上游 401/403 映射为 `PROVIDER_AUTH_FAILED`；异常信息经 `_safe()` 把密钥替换为 `***` 再下发，日志与前端都拿不到完整密钥。
- 未配置密钥时 `/models` 中的模型一律置灰并给出原因，不装作可用。

**实现落点**

| 层 | 文件 | 作用 |
|----|------|------|
| 配置 | `app/config.py` | `SILICONFLOW_*`、`PUBLIC_BASE_URL`、`mask_secret()`、`siliconflow_ready()`；`provider_mode` 只允许 `live` |
| Provider | `app/providers/text/siliconflow_text.py` | `POST /chat/completions`（同步 + SSE 流式）、`health_check()`、错误映射 |
| Provider | `app/providers/image/siliconflow_image.py` | `POST /images/generations`，兼容 `data` / `images` 与 `url` / `b64_json` |
| 存储 | `app/providers/storage.py` | 生成图片下载/解码落盘，返回持久绝对地址 |
| 目录 | `app/providers/siliconflow_catalog.py` | `GET /models` 线上模型目录 + 5 分钟 TTL 缓存 |
| 注册 | `providers.config.yaml` | 9 个对话 + 5 个文生图模型，全部 `type: siliconflow*` |
| 工厂 | `app/providers/registry.py` | 仅构造真实 Provider；密钥缺失或能力未接入即抛 `PROVIDER_NOT_CONFIGURED` |
| 路由 | `app/domain/router/router.py` | 对话/文生图的自定义模型 ID 动态构造真实 Provider |
| 异常 | `app/common/middleware.py` | `ProviderError` 按错误码映射为 503/502，不再被吞成 500 |
| 流式 | `app/api/chat.py` + `utils/stream.ts` | 失败下发结构化 `error` 帧，前端显示中文原因，不伪装成回答 |

**下拉选择与自定义模型**

- `components/ModelDropdown.vue` 是通用下拉：触发条显示当前模型名与倍率（如「均衡 0.50x」），展开后是紧凑列表——每行左侧图标、模型名、运营标签、右侧倍率、选中行灰底 + 青绿打勾；前三项「快速 / 均衡 / 极致」分别用闪电 / 圆环 / 钻石图标。展示规则在 `utils/model-ui.ts`（纯函数，15 项单测）。`task.vue` 与 `assistant.vue` 均已接入，选中的 `modelId` 分别传给 `/tasks` 与 SSE `/chat/completions`。
- 面板底部「配置自定义模型」：填官方模型 ID（`厂商/模型名`），或点「从硅基流动线上目录选择」拉 `GET /models/remote`；本地按能力隔离持久化。
- `price_multiplier` 是平台配额倍率（配置驱动的展示/计费值），不是官方实时报价。

**接口**

```
GET /api/v1/models?capability=text.chat       # 9 个对话模型
GET /api/v1/models?capability=image.text2img  # 5 个文生图模型（含 priceMultiplier / 可选 tag）
GET /api/v1/models/status                 # providerMode + 脱敏指纹 + 连接提示
GET /api/v1/models/remote                 # 线上模型 ID 列表（需密钥）
POST /api/v1/chat/completions              # SSE 流式真实对话
POST /api/v1/tasks                         # 真实生成任务
```

## 本地启动

### 路径 A：无 Docker / 无 Redis（本机实测通过，推荐快速验证）

适合本机已有 MySQL、或不想启动 Docker daemon 的情况。核心是 `CELERY_EAGER=true`：Celery 任务在 FastAPI 进程内内联执行，**无需 Redis Broker 也无需单独启动 Worker**。

1. 准备数据库（本机 MySQL 8.0，按实际账号调整）：

```bash
mysql -u root -p -e "CREATE DATABASE IF NOT EXISTS ai_aggregator DEFAULT CHARSET utf8mb4"
mysql -u root -p ai_aggregator < schema.sql
```

2. 安装依赖并配置 `.env`：

```bash
python -m venv .venv
.venv\Scripts\activate            # Windows；Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

编辑 `.env`，至少确认以下项与本机一致：

```
DATABASE_URL=mysql+pymysql://root:123456@127.0.0.1:3306/ai_aggregator?charset=utf8mb4
CELERY_EAGER=true
PROVIDER_MODE=live
SILICONFLOW_API_KEY=pk-你的真实密钥
PUBLIC_BASE_URL=http://localhost:8000
```

3. 启动后端：

```bash
uvicorn app.main:app --host 127.0.0.1 --port 8000
```

4. 启动前端（另开终端）：

```bash
cd frontend
npm install
npm run dev:h5        # 默认 http://127.0.0.1:5173/
```

打开前端会先进入登录页：切到「注册」创建真实账号（不预置演示账号），登录后自动进入创作页。后端 `main.py` 已配置 CORS，允许 5173 端口跨源调用。**未配置 `SILICONFLOW_API_KEY` 时模型列表会置灰，生成会明确报错，这是预期行为而非故障。**

### 路径 B：Docker Compose 完整链路（异步队列）

```bash
docker compose up -d            # MySQL 8.0 + Redis，自动导入 schema.sql
cp .env.example .env            # 保持 CELERY_EAGER=false（默认值）
```

后端安装与启动同路径 A 第 2、3 步，但**需要另开终端启动 Worker**：

```bash
celery -A app.workers.celery_app.celery_app worker --loglevel=info
```

前端启动同路径 A 第 4 步。

## 验证方式

- Swagger 接口文档：`http://127.0.0.1:8000/docs`（共 15 个接口）
- 未登录访问 `http://127.0.0.1:5173/` 会自动跳到登录页；注册新账号后进入创作页
- 依次点击底部 5 个 Tab 核对创作 / 工具 / AI 助手 / 素材与作品 / 我的；「我的」页显示脱敏账号、档位与真实剩余额度
- 未配置密钥时发起对话/生成，应返回中文「尚未配置硅基流动 API Key…」，且结果区不会出现任何模拟内容
- 可切到「注册」新建账号，注册后自动登录并下发 5 项 MVP 能力初始配额
- 创作页点「文生图」进入 `task.vue`，点「选择模型」下拉应列出 5 个线上真实图像模型（快速/均衡/极致 + 2 个具体模型，带倍率），切换后「本次使用」随之变化
- AI 助手页顶部下拉应列出 9 个硅基流动模型（倍率、标签、选中打勾、脱敏密钥状态），选一个模型后发消息，SSE 回复中会带上对应 Provider ID
- 下拉底部「配置自定义模型」可填 `厂商/模型名` 或从线上目录选择；未配置密钥时线上目录给出中文提示、自定义项置灰

```bash
# 登录（用你自己注册的账号）
curl -X POST http://127.0.0.1:8000/api/v1/auth/login \
  -H "Content-Type: application/json" \
  -d '{"phone":"13988886666","password":"test1234"}'
# 返回 { access_token, token_type, expiresIn: 86400, user: { userId, phone, email, tier, createdAt } }

# 拿到的 token 替换 <TOKEN> 后查询当前用户
curl http://127.0.0.1:8000/api/v1/auth/me -H "Authorization: Bearer <TOKEN>"

# 退出登录（该 token 立即失效）
curl -X POST http://127.0.0.1:8000/api/v1/auth/logout -H "Authorization: Bearer <TOKEN>"

# 注册新账号（自动登录，可用新 token 继续下列请求）
curl -X POST http://127.0.0.1:8000/api/v1/auth/register \
  -H "Content-Type: application/json" \
  -d '{"phone":"13988886666","password":"test1234"}'

# 用有效 token 查询模型列表（下拉数据源）
curl "http://127.0.0.1:8000/api/v1/models?capability=image.text2img" \
  -H "Authorization: Bearer <TOKEN>"
curl "http://127.0.0.1:8000/api/v1/models?capability=text.chat" \
  -H "Authorization: Bearer <TOKEN>"

# 查询供应商连接状态（仅返回脱敏密钥指纹）
curl http://127.0.0.1:8000/api/v1/models/status -H "Authorization: Bearer <TOKEN>"

# 指定硅基流动模型发起流式对话（配置密钥后为真实调用）
curl -X POST http://127.0.0.1:8000/api/v1/chat/completions \
  -H "Authorization: Bearer <TOKEN>" -H "Content-Type: application/json" \
  -d '{"messages":[{"role":"user","content":"你好"}],"modelId":"deepseek-ai/DeepSeek-V3","stream":true}'

# 创建文生图任务
curl -X POST http://127.0.0.1:8000/api/v1/tasks \
  -H "Authorization: Bearer <TOKEN>" -H "Content-Type: application/json" \
  -d '{"capability":"image.text2img","modelId":"Tongyi-MAI/Z-Image-Turbo","input":{"prompt":"赛博朋克风格的猫"},"async":true}'

# 查询任务结果（路径 A 内联执行，约 0.5 秒后即可看到 succeeded）
curl http://127.0.0.1:8000/api/v1/tasks/1 -H "Authorization: Bearer <TOKEN>"
```

> 配置密钥后，文生图结果是后端落盘的真实图片，返回 `http://localhost:8000/static/generated/xxx.png`，结果页可直接渲染；不再有 `cdn.example.com` 假地址。

## 与生产环境的差异（上线前必做）

- **数据库迁移**：MVP 用 `Base.metadata.create_all` 建表，生产改用 Alembic 版本化迁移。
- **密钥管理**：硅基流动 Key 当前存本机 `.env`（已 gitignore 且接口只返回脱敏指纹），生产改走阿里云密钥管理服务注入；线上模型目录缓存为单进程 TTL，多副本部署应换 Redis/Tair 共享。
- **内容审核**：`domain/moderation` 当前是本地基线敏感词规则（真实执行拦截），生产需叠加厂商内容安全 API 并留存审核日志与生成标识。
- **RAG 阶段二**：分块数达 1 万时把 `VECTOR_BACKEND` 切到 `analyticdb` 并实现对应类。
- **并发与事务**：配额预扣在生产需加 `SELECT ... FOR UPDATE` 行锁或 Redis 原子扣减，避免超扣。
- **对象存储**：配置 OSS 后上传自动走对象存储 + CDN，未配置时落本地 `uploads/`。
- **认证**：登录/注册页、JWT 守卫、401 拦截与登出已实现；生产需把单进程内存黑名单换成阿里云 Redis/Tair（按 `jti` 设 TTL），补短信验证码、token 刷新机制与登录限流。
- **CORS 与队列**：`main.py` 当前 `allow_origins=["*"]` 仅用于本地；生产改配置白名单域名，并保持 `CELERY_EAGER=false` 走真实异步队列。
