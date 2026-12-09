"""Validated request bodies for the HTTP API."""
from pydantic import BaseModel, ConfigDict, Field, HttpUrl


class StreamStartRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    url: HttpUrl
    type: str = Field(default="auto", pattern="^(auto|youtube|mjpeg|rtsp)$")


class SettingsUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    confidence: float = Field(ge=0.1, le=0.95)
