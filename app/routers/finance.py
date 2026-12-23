from datetime import date
from decimal import Decimal
from typing import Any, Literal
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy import func
from sqlalchemy.orm import Session
from app.database import get_db
from app.deps import get_current_user
from app.models import (
    BusinessProject,
    Category,
    CategoryPreference,
    IndustryTemplate,
    ProjectCategory,
    Transaction,
    TransactionType,
    User,
)
from app.services.template_service import (
    BASE_SYSTEM_CODES,
    apply_template_to_project,
    attach_seeds_to_project,
    ensure_project_category_link,
    ensure_system_catalog_seeded,
    get_project_attached_category_ids,
    list_industry_templates,
    merge_categories,
    preview_template_for_project,
)

router = APIRouter(tags=["Finance"])


class CategorySeed(BaseModel):
    name: str = Field(min_length=2, max_length=48)
    type: TransactionType
    system_code: str | None = Field(default=None, max_length=64)


class ProjectIn(BaseModel):
    name: str = Field(min_length=2, max_length=60)
    description: str | None = Field(default=None, max_length=120)
    is_active: bool = True
    template_code: str | None = Field(default=None, max_length=64)
    template_resolutions: dict[str, dict[str, Any]] | None = None
    categories: list[CategorySeed] = Field(default_factory=list)


class CategoryIn(BaseModel):
    name: str = Field(min_length=2, max_length=48)
    type: TransactionType
    is_active: bool = True


class CategoryUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=48)
    is_active: bool | None = None


class TemplateApplyIn(BaseModel):
    resolutions: dict[str, dict[str, Any]] = Field(default_factory=dict)
    skip_ambiguous: bool = False


class CategoryMergeIn(BaseModel):
    source_category_id: int
    target_category_id: int
    delete_source: bool = True


class TransactionIn(BaseModel):
    project_id: int
    category_id: int
    type: TransactionType
    amount: Decimal = Field(gt=0, lt=Decimal("1000000000000"))
    date_fact: date
    date_period: date
    comment: str | None = Field(default=None, max_length=255)
    attachment_url: str | None = Field(default=None, max_length=500)


def project_dto(x):
    return {"id": x.id, "name": x.name, "description": x.description, "is_active": x.is_active}


def category_dto(x, is_active=None):
    return {
        "id": x.id,
        "system_code": x.system_code,
        "name": x.name,
        "description": x.description,
        "type": x.type.value,
        "is_system": x.is_system,
        "is_active": x.is_active if is_active is None else is_active,
        "project_id": x.project_id,
    }


def effective_category_active(
    db: Session,
    category: Category,
    user: User,
    project_id: int | None = None,
) -> bool:
    if project_id is not None:
        link = (
            db.query(ProjectCategory)
            .filter_by(project_id=project_id, category_id=category.id)
            .first()
        )
        if link is not None:
            if not link.is_active:
                return False
            if category.is_system:
                preference = (
                    db.query(CategoryPreference)
                    .filter_by(user_id=user.id, category_id=category.id)
                    .first()
                )
                return preference.is_active if preference else category.is_active
            return category.is_active

    if category.is_system:
        preference = (
            db.query(CategoryPreference)
            .filter_by(user_id=user.id, category_id=category.id)
            .first()
        )
        return preference.is_active if preference else category.is_active
    return category.is_active


def _is_category_accessible_for_project(
    db: Session,
    user: User,
    project_id: int,
    category: Category,
) -> bool:
    if category.user_id not in (None, user.id):
        return False
    if category.project_id in (None, project_id):
        return True
    link = (
        db.query(ProjectCategory.id)
        .filter_by(project_id=project_id, category_id=category.id)
        .first()
    )
    return link is not None


def transaction_dto(x):
    return {
        "id": x.id,
        "user_id": x.user_id,
        "project_id": x.project_id,
        "category_id": x.category_id,
        "type": x.type.value,
        "amount": float(x.amount),
        "date_fact": x.date_fact.isoformat(),
        "date_period": x.date_period.isoformat(),
        "comment": x.comment,
        "attachment_url": x.attachment_url,
        "created_at": x.created_at.isoformat() if x.created_at else None,
    }


