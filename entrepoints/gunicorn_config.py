# gunicorn_config.py
import os
import multiprocessing
from loguru import logger
from multiprocessing import shared_memory
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


os.environ['USE_GUNICORN'] = '1'  # 用于在子进程中判断是否使用gunicorn

try:
    from prometheus_client import multiprocess

    def child_exit(_, worker):
        multiprocess.mark_process_dead(worker.pid)

except ImportError:
    pass

class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env", env_file_encoding="utf-8", extra="ignore"
    )

    host: str = "0.0.0.0"
    port: int = 8000
    bind: str | None = None

    workers_per_core: int = Field(1)
    max_workers: int | None = 2
    web_concurrency: int | None = None

    graceful_timeout: int = 120
    timeout: int = 120
    keepalive: int = 5
    log_level: str = "INFO"
    # log_config: str = "/src/logging_production.ini"  # 这里得改一下

    @property
    def computed_bind(self) -> str:
        return self.bind if self.bind else f"{self.host}:{self.port}"

    @property
    def computed_web_concurrency(self) -> int:
        cores = multiprocessing.cpu_count()
        default_web_concurrency = self.workers_per_core * cores + 1

        if self.web_concurrency:
            assert self.web_concurrency > 0
            return self.web_concurrency
        else:
            web_concurrency = max(default_web_concurrency, 2)
            if self.max_workers:
                return min(web_concurrency, self.max_workers)

            return web_concurrency


settings = Settings()

# Gunicorn config variables
loglevel = settings.log_level
workers = settings.computed_web_concurrency
bind = settings.computed_bind
worker_tmp_dir = "/dev/shm"
graceful_timeout = settings.graceful_timeout
timeout = settings.timeout
keepalive = settings.keepalive
# logconfig = settings.log_config

SHM_NAME = "gunicorn_shared_mem"

def on_starting(server):
    # 尝试连接到已存在的共享内存，如果不存在则创建新的
    try:
        smn = shared_memory.SharedMemory(
            name=SHM_NAME,
            create=True,
            size=30,
            track=False,
        )
        smn.buf[0] = 0  # 初始化共享内存
        server._shared_memory = smn
        logger.success(f"创建新的共享内存: {SHM_NAME}")
    except FileExistsError:
        logger.success(f"连接到已存在的共享内存: {SHM_NAME}")
        pass  
    os.environ["SHM_NAME"] = SHM_NAME

def on_exit(server):
    shm: None | shared_memory.SharedMemory = getattr(server, "_shared_memory", None)
    if shm is not None:
        try:
            shm.close()
            logger.debug(f"已关闭共享内存连接: {SHM_NAME}，但保留内存段供后续使用")
        except Exception as e:
            logger.error(f"关闭共享内存时出错: {e}")