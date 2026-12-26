from pydantic import BaseModel, field_validator
from typing import Literal

class ChatMessage(BaseModel):
    role : Literal["assistant","user"]
    content : str

    @field_validator("content")
    @classmethod
    def validate_content(cls,value):
        if not value.strip():
            raise ValueError("Message content cannot be empty")


        return value

    
class ChatRequest(BaseModel):
    messages: list[ChatMessage]

