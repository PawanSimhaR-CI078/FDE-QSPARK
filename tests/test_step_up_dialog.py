"""Static checks for the Super Admin step-up dialog (no browser suite exists)."""

import re
from pathlib import Path

TEMPLATE = Path(__file__).resolve().parents[1] / "src/templates/super_admin_system.html"


def test_confirm_button_submits_the_form():
    source = TEMPLATE.read_text(encoding="utf-8")

    assert re.search(r'id="stepUpConfirm"[^>]*type="submit"|'
                     r'type="submit"[^>]*id="stepUpConfirm"', source)
    assert re.search(r"getElementById\('stepUpForm'\)\.addEventListener\('submit'", source)
    assert "preventDefault()" in source
    assert "stepUpConfirm').addEventListener('click'" not in source


def test_accessibility_hooks_are_kept():
    source = TEMPLATE.read_text(encoding="utf-8")

    for fragment in ('autocomplete="current-password"', 'role="alert"',
                     'aria-describedby="stepUpMessage"', 'id="stepUpForm"'):
        assert fragment in source
