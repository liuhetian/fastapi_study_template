from pydantic import BaseModel

class Response[T](BaseModel):
    code: int = 0
    success: bool = True
    message: str = 'success'
    data: T | dict = {}

