"""Haftanın herkese gösterilen hisseleri. Canlı site ve siteden indirilen rapor aynı kuralı kullanır.

30 hissenin tamamı yalnızca haftalık e-postadadır. Panel modeli hisseleri birbirine göre sıralar ve
borsanın genel yükseliş eğilimini de eklediği için çoğu hafta 30 hissenin hepsi artıda çıkar; o yüzden
"yükseliş beklenen" listesi, portföyün de seçildiği ilk 8 hisseyle sınırlanır. Yalnızca standart kütüphane.
"""
MAX_PICKS = 8                                    # forecasting.panel_ranker.PANEL_MAX_TICKERS ile aynı


def weekly_picks(forecasts, panel, portfolio=()):
    """``forecasts``: {hisse: beklenen getiri}. Yükseliş beklenenler, en yüksekten düşüğe (+ portföydeki hisseler)."""
    ranked = sorted((t for t, value in forecasts.items() if value is not None), key=lambda t: -forecasts[t])
    picks = [t for t in ranked if forecasts[t] > 0]
    if panel:
        picks = picks[:MAX_PICKS]
    chosen = set(picks) | {t for t in portfolio if t in forecasts}
    return [t for t in ranked if t in chosen]
