"""Add unified system catalog codes, industry templates, and project_categories links.

Revision ID: e5f9c2a4b810
Revises: d4e8a1b7c902
"""
from alembic import op
import sqlalchemy as sa

revision = "e5f9c2a4b810"
down_revision = "d4e8a1b7c902"
branch_labels = None
depends_on = None


SYSTEM_CATALOG = [
    # Базовые системные статьи (существующие с первой миграции)
    ("sys_exp_rent", "Аренда", "EXPENSE", "Арендные платежи по бизнесу"),
    ("sys_exp_utilities_short", "Коммуналка", "EXPENSE", "Коммунальные платежи (базовая системная статья)"),
    ("sys_exp_internet_short", "Интернет", "EXPENSE", "Оплата интернета (базовая системная статья)"),
    ("sys_inc_sales_short", "Продажи", "INCOME", "Поступления от продаж (базовая системная статья)"),
    ("sys_inc_advances", "Авансы", "INCOME", "Полученные авансы и предоплаты"),
    ("sys_inc_other_receipts", "Прочие поступления", "INCOME", "Прочие денежные поступления"),
    ("sys_tax_usn_6", "УСН 6%", "TAX", "Налог по упрощённой системе налогообложения 6%"),
    ("sys_tax_usn_15", "УСН 15%", "TAX", "Налог по упрощённой системе налогообложения 15%"),
    ("sys_tax_insurance", "Страховые взносы", "TAX", "Обязательные страховые взносы"),
    ("sys_tax_ndfl", "НДФЛ", "TAX", "Налог на доходы физических лиц"),
    ("sys_tax_transport", "Транспортный налог", "TAX", "Транспортный налог"),
    # Системные статьи отраслевых шаблонов — доходы
    ("sys_inc_marketplace_fee", "Вознаграждение от маркетплейса", "INCOME", "Вознаграждение ПВЗ от маркетплейса"),
    ("sys_inc_extra_services", "Дополнительные услуги", "INCOME", "Доходы от дополнительных услуг"),
    ("sys_inc_other", "Прочие доходы", "INCOME", "Прочие доходы бизнеса"),
    ("sys_inc_goods_sales", "Продажа товаров", "INCOME", "Выручка от продажи товаров"),
    ("sys_inc_returns_adj", "Возвраты и корректировки", "INCOME", "Возвраты и корректировки доходов"),
    ("sys_inc_services", "Оказание услуг", "INCOME", "Выручка от оказания услуг"),
    # Системные статьи отраслевых шаблонов — расходы
    ("sys_exp_premises_rent", "Аренда помещения", "EXPENSE", "Аренда коммерческого помещения или точки"),
    ("sys_exp_utilities", "Коммунальные услуги", "EXPENSE", "Оплата коммунальных услуг (электричество, вода, отопление)"),
    ("sys_exp_internet_telecom", "Интернет и связь", "EXPENSE", "Расходы на интернет, телефонию и связь"),
    ("sys_exp_salary", "Заработная плата", "EXPENSE", "Выплата заработной платы сотрудникам"),
    ("sys_exp_household", "Хозяйственные товары", "EXPENSE", "Закупка хозяйственных товаров и инвентаря"),
    ("sys_exp_consumables", "Расходные материалы", "EXPENSE", "Расходные материалы для операционной деятельности"),
    ("sys_exp_maintenance", "Ремонт и обслуживание", "EXPENSE", "Ремонт и техническое обслуживание оборудования и помещений"),
    ("sys_exp_other", "Прочие расходы", "EXPENSE", "Прочие операционные расходы"),
    ("sys_exp_goods_purchase", "Закупка товаров", "EXPENSE", "Закупка товаров для последующей перепродажи"),
    ("sys_exp_marketplace_commission", "Комиссия маркетплейса", "EXPENSE", "Комиссии торговых площадок и маркетплейсов"),
    ("sys_exp_logistics_delivery", "Логистика и доставка", "EXPENSE", "Расходы на логистику и доставку товаров"),
    ("sys_exp_storage", "Хранение товаров", "EXPENSE", "Складское хранение товаров"),
    ("sys_exp_packaging_consumables", "Упаковка и расходные материалы", "EXPENSE", "Упаковочные и расходные материалы для отгрузки"),
    ("sys_exp_ads_promo", "Реклама и продвижение", "EXPENSE", "Расходы на рекламу и продвижение на площадках"),
    ("sys_exp_returns_losses", "Возвраты и потери", "EXPENSE", "Убытки от возвратов, порчи и недостач"),
    ("sys_exp_purchases", "Закупки", "EXPENSE", "Общие закупки для ведения деятельности"),
    ("sys_exp_ads", "Реклама", "EXPENSE", "Общие расходы на рекламу и маркетинг"),
    ("sys_exp_transport", "Транспортные расходы", "EXPENSE", "Транспортные и путевые расходы"),
    # Системные статьи отраслевых шаблонов — налоги
    ("sys_tax_payments", "Налоговые платежи", "TAX", "Основные налоговые платежи"),
    ("sys_tax_other", "Прочие налоговые платежи", "TAX", "Прочие налоги, сборы и пошлины"),
]

