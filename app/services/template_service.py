"""Сервис единого системного справочника, отраслевых шаблонов и сопоставления статей."""
from __future__ import annotations

from typing import Any

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.models import (
    BusinessProject,
    Category,
    CategoryPreference,
    ImportBatch,
    ImportedTransaction,
    IndustryTemplate,
    ProjectCategory,
    TemplateCategory,
    Transaction,
    TransactionSuggestion,
    TransactionType,
)

# 11 базовых системных статей из начальной миграции (для проектов без привязанного шаблона)
BASE_SYSTEM_CODES: set[str] = {
    "sys_exp_rent",
    "sys_exp_utilities_short",
    "sys_exp_internet_short",
    "sys_inc_sales_short",
    "sys_inc_advances",
    "sys_inc_other_receipts",
    "sys_tax_usn_6",
    "sys_tax_usn_15",
    "sys_tax_insurance",
    "sys_tax_ndfl",
    "sys_tax_transport",
}

# Пары с возможной эквивалентностью (предлагаем использовать существующую после подтверждения)
SUGGESTED_EQUIVALENT_PAIRS: set[frozenset[str]] = {
    frozenset({"интернет", "интернет и связь"}),
    frozenset({"коммуналка", "коммунальные услуги"}),
}

# Неоднозначные пары (автоматически не объединяем, требуется явный выбор пользователя)
AMBIGUOUS_NAME_PAIRS: set[frozenset[str]] = {
    frozenset({"аренда", "аренда помещения"}),
    frozenset({"закупки", "закупка товаров"}),
}

# Пары, которые запрещено сопоставлять автоматически
FORBIDDEN_MATCH_PAIRS: set[frozenset[str]] = {
    frozenset({"логистика и доставка", "транспортные расходы"}),
}

