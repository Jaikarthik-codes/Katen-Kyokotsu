from sqlalchemy import Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, Timestamps, UUIDPk


class Category(UUIDPk, Timestamps, Base):
    __tablename__ = "categories"

    name: Mapped[str] = mapped_column(String(100), unique=True)
    color: Mapped[str] = mapped_column(String(9), default="#A8A29E", server_default="#A8A29E")
    icon: Mapped[str] = mapped_column(String(50), default="tag", server_default="tag")
    position: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
