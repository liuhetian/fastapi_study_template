import os, asyncio, time
from fastapi import FastAPI, BackgroundTasks, Request
from starlette.middleware.cors import CORSMiddleware
from multiprocessing import shared_memory
from contextlib import asynccontextmanager
from loguru import logger
from sqlmodel import SQLModel
import sentry_sdk

from .database import async_engine
from .routers.main import router as main_router
from .utils.shm import shm
from .config import settings, app_configs


@asynccontextmanager
async def lifespan(app: FastAPI):
    try:
        # create tables if not exists
        async with async_engine.begin() as conn:
            await conn.run_sync(SQLModel.metadata.create_all)
        yield
    finally:
        ... 
        
if settings.ENVIRONMENT.is_deployed:
    sentry_sdk.init(
        dsn=settings.SENTRY_DSN,
        environment=settings.ENVIRONMENT,
        # send_default_pii=True,
    )

app = FastAPI(lifespan=lifespan, **app_configs)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_origin_regex=settings.CORS_ORIGINS_REGEX,
    allow_credentials=True,
    allow_methods=("GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"),
    allow_headers=settings.CORS_HEADERS,
)

app.include_router(main_router)