/* 大王Daily情報戰情室 V2 模組：主管晨報、KPI 儀表板、政策中心、同業產品矩陣、區域需求、資料健康、事件卡、AI 新鮮度。
   依賴 index.html 內的全域函式與變數（$, esc, full, lnk, COLORS, DATA, AI, BANK…）。全部資料來自 data/*.json，不在前端產生數字。 */
let CONSULT=null,BRIEF=null,DASH=null,PROD=null,POL=null,RGN=null,HEALTH=null,RULES=null,SORT='heat',RGN_AREA='全國';
const CATN={ctbc:'中國信託',xinqing:'新青安',housing:'房市',loan:'貸款',peer:'同業',fsc:'金管會',cbc:'央行',fraud:'詐騙洗錢',bank:'銀行',stock:'股市',ai:'金融AI資安'};
const tpeDate=d=>new Intl.DateTimeFormat('en-CA',{timeZone:'Asia/Taipei',year:'numeric',month:'2-digit',day:'2-digit'}).format(d);
const hm=iso=>new Intl.DateTimeFormat('zh-TW',{timeZone:'Asia/Taipei',hour:'2-digit',minute:'2-digit',hour12:false}).format(new Date(iso));
const nf=(v,d)=>v==null?'—':Number(v).toLocaleString('zh-TW',{minimumFractionDigits:d||0,maximumFractionDigits:d==null?3:d});
const sgn=(v,u,d)=>{if(v==null)return '<span class="fl">—</span>';const c=v>0?'up':v<0?'dn':'fl';const a=v>0?'▲':v<0?'▼':'＝';
  return `<span class="${c}">${a} ${v>0?'+':v<0?'−':''}${nf(Math.abs(v),d)}${u==='%'?'%':' '+esc(u||'')}</span>`;};
const kindLbl=k=>{k=k||'';const c=k.startsWith('流量')?'flow':k.startsWith('存量')?'stock':'pop';return `<span class="lbl ${c}">${esc(k)}</span>`;};
const ruleImpact=(t,cat)=>{if(!RULES)return '';for(const r of RULES.rules||[]){try{if(new RegExp(r.rx).test(t))return r.mortgage;}catch(e){}}return (RULES.default_by_cat||{})[cat]||'';};

/* ---------- AI 新鮮度 ---------- */
const CAT_X={xinqing:/勞保|紓困|勞工貸款/,peer:/勞保|紓困|台股|股市|大盤|目標價/};
function aiState(){
  if(!AI)return {k:'none'};
  if(AI.status!=='ai'||AI.date!==tpeDate(new Date()))return {k:'fb'};
  const b=AI.based_on_news_updated,n=DATA&&DATA.updated;
  if(!b)return {k:'lag',b:null};
  if(!n||b===n)return {k:'sync',b};
  const lag=(new Date(n)-new Date(b))/3600000;
  return lag<=6?{k:'lag',b}:{k:'old',b};
}
aiBox=function(c){
  const st=aiState(),useAI=st.k==='sync'||st.k==='lag';
  let b=useAI?AI.blocks&&AI.blocks[c.id]:((AI&&(AI.fallback_blocks||AI.blocks))||{})[c.id];
  let mis='';
  if(useAI&&b&&b.points&&CAT_X[c.id]&&b.points.some(p=>CAT_X[c.id].test(p))&&AI.fallback_blocks&&AI.fallback_blocks[c.id]){
    b=AI.fallback_blocks[c.id];mis='<div class="il">AI 重點含不屬本區塊的事件（分類規則），改顯示規則式</div>';}
  if(!b||!b.points||!b.points.length)return '';
  const ai=useAI&&b.mode==='ai'&&!mis;
  const badge=st.k==='lag'&&!mis?`<span class="ab">${st.b?`摘要對應 ${hm(st.b)} 版新聞，待更新`:'未標示對應新聞版本'}</span>`:'';
  const oldN=st.k==='old'?`<div class="il">AI 重點對應 ${hm(st.b)} 版新聞，已落後最新新聞，暫以規則式顯示</div>`:'';
  const li=b.points.map(p=>`<li>${esc(p)}</li>`).join('');
  const impact=b.points.map((p,i)=>{const own=b.impacts&&b.impacts[i];const im=own||ruleImpact(p,c.id);
    return im?`<li><b>${esc(p)}</b><span class="il">${esc(im)}（${own&&ai?'AI 分析':'規則模板'}）</span></li>`:'';}).filter(Boolean).join('');
  return `<div class="aibox${ai?'':' fb'}"><div class="aih"><b>${ai?'AI 重點':'重點速覽（規則式）'}</b>${badge}</div>${oldN}${mis}<ul>${li}</ul>${impact?`<details class="impact-detail"><summary>對房貸的影響・展開分析</summary><ol>${impact}</ol></details>`:''}<small class="ai-note">${ai?'AI 彙整，請以原文為準':'依熱度摘錄標題，非 AI'}</small></div>`;

};

/* ---------- 新聞事件卡（一事件多來源；重要性與熱度分開） ---------- */
function impChip(it){if(it.imp==null)return '';const p=it.imp_parts||{};
  return `<span class="imp" title="業務重要性 ${it.imp}/100＝授信 ${p.credit||0}／監理 ${p.regulation||0}／市場 ${p.market||0}／風險 ${p.risk||0}／時效 ${p.timely||0}（權重 30/25/20/15/10，與熱度分開）">重要性 ${it.imp}</span>`;}
card=function(it,extra){const r=it.date_only?'':rel(it.time);const al=it.also||[];
  return `<div class="item${extra?' extra':''}"><a class="tl" href="${esc(it.url)}" target="_blank" rel="noopener noreferrer"><div class="t">${hl(it.title)}</div></a>
    <div class="meta">${isNew(it)?'<span class="new">新</span>':''}${heatChip(it)}${impChip(it)}${it.kind==='重訊'?'<span class="tag hz">官方重訊</span>':it.official?'<span class="tag">官方公告</span>':''}<span class="src">${hl(it.source)}</span><span>${when(it)}</span>${r?`<span>· ${r}</span>`:''}</div>
    ${al.length?`<details><summary>同一事件另有 ${al.length} 則報導 ▾</summary><ul>${al.map(a=>`<li>${lnk(a.url,esc(a.source)+'：'+hl(a.title))}${a.cat?` <span class="lbl tbc">原屬${esc(CATN[a.cat]||a.cat)}</span>`:''}</li>`).join('')}</ul></details>`:''}</div>`;};
