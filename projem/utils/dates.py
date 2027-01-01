"""Tarih yardımcı fonksiyonları (yalnızca standart kütüphane: canlı site de bu dosyayı kullanır)."""
from datetime import date, datetime, timedelta

WEEK_DAYS = 5  # haftalık tahminin ufku (iş günü)

# Sonuç günü elle belirlenen haftalar: normal sonuç günü -> kullanılacak kapanış. Yalnızca haftalık tahminler için.
# Listede olmayan haftalarda kural aynıdır: sonuç günü tatilse sonraki ilk işlem gününün kapanışı beklenir.
EARLY_CLOSE = {
    date(2027, 1, 1): date(2026, 12, 31),  # cuma tatil: hafta perşembe kapanışıyla, 4 günlük sonuçlanır
}


def _plus_business_days(start_date, num_days):
    current_date = start_date
    days_added = 0

    while days_added < num_days:
        current_date += timedelta(days=1)
        if current_date.weekday() < 5:
            days_added += 1

    return current_date


def early_close(forecast_date):
    """Bu haftalık tahmin erken sonuçlanıyorsa kullanılacak kapanış günü, yoksa None."""
    target = _plus_business_days(forecast_date, WEEK_DAYS)
    return EARLY_CLOSE.get(target.date() if isinstance(target, datetime) else target)


def add_business_days(start_date, num_days):
    """Başlangıç tarihinden itibaren N iş günü ekle (hafta sonlarını atla; EARLY_CLOSE haftaları hariç)."""
    target = _plus_business_days(start_date, num_days)
    early = early_close(start_date) if num_days == WEEK_DAYS else None
    if early is None:
        return target
    return target - ((target.date() if isinstance(target, datetime) else target) - early)
