/* Portföy robotu ve halka arz hesabı. Kurallar projem/portfolio/optimizer.py, projem/routes/optimize.py,
   projem/services/charts.py ve projem/ipo_predictor.py ile aynıdır; tek fark tarayıcıda çalışmasıdır.
   Sayfada doğrudan, robot için ayrıca Web Worker olarak kullanılır. */
const Hesap = (() => {
  'use strict';
  const FAIZ = 0.40, DENEME = 20000, YIL = 252;

  /* ---- yardımcılar ---- */
  function zar(tohum) { let a = tohum >>> 0; return () => { a = (a + 0x6D2B79F5) | 0; let t = Math.imul(a ^ (a >>> 15), 1 | a); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296; }; }
  const kirp = (x, a, b) => x < a ? a : x > b ? b : x;
  const carp = (a, b) => { let t = 0; for (let i = 0; i < a.length; i++) t += a[i] * b[i]; return t; };
  function oynaklik(w, C) { const n = w.length; let t = 0; for (let i = 0; i < n; i++) { const s = C[i]; let k = 0; for (let j = 0; j < n; j++) k += s[j] * w[j]; t += w[i] * k; } return Math.sqrt(t); }
  const erf = (x) => { const t = 1 / (1 + .3275911 * Math.abs(x)), y = 1 - ((((1.061405429 * t - 1.453152027) * t + 1.421413741) * t - .284496736) * t + .254829592) * t * Math.exp(-x * x); return x < 0 ? -y : y; };
  const yukselme = (mu, s) => s <= 1e-9 ? .5 : kirp(.5 * (1 + erf(mu / (s * Math.SQRT2))), .05, .95);

  /* ---- fiyat geçmişinden getiri ve risk ---- */
  function matris(gecmis, kodlar) {
    const bas = Math.max(...kodlar.map((k) => gecmis.bas[k])), f = kodlar.map((k) => gecmis.fiyat[k].slice(bas - gecmis.bas[k]));
    return { gun: gecmis.gun.slice(bas), fiyat: f, getiri: f.map((d) => { const g = new Float64Array(d.length - 1); for (let i = 1; i < d.length; i++) g[i - 1] = d[i] / d[i - 1] - 1; return g; }) };
  }
  const ort = (d) => { let t = 0; for (const x of d) t += x; return t / d.length; };
  function kovaryans(getiri) {
    const o = getiri.map(ort), n = getiri.length, m = getiri[0].length, C = Array.from({ length: n }, () => new Float64Array(n));
    for (let i = 0; i < n; i++) for (let j = i; j < n; j++) { let t = 0; const a = getiri[i], b = getiri[j]; for (let k = 0; k < m; k++) t += (a[k] - o[i]) * (b[k] - o[j]); C[i][j] = C[j][i] = t / (m - 1); }
    return C;
  }
  const kovOlcek = (C, k) => C.map((s) => s.map((x) => x * k));
  const donem = (yillik, ay) => Math.max(1 + yillik, 1e-6) ** (ay / 12) - 1;

  /* ---- ağırlık sınırları ve en iyi denge ---- */
  function sinirlar(n) {
    const [ust, alt] = n <= 1 ? [1, 1] : n === 2 ? [.8, .2] : n === 3 ? [.55, .1] : n === 4 ? [.45, .05] : n === 5 ? [.35, .05] : n <= 10 ? [.25, .02] : n <= 20 ? [.2, .01] : [.15, .01];
    return [Math.max(0, Math.min(alt, 1 / n - .01)), Math.max(ust, 1 / n + .01)];
  }
  function izdusum(v, alt, ust) {                     // toplamı 1 olan ve sınırları aşmayan en yakın dağılım
    let a = Math.min(...v) - ust, b = Math.max(...v) - alt;
    for (let i = 0; i < 70; i++) { const o = (a + b) / 2; let t = 0; for (const x of v) t += kirp(x - o, alt, ust); if (t > 1) a = o; else b = o; }
    const o = (a + b) / 2; return v.map((x) => kirp(x - o, alt, ust));
  }
  function enIyiDenge(er, C, rf, alt, ust) {          // Sharpe oranını en yükseğe çıkaran ağırlıklar (scipy SLSQP yerine)
    const n = er.length, puan = (w) => (carp(w, er) - rf) / oynaklik(w, C);
    let w = new Array(n).fill(1 / n), s = puan(w), adim = .05;
    for (let t = 0; t < 6000 && adim > 1e-13; t++) {
      const v = oynaklik(w, C), f = carp(w, er) - rf, g = er.map((e, i) => e / v - f * carp(C[i], w) / v ** 3), o = ort(g), b = Math.sqrt(g.reduce((x, y) => x + (y - o) ** 2, 0)) || 1;
      const y = izdusum(w.map((x, i) => x + adim * (g[i] - o) / b), alt, ust), p = puan(y);
      if (p > s + 1e-15) { w = y; s = p; adim *= 1.6; } else adim *= .5;
    }
    return w;
  }
  const olcu = (w, er, C, rf) => { const g = carp(w, er), r = oynaklik(w, C) || 1e-4; return { w: Array.from(w), getiri: g, risk: r, sharpe: (g - rf) / r }; };

  /* ---- 20.000 rastgele portföy (Monte Carlo) ---- */
  function simulasyon(er, C, ay = 12, strateji = 'max_sharpe', tohum = 7) {
    const n = er.length, r = zar(tohum), rf = (1 + FAIZ) ** (ay / 12) - 1, [alt, ust] = sinirlar(n), nokta = [];
    let enS = null, enR = null, enG = null, enD = null, w = new Float64Array(n);
    for (let k = 0; k < DENEME; k++) {
      let t = 0; for (let i = 0; i < n; i++) t += w[i] = -Math.log((1 - r()) * (1 - r())); for (let i = 0; i < n; i++) w[i] /= t;
      for (let d = 0; d < 30; d++) {
        let s = 0, b = 0; for (let i = 0; i < n; i++) { w[i] = kirp(w[i], alt, ust); s += w[i]; if (w[i] > alt && w[i] < ust) b++; }
        const a = 1 - s; if (Math.abs(a) < 1e-10) break;
        for (let i = 0; i < n; i++) if (b) { if (w[i] > alt && w[i] < ust) w[i] += a / b; } else w[i] = kirp(w[i] + a / n, alt, ust);
      }
      const g = carp(w, er), v = oynaklik(w, C) || 1e-4, s = (g - rf) / v, al = () => ({ w: Array.from(w), getiri: g, risk: v, sharpe: s });
      if (!enS || s > enS.sharpe) enS = al(); if (!enR || v < enR.risk) enR = al();
      if (v < .5) { if (!enG || g > enG.getiri) enG = al(); const p = g * .4 + s * .6; if (!enD || p > enD.p) enD = { ...al(), p }; }
      if (k % 14 === 0) nokta.push([v, g]);
    }
    let sec = strateji === 'max_return' ? enG || enS : strateji === 'balanced' ? enD || enS : enS;
    const a = olcu(enIyiDenge(er, C, rf, alt, ust), er, C, rf); if (a.sharpe > sec.sharpe) sec = a;
    return { sec, enAz: enR, nokta };
  }

  /* ---- robotun üç işi ---- */
  const STRATEJI = { bear: 'max_sharpe', bull: 'max_return', sideways: 'balanced' };
  const rejimCarpani = (r) => r.rejim === 'bear' ? .55 + (1 - r.guven) * .15 : r.rejim === 'sideways' && r.guven < .65 ? .8 : 1;
  const kisalt = (v, ix) => ix.map((i) => v[i]), kisaltM = (C, ix) => ix.map((i) => ix.map((j) => C[i][j]));
  function yapayZeka(gecmis, { kodlar, beklenen, risk, rejim, ay, adet, profil, secim }) {
    const M = matris(gecmis, kodlar), G = M.getiri.map((g) => g.slice(-3 * YIL)), K = kovaryans(G), c = rejimCarpani(rejim), strateji = STRATEJI[rejim.rejim];
    const er = beklenen.map((x) => x * c), sg = risk.map((x) => x * Math.sqrt(ay / 12)), sd = K.map((s, i) => Math.sqrt(s[i]));
    const Cy = K.map((s, i) => s.map((x, j) => x / (sd[i] * sd[j]) * sg[i] * sg[j])), ek = G.map((g) => donem(ort(g) * YIL, ay)), Ck = kovOlcek(K, YIL * ay / 12);
    let yz = simulasyon(er, Cy, ay, strateji), kl, ix = kodlar.map((_, i) => i);
    if (adet < kodlar.length) {
      ix = secim ? secim.map((k) => kodlar.indexOf(k)) : ix.sort((a, b) => Math.abs(yz.sec.w[b] - yz.sec.w[a]) > 1e-4 ? yz.sec.w[b] - yz.sec.w[a] : er[b] - er[a]).slice(0, adet);
      yz = simulasyon(kisalt(er, ix), kisaltM(Cy, ix), ay, strateji); kl = simulasyon(kisalt(ek, ix), kisaltM(Ck, ix), ay);
    } else kl = simulasyon(ek, Ck, ay);
    const yari = (a, b) => ({ w: a.w.map((x, i) => x * .5 + b.w[i] * .5), getiri: (a.getiri + b.getiri) / 2, risk: (a.risk + b.risk) / 2, sharpe: (a.sharpe + b.sharpe) / 2 });
    const secilen = profil === 'low' ? yz.enAz : profil === 'high' ? yz.sec : yari(yz.sec, yz.enAz), kod = kisalt(kodlar, ix);
    return { kod, secilen, denge: yz.sec, enAz: yz.enAz, klasik: kl.sec, nokta: yz.nokta, strateji, olasilik: yukselme(secilen.getiri, secilen.risk), gecmis: geriyeBak(M, kodlar, kod, secilen.w) };
  }
  function klasik(gecmis, kodlar) {                   // services/charts.py calculate_mpt
    const M = matris(gecmis, kodlar), s = simulasyon(M.getiri.map((g) => ort(g) * YIL), kovOlcek(kovaryans(M.getiri.map((g) => g.slice(-3 * YIL))), YIL));
    return { kod: kodlar, denge: s.sec, enAz: s.enAz, nokta: s.nokta, baslangic: M.gun[0] };
  }
  function geriyeBak(M, kodlar, kod, w) {              // bugünkü ağırlıklarla son bir yıl; karşılaştırma: 30 hissenin eşit ortalaması
    const s = kod.map((k, i) => [kodlar.indexOf(k), w[i]]).filter((x) => x[1] > .01), t = s.reduce((a, x) => a + x[1], 0), m = M.getiri[0].length, n = Math.min(YIL - 1, m), gun = [], p = [], b = []; let a = 100, c = 100;
    for (let i = m - n; i < m; i++) { a *= 1 + s.reduce((x, [j, v]) => x + M.getiri[j][i] * v / t, 0); c *= 1 + M.getiri.reduce((x, g) => x + g[i], 0) / kodlar.length; gun.push(M.gun[i + 1]); p.push(a); b.push(c); }
    return { gun, portfoy: p, ortalama: b };
  }

  /* ---- halka arz tavan süresi (ipo_predictor.py) ---- */
  const yuvarCift = (x) => { const a = Math.floor(x), k = x - a; return k > .5 || (k === .5 && a % 2) ? a + 1 : a; };
  function halkaArz(gecmis, { buyukluk, kurumsal, iskonto, sektor }) {
    const benzer = gecmis.map((h) => ({ ...h, benzerlik: Number((100 * (.35 * (1 - Math.min(Math.abs(buyukluk - h.buyukluk) / Math.max(buyukluk, h.buyukluk, 1), 1)) + .35 * (1 - Math.min(Math.abs(kurumsal - h.kurumsal) / 100, 1)) + .2 * (1 - Math.min(Math.abs(iskonto - h.iskonto) / 100, 1)) + (sektor && sektor === h.sektor ? .1 : 0))).toFixed(1)) })).sort((a, b) => b.benzerlik - a.benzerlik).slice(0, 5);
    const gun = benzer.map((b) => b.tavan), tw = benzer.reduce((t, b) => t + b.benzerlik, 0) || 1, o = ort(gun), sapma = Math.max(Math.sqrt(gun.reduce((t, g) => t + (g - o) ** 2, 0) / gun.length), .5);
    let k = buyukluk < 1000 ? 8 : buyukluk < 3000 ? 5 : buyukluk < 5000 ? 3 : 1; k += kurumsal > 80 ? 3 : kurumsal > 60 ? 1 : kurumsal < 40 ? -1 : 0; k += iskonto > 25 ? 2 : iskonto < 15 ? -1 : 0;
    const t = .85 * benzer.reduce((a, b) => a + b.tavan * b.benzerlik, 0) / tw + .15 * kirp(k, 1, 14), guven = benzer[0].benzerlik >= 75 ? 'yüksek' : benzer[0].benzerlik >= 50 ? 'orta' : 'düşük', pay = { yüksek: 0, orta: .5, düşük: 1 }[guven];
    let enAz = Math.max(1, Math.floor(t - sapma - pay)); const enCok = Math.min(15, Math.ceil(t + sapma + pay)); if (enAz > enCok) enAz = Math.max(1, enCok - 1);
    let g = 50; g += buyukluk < 1500 ? 20 : buyukluk > 6000 ? -25 : buyukluk > 4000 ? -12 : 0; g += kurumsal < 25 ? 15 : kurumsal > 65 ? -15 : 0; g += iskonto > 22 ? 12 : iskonto < 14 ? -8 : 0; g = kirp(g, 5, 95);
    return { enAz, enCok, orta: yuvarCift(t), guc: g, gucYazi: g >= 70 ? 'Güçlü' : g >= 45 ? 'Orta' : 'Zayıf', guven, benzer: benzer.slice(0, 3) };
  }
  return { yapayZeka, klasik, halkaArz, yukselme, sinirlar };
})();

if (typeof module !== 'undefined') module.exports = Hesap;
else if (typeof document === 'undefined') {            // Web Worker: fiyat geçmişi bir kez indirilir, hesaplar burada yapılır
  let gecmis = null;
  self.onmessage = async ({ data: { no, is, girdi, adres } }) => {
    try {
      gecmis ||= fetch(adres).then((y) => { if (!y.ok) throw new Error(y.status); return y.json(); });
      const g = await gecmis; self.postMessage({ no, sonuc: is === 'klasik' ? Hesap.klasik(g, girdi) : Hesap.yapayZeka(g, girdi) });
    } catch (h) { gecmis = null; self.postMessage({ no, hata: String(h) }); }
  };
}