const _render=render;
render=function(){
  if(DATA)for(const c of DATA.categories){c.items.forEach((it,i)=>{if(it._o==null)it._o=i;});
    c.items.sort(SORT==='imp'?(a,b)=>(b.imp||0)-(a.imp||0)||a._o-b._o:(a,b)=>a._o-b._o);}
  _render();
};
const _chips=chipsHtml;
chipsHtml=function(vis){
  if(document.body.dataset.view==='all'&&!query){
    const add=[CONSULT&&['consult','AI 會診'],BRIEF&&['brief','主管摘要'],DASH&&['kpi','關鍵指標'],POL&&['policy','政策中心'],PROD&&['matrix','產品矩陣'],RGN&&['region','區域需求'],HEALTH&&['health','資料健康']].filter(Boolean)
      .map(([id,n])=>`<button class="chip" data-id="${id}">${n}</button>`).join('');
    return add+_chips(vis);
  }
  return vis.filter(({items})=>items.length).map(({c,items})=>`<button class="chip" data-id="${esc(c.id)}" style="--c:${COLORS[c.id]||'#888'}" title="${esc(c.name)}"><i></i>${esc(CATN[c.id]||c.name)}<em>${items.length}</em></button>`).join('');
};
/* ---------- 今日 AI 會診結論（consult.json；CHATGPT-DAWANG 產生，Actions 驗證） ---------- */
const LBLC={'事實':'fact','分析':'ana','預測':'fc','待確認':'tbc'};
const XC={'未發起':'nc','進行中':'stale','已完成':'ok','失敗':'fail'};
function renderConsult(){
  const box=$('#consult');if(!CONSULT||!CONSULT.sections){box.hidden=true;return;}
  const C=CONSULT,ai=C.status==='ai',fr=C.freshness||{},xc=C.cross_check||{},qg=C.quality_gate||{};
  const S={};(C.sources_read||[]).forEach(s=>S[s.id]=s);
  const parts=(C.participants||[]).map(p=>`${esc(p.name)}${p.role?'（'+esc(p.role)+'）':''}${p.roles&&p.roles.length?`<span class="dd"> 角色：${p.roles.map(esc).join('、')}｜${esc(p.roles_label||'')}</span>`:''}`).join('、')||'無（規則式）';
  const verifiedVersion=!!(DATA&&C.based_on_news_updated===DATA.updated&&C.date===tpeDate(new Date()));
  const frs=verifiedVersion?'<span class="hs ok">新鮮度：同步</span>':DATA&&C.based_on_news_updated!==DATA.updated?`<span class="hs stale">新鮮度：待更新（依據 ${safeDate(C.based_on_news_updated)} 版新聞）</span>`:`<span class="hs fail">新鮮度：${esc(fr.state||'—')}</span>`;
  const srcLink=id=>{const s=S[id];return s?lnk(s.url,esc(s.source||s.title)+`<span class="lbl ${s.read==='全文'?'fact':s.read==='官方資料檔'?'flow':'tbc'}">${esc(s.read)}</span>`):esc(id);};
  const item=(it,k)=>`<article class="cc"><div class="cchead"><span class="ccindex">${String(k+1).padStart(2,'0')}</span><span class="lbl ${LBLC[it.label]||'tbc'}">${esc(it.label)}</span></div><div class="cct">${esc(it.conclusion)}</div>
    <details class="evidence"><summary>查證內容與來源（${(it.sources||[]).length}）</summary>
    ${it.research?`<div class="ccr">${esc(it.research).replace(/\n/g,'<br>')}</div>`:''}
    <div class="ccs">來源：${(it.sources||[]).map(srcLink).join('　')}</div></details></article>`;
  const ordered=[...C.sections].sort((a,b)=>{const rank=x=>x.id==='top5'?0:x.id==='actions'?1:2;return rank(a)-rank(b);});
  const secs=ordered.map(sec=>{const items=sec.items||[];
    const body=items.length?items.map(item).join(''):`<div class="km" style="font-size:13px;color:var(--muted)">${sec.id==='top5'&&!ai?'規則式備援不產生；請見新聞分頁「主管摘要」事件清單':'規則式備援不產生研判／建議'}</div>`;
    return `<details class="csec ${sec.id==='top5'?'feature':'detail-section'}" data-section="${esc(sec.id)}"${sec.id==='top5'||(sec.id==='actions'&&ai)?' open':''}><summary><b>${esc(sec.title)}</b><span class="dd">${items.length} 則</span></summary><div class="consult-cards">${body}</div></details>`;
  }).join('');
  const cons=(C.consensus||[]).length||(C.dissent||[]).length?`<details class="csec"><summary><b>共識與不同觀點</b></summary><div class="cc">${(C.consensus||[]).map(x=>`<div><span class="lbl fact">共識</span>${esc(x)}</div>`).join('')}${(C.dissent||[]).map(x=>`<div><span class="lbl tbc">不同觀點</span>${esc(x)}</div>`).join('')}</div></details>`:'';
  box.className='panel v2p consult';
  box.innerHTML=`<div class="bh"><h2>今日 AI 分析</h2><small>${ai?esc(C.mode):'規則式備援（非 AI）'}</small></div>
  <details class="discmeta"><summary>分析版本、品質與來源揭露</summary><div class="disc"><span class="hs ${ai?'ok':'fb'}">${esc(C.mode)}</span>
    <span>參與 AI：${parts}</span><span>分析時間：${C.analyzed_at?full(C.analyzed_at):'—'}</span>
    <span>依據新聞：${C.based_on_news_updated?full(C.based_on_news_updated):'—'}</span>${frs}
    <span class="hs ${XC[xc.status]||'nc'}">交叉查證：${esc(xc.status||'未發起')}${xc.request_id?'（'+esc(xc.request_id)+'）':''}</span>
    <span class="hs ${qg.passed?'ok':'fail'}">品質驗證：${qg.passed?'通過':'未通過'}</span>
    <span>來源：全文 ${(C.sources_read||[]).filter(s=>s.read==='全文').length}／官方資料 ${(C.sources_read||[]).filter(s=>s.read==='官方資料檔').length}／僅標題 ${(C.sources_read||[]).filter(s=>s.read==='僅標題').length}</span></div></details>
  ${!ai&&C.fallback_reason?`<div class="anom" style="margin:8px 14px 0">⚠ ${esc(C.fallback_reason)}</div>`:''}
  ${xc.note?`<div class="km" style="margin:6px 14px 0;font-size:12.5px;color:var(--muted)">交叉查證說明：${esc(xc.note)}</div>`:''}
  <div class="v2body">${secs}${cons}</div>
  <div class="foot">${ai?`由 ${esc(C.generated_by||'')} 閱讀原文與官方資料後撰寫，Actions 以 fetch_consult.py 驗證長度、來源、數字、新鮮度與參與者標示。`:'AI 會診缺檔、過時或未通過驗證時，改顯示規則式備援，不冒充 AI。'}標籤：<span class="lbl fact">事實</span><span class="lbl ana">分析</span><span class="lbl fc">預測</span><span class="lbl tbc">待確認</span>。同一 AI 的多角色分析不等同獨立多 AI 會診；實際參與者以上方揭露為準。內容不構成投資建議。</div>`;
  box.hidden=false;
  const br=$('#brief');if(br&&ai){br.dataset.collapsed='1';}
}

