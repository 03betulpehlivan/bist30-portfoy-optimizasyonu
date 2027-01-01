"""Yahoo'nun "son fiyat"ını yalnızca hedef güne (veya sonrasına) aitse kullan.

Günlük veride hedef günün kapanışı bazen geç gelir; o durumda son işlem fiyatı doğru
cevaptır. Ama borsa hedef gün tatilse son fiyat bir önceki işlem gününündür: onu
kullanmak 5 günlük sonucu erken kapatır. Bu yüzden fiyatın tarihi de kontrol edilir.
"""
import pandas as pd


def last_trade_date(ticker_obj):
    """Hissenin son işlem gördüğü gün (borsanın saat dilimiyle); bilinmiyorsa None."""
    meta = getattr(ticker_obj, "history_metadata", None) or {}
    moment = meta.get("regularMarketTime")
    if moment is None:
        return None
    if isinstance(moment, (int, float)):
        moment = pd.Timestamp(moment, unit="s", tz="UTC")
    moment = pd.Timestamp(moment)
    if moment.tzinfo is not None:
        moment = moment.tz_convert("Europe/Istanbul")
    return moment.date()


def last_price_since(yf, ticker, target_date):
    """Son fiyat; yalnızca ``target_date`` gününde veya sonrasında oluştuysa. Aksi halde None (beklenir)."""
    try:
        ticker_obj = yf.Ticker(ticker)
        info = getattr(ticker_obj, "fast_info", None)
        price = info["lastPrice"] if info and "lastPrice" in info else None
        if not price or pd.isna(price) or float(price) <= 0:
            return None
        traded = last_trade_date(ticker_obj)
    except Exception:
        return None
    return float(price) if traded is not None and traded >= target_date else None
