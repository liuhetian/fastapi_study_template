import os
from multiprocessing import shared_memory
from loguru import logger

class SharedMemoryManager:

    # use for simple sync between processes
    # the value should between 0 and 255
    # if you need more complex sync, consider :
    # complex a little: from multiprocessing.shared_memory import ShareableList
    # complex a lot: from multiprocessing.managers import SharedMemoryManager
    # doc: https://docs.python.org/3.13/library/multiprocessing.shared_memory.html
    # very complex: use redis 

    def __init__(self):

        self.regis = {
            'running': 0,  # 终止运行标志
            'config': 1,  # 配置表
            'use_model': 2,  # 使用模型发生变化
            'config1': 3,  # 配置表1
            'config2': 4,  # 配置表2
        }

        if shm_name := os.getenv("SHM_NAME"):  # 正常由gunicorn传入
            logger.success(f'连接到已存在的共享内存: {shm_name}')
            self.owns_memory = False 
            params = {'name': shm_name, 'create': False, 'track': False}
        else:
            logger.success(f'创建新的共享内存')
            self.owns_memory = True
            params = {'create': True, 'size': 30}
        self._shm = shared_memory.SharedMemory(**params)
        if self.owns_memory:
            self._shm.buf[0] = 0  # 初始化共享内存
        self.tag = list(self._shm.buf)


    def __getitem__(self, key):
        index = self.regis[key]
        return self._shm.buf[index]  # 直接读取最新

    def need_upgrade(self, key, sync=False):
        index = self.regis[key]
        need_upgrade = self.tag[index] != self._shm.buf[index]  
        if need_upgrade and sync:
            # 直接修改，避免惊群效应
            self.tag[index] = self._shm.buf[index]
        return need_upgrade


    def push(self, key, value:int | None = None, delta:int | None = None):
        if (value is None) == (delta is None):
            raise ValueError(f'value和delta不能同时传入/不传，{value = } {delta = }')
        index = self.regis[key]
        if delta:
            old_value = self.tag[index]
            new_value = old_value + delta
        else:
            new_value = value 
        self._shm.buf[index] = new_value % 255
        self.tag[index] = new_value   
        return new_value        
    
    def __del__(self):
        logger.debug(f'clean up shm')
        self._shm.close()
        if self.owns_memory:
            self._shm.unlink()


shm = SharedMemoryManager()