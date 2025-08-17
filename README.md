AICS-UST2 · FastAPI 模板（异步 Postgres / 优雅流式 / 共享内存 / SQLModel）

### 亮点特性

- **异步 Postgres**: 基于 SQLModel + SQLAlchemy Async（驱动 `asyncpg`），支持 `AsyncSession` 与自动建表，连接池参数开箱可调。
- **优雅的流式传输（SSE，含停止）**: 使用 `StreamingResponse` 输出标准 `text/event-stream`，配合 `GracefulRunner` 支持收到停止信号时发送最后一条“停止”事件并清理资源。
- **Gunicorn 多进程共享内存通信**: 通过 `multiprocessing.shared_memory` 在多个 worker 之间做轻量共享状态（如开关/配置），无需外部服务；提供简单的增量更新与读取接口。分布式部署可无缝切换到 Redis。
- **SQLModel 继承风格（最新文档）**: 通过 `BaseData` 作为基类统一字段，`Data(table=True)` 声明表，`RequestData` 作为入参模型，风格整洁、类型友好。
- **统一响应模型**: `Response[T]` 泛型响应壳，配合 Pydantic v2 使用，接口返回结构一致。
- **配置集中化**: 使用 `pydantic-settings` 管理 `.env`，含 `ENVIRONMENT` 枚举、CORS、Sentry（在 STAGING/GOLD 环境强制校验 `SENTRY_DSN`）。

### 目录结构（节选）

```
entrepoints/
  ├─ gunicorn.sh                  # 生产启动脚本（uv + gunicorn）
  └─ gunicorn_config.py           # Gunicorn 配置（含共享内存初始化）
src/app/
  ├─ main.py                      # FastAPI 应用入口（自动建表/CORS/路由注册）
  ├─ config.py                    # 配置中心（ENV/Sentry/CORS/DB 等）
  ├─ database.py                  # 异步/同步 Engine 与 AsyncSession 提供器
  ├─ models/
  │   ├─ __init__.py              # Response[T]
  │   └─ task1.py                 # BaseData/RequestData/Data/ResponseData
  ├─ routers/
  │   └─ main.py                  # 业务路由（DB 写入 / 共享内存 / 流式传输）
  └─ utils/
      ├─ shm.py                   # 共享内存工具（跨 worker 同步简单状态）
      └─ runner.py                # 优雅停止（信号 -> 流式停止）
```

### 环境准备

- Python: `>= 3.13`
- 推荐使用 `uv`（极速 Python 包管理器）

```bash
# 安装依赖
uv sync

# 或使用 pip（需自行创建虚拟环境）
pip install -r <(python -m piptools compile pyproject.toml)  # 可按需调整
```

创建 `.env`（示例）：

```env
ENVIRONMENT=DEV

# 同步与异步 DSN（Postgres）
DATABASE_URL=postgresql://user:pass@localhost:5432/dbname
DATABASE_ASYNC_URL=postgresql+asyncpg://user:pass@localhost:5432/dbname

# 在 STAGING/GOLD 环境必须提供
# SENTRY_DSN=https://<key>@sentry.io/<project>

# 可选：允许跨域
# CORS_ORIGINS=["*"]
# CORS_HEADERS=["*"]
```

### 启动

- 开发（自动重载）：

```bash
uv run uvicorn src.app.main:app --reload --host 0.0.0.0 --port 8000
```

- 生产（Gunicorn，多进程 + 共享内存）：

```bash
uv run bash entrepoints/gunicorn.sh
# 等价：
uv run gunicorn -k uvicorn.workers.UvicornWorker \
  -c entrepoints/gunicorn_config.py src.app.main:app
```

Gunicorn 启动时会在 `on_starting` 中创建/连接名为 `gunicorn_shared_mem` 的共享内存，并设置 `SHM_NAME` 环境变量，应用内 `utils/shm.py` 会自动接入该段内存做跨 worker 通信。

### API 速览

- 基础路由前缀：`/main`

1) 写入示例（异步 DB）

```http
POST /main/
Content-Type: application/json

{
  "game_cd": 1,
  "user_id": 42
}
```

2) 跨进程“配置”切换（共享内存）

```bash
# 读取当前值
curl http://localhost:8000/main/use_model

# 自增并返回新值
curl -X PUT http://localhost:8000/main/use_model
```

3) 流式传输（SSE）

```bash
curl -N http://localhost:8000/main/stream
# 输出示例：
# data: {"code":0,"success":true,"message":"success","data":{"exec_time":0,"use_model":1}}
# data: {"code":0,"success":true,"message":"success","data":{"exec_time":1,"use_model":1}}
# ...
# data: {"code":1,"success":true,"message":"stop streaming","data":{}}
```

说明：
- 服务收到关闭信号（SIGINT/SIGTERM）后，流式会优雅结束并发送一次“stop streaming”事件，避免连接悬挂或数据错乱。
- 若你在自己的长流任务中使用 `GracefulRunner`，建议在应用生命周期中注册信号处理：

```python
# src/app/main.py（示例片段）
from .utils.runner import runner

@asynccontextmanager
async def lifespan(app: FastAPI):
    runner.setup_signal_handlers()
    async with async_engine.begin() as conn:
        await conn.run_sync(SQLModel.metadata.create_all)
    yield
```

### 关键实现点

- 异步数据库（`src/app/database.py`）
  - `create_async_engine` + `async_sessionmaker`
  - 启动时自动建表：`SQLModel.metadata.create_all`
  - 连接池可通过环境变量调整（大小、TTL、pre_ping、max_overflow）

- 共享内存（`src/app/utils/shm.py`）
  - 以字节位作为寄存器（如 `running/config/use_model`），值域 0-255 循环
  - `push(key, value|delta)` 原子式写入并返回新值；`__getitem__` 读取最新值
  - 单机多进程轻量同步；分布式推荐改为 Redis

- 流式传输（`src/app/routers/main.py`）
  - SSE 标准输出：`yield f"data: {json}\n\n"`
  - 在循环中检查 `runner` 状态与共享内存开关，必要时发送停止事件并清理

- SQLModel 继承风格（`src/app/models/task1.py`）
  - `BaseData` 统一字段；`Data(table=True)` 声明表；`RequestData` 作为入参模型
  - 响应模型 `ResponseData`，配合统一响应壳 `Response[T]`

- 配置与安全（`src/app/config.py`）
  - `ENVIRONMENT` 枚举：`DEV/QA/STAGING/GOLD`
  - STAGING/GOLD 强制要求 `SENTRY_DSN`，否则启动即报错
  - CORS、OpenAPI、root_path 可按环境开关

### 常见问题（FAQ）

- 如何将共享内存换成 Redis？
  - 在 `utils/shm.py` 替换为 Redis 客户端（如 `aioredis`），并按需实现 `__getitem__/push` 接口。

- 流式任务在关停时还会占用很久？
  - 确保在生命周期里调用了 `runner.setup_signal_handlers()`，并在流循环里检查 `runner` 状态及时退出。

### 许可证

未明确指定许可证，可按需添加。


