/*! AGFO AI Manager 17.17.0 — Yazım Atölyesi (Content Studio). Detectors ported from AGFO Yazım Atölyesi; avoid-ai-writing engine (MIT) loads on demand. */
(function ($) {
    'use strict';
function splitSentences(t){ const n=String(t||'').replace(/\r\n/g,'\n'); return (n.match(/[^.!?…]+[.!?…]?(?:["”’']+)?/g)||[]).map(s=>s.trim()).filter(Boolean); }
const isNeg=s=>{ const x=String(s||'').toLocaleLowerCase('tr'); return /(?:ma|me)(?:dı|di|dım|dim|dık|dik|dılar|diler|mış|miş|mıştı|mişti|mıştır|miştir|mışlardı|mişlerdi|yacak|yecek|yacaktı|yecekti|malı|meli|malıydı|meliydi|sın|sin)(?!\p{L})|(?:mıyor|miyor|muyor|müyor)(?:du|dum|duk|lardı|lar|um|üm|sun|sün|uz|üz)?(?!\p{L})|(?:maz|mez)(?:dı|di|lar|ler|dım|dim|sın|sin)?(?=["”»’']*[.!?…]*["”»’']*\s*$)/u.test(x)||/(?<!\p{L})değil(?:di|dir|se|seydi|im|iz|siniz|ler|lerdi)?(?!\p{L})/u.test(x)||/(?<!\p{L})yok(?:tu|tur|muş|muştu)?(?!\p{L})/u.test(x); };
const PIVOT=/^["“«]?(ama|oysa|fakat|ancak|yine de|halbuki|lakin|gelgelelim)(?!\p{L})/iu;
const fw=s=>(String(s||'').trim().toLocaleLowerCase('tr').match(/^["“«]?(\p{L}+)/u)||[])[1]||'';
const anaRun=(ss,i)=>{ const w=fw(ss[i]); if(!w||w.length<2) return 0; let n=1,j=i-1; while(j>=0&&fw(ss[j])===w){ n++; j--; } return n; };
const STOPW=new Set(['için','gibi','daha','kadar','sonra','şimdi','bütün','onun','bunu','şeyi','şeyle','bunun','olan','oldu','olarak','değil','değildi','artık','hiçbir','kimse','çünkü']);
const stems=s=>new Set((String(s||'').toLocaleLowerCase('tr').match(/\p{L}{4,}/gu)||[]).filter(w=>!STOPW.has(w)).map(w=>w.slice(0,5)));
const negFix=(s,n)=>{ if(!n||!isNeg(s)||isNeg(n)) return false; const t=String(s).trim(), u=String(n).trim(); if(/^[—–\-"“«']/.test(t)||/^[—–\-"“«']/.test(u)) return false;
  if(/^(aksine|tam tersine|asıl|bunun yerine|oysa|yalnızca|sadece|gerçekte|aslında|onun yerine)(?!\p{L})/iu.test(u)) return true;
  const w=t.split(/\s+/).filter(Boolean).length; if(w>12) return false; const A=stems(t), B=stems(u); let sh=0; A.forEach(x=>{ if(B.has(x)) sh++; }); return sh>=1; };
const isAbsClose=s=>{ const x=String(s||'').toLowerCase(); return /(tarih|kader|mühür|çile|iktidar|beden|sonsuzluk|hakikat|özgürlük|yalnızlık|sessizlik|boşluk|ağırlık)\b/.test(x)&&/(oldu|olacaktı|dönüştü|kaldı|bağladı|tamamladı|yerleşti|kilitlendi)\b/.test(x); };
const isShortAct=s=>{ const x=String(s||'').trim(); const w=x.split(/\s+/).filter(Boolean).length; return w>1&&w<=7&&/(dı|di|du|dü|tı|ti|tu|tü)\.?$/.test(x.toLowerCase()); };
function detect(text){
  const sents=splitSentences(text), v=[]; let negRun=0, actRun=0;
  sents.forEach((s,i)=>{ const low=s.toLowerCase(), r=[];
    if(isNeg(s)){ negRun++; r.push('Olumsuz yüklem / negatif ritim'); } else negRun=0;
    if(/;/.test(s)&&(isNeg(s)||/\b(değil|yalnızca|sadece|aksine|oysa|ama)\b/.test(low))) r.push('Noktalı virgüllü parlak karşıtlık');
    if(/\b(yalnızca|sadece)\b.*\bdeğil\b/.test(low)||/\bdeğil\b\s*[,;]\s*/.test(low)) r.push('Değil/sadece/yalnızca ile düzeltme ritmi');
    if(negFix(s,sents[i+1])) r.push('Olumsuzla açıp sonraki cümlede düzeltme');
    if(PIVOT.test(s)&&i>=2&&isNeg(sents[i-1])&&isNeg(sents[i-2])) r.push('Olumsuz liste + “ama” dönüşü');
    if(anaRun(sents,i)>=3) r.push('Aynı sözcükle başlayan paralel cümle dizisi');
    if(i===sents.length-1&&isAbsClose(s)) r.push('Soyut final hükmü');
    if(isShortAct(s)) actRun++; else actRun=0;
    if(actRun>=3) r.push('Kuru eylem listesi ritmi');
    if(negRun>=2) r.push('Art arda olumsuz yüklem zinciri');
    if(/\binsan bazen\b|\bhayat\b.*\binsan\b|\bkader\b.*\binsan\b/.test(low)) r.push('Felsefi anlatıcı parantezi');
    if(r.length) v.push({index:i+1,sentence:s,reasons:r}); });
  return {count:v.length,violations:v,sentences:sents};
}
const NEGD=(function(){
  const CUE=/^["“«]?(ama|oysa|fakat|ancak|yine de|halbuki|lakin|gelgelelim|sadece|yalnızca|asıl|aslında|gerçekte|tam tersine|aksine|bunun yerine|onun yerine|hayır|mesele|tek (?:şey|gerçek)|bilakis)(?!\p{L})/iu;
  const DIALOG=/^[—–\-"“«']/;
  const words=s=>(String(s).match(/\p{L}+/gu)||[]).length;
  const lc=s=>String(s).toLocaleLowerCase('tr');
  function sentencesPos(text){ const out=[]; const re=/[^.!?…\n]+(?:[.!?…]+["”»’']*|(?=\n)|$)/g; let m, para=0, lastEnd=0;
    while((m=re.exec(text))){ const raw=m[0]; if(!raw.trim()) continue; const gap=text.slice(lastEnd,m.index); if(/\n\s*\n/.test(gap)) para++; const lead=raw.length-raw.trimStart().length; const a=m.index+lead, s=raw.trim(); out.push({s,a,b:a+s.length,para}); lastEnd=m.index+raw.length; }
    out.forEach((x,i)=>{ x.alone=(i===0||out[i-1].para!==x.para)&&(i===out.length-1||out[i+1].para!==x.para); }); return out; }
  const negWord=s=>{ const x=lc(s); return isNeg(s)||/(?<!\p{L})ne(?!\p{L})[^.!?…]*(?<!\p{L})ne(?: de)?(?!\p{L})/u.test(x)||/^["“«]?hayır(?!\p{L})/u.test(x)||/(?<!\p{L})(?:hiç(?:bir)?|asla|kimse)(?!\p{L})/u.test(x)&&isNeg(s); };
  const identity=s=>/(?<!\p{L})değil(?:di|dir|ler|lerdi)?[.!…]?["”»]?$/u.test(lc(s).trim());
  function intra(s){ const x=lc(s); const r=[];
    if(/(?<!\p{L})değil(?:di|dir)?\s*[,;—–:]\s*\S/u.test(x)) r.push('“X değil, Y” (aynı cümle)');
    if(/(?<!\p{L})(?:sadece|yalnızca|yalnız)(?!\p{L})[^.!?…]{1,80}(?<!\p{L})değil[^.!?…]*(?:aynı zamanda|ayrıca|bir de)/u.test(x)) r.push('“sadece … değil, aynı zamanda”');
    if(/\p{L}+(?:mak|mek|ması|mesi|dığı|diği|duğu|düğü|tığı|tiği|tuğu|tüğü) yerine,? [^.!?…]{2,}/u.test(x)) r.push('“X yerine Y”');
    { const m=x.match(/\p{L}+(?:dan|den|tan|ten) (?:çok|ziyade|öte) ((?:bir )?\p{L}+(?: \p{L}+)?)[.!…"”»]*$/u); if(m&&/(?:ydı|ydi|ydu|ydü|ydır|ydir|ydur|ydür|dır|dir|dur|dür|tır|tir|dı|di|du|dü|tı|ti|tu|tü)$/u.test(m[1])&&!/yor/u.test(m[1])) r.push('“X’ten çok Y”'); }
    { const m=x.match(/^(.*?(?<!\p{L})(?:sadece|yalnızca|yalnız)(?!\p{L}).*?)[,;]\s*(?:ayrıca|aynı zamanda|bir de|üstelik)(?!\p{L})/u); if(m&&isNeg(m[1])&&!/(?<!\p{L})değil/u.test(m[1])) r.push('“sadece X’mıyor, ayrıca Y”'); }
    if(isNeg(s)&&/;\s*(?:yalnızca|sadece|ama|oysa|aksine|asıl)(?!\p{L})/u.test(x)) r.push('Noktalı virgüllü karşıtlık');
    return r; }
  function stemsOf(s){ return new Set((lc(s).match(/\p{L}{4,}/gu)||[]).filter(w=>!STOPW.has(w)).map(w=>w.slice(0,5))); }
  function overlap(a,b){ const A=stemsOf(a),B=stemsOf(b); let n=0; A.forEach(x=>{ if(B.has(x)) n++; }); return n; }
  function analyze(text){
    const S=sentencesPos(text); const N=S.map(x=>!DIALOG.test(x.s)&&negWord(x.s)); const items=[]; const used=new Set();
    S.forEach((x,i)=>{ if(DIALOG.test(x.s)) return; const ir=intra(x.s); if(ir.length){ items.push({kind:'cerceve',conf:'yüksek',why:ir.join(' · '),i,j:i,a:x.a,b:x.b,text:x.s}); used.add(i); } });
    for(let i=0;i+1<S.length;i++){ if(/\?["”»]?$/.test(S[i].s)&&/^["“«]?(hayır|değil|elbette hayır)(?!\p{L})/iu.test(S[i+1].s)&&!DIALOG.test(S[i].s)){ items.push({kind:'cerceve',conf:'yüksek',why:'Retorik soru + “Hayır” düzeltmesi',i,j:i+1,a:S[i].a,b:S[i+1].b,text:S[i].s+' '+S[i+1].s}); used.add(i); used.add(i+1); N[i+1]=false; } }
    for(let i=0;i<S.length;i++){ if(!N[i]) continue; let k=i; while(k+1<S.length&&N[k+1]) k++; const nx=S[k+1];
      if(nx&&!DIALOG.test(nx.s)&&!N[k+1]){ const run=k-i+1, last=S[k]; let why='', conf='';
        if(run>=2&&CUE.test(nx.s)) { why=run+' olumsuz cümle + “'+(nx.s.match(CUE)||[''])[1]+'” dönüşü'; conf='yüksek'; }
        else if(CUE.test(nx.s)) { why='Olumsuz cümle + “'+(nx.s.match(CUE)||[''])[1]+'” ile düzeltme'; conf='yüksek'; }
        else if(/\?["”»]?$/.test(last.s)&&/^["“«]?hayır/iu.test(nx.s)) { why='Soru + “Hayır” düzeltmesi'; conf='yüksek'; }
        else if(identity(last.s)&&words(last.s)<=12) { why='Kimlik olumsuzlaması (“Bu bir X değildi.”) + asıl iddia'; conf='yüksek'; }
        else if(last.alone&&words(last.s)<=12) { why='Tek cümlelik olumsuz paragraf + düzeltme'; conf='yüksek'; }
        else if(words(last.s)<=14&&overlap(last.s,nx.s)>=1) { why='Olumsuz cümle + aynı konuda olumlu düzeltme'; conf='orta'; }
        else if(run>=2&&/(?<!\p{L})ne(?!\p{L})/u.test(lc(S[i].s))) { why='“ne … ne …” + olumlu cümle'; conf='orta'; }
        if(why){ items.push({kind:'cerceve',conf,why,i,j:k+1,a:S[i].a,b:nx.b,text:S.slice(i,k+2).map(z=>z.s).join(' ')}); for(let q=i;q<=k+1;q++) used.add(q); i=k; continue; } }
      if(k-i+1>=3){ items.push({kind:'zincir',conf:'orta',why:(k-i+1)+' olumsuz cümle art arda',i,j:k,a:S[i].a,b:S[k].b,text:S.slice(i,k+1).map(z=>z.s).join(' ')}); for(let q=i;q<=k;q++) used.add(q); i=k; continue; }
      for(let q=i;q<=k;q++) if(!used.has(q)) items.push({kind:'tekil',conf:'düşük',why:'Olumsuz yüklem',i:q,j:q,a:S[q].a,b:S[q].b,text:S[q].s});
      i=k; }
    // anafora
    for(let i=0;i<S.length;i++){ const r=anaRun(S.map(z=>z.s),i); if(r>=3&&(i+1>=S.length||fw(S[i+1].s)!==fw(S[i].s))) items.push({kind:'anafora',conf:'orta',why:r+' cümle “'+fw(S[i].s)+'” ile başlıyor',i:i-r+1,j:i,a:S[i-r+1].a,b:S[i].b,text:S.slice(i-r+1,i+1).map(z=>z.s).join(' ')}); }
    items.sort((x,y)=>x.a-y.a);
    const negN=N.filter(Boolean).length;
    return {items,sentences:S.length,neg:negN,ratio:S.length?negN/S.length:0};
  }
  return {analyze,sentencesPos};
})();

function isTurkish(t){ const w=(t.toLocaleLowerCase('tr').match(/\p{L}+/gu)||[]); if(!w.length) return true; const trc=(t.match(/[çğışöüÇĞİŞÖÜ]/g)||[]).length; const fn=w.filter(x=>/^(ve|bir|bu|için|ile|değil|da|de|ne|gibi|daha|çok|ama|o|şu|kadar|sonra|mi|mı)$/.test(x)).length; const en=w.filter(x=>/^(the|and|of|to|is|in|that|it|was|for|with|as|on)$/.test(x)).length; return (trc/w.length>0.04||fn>en); }
const TRDET=(function(){
  const W=s=>new RegExp(s,'giu');
  const CAT=[
   {id:'dolgu',ad:'Dolgu / vurgu kalıbı',sev:'high',w:3,re:[W("(?:önemle |özellikle )?(?:belirtmek|vurgulamak|altını çizmek|unutmamak|eklemek) gerek(?:ir|ir ki|mektedir)"),W("şunu (?:belirtmek|söylemek|eklemek) (?:isterim|gerekir)"),W("göz ardı edilemez|yadsınamaz|tartışmasız(?:dır)?|inkâr edilemez"),W("hiç şüphesiz|şüphesiz ki|kuşkusuz ki")],öneri:'Sil; iddiayı doğrudan söyle.'},
   {id:'sisirme',ad:'Şişirilmiş önem / övgü',sev:'high',w:3,re:[W("(?:kilit|hayati|kritik|büyük|önemli) (?:bir )?(?:rol (?:oyna|üstlen)|öneme? (?:sahip|taşı))\\p{L}*"),W("vazgeçilmez bir|paha biçilemez|eşsiz bir|benzersiz bir|olağanüstü bir|muazzam bir|büyüleyici bir|ilham verici|ufuk açıcı|çığır açan|devrim niteliğinde|oyunun kurallarını değiştir\\p{L}*"),W("dönüm noktası(?:dır|ydı|ydi)?|yeni bir çağ(?:ın)?|bir (?:simgesi|sembolü|kanıtı|göstergesi|yansıması)(?:dır|ydı|ydi|ydu|ydü)?"),W("fark yarat\\p{L}*|katkı (?:sağla|sun)\\p{L}*|köprü (?:kur|görevi gör)\\p{L}*")],öneri:'Somut ayrıntıyla değiştir ya da sil.'},
   {id:'klise_ai',ad:'Yapay zekâ klişe sözcükleri',sev:'high',w:3,re:[W("zengin bir (?:doku|miras|mozaik|yelpaze|tarih)|renkli bir mozaik|derinlemesine (?:incele|ele al|bak)\\p{L}*|çok yönlü|kapsamlı bir şekilde|bütüncül bir"),W("(?:bu|uzun|zorlu|eşsiz) bir yolculu[kğ]\\p{L}*|dünyasına (?:dal|adım at)\\p{L}*|keşfe çık\\p{L}*"),W("günümüzün? (?:hızla )?(?:değişen|gelişen) dünya\\p{L}*|her geçen gün (?:daha da )?|dijital çağ\\p{L}*"),W("(?:karmaşık|ince) (?:bir )?(?:dengeyi|denge) |nüanslı|sinerji")],öneri:'Bu sözcükler yapay zekâ metinlerinde aşırı sık; sahneye özgü sözcük seç.'},
   {id:'kapanis',ad:'Özet / kapanış kalıbı',sev:'high',w:3,re:[W("(?:^|[.!?…]\\s+)(?:sonuç olarak|özetle|kısacası|son olarak|nihayetinde|tüm bunlar göz önüne alındığında|günün sonunda)\\b")],öneri:'Kurguda özet kapanışı sil; son imgeyle bitir.'},
   {id:'bedensel',ad:'Klişe bedensel tepki',sev:'medium',w:2,re:[W("kalbi (?:hızla |deli gibi |küt küt )?(?:çarp|atı)\\p{L}*|gözleri (?:doldu|yaşardı)|içi (?:burkul|sızla|cız et)\\p{L}*|zaman (?:durdu|durmuştu|donmuş)|nefesi (?:kesil|daral)\\p{L}*|tüyleri diken diken|boğazı(?:na)? (?:düğümlen|bir yumru)\\p{L}*|yüreği (?:sıkış|ağzına)\\p{L}*|dizlerinin bağı|kanı dondu|bir ürperti")],öneri:'Karaktere özgü, sahneden doğan bir tepki yaz ya da sezdir.'},
   {id:'baglac',ad:'Yapay bağlaç zinciri',sev:'medium',w:1.5,re:[W("(?:^|[.!?…]\\s+)(?:ayrıca|bunun yanı sıra|öte yandan|dahası|üstelik|nitekim|bununla birlikte|buna ek olarak|bilakis|mamafih|keza|aynı şekilde)\\b")],öneri:'Geçişi sil; cümleler arası bağ anlamdan gelsin.'},
   {id:'pekistirici',ad:'Pekiştirici / dolgu zarf',sev:'low',w:0.6,re:[W("\\b(?:gerçekten|oldukça|son derece|inanılmaz(?: derecede)?|kesinlikle|tamamen|adeta|resmen|bir hayli|fazlasıyla)\\b")],öneri:'Çoğunu sil; cümle eksilmiyorsa fazladır.'},
   {id:'ceviri',ad:'Çeviri / dublaj Türkçesi',sev:'medium',w:1.2,re:[W("\\b(?:sahip ol(?:mak|du|an|duğu|abil)\\p{L}*|sahipti[rk]?|gerçekleştir(?:il)?\\p{L}*|bir parçası olarak|açısından bakıldığında|bağlamında|tarafından (?:\\p{L}+ )?(?:yapıl|ele alın|gerçekleştiril)\\p{L}*|anlamına gel\\p{L}*|aslında|temelde|bir şekilde)\\b")],öneri:'Türkçenin doğal deyişiyle yeniden kur.'},
   {id:'resmi',ad:'Resmî / akademik çekim',sev:'medium',w:1.2,re:[W("\\p{L}+(?:ılmakta|ilmekte|ulmakta|ülmekte|makta|mekte)(?:dır|dir|dur|dür)\\b")],öneri:'Kurguda “-mektedir” çekimini sade geçmiş/geniş zamanla değiştir.'},
   {id:'sorucevap',ad:'Retorik soru–cevap',sev:'medium',w:1.5,re:[W("(?:peki|acaba|ya) [^.!?…]{3,80}\\?\\s+[^.!?…]{1,60}[.!]"),W("(?:neden|nasıl|ne) mi\\?")],öneri:'Soruyu kaldır, cevabı sahnede göster.'}
  ];
  const lc=s=>s.toLocaleLowerCase('tr');
  function sentences(t){ return (t.replace(/\s+/g,' ').match(/[^.!?…]+[.!?…]+["”»']?|[^.!?…]+$/g)||[]).map(s=>s.trim()).filter(Boolean); }
  function analyzeText(text){
    const t=String(text||''); const words=(t.match(/\p{L}[\p{L}'’]*/gu)||[]).length||1; const issues=[]; let pts=0; const per={};
    CAT.forEach(c=>{ c.re.forEach(re=>{ re.lastIndex=0; let m; while((m=re.exec(t))){ const s=m[0].trim().replace(/^[.!?…]\s*/,''); if(!s){ re.lastIndex++; continue; } per[c.id]=(per[c.id]||0)+1; const n=per[c.id]; const w=c.w*(n>4?0.4:1); pts+=w; if(n<=12) issues.push({type:c.ad,cat:c.id,severity:c.sev,text:s.slice(0,140),suggestion:c.öneri,index:m.index}); } }); });
    // yapısal ölçüler
    const S=sentences(t), L=S.map(s=>(s.match(/\p{L}+/gu)||[]).length).filter(n=>n>0); const metrics={sözcük:words,cümle:L.length};
    if(L.length>=8){ const mu=L.reduce((a,b)=>a+b,0)/L.length, sd=Math.sqrt(L.reduce((a,b)=>a+(b-mu)**2,0)/L.length), cv=sd/mu; metrics['cümle uzunluğu çeşitliliği (CV)']=cv.toFixed(2); metrics['ortalama cümle']=mu.toFixed(1)+' sözcük';
      if(cv<0.38){ const w=(0.38-cv)*30; pts+=w; issues.push({type:'Tekdüze cümle ritmi',cat:'ritim',severity:cv<0.28?'high':'medium',text:'Cümle uzunlukları birbirine çok yakın (CV '+cv.toFixed(2)+').',suggestion:'Kısa ve uzun cümleleri karıştır; bazılarını böl, bazılarını birleştir.'}); } }
    const dash=(t.replace(/^[ \t]*[—–-][ \t]*/gm,'').match(/[—–]/g)||[]).length, dr=dash*100/words; metrics['tire / 100 sözcük']=dr.toFixed(2); if(dr>0.8){ pts+=Math.min(8,(dr-0.8)*5); issues.push({type:'Uzun tire yoğunluğu',cat:'tire',severity:'medium',text:dash+' uzun tire ('+dr.toFixed(1)+' / 100 sözcük).',suggestion:'Tireleri virgül, nokta ya da parantezle değiştir.'}); }
    const tri=(t.match(/\p{L}+(?: \p{L}+)?, \p{L}+(?: \p{L}+)?(?:,| ve| ile) \p{L}+(?: \p{L}+)?(?:, | ve )\p{L}+/gu)||[]).length+(t.match(/\p{L}+(?: \p{L}+)?, \p{L}+(?: \p{L}+)? ve \p{L}+/gu)||[]).length*0.5, trr=tri*1000/words; metrics['üçleme / 1000 sözcük']=trr.toFixed(1); if(trr>6){ pts+=Math.min(8,(trr-6)*0.8); issues.push({type:'Üçleme / liste ritmi',cat:'uclu',severity:'medium',text:'Sık “A, B ve C” dizileri ('+trr.toFixed(1)+' / 1000 sözcük).',suggestion:'Üçlüyü ikiye indir ya da cümleyi böl.'}); }
    if(typeof NEGD!=='undefined'){ const R=NEGD.analyze(t); const fr=R.items.filter(x=>x.kind==='cerceve'), an=R.items.filter(x=>x.kind==='anafora'), ch=R.items.filter(x=>x.kind==='zincir');
      fr.forEach((x,k)=>{ pts+=(x.conf==='yüksek'?5:3)*(k>5?0.5:1); if(k<12) issues.push({type:'Kontrast çerçevesi (olumsuzla açıp düzeltme)',cat:'cerceve',severity:x.conf==='yüksek'?'high':'medium',text:x.why+' — '+x.text.slice(0,120),suggestion:'Olumsuz ya da yanlış çerçeveyi kaldır; asıl iddiayı doğrudan, olumlu kur.'}); });
      an.forEach(x=>{ pts+=3; issues.push({type:'Paralel cümle dizisi (anafora)',cat:'anafora',severity:'medium',text:x.why+' — '+x.text.slice(0,100),suggestion:'Diziyi bir cümlede birleştir ya da örnekleri ikiye indir.'}); });
      ch.forEach(x=>{ pts+=2; issues.push({type:'Olumsuz yüklem zinciri',cat:'olumsuz',severity:'medium',text:x.why+' — '+x.text.slice(0,100),suggestion:'Yokluğu, orada kalan nesne, ışık veya ses üzerinden sezdir.'}); });
      metrics['kontrast çerçevesi']=fr.length; metrics['olumsuz cümle oranı']='%'+Math.round(R.ratio*100); }
    const paras=t.split(/\n\s*\n/).map(p=>p.trim()).filter(Boolean); const shortP=paras.filter(p=>(p.match(/\p{L}+/gu)||[]).length<=6&&!/^["“«—–-]/.test(p)).length; if(paras.length>=5&&shortP/paras.length>0.2){ pts+=4; issues.push({type:'Tek satırlık dramatik paragraflar',cat:'tekli',severity:'medium',text:shortP+' / '+paras.length+' paragraf çok kısa.',suggestion:'Vurucu tek cümleleri komşu paragrafa göm.'}); }
    const score=Math.max(0,Math.min(100,Math.round(pts*100/Math.max(words,120)*2.2)));
    const hi=issues.filter(x=>x.severity==='high').length; let label=score>=60?'Belirgin yapay zekâ izi':score>=35?'Bazı yapay zekâ kalıpları':score>=15?'Hafif iz':'Doğal görünüyor'; if(hi&&score<35&&words<150) label=hi+' yüksek önemde kalıp var'+(words<120?' (kısa metin, skor düşük çıkar)':'');
    return {score,label,issues,metrics,lang:'tr'};
  }
  return {analyzeText,CAT};
})();

    /* ===================================================================== UI */
    var W = window.agfoWorkshop || {};
    var S = function () { return window.agfoContentStudio || null; };
    var activeTab = 'edit';
    var mode = 'OTO';
    var chat = [];
    var lastAudit = null;
    var prevResults = [];
    var LS_KEY = 'agfoWorkshopPrefs';
    var esc = function (s) { return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]; }); };

    function prefs(v) {
        try {
            if (v) { localStorage.setItem(LS_KEY, JSON.stringify(v)); return v; }
            return JSON.parse(localStorage.getItem(LS_KEY) || '{}') || {};
        } catch (e) { return {}; }
    }
    function savePrefs() {
        prefs({
            tab: activeTab, mode: mode,
            kind: $('#agfo-cw-kind').val(), author: $('#agfo-cw-author').val(),
            presets: $('#agfo-cw-presets input:checked').map(function () { return this.value; }).get(),
            category: $('#agfo-cw-category').val(), focus: $('#agfo-cw-focus').val(),
            anti: $('#agfo-cw-anti').prop('checked'), preclean: $('#agfo-cw-preclean').prop('checked'), autofix: $('#agfo-cw-autofix').prop('checked'),
            hard: $('#agfo-cw-fact-hard').val()
        });
    }

    window.agfoWorkshopActive = function () { return activeTab !== 'edit'; };
    window.agfoWorkshopShowEdit = function () { if (activeTab !== 'edit') showTab('edit'); };

    function post(action, data) {
        var cfg = window.agfoClassicContent || {};
        return $.ajax({ url: cfg.ajaxUrl, method: 'POST', dataType: 'json', timeout: 300000, data: $.extend({ action: action, nonce: cfg.nonce }, data || {}) });
    }
    function failMsg(xhr) {
        if (xhr && xhr.responseJSON && xhr.responseJSON.data && xhr.responseJSON.data.message) return xhr.responseJSON.data.message;
        if (xhr && xhr.statusText === 'timeout') return 'Zaman aşımı.';
        return 'İşlem başarısız.';
    }
    function status(t, s) { if (S()) S().setStatus(t, s || 'idle'); }
    function busy(b) {
        if (S()) S().setBusy(b);
        $('.agfo-cw-panel :input, #agfo-cw-chat :input, .agfo-cw-tab').prop('disabled', b);
        if (!b) syncSubmit();
    }
    function lang() { return $('#agfo-classic-content-language').val() || 'Türkçe'; }
    function sourceHtml() { return $('#agfo-classic-content-source').val() || ''; }
    function resultHtml() { return S() ? S().currentResultHtml() : ''; }
    function targetHtml() { var r = resultHtml(); return $.trim($('<div>').html(r).text()) ? r : sourceHtml(); }
    function plain(html) { var d = document.createElement('div'); d.innerHTML = String(html || '').replace(/<\/(p|h[1-6]|li|blockquote|div)>/gi, '</$1>\n\n').replace(/<br\s*\/?>/gi, '\n'); return (d.textContent || '').replace(/ /g, ' ').replace(/\n{3,}/g, '\n\n').trim(); }
    function words(html) { var t = plain(html); return t ? t.split(/\s+/).length : 0; }
    function setResult(html, data) {
        var cur = resultHtml();
        if (cur && $.trim($('<div>').html(cur).text())) { prevResults.push(cur); if (prevResults.length > 10) prevResults.shift(); }
        if (S()) S().setResult(html, data);
        $('#agfo-cw-prev').prop('disabled', prevResults.length === 0);
    }
    function authorLabel() {
        if (activeTab !== 'style' && !$('#agfo-cw-author').val()) return '';
        var k = $('#agfo-cw-kind').val();
        if (k === 'author') return $('#agfo-cw-author option:selected').text() || '';
        if (k === 'custom') return 'Özel üslup';
        return $('#agfo-cw-presets input:checked').map(function () { return $(this).parent().text().trim(); }).get().join(' + ');
    }

    /* ---- split long HTML at top-level blocks, preferring headings */
    function splitHtml(html, maxWords) {
        var box = document.createElement('div'); box.innerHTML = html;
        var parts = [], cur = '', n = 0;
        Array.prototype.forEach.call(box.childNodes, function (node) {
            var h = node.nodeType === 1 ? node.outerHTML : (node.nodeType === 3 ? node.textContent : '');
            if (!h || !$.trim(h)) { cur += h || ''; return; }
            var w = words(h);
            var heading = node.nodeType === 1 && /^H[1-4]$/.test(node.tagName);
            if (n > 0 && (n + w > maxWords || (heading && n > maxWords * 0.6))) { parts.push(cur); cur = ''; n = 0; }
            cur += h; n += w;
        });
        if ($.trim(cur)) parts.push(cur);
        return parts.length ? parts : [html];
    }

    function runChunked(base, html, label, done) {
        var parts = words(html) > 2600 ? splitHtml(html, 2200) : [html];
        var out = [], i = 0, truncated = false, meta = null;
        function next() {
            if (i >= parts.length) { done(out.join('\n'), meta, truncated, parts.length); return; }
            status(label + (parts.length > 1 ? ' (' + (i + 1) + '/' + parts.length + ')' : '') + '…', 'working');
            post('agfo_ai_workshop_run', $.extend({}, base, { source_html: parts[i] })).done(function (r) {
                if (!r || !r.success) { status((r && r.data && r.data.message) || 'İşlem başarısız.', 'failed'); busy(false); return; }
                out.push(r.data.html); meta = r.data; if (r.data.truncated) truncated = true; i++; next();
            }).fail(function (xhr) { status(failMsg(xhr), 'failed'); busy(false); });
        }
        next();
    }

    function finish(html, data, truncated, parts, label, srcHtml) {
        var meta = $.extend({}, data || {}, { input_words: words(srcHtml), output_words: words(html), truncated: truncated });
        setResult(html, meta);
        status(truncated ? 'Sonuç uzunluk sınırına takıldı; bir bölüm eksik olabilir.' : (label + ' hazır.' + (parts > 1 ? ' ' + parts + ' bölümde işlendi.' : '')), truncated ? 'failed' : 'complete');
    }

    /* ---- humanize */
    function runMode(m, src, after) {
        var label = (W.modes && W.modes[m] ? W.modes[m].name : m);
        runChunked({ op: 'mode', mode: m, language: lang() }, src, label, function (html, data, tr, parts) {
            if (after) { after(html, data, tr, parts); return; }
            finish(html, data, tr, parts, label, src); busy(false);
        });
    }

    /* ---- style */
    function styleBase() {
        var kind = $('#agfo-cw-kind').val();
        var b = {
            op: 'style', kind: kind, language: lang(),
            category: $('#agfo-cw-category').val(), focus: $('#agfo-cw-focus').val(),
            context: $('#agfo-cw-context').val() || '', extra: $('#agfo-cw-extra').val() || '',
            anti: $('#agfo-cw-anti').prop('checked') ? 1 : 0
        };
        if (kind === 'author') { b.author = $('#agfo-cw-author').val(); if ($('#agfo-cw-ref').data('dirty')) b.ref = $('#agfo-cw-ref').val(); }
        else { b.presets = $('#agfo-cw-presets input:checked').map(function () { return this.value; }).get(); b.custom_style = $('#agfo-cw-custom').val() || ''; }
        return b;
    }
    function runStyle(src) {
        var base = styleBase(), label = authorLabel() || 'Üslup';
        if (base.kind === 'author' && !base.author) { status('Bir yazar seçin.', 'failed'); busy(false); return; }
        if ((base.kind === 'preset' || base.kind === 'multi') && !base.presets.length) { status('En az bir preset seçin.', 'failed'); busy(false); return; }
        if (base.kind === 'custom' && !$.trim(base.custom_style)) { status('Üslup tanımını yazın.', 'failed'); busy(false); return; }
        var go = function (input) {
            runChunked(base, input, label + ' üslubu', function (html, data, tr, parts) {
                if ($('#agfo-cw-autofix').prop('checked')) {
                    var a = detect(plain(html));
                    if (a.count) { finish(html, data, tr, parts, label, src); repair(html, a, true); return; }
                }
                finish(html, data, tr, parts, label + ' üslubu', src); busy(false);
            });
        };
        if ($('#agfo-cw-preclean').prop('checked')) { runMode('KUPKURU', src, function (clean) { go(clean); }); } else { go(src); }
    }

    /* ---- audits (browser) */
    function showFindings(html) { $('#agfo-cw-findings').html(html).prop('hidden', false); }
    function auditStyle() {
        var t = plain(targetHtml()); if (!t) { status('Metin yok.', 'failed'); return; }
        var a = detect(t); lastAudit = a;
        var h = '<div class="agfo-cw-sum ' + (a.count ? 'is-warn' : 'is-ok') + '"><strong>' + (a.count ? a.count + ' tarz dışı kalıp' : 'Tarz dışı kalıp yok') + '</strong> · ' + a.sentences.length + ' cümle</div>';
        a.violations.forEach(function (v) { h += '<div class="agfo-cw-item"><b>#' + v.index + '</b> <span>' + esc(v.reasons.join(' · ')) + '</span><p>' + esc(v.sentence) + '</p></div>'; });
        showFindings(h); $('#agfo-cw-fix').prop('disabled', !a.count);
        status(a.count ? a.count + ' kalıp bulundu.' : 'Temiz.', a.count ? 'failed' : 'complete');
    }
    function auditNeg() {
        var t = plain(targetHtml()); if (!t) { status('Metin yok.', 'failed'); return; }
        var R = NEGD.analyze(t), sents = splitSentences(t);
        var kinds = { cerceve: 'Kontrast çerçevesi', zincir: 'Olumsuz zincir', anafora: 'Paralel dizi', tekil: 'Olumsuz yüklem' };
        var h = '<div class="agfo-cw-sum ' + (R.items.length ? 'is-warn' : 'is-ok') + '"><strong>' + R.items.length + ' işaret</strong> · olumsuz cümle oranı %' + Math.round(R.ratio * 100) + ' · ' + R.sentences + ' cümle</div>';
        R.items.forEach(function (x) { h += '<div class="agfo-cw-item conf-' + esc(x.conf) + '"><b>' + esc(kinds[x.kind] || x.kind) + '</b> <span>' + esc(x.why) + ' · ' + esc(x.conf) + '</span><p>' + esc(x.text) + '</p></div>'; });
        showFindings(h);
        lastAudit = { count: R.items.filter(function (x) { return x.kind !== 'tekil'; }).length, sentences: sents, violations: R.items.filter(function (x) { return x.kind !== 'tekil'; }).map(function (x, k) { return { index: x.i + 1, sentence: x.text, reasons: [x.why] }; }) };
        $('#agfo-cw-fix').prop('disabled', !lastAudit.count);
        status(R.items.length + ' işaret.', R.items.length ? 'failed' : 'complete');
    }
    var detP = null;
    function loadDetector() {
        if (!detP) detP = new Promise(function (res, rej) {
            if (typeof window.AIDetector !== 'undefined') return res(window.AIDetector);
            var s = document.createElement('script'); s.src = W.detector;
            s.onload = function () { try { res(window.AIDetector || AIDetector); } catch (e) { rej(e); } }; // eslint-disable-line no-undef
            s.onerror = function () { detP = null; rej(new Error('Dedektör yüklenemedi.')); };
            document.head.appendChild(s);
        });
        return detP;
    }
    function auditAi() {
        var t = plain(targetHtml()); if (!t) { status('Metin yok.', 'failed'); return; }
        var render = function (r) {
            var groups = {}; (r.issues || []).forEach(function (i) { (groups[i.type] = groups[i.type] || []).push(i); });
            var sevL = { critical: 'kritik', high: 'yüksek', medium: 'orta', low: 'düşük' };
            var h = '<div class="agfo-cw-score"><b>' + Math.round(r.score || 0) + '</b><span>/ 100 · ' + esc(r.label || '') + '</span><i style="width:' + Math.max(0, Math.min(100, r.score || 0)) + '%"></i></div>';
            if (r.metrics) h += '<div class="agfo-cw-metrics">' + Object.keys(r.metrics).map(function (k) { return esc(k) + ': <b>' + esc(r.metrics[k]) + '</b>'; }).join(' · ') + '</div>';
            Object.keys(groups).forEach(function (k) { var L = groups[k]; h += '<div class="agfo-cw-item sev-' + esc(L[0].severity) + '"><b>' + esc(k) + ' · ' + L.length + '</b> <span>' + esc(sevL[L[0].severity] || L[0].severity || '') + '</span>' + L.slice(0, 6).map(function (i) { return '<p>“' + esc(String(i.text || '').slice(0, 140)) + '”' + (i.suggestion ? ' → ' + esc(i.suggestion) : '') + '</p>'; }).join('') + '</div>'; });
            if (!(r.issues || []).length) h += '<div class="agfo-cw-sum is-ok">İşaret yok.</div>';
            h += '<div class="agfo-cw-metrics">' + (r.lang === 'tr' ? 'Türkçe kalıp kataloğu (AGFO)' : 'avoid-ai-writing (MIT)') + '</div>';
            showFindings(h); status('AI kalıp skoru: ' + Math.round(r.score || 0) + '.', 'complete');
        };
        if (isTurkish(t)) { render(TRDET.analyzeText(t)); return; }
        status('Dedektör yükleniyor…', 'working');
        loadDetector().then(function (A) { var r = A.analyzeText(t); r.lang = 'en'; render(r); }).catch(function (e) { status(e.message, 'failed'); });
    }
    /* ---- claim verification (17.18.0) */
    var VERD = {
        yanlis: ['Yanlış', 'bad'], olanaksiz: ['Olanaksız', 'bad'], zorlama: ['Zorlama', 'mid'],
        dogrulanamaz: ['Doğrulanamadı', 'mid'], gelisebilir: ['Ufukta mümkün', 'ok'], dogru: ['Doğru', 'good']
    };
    var ORDER = ['yanlis', 'olanaksiz', 'zorlama', 'dogrulanamaz', 'gelisebilir', 'dogru'];
    var claims = [];
    var claimFilter = '';
    function norm(t) { return String(t || '').replace(/[“”«»"’‘']/g, '').replace(/\s+/g, ' ').trim().toLocaleLowerCase('tr'); }
    function ensureResult() {
        if (!$.trim($('#agfo-classic-content-result').text())) {
            var src = sourceHtml();
            if (S()) S().setResult(src, { input_words: words(src), output_words: words(src) });
        }
    }
    function blockFor(quote) {
        var q = norm(quote); if (!q) return null;
        var probe = q.slice(0, 60), found = null;
        $('#agfo-classic-content-result').find('p,li,h1,h2,h3,h4,blockquote,td').each(function () {
            if ($(this).find('p,li').length) return;
            var t = norm(this.textContent);
            if (t.indexOf(probe) > -1 || (q.length > 30 && t.indexOf(q.slice(-40)) > -1)) { found = this; return false; }
        });
        return found;
    }
    function showInText(k) {
        var el = blockFor(claims[k].alinti);
        if (!el) { status('İfade metinde bulunamadı; metin değişmiş olabilir.', 'failed'); return; }
        $('#agfo-classic-content-result .agfo-cw-flash').removeClass('agfo-cw-flash');
        $(el).addClass('agfo-cw-flash');
        el.scrollIntoView({ behavior: 'smooth', block: 'center' });
        window.setTimeout(function () { $(el).removeClass('agfo-cw-flash'); }, 4000);
    }
    function applyClaim(k) {
        var c = claims[k], el = blockFor(c.alinti);
        if (!el) { status('İfade metinde bulunamadı; metin değişmiş olabilir.', 'failed'); return; }
        busy(true); status('Öneri uygulanıyor…', 'working');
        post('agfo_ai_workshop_run', { op: 'fix_claim', language: lang(), source_html: el.outerHTML, quote: c.alinti, problem: c.aciklama, suggestion: c.oneri }).done(function (r) {
            if (!r || !r.success || !r.data.html) { status((r && r.data && r.data.message) || 'Uygulanamadı.', 'failed'); return; }
            var before = resultHtml();
            prevResults.push(before); if (prevResults.length > 10) prevResults.shift(); $('#agfo-cw-prev').prop('disabled', false);
            $(el).replaceWith($(r.data.html));
            var after = resultHtml();
            if (S()) S().setResult(after, { output_words: words(after) });
            c.applied = true; renderClaims();
            status('Öneri metne uygulandı.', 'complete');
        }).fail(function (xhr) { status(failMsg(xhr), 'failed'); }).always(function () { busy(false); });
    }
    function renderClaims() {
        var $box = $('#agfo-cw-claims').empty();
        claims.forEach(function (c, k) {
            if (claimFilter && c.hukum !== claimFilter) return;
            var v = VERD[c.hukum] || VERD.dogrulanamaz;
            var $c = $('<div>', { 'class': 'agfo-cw-claim lvl-' + v[1] });
            $c.append($('<div>', { 'class': 'agfo-cw-claim-head' })
                .append($('<span>', { 'class': 'agfo-cw-badge lvl-' + v[1], text: v[0] }))
                .append($('<span>', { 'class': 'agfo-cw-claim-meta', text: [c.alan, 'güven ' + c.guven].filter(Boolean).join(' · ') })));
            $c.append($('<blockquote>', { text: c.alinti }));
            if (c.aciklama) $c.append($('<p>', { text: c.aciklama }));
            if (c.gercek_veriler && c.hukum !== 'dogru') $c.append($('<p>').append($('<strong>', { text: 'Doğrusu: ' })).append(document.createTextNode(c.gercek_veriler)));
            if (c.oneri && c.hukum !== 'dogru') $c.append($('<p>').append($('<strong>', { text: 'Öneri: ' })).append(document.createTextNode(c.oneri)));
            if (c.kaynaklar && c.kaynaklar.length) {
                var $s = $('<p>', { 'class': 'agfo-cw-sources' }).append($('<strong>', { text: 'Kaynak: ' }));
                c.kaynaklar.forEach(function (src, n) { if (n) $s.append(document.createTextNode(' · ')); $s.append($('<a>', { href: src.url, target: '_blank', rel: 'noopener noreferrer', text: src.host || src.title || src.url, title: src.title || src.url })); });
                $c.append($s);
            }
            var $a = $('<div>', { 'class': 'agfo-cw-claim-actions' });
            $a.append($('<button>', { type: 'button', 'class': 'button button-small', text: 'Metinde göster' }).on('click', function () { showInText(k); }));
            if (c.oneri && c.hukum !== 'dogru') {
                $a.append(c.applied ? $('<span>', { 'class': 'agfo-cw-done', text: 'Uygulandı' }) : $('<button>', { type: 'button', 'class': 'button button-small button-primary', text: 'Öneriyi uygula' }).on('click', function () { applyClaim(k); }));
            }
            $c.append($a);
            $box.append($c);
        });
        $('.agfo-cw-filter').removeClass('is-on').filter('[data-f="' + claimFilter + '"]').addClass('is-on');
    }
    function verify() {
        if (!plain(targetHtml())) { status('Metin yok.', 'failed'); return; }
        ensureResult();
        var web = $('#agfo-cw-verify-web').prop('checked') && W.web;
        busy(true); status(web ? 'İddialar web kaynaklarıyla doğrulanıyor…' : 'İddialar doğrulanıyor…', 'working');
        showFindings('<div class="agfo-cw-sum">' + (web ? 'İddialar ayıklanıyor ve web’de kontrol ediliyor. Bu bir iki dakika sürebilir.' : 'İddialar ayıklanıyor ve değerlendiriliyor…') + '</div>');
        post('agfo_ai_workshop_run', { op: 'verify', source_html: resultHtml(), language: lang(), web: web ? 1 : 0, year: $('#agfo-cw-fact-year').val() || '', hardness: $('#agfo-cw-fact-hard').val(), note: $('#agfo-cw-fact-note').val() || '' }).done(function (r) {
            if (!r || !r.success) { status((r && r.data && r.data.message) || 'Doğrulama başarısız.', 'failed'); showFindings(''); $('#agfo-cw-findings').prop('hidden', true); return; }
            var d = r.data; claims = (d.report.iddialar || []).slice().sort(function (a, b) { return ORDER.indexOf(a.hukum) - ORDER.indexOf(b.hukum); }); claimFilter = '';
            var h = '<div class="agfo-cw-scorecard lvl-' + esc(d.level) + '">';
            h += '<div class="agfo-cw-scorenum">' + (d.score == null ? '–' : esc(d.score)) + '<small>/100</small></div>';
            h += '<div class="agfo-cw-scoretext"><strong>' + esc(d.label) + '</strong><span>' + claims.length + ' iddia · ' + Math.round((d.elapsed_ms || 0) / 1000) + ' sn · ' + (d.web ? 'web kaynaklarıyla doğrulandı' : (d.web_wanted ? 'web kullanılamadı; model bilgisiyle' : 'model bilgisiyle')) + '</span>';
            if (d.score != null) h += '<i class="agfo-cw-bar"><b style="width:' + Math.max(2, Math.min(100, d.score)) + '%"></b></i>';
            h += '</div></div>';
            if (d.report.ozet) h += '<p class="agfo-cw-ozet">' + esc(d.report.ozet) + '</p>';
            h += '<div class="agfo-cw-filters"><button type="button" class="agfo-cw-filter is-on" data-f="">Tümü ' + claims.length + '</button>';
            ORDER.forEach(function (k) { var n = (d.counts || {})[k] || 0; if (n) h += '<button type="button" class="agfo-cw-filter lvl-' + VERD[k][1] + '" data-f="' + k + '">' + VERD[k][0] + ' ' + n + '</button>'; });
            h += '</div><div id="agfo-cw-claims"></div>';
            showFindings(h); renderClaims();
            var bad = ((d.counts || {}).yanlis || 0) + ((d.counts || {}).olanaksiz || 0);
            status(d.score == null ? 'Denetlenecek iddia bulunmadı.' : ('Güvenilirlik ' + d.score + '/100 · ' + d.label + (bad ? ' · ' + bad + ' yanlış iddia' : '')), bad ? 'failed' : 'complete');
        }).fail(function (xhr) { status(failMsg(xhr), 'failed'); }).always(function () { busy(false); });
    }

    /* ---- AI repairs */
    function repair(html, audit, automatic) {
        busy(true);
        status((automatic ? 'Otomatik onarım' : 'Onarım') + ': ' + audit.count + ' kalıp…', 'working');
        post('agfo_ai_workshop_run', { op: 'fix', source_html: html, language: lang(), author_label: authorLabel(), violations: JSON.stringify(audit.violations.slice(0, 80)) }).done(function (r) {
            if (!r || !r.success) { status((r && r.data && r.data.message) || 'Onarım başarısız.', 'failed'); return; }
            setResult(r.data.html, r.data);
            var left = detect(plain(r.data.html)).count;
            status(left ? 'Onarıldı; ' + left + ' olası kalıp kaldı.' : 'Tarz dışı kalıplar temizlendi.', left ? 'failed' : 'complete');
        }).fail(function (xhr) { status(failMsg(xhr), 'failed'); }).always(function () { busy(false); });
    }
    function sentenceFix() {
        var html = targetHtml(), sents = splitSentences(plain(html)), raw = $('#agfo-cw-nums').val() || '';
        var all = /^(evet|tamam|uygula|hepsi|tümü|tumu|all)$/i.test($.trim(raw));
        var nums = [];
        if (all) { nums = (lastAudit && lastAudit.violations.length ? lastAudit.violations.map(function (v) { return v.index; }) : sents.map(function (_, i) { return i + 1; })); }
        else { raw.split(/[^0-9]+/).forEach(function (p) { var n = parseInt(p, 10); if (n >= 1 && n <= sents.length && nums.indexOf(n) < 0) nums.push(n); }); }
        if (!nums.length) { status('Cümle numarası girin.', 'failed'); return; }
        busy(true); status(nums.length + ' cümle düzeltiliyor…', 'working');
        post('agfo_ai_workshop_run', { op: 'sentences', source_html: html, language: lang(), author_label: authorLabel(), sentences: JSON.stringify(nums.map(function (n) { return { n: n, s: sents[n - 1] }; })) }).done(function (r) {
            if (!r || !r.success) { status((r && r.data && r.data.message) || 'Düzeltme başarısız.', 'failed'); return; }
            setResult(r.data.html, r.data); status(nums.length + ' cümle düzeltildi.', 'complete');
        }).fail(function (xhr) { status(failMsg(xhr), 'failed'); }).always(function () { busy(false); });
    }

    /* ---- chat */
    function renderChat(live) {
        var $log = $('#agfo-cw-chatlog').empty();
        chat.forEach(function (m, i) {
            var $b = $('<div>', { 'class': 'agfo-cw-bub ' + (m.role === 'user' ? 'u' : 'a') }).text(m.content);
            if (m.html) $b.append($('<button>', { type: 'button', 'class': 'button button-small', text: 'Sonuca uygula' }).on('click', function () { setResult(m.html, { output_words: words(m.html) }); status('Revizyon sonuca uygulandı.', 'complete'); }));
            $log.append($b);
        });
        if (live) $log.append($('<div>', { 'class': 'agfo-cw-bub a' }).text(live));
        $log.scrollTop($log[0] ? $log[0].scrollHeight : 0);
    }
    function sendChat() {
        var msg = $.trim($('#agfo-cw-chatin').val() || ''); if (!msg) return;
        var cur = targetHtml(); if (!plain(cur)) { status('Önce düzenlenecek bir metin gerekli.', 'failed'); return; }
        chat.push({ role: 'user', content: msg }); renderChat('Yazıyor…'); busy(true);
        post('agfo_ai_workshop_run', { op: 'chat', language: lang(), current_html: cur, messages: JSON.stringify(chat.map(function (m) { return { role: m.role, content: m.content }; })) }).done(function (r) {
            if (!r || !r.success) { chat.pop(); renderChat(); status((r && r.data && r.data.message) || 'Sohbet başarısız.', 'failed'); return; }
            if (r.data.kind === 'answer') { chat.push({ role: 'assistant', content: r.data.text }); }
            else { setResult(r.data.html, r.data); chat.push({ role: 'assistant', content: 'Revize edildi (' + (r.data.output_words || 0) + ' kelime).', html: r.data.html }); }
            $('#agfo-cw-chatin').val(''); renderChat(); status(r.data.kind === 'answer' ? 'Yanıt hazır.' : 'Revizyon sonuca yazıldı.', 'complete');
        }).fail(function (xhr) { chat.pop(); renderChat(); status(failMsg(xhr), 'failed'); }).always(function () { busy(false); });
    }

    /* ---- references */
    function loadRef() {
        var key = $('#agfo-cw-author').val(); $('#agfo-cw-ref').val('').data('dirty', false); $('#agfo-cw-ref-meta').text('');
        $('#agfo-cw-author-del').prop('hidden', (W.custom || []).indexOf(key) < 0);
        if (!key) return;
        post('agfo_ai_workshop_ref', { author: key }).done(function (r) {
            if (!r || !r.success) return;
            $('#agfo-cw-ref').val(r.data.text).data('dirty', false);
            $('#agfo-cw-ref-meta').text((r.data.chars || 0).toLocaleString('tr-TR') + ' karakter · ' + ({ saved: 'kaydedilmiş', bundled: 'gömülü', empty: 'boş' }[r.data.source] || ''));
            $('#agfo-cw-ref-reset').prop('hidden', !(r.data.source === 'saved' && r.data.bundled));
        });
    }
    function refAction(action, extra) {
        busy(true);
        post('agfo_ai_workshop_save_ref', $.extend({ 'do': action, author: $('#agfo-cw-author').val() }, extra || {})).done(function (r) {
            if (!r || !r.success) { status((r && r.data && r.data.message) || 'Kaydedilemedi.', 'failed'); return; }
            W.authors = r.data.authors; W.custom = r.data.custom; fillAuthors(r.data.key);
            loadRef(); status({ add: 'Yazar eklendi.', save: 'Referans kaydedildi.', reset: 'Gömülü referansa dönüldü.', 'delete': 'Yazar silindi.' }[action] || 'Tamam.', 'complete');
        }).fail(function (xhr) { status(failMsg(xhr), 'failed'); }).always(function () { busy(false); });
    }
    function fillAuthors(sel) {
        var $a = $('#agfo-cw-author').empty();
        Object.keys(W.authors || {}).forEach(function (k) { $a.append($('<option>', { value: k, text: W.authors[k] })); });
        if (sel && W.authors && W.authors[sel]) $a.val(sel);
    }

    /* ---- tabs and submit */
    function syncSubmit() {
        var $b = $('#agfo-classic-content-submit');
        if (activeTab === 'edit') { $b.prop('hidden', false); return; }
        $b.prop('hidden', activeTab === 'audit').text(activeTab === 'humanize' ? 'İnsanlaştır' : 'Üslubu uygula');
    }
    function showTab(tab) {
        activeTab = tab;
        $('.agfo-cw-tab').removeClass('is-active').attr('aria-selected', 'false').filter('[data-tab="' + tab + '"]').addClass('is-active').attr('aria-selected', 'true');
        $('.agfo-cw-panel').prop('hidden', true).filter('[data-panel="' + tab + '"]').prop('hidden', false);
        syncSubmit(); savePrefs();
        if (tab === 'edit' && S()) S().refreshLabel();
    }
    function styleKind() {
        var k = $('#agfo-cw-kind').val();
        $('.agfo-cw-for-author').prop('hidden', k !== 'author');
        $('.agfo-cw-for-preset').prop('hidden', k === 'author');
        $('.agfo-cw-for-custom').prop('hidden', k !== 'custom');
        if (k === 'preset') { var first = true; $('#agfo-cw-presets input').each(function () { if (this.checked && !first) this.checked = false; if (this.checked) first = false; }); }
    }

    function build() {
        if (!$('#agfo-cw-modes').length) return;
        var $m = $('#agfo-cw-modes');
        Object.keys(W.modes || {}).forEach(function (k) { $m.append($('<button>', { type: 'button', 'class': 'agfo-cw-chip', 'data-mode': k, title: W.modes[k].hint, 'aria-label': W.modes[k].name, text: W.modes[k].name })); });
        fillAuthors();
        var $p = $('#agfo-cw-presets');
        Object.keys(W.presets || {}).forEach(function (k) { var p = W.presets[k]; $p.append($('<label>', { 'class': 'agfo-cw-check', title: p.writer }).append($('<input>', { type: 'checkbox', value: k })).append(document.createTextNode(' ' + (p.icon ? p.icon + ' ' : '') + p.name))); });
        Object.keys(W.categories || {}).forEach(function (k) { $('#agfo-cw-category').append($('<option>', { value: k, text: W.categories[k] })); });
        Object.keys(W.focus || {}).forEach(function (k) { $('#agfo-cw-focus').append($('<option>', { value: k, text: W.focus[k] })); });
        $('#agfo-cw-fact-year').attr('placeholder', String(W.year || ''));
        if (!W.web) $('#agfo-cw-verify-web').prop({ checked: false, disabled: true }).parent().attr('title', 'Bu sağlayıcıda web araması yok');
        $('.agfo-cw-lang').each(function () { var $l = $(this); $('#agfo-classic-content-language option').each(function () { $l.append($('<option>', { value: this.value, text: $(this).text() })); }); });
        var syncLang = function () { $('.agfo-cw-lang').val($('#agfo-classic-content-language').val()); };
        syncLang();
        $(document).on('change', '.agfo-cw-lang', function () { $('#agfo-classic-content-language').val($(this).val()).trigger('change'); syncLang(); });
        $(document).on('change', '#agfo-classic-content-language', syncLang);
        $(document).on('click', '.agfo-classic-content-open', function () { window.setTimeout(syncLang, 0); });

        var p = prefs();
        mode = p.mode && W.modes && W.modes[p.mode] ? p.mode : 'OTO';
        if (p.kind) $('#agfo-cw-kind').val(p.kind);
        if (p.author && W.authors && W.authors[p.author]) $('#agfo-cw-author').val(p.author);
        (p.presets || []).forEach(function (k) { $('#agfo-cw-presets input[value="' + k + '"]').prop('checked', true); });
        if (p.category) $('#agfo-cw-category').val(p.category);
        if (p.focus) $('#agfo-cw-focus').val(p.focus);
        ['anti', 'preclean', 'autofix'].forEach(function (k) { if (typeof p[k] === 'boolean') $('#agfo-cw-' + k).prop('checked', p[k]); });
        if (p.hard) $('#agfo-cw-fact-hard').val(p.hard);
        $('.agfo-cw-chip').removeClass('is-on').filter('[data-mode="' + mode + '"]').addClass('is-on');
        styleKind();
        showTab(p.tab && $('.agfo-cw-tab[data-tab="' + p.tab + '"]').length ? p.tab : 'edit');
    }

    function submit(event) {
        if (activeTab === 'edit' || activeTab === 'audit') return;
        if (event) { event.preventDefault(); event.stopImmediatePropagation(); }
        var src = sourceHtml();
        if (!plain(src)) { status('Metin bulunamadı.', 'failed'); return; }
        busy(true);
        if (activeTab === 'humanize') runMode(mode, src); else runStyle(src);
    }

    $(function () {
        build();
        $(document).on('click', '.agfo-cw-tab', function () { showTab($(this).data('tab')); });
        $(document).on('click', '.agfo-cw-chip', function () { mode = $(this).data('mode'); $('.agfo-cw-chip').removeClass('is-on'); $(this).addClass('is-on'); savePrefs(); });
        $(document).on('click', '#agfo-classic-content-submit', submit);
        $(document).on('submit', '#agfo-classic-content-form', submit);
        $(document).on('change', '#agfo-cw-kind', function () { styleKind(); savePrefs(); });
        $(document).on('change', '#agfo-cw-presets input', function () { if ($('#agfo-cw-kind').val() === 'preset' && this.checked) $('#agfo-cw-presets input').not(this).prop('checked', false); savePrefs(); });
        $(document).on('change', '#agfo-cw-category, #agfo-cw-focus, #agfo-cw-anti, #agfo-cw-preclean, #agfo-cw-autofix, #agfo-cw-fact-hard', savePrefs);
        $(document).on('change', '#agfo-cw-author', function () { savePrefs(); loadRef(); });
        $(document).on('toggle', '#agfo-cw-refbox', function () { if (this.open && !$('#agfo-cw-ref').val()) loadRef(); });
        $(document).on('input', '#agfo-cw-ref', function () { $(this).data('dirty', true); });
        $(document).on('click', '#agfo-cw-ref-save', function () { refAction('save', { text: $('#agfo-cw-ref').val() || '' }); });
        $(document).on('click', '#agfo-cw-ref-reset', function () { refAction('reset'); });
        $(document).on('click', '#agfo-cw-author-add', function () { var n = $.trim($('#agfo-cw-author-new').val() || ''); if (!n) { status('Yazar adı girin.', 'failed'); return; } $('#agfo-cw-author-new').val(''); refAction('add', { label: n }); });
        $(document).on('click', '#agfo-cw-author-del', function () { if (window.confirm('Bu yazar silinsin mi?')) refAction('delete'); });
        $(document).on('click', '#agfo-cw-audit-style', auditStyle);
        $(document).on('click', '#agfo-cw-audit-neg', auditNeg);
        $(document).on('click', '#agfo-cw-audit-ai', auditAi);
        $(document).on('click', '#agfo-cw-verify', verify);
        $(document).on('click', '#agfo-cw-quick-verify', function () { showTab('audit'); verify(); });
        $(document).on('click', '.agfo-cw-filter', function () { claimFilter = String($(this).data('f') || ''); renderClaims(); });
        $(document).on('click', '#agfo-cw-fix', function () { var html = targetHtml(); var a = lastAudit && lastAudit.count ? lastAudit : detect(plain(html)); if (!a.count) { status('Onarılacak kalıp yok.', 'complete'); return; } repair(html, a, false); });
        $(document).on('click', '#agfo-cw-sentfix', sentenceFix);
        $(document).on('click', '#agfo-cw-chatsend', sendChat);
        $(document).on('keydown', '#agfo-cw-chatin', function (e) { if ((e.ctrlKey || e.metaKey) && e.key === 'Enter') { e.preventDefault(); sendChat(); } });
        $(document).on('click', '#agfo-cw-chatclear', function () { chat = []; renderChat(); });
        $(document).on('click', '#agfo-cw-prev', function () { var h = prevResults.pop(); if (h != null && S()) { S().setResult(h, { output_words: words(h) }); status('Önceki sonuca dönüldü.', 'complete'); } $(this).prop('disabled', prevResults.length === 0); });
    });
}(jQuery));
