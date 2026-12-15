from typing import Annotated

from pydantic import BaseModel, Field, StringConstraints

Endpoint = Annotated[str, StringConstraints(max_length=1000, pattern=r"^https://\S+$")]
Key = Annotated[str, Field(min_length=1, max_length=255)]


class PushKeys(BaseModel):
    p256dh: Key
    auth: Key


class SubscribeIn(BaseModel):
    endpoint: Endpoint
    keys: PushKeys


class UnsubscribeIn(BaseModel):
    endpoint: Endpoint


class PublicKeyOut(BaseModel):
    public_key: str


class SendReportOut(BaseModel):
    sent: int
    removed: int
    failed: int
