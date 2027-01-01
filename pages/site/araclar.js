/* Araçlar: portföy robotu, halka arz tavan analizi ve yarışma. Hesaplar hesap.js içinde; hiçbir seçim siteden dışarı çıkmaz. */
(() => {
  'use strict';
  const { $, $$, kac, para, fiyat, yuzde, yon, renkli, gunAy, gunAyYil, kisa, ek, cizgi, yol, basamak, ipucuGizle } = PO;
  const dolgu = (e) => e.style.setProperty('--d', (e.value - e.min) / (e.max - e.min)), dolgular = () => $$('input[type="range"]').forEach(dolgu);   // kaydırıcının dolu kısmı
  document.addEventListener('input', (e) => { if (e.target.type === 'range') dolgu(e.target); });
  const secenek = (ad, deger, l) => `<div class="secici" role="group" data-alan="${ad}">${l.map(([v, y]) => `<button type="button" data-v="${v}" aria-pressed="${String(v) === String(deger)}">${y}</button>`).join('')}</div>`;
  const cipler = (secili, sinir) => `<div class="cipler" role="group" aria-label="Hisseler">${PO.veri().hisseler.map((h) => { const s = secili.includes(h.k); return `<button type="button" class="cip" data-cip="${h.k}" aria-pressed="${s}" title="${kac(h.ad)}"${!s && secili.length >= sinir ? ' disabled' : ''}>${h.k}</button>`; }).join('')}</div>`;
  const binlik = (g) => { const s = g.value.replace(/\D/g, '').slice(0, 9); g.value = s ? para(Number(s)) : ''; return Number(s) || 0; };
  const oran = (x) => para(Math.abs(x) < .005 ? 0 : x, 2).replace('-', '−');
  const hisse = (k) => PO.veri().hisseler.find((h) => h.k === k);
  const depo = { oku: (a, y) => { try { return JSON.parse(localStorage.getItem(a)) ?? y; } catch { return y; } }, yaz: (a, v) => { try { localStorage.setItem(a, JSON.stringify(v)); return true; } catch { return false; } } };

  /* ================= Portföy robotu ================= */
  const R = { is: 'yz', ay: 1, adet: 5, profil: 'medium', tutar: 100000, kendi: ['GARAN', 'THYAO', 'EREGL'] };
  let isci = null, no = 0; const bekleyen = new Map();
  function hesapla(is, girdi) {
    if (!isci) {
      isci = new Worker($('script[src*="hesap.js"]').src);
      isci.onmessage = ({ data }) => { const b = bekleyen.get(data.no); bekleyen.delete(data.no); if (b) data.hata ? b[1](new Error(data.hata)) : b[0](data.sonuc); };
      isci.onerror = () => { for (const b of bekleyen.values()) b[1](new Error('hesap')); bekleyen.clear(); isci = null; };
    }
    const n = ++no, adres = new URL(`gecmis.json?g=${PO.veri().fiyat_zamani.slice(0, 10)}`, location.href.split('#')[0]).href;
    return new Promise((t, h) => { bekleyen.set(n, [t, h]); isci.postMessage({ no: n, is, girdi, adres }); });
  }
  const PROFIL = { low: ['Düşük', 'Dalgalanması en az olan dağılım'], medium: ['Orta', 'Getiri ile güvenliğin yarı yarıya karışımı'], high: ['Yüksek', 'Aldığı riske göre getirisi en iyi dağılım'] };
  function robotForm() {
    const vade = `<div class="alan"><span>Ne kadar süre için?</span>${secenek('ay', R.ay, [[1, '1 ay'], [3, '3 ay'], [6, '6 ay'], [12, '12 ay']])}</div>`, tutar = `<div class="alan"><label for="robot-tutar">Yatırılacak para</label><div class="tutar"><input id="robot-tutar" type="text" inputmode="numeric" autocomplete="off" value="${para(R.tutar)}"><span>TL</span></div></div>`;
    $('#robot-form').innerHTML = R.is === 'yz' ? `${vade}<div class="alan"><span>Kaç hisse olsun?</span>${secenek('adet', R.adet, [[3, '3'], [5, '5'], [10, '10'], [30, 'Hepsi']])}</div><div class="alan"><span>Ne kadar risk?</span>${secenek('profil', R.profil, Object.entries(PROFIL).map(([k, v]) => [k, v[0]]))}<small>${PROFIL[R.profil][1]}.</small></div>${tutar}`
      : R.is === 'kendi' ? `<div class="alan"><span>Hisselerini seç <span style="color:var(--yazi-3);font-weight:400">(2 ile 10 arası)</span></span>${cipler(R.kendi, 10)}</div>${tutar}` : `${vade}<div class="alan"><span>Kaç hisse olsun?</span>${secenek('adet', R.adet, [[3, '3'], [5, '5'], [10, '10'], [30, 'Hepsi']])}</div><small style="color:var(--yazi-2)">İki yöntem de aynı hisseleri kullanır; fark, paranın nasıl bölündüğünde.</small>`;
    PO.basili('#robot-sec', 'r', R.is);
  }
  const ozet = (l) => `<div class="ozet">${l.map(([a, v, c]) => `<div><span>${a}</span><b class="sayi ${c || ''}">${v}</b></div>`).join('')}</div>`;
  function paylar(kod, w, tutar) {
    const l = kod.map((k, i) => [k, w[i]]).filter((x) => x[1] > .0005).sort((a, b) => b[1] - a[1]), t = l[0][1];
    return l.map(([k, p]) => { const h = hisse(k), a = tutar * p, n = Math.floor(a / h.fiyat); return `<div class="pay"><button type="button" data-k="${k}" title="${kac(h.ad)}">${k}</button><span class="ray"><i style="width:${p / t * 100}%"></i></span><span class="sayi">%${para(p * 100, 1)}</span>${tutar ? `<span class="sayi tl">${para(a)} TL<small>${n ? `${para(n)} adet` : '1 adede yetmiyor'}</small></span>` : '<span></span>'}</div>`; }).join('');
  }
  const faizNotu = (s, ay) => s.sharpe < 0 ? `<p class="uyari-kutu">Robot, risksiz faizi yılda %40 kabul ediyor. Bu portföyün ${ay} aylık beklentisi (${yuzde(s.getiri)}) aynı sürede faizin getireceğinin (${yuzde(1.4 ** (ay / 12) - 1)}) altında.</p>` : '';
  function bulut(kutu, nokta, isaret) {
    const W = Math.max(280, kutu.clientWidth), H = 300, sol = 50, alt = 46, ust = 12, sag = 14, x = nokta.map((n) => n[0]).concat(isaret.map((i) => i.risk)), y = nokta.map((n) => n[1]).concat(isaret.map((i) => i.getiri)), ar = (d) => { const a = Math.min(...d), b = Math.max(...d), p = (b - a) * .07 || .01; return [a - p, b + p]; }, [x0, x1] = ar(x), [y0, y1] = ar(y), X = (v) => sol + (v - x0) / (x1 - x0) * (W - sol - sag), Y = (v) => ust + (1 - (v - y0) / (y1 - y0)) * (H - ust - alt), b = (v, a) => `%${para(v * 100, a < .01 ? 1 : 0)}`;
    const yb = basamak(y0, y1), xb = basamak(x0, x1, W < 480 ? 3 : 6); let g = yb.map((v) => `<line x1="${sol}" x2="${W - sag}" y1="${Y(v)}" y2="${Y(v)}" stroke="var(--izgara)"/><text x="${sol - 9}" y="${Y(v) + 4}" text-anchor="end">${b(v, yb[1] - yb[0])}</text>`).join('') + xb.map((v) => `<text x="${X(v)}" y="${H - 26}" text-anchor="middle">${b(v, xb[1] - xb[0])}</text>`).join('');
    g += `<text x="${(W + sol) / 2}" y="${H - 6}" text-anchor="middle">Dalgalanma (risk)</text><path d="${nokta.map((n) => `M${X(n[0]).toFixed(1)} ${Y(n[1]).toFixed(1)}h0`).join('')}" stroke="var(--veri)" stroke-opacity=".3" stroke-width="4" stroke-linecap="round"/>`;
    for (const i of isaret) g += `<circle cx="${X(i.risk)}" cy="${Y(i.getiri)}" r="7" fill="${i.renk}" stroke="var(--kart)" stroke-width="2.500" tabindex="0" data-ip="<b>${i.ad}</b><br>Beklenen ${yuzde(i.getiri)}<br>Dalgalanma %${para(i.risk * 100, 1)}"/>`;
    kutu.innerHTML = `<svg viewBox="0 0 ${W} ${H}" height="${H}" role="img" aria-label="Denenen portföylerin risk ve beklenen getirisi">${g}</svg>`;
  }
  const anahtar = (l) => `<div class="anahtar">${l.map(([r, a, k]) => `<span><i${k ? ' class="kutu"' : ''} style="background:${r}${k === 2 ? ';border-radius:50%' : ''}"></i>${a}</span>`).join('')}</div>`;
  let son = null;
  async function robot() {
    const kutu = $('#robot-sonuc'), V = PO.veri(), is = R.is, n = no + 1; kutu.classList.add('bekle'); if (!kutu.innerHTML) kutu.innerHTML = '<div class="kart" style="color:var(--yazi-2)">Robot 2018’den bu yana olan fiyatları okuyor…</div>';
    if (is === 'kendi' && R.kendi.length < 2) { kutu.innerHTML = '<div class="kart">En az iki hisse seç.</div>'; kutu.classList.remove('bekle'); return; }
    try {
      const l = V.hisseler.filter((h) => h.vade[R.ay]);
      const s = await (is === 'kendi' ? hesapla('klasik', R.kendi) : hesapla('yz', { kodlar: l.map((h) => h.k), beklenen: l.map((h) => h.vade[R.ay][0]), risk: l.map((h) => h.vade[R.ay][1] || 1e-4), rejim: V.piyasa.rejim, ay: R.ay, adet: R.adet, profil: R.profil }));
      if (n !== no) return;                            // bu arada yeni bir seçim yapıldı
      son = { is, s }; kutu.classList.remove('bekle'); robotYaz();
    } catch (h) { if (n !== no && bekleyen.size) return; console.error(h); kutu.classList.remove('bekle'); kutu.innerHTML = '<div class="kart">Fiyat geçmişi şu an alınamadı. Biraz sonra yeniden dene.</div>'; }
  }
  function robotYaz() {
    const { is, s } = son, kutu = $('#robot-sonuc'), V = PO.veri(), ay = R.ay, T = R.tutar; ipucuGizle();
    const sn = (p, z) => T * Math.exp(Math.log(Math.max(1 + p.getiri, 1e-4)) - p.risk ** 2 / 2 + z * p.risk);
    if (is === 'yz') {
      const p = s.secilen, g = s.gecmis, a = g.portfoy.at(-1), b = g.ortalama.at(-1), rj = { bull: 'Piyasa yükseliş eğiliminde olduğu için robot getiriyi öne aldı.', bear: 'Piyasa düşüş eğiliminde olduğu için robot daha temkinli davrandı.', sideways: 'Piyasa net bir yön göstermediği için robot getiri ile riski dengeledi.' }[V.piyasa.rejim.rejim];
      kutu.innerHTML = `<div class="kart"><h3>${R.adet === 30 ? '30 hisselik' : `${R.adet} hisselik`}, ${PROFIL[R.profil][0].toLocaleLowerCase('tr')} riskli portföyün</h3>
        ${ozet([[`${ay} ayda beklenen`, yuzde(p.getiri), yon(p.getiri)], ['Artıda bitme olasılığı', `%${para(s.olasilik * 100)}`], ['Dalgalanma', `%${para(p.risk * 100, 1)}`], ['Sharpe oranı', oran(p.sharpe)]])}
        ${paylar(s.kod, p.w, T)}${faizNotu(p, ay)}
        <div class="alt-dugme"><button type="button" class="dugme ana" id="robot-kaydet">Yarışmaya ekle</button><span>Kaydet, gerçek fiyatlarla nasıl gittiğini izle.</span></div>
        <p class="dipnot">${rj} ${V.uzun_vade_guncelleme ? `Beklentiler ${gunAyYil(V.uzun_vade_guncelleme)} tarihli tahminlerden geliyor.` : ''}</p></div>
      ${T ? `<div class="kart"><h3>${para(T)} TL, ${ay} ay sonra ne olabilir?</h3><div class="senaryo" style="margin-top:16px"><div><span>Kötü giderse</span><b class="sayi">${para(sn(p, -1.645))} TL</b></div><div><span>Ortalama giderse</span><b class="sayi">${para(sn(p, 0))} TL</b></div><div><span>İyi giderse</span><b class="sayi">${para(sn(p, 1.645))} TL</b></div></div><p class="dipnot">Modele göre 20 denemenin 18'i kötü ile iyi arasında kalır. Gerçek sonuç bu aralığın dışına da çıkabilir.</p></div>` : ''}
      <div class="kart"><div class="karne-ust"><div><h3>Bu dağılım son bir yılda olsaydı</h3><p>100 TL ile başlayan iki seçenek.</p></div>${anahtar([['var(--veri)', 'Bu portföy'], ['var(--veri-2)', '30 hissenin ortalaması']])}</div><div class="grafik" id="g-geri" data-ad="Bu portföyün son bir yılı"></div><p class="uyari-kutu">Bu hisseler bugünden geriye bakılarak seçildi. Geçmişi olduğundan iyi gösterebilir, gelecek için ölçü değildir.</p></div>
      <div class="kart"><div class="karne-ust"><div><h3>Denenen 20.000 dağılım</h3><p>Her nokta bir portföy. Yukarı çıktıkça beklenen getiri, sağa gittikçe risk artar.</p></div>${anahtar([['var(--yazi)', 'Senin portföyün', 2], ['var(--art)', 'En düşük riskli', 2]])}</div><div class="grafik" id="g-bulut"></div></div>`;
      const sf = (v) => `${para(v, 0)} TL`;
      cizgi($('#g-geri'), { x: g.gun, seriler: [{ ad: 'Portföy', renk: 'var(--veri)', d: g.portfoy, son: sf(a) }, { ad: 'Ortalama', renk: 'var(--veri-2)', d: g.ortalama, son: sf(b) }], yuk: 260, sifir: 100, bicim: (v) => para(v), xBicim: kisa, balon: (i) => `<b>${gunAyYil(g.gun[i])}</b><br>Portföy ${sf(g.portfoy[i])}<br>Ortalama ${sf(g.ortalama[i])}` });
      bulut($('#g-bulut'), s.nokta, [{ ad: 'En düşük riskli', renk: 'var(--art)', ...s.enAz }, { ad: 'Senin portföyün', renk: 'var(--yazi)', ...p }]);
    } else if (is === 'kendi') {
      const k = (ad, not, p) => `<div class="kart"><h3>${ad}</h3><p class="dipnot" style="margin-top:4px">${not}</p>${ozet([['Yıllık getiri', yuzde(p.getiri), yon(p.getiri)], ['Dalgalanma', `%${para(p.risk * 100, 1)}`], ['Sharpe oranı', oran(p.sharpe)]]).replace('class="ozet"', 'class="ozet" style="grid-template-columns:repeat(3,minmax(0,1fr))"')}${paylar(s.kod, p.w, T)}</div>`;
      kutu.innerHTML = `${k('En iyi denge', 'Aldığın riske karşılık en yüksek getiriyi vermiş olan dağılım.', s.denge)}${k('En düşük risk', 'Fiyatı en az dalgalanan dağılım.', s.enAz)}
      <div class="kart"><div class="karne-ust"><div><h3>Denenen 20.000 dağılım</h3><p>Seçtiğin hisselerle kurulabilecek portföyler.</p></div>${anahtar([['var(--yazi)', 'En iyi denge', 2], ['var(--art)', 'En düşük risk', 2]])}</div><div class="grafik" id="g-bulut"></div><p class="dipnot">Bu sekme yapay zekâ kullanmaz; yalnızca ${gunAyYil(s.baslangic)} tarihinden beri olan fiyatlara bakar (Markowitz yöntemi). Geçmişteki getiri gelecekte tekrarlanmayabilir.</p></div>`;
      bulut($('#g-bulut'), s.nokta, [{ ad: 'En düşük risk', renk: 'var(--art)', ...s.enAz }, { ad: 'En iyi denge', renk: 'var(--yazi)', ...s.denge }]);
    } else {
      const a = s.denge, b = s.klasik, l = s.kod.map((k, i) => [k, a.w[i], b.w[i]]).sort((x, y) => y[1] - x[1]), t = Math.max(...l.flatMap((x) => [x[1], x[2]])), h = (ad, x, y, f, iyi) => `<tr><td>${ad}</td><td${iyi > 0 ? ' class="guclu"' : ''}>${f(x)}</td><td${iyi < 0 ? ' class="guclu"' : ''}>${f(y)}</td></tr>`, yz = (x) => yuzde(x), rs = (x) => `%${para(x * 100, 1)}`, sh = oran;
      kutu.innerHTML = `<div class="kart"><h3>${a.sharpe > b.sharpe ? 'Yapay zekâ bu vadede daha iyi bir denge bekliyor' : 'Klasik yöntem bu vadede daha iyi bir denge gösteriyor'}</h3><table class="tablo" style="margin-top:16px"><thead><tr><th></th><th>Yapay zekâ</th><th>Klasik</th></tr></thead><tbody>${h(`${ay} ayda beklenen`, a.getiri, b.getiri, yz, a.getiri - b.getiri)}${h('Dalgalanma', a.risk, b.risk, rs, b.risk - a.risk)}${h('Sharpe oranı', a.sharpe, b.sharpe, sh, a.sharpe - b.sharpe)}</tbody></table><p class="dipnot">Klasik yöntem geçmiş üç yılın ortalamasının süreceğini varsayar. Yapay zekâ ise tahminlerini kullanır. Bunlar beklentidir; hangisinin haklı çıktığını zaman gösterir.</p></div>
      <div class="kart"><div class="karne-ust"><h3>Parayı nasıl bölüyorlar?</h3>${anahtar([['var(--veri)', 'Yapay zekâ', 1], ['var(--veri-3)', 'Klasik', 1]])}</div>${l.map(([k, x, y]) => `<div class="pay" style="grid-template-columns:74px minmax(0,1fr) 62px"><button type="button" data-k="${k}">${k}</button><span><span class="ray" style="display:block;height:7px"><i style="width:${x / t * 100}%"></i></span><span class="ray" style="display:block;height:7px;margin-top:2px"><i style="width:${y / t * 100}%;background:var(--veri-3)"></i></span></span><span class="sayi" style="font-size:.86rem;line-height:1.35">%${para(x * 100, 1)}<br>%${para(y * 100, 1)}</span></div>`).join('')}</div>`;
    }
  }
  let kuruldu = false;
  PO.sayfalar.robot = (yenile) => { if (!kuruldu) { kuruldu = true; robotOlay(); } if (yenile && son) return robotYaz(); robotForm(); robot(); };
  function robotOlay() {
    const f = $('#robot-form'); f.addEventListener('submit', (e) => e.preventDefault());
    $('#robot-sec').addEventListener('click', (e) => { const b = e.target.closest('button'); if (b && b.dataset.r !== R.is) { R.is = b.dataset.r; robotForm(); robot(); } });
    f.addEventListener('click', (e) => {
      const b = e.target.closest('[data-v]'), c = e.target.closest('[data-cip]');
      if (b) { const a = b.closest('[data-alan]').dataset.alan; R[a] = a === 'profil' ? b.dataset.v : Number(b.dataset.v); } else if (c) { const k = c.dataset.cip; R.kendi = R.kendi.includes(k) ? R.kendi.filter((x) => x !== k) : [...R.kendi, k]; } else return;
      const od = b ? `[data-alan="${b.closest('[data-alan]').dataset.alan}"] [data-v="${b.dataset.v}"]` : `[data-cip="${c.dataset.cip}"]`; robotForm(); $(od, f)?.focus(); robot();
    });
    f.addEventListener('input', (e) => { if (e.target.id === 'robot-tutar') { R.tutar = binlik(e.target); if (son && son.is === R.is) robotYaz(); } });
    $('#robot-sonuc').addEventListener('click', (e) => { if (e.target.id !== 'robot-kaydet') return; const pay = {}; son.s.kod.forEach((k, i) => { if (son.s.secilen.w[i] > .0005) pay[k] = Math.round(son.s.secilen.w[i] * 1e4) / 1e4; }); ekle(`Robot, ${R.adet === 30 ? 'tüm hisseler' : `${R.adet} hisse`}, ${PROFIL[R.profil][0].toLocaleLowerCase('tr')} risk`, pay, true); location.hash = '#/yarisma'; });
  }

  /* ================= Halka arz ================= */
  const A = { buyukluk: 2, kurumsal: 40, iskonto: 20, sektor: '' };
  function arz(yenile) {
    const d = PO.veri().arz; if (!d) { $('#arz-form').innerHTML = '<p>Halka arz verisi şu an hazır değil.</p>'; return; }
    if (!yenile) {
      $('#arz-form').innerHTML = `<div class="alan"><span class="deger" id="d-b"></span><label for="a-b">Halka arzın büyüklüğü</label><input type="range" id="a-b" data-a="buyukluk" min="0.1" max="10" step="0.1" value="${A.buyukluk}"></div><div class="alan"><span class="deger" id="d-k"></span><label for="a-k">Kurumsal yatırımcı payı</label><input type="range" id="a-k" data-a="kurumsal" min="0" max="100" step="5" value="${A.kurumsal}"></div><div class="alan"><span class="deger" id="d-i"></span><label for="a-i">İskonto</label><input type="range" id="a-i" data-a="iskonto" min="0" max="50" step="1" value="${A.iskonto}"><small>Hissenin, hesaplanan gerçek değerinden ne kadar ucuza satıldığı. İzahnamede yazar.</small></div><div class="alan"><label for="a-s">Sektör</label><select id="a-s" data-a="sektor"><option value="">Seçmek istemiyorum</option>${d.sektorler.map((s) => `<option${s === A.sektor ? ' selected' : ''}>${s}</option>`).join('')}</select></div>`;
      $('#arz-form').oninput = (e) => { const a = e.target.dataset.a; if (a) { A[a] = a === 'sektor' ? e.target.value : Number(e.target.value); arzSonuc(); } }; $('#arz-form').onsubmit = (e) => e.preventDefault();
    }
    dolgular(); arzSonuc(); const biten = d.liste.filter((x) => x.sonuc), tuttu = biten.filter((x) => x.tahmin && x.sonuc.tavan >= x.tahmin[0] && x.sonuc.tavan <= x.tahmin[1]).length;
    $('#arz-giris').textContent = biten.length ? `Tahmin edilen ${para(biten.length)} halka arz borsaya girdi; ${ek(tuttu, true)} sonuç, modelin verdiği aralıkta kaldı. Tavan günleri gerçek fiyatlardan sayılır.` : 'Borsaya giren halka arzların tavan günleri gerçek fiyatlardan sayılıp buraya yazılır.';
    $('#arz-liste').innerHTML = `<table class="tablo"><thead><tr><th>Halka arz</th><th class="gizle dar">Büyüklük</th><th class="gizle">İlk işlem günü</th><th>Modelin tahmini</th><th>Gerçekleşen tavan</th><th class="gizle dar">Arz fiyatı</th><th class="gizle">Şimdiki fiyat</th><th>Değişim</th></tr></thead><tbody>${d.liste.map((x) => `<tr><td><b class="guclu">${kac(x.ad.replace(/ (Sanayi|San\.|Tic\.|ve |İnşaat).*/, ''))}</b><small>${x.k} · ${kac(x.sektor)}</small></td><td class="gizle dar">${buyuk(x.buyukluk)}</td><td class="gizle">${x.sonuc ? gunAyYil(x.sonuc.ilk) : x.gun ? `${gunAyYil(x.gun)}<small>bekleniyor</small>` : '–'}</td><td>${x.tahmin ? `${x.tahmin[0]} ile ${x.tahmin[1]} gün` : '–'}</td><td class="guclu">${x.sonuc ? (x.sonuc.tavan ? `${x.sonuc.tavan} gün` : 'Hiç yapmadı') : kac(x.durum)}</td><td class="gizle dar">${x.fiyat ? `${fiyat(x.fiyat)} TL` : '–'}</td><td class="gizle">${x.sonuc ? `${fiyat(x.sonuc.fiyat)} TL` : '–'}</td><td>${x.sonuc ? renkli(x.sonuc.getiri) : '–'}</td></tr>`).join('')}</tbody></table>`;
    $('#arz-test').textContent = `Model, geçmişteki ${d.test.n} halka arzın her biri için ayrıca denendi: ortalama ${para(d.test.sapma, 1)} gün yanıldı, gerçek sonuç %${para(d.test.aralik)} oranında verdiği aralıkta kaldı. Halka arz listesi en son ${gunAyYil(d.guncelleme)} tarihinde güncellendi.`;
    $('#arz-gecmis').innerHTML = `<table class="tablo"><thead><tr><th>Halka arz</th><th>Tarih</th><th>Büyüklük</th><th>Kurumsal</th><th>İskonto</th><th>Tavan</th></tr></thead><tbody>${[...d.gecmis].sort((a, b) => (b.gun || '').localeCompare(a.gun || '')).map((g) => `<tr><td>${kac(g.ad)}</td><td>${g.gun ? gunAyYil(g.gun) : '–'}</td><td>${buyuk(g.buyukluk)}</td><td>%${para(g.kurumsal)}</td><td>%${para(g.iskonto)}</td><td>${g.tavan} gün</td></tr>`).join('')}</tbody></table>`;
  }
  const buyuk = (m) => m >= 1000 ? `${(m / 1000).toLocaleString('tr-TR', { maximumFractionDigits: 1 })} milyar TL` : `${para(m)} milyon TL`;
  function arzSonuc() {
    const d = PO.veri().arz, s = Hesap.halkaArz(d.gecmis, { buyukluk: A.buyukluk * 1000, kurumsal: A.kurumsal, iskonto: A.iskonto, sektor: A.sektor });
    $('#d-b').textContent = buyuk(A.buyukluk * 1000); $('#d-k').textContent = `%${A.kurumsal}`; $('#d-i').textContent = `%${A.iskonto}`;
    $('#arz-sonuc').innerHTML = `<p class="sonuc-ad">Tahmini tavan süresi</p><p class="sonuc-bas">${s.enAz === s.enCok ? s.enAz : `${s.enAz} ile ${s.enCok}`} gün arası</p><div class="gunler-buyuk" role="img" aria-label="${s.enAz} ile ${s.enCok} gün arası, en olası ${s.orta} gün">${Array.from({ length: 15 }, (_, i) => `<i class="${i + 1 === s.orta ? 'tam' : i + 1 >= s.enAz && i + 1 <= s.enCok ? 'ara' : ''}"></i>`).join('')}</div><div class="olcek-yazi"><span>1. gün</span><span>En olası: ${s.orta} gün</span><span>15. gün</span></div>
      <div style="margin-top:22px"><div class="satir"><span>Tavan gücü</span><b>${s.gucYazi} (${s.guc}/100)</b></div>${s.benzer.map((b, i) => `<div class="satir"><span>${i ? '' : 'En çok benzeyen: '}${kac(b.ad)}</span><b>${b.tavan} gün</b></div>`).join('')}</div><p class="dipnot">Tahmin, bu parametrelere en çok benzeyen beş halka arzın gerçek sonuçlarına dayanır. Tek bir güne değil aralığa bak.</p>`;
  }
  PO.sayfalar['halka-arz'] = arz;

  /* ================= Yarışma ================= */
  const DEPO = 'portfoyoptim.yarisma', Y = { ad: '', sec: [], pay: {} }; let liste = null, hata = '';
  const oku = () => liste ??= depo.oku(DEPO, []).filter((x) => x && typeof x.ad === 'string' && x.pay && /^\d{4}-\d\d-\d\d$/.test(x.gun));
  const sonGun = () => PO.veri().fiyatlar.XU030.gun.at(-1);
  function ekle(ad, pay, benim, gun = sonGun()) { oku().push({ no: Date.now(), ad: ad.slice(0, 40), pay, gun, benim, baz: Object.fromEntries([...Object.keys(pay), 'XU030', ...PO.veri().yz5].map((k) => [k, kapanis(k, gun)])), yz: PO.veri().yz5 }); return depo.yaz(DEPO, liste); }
  const kapanis = (k, gun) => { const s = PO.veri().fiyatlar[k]; if (!s) return null; let i = s.gun.length - 1; while (i >= 0 && s.gun[i] > gun) i--; return i < 0 ? null : s.duzeltilmis[i]; };
  const getiri = (pay, gun, baz = {}) => { let t = 0, a = 0; for (const [k, w] of Object.entries(pay)) { const b = kapanis(k, gun) ?? baz[k], s = PO.veri().fiyatlar[k]?.duzeltilmis.at(-1); if (b && s) { t += w * (s / b - 1); a += w; } } return a ? t / a : null; };
  const esit = (l) => Object.fromEntries(l.map((k) => [k, 1 / l.length]));
  const pazartesi = (g) => { const [y, a, n] = g.split('-').map(Number), t = new Date(Date.UTC(y, a - 1, n)); t.setUTCDate(t.getUTCDate() - (t.getUTCDay() + 6) % 7 - 1); return t.toISOString().slice(0, 10); };
  const GUNLER = { hafta: 'Bu hafta', hepsi: 'Katıldığından beri' }; let donem = 'hepsi';
  function tablo() {
    const V = PO.veri(), L = oku(), son = sonGun(), hb = pazartesi(son), ilk = L.length ? L.reduce((a, x) => x.gun < a ? x.gun : a, son) : hb;
    const bas = (x) => donem === 'hafta' ? (x.gun > hb ? x.gun : hb) : x.gun, ortak = donem === 'hafta' ? hb : ilk, ornek = L.find((x) => x.gun === ilk) || {}, yz = (donem === 'hepsi' && ornek.yz) || V.yz5;
    const r = [...L.map((x) => ({ ...x, g: getiri(x.pay, bas(x), x.baz), alt: `${Object.entries(x.pay).sort((a, b) => b[1] - a[1]).slice(0, 5).map((p) => p[0]).join(', ')}${Object.keys(x.pay).length > 5 ? '…' : ''}`, rakip: getiri(esit(x.yz || V.yz5), bas(x), x.baz) })),
      { ad: 'Yapay zekâ', g: getiri(esit(yz), ortak, ornek.baz), alt: yz.join(', '), yz: 1 }, { ad: 'BIST 30 endeksi', g: getiri({ XU030: 1 }, ortak, ornek.baz), alt: '30 büyük şirket' }].sort((a, b) => (b.g ?? -9) - (a.g ?? -9));
    $('#tablo-yaris').innerHTML = `<div class="kart-bas"><h3 class="kucuk-bas">Sıralama</h3><div class="secici" role="group" aria-label="Dönem">${Object.entries(GUNLER).map(([k, v]) => `<button type="button" data-donem="${k}" aria-pressed="${k === donem}">${v}</button>`).join('')}</div></div>
      <table class="tablo"><thead><tr><th>Yarışmacı</th><th>Getiri</th><th><span hidden>Sil</span></th></tr></thead><tbody>${r.map((x, i) => `<tr class="${x.benim ? 'ben' : ''}"><td><b>${i + 1}. ${kac(x.ad)}</b><small>${kac(x.alt)}</small>${x.no ? `<small>${gunAy(x.gun)} kapanışından beri${x.gun === son ? '; ilk işlem günüyle başlar' : x.g > x.rakip ? ', yapay zekâyı geçiyor' : x.g < x.rakip ? ', yapay zekânın gerisinde' : ''}</small>` : ''}</td><td class="guclu">${renkli(x.g)}</td><td>${x.no ? `<button type="button" class="sil" data-sil="${x.no}" aria-label="${kac(x.ad)} portföyünü sil">×</button>` : ''}</td></tr>`).join('')}</tbody></table>
      <p class="dipnot">${L.length ? '' : 'Henüz yarışmacı yok. Beş hisseni seç, tabloya gir. '}Yapay zekânın beşlisi, önümüzdeki 12 ay için en yüksek getiriyi beklediği hisselerdir; her birine eşit pay verilir.${L.length ? ` Yapay zekâ ve endeks ${gunAy(ortak)} kapanışından beri ölçülür.` : ` Yapay zekâ ve endeks bu haftanın başından beri ölçülüyor.`}</p>`;
  }
  function yarisForm() {
    const t = Y.sec.reduce((a, k) => a + (Y.pay[k] || 0), 0), gecen = pazartesi(sonGun()), tam = Y.sec.length === 5;
    $('#yaris-form').innerHTML = `<h3 class="kucuk-bas">Beşlini kur</h3><div class="alan"><label for="y-ad">Takma adın</label><input class="giris-kutu" id="y-ad" maxlength="20" autocomplete="off" value="${kac(Y.ad)}" placeholder="Tabloda görünecek ad"></div><div class="alan"><span>Beş hisse seç <span style="color:var(--yazi-3);font-weight:400">(${Y.sec.length}/5)</span></span>${cipler(Y.sec, 5)}</div>
      ${Y.sec.length ? `<div style="display:grid;gap:8px">${Y.sec.map((k) => `<div class="agirlik"><span>${k}</span><input type="range" min="5" max="80" step="5" value="${Y.pay[k]}" data-pay="${k}" aria-label="${k} payı"><span class="sayi" style="text-align:right">%${para(Y.pay[k])}</span></div>`).join('')}</div>` : ''}
      ${tam ? `<p style="color:var(--yazi-2);font-size:.93rem">${t === 100 ? 'Toplam %100.' : `Toplam %${para(t)}. Kaydedince paylar %100 olacak şekilde orantılanır.`} Bu beşliyle bu haftaya başlasaydın ${renkli(getiri(Y.pay, gecen))}, yapay zekâ ise ${renkli(getiri(esit(PO.veri().yz5), gecen))} olurdu.</p>` : ''}
      ${hata ? `<p class="hata" role="alert">${hata}</p>` : ''}<div class="dugmeler" style="margin-top:0"><button type="submit" class="dugme ana"${tam ? '' : ' disabled'}>Yarışmaya katıl</button>${oku().some((x) => x.benim) ? '<button type="button" class="dugme" id="y-paylas">Arkadaşını davet et</button>' : ''}</div><p class="dipnot" style="margin:0">Portföylerin yalnızca bu tarayıcıda saklanır. Üyelik gerekmez.</p>`;
    dolgular();
  }
  function davet() {
    const q = PO.soru, k = $('#davet'); k.innerHTML = ''; if (!q?.get('p')) return;
    const V = PO.veri(), pay = {}; for (const x of q.get('p').split('.').slice(0, 30)) { const [h, w] = x.split('-'), n = Number(w); if (hisse(h) && n > 0 && n <= 1000) pay[h] = n / 1000; }
    const t = Object.values(pay).reduce((a, b) => a + b, 0), gun = /^\d{4}-\d\d-\d\d$/.test(q.get('g') || '') && q.get('g') <= sonGun() && q.get('g') >= V.fiyatlar.XU030.gun[0] ? q.get('g') : sonGun(), ad = (q.get('ad') || 'Arkadaşın').slice(0, 20); if (t < .9 || t > 1.1) return;
    if (oku().some((x) => x.ad === ad && x.gun === gun)) return;
    k.innerHTML = `<div class="kart davet"><div><h3>${kac(ad)} seni yarışmaya çağırıyor</h3><p style="color:var(--yazi-2);margin-top:4px">${Object.keys(pay).join(', ')} · ${gunAy(gun)} kapanışından beri ${renkli(getiri(pay, gun))}</p></div><button type="button" class="dugme ana">Tabloya ekle</button></div>`;
    $('button', k).onclick = () => { ekle(ad, pay, false, gun); history.replaceState(null, '', '#/yarisma'); PO.soru = null; yarisma(); };
  }
  // Başlangıç fiyatları, gün içi değil kapanış fiyatı olsun diye veri elde varken tazelenir.
  const bazTazele = () => { for (const x of oku()) { x.baz ||= {}; for (const k of [...Object.keys(x.pay), 'XU030', ...(x.yz || [])]) { const f = kapanis(k, x.gun); if (f) x.baz[k] = f; } } if (oku().length) depo.yaz(DEPO, liste); };
  function yarisma(yenile) { if (!yarisHazir) { yarisHazir = true; yarisOlay(); } bazTazele(); tablo(); if (!yenile) { yarisForm(); davet(); } }
  let yarisHazir = false; PO.sayfalar.yarisma = yarisma;
  function yarisOlay() {
    const f = $('#yaris-form');
    f.addEventListener('click', async (e) => {
      const c = e.target.closest('[data-cip]');
      if (c) { const k = c.dataset.cip; if (Y.sec.includes(k)) { Y.sec = Y.sec.filter((x) => x !== k); delete Y.pay[k]; } else Y.sec.push(k); const p = Math.round(100 / Math.max(Y.sec.length, 1) / 5) * 5; Y.sec.forEach((x) => { Y.pay[x] = p; }); hata = ''; yarisForm(); $(`[data-cip="${k}"]`, f).focus(); }
      if (e.target.id === 'y-paylas') {
        const x = [...oku()].reverse().find((l) => l.benim), q = new URLSearchParams({ ad: x.ad.slice(0, 20), g: x.gun, p: Object.entries(x.pay).map(([k, w]) => `${k}-${Math.round(w * 1000)}`).join('.') }), a = `${location.href.split('#')[0]}#/yarisma?${q}`;
        try { if (navigator.share && matchMedia('(pointer: coarse)').matches) await navigator.share({ title: 'Yapay Zekâyı Yen', url: a }); else { await navigator.clipboard.writeText(a); e.target.textContent = 'Bağlantı kopyalandı'; } } catch (h) { if (h.name !== 'AbortError') prompt('Bağlantıyı kopyala:', a); }
      }
    });
    f.addEventListener('input', (e) => { if (e.target.id === 'y-ad') Y.ad = e.target.value; const k = e.target.dataset.pay; if (k) { Y.pay[k] = Number(e.target.value); e.target.nextElementSibling.textContent = `%${para(Y.pay[k])}`; } });
    f.addEventListener('change', (e) => { const k = e.target.dataset.pay; if (k) { yarisForm(); $(`[data-pay="${k}"]`, f).focus(); } });
    f.addEventListener('submit', (e) => { e.preventDefault(); if (Y.sec.length !== 5) return; const ad = Y.ad.trim(); if (!ad) { hata = 'Tabloda görünecek bir ad yaz.'; yarisForm(); $('#y-ad').focus(); return; } const t = Y.sec.reduce((a, k) => a + Y.pay[k], 0); hata = ekle(ad, Object.fromEntries(Y.sec.map((k) => [k, Y.pay[k] / t])), true) ? '' : 'Tarayıcın kayda izin vermiyor; portföy sayfa kapanınca silinir.'; Y.sec = []; Y.pay = {}; yarisma(); });
    $('#tablo-yaris').addEventListener('click', (e) => { const s = e.target.closest('[data-sil]'), d = e.target.closest('[data-donem]'); if (d) { donem = d.dataset.donem; tablo(); } if (s) { liste = oku().filter((x) => String(x.no) !== s.dataset.sil); depo.yaz(DEPO, liste); yarisma(); } });
  }
})();