SYSTEM_CATALOG_SEED: list[tuple[str, str, TransactionType, str]] = [
    ("sys_exp_rent", "Аренда", TransactionType.EXPENSE, "Арендные платежи по бизнесу"),
    ("sys_exp_utilities_short", "Коммуналка", TransactionType.EXPENSE, "Коммунальные платежи (базовая системная статья)"),
    ("sys_exp_internet_short", "Интернет", TransactionType.EXPENSE, "Оплата интернета (базовая системная статья)"),
    ("sys_inc_sales_short", "Продажи", TransactionType.INCOME, "Поступления от продаж (базовая системная статья)"),
    ("sys_inc_advances", "Авансы", TransactionType.INCOME, "Полученные авансы и предоплаты"),
    ("sys_inc_other_receipts", "Прочие поступления", TransactionType.INCOME, "Прочие денежные поступления"),
    ("sys_tax_usn_6", "УСН 6%", TransactionType.TAX, "Налог по упрощённой системе налогообложения 6%"),
    ("sys_tax_usn_15", "УСН 15%", TransactionType.TAX, "Налог по упрощённой системе налогообложения 15%"),
    ("sys_tax_insurance", "Страховые взносы", TransactionType.TAX, "Обязательные страховые взносы"),
    ("sys_tax_ndfl", "НДФЛ", TransactionType.TAX, "Налог на доходы физических лиц"),
    ("sys_tax_transport", "Транспортный налог", TransactionType.TAX, "Транспортный налог"),
    ("sys_inc_marketplace_fee", "Вознаграждение от маркетплейса", TransactionType.INCOME, "Вознаграждение ПВЗ от маркетплейса"),
    ("sys_inc_extra_services", "Дополнительные услуги", TransactionType.INCOME, "Доходы от дополнительных услуг"),
    ("sys_inc_other", "Прочие доходы", TransactionType.INCOME, "Прочие доходы бизнеса"),
    ("sys_inc_goods_sales", "Продажа товаров", TransactionType.INCOME, "Выручка от продажи товаров"),
    ("sys_inc_returns_adj", "Возвраты и корректировки", TransactionType.INCOME, "Возвраты и корректировки доходов"),
    ("sys_inc_services", "Оказание услуг", TransactionType.INCOME, "Выручка от оказания услуг"),
    ("sys_exp_premises_rent", "Аренда помещения", TransactionType.EXPENSE, "Аренда коммерческого помещения или точки"),
    ("sys_exp_utilities", "Коммунальные услуги", TransactionType.EXPENSE, "Оплата коммунальных услуг (электричество, вода, отопление)"),
    ("sys_exp_internet_telecom", "Интернет и связь", TransactionType.EXPENSE, "Расходы на интернет, телефонию и связь"),
    ("sys_exp_salary", "Заработная плата", TransactionType.EXPENSE, "Выплата заработной платы сотрудникам"),
    ("sys_exp_household", "Хозяйственные товары", TransactionType.EXPENSE, "Закупка хозяйственных товаров и инвентаря"),
    ("sys_exp_consumables", "Расходные материалы", TransactionType.EXPENSE, "Расходные материалы для операционной деятельности"),
    ("sys_exp_maintenance", "Ремонт и обслуживание", TransactionType.EXPENSE, "Ремонт и техническое обслуживание оборудования и помещений"),
    ("sys_exp_other", "Прочие расходы", TransactionType.EXPENSE, "Прочие операционные расходы"),
    ("sys_exp_goods_purchase", "Закупка товаров", TransactionType.EXPENSE, "Закупка товаров для последующей перепродажи"),
    ("sys_exp_marketplace_commission", "Комиссия маркетплейса", TransactionType.EXPENSE, "Комиссии торговых площадок и маркетплейсов"),
    ("sys_exp_logistics_delivery", "Логистика и доставка", TransactionType.EXPENSE, "Расходы на логистику и доставку товаров"),
    ("sys_exp_storage", "Хранение товаров", TransactionType.EXPENSE, "Складское хранение товаров"),
    ("sys_exp_packaging_consumables", "Упаковка и расходные материалы", TransactionType.EXPENSE, "Упаковочные и расходные материалы для отгрузки"),
    ("sys_exp_ads_promo", "Реклама и продвижение", TransactionType.EXPENSE, "Расходы на рекламу и продвижение на площадках"),
    ("sys_exp_returns_losses", "Возвраты и потери", TransactionType.EXPENSE, "Убытки от возвратов, порчи и недостач"),
    ("sys_exp_purchases", "Закупки", TransactionType.EXPENSE, "Общие закупки для ведения деятельности"),
    ("sys_exp_ads", "Реклама", TransactionType.EXPENSE, "Общие расходы на рекламу и маркетинг"),
    ("sys_exp_transport", "Транспортные расходы", TransactionType.EXPENSE, "Транспортные и путевые расходы"),
    ("sys_tax_payments", "Налоговые платежи", TransactionType.TAX, "Основные налоговые платежи"),
    ("sys_tax_other", "Прочие налоговые платежи", TransactionType.TAX, "Прочие налоги, сборы и пошлины"),
]

TEMPLATES_SEED: list[tuple[str, str, str, str, list[str]]] = [
    (
        "pvz",
        "Пункт выдачи заказов (ПВЗ)",
        "Готовый набор статей для пунктов выдачи Wildberries, Ozon, Яндекс Маркет и СДЭК.",
        "Пункты выдачи заказов и офлайн-точки обслуживания клиентов",
        [
            "sys_inc_marketplace_fee",
            "sys_inc_extra_services",
            "sys_inc_other",
            "sys_exp_premises_rent",
            "sys_exp_utilities",
            "sys_exp_internet_telecom",
            "sys_exp_salary",
            "sys_exp_household",
            "sys_exp_consumables",
            "sys_exp_maintenance",
            "sys_exp_other",
            "sys_tax_payments",
            "sys_tax_insurance",
            "sys_tax_other",
        ],
    ),
    (
        "marketplace_seller",
        "Продажа товаров на маркетплейсах",
        "Учёт закупок, комиссий площадок, логистики, хранения, упаковки и рекламного продвижения.",
        "Селлеры и онлайн-магазины на Wildberries, Ozon, Яндекс Маркет",
        [
            "sys_inc_goods_sales",
            "sys_inc_returns_adj",
            "sys_inc_other",
            "sys_exp_goods_purchase",
            "sys_exp_marketplace_commission",
            "sys_exp_logistics_delivery",
            "sys_exp_storage",
            "sys_exp_packaging_consumables",
            "sys_exp_ads_promo",
            "sys_exp_returns_losses",
            "sys_exp_other",
            "sys_tax_payments",
            "sys_tax_insurance",
            "sys_tax_other",
        ],
    ),
    (
        "universal_business",
        "Универсальный бизнес",
        "Базовый сбалансированный набор статей доходов, расходов и налогов для большинства видов деятельности.",
        "Розничная торговля, услуги, агентства и смешанный малый бизнес",
        [
            "sys_inc_goods_sales",
            "sys_inc_services",
            "sys_inc_other",
            "sys_exp_rent",
            "sys_exp_utilities",
            "sys_exp_internet_telecom",
            "sys_exp_purchases",
            "sys_exp_salary",
            "sys_exp_ads",
            "sys_exp_transport",
            "sys_exp_other",
            "sys_tax_payments",
            "sys_tax_insurance",
            "sys_tax_other",
        ],
    ),
]