/* ---------- 每日主管晨報 ---------- */
function briefText(){
  if(!BRIEF)return '';
  const L=[`消金 Daily 主管摘要（${full(BRIEF.updated)} 台北時間）`,`※ ${BRIEF.label}`,''];
  BRIEF.events.forEach(e=>{L.push(`${e.rank}. 【${e.cat_name}】${e.title}（重要性 ${e.importance}；${e.n_sources} 家來源；${e.basis}）`);
    L.push(`  對房貸：${e.analysis.mortgage}`);if(e.analysis.credit)L.push(`  對信貸：${e.analysis.credit}`);
    L.push(`  待確認：${e.to_confirm.join('；')}`);L.push(`  來源：${e.sources[0].url}`);});
  L.push('','本站為個人資訊彙整，非中國信託或任何金融機構官方網站，內容不構成投資建議');
  return L.join('\n');
}
function renderBrief(){
  const box=$('#brief');if(!BRIEF||!BRIEF.events){box.hidden=true;return;}
  const ev=BRIEF.events.map(e=>{const a=e.analysis||{};
    return `<div class="ev" style="--c:${COLORS[e.cat]||'#4f8a6b'}"><h3>${e.rank}. ${lnk(e.sources[0].url,esc(e.title))}</h3>
    <div class="em"><span class="tag" style="--c:${COLORS[e.cat]||'#888'}">${esc(e.cat_name)}</span><span class="imp">重要性 ${e.importance}</span>${e.heat?`<span>熱度 ${e.heat}</span>`:''}<span>${e.n_sources} 家來源</span><span>${full(e.latest_time)}</span><span class="lbl tbc">${esc(e.basis)}</span></div>
    <details${e.rank===1?' open':''}><summary style="cursor:pointer;font-size:13px;color:#3c5a8a;margin-top:4px">事實／分析／待確認 ▾</summary><dl>
      <dt><span class="lbl fact">事實</span></dt><dd>${e.facts.map(f=>lnk(f.url,esc(f.text))).join('<br>')}${e.key_numbers.length?`<br>關鍵數字：${e.key_numbers.map(esc).join('、')}（${esc(e.key_numbers_note)}）`:''}</dd>
      <dt>背景</dt><dd>${esc(e.background)}</dd>
      <dt><span class="lbl ana">分析</span></dt><dd>${[['對房貸',a.mortgage],['對信貸',a.credit],['對銀行',a.bank],['對分行／客戶',a.branch],['風險',a.risk]].filter(x=>x[1]).map(x=>x[0]+'：'+esc(x[1])).join('<br>')}<br><small>${esc(e.analysis_label)}</small></dd>
      ${e.forecast&&e.forecast.length?`<dt><span class="lbl fc">預測／觀點</span></dt><dd>${e.forecast.map(esc).join('<br>')}<br><small>${esc(e.forecast_note)}</small></dd>`:''}
      <dt><span class="lbl tbc">待確認</span></dt><dd>${e.to_confirm.map(esc).join('；')}</dd>
      <dt>追蹤</dt><dd>${esc(e.track)}</dd>
      ${e.sources.length>1?`<dt>其他來源</dt><dd class="srcs">${e.sources.slice(1).map(s=>lnk(s.url,esc(s.source))).join('')}</dd>`:''}
    </dl></details><div style="font-size:13.5px;margin-top:4px"><span class="lbl ana">對房貸</span>${esc(a.mortgage)}</div></div>`;}).join('');
  const dw=(BRIEF.data_watch||[]).map(d=>`<li>${lnk(d.url,esc(d.title))}：<b>${esc(d.value)}</b>（${esc(d.period)}；${esc(d.change||'')}）<span class="lbl flow">${esc(d.group)}</span></li>`).join('');
  box.className='panel v2p';
  box.innerHTML=`<div class="bh"><h2>主管摘要（規則式事件清單）</h2><small>非 AI・${full(BRIEF.updated)}（台北）・依業務重要性挑 ${BRIEF.events.length} 則事件 <button class="copybtn" id="cpb" type="button">複製摘要文字</button></small></div>
  <details class="bwrap"${CONSULT&&CONSULT.status==='ai'?'':' open'}><summary style="cursor:pointer;padding:8px 16px;font-size:13.5px;color:#3c5a8a">${CONSULT&&CONSULT.status==='ai'?'規則式事件清單（會診的原始素材）—展開':'事件清單'} ▾</summary><div class="v2body">${ev}${dw?`<h3 style="font-size:15px;margin:12px 0 4px">今日官方數據提醒</h3><ul style="margin:0;padding-left:1.1em;font-size:14px">${dw}</ul>`:''}</div></details>
  <div class="foot">${esc(BRIEF.label)}。業務重要性＝授信相關 30％＋監理 25％＋市場 20％＋風險 15％＋時效 10％，與「熱度」（媒體報導家數）分開計算。標籤：<span class="lbl fact">事實</span>標題原文 <span class="lbl ana">分析</span>規則模板 <span class="lbl fc">預測／觀點</span>媒體或受訪者說法 <span class="lbl tbc">待確認</span>尚未證實。</div>`;
  box.hidden=false;
  $('#cpb').onclick=()=>{const t=briefText();(navigator.clipboard?navigator.clipboard.writeText(t):Promise.reject()).then(()=>{$('#cpb').textContent='已複製 ✓';},()=>{prompt('請手動複製：',t);});};
}