@router.get("/api/templates")
def get_templates(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    if db.query(IndustryTemplate.id).first() is None:
        ensure_system_catalog_seeded(db)
        db.commit()
    return list_industry_templates(db)


@router.get("/api/projects/{project_id}/templates/{template_code}/preview")
def preview_project_template(
    project_id: int,
    template_code: str,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    project = db.query(BusinessProject).filter_by(id=project_id, user_id=user.id).first()
    if not project:
        raise HTTPException(404, "Проект не найден")
    if db.query(IndustryTemplate.id).first() is None:
        ensure_system_catalog_seeded(db)
        db.commit()
    try:
        return preview_template_for_project(db, user.id, project_id, template_code)
    except ValueError as exc:
        raise HTTPException(404, str(exc)) from exc


@router.post("/api/projects/{project_id}/templates/{template_code}/apply")
def apply_project_template(
    project_id: int,
    template_code: str,
    payload: TemplateApplyIn | None = None,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    project = db.query(BusinessProject).filter_by(id=project_id, user_id=user.id).first()
    if not project:
        raise HTTPException(404, "Проект не найден")
    if db.query(IndustryTemplate.id).first() is None:
        ensure_system_catalog_seeded(db)
    body = payload or TemplateApplyIn()
    try:
        result = apply_template_to_project(
            db=db,
            user_id=user.id,
            project_id=project_id,
            template_code=template_code,
            resolutions=body.resolutions,
            skip_ambiguous=body.skip_ambiguous,
        )
        db.commit()
        return result
    except ValueError as exc:
        db.rollback()
        raise HTTPException(422, str(exc)) from exc


@router.post("/api/categories/merge")
def merge_user_categories(
    payload: CategoryMergeIn,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    try:
        result = merge_categories(
            db=db,
            user_id=user.id,
            source_category_id=payload.source_category_id,
            target_category_id=payload.target_category_id,
            delete_source=payload.delete_source,
        )
        db.commit()
        return result
    except ValueError as exc:
        db.rollback()
        raise HTTPException(422, str(exc)) from exc


@router.get("/api/projects")
def list_projects(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    return [
        project_dto(x)
        for x in db.query(BusinessProject)
        .filter(BusinessProject.user_id == user.id)
        .order_by(BusinessProject.id)
        .all()
    ]


@router.post("/api/projects", status_code=status.HTTP_201_CREATED)
def create_project(payload: ProjectIn, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    item = BusinessProject(
        user_id=user.id,
        name=payload.name.strip(),
        description=payload.description,
        is_active=payload.is_active,
    )
    db.add(item)
    db.flush()

    if payload.template_code or payload.categories:
        ensure_system_catalog_seeded(db)

    if payload.template_code:
        try:
            apply_template_to_project(
                db=db,
                user_id=user.id,
                project_id=item.id,
                template_code=payload.template_code,
                resolutions=payload.template_resolutions,
            )
        except ValueError as exc:
            db.rollback()
            raise HTTPException(404, str(exc)) from exc

    if payload.categories:
        attach_seeds_to_project(
            db=db,
            user_id=user.id,
            project_id=item.id,
            seeds=payload.categories,
        )

    try:
        db.commit()
    except Exception:
        db.rollback()
        raise
    db.refresh(item)
    return project_dto(item)


@router.patch("/api/projects/{project_id}")
def update_project(project_id: int, payload: ProjectIn, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    item = db.query(BusinessProject).filter_by(id=project_id, user_id=user.id).first()
    if not item:
        raise HTTPException(404, "Проект не найден")
    item.name, item.description, item.is_active = payload.name.strip(), payload.description, payload.is_active
    db.commit()
    db.refresh(item)
    return project_dto(item)


@router.delete("/api/projects/{project_id}", status_code=204)
def delete_project(project_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    item = db.query(BusinessProject).filter_by(id=project_id, user_id=user.id).first()
    if not item:
        raise HTTPException(404, "Проект не найден")
    if db.query(Transaction.id).filter_by(project_id=project_id, user_id=user.id).first():
        raise HTTPException(409, "Нельзя удалить проект, в котором уже есть операции")
    db.delete(item)
    db.commit()


@router.get("/api/categories")
def list_categories(
    project_id: int | None = None,
    include_inactive: bool = False,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    preferences = {
        row.category_id: row.is_active
        for row in db.query(CategoryPreference).filter_by(user_id=user.id).all()
    }

    if project_id is None:
        rows = (
            db.query(Category)
            .filter((Category.user_id == user.id) | (Category.user_id.is_(None)))
            .order_by(Category.type, Category.name)
            .all()
        )
        result = []
        for item in rows:
            active = preferences.get(item.id, item.is_active) if item.is_system else item.is_active
            if include_inactive or active:
                result.append(category_dto(item, active))
        return result

    project = db.query(BusinessProject).filter_by(id=project_id, user_id=user.id).first()
    if not project:
        raise HTTPException(404, "Проект не найден")

    links = db.query(ProjectCategory).filter_by(project_id=project_id).all()
    link_map = {link.category_id: link for link in links}

    linked_categories = (
        db.query(Category).filter(Category.id.in_(link_map.keys())).all()
        if link_map
        else []
    )
    has_linked_system = any(cat.is_system for cat in linked_categories)

    seen_ids: set[int] = set()
    collected: list[tuple[Category, bool]] = []

    # 1. Категории, подключённые к конкретному проекту через project_categories
    for cat in linked_categories:
        link = link_map[cat.id]
        if cat.is_system:
            active = link.is_active and preferences.get(cat.id, cat.is_active)
        else:
            active = link.is_active and cat.is_active
        collected.append((cat, active))
        seen_ids.add(cat.id)

    # 2. Legacy-категории проекта (если ещё не продублированы в project_categories)
    legacy_rows = (
        db.query(Category)
        .filter(Category.user_id == user.id, Category.project_id == project_id)
        .all()
    )
    for cat in legacy_rows:
        if cat.id not in seen_ids:
            collected.append((cat, cat.is_active))
            seen_ids.add(cat.id)

    # 3. Глобальные пользовательские статьи (project_id IS NULL)
    global_user_rows = (
        db.query(Category)
        .filter(
            Category.user_id == user.id,
            Category.project_id.is_(None),
            Category.is_system.is_(False),
        )
        .all()
    )
    for cat in global_user_rows:
        if cat.id not in seen_ids:
            collected.append((cat, cat.is_active))
            seen_ids.add(cat.id)

    # 4. Для проектов без подключённого шаблона показываем базовый набор системных статей
    if not has_linked_system:
        base_system_rows = (
            db.query(Category)
            .filter(
                Category.is_system.is_(True),
                Category.user_id.is_(None),
                (Category.system_code.in_(BASE_SYSTEM_CODES)) | (Category.system_code.is_(None)),
            )
            .all()
        )
        for cat in base_system_rows:
            if cat.id not in seen_ids:
                active = preferences.get(cat.id, cat.is_active)
                collected.append((cat, active))
                seen_ids.add(cat.id)

    collected.sort(key=lambda pair: (pair[0].type.value, pair[0].name.lower()))
    return [
        category_dto(cat, active)
        for cat, active in collected
        if include_inactive or active
    ]


@router.post("/api/projects/{project_id}/categories", status_code=201)
def create_project_category(
    project_id: int,
    payload: CategoryIn,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    project = db.query(BusinessProject).filter_by(id=project_id, user_id=user.id).first()
    if not project:
        raise HTTPException(404, "Проект не найден")
    clean_name = " ".join(payload.name.strip().split())
    if len(clean_name) < 2:
        raise HTTPException(422, "Название категории должно содержать не менее 2 символов")

    attached_ids = get_project_attached_category_ids(db, project_id)
    if attached_ids:
        existing_in_project = (
            db.query(Category)
            .filter(
                Category.id.in_(attached_ids),
                Category.type == payload.type,
                func.lower(Category.name) == clean_name.lower(),
            )
            .first()
        )
        if existing_in_project is not None:
            raise HTTPException(409, "Категория с таким названием уже существует в проекте")

    # Повторно используем существующую системную или пользовательскую статью того же типа без дубля
    reusable = (
        db.query(Category)
        .filter(
            ((Category.user_id == user.id) | (Category.user_id.is_(None))),
            Category.type == payload.type,
            func.lower(Category.name) == clean_name.lower(),
        )
        .order_by(Category.is_system.desc(), Category.id.asc())
        .first()
    )
    if reusable is not None:
        ensure_project_category_link(db, project_id, reusable.id, is_active=payload.is_active)
        db.commit()
        db.refresh(reusable)
        return category_dto(reusable, payload.is_active)

    item = Category(
        user_id=user.id,
        project_id=project_id,
        name=clean_name,
        type=payload.type,
        is_system=False,
        is_active=payload.is_active,
    )
    db.add(item)
    try:
        db.flush()
        ensure_project_category_link(db, project_id, item.id, is_active=payload.is_active)
        db.commit()
    except Exception:
        db.rollback()
        raise HTTPException(409, "Категория с таким названием уже существует в проекте")
    db.refresh(item)
    return category_dto(item)


@router.patch("/api/projects/{project_id}/categories/{category_id}")
def update_project_category(
    project_id: int,
    category_id: int,
    payload: CategoryUpdate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    project = db.query(BusinessProject).filter_by(id=project_id, user_id=user.id).first()
    if not project:
        raise HTTPException(404, "Проект не найден")

    link = (
        db.query(ProjectCategory)
        .filter_by(project_id=project_id, category_id=category_id)
        .first()
    )
    item = (
        db.query(Category)
        .filter(
            Category.id == category_id,
            ((Category.user_id == user.id) | (Category.user_id.is_(None))),
        )
        .first()
    )
    if not item or (link is None and item.project_id != project_id):
        raise HTTPException(404, "Категория проекта не найдена")

    if payload.name is not None:
        if item.is_system:
            raise HTTPException(403, "Системную категорию нельзя переименовать")
        clean_name = " ".join(payload.name.strip().split())
        if len(clean_name) < 2:
            raise HTTPException(422, "Название категории должно содержать не менее 2 символов")
        item.name = clean_name

    if payload.is_active is not None:
        if link is not None:
            link.is_active = payload.is_active
        if not item.is_system and item.project_id == project_id:
            item.is_active = payload.is_active

    try:
        db.commit()
    except Exception:
        db.rollback()
        raise HTTPException(409, "Категория с таким названием уже существует в проекте")
    db.refresh(item)
    return category_dto(item, effective_category_active(db, item, user, project_id=project_id))


@router.delete("/api/projects/{project_id}/categories/{category_id}", status_code=204)
def delete_project_category(
    project_id: int,
    category_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    project = db.query(BusinessProject).filter_by(id=project_id, user_id=user.id).first()
    if not project:
        raise HTTPException(404, "Проект не найден")

    link = (
        db.query(ProjectCategory)
        .filter_by(project_id=project_id, category_id=category_id)
        .first()
    )
    item = (
        db.query(Category)
        .filter(
            Category.id == category_id,
            ((Category.user_id == user.id) | (Category.user_id.is_(None))),
        )
        .first()
    )
    if not item or (link is None and item.project_id != project_id):
        raise HTTPException(404, "Категория проекта не найдена")

    used_in_project = (
        db.query(Transaction.id)
        .filter_by(project_id=project_id, category_id=category_id)
        .first()
    )
    used_other_projects = (
        db.query(ProjectCategory.id)
        .filter(
            ProjectCategory.category_id == category_id,
            ProjectCategory.project_id != project_id,
        )
        .first()
    )
    used_anywhere = (
        db.query(Transaction.id)
        .filter_by(user_id=user.id, category_id=category_id)
        .first()
    )

    if item.is_system or used_other_projects or item.project_id != project_id:
        # Не удаляем общую/системную статью — только отвязываем или скрываем в этом проекте
        if link is not None:
            if used_in_project:
                link.is_active = False
            else:
                db.delete(link)
    else:
        if used_anywhere:
            item.is_active = False
            if link is not None:
                link.is_active = False
        else:
            if link is not None:
                db.delete(link)
            db.delete(item)
    db.commit()


@router.post("/api/categories", status_code=201)
def create_category(payload: CategoryIn, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    clean_name = " ".join(payload.name.strip().split())
    if len(clean_name) < 2:
        raise HTTPException(422, "Название категории должно содержать не менее 2 символов")
    exists = (
        db.query(Category.id)
        .filter(
            ((Category.user_id == user.id) & Category.project_id.is_(None))
            | (Category.user_id.is_(None)),
            Category.type == payload.type,
            func.lower(Category.name) == clean_name.lower(),
        )
        .first()
    )
    if exists:
        raise HTTPException(409, "Такая категория уже существует")
    item = Category(
        user_id=user.id,
        project_id=None,
        name=clean_name,
        type=payload.type,
        is_system=False,
        is_active=payload.is_active,
    )
    db.add(item)
    try:
        db.commit()
    except Exception:
        db.rollback()
        raise HTTPException(409, "Не удалось сохранить категорию: возможно, такое название уже существует")
    db.refresh(item)
    return category_dto(item)


@router.patch("/api/categories/{category_id}")
def update_category(category_id: int, payload: CategoryUpdate, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    item = (
        db.query(Category)
        .filter(
            Category.id == category_id,
            Category.project_id.is_(None),
            ((Category.user_id == user.id) | (Category.user_id.is_(None))),
        )
        .first()
    )
    if not item:
        raise HTTPException(404, "Категория не найдена")
    if item.is_system:
        if payload.name is not None:
            raise HTTPException(403, "Системную категорию нельзя переименовать")
        if payload.is_active is not None:
            preference = db.query(CategoryPreference).filter_by(user_id=user.id, category_id=item.id).first()
            if preference is None:
                preference = CategoryPreference(user_id=user.id, category_id=item.id, is_active=payload.is_active)
                db.add(preference)
            else:
                preference.is_active = payload.is_active
    else:
        if item.user_id != user.id:
            raise HTTPException(403, "Недостаточно прав")
        if payload.name is not None:
            clean_name = " ".join(payload.name.strip().split())
            if len(clean_name) < 2:
                raise HTTPException(422, "Название категории должно содержать не менее 2 символов")
            duplicate = (
                db.query(Category.id)
                .filter(
                    Category.user_id == user.id,
                    Category.project_id.is_(None),
                    Category.type == item.type,
                    func.lower(Category.name) == clean_name.lower(),
                    Category.id != item.id,
                )
                .first()
            )
            if duplicate:
                raise HTTPException(409, "Такая категория уже существует")
            item.name = clean_name
        if payload.is_active is not None:
            item.is_active = payload.is_active
    db.commit()
    db.refresh(item)
    return category_dto(item, effective_category_active(db, item, user))


@router.delete("/api/categories/{category_id}", status_code=204)
def delete_category(category_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    item = db.query(Category).filter_by(id=category_id, user_id=user.id, project_id=None, is_system=False).first()
    if not item:
        raise HTTPException(404, "Пользовательская категория не найдена")
    used = db.query(Transaction.id).filter_by(user_id=user.id, category_id=item.id).first()
    if used:
        item.is_active = False
    else:
        db.delete(item)
    db.commit()


@router.get("/api/transactions")
def list_transactions(
    project_id: int | None = None,
    method: Literal["PNL", "CASH_FLOW"] | None = None,
    period_start: date | None = None,
    period_end: date | None = None,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    if period_start and period_end and period_start > period_end:
        raise HTTPException(422, "Начало периода не может быть позже его окончания")

    query = db.query(Transaction).filter(Transaction.user_id == user.id)
    if project_id is not None:
        query = query.filter(Transaction.project_id == project_id)

    date_col = Transaction.date_period if method == "PNL" else Transaction.date_fact
    if period_start is not None:
        query = query.filter(date_col >= period_start)
    if period_end is not None:
        query = query.filter(date_col <= period_end)

    rows = query.order_by(date_col.desc(), Transaction.id.desc()).all()
    return [transaction_dto(x) for x in rows]


@router.post("/api/transactions", status_code=201)
def create_transaction(payload: TransactionIn, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    project = db.query(BusinessProject).filter_by(id=payload.project_id, user_id=user.id).first()
    if not project:
        raise HTTPException(422, "Проект не найден или не принадлежит пользователю")
    category = (
        db.query(Category)
        .filter(
            Category.id == payload.category_id,
            Category.type == payload.type,
            ((Category.user_id == user.id) | (Category.user_id.is_(None))),
        )
        .first()
    )
    if (
        not category
        or not _is_category_accessible_for_project(db, user, payload.project_id, category)
        or not effective_category_active(db, category, user, project_id=payload.project_id)
    ):
        raise HTTPException(422, "Категория не найдена, неактивна или имеет другой тип")
    item = Transaction(user_id=user.id, **payload.model_dump())
    db.add(item)
    db.commit()
    db.refresh(item)
    return transaction_dto(item)


@router.patch("/api/transactions/{transaction_id}")
def update_transaction(transaction_id: int, payload: TransactionIn, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    item = db.query(Transaction).filter_by(id=transaction_id, user_id=user.id).first()
    if not item:
        raise HTTPException(404, "Операция не найдена")
    project = db.query(BusinessProject).filter_by(id=payload.project_id, user_id=user.id).first()
    category = (
        db.query(Category)
        .filter(
            Category.id == payload.category_id,
            Category.type == payload.type,
            ((Category.user_id == user.id) | (Category.user_id.is_(None))),
        )
        .first()
    )
    binding_changed = (
        payload.category_id != item.category_id
        or payload.project_id != item.project_id
        or payload.type != item.type
    )
    if (
        not project
        or not category
        or not _is_category_accessible_for_project(db, user, payload.project_id, category)
        or (binding_changed and not effective_category_active(db, category, user, project_id=payload.project_id))
    ):
        raise HTTPException(422, "Проверьте проект и активную категорию операции")
    for key, value in payload.model_dump().items():
        setattr(item, key, value)
    db.commit()
    db.refresh(item)
    return transaction_dto(item)


@router.delete("/api/transactions/{transaction_id}", status_code=204)
def delete_transaction(transaction_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    item = db.query(Transaction).filter_by(id=transaction_id, user_id=user.id).first()
    if not item:
        raise HTTPException(404, "Операция не найдена")
    db.delete(item)
    db.commit()


@router.get("/api/dashboard")
def dashboard(
    project_id: int | None = None,
    method: Literal["PNL", "CASH_FLOW"] | None = None,
    period_start: date | None = None,
    period_end: date | None = None,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    if period_start and period_end and period_start > period_end:
        raise HTTPException(422, "Начало периода не может быть позже его окончания")

    query = db.query(Transaction.type, func.sum(Transaction.amount)).filter(Transaction.user_id == user.id)
    if project_id is not None:
        query = query.filter(Transaction.project_id == project_id)

    date_col = Transaction.date_period if method == "PNL" else Transaction.date_fact
    if period_start is not None:
        query = query.filter(date_col >= period_start)
    if period_end is not None:
        query = query.filter(date_col <= period_end)

    rows = query.group_by(Transaction.type).all()
    totals = {getattr(t, "value", t): float(amount or 0) for t, amount in rows}
    income, expense, tax = totals.get("INCOME", 0), totals.get("EXPENSE", 0), totals.get("TAX", 0)
    return {"income": income, "expense": expense, "tax": tax, "net": income - expense - tax}