def normalize_name(name: str) -> str:
    return " ".join((name or "").strip().lower().split())


def ensure_system_catalog_seeded(db: Session) -> None:
    """Гарантирует наличие системных статей и трёх отраслевых шаблонов в БД."""
    code_to_cat: dict[str, Category] = {}
    for code, name, cat_type, description in SYSTEM_CATALOG_SEED:
        cat = db.query(Category).filter(Category.system_code == code).first()
        if cat is None:
            cat = (
                db.query(Category)
                .filter(
                    Category.user_id.is_(None),
                    Category.type == cat_type,
                    func.lower(Category.name) == name.lower(),
                )
                .first()
            )
            if cat is not None:
                cat.system_code = code
                cat.description = cat.description or description
                cat.is_system = True
            else:
                cat = Category(
                    user_id=None,
                    project_id=None,
                    system_code=code,
                    name=name,
                    description=description,
                    type=cat_type,
                    is_system=True,
                    is_active=True,
                )
                db.add(cat)
                db.flush()
        code_to_cat[code] = cat

    for t_code, t_name, short_desc, area, cat_codes in TEMPLATES_SEED:
        tmpl = db.query(IndustryTemplate).filter(IndustryTemplate.code == t_code).first()
        if tmpl is None:
            tmpl = IndustryTemplate(
                code=t_code,
                name=t_name,
                short_description=short_desc,
                application_area=area,
                is_active=True,
            )
            db.add(tmpl)
            db.flush()

        existing_links = {
            row.category_id
            for row in db.query(TemplateCategory).filter_by(template_id=tmpl.id).all()
        }
        for order_idx, cat_code in enumerate(cat_codes, start=1):
            cat = code_to_cat[cat_code]
            if cat.id not in existing_links:
                db.add(
                    TemplateCategory(
                        template_id=tmpl.id,
                        category_id=cat.id,
                        sort_order=order_idx,
                    )
                )
    db.flush()


def _category_short_dto(cat: Category) -> dict[str, Any]:
    return {
        "id": cat.id,
        "system_code": cat.system_code,
        "name": cat.name,
        "description": cat.description,
        "type": cat.type.value if hasattr(cat.type, "value") else str(cat.type),
        "is_system": cat.is_system,
        "is_active": cat.is_active,
        "project_id": cat.project_id,
    }


def list_industry_templates(db: Session) -> list[dict[str, Any]]:
    templates = (
        db.query(IndustryTemplate)
        .filter(IndustryTemplate.is_active.is_(True))
        .order_by(IndustryTemplate.id.asc())
        .all()
    )
    result: list[dict[str, Any]] = []
    for tmpl in templates:
        links = (
            db.query(TemplateCategory)
            .filter(TemplateCategory.template_id == tmpl.id)
            .order_by(TemplateCategory.sort_order.asc(), TemplateCategory.id.asc())
            .all()
        )
        categories = [_category_short_dto(link.category) for link in links if link.category is not None]
        result.append(
            {
                "id": tmpl.id,
                "code": tmpl.code,
                "name": tmpl.name,
                "short_description": tmpl.short_description,
                "application_area": tmpl.application_area,
                "categories": categories,
            }
        )
    return result