/* ---------- 圖表 ---------- */
function lineChart(series,o){
  o=o||{};const s=series.filter(p=>p[1]!=null);if(s.length<2)return '<div class="cm">歷史資料不足，無法繪圖</div>';
  const W=320,H=130,L=40,R=8,T=10,B=22,v=s.map(p=>p[1]),mn=Math.min(...v),mx=Math.max(...v),rg=(mx-mn)||1;
  const x=i=>L+(W-L-R)*i/(s.length-1),y=val=>T+(H-T-B)*(1-(val-mn)/rg);
  const d=s.map((p,i)=>(i?'L':'M')+x(i).toFixed(1)+' '+y(p[1]).toFixed(1)).join(' ');
  const last=s[s.length-1],dec=o.dec==null?0:o.dec;
  return `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="${esc(o.label||'')}">
    <line x1="${L}" y1="${y(mx)}" x2="${W-R}" y2="${y(mx)}" stroke="#e3e6e0"/><line x1="${L}" y1="${y(mn)}" x2="${W-R}" y2="${y(mn)}" stroke="#e3e6e0"/>
    <text x="${L-4}" y="${y(mx)+4}" font-size="10" text-anchor="end" fill="#666">${nf(mx,dec)}</text><text x="${L-4}" y="${y(mn)+4}" font-size="10" text-anchor="end" fill="#666">${nf(mn,dec)}</text>
    <path d="${d}" fill="none" stroke="#3f6f8f" stroke-width="1.8"/>
    <circle cx="${x(s.length-1)}" cy="${y(last[1])}" r="3.5" fill="#3f6f8f"/>
    <text x="${L}" y="${H-6}" font-size="10" fill="#666">${esc(s[0][0])}</text><text x="${W-R}" y="${H-6}" font-size="10" text-anchor="end" fill="#666">${esc(last[0])}：${nf(last[1],dec)}</text></svg>`;
}
const spk2=(series)=>{const s=(series||[]).slice(-12);if(s.length<3)return '';const v=s.map(p=>p[1]),mn=Math.min(...v),mx=Math.max(...v),rg=(mx-mn)||1;
  return `<svg viewBox="0 0 120 28" style="width:120px;height:28px;display:block;margin-top:2px"><path d="${s.map((p,i)=>(i?'L':'M')+(2+116*i/(s.length-1)).toFixed(1)+' '+(25-21*(p[1]-mn)/rg).toFixed(1)).join(' ')}" fill="none" stroke="#7a8f9a" stroke-width="1.5"/></svg>`;};

/* ---------- KPI 儀表板 ---------- */
function kpiCard(k){
  const dec=k.unit==='%'?3:k.unit==='兆元'?3:k.unit==='億元'?2:0;
  if(k.status!=='ok'&&!(k.status==='stale'&&k.value!=null))return `<div class="kc gap"><div class="kt">${esc(k.title)}</div><div class="kv">資料暫缺</div><div class="km">${lnk(k.url,'來源 ↗')}</div></div>`;
  return `<div class="kc${k.status==='stale'?' gap':''}"><div class="kt">${esc(k.title)}${k.status==='stale'?'（上次資料，待更新）':''}</div>
    <div class="km"><span class="lbl pop">${esc(k.population)}</span>${kindLbl(k.kind)}</div>
    <div class="kv">${nf(k.value,dec)}<small>${esc(k.unit)}｜${esc(k.period)}</small></div>
    <div class="km">月增 ${k.mom!=null?sgn(k.mom,k.mom_unit,k.mom_unit==='個百分點'?3:2)+`（vs ${esc(k.mom_period)}）`:'—'}　年增 ${k.yoy!=null?sgn(k.yoy,k.yoy_unit,k.yoy_unit==='個百分點'?3:2)+`（vs ${esc(k.yoy_period)}）`:'—（歷史累積中）'}</div>
    ${spk2(k.series)}
    ${(k.anomalies||[]).map(a=>`<div class="anom">⚠ 待確認（${esc(a.period)}）：${esc(a.note)}</div>`).join('')}
    <div class="km">${lnk(k.url,'來源：'+esc(k.source)+' ↗')}${k.published?`・公布 ${full(k.published)}`:''}</div></div>`;
}
function renderKpi(){
  const box=$('#kpi');if(!DASH||!DASH.kpis){box.hidden=true;return;}
  const by=b=>DASH.kpis.filter(k=>k.board===b).map(kpiCard).join('');
  const g=id=>DASH.kpis.find(k=>k.id===id)||{};
  const rate=g('nb_housing_rate'),qa=g('qingan_total');
  const tr=RGN&&RGN.datasets&&RGN.datasets.transfers;const areas=tr&&tr.series?Object.keys(tr.series):[];
  const trS=tr&&tr.series&&tr.series[RGN_AREA]?tr.series[RGN_AREA].slice(-36):[];
  box.className='panel v2p';
  box.innerHTML=`<div class="bh"><h2>房貸／信貸／存款 KPI 儀表板</h2><small>官方數據・${full(DASH.updated)} 檢查</small></div><div class="v2body">
    <h3 style="font-size:15px;margin:2px 0 6px">房貸</h3><div class="kgrid">${by('mortgage')}</div>
    <h3 style="font-size:15px;margin:12px 0 6px">存款市場｜全體銀行月底餘額</h3><div class="kgrid">${by('deposit')}</div><div class="km">個人、民營企業均為存款合計之分項；資料期、月增與年增皆依央行原始月資料。</div>
    <h3 style="font-size:15px;margin:12px 0 6px">信貸／消費性貸款</h3><div class="kgrid">${by('credit')}${(DASH.gaps||[]).map(x=>`<div class="kc gap"><div class="kt">${esc(x.title)}</div><div class="kv" style="font-size:18px">${esc(x.status)}</div><div class="km">${esc(x.population)}：${esc(x.note)}<br>${lnk(x.url,'來源 ↗')}</div></div>`).join('')}</div>
    <div class="charts">
      <div class="ch"><h4>全體銀行存款餘額（兆元）</h4>${lineChart((g('dep_total').series||[]).slice(-36),{dec:3,label:'全體銀行存款餘額'})}<div class="cm">存量｜月底・央行 EI79M01</div></div>
      <div class="ch"><h4>五大銀行新承做房貸利率（%）</h4>${lineChart((rate.series||[]).slice(-36),{dec:3,label:'五大銀行新承做房貸利率'})}<div class="cm">流量｜五大銀行（非全體、非中信）・央行</div></div>
      <div class="ch"><h4>青安貸款累計撥貸戶數</h4>${(qa.series||[]).length>=2?lineChart(qa.series,{dec:0}):`<div class="kv" style="font-size:22px;margin:16px 0">${nf(qa.value)} 戶</div><div class="cm">資料期 ${esc(qa.period||'—')}；本站自 2026 年起逐月累積歷史（目前 ${(qa.series||[]).length} 期），滿 2 期後畫趨勢。</div>`}<div class="cm">累計｜公股銀行・財政部國庫署</div></div>
      <div class="ch"><h4>建物買賣移轉棟數<select id="rgsel">${areas.map(a=>`<option${a===RGN_AREA?' selected':''}>${esc(a)}</option>`).join('')}</select></h4>${lineChart(trS,{dec:0,label:'建物買賣移轉棟數'})}<div class="cm">流量｜以登記月計・內政部統計處</div></div>
    </div>
    <div class="legend"><span><span class="up">▲ 紅＝較上期上升</span>／<span class="dn">▼ 綠＝下降</span>（台股慣例，不代表好壞）</span><span><span class="lbl flow">流量</span>當月新承做／登記</span><span><span class="lbl stock">存量</span>月底餘額</span><span><span class="lbl pop">母體</span>五大銀行≠全體銀行≠中國信託</span></div>
  </div><div class="foot">${esc(DASH.note)}</div>`;
  box.hidden=false;
  const sel=$('#rgsel');if(sel)sel.onchange=e=>{RGN_AREA=e.target.value;renderKpi();};
}

