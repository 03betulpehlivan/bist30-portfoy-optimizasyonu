"""Build a weekly report from the published market-only snapshot."""
import html
import json
import os
import smtplib
import sqlite3
import ssl
import sys
from datetime import date
from email.message import EmailMessage
from email.utils import formatdate, make_msgid
from pathlib import Path

import market_data
from utils.weekly_picks import weekly_picks

DATA = Path("market-data")
OUT = Path("weekly-report")


def pct(x):
    return "—" if x is None else f"%{100*x:.2f}".replace(".", ",")


def previous_report(con, day, public=False):
    # Compare with the preceding published batch, even if its results are pending.
    prior = con.execute("""SELECT max(date(tahmin_tarihi)) FROM tahminler
        WHERE tahmin_horizon=5 AND date(tahmin_tarihi) < ?
        AND tahmini_getiri IS NOT NULL""", (day.isoformat(),)).fetchone()[0]
    headers = ["Hisse", "Tahmin", "Gerçekleşen", "Mutlak hata (puan)", "Yön"]
    if not prior:
        return "Önceki tahmin", ["Daha eski haftalık kayıt yok."], headers, []
    rows = con.execute("""SELECT ticker,tahmini_getiri,gerceklesen_getiri FROM (
        SELECT *,row_number() OVER (PARTITION BY ticker ORDER BY tahmin_tarihi DESC,id DESC) AS rn
        FROM tahminler WHERE date(tahmin_tarihi)=? AND tahmin_horizon=5)
        WHERE rn=1 AND tahmini_getiri IS NOT NULL ORDER BY ticker""", (prior,))
    values = []
    errors = []
    correct = 0
    for ticker, forecast, actual in rows:
        if public and actual is None and forecast <= 0:
            continue                 # Sitedeki rapor: sonucu belli olmayan haftada da yalnizca yukselis beklenenler
        error, direction = None, "Bekliyor"
        if actual is not None:
            error = abs(forecast-actual)*100
            errors.append(error)
            match = (forecast*actual > 0 or forecast == actual == 0)
            correct += int(match)
            direction = "Doğru" if match else "Yanlış"
        values.append((ticker.removesuffix(".IS"), forecast, actual, error, direction))
    n = len(errors)
    score = (f"Yön başarısı {correct}/{n} ({pct(correct/n)})  ·  "
             f"Ortalama mutlak hata {number(sum(errors)/n)} puan" if n else "Sonuçlar bekleniyor")
    notes = [f"{score}  ·  Bekleyen {len(values)-n}"]
    port = con.execute("""SELECT portfoy_tahmini_getiri,portfoy_gerceklesen_getiri,benchmark_getiri
        FROM portfoy_performans WHERE date(tahmin_tarihi)=? AND tahmin_horizon=5
        ORDER BY tahmin_tarihi DESC,id DESC LIMIT 1""", (prior,)).fetchone()
    if port:
        expected, realized, benchmark = port
        notes.append(f"AI portföyü  ·  Tahmin {pct(expected)}  ·  Gerçekleşen {pct(realized)}  ·  BIST30 {pct(benchmark)}")
        if realized is not None and benchmark is not None:
            notes.append(f"Portföy getirisi − BIST30 getirisi = {number(100*(realized-benchmark))} puan")
        else:
            notes.append("Endeks karşılaştırması için sonuç bekleniyor.")
    else:
        notes.append("Bu tarihte portföy kaydı yok.")
    label = date.fromisoformat(prior).strftime("%d.%m.%Y")
    if (day-date.fromisoformat(prior)).days > 10:
        notes.append("İki tahmin tarihi arasında haftalık kayıtlar eksik.")
    return "Önceki tahmin · "+label, notes, headers, values


def number(x):
    return "—" if x is None else f"{x:.2f}".replace(".", ",")


def display(row):
    return [v if isinstance(v,str) else number(v) if len(row)==5 and i==3 else pct(v)
            for i,v in enumerate(row)]


