import csv
from datetime import date, datetime
from io import BytesIO, StringIO
import re
from typing import Any
import pandas as pd

from app.bank_statement_parser import is_bank_export, parse_bank_export_dataframe


COLUMN_ALIASES: dict[str, list[str]] = {
    "transaction_date": [
        "дата",
        "дата операции",
        "дата платежа",
        "дата списания",
        "дата проводки",
        "date",
        "date_fact",
        "transaction_date",
    ],
    "date_period": [
        "дата обработки",
        "дата периода",
        "period_date",
        "date_period",
    ],
    "amount": [
        "сумма",
        "сумма операции",
        "сумма платежа",
        "amount",
        "sum",
        "value",
    ],
    "debit": [
        "списание",
        "сумма списания",
        "сумма расхода",
        "списание со счета",
        "списание со счёта",
        "расход",
        "дебет",
        "списания",
        "расходы",
        "debit",
    ],
    "credit": [
        "поступление",
        "сумма поступления",
        "сумма прихода",
        "зачисление",
        "поступление на счет",
        "поступление на счёт",
        "приход",
        "кредит",
        "поступления",
        "доход",
        "credit",
    ],
    "direction": [
        "направление",
        "направление движения",
        "вид операции",
        "тип операции",
        "direction",
    ],
    "description": [
        "назначение платежа",
        "назначение",
        "описание",
        "детали платежа",
        "основание платежа",
        "комментарий",
        "comment",
        "description",
        "purpose",
    ],
    "counterparty": [
        "контрагент",
        "наименование контрагента",
        "контрагент (получатель/плательщик)",
        "получатель",
        "плательщик",
        "получатель / плательщик",
        "counterparty",
        "merchant",
    ],
    "account_id": [
        "счёт",
        "счет",
        "банковский счёт",
        "банковский счет",
        "счёт списания",
        "счет списания",
        "account",
        "account_id",
    ],
    "external_id": [
        "идентификатор",
        "идентификатор операции",
        "номер документа",
        "id операции",
        "референс",
        "external_id",
        "doc_id",
        "id",
    ],
    "currency": [
        "валюта",
        "currency",
    ],
}

ALLOWED_CURRENCIES: set[str] = {"RUB", "RUR", "₽", "USD", "EUR", "KZT", "BYN"}


def detect_file_format(filename: str) -> str:
    lower = (filename or "").lower().strip()
    if lower.endswith(".csv"):
        return "csv"
    if lower.endswith(".xlsx"):
        return "xlsx"
    raise ValueError("Поддерживаются только файлы форматов CSV и XLSX.")


def _has_core_columns(col_map: dict[str, str]) -> bool:
    return "transaction_date" in col_map and (
        "amount" in col_map or "debit" in col_map or "credit" in col_map
    )


def _decode_csv_bytes(file_bytes: bytes) -> str:
    for encoding in ("utf-8-sig", "utf-8", "cp1251"):
        try:
            return file_bytes.decode(encoding)
        except UnicodeDecodeError:
            continue
    return file_bytes.decode("utf-8", errors="replace")


def _dedupe_headers(raw_headers: list[Any]) -> list[str]:
    counts: dict[str, int] = {}
    result: list[str] = []
    for idx, raw in enumerate(raw_headers):
        if raw is None or (isinstance(raw, float) and pd.isna(raw)) or pd.isna(raw):
            base = f"col_{idx}"
        else:
            text = re.sub(r"\s+", " ", str(raw).strip())
            base = text if text else f"col_{idx}"
        count = counts.get(base, 0) + 1
        counts[base] = count
        result.append(base if count == 1 else f"{base}__{count}")
    return result


