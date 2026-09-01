from pathlib import Path
from types import SimpleNamespace

import pytest

from monopoly.normalized_json import normalized_transactions
from monopoly.pdf import PdfPage
from monopoly.statements import Transaction


CURRENT_IBAN = "FR7630006000011234567890189"
SAVINGS_IBAN = "FR5930006000021234567890189"


def statement(*lines: str):
    return SimpleNamespace(
        pages=[PdfPage("\n".join(lines))],
        bank_name="la_banque_postale",
        file_path=Path("statement.pdf"),
    )


def transaction(date: str, description: str, amount: float, line_number: int) -> Transaction:
    return Transaction(
        transaction_date=date,
        description=description,
        amount=amount,
        page_number=1,
        line_number=line_number,
    )


def test_account_id_follows_the_section_before_each_transaction():
    source = statement(
        "Compte Courant Postal",
        f"IBAN : {CURRENT_IBAN}",
        "Date Operations",
        "01/07 COURANT -10,00",
        "Livret A",
        f"IBAN : {SAVINGS_IBAN}",
        "02/07 LIVRET 5,00",
    )

    result = normalized_transactions(
        source,
        [
            transaction("2026-07-01", "COURANT", -10, 4),
            transaction("2026-07-02", "LIVRET", 5, 7),
        ],
    )

    assert [row.account_id for row in result] == [CURRENT_IBAN, SAVINGS_IBAN]


def test_account_without_iban_is_not_assigned_to_the_previous_section():
    source = statement(
        "Compte Courant Postal",
        f"IBAN : {CURRENT_IBAN}",
        "Date Operations",
        "01/07 COURANT -10,00",
        "Livret Jeune",
        "02/07 LIVRET SANS IBAN 5,00",
    )

    with pytest.raises(ValueError, match="No account identifier found"):
        normalized_transactions(
            source,
            [transaction("2026-07-02", "LIVRET SANS IBAN", 5, 6)],
        )


def test_account_id_continues_across_a_page_break():
    source = SimpleNamespace(
        pages=[
            PdfPage(
                "\n".join(
                    [
                        "Compte Courant Postal",
                        f"IBAN : {CURRENT_IBAN}",
                        "Date Operations",
                    ]
                )
            ),
            PdfPage("\n".join(["Vos opérations Compte Courant Postal (suite)", "Date Operations", "02/07 COURANT 5,00"])),
        ],
        bank_name="la_banque_postale",
        file_path=Path("statement.pdf"),
    )

    result = normalized_transactions(
        source,
        [transaction("2026-07-02", "COURANT", 5, 3)],
    )

    assert result[0].account_id == CURRENT_IBAN


def test_trade_republic_products_use_distinct_account_ids():
    source = SimpleNamespace(
        pages=[
            PdfPage(
                "\n".join(
                    [
                        f"IBAN : {CURRENT_IBAN}",
                        "COMPTES ESPÈCES",
                        "2026-01-20 Virement -10,00",
                        "FONDS MONÉTAIRE",
                        "2026-01-21 Achat 496,32",
                        "Compte PEA 0,00 €",
                        "2026-04-27 Versement PEA 100,00",
                    ]
                )
            )
        ],
        bank_name="trade_republic",
        file_path=Path("statement.pdf"),
    )

    result = normalized_transactions(
        source,
        [
            transaction("2026-01-20", "Virement", -10, 3),
            transaction("2026-01-21", "Achat", 496.32, 5),
            transaction("2026-04-27", "Versement PEA", 100, 7),
        ],
    )

    assert [row.account_id for row in result] == [
        CURRENT_IBAN,
        "trade_republic:money_market",
        "trade_republic:pea",
    ]