def get_project_attached_category_ids(db: Session, project_id: int) -> set[int]:
    """Возвращает ID всех статей, привязанных к проекту (через project_categories и legacy project_id)."""
    linked = {
        row.category_id
        for row in db.query(ProjectCategory.category_id)
        .filter(ProjectCategory.project_id == project_id)
        .all()
    }
    legacy = {
        row.id
        for row in db.query(Category.id)
        .filter(Category.project_id == project_id)
        .all()
    }
    return linked | legacy


def ensure_project_category_link(
    db: Session,
    project_id: int,
    category_id: int,
    is_active: bool = True,
) -> tuple[ProjectCategory, bool]:
    """Привязывает статью к проекту без создания дубля. Возвращает (link, created)."""
    link = (
        db.query(ProjectCategory)
        .filter_by(project_id=project_id, category_id=category_id)
        .first()
    )
    if link is not None:
        if is_active and not link.is_active:
            link.is_active = True
        return link, False

    link = ProjectCategory(
        project_id=project_id,
        category_id=category_id,
        is_active=is_active,
    )
    db.add(link)
    db.flush()
    return link, True


def _find_system_category(
    db: Session,
    name: str,
    cat_type: TransactionType,
    system_code: str | None = None,
) -> Category | None:
    if system_code:
        by_code = (
            db.query(Category)
            .filter(Category.is_system.is_(True), Category.system_code == system_code)
            .first()
        )
        if by_code is not None:
            return by_code

    clean_norm = normalize_name(name)
    if not clean_norm:
        return None
    return (
        db.query(Category)
        .filter(
            Category.is_system.is_(True),
            Category.user_id.is_(None),
            Category.type == cat_type,
            func.lower(Category.name) == clean_norm,
        )
        .first()
    )


def _find_user_candidates(
    db: Session,
    user_id: int,
    name: str,
    cat_type: TransactionType,
) -> tuple[list[Category], list[Category], list[Category]]:
    """
    Ищет среди существующих пользовательских статей того же типа:
    - exact_matches: точное совпадение по нормализованному названию и типу;
    - equivalent_candidates: возможные эквиваленты (требуют подтверждения);
    - ambiguous_candidates: неоднозначные соответствия (требуют выбора пользователя).
    """
    target_norm = normalize_name(name)
    user_cats = (
        db.query(Category)
        .filter(
            Category.user_id == user_id,
            Category.is_system.is_(False),
            Category.type == cat_type,
        )
        .order_by(Category.id.asc())
        .all()
    )

    exact_matches: list[Category] = []
    equivalent_candidates: list[Category] = []
    ambiguous_candidates: list[Category] = []

    for cat in user_cats:
        cat_norm = normalize_name(cat.name)
        pair = frozenset({target_norm, cat_norm})

        if pair in FORBIDDEN_MATCH_PAIRS:
            continue

        if cat_norm == target_norm:
            exact_matches.append(cat)
        elif pair in SUGGESTED_EQUIVALENT_PAIRS:
            equivalent_candidates.append(cat)
        elif pair in AMBIGUOUS_NAME_PAIRS:
            ambiguous_candidates.append(cat)

    return exact_matches, equivalent_candidates, ambiguous_candidates


