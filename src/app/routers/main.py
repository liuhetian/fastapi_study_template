import asyncio
from loguru import logger
from typing import Annotated
from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio.session import AsyncSession
from fastapi.responses import StreamingResponse

from ..utils.shm import shm
from ..utils.runner import runner
from ..database import get_session
from ..models import Response 
from ..models.task1 import HeroCreate, Hero, ResponseData
from ..utils.localtable import tables

router = APIRouter(tags=['主页'], prefix='/main')

@router.post('/', response_model=Response[ResponseData])
async def add_hero(
    hero: HeroCreate,
    session: Annotated[AsyncSession, Depends(get_session)],
):
    config1 = tables['config1']
    logger.debug(config1)  # use config table in memory

    use_model = shm['use_model']

    hero_db = Hero.model_validate(hero)
    session.add(hero_db)
    await session.commit()

    # 获取最新数据
    await session.refresh(hero_db)
    
    # 模拟一些耗时操作，比如调用模型，
    # 尽量避免
    await session.close()  # 耗时操作前手动关闭会话，避免连接池耗尽
    await asyncio.sleep(1)
    logger.debug(f'耗时操作完成')

    res = ResponseData(exec_time=1, use_model=use_model, **hero_db.model_dump())
    return Response(data=res)


@router.put('/use_model')
async def put_use_model(
    session: Annotated[AsyncSession, Depends(get_session)],
):
    # 通过共享内存，快速提醒gunicorn的所有进程更新配置
    # 如果是分布式部署，那么还是需要将共享内存改为redis 
    
    new_value = shm.push('use_model', delta=1)
    return Response(data={'new_value': new_value})



@router.get('/use_model')
async def get_use_model(
    session: Annotated[AsyncSession, Depends(get_session)],
):
    value = shm['use_model']
    return Response(data={'value': value})


tables_enum = tables.get_table_enum()
    
@router.put('/update_table/{table_name}')
async def put_update_table(
    table_name: tables_enum,
    session: Annotated[AsyncSession, Depends(get_session)],
):
    await tables.update_table(table_name)
    logger.debug(tables[table_name])
    return Response(data={'table_name': table_name})



# 流式传输
@router.get('/stream')  # response_model=Response[ResponseData]
async def stream_sentiment(
    # data: RequestData,
    get_session: Annotated[AsyncSession, Depends(get_session)],
):
    async def stream_response():
        for i in range(30):
            if not runner:
                # 进行一些清理工作
                logger.info('🛑 stop streaming and clean up')
                yield f"data: {Response(code=1, message='stop streaming').model_dump_json()}\n\n"
                break
            await asyncio.sleep(1)
            value = shm['config']
            res = Response(data=ResponseData(exec_time=i, use_model=value))
            # 按照SSE标准格式化输出
            yield f"data: {res.model_dump_json()}\n\n"

    return StreamingResponse(
        stream_response(),
        media_type='text/event-stream',
        headers={
            'Cache-Control': 'no-cache',
            'Connection': 'keep-alive',
            'X-Accel-Buffering': 'no',
        }
    )



