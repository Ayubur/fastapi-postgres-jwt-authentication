from enum import Enum


class ResponseType(str, Enum):
    RESULT = "RESULT"
    ERROR = "ERROR"
