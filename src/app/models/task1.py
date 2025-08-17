from sqlmodel import Field, SQLModel
from pydantic import BaseModel

class BaseData(SQLModel):
    game_cd: int 
    user_id: int

class RequestData(BaseData):
    ...

class Data(BaseData, table=True):
    id: int = Field(default=None, primary_key=True)

class ResponseData(BaseModel):
    exec_time: int
    use_model: int