TEMPLATES = [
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


def upgrade() -> None:
    op.add_column("categories", sa.Column("system_code", sa.String(length=64), nullable=True))
    op.add_column("categories", sa.Column("description", sa.String(length=255), nullable=True))
    op.create_index("ix_categories_system_code", "categories", ["system_code"], unique=True)

    op.create_table(
        "industry_templates",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("code", sa.String(length=64), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("short_description", sa.String(length=255), nullable=True),
        sa.Column("application_area", sa.String(length=255), nullable=True),
        sa.Column("is_active", sa.Boolean(), server_default=sa.text("true"), nullable=False),
    )
    op.create_index("ix_industry_templates_code", "industry_templates", ["code"], unique=True)

    op.create_table(
        "template_categories",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("template_id", sa.Integer(), sa.ForeignKey("industry_templates.id", ondelete="CASCADE"), nullable=False),
        sa.Column("category_id", sa.Integer(), sa.ForeignKey("categories.id", ondelete="CASCADE"), nullable=False),
        sa.Column("sort_order", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.UniqueConstraint("template_id", "category_id", name="uq_template_categories_template_category"),
    )
    op.create_index("ix_template_categories_template_id", "template_categories", ["template_id"])
    op.create_index("ix_template_categories_category_id", "template_categories", ["category_id"])

    op.create_table(
        "project_categories",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("project_id", sa.Integer(), sa.ForeignKey("business_projects.id", ondelete="CASCADE"), nullable=False),
        sa.Column("category_id", sa.Integer(), sa.ForeignKey("categories.id", ondelete="CASCADE"), nullable=False),
        sa.Column("is_active", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.UniqueConstraint("project_id", "category_id", name="uq_project_categories_project_category"),
    )
    op.create_index("ix_project_categories_project_id", "project_categories", ["project_id"])
    op.create_index("ix_project_categories_category_id", "project_categories", ["category_id"])

    conn = op.get_bind()

    # 1. Заполняем / обновляем системные статьи с постоянными system_code
    code_to_cat_id: dict[str, int] = {}
    for code, name, cat_type, description in SYSTEM_CATALOG:
        row = conn.execute(
            sa.text(
                """
                SELECT id FROM categories
                WHERE user_id IS NULL
                  AND lower(name) = lower(:name)
                  AND type = CAST(:cat_type AS transaction_type)
                LIMIT 1
                """
            ),
            {"name": name, "cat_type": cat_type},
        ).first()

        if row is not None:
            cat_id = int(row[0])
            conn.execute(
                sa.text(
                    """
                    UPDATE categories
                    SET system_code = :code,
                        description = COALESCE(description, :description),
                        is_system = TRUE
                    WHERE id = :id
                    """
                ),
                {"id": cat_id, "code": code, "description": description},
            )
        else:
            cat_id = int(
                conn.execute(
                    sa.text(
                        """
                        INSERT INTO categories (user_id, project_id, system_code, name, description, type, is_system, is_active)
                        VALUES (NULL, NULL, :code, :name, :description, CAST(:cat_type AS transaction_type), TRUE, TRUE)
                        RETURNING id
                        """
                    ),
                    {"code": code, "name": name, "description": description, "cat_type": cat_type},
                ).scalar_one()
            )
        code_to_cat_id[code] = cat_id

    # 2. Заполняем отраслевые шаблоны и их связи с системными статьями
    for t_code, t_name, short_desc, area, cat_codes in TEMPLATES:
        template_id = int(
            conn.execute(
                sa.text(
                    """
                    INSERT INTO industry_templates (code, name, short_description, application_area, is_active)
                    VALUES (:code, :name, :short_desc, :area, TRUE)
                    ON CONFLICT (code) DO UPDATE
                    SET name = EXCLUDED.name,
                        short_description = EXCLUDED.short_description,
                        application_area = EXCLUDED.application_area
                    RETURNING id
                    """
                ),
                {"code": t_code, "name": t_name, "short_desc": short_desc, "area": area},
            ).scalar_one()
        )
        for order_idx, cat_code in enumerate(cat_codes, start=1):
            conn.execute(
                sa.text(
                    """
                    INSERT INTO template_categories (template_id, category_id, sort_order)
                    VALUES (:template_id, :category_id, :sort_order)
                    ON CONFLICT (template_id, category_id) DO NOTHING
                    """
                ),
                {
                    "template_id": template_id,
                    "category_id": code_to_cat_id[cat_code],
                    "sort_order": order_idx,
                },
            )

    # 3. Переносим существующие проектные категории и категории из транзакций в project_categories
    conn.execute(
        sa.text(
            """
            INSERT INTO project_categories (project_id, category_id, is_active)
            SELECT project_id, id, is_active
            FROM categories
            WHERE project_id IS NOT NULL
            ON CONFLICT (project_id, category_id) DO NOTHING
            """
        )
    )
    conn.execute(
        sa.text(
            """
            INSERT INTO project_categories (project_id, category_id, is_active)
            SELECT DISTINCT project_id, category_id, TRUE
            FROM transactions
            ON CONFLICT (project_id, category_id) DO NOTHING
            """
        )
    )


def downgrade() -> None:
    op.drop_index("ix_project_categories_category_id", table_name="project_categories")
    op.drop_index("ix_project_categories_project_id", table_name="project_categories")
    op.drop_table("project_categories")

    op.drop_index("ix_template_categories_category_id", table_name="template_categories")
    op.drop_index("ix_template_categories_template_id", table_name="template_categories")
    op.drop_table("template_categories")

    op.drop_index("ix_industry_templates_code", table_name="industry_templates")
    op.drop_table("industry_templates")

    op.drop_index("ix_categories_system_code", table_name="categories")
    op.drop_column("categories", "description")
    op.drop_column("categories", "system_code")