def match_category_for_project(
    db: Session,
    user_id: int,
    project_id: int,
    name: str,
    cat_type: TransactionType,
    system_code: str | None = None,
) -> dict[str, Any]:
    """
    Выполняет сопоставление одной статьи шаблона для конкретного проекта по правилам ТЗ:
    1. Проверка, подключена ли статья уже к проекту.
    2. Поиск точной системной статьи и существующих пользовательских статей того же типа.
    3. Определение статуса: already_attached / matched_system / matched_user /
       suggested_equivalent / ambiguous / will_create.
    """
    clean_name = " ".join((name or "").strip().split())
    target_norm = normalize_name(clean_name)
    attached_ids = get_project_attached_category_ids(db, project_id)

    sys_cat = _find_system_category(db, clean_name, cat_type, system_code=system_code)

    # 1. Проверяем, подключена ли уже к этому проекту сама системная статья или статья с тем же именем и типом
    if attached_ids:
        attached_cats = (
            db.query(Category)
            .filter(Category.id.in_(attached_ids), Category.type == cat_type)
            .all()
        )
        for cat in attached_cats:
            if (sys_cat is not None and cat.id == sys_cat.id) or normalize_name(cat.name) == target_norm:
                return {
                    "status": "already_attached",
                    "requires_user_choice": False,
                    "template_item": {
                        "system_code": sys_cat.system_code if sys_cat else system_code,
                        "name": sys_cat.name if sys_cat else clean_name,
                        "type": cat_type.value,
                    },
                    "matched_category": _category_short_dto(cat),
                    "system_category": _category_short_dto(sys_cat) if sys_cat else None,
                    "candidates": [],
                }

    # 2. Ищем среди существующих пользовательских статей
    exact_user, equivalent_user, ambiguous_user = _find_user_candidates(
        db, user_id=user_id, name=clean_name, cat_type=cat_type
    )

    # Если найдено несколько точных пользовательских дублей — автоматически не сливаем, даём выбор
    if len(exact_user) > 1:
        return {
            "status": "ambiguous",
            "requires_user_choice": True,
            "template_item": {
                "system_code": sys_cat.system_code if sys_cat else system_code,
                "name": sys_cat.name if sys_cat else clean_name,
                "type": cat_type.value,
            },
            "matched_category": None,
            "system_category": _category_short_dto(sys_cat) if sys_cat else None,
            "candidates": [_category_short_dto(c) for c in exact_user],
        }

    # Если найдена одна точная пользовательская статья — повторно используем её
    if len(exact_user) == 1:
        return {
            "status": "matched_user",
            "requires_user_choice": False,
            "template_item": {
                "system_code": sys_cat.system_code if sys_cat else system_code,
                "name": sys_cat.name if sys_cat else clean_name,
                "type": cat_type.value,
            },
            "matched_category": _category_short_dto(exact_user[0]),
            "system_category": _category_short_dto(sys_cat) if sys_cat else None,
            "candidates": [_category_short_dto(exact_user[0])],
        }

    # Если есть неоднозначные соответствия (например, «Аренда» -> «Аренда помещения», «Закупки» -> «Закупка товаров»)
    if ambiguous_user:
        return {
            "status": "ambiguous",
            "requires_user_choice": True,
            "template_item": {
                "system_code": sys_cat.system_code if sys_cat else system_code,
                "name": sys_cat.name if sys_cat else clean_name,
                "type": cat_type.value,
            },
            "matched_category": None,
            "system_category": _category_short_dto(sys_cat) if sys_cat else None,
            "candidates": [_category_short_dto(c) for c in ambiguous_user],
        }

    # Если есть возможные эквиваленты (например, «Коммуналка» -> «Коммунальные услуги», «Интернет» -> «Интернет и связь»)
    if equivalent_user:
        return {
            "status": "suggested_equivalent",
            "requires_user_choice": True,
            "template_item": {
                "system_code": sys_cat.system_code if sys_cat else system_code,
                "name": sys_cat.name if sys_cat else clean_name,
                "type": cat_type.value,
            },
            "matched_category": None,
            "system_category": _category_short_dto(sys_cat) if sys_cat else None,
            "candidates": [_category_short_dto(c) for c in equivalent_user],
        }

    # Если есть системная статья — используем её без создания копий
    if sys_cat is not None:
        return {
            "status": "matched_system",
            "requires_user_choice": False,
            "template_item": {
                "system_code": sys_cat.system_code,
                "name": sys_cat.name,
                "type": cat_type.value,
            },
            "matched_category": _category_short_dto(sys_cat),
            "system_category": _category_short_dto(sys_cat),
            "candidates": [],
        }

    # Иначе — совершенно новая пользовательская статья
    return {
        "status": "will_create",
        "requires_user_choice": False,
        "template_item": {
            "system_code": system_code,
            "name": clean_name,
            "type": cat_type.value,
        },
        "matched_category": None,
        "system_category": None,
        "candidates": [],
    }


