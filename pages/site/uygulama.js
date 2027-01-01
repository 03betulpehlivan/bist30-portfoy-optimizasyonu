/* PortföyOptim canlı site. Bütün sayılar veri.json'dan gelir (pages/canli_site.py üretir). */
(() => {
  'use strict';
  const $ = (s, k = document) => k.querySelector(s);
  const $$ = (s, k = document) => [...k.querySelectorAll(s)];
  const kac = (s) => String(s).replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);
  const AY = ['Ocak', 'Şubat', 'Mart', 'Nisan', 'Mayıs', 'Haziran', 'Temmuz', 'Ağustos', 'Eylül', 'Ekim', 'Kasım', 'Aralık'];
  const GUN = ['Pazar', 'Pazartesi', 'Salı', 'Çarşamba', 'Perşembe', 'Cuma', 'Cumartesi'];
  const PO = (window.PO = { sayfalar: {} });
  const durum = { harita: 'tahmin', sirala: 'tahmin', vade: '12', ay: 66 };
  let V = null;

  /* ---- yazı ve sayı ---- */
  const para = (x, n = 0) => x.toLocaleString('tr-TR', { minimumFractionDigits: n, maximumFractionDigits: n });
  const fiyat = (x) => para(x, 2);
  const yuvar = (x, n) => Math.round(x * 100 * 10 ** n) / 10 ** n;
  const yuzde = (x, n = 1) => { if (x == null) return '–'; const v = yuvar(x, n); return `${v > 0 ? '+' : v < 0 ? '−' : ''}%${para(Math.abs(v), n)}`; };
  const yon = (x, n = 1) => { const v = x == null ? 0 : yuvar(x, n); return v > 0 ? 'art' : v < 0 ? 'az' : 'sabit'; };
  const ok = (x, n = 1) => ({ art: '▲', az: '▼', sabit: '•' })[yon(x, n)];
  const renkli = (x, n = 1) => `<span class="sayi ${yon(x, n)}">${yuzde(x, n)}</span>`;
  const duz = (x, n = 1) => `<span class="sayi">${yuzde(x, n)}</span>`;      // beklenen değişim beyaz, gerçekleşen renkli
  const tarih = (s) => { const [y, a, g] = s.split('-').map(Number); return new Date(y, a - 1, g); };
  const gunAy = (s) => { const t = tarih(s); return `${t.getDate()} ${AY[t.getMonth()]}`; };
  const gunAyAd = (s) => `${gunAy(s)} ${GUN[tarih(s).getDay()]}`;
  const gunAyYil = (s) => `${gunAy(s)} ${s.slice(0, 4)}`;
  const kisa = (s) => { const t = tarih(s); return `${t.getDate()} ${AY[t.getMonth()].slice(0, 3)}`; };
  // Sayıların Türkçe ekleri: 8'i, 22'si, 30'u ve 8'inde, 22'sinde, 30'unda
  function ek(n, de) {
    const b = { 1: 'i', 2: 'si', 3: 'ü', 4: 'ü', 5: 'i', 6: 'sı', 7: 'si', 8: 'i', 9: 'u' }, o = { 1: 'u', 2: 'si', 3: 'u', 4: 'ı', 5: 'si', 6: 'ı', 7: 'i', 8: 'i', 9: 'ı' };
    const e = n === 0 ? 'ı' : n % 10 ? b[n % 10] : n % 100 ? o[(n % 100) / 10] : n % 1000 ? 'ü' : 'i';
    return `${para(n)}'${e}${de ? (/[ıu]$/.test(e) ? 'nda' : 'nde') : ''}`;
  }

  /* ---- ipucu balonu ---- */
  const ipucu = $('#ipucu');
  function ipucuGoster(x, y, html) {
    ipucu.innerHTML = html; ipucu.hidden = false;
    const k = (ipucu.closest('dialog') || $('#detay')).open ? $('#detay') : document.body;
    if (ipucu.parentNode !== k) k.append(ipucu);
    const r = ipucu.getBoundingClientRect();
    ipucu.style.left = `${Math.max(8, Math.min(innerWidth - r.width - 8, x - r.width / 2))}px`;
    ipucu.style.top = `${y - r.height - 14 < 8 ? y + 18 : y - r.height - 14}px`;
  }
  const ipucuGizle = () => { ipucu.hidden = true; };

  /* ---- grafik yardımcıları ---- */
  const yol = (n) => n.map((p, i) => `${i ? 'L' : 'M'}${p[0].toFixed(1)} ${p[1].toFixed(1)}`).join('');
  function basamak(lo, hi, adet = 5) {
    const h = (hi - lo) / adet || 1, u = 10 ** Math.floor(Math.log10(h)), a = [1, 2, 2.5, 5, 10].map((k) => k * u).find((k) => k >= h);
    const d = []; for (let v = Math.ceil(lo / a) * a; v <= hi + a * 1e-6; v += a) d.push(v); return d;
  }
  /* Çizgi grafik. seriler: [{ad, renk, d:[], kalin, kesik}], x: etiketler */
  function cizgi(kutu, { x, seriler, yuk = 280, bicim, xBicim, isaretler = [], alan = false, sifir = null, ucYazi = true, balon }) {
    const W = Math.max(280, kutu.clientWidth), dar = W < 480, sag = ucYazi ? (dar ? 76 : 92) : 12, sol = dar ? 38 : 52, ust = 18, alt = 30;
    const hep = seriler.flatMap((s) => s.d).concat(sifir ?? []); let lo = Math.min(...hep), hi = Math.max(...hep); const pay = (hi - lo) * .08 || 1; lo -= pay; hi += pay;
    const X = (i) => sol + (i / Math.max(1, x.length - 1)) * (W - sol - sag), Y = (v) => ust + (1 - (v - lo) / (hi - lo)) * (yuk - ust - alt);
    let g = `<defs><linearGradient id="dolgu-${kutu.id}" x1="0" y1="0" x2="0" y2="1"><stop stop-color="${seriler[0].renk}" stop-opacity=".16"/><stop offset="1" stop-color="${seriler[0].renk}" stop-opacity="0"/></linearGradient></defs>`;
    for (const v of basamak(lo, hi)) g += `<line x1="${sol}" x2="${W - sag}" y1="${Y(v)}" y2="${Y(v)}" stroke="var(--izgara${v === sifir ? '-2' : ''})"/><text x="${sol - 10}" y="${Y(v) + 4}" text-anchor="end">${bicim(v)}</text>`;
    const adim = Math.max(1, Math.ceil(x.length / Math.floor((W - sol - sag) / (dar ? 66 : 84))));
    for (let i = 0; i < x.length; i += adim) g += `<text x="${X(i)}" y="${yuk - 6}" text-anchor="${i ? 'middle' : 'start'}">${xBicim(x[i])}</text>`;
    if (alan) g += `<path d="${yol(seriler[0].d.map((v, i) => [X(i), Y(v)]))}L${X(x.length - 1)} ${yuk - alt}L${X(0)} ${yuk - alt}Z" fill="url(#dolgu-${kutu.id})"/>`;
    for (const m of isaretler) g += `<line x1="${X(m.i)}" x2="${X(m.i)}" y1="${ust}" y2="${yuk - alt}" stroke="var(--izgara-2)" stroke-dasharray="3 4"/><text x="${X(m.i) - 7}" y="${ust + 6}" text-anchor="end">${m.yazi}</text>`;
    const uc = seriler.map((s) => ({ s, y: Y(s.d.at(-1)) })).sort((a, b) => a.y - b.y); for (let i = 1; i < uc.length; i++) uc[i].yy = Math.max(uc[i].y, (uc[i - 1].yy ?? uc[i - 1].y) + 34);
    for (const s of [...seriler].reverse()) g += `<path d="${yol(s.d.map((v, i) => [X(i), Y(v)]))}" fill="none" stroke="${s.renk}" stroke-width="2" stroke-linejoin="round" stroke-linecap="round"/>`;
    for (const { s, y, yy } of uc) { g += `<circle cx="${X(x.length - 1)}" cy="${y}" r="4.5" fill="${s.renk}" stroke="var(--kart)" stroke-width="2"/>`; if (ucYazi) g += `<text class="vurgu" x="${X(x.length - 1) + 12}" y="${(yy ?? y) - 1}">${s.ad}</text><text x="${X(x.length - 1) + 12}" y="${(yy ?? y) + 14}">${s.son}</text>`; }
    kutu.innerHTML = `<svg viewBox="0 0 ${W} ${yuk}" height="${yuk}" role="img" aria-label="${kac(kutu.dataset.ad || '')}">${g}<g class="iz" visibility="hidden"><line y1="${ust}" y2="${yuk - alt}" stroke="var(--izgara-2)"/>${seriler.map((s) => `<circle r="4.5" fill="${s.renk}" stroke="var(--kart)" stroke-width="2"/>`).join('')}</g></svg>`;
    const svg = $('svg', kutu), iz = $('.iz', svg);
    const gez = (e) => {
      const r = svg.getBoundingClientRect(), i = Math.max(0, Math.min(x.length - 1, Math.round(((e.clientX - r.left) / r.width * W - sol) / (W - sol - sag) * (x.length - 1))));
      iz.setAttribute('visibility', 'visible'); $('line', iz).setAttribute('x1', X(i)); $('line', iz).setAttribute('x2', X(i));
      $$('circle', iz).forEach((c, k) => { c.setAttribute('cx', X(i)); c.setAttribute('cy', Y(seriler[k].d[i])); });
      ipucuGoster(r.left + X(i) / W * r.width, r.top + Math.min(...seriler.map((s) => Y(s.d[i]))) / yuk * r.height, balon(i));
    };
    svg.addEventListener('pointermove', gez); svg.addEventListener('pointerdown', gez);
    svg.addEventListener('pointerleave', () => { iz.setAttribute('visibility', 'hidden'); ipucuGizle(); });
  }
  const minik = (d, renk) => { const lo = Math.min(...d), hi = Math.max(...d), n = d.map((v, i) => [i / (d.length - 1) * 200, 42 - (v - lo) / (hi - lo || 1) * 38]); return `<svg viewBox="0 0 200 46" preserveAspectRatio="none" aria-hidden="true"><path d="${yol(n)}" fill="none" stroke="${renk}" stroke-width="1.5" vector-effect="non-scaling-stroke" stroke-linejoin="round"/></svg>`; };

  /* ---- üst bölüm ---- */
  function istanbul() { return new Date(new Date().toLocaleString('en-US', { timeZone: 'Europe/Istanbul' })); }
  function piyasa() {
    const s = istanbul(), dk = s.getHours() * 60 + s.getMinutes(), g = V.fiyat_zamani.slice(0, 10), bugun = `${s.getFullYear()}-${String(s.getMonth() + 1).padStart(2, '0')}-${String(s.getDate()).padStart(2, '0')}`;
    const acik = g === bugun && s.getDay() % 6 !== 0 && dk >= 600 && dk < 1090;
    $('#durum').classList.toggle('acik', acik);
    $('#durum span').textContent = acik ? `Borsa açık. Fiyatlar saat ${V.fiyat_zamani.slice(11, 16)} itibarıyla, yaklaşık yarım saatte bir yenilenir.` : `Son fiyatlar: ${gunAyAd(g)}${V.fiyat_zamani.slice(11, 16) >= '18:00' ? ' kapanışı' : `, saat ${V.fiyat_zamani.slice(11, 16)}`}`;
  }
  function serit() {
    const o = (ad, f, d, n = 2) => `<span><b>${ad}</b>${para(f, n)}<i class="${yon(d)}" style="font-style:normal">${ok(d)} ${yuzde(d)}</i></span>`;
    const h = o('BIST 30', V.endeks.fiyat, V.endeks.gunluk, 0) + (V.dolar ? o('Dolar', V.dolar.fiyat, V.dolar.gunluk) : '') + V.hisseler.map((x) => o(x.k, x.fiyat, x.gunluk)).join('');
    $('#serit').innerHTML = h + `<div aria-hidden="true" style="display:flex">${h}</div>`;
  }
  const secilen = () => V.hisseler.filter((x) => x.tahmin != null);       // yükseliş beklenenler; diğerlerinin tahmini sitede yok
  function kahraman() {
    const h = V.hafta, art = secilen().length, n = h.incelenen;
    $('#baslik').innerHTML = art ? `Yapay zekâ bu hafta <em>${art}\u00a0hissede yükseliş</em> bekliyor` : 'Yapay zekâ bu hafta <em>yükseliş beklemiyor</em>';
    const ilk = secilen().sort((x, y) => y.tahmin - x.tahmin).map((x) => x.k);
    if (h.panel && ilk.length > 2) $('#baslik').innerHTML = `Yapay zekânın bu haftaki favorileri <em>${ilk[0]}, ${ilk[1]} ve ${ilk[2]}</em>`;
    $('#giris').textContent = `${h.panel ? `${n} hisseyi birbiriyle karşılaştırdı, ortalamadan iyi gitmesini beklediği ${V.hisseler.filter((x) => x.agirlik > .0005).length} tanesiyle portföy kurdu. ` : `${n} hisseyi inceledi. `}Tahminler ${gunAy(h.baslangic)} kapanışından sonra yapıldı. ${h.bitti ? 'Hafta tamamlandı; yeni tahminler cuma gecesi gelir.' : `Sonuç ${gunAyAd(h.hedef)} akşamı belli olacak.`}`;
    const ust = Math.max(Math.abs(h.portfoy_simdi), Math.abs(h.endeks_simdi), Math.abs(h.portfoy_tahmin), .01) * 1.08, eksi = Math.min(h.portfoy_simdi, h.endeks_simdi, h.portfoy_tahmin) < 0, yer = (v) => eksi ? 50 + v / ust * 50 : v / ust * 100;
    const kulvar = (ad, v, renk, isaret) => `<div class="kulvar"><span>${ad}</span><div class="ray">${eksi ? '<span class="sifir" style="left:50%"></span>' : ''}<i style="left:${Math.min(yer(0), yer(v))}%;width:${Math.abs(yer(v) - yer(0))}%;background:${renk}"></i>${isaret != null ? `<u style="left:${yer(isaret)}%"></u>` : ''}</div><span class="sonuc sayi">${yuzde(v)}</span></div>`;
    $('#yaris').innerHTML = `<div class="yaris-ust"><strong>${h.bitti ? 'Hafta böyle bitti' : h.gecen_gun ? 'Hafta şu ana kadar' : 'Hafta başlamak üzere'}</strong><span style="display:flex;align-items:center;gap:10px">${h.gecen_gun}/${h.toplam_gun} gün<span class="gunler">${Array.from({ length: h.toplam_gun }, (_, i) => `<i class="${i < h.gecen_gun ? 'dolu' : ''}"></i>`).join('')}</span></span></div>
      ${kulvar('Önerilen portföy', h.portfoy_simdi, 'var(--veri)', h.portfoy_tahmin)}${kulvar('BIST 30 endeksi', h.endeks_simdi, 'var(--veri-2)')}
      <p class="dipnot">Dikey çizgi, sistemin portföy için hafta başında beklediği getiri: ${yuzde(h.portfoy_tahmin)}.</p>`;
  }
  function harita() {
    const a = durum.harita, panel = V.hafta.panel, T = secilen();
    const l = [...T].sort((x, y) => (y[a] ?? -9) - (x[a] ?? -9)), kutu = $('#harita'), tavan = Math.max(...l.map((x) => Math.abs(x[a] ?? 0)), 1e-4);
    kutu.innerHTML = l.map((x) => `<button type="button" class="kare" data-k="${x.k}" aria-label="${kac(x.ad)}: ${yuzde(x[a])}. Ayrıntıyı aç"><b>${x.k}</b><small>${kac(x.ad)}</small><i class="${yon(x[a])}" style="--p:${(Math.abs(x[a] ?? 0) / tavan * 100).toFixed(1)}%"></i>${(a === 'tahmin' ? duz : renkli)(x[a])}</button>`).join('') || '<p class="bos">Bu hafta yükseliş beklenen hisse yok.</p>';
    const d = T.filter((x) => x.simdi > 0).length, gecen = T.filter((x) => x.simdi > V.hafta.endeks_simdi).length;
    $('#harita-not').textContent = { tahmin: panel ? 'Sayı, 5 iş günü için beklenen değişim. Bu hisselerin ortalamadan iyi gitmesi bekleniyor.' : 'Sistemin 5 iş günü için beklediği değişim. Çubuk uzadıkça beklenti güçlenir.', gunluk: `${gunAyAd(V.fiyat_zamani.slice(0, 10))} günü bir önceki kapanışa göre değişim.`, simdi: V.hafta.gecen_gun ? `${gunAy(V.hafta.baslangic)} kapanışından beri değişim. ${!T.length ? '' : panel ? `Bu ${T.length} hissenin ${ek(gecen)} endeksi ${V.hafta.bitti ? 'geçti' : 'geçiyor'}.` : `Bu ${T.length} hissenin ${ek(d)} ${V.hafta.bitti ? 'yükseldi' : 'yükselişte'}.`}` : 'Takip, ilk işlem günüyle başlar.' }[a];
    basili('#harita-sec', 'd', a);
  }
  const basili = (kutu, ad, deger) => $$(`${kutu} button`).forEach((b) => b.setAttribute('aria-pressed', b.dataset[ad] === String(deger)));

  const kunye = (kutu, l) => { $(kutu).innerHTML = l.map(([a, v]) => `<div><dt>${a}</dt><dd>${v}</dd></div>`).join(''); };

  /* ---- portföy ve hesap ---- */
  function portfoy() {
    const p = V.hisseler.filter((x) => x.agirlik > .0005).sort((a, b) => b.agirlik - a.agirlik), h = V.hafta;
    $('#portfoy-baslik').textContent = `Haftalık Bülten: ${p.length} hisselik portföy`;
    kunye('#kunye-bulten', [['Başlangıç', gunAy(h.baslangic)], ['Portföyden beklenen', duz(h.portfoy_tahmin)], [h.bitti ? 'Portföyün sonucu' : 'Portföy şu ana kadar', renkli(h.portfoy_simdi)], [h.bitti ? 'BIST 30 sonucu' : 'BIST 30 şu ana kadar', renkli(h.endeks_simdi)]]);
    $('#portfoy-liste').innerHTML = `<table class="tablo"><thead><tr><th>Hisse</th><th>Pay</th><th class="gizle">Beklenen</th><th>Şu ana kadar</th></tr></thead><tbody>${p.map((x) => `<tr><td><button type="button" class="kim" data-k="${x.k}"><b>${x.k}</b><small>${kac(x.ad)}</small></button></td><td><span class="pay-hucre guclu"><i style="--p:${(x.agirlik / p[0].agirlik * 100).toFixed(1)}%"></i><span>%${para(x.agirlik * 100, 1)}</span></span></td><td class="gizle">${duz(x.tahmin)}</td><td>${renkli(x.simdi)}</td></tr>`).join('')}</tbody></table>
      <p class="dipnot">Sistem bu portföyün haftayı artıda bitirme olasılığını %${para(V.hafta.portfoy_olasilik * 100)} görüyor. Hesabına göre 20 haftanın 19'unda kayıp %${para(V.hafta.var95 * 100, 1)} sınırını aşmaz.</p>`;
    const r = V.rapor || {}, l = [['pdf', 'PDF indir', 'PDF raporunu'], ['xlsx', 'Excel indir', 'Excel tablosunu']].filter(([u]) => r[u]);
    $('#rapor').hidden = !l.length;
    $('#rapor').innerHTML = l.map(([u, ad, ne]) => `<a class="dugme" href="${kac(r[u])}" download aria-label="Haftanın ${ne} indir">${ad}</a>`).join('');
  }
  function hesap() {
    const g = $('#tutar'), t = Math.min(1e9, Number(g.value.replace(/\D/g, '')) || 0), h = V.hafta;
    const satir = (ad, v) => `<div class="sonuc-satir"><span>${ad}</span><span><b class="sayi">${para(t * (1 + v))} TL</b><small class="${yon(v)} sayi">${v >= 0 ? '+' : '−'}${para(Math.abs(t * v))} TL</small></span></div>`;
    if (!h.gecen_gun) { $('#hesap-sonuc').innerHTML = `${satir('Beklenti tutarsa', h.portfoy_tahmin)}<p class="dipnot">Takip, ilk işlem gününün fiyatlarıyla başlar; o günden sonra burada paranın güncel değeri görünür.</p>`; return; }
    $('#hesap-sonuc').innerHTML = `${satir('Önerilen portföyde', h.portfoy_simdi)}${satir('BIST 30 endeksinde', h.endeks_simdi)}<p class="dipnot">Para ${gunAy(h.baslangic)} kapanışında yatırılsaydı ${gunAy(h.son_fiyat_gunu)} itibarıyla değeri. Alım satım masrafı ve vergi yok sayıldı.</p>`;
  }

  /* ---- hisseler ---- */
  function hisseler() {
    const a = durum.sirala, g = secilen().sort((x, y) => a === 'k' ? x.k.localeCompare(y.k) : (y[a] ?? -9) - (x[a] ?? -9));
    const s = (k) => a === k ? ' aria-sort="descending"' : '', h = V.hafta;
    kunye('#kunye-tahmin', [['Başlangıç', gunAy(h.baslangic)], ['Sonuç günü', gunAy(h.hedef)], ['İncelenen', `${h.incelenen} hisse`], ['Yükseliş beklenen', `${g.length} hisse`]]);
    $('#hisse-izgara').innerHTML = g.length ? `<table class="tablo"><thead><tr><th${a === 'k' ? ' aria-sort="ascending"' : ''}>Hisse</th><th class="gizle">Son iki ay</th><th${s('gunluk')}>Fiyat, son gün</th><th class="gizle">Yükselme olasılığı</th><th class="gizle dar">Portföydeki payı</th><th${s('tahmin')}>Beklenen</th><th${s('simdi')}>${h.bitti ? 'Sonuç' : 'Şu ana kadar'}</th></tr></thead><tbody>${g.map((x) => { const d = V.fiyatlar[x.k].kapanis.slice(-44); return `<tr><td><button type="button" class="kim" data-k="${x.k}"><b>${x.k}</b><small>${kac(x.ad)}</small></button></td><td class="gizle egri">${minik(d, d.at(-1) >= d[0] ? 'var(--art)' : 'var(--az)')}</td><td>${fiyat(x.fiyat)}<small class="${yon(x.gunluk)}">${yuzde(x.gunluk)}</small></td><td class="gizle">${x.olasilik == null ? '–' : `%${para(x.olasilik * 100)}`}</td><td class="gizle dar">${x.agirlik > .0005 ? `%${para(x.agirlik * 100, 1)}` : '–'}</td><td class="guclu">${duz(x.tahmin)}</td><td class="guclu">${renkli(x.simdi)}</td></tr>`; }).join('')}</tbody></table>` : '<p class="bos">Bu hafta yükseliş beklenen hisse yok.</p>';
    basili('#sirala', 's', a);
  }
  function detay(k) {
    const x = V.hisseler.find((h) => h.k === k), f = V.fiyatlar[k], h = V.hafta; if (!x) return;
    const d = x.gecmis.filter((g) => g[1] * g[2] > 0).length, n = x.gecmis.length, kim = x.arima * x.lstm > 0 ? `İki yöntem de ${x.arima > 0 ? 'yükseliş' : 'düşüş'} bekliyor` : 'İki yöntem aynı fikirde değil';
    $('#detay-ic').innerHTML = `<div class="detay-ust"><div><h2 id="detay-ad">${kac(x.ad)}</h2><p>${x.k} · ${kac(x.sektor)}</p></div><button type="button" class="kapat" aria-label="Kapat">×</button></div>
      <div class="detay-fiyat"><b class="sayi">${fiyat(x.fiyat)} TL</b>${renkli(x.gunluk)}<span class="et" style="color:var(--yazi-2)">son gün</span></div>
      <div class="detay-orta"><div class="secici" id="detay-sec" role="group" aria-label="Süre"><button type="button" data-a="22">1 ay</button><button type="button" data-a="66">3 ay</button><button type="button" data-a="126">6 ay</button></div></div>
      <div class="grafik" id="detay-grafik" data-ad="${kac(x.ad)} fiyat grafiği"></div>
      ${x.tahmin == null ? `<p class="detay-metin">Bu hisse, bu haftanın yükseliş beklenen hisseleri arasında değil. ${h.gecen_gun ? `${h.bitti ? 'Haftayı' : 'Hafta başından beri değişimi'} ${renkli(x.simdi)}${h.bitti ? ' ile bitirdi' : ''}.` : ''}</p>` : `<div class="olgular"><div><span>Bu hafta beklenen</span><b>${yuzde(x.tahmin)}</b></div><div><span>Yükselme olasılığı</span><b>${x.olasilik == null ? '–' : `%${para(x.olasilik * 100)}`}</b></div><div><span>${h.bitti ? 'Hafta sonucu' : 'Şu ana kadar'}</span><b class="${yon(x.simdi)}">${yuzde(x.simdi)}</b></div><div><span>Portföydeki payı</span><b>${x.agirlik > .0005 ? `%${para(x.agirlik * 100, 1)}` : 'Yok'}</b></div></div>`}
      ${x.arima != null && x.lstm != null ? `<h3>Tahmin nasıl oluştu?</h3><p class="detay-metin">${kim}. İstatistik yöntemi ${yuzde(x.arima)}, derin öğrenme ${yuzde(x.lstm)} dedi. ${h.panel ? `Sistem bunları, hisseleri birbirine göre sıralayan modelle birleştirdi ve ${x.k} hissesini 30 içinde ${V.hisseler.filter((y) => y.tahmin > x.tahmin).length + 1}. sıraya koydu. Beklenen değişim bu sıradan gelir.` : `Sistem bu ikisini birleştirip geçmiş hatalarına göre düzeltti ve ${yuzde(x.tahmin)} sonucuna vardı.`}</p>` : ''}
      ${n ? `<h3>Bu hissede ${n} tahminin ${ek(d)} doğru yönü bildi</h3><div class="noktalar">${x.gecmis.map((g) => `<i tabindex="0" style="background:${g[1] * g[2] > 0 ? 'var(--art)' : 'var(--az)'}" data-ip="<b>${gunAyYil(g[0])}</b><br>Beklenen ${yuzde(g[1])}, gerçekleşen ${yuzde(g[2])}">${g[1] * g[2] > 0 ? '✓' : '×'}</i>`).join('')}</div><p class="detay-metin">Eskiden yeniye. Bir kareye dokun, o haftanın sonucunu gör.</p>` : ''}
      ${Object.keys(x.vade).length ? `<h3>Uzun vadede beklenen</h3><div class="olgular" style="margin-top:12px">${['1', '3', '6', '12'].filter((v) => x.vade[v]).map((v) => `<div><span>${v} ay</span><b class="${yon(x.vade[v][0])}">${yuzde(x.vade[v][0])}</b></div>`).join('')}</div><p class="dipnot">${V.uzun_vade_guncelleme ? `Bu dört değer ${gunAyYil(V.uzun_vade_guncelleme)} tarihli hesaptan.` : ''}</p>` : ''}`;
    const p = $('#detay'); p.dataset.k = k; if (!p.open) p.showModal(); p.scrollTop = 0;
    const ciz = () => { const i0 = Math.max(0, f.gun.length - durum.ay), g = f.gun.slice(i0), v = f.kapanis.slice(i0), b = g.indexOf(h.baslangic); cizgi($('#detay-grafik'), { x: g, seriler: [{ ad: x.k, renk: 'var(--veri)', d: v }], yuk: 260, bicim: (s) => para(s, s < 20 ? 1 : 0), xBicim: kisa, alan: true, ucYazi: false, isaretler: b > 0 ? [{ i: b, yazi: 'Tahmin günü' }] : [], balon: (i) => `<b>${gunAyYil(g[i])}</b><br>${fiyat(v[i])} TL` }); basili('#detay-sec', 'a', durum.ay); };
    ciz(); $('#detay-sec').onclick = (e) => { const b = e.target.closest('button'); if (b) { durum.ay = Number(b.dataset.a); ciz(); } };
  }

  /* ---- karne ---- */
  function karne() {
    const W = V.haftalar, P = W.filter((w) => w.portfoy != null), H = W.filter((w) => w.n), gecti = P.filter((w) => w.portfoy > w.endeks).length;
    let a = 100, b = 100; const pa = [100], en = [100]; for (const w of P) { a *= 1 + w.portfoy; b *= 1 + w.endeks; pa.push(a); en.push(b); }
    const n = H.reduce((t, w) => t + w.n, 0), d = H.reduce((t, w) => t + w.dogru, 0), oran = d / n, hep = H.reduce((t, w) => t + w.yukselen, 0) / n;
    const yeni = W.find((w) => w.panel)?.gun || (V.hafta.panel ? V.hafta.tahmin_gunu : null), S = H.filter((w) => w.ilk != null), onde = S.filter((w) => w.ilk > w.ort).length, fark = S.reduce((t, w) => t + w.ilk - w.ort, 0) / S.length;
    $('#karne-giris').textContent = `${gunAyYil(W[0].gun)} tarihinden beri sonuçlanan ${W.length} haftanın tamamı burada. Tahmin yapılmayan haftalar listede yok.${yeni ? ` Hisseleri birbirine göre sıralayan yeni yöntem ${gunAyYil(yeni)} tahminleriyle başladı.` : ''}`;
    $('#karne-sira').innerHTML = `<div class="karne-ust"><div><h3>En beğenilen 8 hisse, ${S.length} haftanın ${ek(onde, true)} ortalamayı geçti</h3><p>30 hissenin ortalamasından haftada ${para(Math.abs(fark) * 100, 2)} puan ${fark >= 0 ? 'fazla' : 'az'} getirdiler. Bir haftada borsanın yönünü bilmek çok zor; asıl soru, sistemin iyi hisseyi zayıftan ayırıp ayıramadığı.</p></div></div>`;
    $('#karne-portfoy').innerHTML = `<div class="karne-ust"><div><h3>Portföy, ${P.length} haftanın ${ek(gecti, true)} endeksi geçti</h3><p>Başta 100 TL koyup yalnızca tahmin yapılan haftalarda yatırımda kalsaydın paran böyle değişirdi.</p></div><div class="anahtar"><span><i style="background:var(--veri)"></i>Önerilen portföy</span><span><i style="background:var(--veri-2)"></i>BIST 30</span></div></div><div class="grafik" id="g-portfoy" data-ad="Önerilen portföy ve BIST 30 karşılaştırması"></div>
      <p class="dipnot">${P.length} hafta, kalıcı bir üstünlükten söz etmek için henüz az. Alım satım masrafı hesaba katılmadı.</p>
      <details class="veri"><summary>Haftaları tablo olarak gör</summary><div><table class="tablo"><thead><tr><th>Tahmin günü</th><th>Portföy</th><th>BIST 30</th><th>Fark (puan)</th></tr></thead><tbody>${[...P].reverse().map((w) => `<tr><td>${gunAyYil(w.gun)}</td><td>${renkli(w.portfoy)}</td><td>${renkli(w.endeks)}</td><td class="${yon(w.portfoy - w.endeks)}">${w.portfoy >= w.endeks ? '+' : '−'}${para(Math.abs(w.portfoy - w.endeks) * 100, 1)}</td></tr>`).join('')}</tbody></table></div></details>`;
    const sonuc = (v) => `${para(v, 1)} TL`;
    cizgi($('#g-portfoy'), { x: ['Başlangıç', ...P.map((w) => w.gun)], seriler: [{ ad: 'Portföy', renk: 'var(--veri)', d: pa, son: sonuc(a) }, { ad: 'BIST 30', renk: 'var(--veri-2)', d: en, son: sonuc(b) }], yuk: 360, sifir: 100, bicim: (v) => para(v), xBicim: (s) => s === 'Başlangıç' ? '' : kisa(s), balon: (i) => `<b>${i ? gunAyYil(P[i - 1].gun) + ' haftası' : 'Başlangıç'}</b><br>Portföy ${sonuc(pa[i])}${i ? ` (${yuzde(P[i - 1].portfoy)})` : ''}<br>BIST 30 ${sonuc(en[i])}${i ? ` (${yuzde(P[i - 1].endeks)})` : ''}` });
    $('#karne-hisse').innerHTML = `<div class="karne-ust"><div><h3>${para(n)} hisse tahmininin ${ek(d)} doğru yönü bildi</h3><p>${oran > .55 ? 'Yazı tura atsan yarısını bilirdin; sistem şimdiye kadar bundan iyi.' : oran < .45 ? 'Yazı tura atsan yarısını bilirdin; sistem şimdiye kadar bunun gerisinde.' : `Her hafta bütün hisselere “yükselir” deseydin %${para(hep * 100)} bilirdin. Sistem, tek bir hissenin yönünü bilmekte henüz üstünlük göstermedi.`}</p></div><div class="anahtar"><span><i class="kutu" style="background:var(--veri)"></i>Doğru bilinen hisse</span><span><i style="background:var(--yazi);height:2px"></i>Yarısı</span></div></div><div class="grafik" id="g-hisse"></div>`;
    sutun($('#g-hisse'), H);
  }
  function sutun(kutu, H) {
    const W = Math.max(280, kutu.clientWidth), yuk = 260, sol = W < 480 ? 44 : 52, alt = 30, ust = 16, g = (W - sol) / H.length, Y = (v) => ust + (1 - v) * (yuk - ust - alt), b = Math.min(28, g - 4); let s = '';
    for (const v of [0, .25, .75, 1]) s += `<line x1="${sol}" x2="${W}" y1="${Y(v)}" y2="${Y(v)}" stroke="var(--izgara)"/><text x="${sol - 10}" y="${Y(v) + 4}" text-anchor="end">%${v * 100}</text>`;
    const adim = Math.ceil(64 / g);
    H.forEach((w, i) => { const o = w.dogru / w.n, x = sol + g * i + (g - b) / 2, y = Y(o), r = Math.min(2, b / 2); s += `<path d="M${x} ${Y(0)}V${y + r}q0 ${-r} ${r} ${-r}h${b - 2 * r}q${r} 0 ${r} ${r}V${Y(0)}Z" fill="var(--veri)" fill-opacity="${o >= .5 ? 1 : .5}"/><rect x="${sol + g * i}" y="${ust}" width="${g}" height="${yuk - ust - alt}" fill="transparent" data-ip="<b>${gunAyYil(w.gun)} haftası</b><br>${w.n} hissenin ${ek(w.dogru)} doğru<br>Ortalama hata ${para(w.hata * 100, 1)} puan"/>`; if (i % adim === 0) s += `<text x="${x + b / 2}" y="${yuk - 6}" text-anchor="middle">${kisa(w.gun)}</text>`; });
    s += `<line x1="${sol}" x2="${W}" y1="${Y(.5)}" y2="${Y(.5)}" stroke="var(--yazi)" stroke-opacity=".75" stroke-width="1.5" stroke-dasharray="5 5" pointer-events="none"/><text x="${sol - 10}" y="${Y(.5) + 4}" text-anchor="end">%50</text>`;
    kutu.innerHTML = `<svg viewBox="0 0 ${W} ${yuk}" height="${yuk}" role="img" aria-label="Her hafta doğru bilinen hisselerin oranı">${s}</svg>`;
  }

  /* ---- uzun vade ---- */
  function uzun() {
    const v = durum.vade, l = V.hisseler.filter((x) => x.vade[v]).sort((a, b) => b.vade[v][0] - a.vade[v][0]), d = l.map((x) => x.vade[v][0]), hi = Math.max(0, ...d), lo = Math.min(0, ...d), T = hi - lo || 1, s0 = -lo / T * 100;
    const yas = V.uzun_vade_guncelleme ? Math.round((tarih(V.uretildi.slice(0, 10)) - tarih(V.uzun_vade_guncelleme)) / 864e5) : 0;
    $('#uzun-giris').textContent = `Aynı yöntemler bu kez aylar sonrası için çalışıyor.${V.uzun_vade_guncelleme ? ` Son hesap ${gunAyYil(V.uzun_vade_guncelleme)} tarihli${yas > 45 ? '; o günden beri fiyatlar değiştiği için dikkatle oku.' : '.'}` : ''}`;
    $('#uzun-liste').style.setProperty('--sifir', `${s0}%`);
    $('#uzun-liste').innerHTML = l.map((x) => { const y = x.vade[v][0], a = Math.min(0, y), g = Math.abs(y) / T * 100; return `<button type="button" class="uzun-satir" data-k="${x.k}"><b>${x.k}</b><span class="ray"><i style="left:${(a - lo) / T * 100}%;width:${g}%;background:${y >= 0 ? 'var(--art)' : 'var(--az)'};border-radius:${y >= 0 ? '0 2px 2px 0' : '2px 0 0 2px'}"></i></span><span class="sayi">${yuzde(y)}</span></button>`; }).join('');
    basili('#uzun-sec', 'v', v);
  }

  /* ---- piyasa radarı ---- */
  function radar() {
    const { risk: r, makro: m, rejim: j } = V.piyasa, k = $('#radar'); let h = '';
    if (r) {
      const s = r.puan >= 70 ? ['Yüksek', 'yuksek'] : r.puan >= 45 ? ['Orta', 'dikkat'] : ['Düşük', ''], n = [];
      if (r.rsi > 65) n.push('son haftalarda çok hızlı yükseldi'); if (r.rsi < 35) n.push('zaten sert düştü'); if (r.uzaklik > 8) n.push(`20 günlük ortalamasının %${para(r.uzaklik)} üzerine çıktı`); if (r.uzaklik < -5) n.push('ortalamasının epey altında'); if (r.oynaklik > 25) n.push('fiyatlar her zamankinden fazla dalgalanıyor');
      h += `<div class="kart radar"><h3>Sert düşüş uyarısı</h3><p class="buyuk-sayi">${s[0]} <small>100 üzerinden ${r.puan}</small></p><div class="olcek"><i class="${s[1]}" style="width:${r.puan}%"></i></div><p>${n.length ? `BIST 100 ${n.join(' ve ')}.` : 'BIST 100 için belirgin bir uyarı yok.'} Bu bir olasılık değil, uyarı puanıdır.</p></div>`;
    }
    const t = { bull: 'yükseliş eğiliminde', bear: 'düşüş eğiliminde', sideways: 'net bir yön göstermiyor' }[j.rejim];
    h += `<div class="kart radar"><h3>Piyasa görünümü</h3><p class="buyuk-sayi">${m.durum}</p><p>${m.borsa_trend != null ? `BIST 100, son 20 günün ortalamasının ${yuzde(Math.abs(m.borsa_trend)).replace('+', '')} ${m.borsa_trend >= 0 ? 'üzerinde' : 'altında'}. ` : ''}Son üç aya bakınca BIST 30 ${t}.</p></div>`;
    const satir = (ad, v) => v == null ? '' : `<div class="satir"><span>${ad}</span><b>${renkli(v)}</b></div>`;
    k.innerHTML = h + `<div class="kart radar"><h3>Son bir ayda</h3><div style="margin-top:6px">${satir('BIST 100', m.borsa_ay)}${satir('Dolar', m.dolar_ay)}${satir('Brent petrol', m.petrol_ay)}</div></div>`;
  }

  /* ---- geçmiş bültenler ---- */
  function arsiv(gun) {
    const H = V.haftalar.filter((w) => w.n), w = H.find((x) => x.gun === gun) || H.at(-1), l = V.hisseler.map((h) => [h, h.gecmis.find((g) => g[0] === w.gun)]).filter((x) => x[1]).sort((a, b) => b[1][1] - a[1][1]);
    $('#arsiv').innerHTML = `<div class="arsiv-bas"><select id="arsiv-sec" aria-label="Hafta seç">${[...H].reverse().map((x) => `<option value="${x.gun}"${x === w ? ' selected' : ''}>${gunAyYil(x.gun)} bülteni</option>`).join('')}</select><span class="sayi" style="white-space:normal;color:var(--yazi-2)">${w.portfoy != null ? `Portföy ${renkli(w.portfoy)} · BIST 30 ${renkli(w.endeks)} · ` : ''}${w.n} tahminin ${ek(w.dogru)} doğru yönde</span></div>
      <div class="arsiv-izgara">${l.map(([h, g]) => `<div class="arsiv-satir"><i class="${g[1] * g[2] > 0 ? 'art' : 'az'}" title="${g[1] * g[2] > 0 ? 'Yön doğru' : 'Yön yanlış'}">${g[1] * g[2] > 0 ? '✓' : '×'}</i><b>${h.k}</b>${duz(g[1])}${renkli(g[2])}</div>`).join('')}</div><p class="dipnot">Soldaki sayı beklenen, sağdaki beş iş günü sonra gerçekleşen değişim. Liste, bugünkü BIST 30 hisselerini gösterir.</p>`;
    $('#arsiv-sec').onchange = (e) => arsiv(e.target.value);
  }

  /* ---- menü: bilgisayarda Araçlar listesi, telefonda bütün menü ---- */
  function menuler() {
    const tepe = $('.tepe'), m = $('#menu-ac'), liste = $('#acilir'), dugme = $('button', liste), fare = matchMedia('(hover: hover)');
    const ac = (k, b, acik) => { k.classList.toggle('acik', acik); b.setAttribute('aria-expanded', acik); };
    const kapat = () => { ac(tepe, m, false); ac(liste, dugme, false); };
    m.addEventListener('click', () => ac(tepe, m, !tepe.classList.contains('acik')));
    dugme.addEventListener('click', (e) => ac(liste, dugme, e.detail && fare.matches ? true : !liste.classList.contains('acik')));   // fare zaten üzerine gelince açar
    for (const [olay, acik] of [['pointerenter', true], ['pointerleave', false]]) liste.addEventListener(olay, (e) => { if (e.pointerType === 'mouse') ac(liste, dugme, acik); });
    liste.addEventListener('focusout', (e) => { if (!liste.contains(e.relatedTarget)) ac(liste, dugme, false); });
    addEventListener('hashchange', kapat); document.addEventListener('click', (e) => { if (!tepe.contains(e.target) || e.target.closest('#menu a')) kapat(); });
    document.addEventListener('keydown', (e) => { if (e.key !== 'Escape') return; const geri = tepe.classList.contains('acik') ? m : liste.classList.contains('acik') ? dugme : null; kapat(); geri?.focus(); });
  }

  /* ---- sayfalar ---- */
  Object.assign(PO.sayfalar, {
    ana: () => { kahraman(); harita(); radar(); }, tahminler: () => { hisseler(); uzun(); }, bulten: () => { portfoy(); hesap(); arsiv(); }, karne, nasil: () => $$('[data-panel]').forEach((x) => { x.hidden = (x.dataset.panel === '1') !== !!V.hafta.panel; }),
  });
  Object.assign(PO, { $, $$, kac, para, fiyat, yuzde, yon, renkli, gunAy, gunAyAd, gunAyYil, kisa, ek, cizgi, yol, basamak, basili, ipucuGoster, ipucuGizle, veri: () => V });
  const AD = { ana: 'PortföyOptim · BIST 30 için yapay zekâ destekli portföy' };
  let acikSayfa = null;
  function git() {
    const [ad, soru] = location.hash.replace(/^#\/?/, '').split('?'), s = PO.sayfalar[ad] ? ad : 'ana', yeni = s !== acikSayfa;
    PO.soru = new URLSearchParams(soru || '');
    $$('.sayfa').forEach((x) => { x.hidden = x.dataset.sayfa !== s; });
    $$('#menu a').forEach((a) => { if (a.dataset.s === s) a.setAttribute('aria-current', 'page'); else a.removeAttribute('aria-current'); });
    document.title = AD[s] || `${$(`[data-sayfa="${s}"] h1`).textContent} · PortföyOptim`;
    if (yeni || soru) { if (yeni && acikSayfa) { scrollTo({ top: 0, behavior: 'instant' }); $('#icerik').focus({ preventScroll: true }); } acikSayfa = s; PO.sayfalar[s](); }
  }
  function altNot() {
    $('#alt-not').textContent = `Site ${gunAyYil(V.uretildi.slice(0, 10))} ${V.uretildi.slice(11, 16)} itibarıyla güncel. Fiyatlar Yahoo Finance kaynaklıdır ve gecikmeli olabilir.`;
    if (/^https:\/\/github\.com\//.test(V.kosu || '')) { $('#kosu').href = V.kosu; $('#kosu').hidden = false; }
  }
  function ciz() {
    piyasa(); serit(); PO.sayfalar[acikSayfa]?.(true);
    altNot();
  }
  function acilis() { piyasa(); serit(); altNot(); git(); }
  function olaylar() {
    document.addEventListener('click', (e) => { const b = e.target.closest('[data-k]'); if (b && b.tagName === 'BUTTON') { ipucuGizle(); detay(b.dataset.k); } });
    const sec = (kutu, ad, alan, is) => $(kutu).addEventListener('click', (e) => { const b = e.target.closest('button'); if (b) { durum[alan] = b.dataset[ad]; is(); } });
    sec('#harita-sec', 'd', 'harita', harita); sec('#sirala', 's', 'sirala', hisseler); sec('#uzun-sec', 'v', 'vade', uzun);
    $('#tutar').addEventListener('input', (e) => { const s = e.target.value.replace(/\D/g, '').slice(0, 9); e.target.value = s ? para(Number(s)) : ''; hesap(); });
    $('#hizli').addEventListener('click', (e) => { const b = e.target.closest('button'); if (b) { $('#tutar').value = b.textContent; hesap(); } });
    const p = $('#detay'); p.addEventListener('click', (e) => { if (e.target === p || e.target.closest('.kapat')) p.close(); }); p.addEventListener('close', () => { ipucuGizle(); document.body.append(ipucu); });
    const ip = (e) => { const t = e.target.closest?.('[data-ip]'); if (!t) return; const r = t.getBoundingClientRect(); ipucuGoster(r.left + r.width / 2, r.top, t.dataset.ip); };
    for (const o of ['pointerover', 'focusin', 'pointerdown']) document.addEventListener(o, ip);
    for (const o of ['pointerout', 'focusout']) document.addEventListener(o, (e) => { if (e.target.closest?.('[data-ip]')) ipucuGizle(); });
    addEventListener('scroll', ipucuGizle, { passive: true });
    let w = innerWidth, z; addEventListener('resize', () => { clearTimeout(z); z = setTimeout(() => { if (innerWidth !== w) { w = innerWidth; PO.sayfalar[acikSayfa](true); if (p.open) detay(p.dataset.k); } }, 150); });
    addEventListener('hashchange', () => { if (p.open) p.close(); ipucuGizle(); git(); });
  }
  const oku = async () => { const y = await fetch(`veri.json?t=${Math.floor(Date.now() / 6e4)}`, { cache: 'no-store' }); if (!y.ok) throw new Error(y.status); return y.json(); };
  // Sayfa açık kaldıkça beş dakikada bir, sekmeye geri dönünce de hemen yeni veri var mı diye bakılır.
  async function yenile() { try { const y = await oku(); if (y.uretildi !== V.uretildi) { V = y; ciz(); const p = $('#detay'); if (p.open) detay(p.dataset.k); } else piyasa(); } catch { /* bağlantı yoksa eldeki veri kalır */ } }
  addEventListener('DOMContentLoaded', () => { menuler(); oku().then((v) => { V = v; olaylar(); acilis(); setInterval(yenile, 3e5); document.addEventListener('visibilitychange', () => { if (!document.hidden) yenile(); }); })
    .catch((h) => { console.error(h); $('#durum span').textContent = 'Veriler şu an yüklenemedi. Sayfayı biraz sonra yenile.'; }); });
})();