/* ---------- 政策變更中心 ---------- */
function renderPolicy(){
  const box=$('#policy');if(!POL){box.hidden=true;return;}
  const today=tpeDate(new Date());
  const cal=(POL.calendar||[]).map(c=>Object.assign({},c,{days:Math.round((new Date(c.date+'T00:00:00+08:00')-new Date(today+'T00:00:00+08:00'))/86400000)})).filter(c=>c.days>=0&&c.days<=30).sort((a,b)=>a.date<b.date?-1:1);
  const ch=(POL.changes||[]).map(c=>`<div class="pc"><b>${esc(c.title)}</b><div class="km" style="font-size:12.5px;color:var(--muted)"><span class="lv">${esc(c.level)}</span>${esc(c.instrument||'')}・公布 ${esc(c.announced||'—')}・<b>生效 ${esc(c.effective)}</b></div>
    <div class="tw"><table><tr><th>項目</th><th>舊</th><th>新</th><th>適用對象</th></tr>${c.items.map(i=>`<tr><td>${esc(i.subject)}</td><td>${esc(i.old)}</td><td>${esc(i.new)}</td><td>${esc(i.applies_to)}</td></tr>`).join('')}</table></div>
    <div style="font-size:13.5px;margin-top:6px"><span class="lbl ana">影響</span>${esc(c.impact)}<small>（${esc(c.impact_label)}）</small></div>
    <div class="km" style="font-size:12.5px;color:var(--muted)">${lnk(c.url,'來源：'+esc(c.source)+' ↗')}・人工查核 ${full(c.verified_at)}</div></div>`).join('');
  const rr=(POL.recent_rules||[]).slice(0,6).map(r=>`<li><span class="d">${esc(r.date.slice(5))}</span><span class="ct2"><span class="lv">${esc(r.level)}</span><span class="lv">${esc(r.type)}</span>${lnk(r.url,esc(r.title))}<span class="dd">${esc(r.issuer)}・${esc(r.basis)}</span></span></li>`).join('');
  box.className='panel v2p';
  box.innerHTML=`<div class="bh"><h2>政策變更中心</h2><small>${full(POL.updated)} 更新</small></div><div class="v2body">
    <h3 style="font-size:15px;margin:2px 0">重大變更（舊 → 新 → 生效日 → 適用對象 → 影響）</h3>${ch||'<div class="km">目前無人工查核之重大變更</div>'}
    <h3 style="font-size:15px;margin:12px 0 0">未來 30 天政策日曆</h3>
    <ul class="cal">${cal.map(c=>`<li><span class="d">${esc(c.date.slice(5).replace('-','/'))}<span class="dd">${c.days===0?'今天':c.days+' 天後'}</span></span><span class="ct2"><span class="lv">${esc(c.level)}</span>${lnk(c.url,esc(c.title))}<span class="dd">${esc(c.issuer||'')}${c.why?'・'+esc(c.why):''}${c.verified_at?`・人工查核 ${full(c.verified_at)}`:`・${esc(c.origin||'')}`}</span></span></li>`).join('')||'<li>未來 30 天無已公告日期</li>'}</ul>
    <h3 style="font-size:15px;margin:12px 0 0">近期法規動態（自動）</h3><ul class="cal">${rr}</ul>
  </div><div class="foot">層級：${Object.entries(POL.levels||{}).map(([k,v])=>`<span class="lv">${esc(k)}</span>${esc(v)}`).join('　')}<br>${esc(POL.calendar_note||'')}</div>`;
  box.hidden=false;
}

