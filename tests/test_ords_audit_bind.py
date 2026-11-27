"""ORDS audit binds must convert the CLOB :body before passing it to VARCHAR2."""

import re
from pathlib import Path

import pytest

SOURCE = Path(__file__).resolve().parents[1] / "oracle" / "08c_ords_writes.sql"


@pytest.fixture(scope="module")
def sql():
    return SOURCE.read_text(encoding="utf-8")


def test_no_handler_passes_body_clob_to_audit(sql):
    assert re.findall(r"qspark_audit\((?:[^;]|\n)*?,\s*:body\s*,", sql) == []


def test_all_six_audit_calls_convert_body(sql):
    assert sql.count("DBMS_LOB.SUBSTR(:body, 4000, 1)") == 6