def preview_template_for_project(
    db: Session,
    user_id: int,
    project_id: int,
    template_code: str,
) -> dict[str, Any]:
    tmpl = (
        db.query(IndustryTemplate)
        .filter(IndustryTemplate.code == template_code, IndustryTemplate.is_active.is_(True))
        .first()
    )
    if tmpl is None:
        raise ValueError(f"Отраслевой шаблон '{template_code}' не найден")

    links = (
        db.query(TemplateCategory)
        .filter(TemplateCategory.template_id == tmpl.id)
        .order_by(TemplateCategory.sort_order.asc(), TemplateCategory.id.asc())
        .all()
    )

    items = []
    summary = {
        "already_attached": 0,
        "matched_system": 0,
        "matched_user": 0,
        "suggested_equivalent": 0,
        "ambiguous": 0,
        "will_create": 0,
    }
    for link in links:
        cat = link.category
        if cat is None:
            continue
        match = match_category_for_project(
            db=db,
            user_id=user_id,
            project_id=project_id,
            name=cat.name,
            cat_type=cat.type,
            system_code=cat.system_code,
        )
        items.append(match)
        summary[match["status"]] = summary.get(match["status"], 0) + 1

    return {
        "template": {
            "id": tmpl.id,
            "code": tmpl.code,
            "name": tmpl.name,
        },
        "project_id": project_id,
        "summary": summary,
        "items": items,
    }


def apply_template_to_project(
    db: Session,
    user_id: int,
    project_id: int,
    template_code: str,
    resolutions: dict[str, dict[str, Any]] | None = None,
    skip_ambiguous: bool = False,
) -> dict[str, Any]:
    """
    Подключает отраслевой шаблон к проекту без создания дублей.

    resolutions (опционально): словарь по system_code или названию статьи в нижнем регистре:
      - {"action": "use_existing", "category_id": 123}
      - {"action": "use_system"}
      - {"action": "skip"}
    """
    preview = preview_template_for_project(db, user_id, project_id, template_code)
    norm_resolutions: dict[str, dict[str, Any]] = {}
    for key, val in (resolutions or {}).items():
        norm_resolutions[normalize_name(key)] = val

    attached: list[dict[str, Any]] = []
    reused: list[dict[str, Any]] = []
    already_attached: list[dict[str, Any]] = []
    pending_choices: list[dict[str, Any]] = []
    skipped: list[dict[str, Any]] = []

    for item in preview["items"]:
        t_item = item["template_item"]
        sys_code = t_item.get("system_code")
        t_name = t_item["name"]
        t_type = TransactionType(t_item["type"])

        resolution = None
        if sys_code and normalize_name(sys_code) in norm_resolutions:
            resolution = norm_resolutions[normalize_name(sys_code)]
        elif normalize_name(t_name) in norm_resolutions:
            resolution = norm_resolutions[normalize_name(t_name)]

        # 1. Если пользователь передал явное решение по статье
        if resolution is not None:
            action = resolution.get("action")
            if action == "skip":
                skipped.append(t_item)
                continue
            if action == "use_existing":
                chosen_id = resolution.get("category_id")
                chosen_cat = (
                    db.query(Category)
                    .filter(
                        Category.id == chosen_id,
                        Category.type == t_type,
                        (Category.user_id == user_id) | (Category.user_id.is_(None)),
                    )
                    .first()
                )
                if chosen_cat is None:
                    raise ValueError(
                        f"Выбранная статья id={chosen_id} не найдена или имеет другой тип"
                    )
                _, created = ensure_project_category_link(db, project_id, chosen_cat.id, is_active=True)
                dto = _category_short_dto(chosen_cat)
                (reused if created else already_attached).append(dto)
                continue
            if action == "use_system":
                sys_dto = item.get("system_category")
                if sys_dto is None:
                    raise ValueError(f"Системная статья для '{t_name}' не найдена")
                _, created = ensure_project_category_link(db, project_id, sys_dto["id"], is_active=True)
                (attached if created else already_attached).append(sys_dto)
                continue

        # 2. Без явного решения — действуем по статусу сопоставления
        status = item["status"]
        if status == "already_attached":
            matched = item["matched_category"]
            ensure_project_category_link(db, project_id, matched["id"], is_active=True)
            already_attached.append(matched)
        elif status == "matched_user":
            matched = item["matched_category"]
            _, created = ensure_project_category_link(db, project_id, matched["id"], is_active=True)
            (reused if created else already_attached).append(matched)
        elif status == "matched_system":
            matched = item["matched_category"]
            _, created = ensure_project_category_link(db, project_id, matched["id"], is_active=True)
            (attached if created else already_attached).append(matched)
        elif status in ("suggested_equivalent", "ambiguous"):
            if skip_ambiguous:
                pending_choices.append(item)
            else:
                # Не объединяем пользовательскую статью автоматически — подключаем системную статью отдельно
                sys_dto = item.get("system_category")
                if sys_dto is not None:
                    _, created = ensure_project_category_link(db, project_id, sys_dto["id"], is_active=True)
                    (attached if created else already_attached).append(sys_dto)
                pending_choices.append(item)

    db.flush()
    return {
        "template": preview["template"],
        "project_id": project_id,
        "attached": attached,
        "reused": reused,
        "already_attached": already_attached,
        "pending_choices": pending_choices,
        "skipped": skipped,
    }


