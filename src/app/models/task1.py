from sqlmodel import Field, SQLModel
from pydantic import BaseModel

# Superhero themed models (following FastAPI docs style)
class HeroBase(SQLModel):
    name: str
    secret_name: str
    age: int | None = None

class HeroCreate(HeroBase):
    ...

class Hero(HeroBase, table=True):
    id: int = Field(default=None, primary_key=True)

# Keep a generic response wrapper payload but carry superhero fields for learning
class ResponseData(BaseModel):
    exec_time: int
    use_model: int
    id: int | None = None
    name: str | None = None
    secret_name: str | None = None
    age: int | None = None