def _promote_header_row(raw_df: pd.DataFrame, max_scan_rows: int = 30) -> pd.DataFrame:
    if raw_df.empty:
        return raw_df
    limit = min(max_scan_rows, len(raw_df))
    best_idx = 0
    best_score = -1

    for idx in range(limit):
        headers = _dedupe_headers(raw_df.iloc[idx].tolist())
        candidate_map = map_columns(pd.DataFrame(columns=headers))
        if _has_core_columns(candidate_map):
            best_idx = idx
            best_score = len(candidate_map)
            break
        if len(candidate_map) >= 2 and len(candidate_map) > best_score:
            best_idx = idx
            best_score = len(candidate_map)

    if best_score < 2 and not _has_core_columns(
        map_columns(pd.DataFrame(columns=_dedupe_headers(raw_df.iloc[0].tolist())))
    ):
        best_idx = 0

    headers = _dedupe_headers(raw_df.iloc[best_idx].tolist())
    body = raw_df.iloc[best_idx + 1 :].copy()
    body.columns = headers
    return body.reset_index(drop=True)


def _find_csv_header_line(text: str, max_scan_lines: int = 30) -> tuple[int, str] | None:
    lines = [line for line in text.splitlines() if line.strip()]
    limit = min(max_scan_lines, len(lines))
    for line_idx in range(limit):
        line = lines[line_idx]
        for sep in (";", ",", "\t"):
            try:
                parts = [part.strip().strip('"').strip() for part in next(csv.reader([line], delimiter=sep))]
            except (csv.Error, StopIteration):
                parts = [part.strip().strip('"').strip() for part in line.split(sep)]
            if len(parts) < 2:
                continue
            headers = _dedupe_headers(parts)
            candidate_map = map_columns(pd.DataFrame(columns=headers))
            if _has_core_columns(candidate_map):
                return line_idx, sep
    return None


def load_dataframe(file_bytes: bytes, file_format: str, default_account_id: str | None = None, default_currency: str = "RUB") -> pd.DataFrame:
    if file_format == "csv":
        if is_bank_export(file_bytes):
            return parse_bank_export_dataframe(file_bytes, default_account_id, default_currency)
        text = _decode_csv_bytes(file_bytes)
        df: pd.DataFrame | None = None
        for encoding in ("utf-8-sig", "utf-8", "cp1251"):
            try:
                df = pd.read_csv(BytesIO(file_bytes), encoding=encoding, sep=None, engine="python")
                break
            except UnicodeDecodeError:
                continue
            except (pd.errors.ParserError, pd.errors.EmptyDataError, csv.Error, ValueError):
                df = None
                break
        if df is None:
            try:
                df = pd.read_csv(StringIO(text), sep=None, engine="python")
            except (pd.errors.ParserError, pd.errors.EmptyDataError, csv.Error, ValueError):
                df = None

        if df is not None and _has_core_columns(map_columns(df)):
            df.columns = _dedupe_headers(list(df.columns))
            return df

        header_hit = _find_csv_header_line(text)
        if header_hit is not None:
            header_line_idx, sep = header_hit
            lines = [line for line in text.splitlines() if line.strip()]
            rebuilt = "\n".join(lines[header_line_idx:])
            parsed_df = pd.read_csv(StringIO(rebuilt), sep=sep, engine="python")
            parsed_df.columns = _dedupe_headers(list(parsed_df.columns))
            return parsed_df

        if df is not None:
            combined_rows = pd.concat(
                [pd.DataFrame([list(df.columns)]), df.set_axis(range(df.shape[1]), axis=1)],
                ignore_index=True,
            )
            promoted = _promote_header_row(combined_rows)
            if _has_core_columns(map_columns(promoted)):
                return promoted
            df.columns = _dedupe_headers(list(df.columns))
            return df

        return pd.read_csv(StringIO(text), sep=";", engine="python")
    if file_format == "xlsx":
        raw_df = pd.read_excel(BytesIO(file_bytes), engine="openpyxl", header=None)
        return _promote_header_row(raw_df)
    raise ValueError("Неподдерживаемый формат файла.")


