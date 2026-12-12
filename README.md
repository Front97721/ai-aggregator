# AI 能力聚合 APP — MVP 代码骨架

依据《AI聚合APP-技术规格说明书》v1.0 生成的可运行代码骨架。后端为 Python + FastAPI，前端为 uni-app + TypeScript。默认使用 Mock Provider，**无需真实供应商密钥即可端到端跑通 5 项 MVP 能力**。

## 目录结构与文档对照

```
ai-aggregator/
├── schema.sql                   # 文档 5.1 六张表的 MySQL DDL
├── providers.config.yaml        # 文档 4.3 模型与双轨路由配置
├── docker-compose.yml           # 本地 MySQL 8.0 + Redis
├── app/
│   ├── main.py                  # 文档 4.1 FastAPI 入口
│   ├── config.py                # Pydantic Settings 配置加载
│   ├── database.py / models.py / schemas.py
│   ├── common/                  # errors(6.3) / deps / middleware
│   ├── providers/               # 文档 4.2 Provider 抽象层 + 四类 Mock 实现
│   │   ├── base.py              # Provider / ProviderInput / ProviderOutput / ModelInfo
│   │   ├── registry.py          # get_provider / list_models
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
    └── src/
        ├── api/request.ts       # 请求封装 + 模型列表缓存
        ├── utils/stream.ts      # 文档 7.3 分端流式适配（H5/小程序/App）
        ├── utils/poller.ts      # 文档 7.2 三段式任务轮询
        ├── components/ModelSelector.vue  # 文档 7.2 模型选择器
        └── pages/               # 首页 / 创作 / 对话
```

## 本地启动

### 1. 启动基础设施

```bash
docker compose up -d          # MySQL 8.0 + Redis，自动导入 schema.sql
```

### 2. 启动后端

```bash
python -m venv .venv
source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env           # 本地默认值即可跑通，无需改
uvicorn app.main:app --reload --port 8000
```

### 3. 启动异步 Worker（另开终端）

```bash
source .venv/bin/activate
celery -A app.workers.celery_app.celery_app worker --loglevel=info
```

### 4. 启动前端

```bash
cd frontend
npm install
npm run dev:h5                # 或 dev:mp-weixin / dev:app
```

## 验证方式

后端启动后访问 `http://localhost:8000/docs` 查看 Swagger 接口文档。

```bash
# 登录（演示账号 13800000000 / 123456）
curl -X POST http://localhost:8000/api/v1/auth/login \
  -H "Content-Type: application/json" \
  -d '{"phone":"13800000000","password":"123456"}'

# 拿到的 token 替换 <TOKEN> 后查询模型列表
curl http://localhost:8000/api/v1/models?capability=image.text2img \
  -H "Authorization: Bearer <TOKEN>"

# 创建文生图任务（异步，需 Worker 运行）
curl -X POST http://localhost:8000/api/v1/tasks \
  -H "Authorization: Bearer <TOKEN>" -H "Content-Type: application/json" \
  -d '{"capability":"image.text2img","modelId":"model-b-lite","input":{"prompt":"赛博朋克风格的猫"},"async":true}'
```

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
