from typing import Any, Generic, Optional, TypeVar

from pydantic import BaseModel

from app.core.enums import ResponseType

T = TypeVar("T")


class APIResponse(BaseModel, Generic[T]):
    type: ResponseType
    message: str
    result: Optional[T] = None
    error: Optional[Any] = None
    code: int
