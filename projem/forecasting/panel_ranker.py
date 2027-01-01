"""
Hisseleri birbirine göre sıralayan panel modeli (haftalık ufuk, 5 iş günü).

Neden var: bir haftada hisselerin çoğu piyasayla birlikte iner veya çıkar; piyasanın yönü
geçmiş fiyatlardan güvenilir biçimde tahmin edilemiyor. Ölçülebilen küçük ama tutarlı bilgi,
hisselerin BİRBİRİNE GÖRE sırasında: son günlerde çok yükselenler ertesi hafta geride kalma,
son bir yılda güçlü olanlar önde olma eğiliminde.

Model, BIST'ten ~125 hissenin 2010'dan bugüne verisiyle her çalışmada baştan eğitilir:
Ridge + gradyan artırmalı ağaç + extra trees, üçünün sıra ortalaması. Özellikler her gün
hisseler arasında sıralanarak normalize edilir, böylece piyasa seviyesi modele sızmaz.

Ölçüm sonuçları ve yeniden üretmek için: scripts/run_panel_backtest.py
Veri indirilemezse veya kontrollerden geçmezse None döner; çağıran eski yöntemle devam eder.
"""
from __future__ import annotations

import logging
import warnings

import numpy as np
import pandas as pd

logger = logging.getLogger(__name__)

HORIZON = 5                      # iş günü
START_DATE = "2010-01-01"
PANEL_WEIGHT = 0.7               # birleşik sırada panel payı; kalanı ARIMA/BL/LSTM sonucu
WEEKLY_SPREAD = 0.006            # en iyi ile en kötü sıra arasındaki beklenen haftalık fark
PANEL_MAX_TICKERS = 8            # portföye alınacak en fazla hisse
MIN_TRAIN_ROWS = 50_000
MAX_DATA_AGE_DAYS = 10           # uzun bayram tatilleri dahil
INDEX_SYMBOL = "XU100.IS"

# Yalnızca eğitim için kullanılan, uzun süredir işlem gören BIST hisseleri (tahmin üretilmez)
EXTRA_TICKERS = [t + ".IS" for t in (
    "ADEL AGHOL AKCNS AKGRT AKSA AKSEN ALARK ALBRK ALCAR ALGYO ALKIM ANELE ANHYT ANSGR ARCLK ASUZU "
    "AYGAZ BAGFS BANVT BIZIM BRISA BRSAN BRYAT BUCIM CCOLA CEMTS CIMSA DEVA DOAS DOHOL DYOBY ECILC "
    "ECZYT EGEEN EGGUB ENJSA ERBOS GENTS GEREL GLYHO GOLTS GOODY GSDHO HALKB HEKTS HURGZ INDES ISDMR "
    "ISFIN ISGYO IZMDC KAREL KARSN KARTN KLMSN KONYA KORDS KRDMA KRDMB LOGO MAVI MPARK NETAS NTHOL "
    "NUHCM ODAS OTKAR OYAKC PARSN PETUN PNSUT PRKME SARKY SELEC SKBNK SNGYO SOKM TATGD TBORG TKFEN "
    "TKNSA TMSN TRGYO TSKB TTRAK TUKAS TURSG VAKBN VAKKO VESBE VESTL VKGYO YATAS YUNSA ZOREN"
).split()]


# ---------------------------------------------------------------------------
# Veri ve özellikler
# ---------------------------------------------------------------------------

def download_panel(tickers, start=START_DATE, end=None) -> dict[str, pd.DataFrame]:
    """{alan: tarih x hisse tablosu}; alanlar: adj, close, high, low, volume + index (Series)."""
    import yfinance as yf

    symbols = list(dict.fromkeys([*tickers, *EXTRA_TICKERS, INDEX_SYMBOL]))
    raw = yf.download(symbols, start=start, end=end, auto_adjust=False, progress=False, threads=True)
    if raw is None or raw.empty or not isinstance(raw.columns, pd.MultiIndex):
        raise ValueError("panel verisi indirilemedi")
    fields = {"adj": "Adj Close", "close": "Close", "high": "High", "low": "Low", "volume": "Volume"}
    data = {k: raw[v].dropna(axis=1, how="all") for k, v in fields.items()}
    data["index"] = data["adj"].pop(INDEX_SYMBOL)
    return data


