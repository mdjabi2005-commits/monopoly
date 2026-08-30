from datetime import date

from monopoly.contract import compute_fingerprint


def test_fingerprint_is_deterministic_and_discriminates_occurrences():
    arguments = ("FR761234", date(2026, 8, 26), -464, "Achat vélo Paris")

    assert compute_fingerprint(*arguments, 0) == compute_fingerprint(*arguments, 0)
    assert compute_fingerprint(*arguments, 0) != compute_fingerprint(*arguments, 1)
