"""Panel sıralama modelinin ileri yürüyen (walk-forward) ölçümü.

    python scripts/run_panel_backtest.py                       # 2014'ten bu yıla
    python scripts/run_panel_backtest.py --from 2024 --cache panel.pkl

Her yıl, yalnızca o yıldan ÖNCEKİ veriyle eğitilen modelle tahmin edilir; sonuç BIST30
hisselerinin Cuma kapanışından 5 iş günü sonrasına kadar olan getirisiyle ölçülür.
Karşılaştırma aynı 30 hissenin eşit ağırlıklı ortalamasıyladır: bugünkü BIST30 listesi
geçmişe uygulandığı için endekse göre fark olduğundan iyi görünür (hayatta kalma yanlılığı).
"""
import argparse
import os
from concurrent.futures import ProcessPoolExecutor

import numpy as np
import pandas as pd

try:
    import scripts._bootstrap  # noqa: F401
except ImportError:
    import _bootstrap  # noqa: F401

from config import BIST30_TICKERS
from forecasting import panel_ranker as pr


def load(cache):
    if cache and os.path.isfile(cache):
        return pd.read_pickle(cache)
    data = pr.download_panel(BIST30_TICKERS)
    if cache:
        pd.to_pickle(data, cache)
    return data


def one_year(args):
    path, year, names = args
    frame = pd.read_pickle(path)
    start = pd.Timestamp(f"{year}-01-01")
    train = frame[frame["day"] < start - pd.Timedelta(days=9)]   # son haftanın sonucu yıla taşmasın
    day = pd.DatetimeIndex(frame["day"])
    test = frame[(day.year == year) & (day.dayofweek == 4) & frame["fwd"].notna()].copy()
    test["score"] = pr.fit_predict(train, test, names, n_jobs=1)
    return test.loc[test["ticker"].isin(BIST30_TICKERS), ["day", "ticker", "fwd", "score"]]


def t_stat(s):
    return s.mean() / s.std() * np.sqrt(len(s))


def summarize(df, label):
    g = df.groupby("day")
    ic = g.apply(lambda x: x["score"].corr(x["fwd"], method="spearman"), include_groups=False).dropna()
    top = df[g["score"].rank(ascending=False, method="first") <= pr.PANEL_MAX_TICKERS].groupby("day")["fwd"].mean()
    excess = top - g["fwd"].mean()
    print(f"{label}: {len(ic)} hafta, {len(df)} tahmin")
    print(f"  siralama korelasyonu (IC)      {ic.mean():+.4f}  (t={t_stat(ic):+.1f})")
    print(f"  ilk {pr.PANEL_MAX_TICKERS} hisse - 30 hisse ortalamasi {100*excess.mean():+.2f}% / hafta  "
          f"(t={t_stat(excess):+.1f}, haftalarin %{100*(excess > 0).mean():.0f}'i), islem maliyeti haric")
    print(f"  'her hisse yukselir' demenin yon isabeti %{100*(df['fwd'] > 0).mean():.1f}")
    return ic.mean(), excess.mean()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--from", dest="first", type=int, default=2014)
    parser.add_argument("--to", dest="last", type=int, default=pd.Timestamp.today().year)
    parser.add_argument("--cache", help="Indirilen veriyi bu dosyada sakla / buradan oku")
    parser.add_argument("--workers", type=int, default=max(1, (os.cpu_count() or 2) // 2))
    args = parser.parse_args()

    import tempfile

    frame, names = pr.build_dataset(load(args.cache))
    with tempfile.TemporaryDirectory() as tmp:
        path = os.path.join(tmp, "panel.pkl")
        frame.to_pickle(path)
        years = [y for y in range(args.first, args.last + 1)
                 if ((pd.DatetimeIndex(frame["day"]).year == y) & frame["fwd"].notna()).any()]
        with ProcessPoolExecutor(args.workers) as pool:
            result = pd.concat(pool.map(one_year, [(path, y, names) for y in years]))
    for lo, hi in ((args.first, 2023), (2024, args.last)):
        part = result[result["day"].dt.year.between(lo, hi)]
        if len(part):
            summarize(part, f"{lo}-{hi}" + (" (model secilirken bakilmayan donem)" if lo == 2024 else ""))
    return result


if __name__ == "__main__":
    main()