def _clean(data: dict) -> dict:
    index = data["index"].dropna()
    index.index = pd.to_datetime(index.index).tz_localize(None).normalize()
    index = index[~index.index.duplicated(keep="last")]
    days = index.index[index.index.dayofweek < 5]
    out = {"index": index.reindex(days)}
    cols = [c for c in data["adj"].columns if c != INDEX_SYMBOL]
    for key in ("adj", "close", "high", "low", "volume"):
        df = data[key].reindex(columns=cols).copy()
        df.index = pd.to_datetime(df.index).tz_localize(None).normalize()
        df = df[~df.index.duplicated(keep="last")].reindex(days)
        out[key] = df if key == "volume" else df.ffill(limit=5)
    return out


def build_features(data: dict) -> dict[str, pd.DataFrame]:
    """Yalnızca o güne kadarki veriden hesaplanan özellikler (ileriye bakış yok)."""
    c, raw, high, low, vol, idx = (data[k] for k in ("adj", "close", "high", "low", "volume", "index"))
    ret, idx_ret = c.pct_change(fill_method=None), idx.pct_change(fill_method=None)
    f = {f"ret{n}": c / c.shift(n) - 1 for n in (1, 5, 10, 21, 63, 126, 252)}
    f["mom12_1"] = c.shift(21) / c.shift(252) - 1
    f["vol20"] = ret.rolling(20).std() * np.sqrt(252)
    f["vol60"] = ret.rolling(60).std() * np.sqrt(252)
    f["vol_ratio"] = f["vol20"] / f["vol60"]
    f["from_high"] = c / c.rolling(252, min_periods=120).max() - 1
    f["from_low"] = c / c.rolling(63).min() - 1
    f["ma20"] = c / c.rolling(20).mean() - 1
    f["ma50"] = c / c.rolling(50).mean() - 1
    f["ma200"] = c / c.rolling(200, min_periods=120).mean() - 1
    diff = c.diff()
    gain, loss = diff.clip(lower=0).ewm(alpha=1 / 14).mean(), (-diff.clip(upper=0)).ewm(alpha=1 / 14).mean()
    f["rsi"] = 100 - 100 / (1 + gain / loss)
    f["volume"] = np.log1p(vol.rolling(5).mean()) - np.log1p(vol.rolling(60).mean())
    f["range"] = ((high - low) / raw).rolling(10).mean()
    f["close_pos"] = ((raw - low) / (high - low).replace(0, np.nan)).rolling(5).mean()
    f["max_day"] = ret.rolling(21).max()
    f["illiquidity"] = np.log((ret.abs() / (vol * raw).replace(0, np.nan)).rolling(21).mean())
    beta = ret.rolling(120).cov(idx_ret).div(idx_ret.rolling(120).var(), axis=0)
    f["beta"] = beta
    f["resid21"] = f["ret21"] - beta.mul(idx / idx.shift(21) - 1, axis=0)
    f["resid5"] = f["ret5"] - beta.mul(idx / idx.shift(5) - 1, axis=0)
    return f


def build_dataset(data: dict, first_day="2011-01-01") -> tuple[pd.DataFrame, list[str]]:
    """Satır = (gün, hisse). Özellikler gün içi sıra [-0.5, 0.5]; 'target' = günün ortalamasına göre z."""
    data = _clean(data)
    features = build_features(data)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        ranked = {k: (v.replace([np.inf, -np.inf], np.nan).rank(axis=1, pct=True) - 0.5).fillna(0.0)
                  for k, v in features.items()}
    fwd = data["adj"].shift(-HORIZON) / data["adj"] - 1
    target = fwd.sub(fwd.mean(axis=1), axis=0).div(fwd.std(axis=1), axis=0).clip(-3, 3)
    alive = data["adj"].notna()
    names = list(ranked)
    frame = pd.DataFrame({k: v.to_numpy().ravel() for k, v in ranked.items()})
    days, cols = data["adj"].index, data["adj"].columns
    frame["day"] = np.repeat(days.to_numpy(), len(cols))
    frame["ticker"] = np.tile(cols.to_numpy(), len(days))
    frame["fwd"], frame["target"] = fwd.to_numpy().ravel(), target.to_numpy().ravel()
    frame = frame[alive.to_numpy().ravel() & (frame["day"] >= pd.Timestamp(first_day))]
    return frame.reset_index(drop=True), names