def report(public=False):
    """E-posta raporu 30 hissenin tamamini icerir; ``public`` (sitedeki PDF/Excel) yalnizca yukselis beklenenleri."""
    db = DATA / "tahmin_verisi.db"
    meta = market_data.verify_status(DATA / "durum.json", db)
    if os.getenv("GITHUB_EVENT_NAME") == "workflow_run":
        if not os.getenv("MODEL_RUN") or meta["run_url"] != os.environ["MODEL_RUN"]:
            raise SystemExit("Bu çalışmaya ait yeni veri yok. Gönderim durduruldu.")
        if meta["last_job"] not in ("weekly", "weekly+monthly"):
            raise SystemExit("Haftalık tahmin yayımlanmadı.")
    day = date.fromisoformat(meta["weekly_forecast_date"])
    label = day.strftime("%d.%m.%Y")
    con = sqlite3.connect(db.resolve().as_uri()+"?mode=ro", uri=True)
    con.row_factory = sqlite3.Row
    previous = previous_report(con, day, public)
    portfolio = con.execute("""SELECT * FROM portfoy_performans
        WHERE date(tahmin_tarihi)=? AND tahmin_horizon=5
        ORDER BY tahmin_tarihi DESC LIMIT 1""", (day.isoformat(),)).fetchone()
    rows = con.execute("""SELECT ticker,tahmini_getiri,yukselis_olasiligi,model_tipi FROM (
        SELECT *,row_number() OVER (PARTITION BY ticker ORDER BY tahmin_tarihi DESC,id DESC) AS rn
        FROM tahminler WHERE date(tahmin_tarihi)=? AND tahmin_horizon=5)
        WHERE rn=1 AND tahmini_getiri IS NOT NULL ORDER BY tahmini_getiri DESC""",
        (day.isoformat(),)).fetchall()
    con.close()
    if not portfolio or not rows:
        raise SystemExit("Portföy veya tahminler eksik.")
    weights = json.loads(portfolio["portfoy_agirliklari"])
    scope = f"{len(rows)} hisse"
    if public:
        picks = weekly_picks({r["ticker"]: r["tahmini_getiri"] for r in rows},
                             any("Panel" in (r["model_tipi"] or "") for r in rows),
                             [t for t, w in weights.items() if w > .0005])
        rows = [r for r in rows if r["ticker"] in picks]
        scope = f"Yükseliş beklenen {len(rows)} hisse"
    summary = "   |   ".join(k+" "+pct(portfolio[v]) for k,v in [
        ("Beklenen getiri", "portfoy_tahmini_getiri"), ("Yükseliş olasılığı", "yukselis_olasiligi"),
        ("Volatilite", "portfoy_vol")])
    title = f"BIST30 haftalık tahminleri · {label}"
    headers = ["Hisse", "Tahmini getiri", "Yükseliş olasılığı", "Portföy ağırlığı"]
    values = [(t.removesuffix(".IS"), r, p, weights.get(t, 0)) for t,r,p,_ in rows]
    note = f"{scope} · 5 işlem günü · Model tahminidir, yatırım tavsiyesi değildir."
    current = ("Yeni tahmin · "+label,
               [note, summary, "Haftalık %95 VaR "+pct(portfolio["var_95"])], headers, values)
    sections = [previous, current]
    OUT.mkdir(exist_ok=True)
    body = '<div style="font:14px Arial;color:#1c2325;max-width:680px">'
    body += f'<h2>{title}</h2>'
    plain = [title]
    for heading, notes, columns, data in sections:
        plain.extend(["",heading,*notes])
        body += f'<h3 style="color:#00785c">{heading}</h3>'
        body += "".join(f"<p>{html.escape(line)}</p>" for line in notes)
        if not data:
            continue
        body += '<table width="100%" cellpadding="6" style="font-size:13px">'
        for i,row in enumerate([columns]+[display(r) for r in data]):
            plain.append(" | ".join(row))
            style = "background:#131819;color:white" if not i else "background:#edf9f5" if i%2 else ""
            body += f'<tr style="{style}">' + "".join(f"<td>{html.escape(x)}</td>" for x in row) + "</tr>"
        body += "</table>"
    body += '<p><a href="https://eneskaraca44.github.io/bist30-portfoy-optimizasyonu/">Sitede ayrıntıları gör</a></p></div>'
    (OUT/"body.html").write_text(body,encoding="utf8")
    (OUT/"body.txt").write_text(chr(10).join(plain),encoding="utf8")
    attachments(sections,title)
    print(title, len(rows), "hisse", previous[0], len(previous[3]), "hisse")


