"""Booking hold must read the ORDS body once via :body_text."""

import re
from pathlib import Path

SOURCE = Path(__file__).resolve().parents[1] / "oracle" / "08c_ords_writes.sql"


def _hold_handler():
    sql = SOURCE.read_text(encoding="utf-8")
    start = sql.index("qspark_h('api/bookings/hold', 'POST', q'!")
    end = sql.index("!');", start)
    return sql[start:end]


def test_hold_reads_body_text_once():
    handler = _hold_handler()
    assert "v_body VARCHAR2(4000) := :body_text;" in handler
    assert re.search(r"(?<!_):body\b", handler) is None
