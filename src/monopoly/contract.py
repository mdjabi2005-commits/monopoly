import hashlib
import re
from datetime import date
from decimal import Decimal
from typing import Any

from pydantic import BaseModel, Field
from strenum import StrEnum


class TransactionStatus(StrEnum):
    BOOKED = "BOOKED"
    PENDING = "PENDING"


class TransactionSourceType(StrEnum):
    PDF = "PDF"
    API = "API"
    MANUAL = "MANUAL"


class SourceMetadata(BaseModel):
    source_type: TransactionSourceType
    provider: str
    file_name: str | None = None
    page_number: int | None = None
    raw_payload: dict[str, Any] | None = None


class NormalizedTransaction(BaseModel):
    id: str
    account_id: str
    external_reference: str | None = None
    booking_date: date
    transaction_date: date | None = None
    amount_cents: int = Field(strict=True)
    currency: str = "EUR"
    balance_after_cents: int | None = None
    raw_description: str
    clean_description: str
    counterparty_name: str | None = None
    counterparty_iban: str | None = None
    status: TransactionStatus = TransactionStatus.BOOKED
    source: SourceMetadata
    reconciliation_id: str | None = None

    @property
    def amount(self) -> Decimal:
        return Decimal(self.amount_cents) / 100

    @property
    def balance_after(self) -> Decimal | None:
        if self.balance_after_cents is None:
            return None
        return Decimal(self.balance_after_cents) / 100

    @classmethod
    def compute_fingerprint(
        cls,
        account_id: str,
        booking_date: date,
        amount_cents: int,
        clean_description: str,
        occurrence_index: int,
    ) -> str:
        tokens = " ".join(sorted(re.findall(r"\w+", clean_description.upper())))
        key = f"{account_id}|{booking_date.isoformat()}|{amount_cents}|{tokens}|{occurrence_index}"
        return hashlib.sha256(key.encode()).hexdigest()