# ---------------------------------------------------------------------------
# Model
# ---------------------------------------------------------------------------

def fit_predict(train: pd.DataFrame, test: pd.DataFrame, names: list[str], n_jobs: int = -1) -> np.ndarray:
    """Üç modelin gün içi sıra ortalaması, [-0.5, 0.5]. train yalnızca sonucu bilinen günleri içermeli."""
    from sklearn.ensemble import ExtraTreesRegressor, HistGradientBoostingRegressor
    from sklearn.linear_model import Ridge

    train = train[train["target"].notna()]
    half = train[pd.DatetimeIndex(train["day"]).dayofweek.isin([2, 4])]   # örtüşen haftaları seyrelt
    preds = [Ridge(alpha=2000).fit(train[names], train["target"]).predict(test[names])]
    preds.append(np.mean([
        HistGradientBoostingRegressor(
            max_iter=120, learning_rate=0.03, max_leaf_nodes=8, min_samples_leaf=1500,
            l2_regularization=50, max_features=0.5, random_state=seed,
        ).fit(half[names], half["target"]).predict(test[names]) for seed in range(3)
    ], axis=0))
    preds.append(ExtraTreesRegressor(
        150, max_depth=7, min_samples_leaf=500, max_features=0.4, random_state=1, n_jobs=n_jobs,
    ).fit(half[names], half["target"]).predict(test[names]))
    days = test["day"].to_numpy()
    return np.mean([pd.Series(p).groupby(days).rank(pct=True).to_numpy() for p in preds], axis=0) - 0.5


def weekly_market_drift(index: pd.Series) -> float:
    """Endeksin 5 iş günlük ortalama getirisi (uzun dönem). Yön tahmini değil, taban beklentidir."""
    s = index.dropna()
    return float(np.clip((s / s.shift(HORIZON) - 1).mean(), 0.0, 0.01))


def get_panel_scores(tickers, data: dict | None = None) -> dict | None:
    """{'scores': {ticker: -0.5..0.5}, 'drift': haftalık endeks ortalaması, 'as_of': gün} veya None."""
    try:
        data = data if data is not None else download_panel(tickers)
        frame, names = build_dataset(data)
        last = frame["day"].max()
        today = frame[(frame["day"] == last) & frame["ticker"].isin(tickers)]
        age = (pd.Timestamp.today().normalize() - last).days
        rows = int(frame["target"].notna().sum())
        if age > MAX_DATA_AGE_DAYS or rows < MIN_TRAIN_ROWS or len(today) < max(5, 0.8 * len(tickers)):
            print(f"[!] Panel modeli atlandi: son gun {last:%Y-%m-%d}, {rows} egitim satiri, "
                  f"{len(today)}/{len(tickers)} hisse")
            return None
        scores = pd.Series(fit_predict(frame, today, names), index=today["ticker"].to_numpy())
        if not np.isfinite(scores).all():
            return None
        return {"scores": scores.to_dict(), "drift": weekly_market_drift(_clean(data)["index"]),
                "as_of": last.strftime("%Y-%m-%d")}
    except Exception as e:
        logger.warning("Panel modeli calismadi (%s: %s); mevcut yontem kullanilacak", type(e).__name__, e)
        print(f"[!] Panel modeli calismadi ({type(e).__name__}: {e}); mevcut yontemle devam ediliyor")
        return None


def combine_with_panel(ensemble: dict[str, float], panel: dict | None,
                       weight: float = PANEL_WEIGHT, spread: float = WEEKLY_SPREAD) -> dict[str, float] | None:
    """
    Birleşik haftalık beklenti = endeksin taban getirisi + sıraya göre fark.

    Sıra: weight * panel sırası + (1 - weight) * ARIMA/BL/LSTM sonucunun sırası. Panelde puanı
    olmayan hisse panelin ortasında sayılır. Panel yoksa None (çağıran mevcut yöntemi kullanır).
    """
    if not panel or len(ensemble) < 5:
        return None
    own = pd.Series(ensemble, dtype=float)
    scores = pd.Series(panel["scores"], dtype=float).reindex(own.index)
    blend = weight * (scores.rank(pct=True) - 0.5).fillna(0.0) + (1 - weight) * (own.rank(pct=True) - 0.5)
    rank = (blend.rank(method="average") - 0.5) / len(blend) - 0.5
    return (panel["drift"] + spread * rank).to_dict()