/* ---------- 同業產品矩陣 ---------- */
function renderMatrix(){
  const box=$('#matrix');if(!BANK||!BANK.rows){box.hidden=true;return;}
  const now=Date.now(),old=b=>b&&(now-new Date(b+'T00:00:00+08:00'))>180*86400000;
  const row=r=>{const ok=r.status==='ok'||r.status==='stale';
    return `<tr class="${r.bank==='ctbc'?'ctbc':''}"><td>${esc(r.name)}</td><td>${r.product==='mortgage'?'房貸':'信貸'}</td>
    <td class="n">${ok&&r.rate!=null?nf(r.rate,2)+'% 起':'資料暫缺'}</td><td>${esc(r.promo||'—')}</td><td class="n">${esc(r.apr||'—')}</td><td>${esc(r.fee||'—')}</td>
    <td class="n">${r.basis?esc(r.basis)+(old(r.basis)?'<span class="oldb">揭露逾6個月</span>':''):'<span class="oldb">未標示</span>'}</td><td class="n">${r.fetched_at?full(r.fetched_at):'—'}</td>
    <td>${lnk(r.url,'官網 ↗')}${ok?'':`<div style="font-size:11.5px;color:var(--muted)">${esc(r.error||'')}</div>`}</td></tr>`;};
  const rows=BANK.rows.slice().sort((a,b)=>a.product<b.product?1:a.product>b.product?-1:0);
  const chg=PROD&&PROD.changes&&PROD.changes.length?`<ul style="margin:6px 0;padding-left:1.1em;font-size:13.5px">${PROD.changes.map(c=>`<li>${esc(c.name||c.key)}${/mortgage$/.test(c.key)?'房貸':'信貸'}：${esc(({rate:'起利率',promo:'促銷',apr:'總費用年百分率',basis:'揭露日',fee:'費用',status:'狀態'})[c.field]||c.field)} ${esc(c.old==null?'—':c.old)} → ${esc(c.new==null?'—':c.new)}</li>`).join('')}</ul>`
    :`<div class="km" style="font-size:13px;margin:6px 0">${PROD?`本週 ${esc(PROD.week)}${PROD.compare_to?` 對比 ${esc(PROD.compare_to)}：無變動`:'：首週建立基準，下週起顯示差異'}`:'週快照載入中'}</div>`;
  box.className='panel v2p';
  box.innerHTML=`<div class="bh"><h2>同業產品矩陣</h2><small>各行官網公開資訊・每日 3 次抓取</small></div><div class="v2body">
    <div class="tw"><table class="mx"><tr><th>銀行</th><th>產品</th><th>牌告最低（起）利率</th><th>促銷／首期</th><th>總費用年百分率</th><th>費用</th><th>揭露日</th><th>本站抓取</th><th>來源</th></tr>${rows.map(row).join('')}</table></div>
    <h3 style="font-size:15px;margin:12px 0 0">每週快照差異</h3>${chg}
  </div><div class="foot">「起」利率為銀行公告之最低可能利率，個別核貸利率依信用條件而定；牌告／促銷／總費用年百分率三者口徑不同，不可互比。揭露日以銀行頁面標示為準，逾 6 個月標「揭露逾6個月」。臺灣銀行、土地銀行官網未以可機器讀取方式揭露，顯示「資料暫缺」並附連結。${esc(BANK.disclaimer||'')}</div>`;
  box.hidden=false;
}

/* ---------- 區域需求數據 ---------- */
const SIX=/^(全國|臺北市|新北市|桃園市|臺中市|臺南市|高雄市)$/;
function rtable(rows,cols,six){const tr=r=>`<tr>${cols.map(c=>`<td>${c[1](r)}</td>`).join('')}</tr>`,th=`<tr>${cols.map(c=>`<th>${c[0]}</th>`).join('')}</tr>`;
  if(!six)return `<div class="tw"><table>${th}${rows.map(tr).join('')}</table></div>`;
  const a=rows.filter(r=>SIX.test(r.area)),b=rows.filter(r=>!SIX.test(r.area));
  return `<div class="tw"><table>${th}${a.map(tr).join('')}</table></div>${b.length?`<details><summary style="cursor:pointer;font-size:12.5px;color:#3c5a8a;margin-top:4px">其他 ${b.length} 縣市 ▾</summary><div class="tw"><table>${th}${b.map(tr).join('')}</table></div></details>`:''}`;}
