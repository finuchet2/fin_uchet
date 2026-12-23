import datetime
import os
import unittest
from decimal import Decimal

os.environ.setdefault("DATABASE_URL", "sqlite:///:memory:")
os.environ.setdefault("SECRET_KEY", "test-secret-key")

from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker

from app.models import (
    Base,
    BusinessProject,
    Category,
    ImportBatch,
    ImportedTransaction,
    ProjectCategory,
    Transaction,
    TransactionType,
    User,
)
from app.report_schemas import ReportRequestSchema
from app.routers.finance import (
    CategoryMergeIn,
    CategorySeed,
    CategoryUpdate,
    ProjectIn,
    TemplateApplyIn,
    TransactionIn,
    apply_project_template,
    create_project,
    create_transaction,
    dashboard,
    get_templates,
    list_categories,
    list_transactions,
    merge_user_categories,
    preview_project_template,
    update_project_category,
    update_transaction,
)
from app.routers.reports import report
from app.routers.statement_import import TransactionUpdateRequest, update_imported_transaction
from app.services.template_service import ensure_system_catalog_seeded


def _build_sqlite_session_factory():
    # Копируем частичные unique-индексы из PostgreSQL-метаданных в SQLite
    for table in Base.metadata.tables.values():
        for idx in table.indexes:
            pg_where = idx.dialect_options.get("postgresql", {}).get("where")
            if pg_where is not None:
                idx.dialect_options["sqlite"]["where"] = pg_where

    engine = create_engine("sqlite:///:memory:")

    @event.listens_for(engine, "connect")
    def _configure_sqlite(dbapi_conn, _connection_record):
        dbapi_conn.create_function(
            "char_length",
            1,
            lambda s: len(s) if s is not None else None,
            deterministic=True,
        )
        dbapi_conn.create_function(
            "lower",
            1,
            lambda s: s.lower() if isinstance(s, str) else s,
            deterministic=True,
        )
        cur = dbapi_conn.cursor()
        cur.execute("PRAGMA foreign_keys=ON")
        cur.close()

    Base.metadata.create_all(engine)
    return sessionmaker(bind=engine, autocommit=False, autoflush=False)


