## AICS-UST2：FastAPI 教学模板（流式传输 + 共享数据设计）

本项目是一个面向教学与内网业务实践的 FastAPI 模板，展示了：

- 优雅的 Server-Sent Events（SSE）流式传输
- 多进程间共享数据的高效设计与实现（基于 Python `multiprocessing.shared_memory`）
- 配置表本地内存缓存 + 共享内存触发增量更新
- 业务数据持久化到 PostgreSQL，异步访问（`SQLModel` + `asyncpg`）
- Gunicorn 多进程部署与共享内存初始化


### 目录结构（节选）

- `src/app/main.py`：FastAPI 应用入口（包含 lifespan、路由装载、CORS、Sentry）
- `src/app/routers/main.py`：示例路由，覆盖 CRUD、SSE 流、共享内存读写、配置表更新
- `src/app/utils/shm.py`：共享内存管理器 `SharedMemoryManager`
- `src/app/utils/localtable.py`：本地配置表缓存 `ConfigTable`（Pandas DataFrame 存内存）
- `src/app/utils/runner.py`：优雅退出与流式传输的停止机制 `GracefulRunner`
- `src/app/models/task1.py`：示例数据模型（`SQLModel` + `pydantic`）
- `src/app/database.py`：PostgreSQL 连接与异步会话
- `src/app/config.py`：应用配置（环境、CORS、Sentry、数据库等）
- `entrepoints/gunicorn_config.py`：Gunicorn 配置（含共享内存段创建/连接）
- `entrepoints/gunicorn.sh`：生产启动脚本（`uv run gunicorn ...`）
- `src/tools/generate_config.py`：生成示例配置表 `config1`/`config2`


## 设计理念（共享数据）

根据访问频率与数据复杂度划分存储策略：

- 高频读取、结构简单的数据（如“是否切换备用模型”的开关，或小型配置表）：
  - 使用共享内存作为“跨进程信号/小量状态”的单一事实来源，例如 `use_model`。
  - 或者把完整配置表常驻进程内存（`ConfigTable` 将表以 DataFrame 缓存），仅用共享内存做“是否需要更新”的轻量通知。
  - 通过 `need_upgrade(sync=True)` 的同步标签，避免进程同时触发更新造成“惊群效应”。

- 低频读取或无法常驻内存的数据（正常业务数据、用户信息等）：
  - 存入 PostgreSQL，通过异步会话访问。

当需要分布式跨机器同步时，可将共享内存替换为 Redis 等外部中间件；当前实现针对同机多进程（Gunicorn）场景做了极简与高性能的权衡。


### 关键实现

- 共享内存管理器：`src/app/utils/shm.py`
  - 维护一个 `regis` 索引表，将逻辑键（如 `use_model`/`config1`）映射到共享内存中的字节位。
  - `__getitem__(key)` 直接从共享内存读取最新值，延迟极低。
  - `need_upgrade(key, sync=True)`：基于本地 `tag` 与共享内存对比判断是否需要更新；`sync=True` 时会抢先同步本地 `tag`，以减少并发更新风暴。
  - `push(key, value|delta)`：写入共享内存，同时更新本地 `tag`，值范围 0-255（环形计数）。

- 配置表缓存：`src/app/utils/localtable.py`
  - 进程启动时，使用同步引擎把 `config1`/`config2` 读入内存（Pandas DataFrame）。
  - 读取 `tables[table_name]` 时，如果共享内存提示该表需要更新，则异步刷新。
  - 显式调用 `update_table(table_name)` 会执行更新逻辑并 `shm.push(table_name, delta=1)` 通知其他进程。

- 流式传输与优雅退出：
  - `src/app/routers/main.py` 的 `/main/stream` 采用 SSE，按秒推送；
  - `src/app/utils/runner.py` 的 `GracefulRunner` 捕获 SIGINT/SIGTERM，置位后流式协程检测到状态会“主动收尾并结束推送”，缩短关停时间，避免 FD 争用。

- 多进程初始化（Gunicorn）：`entrepoints/gunicorn_config.py`
  - `on_starting` 在主进程创建或连接共享内存段，并通过 `SHM_NAME` 环境变量传递给子进程。
  - `worker_tmp_dir=/dev/shm`，降低临时文件 IO 开销。


## 快速开始

### 1. 环境准备

- Python ≥ 3.13（见 `pyproject.toml`）
- 推荐安装 [`uv`](https://github.com/astral-sh/uv) 作为包管理与运行工具（也可用 `pip`）

```bash
# 使用 uv
uv sync

# 或使用 pip
python -m venv .venv && source .venv/bin/activate
pip install -e .
```

### 2. 数据库配置

配置文件读取环境变量（见 `src/app/config.py`）：

- `DATABASE_URL`（同步）
- `DATABASE_ASYNC_URL`（异步）

示例（`.env`）：

```bash
DATABASE_URL=postgresql+psycopg2://user:password@localhost:5432/aics
DATABASE_ASYNC_URL=postgresql+asyncpg://user:password@localhost:5432/aics
ENVIRONMENT=DEV
```

首次生成示例配置表（`config1`/`config2`）：

```bash
uv run python src/tools/generate_config.py
```

应用启动时会自动创建业务表（见 `src/app/main.py` lifespan）。

### 3. 本地开发启动

```bash
uv run uvicorn src.app.main:app --reload --host 0.0.0.0 --port 8000
```

访问文档：`http://localhost:8000/docs`

### 4. 生产启动（Gunicorn）

```bash
bash entrepoints/gunicorn.sh

# 可覆盖变量：
# MODULE_NAME=src.app.main VARIABLE_NAME=app \
# GUNICORN_CONF=entrepoints/gunicorn_config.py \
# WORKER_CLASS=uvicorn.workers.UvicornWorker
```


## 示例 API

- 创建英雄（示例业务，写 PostgreSQL）

```bash
curl -X POST http://localhost:8000/main/ \
  -H 'Content-Type: application/json' \
  -d '{"name":"a","secret_name":"sa","age":18}'
```

- 读取/更新共享内存开关 `use_model`

```bash
curl http://localhost:8000/main/use_model
curl -X PUT http://localhost:8000/main/use_model
```

- 更新配置表并通知所有进程（避免惊群）

```bash
curl -X PUT http://localhost:8000/main/update_table/config1
```

- SSE 流式推送（按秒推送，优雅停止）

```bash
curl -N http://localhost:8000/main/stream
```


## 实践要点与注意事项

- 共享内存值为单字节（0-255），`delta` 自增时会按 255 取模。
- 如需新增共享键，请在 `src/app/utils/shm.py` 的 `regis` 中登记，并确保共享段容量充足（`size`）。
- `ConfigTable` 将配置表缓存为 DataFrame，适合体量小、读取频繁的表；更新频率低且可接受最终一致性。
- 长耗时操作前可主动关闭数据库会话，避免连接池被占满（示例见 `src/app/routers/main.py`）。
- 分布式（多机）时，应以 Redis 等替代本地共享内存做跨进程/跨主机通知。


## 依赖

见 `pyproject.toml`：`fastapi`、`uvicorn`、`sqlmodel`、`asyncpg`、`psycopg2`、`pandas`、`loguru`、`pydantic-settings`、`sentry-sdk`、`gunicorn` 等。


## 许可

仅用于教学与内部演示，可自由在组织内复用、改造。


