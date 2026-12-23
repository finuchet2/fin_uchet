import datetime
import io
import os
import unittest
from decimal import Decimal

os.environ.setdefault("DATABASE_URL", "sqlite:///:memory:")
os.environ.setdefault("SECRET_KEY", "test-secret-key")

import openpyxl
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker

from app.models import (
    Base,
    BusinessProject,
    Category,
    ImportBatch,
    ImportedTransaction,
    Transaction,
    TransactionSuggestion,
    TransactionType,
    User,
)
from app.routers.statement_import import (
    ConfirmBatchRequest,
    TransactionUpdateRequest,
    confirm_import_batch,
    update_imported_transaction,
)
from app.statement_importer import parse_and_validate_statement


def _build_sqlite_session_factory():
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


class StatementImportHardeningTestCase(unittest.TestCase):
    def setUp(self):
        SessionLocal = _build_sqlite_session_factory()
        self.db = SessionLocal()
        self.user = User(name="Импорт Тест", email="import-test@example.com")
        self.db.add(self.user)
        self.db.commit()
        self.db.refresh(self.user)

    def tearDown(self):
        self.db.close()

    def _create_batch_and_tx(
        self,
        *,
        status: str = "pending_review",
        direction: str = "expense",
        amount: Decimal = Decimal("1500.00"),
        operation_type: str = "expense",
        category_id: str | None = None,
        project_id: str | None = None,
        business_status: str = "business",
        user_decision: str | None = None,
    ) -> tuple[ImportBatch, ImportedTransaction]:
        batch = ImportBatch(
            user_id=self.user.id,
            filename="statement.xlsx",
            file_format="xlsx",
            status="staged",
        )
        self.db.add(batch)
        self.db.flush()

        tx = ImportedTransaction(
            import_batch_id=batch.id,
            transaction_date=datetime.date(2026, 11, 20),
            date_fact=datetime.date(2026, 11, 20),
            date_period=datetime.date(2026, 11, 20),
            amount=amount,
            direction=direction,
            currency="RUB",
            description="Тестовый платёж",
            counterparty="ООО Тест",
            operation_type=operation_type,
            status=status,
        )
        self.db.add(tx)
        self.db.flush()

        sug = TransactionSuggestion(
            imported_transaction_id=tx.id,
            operation_type=operation_type,
            category_id=category_id,
            project_id=project_id,
            business_status=business_status,
            confidence=0.9,
            reason="Тест",
            user_decision=user_decision,
        )
        self.db.add(sug)
        self.db.commit()
        self.db.refresh(batch)
        self.db.refresh(tx)
        return batch, tx

    def test_1_xlsx_with_metadata_header_rows_and_total_footer(self):
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.append(["АО БанкПример"])
        ws.append(["Выписка по расчётному счёту"])
        ws.append(["Период: 01.11.2026 - 30.11.2026"])
        ws.append(["Счёт: 40702810000000000001"])
        ws.append([])
        ws.append(
            [
                "Дата платежа",
                "Сумма списания",
                "Сумма поступления",
                "Наименование контрагента",
                "Назначение платежа",
            ]
        )
        ws.append(["10.11.2026", 12500.50, None, "ООО Аренда", "Аренда помещения за ноябрь"])
        ws.append(["11.11.2026", None, 48000.00, "ООО Клиент", "Оплата по счёту 12"])
        ws.append(["Итого", 12500.50, 48000.00, None, None])

        buffer = io.BytesIO()
        wb.save(buffer)

        parsed = parse_and_validate_statement(buffer.getvalue(), "bank_statement.xlsx")
        self.assertEqual(parsed["file_format"], "xlsx")
        self.assertEqual(parsed["valid_rows"], 2)
        self.assertEqual(parsed["invalid_rows"], 1)

        valid_records = [r for r in parsed["records"] if r["is_valid"]]
        self.assertEqual(valid_records[0]["direction"], "expense")
        self.assertEqual(valid_records[0]["amount"], 12500.50)
        self.assertEqual(valid_records[0]["counterparty"], "ООО Аренда")
        self.assertEqual(valid_records[1]["direction"], "income")
        self.assertEqual(valid_records[1]["amount"], 48000.00)
        self.assertEqual(valid_records[1]["counterparty"], "ООО Клиент")

    def test_2_csv_with_metadata_lines_and_semicolon_delimiter(self):
        csv_text = "\n".join(
            [
                "Выписка по счёту клиента",
                "Организация: ИП Иванов",
                "Период: ноябрь 2026",
                "Дата операции;Сумма;Направление;Контрагент;Назначение",
                "12.11.2026;3900,00;Списание;ПАО Ростелеком;Оплата интернета",
                "13.11.2026;15000,00;Поступление;ООО Альфа;Выручка за услуги",
            ]
        )
        parsed = parse_and_validate_statement(csv_text.encode("utf-8"), "export.csv")
        self.assertEqual(parsed["file_format"], "csv")
        self.assertEqual(parsed["valid_rows"], 2)
        self.assertEqual(parsed["invalid_rows"], 0)
        self.assertEqual(parsed["records"][0]["direction"], "expense")
        self.assertEqual(parsed["records"][0]["amount"], 3900.0)
        self.assertEqual(parsed["records"][1]["direction"], "income")
        self.assertEqual(parsed["records"][1]["amount"], 15000.0)

    def test_3_confirm_explicit_possible_duplicate_imports_to_ledger(self):
        proj = BusinessProject(user_id=self.user.id, name="Кофейня", is_active=True)
        cat = Category(
            user_id=self.user.id,
            name="Расходники",
            type=TransactionType.EXPENSE,
            is_system=False,
            is_active=True,
        )
        self.db.add_all([proj, cat])
        self.db.commit()

        batch, tx = self._create_batch_and_tx(
            status="possible_duplicate",
            category_id=str(cat.id),
            project_id=str(proj.id),
        )
        res = confirm_import_batch(
            batch_id=batch.id,
            payload=ConfirmBatchRequest(confirmed_ids=[tx.id]),
            db=self.db,
            user=self.user,
        )
        self.assertEqual(res["imported_to_ledger"], 1)
        self.assertEqual(res["skipped_duplicates"], 0)
        self.assertEqual(res["confirmed_ids"], [str(tx.id)])
        self.assertEqual(self.db.query(Transaction).filter_by(user_id=self.user.id).count(), 1)

    def test_4_confirm_auto_assigns_single_active_project(self):
        proj = BusinessProject(user_id=self.user.id, name="Единственный проект", is_active=True)
        cat = Category(
            user_id=self.user.id,
            name="Аренда",
            type=TransactionType.EXPENSE,
            is_system=False,
            is_active=True,
        )
        self.db.add_all([proj, cat])
        self.db.commit()

        batch, tx = self._create_batch_and_tx(
            category_id=cat.name,
            project_id=None,
        )
        # Ensure placeholder "Без проекта" in PATCH normalizes back to None
        update_imported_transaction(
            transaction_id=tx.id,
            payload=TransactionUpdateRequest(project_name="Без проекта"),
            db=self.db,
            user=self.user,
        )
        res = confirm_import_batch(
            batch_id=batch.id,
            payload=ConfirmBatchRequest(confirmed_ids=[tx.id]),
            db=self.db,
            user=self.user,
        )
        self.assertEqual(res["imported_to_ledger"], 1)
        self.assertEqual(res["unclassified_count"], 0)
        created = self.db.query(Transaction).filter_by(user_id=self.user.id).one()
        self.assertEqual(created.project_id, proj.id)
        self.assertEqual(created.category_id, cat.id)

    def test_5_confirm_skips_unclassified_without_creating_junk_category(self):
        p1 = BusinessProject(user_id=self.user.id, name="Проект 1", is_active=True)
        p2 = BusinessProject(user_id=self.user.id, name="Проект 2", is_active=True)
        self.db.add_all([p1, p2])
        self.db.commit()

        batch, tx = self._create_batch_and_tx(
            category_id=None,
            project_id=None,
        )
        update_imported_transaction(
            transaction_id=tx.id,
            payload=TransactionUpdateRequest(
                category_name="Неопределённое",
                project_name="Без проекта",
            ),
            db=self.db,
            user=self.user,
        )
        res = confirm_import_batch(
            batch_id=batch.id,
            payload=ConfirmBatchRequest(confirmed_ids=[tx.id]),
            db=self.db,
            user=self.user,
        )
        self.assertEqual(res["imported_to_ledger"], 0)
        self.assertEqual(res["unclassified_count"], 1)
        self.assertEqual(res["pending_review_count"], 1)
        self.assertEqual(res["confirmed_ids"], [])
        self.assertEqual(self.db.query(Category).filter_by(name="Неопределённое").count(), 0)
        self.assertEqual(self.db.query(Transaction).filter_by(user_id=self.user.id).count(), 0)

    def test_6_confirm_marks_personal_expense_as_non_reportable(self):
        batch, tx = self._create_batch_and_tx(
            operation_type="expense",
            business_status="personal",
        )
        res = confirm_import_batch(
            batch_id=batch.id,
            payload=ConfirmBatchRequest(confirmed_ids=[tx.id]),
            db=self.db,
            user=self.user,
        )
        self.assertEqual(res["confirmed_non_reportable"], 1)
        self.assertEqual(res["imported_to_ledger"], 0)
        self.assertEqual(res["confirmed_ids"], [str(tx.id)])
        self.assertEqual(self.db.query(Transaction).filter_by(user_id=self.user.id).count(), 0)

    def test_7_confirm_non_reportable_types_skip_ledger(self):
        for op_type in ("cash_withdrawal", "individual_transfer"):
            with self.subTest(op_type=op_type):
                batch, tx = self._create_batch_and_tx(
                    operation_type=op_type,
                    business_status="business",
                )
                res = confirm_import_batch(
                    batch_id=batch.id,
                    payload=ConfirmBatchRequest(confirmed_ids=[tx.id]),
                    db=self.db,
                    user=self.user,
                )
                self.assertEqual(res["confirmed_non_reportable"], 1)
                self.assertEqual(res["imported_to_ledger"], 0)
                self.assertEqual(res["confirmed_ids"], [str(tx.id)])
                self.assertEqual(self.db.query(Transaction).filter_by(user_id=self.user.id).count(), 0)


if __name__ == "__main__":
    unittest.main()