const pc=v=>v==null?'—':sgn(v,'%',1);
function renderRegion(){
  const box=$('#region');if(!RGN||!RGN.datasets){box.hidden=true;return;}
  const D=RGN.datasets,ok=d=>d&&(d.status==='ok'||d.status==='stale');
  const head=(d,extra)=>`<h3>${esc(d.title)}</h3><div class="km">${kindLbl(d.kind)}・${lnk(d.dataset||d.url,'來源：'+esc(d.source)+' ↗')}・抓取 ${d.fetched_at?full(d.fetched_at):'—'}${d.status==='stale'?'・<span class="oldb">本次失敗，沿用舊資料</span>':''}${extra||''}</div>`;
  const fail=d=>`<div class="rc"><h3>${esc(d.title||'')}</h3><div class="kv">資料暫缺</div><div class="km">${esc(d.error||'')} ${lnk(d.url||'#','來源 ↗')}</div></div>`;
  let h='';
  const t=D.transfers;h+=ok(t)?`<div class="rc">${head(t,`・資料期 ${esc(t.latest[0].period)}`)}${rtable(t.latest,[['地區',r=>esc(r.area)],['棟數',r=>nf(r.value)],['月增',r=>pc(r.mom_pct)],['年增',r=>pc(r.yoy_pct)]],1)}</div>`:fail(t||{});
  const p=D.permits;h+=ok(p)?`<div class="rc">${head(p,`・資料期 ${esc(p.latest_count[0].period)}`)}${rtable(p.latest_count.map((r,i)=>Object.assign({},r,{m2:(p.latest_floor_m2[i]||{}).value})),[['地區',r=>esc(r.area)],['件數',r=>nf(r.value)],['總樓地板 m²',r=>nf(r.m2)],['件數年增',r=>pc(r.yoy_pct)]],1)}<div class="km">使照代表新成屋可交屋（交屋潮先行指標），不等於交屋戶數</div></div>`:fail(p||{});
  const m=D.migration;h+=ok(m)?`<div class="rc">${head(m,`・資料期 ${esc(m.latest[0].period)}`)}${rtable(m.latest,[['地區',r=>esc(r.area)],['遷入',r=>nf(r.in)],['遷出',r=>nf(r.out)],['淨遷入',r=>sgn(r.net,'人',0)],['近12月淨遷入',r=>sgn(r.net_12m,'人',0)]],1)}</div>`:fail(m||{});
  const g=D.marriage;h+=ok(g)?`<div class="rc">${head(g,`・資料期 ${esc(g.latest[0].period)}`)}${rtable(g.latest,[['地區',r=>esc(r.area)],['對數',r=>nf(r.value)],['月增',r=>pc(r.mom_pct)],['年增',r=>pc(r.yoy_pct)]],1)}</div>`:fail(g||{});
  const k=D.parks;h+=ok(k)?`<div class="rc">${head(k,`・資料期 ${esc(k.period||'來源檔未標示資料月份')}`)}${rtable(k.parks,[['園區',r=>esc(r.park)],['從業員工',r=>nf(r.employees)]])}<div class="km">資料期推定方式：${esc(k.period_basis||'—')}。${esc(k.note||'')}</div></div>`:fail(k||{});
  const s=D.presale_cancel;h+=ok(s)?`<div class="rc">${head(s,`・季別 ${esc(s.season)}`)}<div class="km">${esc(s.lvr_time||'')}；預售屋申報 ${nf(s.records)} 筆，其中註記解約 ${nf(s.cancelled)} 筆</div>
    <div class="km" style="margin-top:4px">依縣市：${s.by_county.map(c=>`${esc(c[0])} ${c[1]}`).join('、')}</div>
    ${rtable(s.projects.slice(0,12),[['建案',r=>esc(r.project||'（未標示）')],['縣市區',r=>esc(r.county+r.district)],['解約筆數',r=>nf(r.cancels)],['最近解約',r=>esc(r.latest||'—')]])}<div class="km">${esc(s.note)}</div></div>`:fail(s||{});
  box.className='panel v2p';
  box.innerHTML=`<div class="bh"><h2>區域需求數據</h2><small>官方開放資料・每日重抓一次</small></div><div class="v2body"><div class="rg">${h}
    ${(RGN.gaps||[]).map(x=>`<div class="rc"><h3>${esc(x.title)}</h3><div class="kv" style="font-size:18px">${esc(x.status)}</div><div class="km">${esc(x.note)}</div></div>`).join('')}</div>
    <div class="legend"><span><span class="up">▲ 紅＝增加</span>／<span class="dn">▼ 綠＝減少</span></span><span>以上為需求面先行指標，非房貸實際申貸或撥貸數</span></div></div>
  <div class="foot">${esc(RGN.note||'')}</div>`;
  box.hidden=false;
}

/* ---------- 資料健康中心 ---------- */
const HCLS={'正常':'ok','過期':'stale','失敗':'fail','缺漏':'miss','未接入':'nc','未接入（僅連結）':'nc','備援':'fb'};
function renderHealth(){
  const box=$('#health');if(!HEALTH||!HEALTH.sources){box.hidden=true;return;}
  const sum=Object.entries(HEALTH.summary||{}).map(([k,v])=>`<span class="hs ${HCLS[k]||'nc'}">${esc(k)} ${v}</span>`).join(' ');
  const rows=HEALTH.sources.slice().sort((a,b)=>(a.status==='正常')-(b.status==='正常'));
  box.className='panel v2p';
  box.innerHTML=`<div class="bh"><h2>資料健康中心</h2><small>${full(HEALTH.updated)} 檢查</small></div><div class="v2body"><div>${sum}</div>
    <div class="tw" style="margin-top:8px"><table class="mx"><tr><th>資料</th><th>狀態</th><th>資料期／最新</th><th>官方公布</th><th>最後成功</th><th>頻率</th><th>說明／異常檢查</th></tr>
    ${rows.map(r=>`<tr><td>${r.url?lnk(r.url,esc(r.name)+' ↗'):esc(r.name)}<div style="font-size:11.5px;color:var(--muted)">${esc(r.group)}</div></td><td><span class="hs ${HCLS[r.status]||'nc'}">${esc(r.status)}</span></td>
      <td class="n">${r.latest_period?esc(/T\d/.test(r.latest_period)?full(r.latest_period):r.latest_period):'—'}</td><td class="n">${r.published?full(r.published):'—'}</td><td class="n">${r.last_success?full(r.last_success):'—'}</td><td>${esc(r.frequency||'')}</td>
      <td>${esc(r.note||'')}${(r.checks||[]).map(c=>`<div style="color:#7a5200">⚠ ${esc(c)}</div>`).join('')}</td></tr>`).join('')}</table></div></div>
  <div class="foot">狀態說明：${Object.entries(HEALTH.legend||{}).map(([k,v])=>`<span class="hs ${HCLS[k]||'nc'}">${esc(k)}</span> ${esc(v)}`).join('　')}。異常變動規則：利率單期變動逾 0.25 個百分點、餘額月增減逾 2％ 即標「待確認」。</div>`;
  box.hidden=false;
}

