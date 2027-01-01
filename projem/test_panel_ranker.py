"""
Panel sıralama modeli testleri (ağ gerekmez; veriler sentetik).

- özellikler gelecekteki fiyatlardan etkilenmez
- model bilinen bir ilişkiyi öğrenir, puanlar [-0.5, 0.5] aralığındadır
- veri bozuksa / eskiyse / indirilemezse None döner ve haftalık tahmin eski yoldan aynen üretilir
- panel devredeyken beklenti = taban getiri + sıraya göre fark; ham tahmin saklanır
- portföy yalnızca ilk sıradaki hisselerden kurulur
"""
import os
import sys
import unittest
from unittest.mock import patch

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import testing_db  # noqa: F401  (proje importlarindan once: gercek DB'yi korur, agi kapatir)

import weekly_forecast as wf  # noqa: E402
from config import BIST30_TICKERS  # noqa: E402
from forecasting import panel_ranker as pr  # noqa: E402
from forecasting.weekly_pipeline import select_tickers_for_portfolio  # noqa: E402

TICKERS = [f"T{i:02d}.IS" for i in range(24)]


def make_data(days=700, seed=1, reversal=0.0, end=None):
    """Yahoo biçiminde sentetik panel. reversal > 0: düne göre yükselen ertesi gün geride kalır."""
    idx = pd.bdate_range(end=end or pd.Timestamp.today().normalize(), periods=days)
    rng = np.random.default_rng(seed)
    noise = rng.normal(0, 0.02, (days, len(TICKERS)))
    ret = noise.copy()
    for t in range(1, days):
        ret[t] -= reversal * (ret[t - 1] - ret[t - 1].mean())
    close = pd.DataFrame(100 * np.cumprod(1 + ret + 0.0005, axis=0), index=idx, columns=TICKERS)
    volume = pd.DataFrame(rng.integers(1_000, 9_000, close.shape).astype(float), index=idx, columns=TICKERS)
    return {"adj": close, "close": close.copy(), "high": close * 1.01, "low": close * 0.99,
            "volume": volume, "index": close.mean(axis=1)}


class TestPanelData(unittest.TestCase):
    def test_features_do_not_use_future_prices(self):
        data = make_data()
        cut = data["adj"].index[-40]
        changed = {k: v.copy() for k, v in data.items()}
        for v in changed.values():
            v.loc[v.index > cut] = v.loc[v.index > cut] * 3
        first, names = pr.build_dataset(data, first_day="2000-01-01")
        second, _ = pr.build_dataset(changed, first_day="2000-01-01")
        pd.testing.assert_frame_equal(first.loc[first["day"] <= cut, names], second.loc[second["day"] <= cut, names])

    def test_target_is_next_five_days_relative_to_others(self):
        data = make_data(days=300)
        frame, names = pr.build_dataset(data, first_day="2000-01-01")
        day = data["adj"].index[200]
        one = frame[frame["day"] == day].set_index("ticker")
        expected = data["adj"].iloc[205] / data["adj"].iloc[200] - 1
        np.testing.assert_allclose(one["fwd"].to_numpy(), expected[one.index].to_numpy())
        self.assertAlmostEqual(float(one["target"].mean()), 0.0, places=1)
        self.assertEqual(int(frame.loc[frame["day"] > data["adj"].index[-6], "target"].notna().sum()), 0)
        self.assertTrue(frame[names].abs().le(0.5).all().all())

    def test_download_maps_yahoo_columns(self):
        idx = pd.bdate_range("2026-01-05", periods=3)
        cols = pd.MultiIndex.from_product(
            [["Adj Close", "Close", "High", "Low", "Volume"], ["AKBNK.IS", "YOK.IS", pr.INDEX_SYMBOL]])
        raw = pd.DataFrame(1.0, index=idx, columns=cols)
        raw.loc[:, pd.IndexSlice[:, "YOK.IS"]] = np.nan
        with patch("yfinance.download", return_value=raw) as dl:
            data = pr.download_panel(["AKBNK.IS"])
        self.assertIn(pr.INDEX_SYMBOL, dl.call_args.args[0])
        self.assertEqual(list(data["adj"].columns), ["AKBNK.IS"])
        self.assertEqual(len(data["index"]), 3)
        with patch("yfinance.download", return_value=pd.DataFrame()), self.assertRaises(ValueError):
            pr.download_panel(["AKBNK.IS"])


class TestPanelScores(unittest.TestCase):
    def test_learns_known_relation(self):
        data = make_data(reversal=0.5)
        frame, names = pr.build_dataset(data, first_day="2000-01-01")
        days = np.sort(frame["day"].unique())
        train, test = frame[frame["day"] < days[-120]], frame[(frame["day"] > days[-110]) & frame["fwd"].notna()].copy()
        test["score"] = pr.fit_predict(train, test, names, n_jobs=1)
        self.assertTrue(test["score"].between(-0.5, 0.5).all())
        ic = test.groupby("day").apply(lambda x: x["score"].corr(x["fwd"], method="spearman")).mean()
        self.assertGreater(ic, 0.05)

    def test_scores_and_drift(self):
        with patch.object(pr, "MIN_TRAIN_ROWS", 1000):
            out = pr.get_panel_scores(TICKERS, make_data())
        self.assertEqual(set(out["scores"]), set(TICKERS))
        self.assertTrue(0.0 <= out["drift"] <= 0.01)

    def test_returns_none_when_data_is_not_usable(self):
        with patch.object(pr, "MIN_TRAIN_ROWS", 1000), patch("sys.stdout"):
            old = make_data(end=pd.Timestamp.today().normalize() - pd.Timedelta(days=30))
            self.assertIsNone(pr.get_panel_scores(TICKERS, old), "eski veri")
            self.assertIsNone(pr.get_panel_scores([*TICKERS, *BIST30_TICKERS], make_data()), "eksik hisse")
        with patch("sys.stdout"):
            self.assertIsNone(pr.get_panel_scores(TICKERS, make_data()), "az egitim satiri")
            with patch.object(pr, "download_panel", side_effect=RuntimeError("ag yok")):
                self.assertIsNone(pr.get_panel_scores(TICKERS))


