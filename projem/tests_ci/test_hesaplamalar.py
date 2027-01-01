"""PortföyOptim hesaplama yardımcıları için otomatik testler (GitHub Actions CI)."""
import os
import sys
from datetime import date

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from services.helpers import (  # noqa: E402
    SUPPORTED_HORIZON_MONTHS,
    normalize_horizon_months,
    sanitize_months,
    str_to_bool,
)
from utils.dates import add_business_days  # noqa: E402


# --- Ay sayısı temizleme ---------------------------------------------------
@pytest.mark.parametrize("girdi, beklenen", [
    (5, 5),
    ("3", 3),
    (12.0, 12),
    (0, 12),
    (-2, 12),
    (None, 12),
    ("abc", 12),
])
def test_sanitize_months(girdi, beklenen):
    assert sanitize_months(girdi) == beklenen


# --- Vade yuvarlama (1, 3, 6, 12 ay) ---------------------------------------
@pytest.mark.parametrize("girdi, beklenen", [
    (1, 1),
    (3, 3),
    (6, 6),
    (12, 12),
    (2, 1),
    (4, 3),
    (5, 6),
    (9, 6),
    (24, 12),
    ("abc", 12),
    (0, 12),
])
def test_normalize_horizon_months(girdi, beklenen):
    assert normalize_horizon_months(girdi) == beklenen


# --- Evet/Hayır dönüştürme -------------------------------------------------
@pytest.mark.parametrize("girdi, beklenen", [
    ("evet", True),
    ("hayır", False),
    ("TRUE", True),
    ("0", False),
    (False, False),
    (None, True),
    ("belki", True),
])
def test_str_to_bool(girdi, beklenen):
    assert str_to_bool(girdi) == beklenen


# --- İş günü ekleme ----------------------------------------------------------
def test_cuma_arti_bir_is_gunu_pazartesi():
    assert add_business_days(date(2026, 12, 11), 1) == date(2026, 12, 14)


def test_desteklenen_vadeler_dort_tane():
    assert len(SUPPORTED_HORIZON_MONTHS) == 4