def attachments(sections,title):
    import xlsxwriter
    with xlsxwriter.Workbook(str(OUT/"BIST30.xlsx"), {"strings_to_formulas":False,"strings_to_urls":False}) as book:
        head = book.add_format({"bold":True,"bg_color":"#D3F5EA"})
        percent = book.add_format({"num_format":"0.00%"})
        points = book.add_format({"num_format":"0.00"})
        for heading, notes, columns, data in sections:
            sheet = book.add_worksheet(heading)
            end = len(columns)-1
            sheet.set_column(0,end,24)
            sheet.merge_range(0,0,0,end,heading,head)
            for i,line in enumerate(notes,1):
                sheet.merge_range(i,0,i,end,line)
            start = len(notes)+1
            sheet.write_row(start,0,columns,head)
            for i,row in enumerate(data,start+1):
                for j,value in enumerate(row):
                    fmt = points if end==4 and j==3 else percent
                    sheet.write(i,j,value,None if isinstance(value,str) else fmt)
            sheet.freeze_panes(start+1,1)
            if data:
                sheet.autofilter(start,0,start+len(data),end)
    from reportlab.pdfgen.canvas import Canvas
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    font = next(p for p in [Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"),
                            Path("C:/Windows/Fonts/arial.ttf")] if p.exists())
    pdfmetrics.registerFont(TTFont("Report",str(font)))
    pdf = Canvas(str(OUT/"BIST30.pdf"), pagesize=(595,842))
    pdf.setTitle(title)
    for heading, notes, columns, data in sections:
        pdf.setFillColorRGB(.075,.094,.098)
        pdf.setFont("Report",18)
        pdf.drawString(32,796,"BIST30  /  "+heading)
        pdf.setFont("Report",10)
        for i,line in enumerate(notes):
            pdf.drawString(32,769-18*i,line)
        positions = [40,122,216,320,467] if len(columns)==5 else [40,145,280,430]
        for i,row in enumerate([columns]+[display(r) for r in data]):
            y = 681-i*min(20,630/max(1,len(data)))
            pdf.setFillColorRGB(*((.075,.094,.098) if not i else (.93,.976,.96) if i%2 else (1,1,1)))
            pdf.rect(30,y-5,535,19,fill=1,stroke=0)
            pdf.setFillColorRGB(*((1,1,1) if not i else (.075,.094,.098)))
            for x,text in zip(positions,row):
                pdf.drawString(x,y,text)
        pdf.showPage()
    pdf.save()


def send():
    user = os.environ.get("GMAIL_USER","").strip()
    password = "".join(os.environ.get("GMAIL_APP_PASSWORD","").split())
    if not user or len(password)!=16:
        raise SystemExit("Gmail adresi veya 16 karakterli uygulama şifresi eksik.")
    msg = EmailMessage()
    text = (OUT/"body.txt").read_text(encoding="utf8")
    prefix = "" if os.getenv("GITHUB_EVENT_NAME")=="workflow_run" else "[Test] "
    msg["Subject"] = prefix+text.splitlines()[0]
    msg["From"] = msg["To"] = user
    msg["Date"] = formatdate()
    msg["Message-ID"] = make_msgid()
    msg.set_content(text)
    msg.add_alternative((OUT/"body.html").read_text(encoding="utf8"),subtype="html")
    for ext,kind in [("pdf","pdf"),("xlsx","vnd.openxmlformats-officedocument.spreadsheetml.sheet")]:
        file = OUT/("BIST30."+ext)
        msg.add_attachment(file.read_bytes(),maintype="application",subtype=kind,filename=file.name)
    try:
        with smtplib.SMTP_SSL("smtp.gmail.com",465,context=ssl.create_default_context(),timeout=30) as smtp:
            smtp.login(user,password)
            smtp.send_message(msg)
    except (OSError,smtplib.SMTPException) as exc:
        raise SystemExit("Gmail gönderimi başarısız: "+type(exc).__name__) from None
    print("Gmail raporu kabul etti.")


if __name__ == "__main__":
    send() if sys.argv[1:]==["--send"] else report(public=sys.argv[1:]==["--site"])
