from typing import AsyncGenerator
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker
from sqlalchemy.ext.asyncio.session import AsyncSession
from sqlmodel import SQLModel, create_engine, Session
from .config import settings

async_engine = create_async_engine(
    str(settings.DATABASE_ASYNC_URL),
    echo=settings.ENVIRONMENT.is_debug,
    pool_recycle=settings.DATABASE_POOL_TTL,
    pool_size=settings.DATABASE_POOL_SIZE,
    pool_pre_ping=settings.DATABASE_POOL_PRE_PING,
    max_overflow=settings.DATABASE_POOL_MAX_OVERFLOW,
    future=True,
)

sync_engine = create_engine(
    str(settings.DATABASE_URL),
    echo=settings.ENVIRONMENT.is_debug,
    pool_recycle=settings.DATABASE_POOL_TTL,
    pool_size=settings.DATABASE_POOL_SIZE,
    pool_pre_ping=settings.DATABASE_POOL_PRE_PING,
    max_overflow=settings.DATABASE_POOL_MAX_OVERFLOW,
    future=True,
)


async_session = async_sessionmaker(async_engine, expire_on_commit=False)

async def create_db_and_tables():
    """创建数据库和表"""
    async with async_engine.begin() as conn:
        await conn.run_sync(SQLModel.metadata.create_all)
        # 如果有多个连接，每个连接创建各自的表
        # await conn.run_sync(SQLModel.metadata.create_all, tables=[Table1.__table__, Table2.__table__])

async def get_session() -> AsyncGenerator[AsyncSession, None]:
    """获取数据库会话"""
    async with async_session() as session:
        yield session





