from typing import Annotated
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

HexColor = Annotated[str, Field(pattern=r"^#[0-9A-Fa-f]{6}$")]
Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=40)]
Icon = Annotated[str, Field(min_length=1, max_length=30)]


class CategoryIn(BaseModel):
    name: Name
    color: HexColor
    icon: Icon


class CategoryPatch(BaseModel):
    name: Name | None = None
    color: HexColor | None = None
    icon: Icon | None = None


class CategoryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    color: str
    icon: str
    position: int
