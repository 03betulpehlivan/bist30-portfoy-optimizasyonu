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

DATA = Path("market-data")
OUT = Path("weekly-report")


def pct(x):
    return "—" if x is None else f"%{100*x:.2f}".replace(".", ",")


def report():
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
    portfolio = con.execute("""SELECT * FROM portfoy_performans
        WHERE date(tahmin_tarihi)=? AND tahmin_horizon=5
        ORDER BY tahmin_tarihi DESC LIMIT 1""", (day.isoformat(),)).fetchone()
    rows = con.execute("""SELECT ticker,tahmini_getiri,yukselis_olasiligi FROM (
        SELECT *,row_number() OVER (PARTITION BY ticker ORDER BY tahmin_tarihi DESC,id DESC) AS rn
        FROM tahminler WHERE date(tahmin_tarihi)=? AND tahmin_horizon=5)
        WHERE rn=1 AND tahmini_getiri IS NOT NULL ORDER BY tahmini_getiri DESC""",
        (day.isoformat(),)).fetchall()
    con.close()
    if not portfolio or not rows:
        raise SystemExit("Portföy veya tahminler eksik.")
    weights = json.loads(portfolio["portfoy_agirliklari"])
    summary = "   |   ".join(k+" "+pct(portfolio[v]) for k,v in [
        ("Beklenen getiri", "portfoy_tahmini_getiri"), ("Yükseliş olasılığı", "yukselis_olasiligi"),
        ("Volatilite", "portfoy_vol")])
    title = f"BIST30 haftalık tahminleri · {label}"
    headers = ["Hisse", "Tahmini getiri", "Yükseliş olasılığı", "Portföy ağırlığı"]
    values = [(t.removesuffix(".IS"), r, p, weights.get(t, 0)) for t,r,p in rows]
    table = [[t,pct(r),pct(p),pct(w)] for t,r,p,w in values]
    note = f"{len(rows)} hisse · 5 işlem günü · Model tahminidir, yatırım tavsiyesi değildir."
    OUT.mkdir(exist_ok=True)
    body = '<div style="font:15px Arial;color:#153451;max-width:680px">'
    body += f'<h2>{title}</h2><p>{note}</p><p>{summary}</p><table width="100%" cellpadding="7">'
    for i,row in enumerate([headers]+table):
        style = "background:#143556;color:white" if not i else "background:#eef6fa" if i%2 else ""
        body += f'<tr style="{style}">' + "".join(f"<td>{html.escape(x)}</td>" for x in row) + "</tr>"
    body += '</table><p><a href="https://eneskaraca44.github.io/bist30-portfoy-optimizasyonu/">Arayüz demosunu aç</a></p></div>'
    (OUT/"body.html").write_text(body,encoding="utf8")
    (OUT/"body.txt").write_text("\n".join([title,note,summary]+[" | ".join(r) for r in [headers]+table]),encoding="utf8")
    import xlsxwriter
    with xlsxwriter.Workbook(str(OUT/"BIST30.xlsx"), {"strings_to_formulas":False,"strings_to_urls":False}) as book:
        sheet = book.add_worksheet(label)
        sheet.set_column(0,3,23)
        sheet.merge_range("A1:D1",title)
        sheet.merge_range("A2:D2",summary)
        sheet.merge_range("A3:D3",note)
        sheet.write_row(3,0,headers,book.add_format({"bold":True,"bg_color":"#D9EAF4"}))
        fmt = book.add_format({"num_format":"0.00%"})
        for i,row in enumerate(values,4):
            sheet.write_string(i,0,row[0])
            sheet.write_row(i,1,row[1:],fmt)
        sheet.freeze_panes(4,1)
        sheet.autofilter(3,0,len(values)+3,3)
    from reportlab.pdfgen.canvas import Canvas
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    font = next(p for p in [Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"),
                            Path("C:/Windows/Fonts/arial.ttf")] if p.exists())
    pdfmetrics.registerFont(TTFont("Report",str(font)))
    pdf = Canvas(str(OUT/"BIST30.pdf"), pagesize=(595,842))
    pdf.setTitle(title)
    pdf.setFillColorRGB(.07,.19,.32)
    pdf.setFont("Report",19)
    pdf.drawString(32,796,title)
    pdf.setFont("Report",10)
    pdf.drawString(32,770,note)
    pdf.drawString(32,746,summary)
    for i,row in enumerate([headers]+table):
        y = 710-i*min(21,660/len(rows))
        pdf.setFillColorRGB(*((.07,.19,.32) if not i else (.93,.96,.98) if i%2 else (1,1,1)))
        pdf.rect(30,y-5,535,19,fill=1,stroke=0)
        pdf.setFillColorRGB(*((1,1,1) if not i else (.07,.19,.32)))
        for x,text in zip([40,145,280,430],row):
            pdf.drawString(x,y,text)
    pdf.save()
    print(title, len(rows), "hisse")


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
    send() if sys.argv[1:]==["--send"] else report()
