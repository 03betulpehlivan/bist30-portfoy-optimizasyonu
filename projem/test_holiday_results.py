"""Hedef gün tatile denk gelince sonuç erken yazılmaz (1 Ocak 2027 örneği).

25 Aralık Cuma kapanışından sonraki tahminin 5. iş günü 1 Ocak'tır ama borsa kapalıdır.
Doğru sonuç 31 Aralık'ın değil, sonraki ilk işlem gününün (4 Ocak) kapanışıdır.
"""
import os
import sqlite3
import sys
import tempfile
import unittest
from datetime import date, datetime
from types import SimpleNamespace
from unittest.mock import patch

import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import testing_db  # noqa: F401  (proje importlarindan once: gercek DB'yi korur, agi kapatir)

import performance_tracker as pt  # noqa: E402
import portfolio_performance_tracker as ppt  # noqa: E402
from utils import dates  # noqa: E402
from utils.last_price import last_price_since  # noqa: E402

PRICES = pd.DataFrame(
    {"AKBNK.IS": [100.0, 101, 102, 103, 104, 110, 120],
     "TUPRS.IS": [200.0, 201, 202, 203, 204, 210, 220],
     "XU030.IS": [1000.0, 1001, 1002, 1003, 1004, 1050, 1060]},
    index=pd.to_datetime(["2026-12-25", "2026-12-28", "2026-12-29", "2026-12-30", "2026-12-31",
                          "2027-01-04", "2027-01-05"]))


def fake_yf(today, missing=()):
    """``today`` gününde Yahoo'nun döneceği veri; ``missing`` = (sembol, gün) kapanışı henüz gelmemiş olanlar."""
    seen = PRICES[PRICES.index <= pd.Timestamp(today)]
    daily = seen.copy()
    for ticker, day in missing:
        daily.loc[pd.Timestamp(day), ticker] = float("nan")

    def download(tickers, **_):
        columns = [tickers] if isinstance(tickers, str) else list(tickers)
        return pd.concat({"Close": daily[columns]}, axis=1)

    def ticker(symbol):
        last = seen.index[-1] + pd.Timedelta(hours=18, minutes=9)
        return SimpleNamespace(fast_info={"lastPrice": float(seen[symbol].iloc[-1])},
                               history_metadata={"regularMarketTime": last.tz_localize("Europe/Istanbul")})
    return SimpleNamespace(download=download, Ticker=ticker)


def clock(today):
    class FakeDatetime(datetime):
        @classmethod
        def now(cls, tz=None):
            return cls(today.year, today.month, today.day, 19, 30)
    return FakeDatetime


class TestLastPriceSince(unittest.TestCase):
    def ticker(self, price=10.0, **meta):
        return SimpleNamespace(Ticker=lambda s: SimpleNamespace(fast_info={"lastPrice": price}, history_metadata=meta))

    def test_price_from_before_the_target_is_not_used(self):
        yf = fake_yf(date(2027, 1, 1))
        self.assertIsNone(last_price_since(yf, "AKBNK.IS", date(2027, 1, 1)))
        self.assertEqual(last_price_since(yf, "AKBNK.IS", date(2026, 12, 31)), 104.0)

    def test_epoch_seconds_are_read_in_istanbul_time(self):
        evening = int(pd.Timestamp("2026-12-31 22:30", tz="UTC").timestamp())      # Istanbul: 1 Ocak 01:30
        self.assertEqual(last_price_since(self.ticker(regularMarketTime=evening), "X", date(2027, 1, 1)), 10.0)

    def test_unknown_date_or_price_waits(self):
        self.assertIsNone(last_price_since(self.ticker(), "X", date(2026, 12, 31)))
        now = pd.Timestamp("2027-01-04 18:09", tz="Europe/Istanbul")
        for price in (None, 0, float("nan")):
            self.assertIsNone(last_price_since(self.ticker(price, regularMarketTime=now), "X", date(2027, 1, 4)))

    def test_network_error_waits(self):
        def broken(_):
            raise OSError("ag yok")
        self.assertIsNone(last_price_since(SimpleNamespace(Ticker=broken), "X", date(2027, 1, 1)))