class TemplatesAndAccountingTestCase(unittest.TestCase):
    def setUp(self):
        SessionLocal = _build_sqlite_session_factory()
        self.db = SessionLocal()
        ensure_system_catalog_seeded(self.db)
        self.user = User(name="Тестовый пользователь", email="tina@example.com")
        self.db.add(self.user)
        self.db.commit()
        self.db.refresh(self.user)

    def tearDown(self):
        self.db.close()

    def test_1_templates_share_unified_system_ids(self):
        templates = get_templates(db=self.db, user=self.user)
        by_code = {t["code"]: t for t in templates}
        self.assertEqual(set(by_code.keys()), {"pvz", "marketplace_seller", "universal_business"})

        pvz_cats = {c["name"]: c for c in by_code["pvz"]["categories"]}
        univ_cats = {c["name"]: c for c in by_code["universal_business"]["categories"]}
        mp_cats = {c["name"]: c for c in by_code["marketplace_seller"]["categories"]}

        # Общие статьи в разных шаблонах ссылаются на один и тот же системный ID
        self.assertEqual(pvz_cats["Коммунальные услуги"]["id"], univ_cats["Коммунальные услуги"]["id"])
        self.assertEqual(pvz_cats["Интернет и связь"]["id"], univ_cats["Интернет и связь"]["id"])
        self.assertEqual(pvz_cats["Страховые взносы"]["id"], mp_cats["Страховые взносы"]["id"])

        # Каждый шаблон содержит только свой отраслевой набор, а не весь справочник
        self.assertIn("Вознаграждение от маркетплейса", pvz_cats)
        self.assertNotIn("Вознаграждение от маркетплейса", mp_cats)
        self.assertIn("Комиссия маркетплейса", mp_cats)
        self.assertNotIn("Комиссия маркетплейса", pvz_cats)

    def test_2_projects_reuse_categories_without_duplicates_and_keep_isolation(self):
        total_before = self.db.query(Category).count()

        p1 = create_project(
            ProjectIn(name="ПВЗ на Ленина", template_code="pvz"),
            db=self.db,
            user=self.user,
        )
        # Второй проект создаём в старом формате (через categories seed), как это делает текущий фронтенд
        p2 = create_project(
            ProjectIn(
                name="Магазин Ozon",
                categories=[
                    CategorySeed(name="Продажа товаров", type=TransactionType.INCOME),
                    CategorySeed(name="Коммунальные услуги", type=TransactionType.EXPENSE),
                    CategorySeed(name="Интернет и связь", type=TransactionType.EXPENSE),
                    CategorySeed(name="Уникальная статья Ozon", type=TransactionType.EXPENSE),
                ],
            ),
            db=self.db,
            user=self.user,
        )

        # Добавилась ровно 1 уникальная пользовательская статья; системные не продублировались
        total_after = self.db.query(Category).count()
        self.assertEqual(total_after, total_before + 1)

        p1_cats = list_categories(project_id=p1["id"], db=self.db, user=self.user)
        p2_cats = list_categories(project_id=p2["id"], db=self.db, user=self.user)
        p1_names = {c["name"] for c in p1_cats}
        p2_names = {c["name"] for c in p2_cats}

        # Статья второго проекта не утекла в первый проект
        self.assertIn("Уникальная статья Ozon", p2_names)
        self.assertNotIn("Уникальная статья Ozon", p1_names)
        self.assertIn("Вознаграждение от маркетплейса", p1_names)
        self.assertNotIn("Вознаграждение от маркетплейса", p2_names)

        # Повторное подключение того же шаблона не создаёт дублей
        reapply = apply_project_template(
            project_id=p1["id"],
            template_code="pvz",
            payload=TemplateApplyIn(),
            db=self.db,
            user=self.user,
        )
        self.assertEqual(len(reapply["attached"]), 0)
        self.assertEqual(len(reapply["already_attached"]), 14)
        self.assertEqual(self.db.query(Category).count(), total_after)

    def test_3_matching_rules_for_equivalent_ambiguous_and_forbidden_pairs(self):
        p_base = create_project(ProjectIn(name="Базовый проект"), db=self.db, user=self.user)

        # Пользовательские статьи, созданные ранее вручную
        user_comm = Category(
            user_id=self.user.id,
            project_id=p_base["id"],
            name="Коммуналка",
            type=TransactionType.EXPENSE,
            is_system=False,
            is_active=True,
        )
        user_rent = Category(
            user_id=self.user.id,
            project_id=p_base["id"],
            name="Аренда",
            type=TransactionType.EXPENSE,
            is_system=False,
            is_active=True,
        )
        user_transport = Category(
            user_id=self.user.id,
            project_id=p_base["id"],
            name="Транспортные расходы",
            type=TransactionType.EXPENSE,
            is_system=False,
            is_active=True,
        )
        self.db.add_all([user_comm, user_rent, user_transport])
        self.db.commit()

        p_pvz = create_project(ProjectIn(name="Новый ПВЗ"), db=self.db, user=self.user)
        preview_pvz = preview_project_template(p_pvz["id"], "pvz", db=self.db, user=self.user)
        items_pvz = {i["template_item"]["name"]: i for i in preview_pvz["items"]}

        # «Коммуналка» -> «Коммунальные услуги»: возможное соответствие, требует подтверждения
        self.assertEqual(items_pvz["Коммунальные услуги"]["status"], "suggested_equivalent")
        self.assertTrue(items_pvz["Коммунальные услуги"]["requires_user_choice"])
        self.assertEqual(items_pvz["Коммунальные услуги"]["candidates"][0]["id"], user_comm.id)

        # «Аренда» -> «Аренда помещения»: неоднозначное соответствие, автообъединения нет
        self.assertEqual(items_pvz["Аренда помещения"]["status"], "ambiguous")
        self.assertTrue(items_pvz["Аренда помещения"]["requires_user_choice"])
        self.assertEqual(items_pvz["Аренда помещения"]["candidates"][0]["id"], user_rent.id)

        # Пользователь подтвердил повторное использование своей статьи «Коммуналка»
        applied = apply_project_template(
            project_id=p_pvz["id"],
            template_code="pvz",
            payload=TemplateApplyIn(
                resolutions={
                    "sys_exp_utilities": {"action": "use_existing", "category_id": user_comm.id},
                    "sys_exp_premises_rent": {"action": "use_system"},
                }
            ),
            db=self.db,
            user=self.user,
        )
        reused_ids = {c["id"] for c in applied["reused"]}
        self.assertIn(user_comm.id, reused_ids)

        # «Логистика и доставка» и «Транспортные расходы» не должны сопоставляться автоматически
        p_mp = create_project(ProjectIn(name="Новый Селлер"), db=self.db, user=self.user)
        preview_mp = preview_project_template(p_mp["id"], "marketplace_seller", db=self.db, user=self.user)
        items_mp = {i["template_item"]["name"]: i for i in preview_mp["items"]}
        self.assertEqual(items_mp["Логистика и доставка"]["status"], "matched_system")
        self.assertFalse(items_mp["Логистика и доставка"]["requires_user_choice"])
        self.assertEqual(items_mp["Логистика и доставка"]["candidates"], [])

    def test_4_merge_categories_preserves_transactions_and_totals(self):
        proj = create_project(ProjectIn(name="Проект для слияния", template_code="pvz"), db=self.db, user=self.user)
        target_cat = self.db.query(Category).filter_by(system_code="sys_exp_utilities").first()

        dup_cat = Category(
            user_id=self.user.id,
            project_id=proj["id"],
            name="Коммуналка дубль",
            type=TransactionType.EXPENSE,
            is_system=False,
            is_active=True,
        )
        self.db.add(dup_cat)
        self.db.commit()
        self.db.refresh(dup_cat)

        tx = create_transaction(
            TransactionIn(
                project_id=proj["id"],
                category_id=dup_cat.id,
                type=TransactionType.EXPENSE,
                amount=Decimal("12500.00"),
                date_fact=datetime.date(2026, 10, 10),
                date_period=datetime.date(2026, 10, 10),
                comment="Оплата света",
            ),
            db=self.db,
            user=self.user,
        )

        merge_result = merge_user_categories(
            CategoryMergeIn(source_category_id=dup_cat.id, target_category_id=target_cat.id),
            db=self.db,
            user=self.user,
        )
        self.assertEqual(merge_result["moved_transactions_count"], 1)
        self.assertTrue(merge_result["source_deleted"])
        self.assertIsNone(self.db.query(Category).filter_by(id=dup_cat.id).first())

        updated_tx = self.db.query(Transaction).filter_by(id=tx["id"]).first()
        self.assertEqual(updated_tx.category_id, target_cat.id)
        self.assertEqual(updated_tx.amount, Decimal("12500.00"))

        rep = report(
            ReportRequestSchema(
                project_ids=[proj["id"]],
                period_start=datetime.date(2026, 10, 1),
                period_end=datetime.date(2026, 10, 31),
                method="PNL",
            ),
            user=self.user,
            db=self.db,
        )
        self.assertEqual(rep.expense, Decimal("12500.00"))
        self.assertEqual(rep.count, 1)
        self.assertEqual(rep.expense_rows[0].id, target_cat.id)

    def test_5_accrual_vs_cash_accounting_methods_and_dates(self):
        proj = create_project(ProjectIn(name="Арендный проект", template_code="pvz"), db=self.db, user=self.user)
        rent_cat = self.db.query(Category).filter_by(system_code="sys_exp_premises_rent").first()

        # Пример из ТЗ: 25 октября оплатили аренду за ноябрь (date_period = 30 ноября)
        created = create_transaction(
            TransactionIn(
                project_id=proj["id"],
                category_id=rent_cat.id,
                type=TransactionType.EXPENSE,
                amount=Decimal("50000.00"),
                date_fact=datetime.date(2026, 10, 25),
                date_period=datetime.date(2026, 11, 30),
                comment="Аренда за ноябрь",
            ),
            db=self.db,
            user=self.user,
        )
        self.assertEqual(created["date_fact"], "2026-10-25")
        self.assertEqual(created["date_period"], "2026-11-30")

        # Кассовый метод (CASH_FLOW): расход в октябре, ноль в ноябре
        oct_cash = report(
            ReportRequestSchema(
                project_ids=[proj["id"]],
                period_start=datetime.date(2026, 10, 1),
                period_end=datetime.date(2026, 10, 31),
                method="CASH_FLOW",
            ),
            user=self.user,
            db=self.db,
        )
        nov_cash = report(
            ReportRequestSchema(
                project_ids=[proj["id"]],
                period_start=datetime.date(2026, 11, 1),
                period_end=datetime.date(2026, 11, 30),
                method="CASH_FLOW",
            ),
            user=self.user,
            db=self.db,
        )
        self.assertEqual(oct_cash.expense, Decimal("50000.00"))
        self.assertEqual(nov_cash.expense, Decimal("0.00"))

        # Метод начисления (PNL): ноль в октябре, расход в ноябре
        oct_pnl = report(
            ReportRequestSchema(
                project_ids=[proj["id"]],
                period_start=datetime.date(2026, 10, 1),
                period_end=datetime.date(2026, 10, 31),
                method="PNL",
            ),
            user=self.user,
            db=self.db,
        )
        nov_pnl = report(
            ReportRequestSchema(
                project_ids=[proj["id"]],
                period_start=datetime.date(2026, 11, 1),
                period_end=datetime.date(2026, 11, 30),
                method="PNL",
            ),
            user=self.user,
            db=self.db,
        )
        self.assertEqual(oct_pnl.expense, Decimal("0.00"))
        self.assertEqual(nov_pnl.expense, Decimal("50000.00"))

        # Фильтрация списка операций и дашборда по методу учёта
        pnl_txs = list_transactions(
            project_id=proj["id"],
            method="PNL",
            period_start=datetime.date(2026, 11, 1),
            period_end=datetime.date(2026, 11, 30),
            db=self.db,
            user=self.user,
        )
        self.assertEqual(len(pnl_txs), 1)

        oct_dash = dashboard(
            project_id=proj["id"],
            method="CASH_FLOW",
            period_start=datetime.date(2026, 10, 1),
            period_end=datetime.date(2026, 10, 31),
            db=self.db,
            user=self.user,
        )
        self.assertEqual(oct_dash["expense"], 50000.0)

        # Редактирование операции корректно обновляет обе даты
        updated = update_transaction(
            transaction_id=created["id"],
            payload=TransactionIn(
                project_id=proj["id"],
                category_id=rent_cat.id,
                type=TransactionType.EXPENSE,
                amount=Decimal("55000.00"),
                date_fact=datetime.date(2026, 10, 26),
                date_period=datetime.date(2026, 12, 1),
                comment="Аренда перенесена на декабрь",
            ),
            db=self.db,
            user=self.user,
        )
        self.assertEqual(updated["date_fact"], "2026-10-26")
        self.assertEqual(updated["date_period"], "2026-12-01")

    def test_6_reports_empty_project_ids_and_archived_category_preserved(self):
        proj = create_project(ProjectIn(name="Архивный тест"), db=self.db, user=self.user)
        custom = Category(
            user_id=self.user.id,
            project_id=proj["id"],
            name="Разовый подрядчик",
            type=TransactionType.EXPENSE,
            is_system=False,
            is_active=True,
        )
        self.db.add(custom)
        self.db.commit()
        self.db.refresh(custom)

        create_transaction(
            TransactionIn(
                project_id=proj["id"],
                category_id=custom.id,
                type=TransactionType.EXPENSE,
                amount=Decimal("7000.00"),
                date_fact=datetime.date(2026, 10, 15),
                date_period=datetime.date(2026, 10, 15),
            ),
            db=self.db,
            user=self.user,
        )

        # Деактивируем категорию и проверяем, что операция не исчезла из отчёта
        update_project_category(
            project_id=proj["id"],
            category_id=custom.id,
            payload=CategoryUpdate(is_active=False),
            db=self.db,
            user=self.user,
        )
        rep = report(
            ReportRequestSchema(
                project_ids=[proj["id"]],
                period_start=datetime.date(2026, 10, 1),
                period_end=datetime.date(2026, 10, 31),
                method="PNL",
            ),
            user=self.user,
            db=self.db,
        )
        self.assertEqual(rep.expense, Decimal("7000.00"))
        self.assertEqual(rep.count, 1)

        # Пустой список project_ids=[] должен вернуть пустой отчёт, а не все проекты
        empty_rep = report(
            ReportRequestSchema(
                project_ids=[],
                period_start=datetime.date(2026, 10, 1),
                period_end=datetime.date(2026, 10, 31),
                method="PNL",
            ),
            user=self.user,
            db=self.db,
        )
        self.assertEqual(empty_rep.expense, Decimal("0.00"))
        self.assertEqual(empty_rep.count, 0)

    def test_7_statement_import_does_not_overwrite_existing_date_period(self):
        batch = ImportBatch(
            user_id=self.user.id,
            filename="test.csv",
            file_format="csv",
        )
        self.db.add(batch)
        self.db.flush()

        imported_tx = ImportedTransaction(
            import_batch_id=batch.id,
            transaction_date=datetime.date(2026, 10, 25),
            date_fact=datetime.date(2026, 10, 25),
            date_period=datetime.date(2026, 11, 30),
            amount=Decimal("50000.00"),
            direction="expense",
        )
        self.db.add(imported_tx)
        self.db.commit()
        self.db.refresh(imported_tx)

        res = update_imported_transaction(
            transaction_id=imported_tx.id,
            payload=TransactionUpdateRequest(transaction_date=datetime.date(2026, 10, 26)),
            db=self.db,
            user=self.user,
        )
        self.assertEqual(res["date_fact"], datetime.date(2026, 10, 26))
        self.assertEqual(res["date_period"], datetime.date(2026, 11, 30))


    def test_8_update_transaction_with_deactivated_category(self):
        from fastapi import HTTPException

        proj = create_project(ProjectIn(name='Кофейня тест', template_code='pvz'), db=self.db, user=self.user)
        cat_a = self.db.query(Category).filter_by(system_code='sys_exp_utilities').first()
        cat_b = self.db.query(Category).filter_by(system_code='sys_exp_premises_rent').first()

        tx = create_transaction(
            TransactionIn(
                project_id=proj['id'],
                category_id=cat_a.id,
                type=TransactionType.EXPENSE,
                amount=Decimal('10000.00'),
                date_fact=datetime.date(2026, 11, 14),
                date_period=datetime.date(2026, 11, 14),
                comment='До деактивации',
            ),
            db=self.db,
            user=self.user,
        )

        update_project_category(
            project_id=proj['id'],
            category_id=cat_a.id,
            payload=CategoryUpdate(is_active=False),
            db=self.db,
            user=self.user,
        )
        update_project_category(
            project_id=proj['id'],
            category_id=cat_b.id,
            payload=CategoryUpdate(is_active=False),
            db=self.db,
            user=self.user,
        )

        updated = update_transaction(
            transaction_id=tx['id'],
            payload=TransactionIn(
                project_id=proj['id'],
                category_id=cat_a.id,
                type=TransactionType.EXPENSE,
                amount=Decimal('12000.00'),
                date_fact=datetime.date(2026, 11, 5),
                date_period=datetime.date(2026, 10, 31),
                comment='Обновлены даты',
            ),
            db=self.db,
            user=self.user,
        )
        self.assertEqual(updated['date_fact'], '2026-11-05')
        self.assertEqual(updated['date_period'], '2026-10-31')
        self.assertEqual(Decimal(str(updated['amount'])), Decimal('12000.00'))
        self.assertEqual(updated['comment'], 'Обновлены даты')

        with self.assertRaises(HTTPException) as ctx:
            update_transaction(
                transaction_id=tx['id'],
                payload=TransactionIn(
                    project_id=proj['id'],
                    category_id=cat_b.id,
                    type=TransactionType.EXPENSE,
                    amount=Decimal('12000.00'),
                    date_fact=datetime.date(2026, 11, 5),
                    date_period=datetime.date(2026, 10, 31),
                ),
                db=self.db,
                user=self.user,
            )
        self.assertEqual(ctx.exception.status_code, 422)

        with self.assertRaises(HTTPException) as create_ctx:
            create_transaction(
                TransactionIn(
                    project_id=proj['id'],
                    category_id=cat_a.id,
                    type=TransactionType.EXPENSE,
                    amount=Decimal('5000.00'),
                    date_fact=datetime.date(2026, 11, 6),
                    date_period=datetime.date(2026, 11, 6),
                ),
                db=self.db,
                user=self.user,
            )
        self.assertEqual(create_ctx.exception.status_code, 422)


if __name__ == "__main__":
    unittest.main()