class TestCombine(unittest.TestCase):
    OWN = {t: 0.01 * i for i, t in enumerate(TICKERS[:10])}

    def test_mean_is_drift_and_order_follows_scores(self):
        panel = {"scores": {t: -i / 20 for i, t in enumerate(TICKERS[:10])}, "drift": 0.004}
        out = pr.combine_with_panel(self.OWN, panel)
        self.assertAlmostEqual(float(np.mean(list(out.values()))), 0.004)
        self.assertEqual(max(out, key=out.get), TICKERS[0])       # panel agir basar
        self.assertLessEqual(max(out.values()) - min(out.values()), pr.WEEKLY_SPREAD)
        only_own = pr.combine_with_panel(self.OWN, panel, weight=0.0)
        self.assertEqual(max(only_own, key=only_own.get), TICKERS[9])

    def test_missing_score_is_neutral_and_missing_panel_is_none(self):
        panel = {"scores": {t: -i / 20 for i, t in enumerate(TICKERS[:9])}, "drift": 0.004}
        self.assertTrue(np.isfinite(pr.combine_with_panel(self.OWN, panel)[TICKERS[9]]))
        self.assertIsNone(pr.combine_with_panel(self.OWN, None))
        self.assertIsNone(pr.combine_with_panel({"A.IS": 0.1}, panel))

    def test_portfolio_takes_only_the_best(self):
        returns = {t: 0.001 * (i + 1) for i, t in enumerate(TICKERS)}
        risks = {t: 0.05 for t in TICKERS}
        picked = select_tickers_for_portfolio(returns, risks, market_regime={"regime": "bear"},
                                              high_confidence_tickers={TICKERS[0]}, max_tickers=8)
        self.assertEqual(picked, TICKERS[::-1][:8])


class TestWeeklyForecast(unittest.TestCase):
    TICKERS = ["AKBNK.IS", "GARAN.IS", "THYAO.IS", "SISE.IS", "TUPRS.IS", "ASELS.IS"]

    def _run(self, enabled, panel):
        idx = pd.bdate_range(end=pd.Timestamp.today().normalize(), periods=300)
        rng = np.random.default_rng(5)
        prices = pd.DataFrame({t: 100 * np.cumprod(1 + rng.normal(0.0005, 0.015, len(idx))) for t in self.TICKERS}, index=idx)
        views = dict(zip(self.TICKERS, (0.02, -0.01, 0.005, 0.0, -0.004, 0.012)))
        with patch.object(wf, "BIST30", self.TICKERS), \
                patch.object(wf, "_download_bist_prices", return_value=prices), \
                patch.object(wf, "get_arima_forecast", side_effect=lambda s, **k: views[k["ticker"]]), \
                patch.object(wf, "get_garch_risk", return_value=0.04), \
                patch.object(wf, "apply_black_litterman_weekly", side_effect=lambda v, *a, **k: dict(v)), \
                patch.object(wf, "apply_bias_correction", side_effect=lambda t, r: (r - 0.001, -0.001)) as bias, \
                patch.object(wf, "detect_market_regime_from_panel", return_value={"regime": "bull", "confidence": 0.9}), \
                patch.object(wf, "USE_MACRO_FEATURES", False), \
                patch.object(wf, "USE_PANEL_RANKER", enabled), \
                patch.object(wf, "get_panel_scores", return_value=panel), \
                patch("sys.stdout"):
            return wf.forecast_weekly_returns(use_lstm=False), bias

    def test_panel_failure_keeps_the_old_forecast(self):
        old, _ = self._run(False, None)
        fallback, bias = self._run(True, None)
        self.assertEqual(old, fallback)
        self.assertEqual(bias.call_count, len(self.TICKERS))

    def test_panel_forecast(self):
        old, _ = self._run(False, None)
        panel = {"scores": dict(zip(self.TICKERS, (-0.4, -0.2, 0.0, 0.1, 0.3, 0.4))), "drift": 0.004, "as_of": "2026-12-25"}
        new, bias = self._run(True, panel)
        bias.assert_not_called()
        for t in self.TICKERS:
            self.assertEqual(new[t]["model"], old[t]["model"] + "+Panel")
            self.assertEqual(new[t]["raw_return"], old[t]["raw_return"])
            self.assertEqual(new[t]["arima_return"], old[t]["arima_return"])
            self.assertIsNone(new[t]["bias_correction"])
        self.assertEqual(max(self.TICKERS, key=lambda t: new[t]["return"]), "ASELS.IS")
        self.assertAlmostEqual(float(np.mean([new[t]["return"] for t in self.TICKERS])), 0.004, places=6)


if __name__ == "__main__":
    unittest.main()