def attach_seeds_to_project(
    db: Session,
    user_id: int,
    project_id: int,
    seeds: list[dict[str, Any]],
) -> dict[str, Any]:
    """
    Обратно совместимое подключение списка статей (при POST /api/projects):
    повторно использует системные и существующие пользовательские статьи вместо создания дублей.
    """
    attached_count = 0
    reused_count = 0
    created_count = 0
    already_attached_count = 0

    for seed in seeds:
        raw_name = seed.get("name", "") if isinstance(seed, dict) else getattr(seed, "name", "")
        raw_type = seed.get("type") if isinstance(seed, dict) else getattr(seed, "type", None)
        sys_code = seed.get("system_code") if isinstance(seed, dict) else getattr(seed, "system_code", None)

        clean_name = " ".join(str(raw_name).strip().split())
        if len(clean_name) < 2:
            continue
        cat_type = raw_type if isinstance(raw_type, TransactionType) else TransactionType(str(raw_type))

        match = match_category_for_project(
            db=db,
            user_id=user_id,
            project_id=project_id,
            name=clean_name,
            cat_type=cat_type,
            system_code=sys_code,
        )
        status = match["status"]

        if status == "already_attached":
            ensure_project_category_link(db, project_id, match["matched_category"]["id"], is_active=True)
            already_attached_count += 1
        elif status == "matched_user":
            _, created = ensure_project_category_link(db, project_id, match["matched_category"]["id"], is_active=True)
            if created:
                reused_count += 1
            else:
                already_attached_count += 1
        elif status in ("matched_system", "suggested_equivalent", "ambiguous"):
            # Никогда не объединяем спорные пользовательские статьи автоматически;
            # подключаем системную статью проекта без создания копий.
            sys_dto = match.get("system_category")
            if sys_dto is not None:
                _, created = ensure_project_category_link(db, project_id, sys_dto["id"], is_active=True)
                if created:
                    attached_count += 1
                else:
                    already_attached_count += 1
            else:
                new_cat = Category(
                    user_id=user_id,
                    project_id=project_id,
                    name=clean_name,
                    type=cat_type,
                    is_system=False,
                    is_active=True,
                )
                db.add(new_cat)
                db.flush()
                ensure_project_category_link(db, project_id, new_cat.id, is_active=True)
                created_count += 1
        else:
            new_cat = Category(
                user_id=user_id,
                project_id=project_id,
                name=clean_name,
                type=cat_type,
                is_system=False,
                is_active=True,
            )
            db.add(new_cat)
            db.flush()
            ensure_project_category_link(db, project_id, new_cat.id, is_active=True)
            created_count += 1

    db.flush()
    return {
        "attached_system": attached_count,
        "reused_user": reused_count,
        "created_custom": created_count,
        "already_attached": already_attached_count,
    }