def _normalize_col_name(col: Any) -> str:
    cleaned = str(col or "").strip().lower().replace("ё", "е")
    cleaned = cleaned.strip('"').strip("'").strip("«»")
    return re.sub(r"\s+", " ", cleaned)


def map_columns(df: pd.DataFrame) -> dict[str, str]:
    normalized_pairs = [(col, _normalize_col_name(col)) for col in df.columns]
    mapping: dict[str, str] = {}
    used_cols: set[Any] = set()

    # Pass 1: exact match across all fields
    for target_field, aliases in COLUMN_ALIASES.items():
        norm_aliases = [alias.replace("ё", "е") for alias in aliases]
        for alias in norm_aliases:
            matched_col = next(
                (col for col, norm_name in normalized_pairs if col not in used_cols and norm_name == alias),
                None,
            )
            if matched_col is not None:
                mapping[target_field] = matched_col
                used_cols.add(matched_col)
                break

    # Pass 2: partial substring match (debit/credit before amount so "сумма списания" isn't stolen)
    partial_order = [
        "debit",
        "credit",
        "transaction_date",
        "date_period",
        "amount",
        "direction",
        "description",
        "counterparty",
        "account_id",
        "external_id",
        "currency",
    ]
    for target_field in partial_order:
        if target_field in mapping:
            continue
        norm_aliases = [alias.replace("ё", "е") for alias in COLUMN_ALIASES[target_field] if len(alias) >= 4]
        for alias in norm_aliases:
            matched_col = next(
                (col for col, norm_name in normalized_pairs if col not in used_cols and alias in norm_name),
                None,
            )
            if matched_col is not None:
                mapping[target_field] = matched_col
                used_cols.add(matched_col)
                break

    return mapping


def _parse_date(value: Any) -> date | None:
    if value is None or (isinstance(value, float) and pd.isna(value)) or pd.isna(value):
        return None
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    text_val = str(value).strip()
    if not text_val:
        return None
    parsed = pd.to_datetime(text_val, dayfirst=True, errors="coerce")
    if pd.isna(parsed):
        return None
    return parsed.date()


def _parse_number(value: Any) -> float | None:
    if value is None or pd.isna(value):
        return None
    if isinstance(value, (int, float)):
        num = float(value)
        return None if pd.isna(num) else num
    raw = str(value).strip()
    if not raw:
        return None
    cleaned = re.sub(r"[^\d,.\-+]", "", raw).replace(" ", "")
    if "," in cleaned and "." in cleaned:
        if cleaned.rfind(",") > cleaned.rfind("."):
            cleaned = cleaned.replace(".", "").replace(",", ".")
        else:
            cleaned = cleaned.replace(",", "")
    elif "," in cleaned:
        cleaned = cleaned.replace(",", ".")
    try:
        num = float(cleaned)
        return None if pd.isna(num) else num
    except ValueError:
        return None


def _normalize_currency(value: Any, default_currency: str = "RUB") -> tuple[str | None, bool]:
    if value is None or pd.isna(value) or str(value).strip() == "":
        return default_currency, True
    raw = str(value).strip().upper()
    if raw in {"₽", "РУБ", "РУБЛЬ", "РУБЛЕЙ", "RUR"}:
        return "RUB", True
    if raw in ALLOWED_CURRENCIES:
        return raw, True
    return raw, False


def _clean_optional_str(value: Any) -> str | None:
    if value is None or pd.isna(value):
        return None
    s = str(value).strip()
    return s if s else None


