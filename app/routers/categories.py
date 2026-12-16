import uuid

from fastapi import APIRouter, Depends, Response
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.errors import Conflict, NotFound
from app.db.session import get_db
from app.deps import require_device
from app.models import Category
from app.schemas.category import CategoryIn, CategoryOut, CategoryPatch

router = APIRouter(
    prefix="/categories", tags=["categories"], dependencies=[Depends(require_device)]
)


def _check_duplicate(db: Session, name: str, exclude_id: uuid.UUID | None = None) -> None:
    stmt = select(Category.id).where(func.lower(Category.name) == name.lower())
    if exclude_id is not None:
        stmt = stmt.where(Category.id != exclude_id)
    if db.scalars(stmt).first() is not None:
        raise Conflict(code="duplicate_name", message=f"A category named '{name}' already exists.")


def _get_or_404(db: Session, category_id: uuid.UUID) -> Category:
    category = db.get(Category, category_id)
    if category is None:
        raise NotFound(code="not_found", message="Category not found.")
    return category


@router.get("", response_model=list[CategoryOut])
def list_categories(db: Session = Depends(get_db)) -> list[Category]:
    return list(db.scalars(select(Category).order_by(Category.position, Category.name)))


@router.post("", response_model=CategoryOut, status_code=201)
def create_category(body: CategoryIn, db: Session = Depends(get_db)) -> Category:
    _check_duplicate(db, body.name)
    max_pos = db.scalar(select(func.max(Category.position)))
    category = Category(
        name=body.name,
        color=body.color,
        icon=body.icon,
        position=0 if max_pos is None else max_pos + 1,
    )
    db.add(category)
    db.flush()
    db.commit()
    return category


@router.patch("/{category_id}", response_model=CategoryOut)
def patch_category(
    category_id: uuid.UUID, body: CategoryPatch, db: Session = Depends(get_db)
) -> Category:
    category = _get_or_404(db, category_id)
    if body.name is not None:
        _check_duplicate(db, body.name, exclude_id=category.id)
        category.name = body.name
    if body.color is not None:
        category.color = body.color
    if body.icon is not None:
        category.icon = body.icon
    db.flush()
    db.commit()
    return category


@router.delete("/{category_id}", status_code=204)
def delete_category(category_id: uuid.UUID, db: Session = Depends(get_db)) -> Response:
    category = _get_or_404(db, category_id)
    db.delete(category)  # routines.category_id is ON DELETE SET NULL
    db.flush()
    db.commit()
    return Response(status_code=204)