def merge_categories(
    db: Session,
    user_id: int,
    source_category_id: int,
    target_category_id: int,
    delete_source: bool = True,
) -> dict[str, Any]:
    """
    Безопасно объединяет дублирующую пользовательскую статью (source) в итоговую (target):
    - сохраняет все финансовые операции без повторного учёта и изменения сумм/дат;
    - переносит связи с проектами;
    - проверяет отсутствие оставшихся связей перед удалением старой записи.
    """
    if source_category_id == target_category_id:
        raise ValueError("Нельзя объединить статью саму с собой")

    source = (
        db.query(Category)
        .filter(Category.id == source_category_id, Category.user_id == user_id)
        .first()
    )
    if source is None:
        raise ValueError("Исходная пользовательская статья не найдена")
    if source.is_system:
        raise ValueError("Системную статью нельзя удалить через объединение; используйте её как целевую")

    target = (
        db.query(Category)
        .filter(
            Category.id == target_category_id,
            (Category.user_id == user_id) | (Category.user_id.is_(None)),
        )
        .first()
    )
    if target is None:
        raise ValueError("Целевая статья не найдена")
    if source.type != target.type:
        raise ValueError("Нельзя объединять статьи разных типов (доход/расход/налог)")

    # 1. Переносим все финансовые операции пользователя на итоговую статью
    moved_transactions = (
        db.query(Transaction)
        .filter(
            Transaction.user_id == user_id,
            Transaction.category_id == source.id,
        )
        .update({Transaction.category_id: target.id}, synchronize_session=False)
    )

    # 2. Переносим связи с проектами (из project_categories и legacy source.project_id)
    migrated_links = 0
    source_links = (
        db.query(ProjectCategory)
        .filter(ProjectCategory.category_id == source.id)
        .all()
    )
    affected_project_ids: set[int] = {link.project_id for link in source_links}
    if source.project_id is not None:
        affected_project_ids.add(source.project_id)

    for proj_id in affected_project_ids:
        proj_owned = (
            db.query(BusinessProject.id)
            .filter_by(id=proj_id, user_id=user_id)
            .first()
        )
        if proj_owned is not None:
            ensure_project_category_link(db, proj_id, target.id, is_active=True)
            migrated_links += 1

    for link in source_links:
        db.delete(link)

    # Если целевая статья системная, убеждаемся, что она не скрыта у пользователя
    if target.is_system:
        pref = (
            db.query(CategoryPreference)
            .filter_by(user_id=user_id, category_id=target.id)
            .first()
        )
        if pref is not None and not pref.is_active:
            pref.is_active = True

    # 3. Обновляем ссылки в staging-подсказках импорта (если совпадают по числовому ID)
    user_batch_ids = [
        row.id for row in db.query(ImportBatch.id).filter_by(user_id=user_id).all()
    ]
    if user_batch_ids:
        tx_ids = [
            row.id
            for row in db.query(ImportedTransaction.id)
            .filter(ImportedTransaction.import_batch_id.in_(user_batch_ids))
            .all()
        ]
        if tx_ids:
            (
                db.query(TransactionSuggestion)
                .filter(
                    TransactionSuggestion.imported_transaction_id.in_(tx_ids),
                    TransactionSuggestion.category_id == str(source.id),
                )
                .update({TransactionSuggestion.category_id: str(target.id)}, synchronize_session=False)
            )

    db.flush()

    # 4. Проверяем, что на старой статье больше не осталось ни одной операции (требование ТЗ)
    remaining_tx = (
        db.query(Transaction.id)
        .filter(Transaction.category_id == source.id)
        .count()
    )
    source_deleted = False
    if delete_source and remaining_tx == 0:
        db.delete(source)
        source_deleted = True
    else:
        source.is_active = False

    db.flush()
    return {
        "source_category_id": source_category_id,
        "target_category_id": target.id,
        "moved_transactions_count": int(moved_transactions or 0),
        "migrated_project_links_count": migrated_links,
        "source_deleted": source_deleted,
    }