class TestEarlyClose(unittest.TestCase):
    def test_only_the_listed_week_changes(self):
        day = date(2026, 12, 26)
        self.assertEqual(dates.add_business_days(day, 5), date(2026, 12, 31))
        self.assertEqual(dates.add_business_days(pd.Timestamp("2026-12-26 00:30"), 5), pd.Timestamp("2026-12-31 00:30"))
        self.assertEqual(dates.add_business_days(date(2026, 12, 19), 5), date(2026, 12, 25))
        self.assertEqual(dates.add_business_days(date(2027, 1, 2), 5), date(2027, 1, 8))

    def test_other_horizons_keep_the_plain_rule(self):
        self.assertEqual(dates.add_business_days(date(2026, 12, 30), 2), date(2027, 1, 1))


class TestHolidayWeek(unittest.TestCase):
    WEIGHTS = {"AKBNK.IS": 0.5, "TUPRS.IS": 0.5}

    def setUp(self):
        early = patch.object(dates, "EARLY_CLOSE", {})      # genel kural: erken sonuçlanan hafta yok
        early.start()
        self.addCleanup(early.stop)
        folder = tempfile.TemporaryDirectory(prefix="mpt_tatil_", ignore_cleanup_errors=True)
        self.addCleanup(folder.cleanup)
        self.db = os.path.join(folder.name, "t.db")
        for module in (pt, ppt):
            patcher = patch.object(module, "DB_NAME", self.db)
            patcher.start()
            self.addCleanup(patcher.stop)
        pt.setup_performance_tables()
        ppt.setup_portfolio_performance_table()
        pt.save_forecast("AKBNK.IS", "2026-12-26", 5, 0.01)
        ppt.save_portfolio_forecast(pd.Timestamp("2026-12-26"), 5, 0.01, None, self.WEIGHTS)

    def run_on(self, day, missing=()):
        with patch.object(pt, "yf", fake_yf(day, missing)), patch.object(ppt, "yf", fake_yf(day, missing)), \
                patch.object(pt, "datetime", clock(day)), patch.object(ppt, "datetime", clock(day)):
            pt.backfill_actuals_for_ticker("AKBNK.IS", 5, 90)
            ppt.backfill_portfolio_performance(90)
        conn = sqlite3.connect(self.db)
        try:
            stock = conn.execute("SELECT gerceklesen_getiri FROM tahminler").fetchone()[0]
            return stock, *conn.execute("SELECT portfoy_gerceklesen_getiri, benchmark_getiri FROM portfoy_performans").fetchone()
        finally:
            conn.close()

    def test_listed_week_ends_on_the_early_close(self):
        with patch.object(dates, "EARLY_CLOSE", {date(2027, 1, 1): date(2026, 12, 31)}):
            stock, portfolio, index = self.run_on(date(2027, 1, 1))
        self.assertAlmostEqual(stock, 0.04, places=9)
        self.assertAlmostEqual(portfolio, 0.5 * 0.04 + 0.5 * 0.02, places=9)
        self.assertAlmostEqual(index, 0.004, places=9)

    def test_result_waits_on_the_holiday(self):
        self.assertEqual(self.run_on(date(2027, 1, 1)), (None, None, None))

    def test_result_uses_first_session_after_the_holiday(self):
        self.run_on(date(2027, 1, 1))
        stock, portfolio, index = self.run_on(date(2027, 1, 8))
        self.assertAlmostEqual(stock, 110 / 100 - 1, places=9)
        self.assertAlmostEqual(portfolio, 0.5 * 0.10 + 0.5 * 0.05, places=9)
        self.assertAlmostEqual(index, 0.05, places=9)

    def test_late_daily_close_still_uses_the_last_trade(self):
        day = "2027-01-04"
        late = [(t, day) for t in PRICES.columns]
        stock, portfolio, index = self.run_on(date(2027, 1, 4), late)
        self.assertAlmostEqual(stock, 0.10, places=9)
        self.assertAlmostEqual(portfolio, 0.075, places=9)
        self.assertAlmostEqual(index, 0.05, places=9)

    def test_week_is_not_half_written_when_the_index_is_missing(self):
        day = date(2027, 1, 4)
        broken = fake_yf(day, [("XU030.IS", "2027-01-04")])
        ticker = broken.Ticker
        broken.Ticker = lambda s: SimpleNamespace() if s == "XU030.IS" else ticker(s)
        with patch.object(ppt, "yf", broken), patch.object(ppt, "datetime", clock(day)):
            self.assertEqual(ppt.backfill_portfolio_performance(90), 0)
        self.assertEqual(self.run_on(date(2027, 1, 8))[1:], (self.approx(0.075), self.approx(0.05)))

    @staticmethod
    def approx(value):
        class Approx:
            def __eq__(self, other):
                return abs(other - value) < 1e-9
        return Approx()


if __name__ == "__main__":
    unittest.main(verbosity=2)
