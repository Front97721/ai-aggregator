# AI 能力聚合 APP — MVP 代码骨架

依据《AI聚合APP-技术规格说明书》v1.0 生成的可运行代码骨架。后端为 Python + FastAPI，前端为 uni-app + TypeScript。默认使用 Mock Provider，**无需真实供应商密钥即可端到端跑通 5 项 MVP 能力**。

前后端已在本机实测联调通过：首页 → 模型选择器（读后端模型列表）→ 提交生成任务 → 轮询出结果。

## 目录结构与文档对照

```
ai-aggregator/
├── schema.sql                   # 文档 5.1 六张表的 MySQL DDL（含演示账号）
├── providers.config.yaml        # 文档 4.3 模型与双轨路由配置
├── docker-compose.yml           # 本地 MySQL 8.0 + Redis
├── .env.example                 # 环境变量样例（复制为 .env，禁止入库）
├── requirements.txt
├── app/
│   ├── main.py                  # 文档 4.1 FastAPI 入口（含 CORS 中间件）
│   ├── config.py                # Pydantic Settings 配置加载
│   ├── database.py / models.py / schemas.py
│   ├── common/                  # errors(6.3) / deps / middleware / token_blacklist
│   ├── providers/               # 文档 4.2 Provider 抽象层 + 四类 Mock 实现
│   │   ├── base.py              # Provider / ProviderInput / ProviderOutput / ModelInfo
│   │   ├── registry.py          # get_provider / list_models / resolve_provider
│   │   └── {text,image,audio,document}/  # 各能力 Provider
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
        ├── utils/validate.ts    # 登录表单纯函数校验与账号脱敏
        ├── utils/stream.ts      # 文档 7.3 分端流式适配（H5/小程序/App）
        ├── utils/poller.ts      # 文档 7.2 三段式任务轮询
        ├── data/capabilities.ts # 能力清单（创作卡片/常用工具/工具分组共用）
        ├── components/
        │   ├── icons.ts         # 41 个线性 SVG 的 base64 图标库（含青绿选中态）
        │   ├── Icon.vue         # CSS 背景图图标组件（多端兼容）
        │   ├── TabBar.vue       # 自定义 5 项导航（中间凸起 AI 按钮）
        │   └── ModelSelector.vue# 文档 7.2 模型选择器
        └── pages/               # 5 个 Tab 页 + 能力执行页
            ├── create/          # 创作（首页）
            ├── tools/           # AI 工具（搜索 + 分类 + 分组）
            ├── assistant/       # AI 助手（真实 SSE 流式对话）
            ├── assets/          # 素材与作品
            ├── profile/         # 我的
            ├── task/            # 三段式能力执行页
            ├── chat/            # 备用简易对话页
            └── login/           # 登录 / 注册页（深色青绿，含演示体验）
```

## UI 框架（对应 5 张设计稿）

- **5 个 Tab 页面**：创作、工具、AI 助手、素材与作品、我的；底部为自定义 `TabBar.vue`，因原生 tabBar 无法还原中间凸起的 AI 按钮，故 `pages.json` 不配置 `tabBar`，各页面自行引入组件并用 `uni.redirectTo` 切换。
- **主题**：`App.vue` 全局 CSS 变量（深色 `#0b0f1a` 底 + 青绿 `#2fe0a8` 强调 + 紫/蓝辅助），通用类 `.page-shell` / `.card` / `.btn-primary` / `.chip` 等，页面只需组合。
- **图标**：`icons.ts` 把 41 个 24×24 线性 SVG 预编码为 base64 data URI，`Icon.vue` 用 CSS 背景图渲染——uni-app 的 `<image>` 会规范化 `src`，data URI 会被改写，因此不能用 `<image>`。另附 `ICONS_TEAL` 选中态。
- **能力数据**：`data/capabilities.ts` 是唯一数据源，`enabled` 标记后端已接入的 5 项 MVP 能力；未接入项展示入口但点击提示「即将开放」，不发无效请求。
- **真实联通**：AI 助手页复用 `stream.ts` 调后端 SSE 接口，结果卡片同步更新；创作/工具页点击已接入能力跳转 `task.vue` 三段式执行页。

## 登录与认证（已实现并实测）

- **登录页** `pages/login/login.vue`：登录 / 注册双 Tab，支持手机号或邮箱；密码显示切换、协议勾选、中文错误提示；底部「演示体验」可一键填充 `13800000000 / 123456` 或直接一键登录。
- **表单校验**：`utils/validate.ts` 为纯函数（手机号正则、邮箱正则、密码 6–64 位、两次密码一致、账号脱敏），前后端口径一致，已跑 12 项确定性单测。
- **登录态链路**：`api/auth.ts` 调 `/auth/login`、`/auth/register`、`/auth/me`、`/auth/logout`；`api/request.ts` 统一注入 `Authorization: Bearer <JWT>`，401 时清本地 token 与用户缓存并跳登录页（不再静默使用演示账号自动登录）。
- **应用级守卫**：`App.vue` 的 `onShow` 检查 token，未登录直接 `reLaunch` 到登录页并带上原页面路径；登录页 `onLoad` 若已有 token 会先调 `/auth/me` 校验有效性，有效则直接进入应用。
- **退出登录**：「我的」页弹窗确认 → `POST /auth/logout`。JWT 携带 `jti`，服务端在 `common/token_blacklist.py`（单进程内存版）登记撤销，`get_current_user` 校验后该 token 及其业务请求立即 401；重复登出幂等。
- **真实数据展示**：「我的」页显示服务端用户（脱敏账号、ID、档位）与 `/me/quota` 的真实剩余额度及进度条。
- **错误码**：`INVALID_CREDENTIALS` / `INVALID_PARAMS` / `ACCOUNT_EXISTS` / `ACCOUNT_DISABLED` 均由后端统一映射，前端 `config.ts` 转中文提示，不展示后端英文细节。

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
PROVIDER_MODE=mock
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

