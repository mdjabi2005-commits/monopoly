import json
from datetime import date
from decimal import Decimal

import pytest
from pydantic import ValidationError

from monopoly.contract import NormalizedTransaction, SourceMetadata, TransactionSourceType


def test_fingerprint_is_deterministic_and_discriminates_occurrences():
    arguments = ("FR761234", date(2026, 8, 26), -464, "Achat vélo Paris")

    assert NormalizedTransaction.compute_fingerprint(*arguments, 0) == NormalizedTransaction.compute_fingerprint(
        *arguments, 0
    )
    assert NormalizedTransaction.compute_fingerprint(*arguments, 0) != NormalizedTransaction.compute_fingerprint(
        *arguments, 1
    )


def test_derived_amounts_are_not_serialized():
    transaction = NormalizedTransaction(
        id="transaction-id",
        account_id="FR761234",
        booking_date=date(2026, 8, 26),
        amount_cents=-464,
        balance_after_cents=1234,
        raw_description="ACHAT VELO PARIS",
        clean_description="VELO PARIS",
        source=SourceMetadata(source_type=TransactionSourceType.PDF, provider="test"),
    )

    assert transaction.amount == Decimal("-4.64")
    assert transaction.balance_after == Decimal("12.34")
    assert "amount" not in NormalizedTransaction.model_fields
    assert "balance_after" not in NormalizedTransaction.model_fields
    amount_cents = json.loads(transaction.model_dump_json())["amount_cents"]
    assert amount_cents == -464
    assert isinstance(amount_cents, int)


def test_amount_cents_rejects_float():
    with pytest.raises(ValidationError):
        NormalizedTransaction(
            id="transaction-id",
            account_id="FR761234",
            booking_date=date(2026, 8, 26),
            amount_cents=12.34,  # type: ignore[arg-type]
            raw_description="ACHAT VELO PARIS",
            clean_description="VELO PARIS",
            source=SourceMetadata(source_type=TransactionSourceType.PDF, provider="test"),
        )