/* ---------- 主管總覽與分頁導覽 ---------- */
const VIEWS=['overview','news','data','policy','more','all'];
let newsFetchFailed=false;
const safeDate=x=>{const d=new Date(x);return x&&Number.isFinite(d.getTime())?full(d):'—';};
function displaySnapshot(){
  const s=$('#edition-status'),k=$('#snapshot-kpis');if(!s||!k)return;
  const news=DATA, c=CONSULT, q=c&&c.quality_gate, ai=c&&c.status==='ai', fresh=!!(news&&c&&news.updated===c.based_on_news_updated&&c.date===tpeDate(new Date())&&AI?.status==='ai'&&AI.based_on_news_updated===news.updated&&AI.date===c.date);
  const label=newsFetchFailed?'新聞載入失敗':!c?'AI 分析暫缺':!ai?'規則式備援・非 AI':!fresh?'分析版本待更新':!q?.passed?'品質未確認':'AI 已驗證・同版';
  const state=!newsFetchFailed&&ai&&fresh&&q?.passed?'good':'warn';
  const nc=news?.categories||[], count=nc.filter(x=>x.stale===false&&x.items?.length).length;
  const hc=HEALTH?.summary||{}, issues=Object.entries(hc).filter(([key])=>key!=='正常').reduce((sum,[,v])=>sum+(Number(v)||0),0);
  s.innerHTML=`<span class="version-badge ${state}">${esc(label)}</span><span>新聞 ${safeDate(news?.updated)} · 分析 ${safeDate(c?.analyzed_at)}</span><span>${nc.length?`新聞有效分類 ${count}/${nc.length}`:'新聞版本尚未取得'}${HEALTH?' ・ <button class="linkbtn" type="button" data-go="more" data-target="health">健康記錄待查 '+issues+' 項 ↗</button>':''}</span>`;
  const items=[['nb_housing_amt','房貸新承做金額','五大銀行・當月流量',2],['nb_housing_rate','房貸新承做利率','五大銀行・當月加權',3],['nb_consumer_rate','消費性貸款利率','五大銀行・口徑廣於信貸',3],['bal_house','住宅貸款餘額','全體銀行・月底存量',3]];
  k.innerHTML=items.map(([id,title,scope,dec])=>{
    const v=(DASH?.kpis||[]).find(x=>x.id===id), ok=v?.status==='ok'&&v.value!=null;
    return `<article class="metric-card"><div class="metric-top"><span>${title}</span><span class="metric-period">${esc(v?.period||'—')}</span></div><div class="metric-value">${ok?nf(v.value,dec):'資料暫缺'}${ok?`<small>${esc(v.unit)}</small>`:''}</div><div class="metric-scope">${scope}</div><div class="metric-bottom">${ok&&v.mom!=null?`<span>較上月 ${sgn(v.mom,v.mom_unit,v.mom_unit==='個百分點'?3:2)}</span>`:'<span>月變動未取得</span>'}${v?.url?lnk(v.url,'官方來源 ↗'):''}</div></article>`;
  }).join('');
}
function viewFromHash(){
  const raw=location.hash.slice(1);
  if(raw.startsWith('view-')&&VIEWS.includes(raw.slice(5)))return [raw.slice(5),null];
  if(raw&&/^[-a-z0-9_]+$/i.test(raw)){const el=document.getElementById(raw);if(el?.dataset.pane)return [el.dataset.pane,raw];if(raw.startsWith('b-'))return ['news',raw];}
  return ['overview',null];
}
let pendingAnchor=null;
function goPage(view,target=null,updateHash=true,scroll=true,clearSearch=true){
  if(!VIEWS.includes(view))view='overview';
  if(clearSearch&&query&&view!=='news'&&view!=='all'){query='';$('#q').value='';}
  document.body.dataset.view=view;
  document.querySelectorAll('#primary-nav [data-page]').forEach(b=>{if(b.dataset.page===view)b.setAttribute('aria-current','page');else b.removeAttribute('aria-current');});
  if(updateHash){const hash=target?'#'+target:'#view-'+view;if(location.hash!==hash)history.pushState(null,'',hash);}
  render();
  if(target){const el=document.getElementById(target);if(el&&!el.hidden){pendingAnchor=null;if(scroll)el.scrollIntoView({block:'start',behavior:'instant'});}else pendingAnchor=target;}
  else if(scroll)window.scrollTo({top:0,behavior:'instant'});
}
function jumpPending(){if(pendingAnchor){const el=document.getElementById(pendingAnchor);if(el&&!el.hidden){pendingAnchor=null;el.scrollIntoView({block:'start',behavior:'instant'});}}}
function setupTools(){
  const t=$('#v2tools');if(!t)return;
  t.innerHTML=`<span>排序</span><span class="seg" id="segs"><button type="button" data-s="heat" class="on" aria-pressed="true">熱度</button><button type="button" data-s="imp" aria-pressed="false">業務重要性</button></span>`;
  $('#segs').onclick=e=>{const b=e.target.closest('button');if(!b)return;SORT=b.dataset.s;[...$('#segs').children].forEach(x=>{x.classList.toggle('on',x===b);x.setAttribute('aria-pressed',String(x===b));});render();};
  $('#primary-nav').addEventListener('click',e=>{const b=e.target.closest('[data-page]');if(b)goPage(b.dataset.page);});
  document.addEventListener('click',e=>{const b=e.target.closest('[data-go]');if(b)goPage(b.dataset.go,b.dataset.target||null);});
  window.addEventListener('popstate',()=>{const [v,t]=viewFromHash();goPage(v,t,false);});
  window.dwSearch=()=>{if(document.body.dataset.view!=='news')goPage('news',null,true,false,false);};
  window.dwNewsFailed=()=>{newsFetchFailed=true;displaySnapshot();};
  const [v,id]=viewFromHash();goPage(v,id,false,false);
}
setupTools();
window.v2after=()=>{for(const fn of [renderMatrix,renderKpi,renderConsult,displaySnapshot]){try{fn();}catch(err){console.error(fn.name,err);}}jumpPending();};
const j2=u=>fetch(u+'?'+Date.now()).then(r=>r.ok?r.json():null).catch(()=>null);
Promise.all(['data/consult.json','data/executive_brief.json','data/market_dashboard.json','data/product_history.json','data/policy_calendar.json','data/regional_housing.json','data/data_health.json','impact_rules.json'].map(j2))
.then(([z,a,b,c,d,e,f,g])=>{CONSULT=z;BRIEF=a;DASH=b;PROD=c;POL=d;RGN=e;HEALTH=f;RULES=g;
  for(const fn of [renderConsult,renderBrief,renderKpi,renderPolicy,renderMatrix,renderRegion,renderHealth,displaySnapshot]){try{fn();}catch(err){console.error(fn.name,err);}}
  render();jumpPending();});
