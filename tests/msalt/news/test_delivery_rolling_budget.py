import sqlite3

import pytest

from msalt.news.delivery import DeliveryLedger
from msalt.storage import Storage


def test_legacy_usage_expires_exactly_after_seven_days(tmp_path):
    database = str(tmp_path / "ledger.db")
    Storage(database).initialize()
    now = 2_000_000_000.0
    ledger = DeliveryLedger(database, clock=lambda: now)

    for index in range(24):
        ledger.begin("123", "", f"2026-10-{index + 1:02d}", "morning")

    now += 7 * 24 * 60 * 60 - 1
    with pytest.raises(ValueError, match="generations quota exhausted"):
        ledger.begin("123", "", "2026-11-01", "morning")

    now += 1
    latest, owned = ledger.begin("123", "", "2026-11-01", "morning")
    assert owned
    assert ledger.begin("123", "", "2026-11-01", "morning") == (latest, False)
    assert len(ledger.list()) == 25
    with sqlite3.connect(database) as connection:
        assert connection.execute(
            "SELECT used FROM news_delivery_budget WHERE name='generations'"
        ).fetchone() == (25,)


@pytest.mark.parametrize("legacy", [False, True])
def test_part_budget_expiry_retains_payload(tmp_path, monkeypatch, legacy):
    from msalt.news.briefing import GeneratedBriefing
    from msalt.news.delivery import LIMITS

    database = str(tmp_path / "parts.db")
    Storage(database).initialize()
    now = 2_000_000_000.0
    ledger = DeliveryLedger(database, clock=lambda: now)
    monkeypatch.setitem(LIMITS, "parts", 1)

    original, _ = ledger.begin("123", "", "2026-10-01", "morning")
    ledger.prepare(original["delivery_id"], original["owner"], GeneratedBriefing("original", ()))
    if legacy:
        with sqlite3.connect(database) as connection:
            connection.execute("DELETE FROM news_delivery_attempts WHERE outcome='parts_prepared'")

    now += 7 * 24 * 60 * 60 + (300 if legacy else 0) - 1
    next_row, _ = ledger.begin("123", "", "2026-10-08", "morning")
    latest = GeneratedBriefing("new", ())
    with pytest.raises(ValueError, match="parts quota exhausted"):
        ledger.prepare(next_row["delivery_id"], next_row["owner"], latest)
    now += 1
    ledger.prepare(next_row["delivery_id"], next_row["owner"], latest)
    assert ledger.show(original["delivery_id"])["parts"][0]["text"] == "original"


def test_manual_retry_budget_expires_without_resetting_ack(tmp_path):
    from msalt.news.briefing import GeneratedBriefing

    database = str(tmp_path / "retry.db")
    Storage(database).initialize()
    now = 2_000_000_000.0
    ledger = DeliveryLedger(database, clock=lambda: now)
    first, _ = ledger.begin("123", "", "2026-10-01", "morning")
    second, _ = ledger.begin("123", "", "2026-10-01", "evening")
    for row in (first, second):
        ledger.prepare(row["delivery_id"], row["owner"], GeneratedBriefing("no articles", ()))

    ident = first["delivery_id"]
    owner = ledger.claim_send(ident, manual=True)
    attempt = ledger.claim_part(ident, owner, 1)
    ledger.ack(ident, owner, 1, attempt, 41)
    ledger.finish(ident, owner)

    with pytest.raises(ValueError, match="manual_retries quota exhausted"):
        ledger.claim_send(second["delivery_id"], manual=True)
    now += 7 * 24 * 60 * 60
    assert ledger.claim_send(second["delivery_id"], manual=True)
    assert ledger.show(ident)["parts"][0]["message_id"] == 41
