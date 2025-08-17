# we have many config tables, and the update frequency is not high.
# if we read them from database every time, it will cost a lot of performance.
# we want to cache some of them in memory.

from functools import wraps
from enum import Enum
import pandas as pd
from loguru import logger

from .shm import shm  
from ..database import sync_engine


class ConfigTable:

    def __init__(self):
        self.tables = {
            tn: pd.read_sql(
                tn, 
                sync_engine, 
                index_col=index_col
            )
            for tn, index_col in []
        } 

    def __getitem__(self, table_name: str) -> pd.DataFrame:
        # check if the table should be updated
        # when use `tables[table_name]`, it will check if the table should be updated
        if table_name not in self.tables:
            raise KeyError(f'Table {table_name} not found')
        
        if not shm.is_latest(table_name, sync=True):
            self.tables[table_name] = ...  # read config table from db 

        return self.tables[table_name]
    
    # update may cost some time, 
    # for example, read data from google sheet, do some calculation, etc.
    # finally, we save the result to the database
    async def update_table(self, table_name: str):
        # update logic
        self.tables[table_name] = ...  # your update logic

        # update shm, notify other processes that this table has changed
        shm.push(table_name, delta=1)

    def get_table_enum(self):
        """获取所有表名的枚举类，用于在router中使用"""
        # 获取所有表名
        table_names = list(self.master_table.index)
        
        # 创建枚举值字典，将表名转换为合法的枚举成员名
        enum_dict = {}
        for table_name in table_names:
            # 将表名转换为合法的枚举成员名
            # 替换特殊字符，确保是合法的Python标识符
            enum_name = table_name.replace(' ', '_').replace('-', '_').replace('/', '_')
            # 如果以数字开头，则添加前缀
            if enum_name[0].isdigit():
                enum_name = f'T_{enum_name}'
            enum_dict[enum_name] = table_name
        
        # 动态创建枚举类
        TableEnum = Enum('TableEnum', enum_dict)
        return TableEnum
    
tables = ConfigTable()