def parse_and_validate_statement(
    file_bytes: bytes,
    filename: str,
    default_account_id: str | None = None,
    default_currency: str = "RUB",
) -> dict[str, Any]:
    file_format = detect_file_format(filename)
    df = load_dataframe(file_bytes, file_format, default_account_id, default_currency)
    df = df.dropna(how="all")

    col_map = map_columns(df)
    norm_default_currency, _ = _normalize_currency(default_currency, "RUB")
    base_currency = norm_default_currency or "RUB"

    records: list[dict[str, Any]] = []
    valid_count = 0
    invalid_count = 0

    for idx, row in df.iterrows():
        errors: list[str] = []

        raw_date = row[col_map["transaction_date"]] if "transaction_date" in col_map else None
        tx_date = _parse_date(raw_date)
        raw_period_date = row[col_map["date_period"]] if "date_period" in col_map else None
        period_date = _parse_date(raw_period_date) or tx_date
        if tx_date is None:
            errors.append("некорректная или отсутствующая дата операции")

        amount: float | None = None
        direction: str | None = None

        if "amount" in col_map:
            parsed_amt = _parse_number(row[col_map["amount"]])
            if parsed_amt is None:
                errors.append("некорректный числовой формат суммы")
            else:
                if parsed_amt < 0:
                    direction = "expense"
                    amount = abs(parsed_amt)
                elif parsed_amt > 0:
                    direction = "income"
                    amount = parsed_amt
                else:
                    amount = 0.0

        debit_val = _parse_number(row[col_map["debit"]]) if "debit" in col_map else None
        credit_val = _parse_number(row[col_map["credit"]]) if "credit" in col_map else None

        if amount is None and ("debit" in col_map or "credit" in col_map):
            if debit_val is not None and debit_val != 0:
                amount = abs(debit_val)
                direction = "expense"
            elif credit_val is not None and credit_val != 0:
                amount = abs(credit_val)
                direction = "income"
            else:
                errors.append("отсутствует корректная сумма операции")

        if "direction" in col_map and _clean_optional_str(row[col_map["direction"]]):
            raw_dir = _clean_optional_str(row[col_map["direction"]]).lower()
            if any(k in raw_dir for k in ("списан", "расход", "дебет", "debit", "expense", "-")):
                direction = "expense"
            elif any(k in raw_dir for k in ("поступл", "приход", "доход", "кредит", "credit", "+")):
                direction = "income"

        raw_curr = row[col_map["currency"]] if "currency" in col_map else None
        currency, curr_valid = _normalize_currency(raw_curr, base_currency)
        if not curr_valid:
            errors.append(f"недопустимая валюта: {currency}")

        description = (
            _clean_optional_str(row[col_map["description"]])
            if "description" in col_map
            else None
        )
        counterparty = (
            _clean_optional_str(row[col_map["counterparty"]])
            if "counterparty" in col_map
            else None
        )
        account_id = (
            _clean_optional_str(row[col_map["account_id"]])
            if "account_id" in col_map
            else None
        ) or _clean_optional_str(default_account_id)
        external_id = (
            _clean_optional_str(row[col_map["external_id"]])
            if "external_id" in col_map
            else None
        )

        if not description and not counterparty:
            errors.append("отсутствует назначение платежа и контрагент")

        is_valid = len(errors) == 0
        if is_valid:
            valid_count += 1
        else:
            invalid_count += 1

        records.append(
            {
                "row_number": int(idx) + 2 if file_format == "csv" else int(idx) + 2,
                "account_id": account_id,
                "external_id": external_id,
                "transaction_date": tx_date,
                "date_fact": tx_date,
                "date_period": period_date,
                "amount": amount,
                "direction": direction,
                "currency": currency,
                "description": description,
                "counterparty": counterparty,
                "is_valid": is_valid,
                "validation_error": "; ".join(errors) if errors else None,
            }
        )

    if len(records) == 0 or valid_count == 0:
        raise ValueError("В файле не найдено ни одной корректной строки операции.")

    dates = [r["transaction_date"] for r in records if r["transaction_date"] is not None]
    period_start = min(dates) if dates else None
    period_end = max(dates) if dates else None

    return {
        "file_format": file_format,
        "total_rows": len(records),
        "valid_rows": valid_count,
        "invalid_rows": invalid_count,
        "period_start": period_start,
        "period_end": period_end,
        "detected_columns": col_map,
        "records": records,
    }