打开前端会先进入登录页：可用演示账号 `13800000000 / 123456`（点「一键登录」），或切到「注册」新建账号；登录后自动进入创作页。后端 `main.py` 已配置 CORS，允许 5173 端口跨源调用。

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

- Swagger 接口文档：`http://127.0.0.1:8000/docs`（共 13 个接口）
- 未登录访问 `http://127.0.0.1:5173/` 会自动跳到登录页；点「一键登录」进入创作页
- 依次点击底部 5 个 Tab 核对创作 / 工具 / AI 助手 / 素材与作品 / 我的；「我的」页显示脱敏账号、档位与真实剩余额度
- 「我的」页点「退出登录」并确认后回到登录页；该 token 再请求业务接口应返回 401
- 可切到「注册」新建账号，注册后自动登录并下发 5 项 MVP 能力初始配额
- 创作页点「文生图」进入 `task.vue`，模型选择器应显示 3 个模型及成本档位
- AI 助手页输入任意文字发送，应看到后端 SSE 流式返回的文本与更新后的「优化结果」卡片

```bash
# 登录（演示账号 13800000000 / 123456）
curl -X POST http://127.0.0.1:8000/api/v1/auth/login \
  -H "Content-Type: application/json" \
  -d '{"phone":"13800000000","password":"123456"}'
# 返回 { access_token, token_type, expiresIn: 86400, user: { userId, phone, email, tier, createdAt } }

# 拿到的 token 替换 <TOKEN> 后查询当前用户
curl http://127.0.0.1:8000/api/v1/auth/me -H "Authorization: Bearer <TOKEN>"

# 退出登录（该 token 立即失效）
curl -X POST http://127.0.0.1:8000/api/v1/auth/logout -H "Authorization: Bearer <TOKEN>"

# 注册新账号（自动登录，可用新 token 继续下列请求）
curl -X POST http://127.0.0.1:8000/api/v1/auth/register \
  -H "Content-Type: application/json" \
  -d '{"phone":"13988886666","password":"test1234"}'

# 用有效 token 查询模型列表
curl "http://127.0.0.1:8000/api/v1/models?capability=image.text2img" \
  -H "Authorization: Bearer <TOKEN>"

# 创建文生图任务
curl -X POST http://127.0.0.1:8000/api/v1/tasks \
  -H "Authorization: Bearer <TOKEN>" -H "Content-Type: application/json" \
  -d '{"capability":"image.text2img","modelId":"model-b-lite","input":{"prompt":"赛博朋克风格的猫"},"async":true}'

# 查询任务结果（路径 A 内联执行，约 0.5 秒后即可看到 succeeded）
curl http://127.0.0.1:8000/api/v1/tasks/1 -H "Authorization: Bearer <TOKEN>"
```

> Mock Provider 返回的图片/文件地址是 `cdn.example.com` 假 URL，结果页图片不会显示属预期；接入真实供应商后即可看到实际产物。

## 从 Mock 切换到真实供应商

1. 在 `app/providers/{text,image,audio,document}/` 下新增实现 `Provider` 接口的真实类（封装厂商 SDK）。
2. 在 `app/providers/registry.py` 的 `_PROVIDER_BUILDERS` 中把对应 `provider_id` 换成真实实现。
3. 在 `providers.config.yaml` 填入厂商模型条目与成本参数。
4. `.env` 设置 `PROVIDER_MODE=live`，并把 API Key 注入环境变量（禁止入库）。
5. 业务代码与前端无需改动。

## 与生产环境的差异（上线前必做）

- **数据库迁移**：MVP 用 `Base.metadata.create_all` 建表，生产改用 Alembic 版本化迁移。
- **密钥管理**：供应商 Key 接入阿里云密钥管理服务，当前 `.env` 方式仅适合开发。
- **内容审核**：`domain/moderation` 当前是演示敏感词表，生产替换为厂商内容安全 API 并留存审核日志与生成标识。
- **RAG 阶段二**：分块数达 1 万时把 `VECTOR_BACKEND` 切到 `analyticdb` 并实现对应类。
- **并发与事务**：配额预扣在生产需加 `SELECT ... FOR UPDATE` 行锁或 Redis 原子扣减，避免超扣。
- **对象存储**：配置 OSS 后上传自动走对象存储 + CDN，未配置时落本地 `uploads/`。
- **认证**：登录/注册页、JWT 守卫、401 拦截与登出已实现；生产需把单进程内存黑名单换成阿里云 Redis/Tair（按 `jti` 设 TTL），补短信验证码、token 刷新机制与登录限流。
- **CORS 与队列**：`main.py` 当前 `allow_origins=["*"]` 仅用于本地；生产改配置白名单域名，并保持 `CELERY_EAGER=false` 走真实异步队列。
