"""Bridge Monopoly statements to Gestio's normalized JSON contract."""

import json
import re
from datetime import date
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
from typing import Iterable

from monopoly.contract import NormalizedTransaction, SourceMetadata, TransactionSourceType
from monopoly.statements import BaseStatement, Transaction

_IBAN_RE = re.compile(r"\b[A-Z]{2}\s?\d{2}(?:\s?[A-Z0-9]{3,5}){3,8}\b", re.IGNORECASE)
_IBAN_LABEL_RE = re.compile(r"\bIBAN\b", re.IGNORECASE)
_ACCOUNT_SECTION_RE = re.compile(r"^\s*(?:Compte(?:s)?|Livret(?:s)?)\s+(?:[A-ZÀ-Ÿ]|d['\u2019]É)")
_TRADE_REPUBLIC_PEA_RE = re.compile(r"^\s*Compte\s+PEA(?:\s|$)", re.IGNORECASE)
_TRADE_REPUBLIC_MONEY_MARKET_RE = re.compile(r"^\s*FONDS\s+MONÉTAIRE(?:\s|$)", re.IGNORECASE)
_PREFIX_RE = re.compile(r"^(?:ACHAT\s+CB|CARTE|CB|PRLV|VIR(?:EMENT)?(?:\s+SEPA)?)\s+", re.IGNORECASE)


def _valid_ibans(line: str) -> list[str]:
    result = []
    for match in _IBAN_RE.finditer(line):
        candidate = re.sub(r"\s+", "", match.group()).upper()
        if _is_valid_iban(candidate):
            result.append(candidate)
    return result


def _document_account_ids(statement: BaseStatement) -> list[str]:
    result = []
    for page in statement.pages:
        for line in page.lines:
            for candidate in _valid_ibans(line):
                if candidate not in result:
                    result.append(candidate)
    return result


def extract_account_id(statement: BaseStatement) -> str | None:
    return next(iter(_document_account_ids(statement)), None)


def _trade_republic_product_id(line: str, bank_name: str) -> str | None:
    if bank_name != "trade_republic":
        return None
    if _TRADE_REPUBLIC_PEA_RE.match(line):
        return "trade_republic:pea"
    if _TRADE_REPUBLIC_MONEY_MARKET_RE.match(line):
        return "trade_republic:money_market"
    return None


def _transaction_account_id(
    statement: BaseStatement,
    transaction: Transaction,
    fallback: str | None,
) -> str | None:
    if transaction.page_number is None or transaction.line_number is None:
        return fallback

    page_index = transaction.page_number - 1
    if not 0 <= page_index < len(statement.pages):
        return fallback

    # ponytail: bounded PDF scan; precompute account sections only if very large statements require it.
    lines_before_transaction = [
        line
        for page in statement.pages[:page_index]
        for line in page.lines
    ]
    lines_before_transaction.extend(statement.pages[page_index].lines[: transaction.line_number - 1])
    active_account = None
    saw_account_section = False
    for line in lines_before_transaction:
        product_account = _trade_republic_product_id(line, statement.bank_name)
        if product_account:
            active_account = product_account
            saw_account_section = True
            continue
        if _ACCOUNT_SECTION_RE.match(line):
            active_account = None
            saw_account_section = True
        if _IBAN_LABEL_RE.search(line):
            candidates = _valid_ibans(line)
            if candidates:
                active_account = candidates[-1]

    return active_account or (None if saw_account_section else fallback)


def _is_valid_iban(value: str) -> bool:
    if not 15 <= len(value) <= 34 or not re.fullmatch(r"[A-Z]{2}\d{2}[A-Z0-9]+", value):
        return False
    rearranged = value[4:] + value[:4]
    remainder = 0
    for character in rearranged:
        digits = str(ord(character) - ord("A") + 10) if character.isalpha() else character
        for digit in digits:
            remainder = (remainder * 10 + int(digit)) % 97
    return remainder == 1


def normalize_description(description: str) -> str:
    compact = " ".join(description.split())
    return _PREFIX_RE.sub("", compact).strip() or compact


def _cents(value: float | None) -> int | None:
    if value is None:
        return None
    return int((Decimal(str(value)) * 100).quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def normalized_transactions(
    statement: BaseStatement,
    transactions: Iterable[Transaction] | None = None,
    *,
    account_id: str | None = None,
) -> list[NormalizedTransaction]:
    document_accounts = _document_account_ids(statement)
    resolved_account = account_id or (document_accounts[0] if len(document_accounts) == 1 else None)
    if not resolved_account and not document_accounts:
        raise ValueError("No IBAN found in statement; pass account_id explicitly")
    if resolved_account:
        resolved_account = re.sub(r"\s+", "", resolved_account).upper()

    occurrence: dict[tuple[str, str, int], int] = {}
    result = []
    for transaction in transactions or statement.transactions or []:
        transaction_account = _transaction_account_id(statement, transaction, resolved_account)
        if not transaction_account:
            raise ValueError(
                f"No account identifier found for transaction on page {transaction.page_number}, "
                f"line {transaction.line_number}"
            )
        amount_cents = _cents(transaction.amount)
        if amount_cents is None:
            raise ValueError("A transaction amount cannot be empty")
        booking_date = date.fromisoformat(transaction.date)
        clean = normalize_description(transaction.description)
        key = (transaction_account, booking_date.isoformat(), amount_cents)
        index = occurrence.get(key, 0)
        occurrence[key] = index + 1
        result.append(
            NormalizedTransaction(
                id=NormalizedTransaction.compute_fingerprint(
                    transaction_account,
                    booking_date,
                    amount_cents,
                    clean,
                    index,
                ),
                account_id=transaction_account,
                booking_date=booking_date,
                amount_cents=amount_cents,
                balance_after_cents=_cents(transaction.balance),
                raw_description=transaction.description,
                clean_description=clean,
                source=SourceMetadata(
                    source_type=TransactionSourceType.PDF,
                    provider=statement.bank_name,
                    file_name=statement.file_path.name if statement.file_path else None,
                    page_number=transaction.page_number,
                ),
            )
        )
    return result


def write_normalized_json(
    statement: BaseStatement,
    transactions: Iterable[Transaction],
    output_directory: Path | str,
    *,
    preserve_filename: bool,
    account_id: str | None = None,
) -> Path:
    output_directory = Path(output_directory)
    filename = f"{statement.file_path.stem}.json" if preserve_filename and statement.file_path else "normalized.json"
    output_path = output_directory / filename
    payload = [transaction.model_dump(mode="json") for transaction in normalized_transactions(statement, transactions, account_id=account_id)]
    output_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return output_path
