import hashlib
import re
from datetime import date

from gestio_core.contract import (
    NormalizedTransaction,
    SourceMetadata,
    TransactionSourceType,
    TransactionStatus,
)

__all__ = [
    "NormalizedTransaction",
    "SourceMetadata",
    "TransactionSourceType",
    "TransactionStatus",
    "compute_fingerprint",
]


def compute_fingerprint(
    account_id: str,
    booking_date: date,
    amount_cents: int,
    clean_description: str,
    occurrence_index: int,
) -> str:
    tokens = " ".join(sorted(re.findall(r"\w+", clean_description.upper())))
    key = f"{account_id}|{booking_date.isoformat()}|{amount_cents}|{tokens}|{occurrence_index}"
    return hashlib.sha256(key.encode()).hexdigest()
