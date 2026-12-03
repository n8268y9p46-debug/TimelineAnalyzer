"use strict";

const $ = id => document.getElementById(id);
const tabs = [["overview","概览 / 体检"],["entities","国家实体"],["restores","复国事件"],
  ["deaths","灭亡事件"],["categories","事件分类"],["unknown","未识别原文"]];
const columns = {
  entities:["实体全名","基础国名","序号","政体","起始年","终止年","周期数","单次最长","总存续","断档总年","复国次","灭亡次","被傀儡次","傀儡他国次","同时傀儡最多","状态","末代灭亡者","宗主国","倒挂"],
  deaths:["年","月","日","被灭国","基础国名","政体","灭亡者"],
  restores:["复国年","月","日","实体","基础国名","政体","前身灭亡年","断档年","方式","推动者"],
};
const state = {lang:"zh",tab:"overview",view:0,query:"",sort:-1,reverse:false,
  report:null,filename:"",busy:false,source:"",notices:{},raw:null,restored:false,closed:false};
const example = "function recognize(text, context) {\n    if (text.startsWith('自定义：')) return {category: '自定义事件'};\n    return null;\n}";
const en = {"未选择日志":"No log selected","游戏导出的 UTF-8 TXT":"UTF-8 TXT exported from the game","导入历史日志":"Import a history log",
  "选择游戏导出的 HistoryEvents TXT 文件，查看国家沿革、复国和灭亡事件。":"Choose a HistoryEvents TXT export to see state timelines, restorations and falls.",
  "上一次分析":"Previous report","恢复上一次":"Restore previous report","正在分析日志…":"Analyzing the log…","分析已关闭":"Analysis closed",
  "选择 TXT":"Choose TXT","开始分析":"Analyze","设置":"Settings","选择语言":"Language","第三方许可":"Third-party licenses",
  "关闭分析":"Close analysis","已恢复上次分析":"Last report restored","总存续排行":"Years in existence","复制原文":"Copy original",
  "上一页":"Previous","下一页":"Next","试运行":"Test","填入示例":"Insert example","试运行原文":"Sample text","保存":"Save",
  "JavaScript 识别脚本":"JavaScript recognition script","报告":"Reports","导出 CSV":"Export CSV","导出 TXT":"Export TXT",
  "重新检查识别":"Recheck unmatched","空白页":"Nothing to display","文件名":"File","帮助":"Help"};
const fr = {"未选择日志":"Aucun journal sélectionné","游戏导出的 UTF-8 TXT":"TXT UTF-8 exporté du jeu","导入历史日志":"Importer un journal",
  "选择游戏导出的 HistoryEvents TXT 文件，查看国家沿革、复国和灭亡事件。":"Choisissez un fichier HistoryEvents TXT pour explorer les chronologies des États.",
  "上一次分析":"Analyse précédente","恢复上一次":"Restaurer l’analyse","正在分析日志…":"Analyse en cours…","分析已关闭":"Analyse fermée",
  "选择 TXT":"Choisir un TXT","开始分析":"Analyser","设置":"Réglages","选择语言":"Langue","第三方许可":"Licences tierces",
  "关闭分析":"Fermer l’analyse","已恢复上次分析":"Dernière analyse restaurée","总存续排行":"Durée d’existence","复制原文":"Copier le texte",
  "上一页":"Précédente","下一页":"Suivante","试运行":"Tester","填入示例":"Insérer un exemple","试运行原文":"Texte de test","保存":"Enregistrer",
  "JavaScript 识别脚本":"Script de reconnaissance JavaScript","报告":"Rapports","导出 CSV":"Exporter en CSV","导出 TXT":"Exporter en TXT",
  "重新检查识别":"Réexaminer","空白页":"Aucune donnée","文件名":"Fichier","帮助":"Aide"};

function tr(key) {
  if (state.lang==="zh") return key;
  const translations=state.notices.translations || {};
  return (state.lang==="en"?en:fr)[key] || (translations[key] || [])[state.lang==="en"?0:1] || key;
}
function esc(value) {
  return String(value ?? "").replace(/[&<>"']/g, c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
}
function label(key) { return esc(tr(key)); }
function num(value) { return Number(value || 0).toLocaleString(state.lang); }
function post(op, fields = {}) {
  window.webkit.messageHandlers.timeline.postMessage({op,...fields});
}
function button(action, title, extra = "", css = "") {
  return '<button type="button" class="'+css+'" data-action="'+action+'" '+extra+'>'+label(title)+'</button>';
}
function title(name,value) {
  return '<div class="stat"><strong>'+esc(value)+'</strong><span>'+label(name)+'</span></div>';
}
function wrap(text) {return '<pre>'+esc(text)+'</pre>';}

const measureCanvas=document.createElement("canvas").getContext("2d");
function fitFilename(element) {
  const full=element.dataset.filename;
  if (!full) return;
  const style=getComputedStyle(element);
  measureCanvas.font=style.fontWeight+" "+style.fontSize+" "+style.fontFamily;
  const fits=text=>measureCanvas.measureText(text).width <= element.clientWidth - 2;
  if (fits(full)){element.textContent=full;return;}
  const letters=Array.from(full);
  function abbreviated(n) {
    const tail=Math.floor(n/2);
    return letters.slice(0,n-tail).join("")+"…"+(tail?letters.slice(-tail).join(""):"");
  }
  let low=0,high=letters.length;
  while(low<high){
    const n=Math.ceil((low+high)/2);
    if(fits(abbreviated(n))) low=n;else high=n-1;
  }
  element.textContent=abbreviated(low);
}
const filenames=new ResizeObserver(entries=>entries.forEach(entry=>fitFilename(entry.target)));
function filename(element, full) {
  element.dataset.filename=full;
  element.title=full;
  element.setAttribute("aria-label",full);
  filenames.observe(element);
  fitFilename(element);
}

function isCustomGame(r) {
  return r?.game === "bannerlord" || r?.game === "em2026";
}
function activeTabs() {
  return (isCustomGame(state.report) && Array.isArray(state.report.blTabs)) ? state.report.blTabs : tabs;
}
function activeColumns(tabId) {
  return (isCustomGame(state.report) && state.report.blHeaders?.[tabId]) ? state.report.blHeaders[tabId] : columns[tabId];
}

function render() {
  if ($("reportFilename")) filenames.unobserve($("reportFilename"));
  document.documentElement.lang = state.lang==="zh"?"zh-Hans":state.lang;
  $("pick").textContent=tr("选择 TXT");
  $("analyze").textContent=tr("开始分析");
  $("pick").disabled=state.busy;
  $("analyze").disabled=!state.filename || state.busy;
  $("script").disabled=state.busy;
  $("script").setAttribute("aria-label",tr("JavaScript 识别脚本"));
  $("settings").setAttribute("aria-label",tr("设置"));
  $("navigation").setAttribute("aria-label",tr("报告"));
  filename($("filename"), state.filename || state.report?.name || tr("未选择日志"));
  $("sourceHint").textContent=tr(state.filename || !state.report ? "游戏导出的 UTF-8 TXT" : "上一次分析");
  $("status").textContent=state.busy?tr("正在分析日志…"):state.restored?tr("已恢复上次分析"):
    state.report?num(state.report.total)+" "+tr("事件总数"):state.closed?tr("分析已关闭"):"iOS · 1.1.3";
  $("navigation").innerHTML=activeTabs().map(([id,name])=>button("tab",name,'data-tab="'+id+'" aria-current="'+(id===state.tab)+'"')).join("");
  if (!state.report) {
    $("content").innerHTML='<section class="empty"><h2>'+label("导入历史日志")+'</h2><p>'+
      label("选择游戏导出的 HistoryEvents TXT 文件，查看国家沿革、复国和灭亡事件。")+'</p>'+
      (state.closed?'<div class="actions">'+button("restore","恢复上一次")+'</div>':"")+'</section>';
  } else if (state.tab==="overview") {
    overview();
  } else if (state.tab==="categories") {
    $("content").innerHTML='<div class="toolbar">'+button("exportDialog","导出 CSV")+'</div>'+state.report.categories.map(cat=>button("category",cat.label,'data-id="'+cat.id+'"',"category")
      .replace('</button>','<small>'+num(cat.count)+' · '+(100*cat.count/Math.max(1,state.report.total)).toFixed(1)+'%</small></button>')).join("");
  } else if (state.tab==="unknown") {
    const cat=state.report.categories.find(c=>c.label==="未识别");
    $("content").innerHTML='<div class="toolbar">'+button("repair","重新检查识别")+
      (cat?button("category","未识别原文",' data-id="'+cat.id+'"'):"")+'</div>'+
      '<p class="muted">'+num(state.report.unrecognized)+" · "+label("未识别")+'</p>';
  } else {
    $("content").innerHTML='<div class="toolbar"><input id="filter" type="search" aria-label="'+label("筛选")+'" placeholder="'+
      label("筛选")+'" value="'+esc(state.query)+'">'+button("exportDialog","导出 CSV")+'</div><div id="tableTarget"></div>';
    table();
  }
}

function overview() {
  const report=state.report;
  if (report.game === "em2026") {
    const c = report.counts || {};
    const stats = title("主队场次", num(c.user_matches)) + title("主队胜场", num(c.user_wins)) +
      title("主队胜率", esc(c.win_rate || "0%")) + title("夺冠数", num(c.titles)) +
      title("Major 冠", num(c.major_titles)) + title("总赛事", num(c.tournaments)) +
      title("总比赛", num(c.matches)) + title("总行数", num(report.lines));
    $("content").innerHTML='<section class="summary"><h2 id="reportFilename"></h2><p>'+
      esc(report.first ?? "—")+' · '+esc(report.last || "—")+' · 电竞经理 2026 战绩'+
      '</p></section><section class="stats">'+stats+'</section>'+
      '<section class="section"><h2>战绩总览</h2>'+wrap(report.summary || "")+'</section>';
    filename($("reportFilename"),report.name);
    return;
  }
  if (report.game === "bannerlord") {
    const c = report.counts || {};
    const stats = title("王国", num(c.kingdoms)) + title("交战中", num(c.active_wars)) +
      title("关键战役", num(c.battles)) + title("事件总数", num(c.events)) +
      title("定居点", num(c.settlements)) + title("家族", num(c.clans)) +
      title("已故领主", num(c.fallen)) + title("总行数", num(report.lines));
    $("content").innerHTML='<section class="summary"><h2 id="reportFilename"></h2><p>'+
      esc(report.first ?? "—")+' · '+esc(report.last || "—")+' · 骑马与砍杀二编年史'+
      '</p></section><section class="stats">'+stats+'</section>'+
      '<section class="section"><h2>战史总览</h2>'+wrap(report.summary || "")+'</section>';
    filename($("reportFilename"),report.name);
    return;
  }
  const stats=title("事件总数",num(report.total))+title("实体总数",num(report.entities.length))+
    title("复国事件数",num(report.restorationEvents))+title("灭亡事件数",num(report.deaths.length))+
    title("存续至末",num(report.alive))+title("未识别",num(report.unrecognized))+
    title("总行数",num(report.lines))+title("年份区块",num(report.headers));
  const max=Math.max(1,...report.entities.slice(0,1).map(row=>row[8]));
  const ranking=report.entities.slice(0,8).map(row=>'<button type="button" class="ranking" data-action="detail" data-name="'+
    esc(row[0])+'"><span>'+esc(row[0])+'</span><small>'+num(row[8])+'</small><span class="track"><i style="width:'+
    (100*row[8]/max).toFixed(1)+'%"></i></span></button>').join("");
  $("content").innerHTML='<section class="summary"><h2 id="reportFilename"></h2><p>'+
    esc(report.first ?? "—")+' – '+esc(report.last || "—")+' · '+label("日志语言")+' · '+esc(report.locale.toUpperCase())+
    '</p></section><section class="stats">'+stats+'</section>'+
    (ranking?'<section class="section"><h2>'+label("总存续排行")+'</h2>'+ranking+'</section>':"");
  filename($("reportFilename"),report.name);
}

function pagination(page, count, limit, action) {
  return '<div class="paging">'+button(action,"上一页",'data-delta="-1" '+(page===0?'disabled':""))+
    '<small>'+num(count?1+page*limit:0)+'–'+num(Math.min((page+1)*limit,count))+' / '+num(count)+'</small>'+
    button(action,"下一页",'data-delta="1" '+((page+1)*limit>=count?'disabled':""))+'</div>';
}
function table() {
  const target=$("tableTarget");
  if (!target) return;
  const original=state.report[state.tab] || [];
  const fields=activeColumns(state.tab) || [];
  const isBl = isCustomGame(state.report);
  const q=state.query.trim().toLocaleLowerCase();
  const items=original.map((row,index)=>({row,index})).filter(({row})=>!q ||
    ((!isBl && state.tab==="entities")?row.slice(0,2):row).some(cell=>String(cell).toLocaleLowerCase().includes(q)));
  if (state.sort>=0) {
    const column=state.sort;
    items.sort((a,b)=>(state.reverse?-1:1)*String(a.row[column]??"").localeCompare(String(b.row[column]??""),state.lang,{numeric:true}));
  }
  const rows=items.slice(state.view*120,(state.view+1)*120);
  const header=fields.map((field,index)=>'<th>'+button("sort",field,'data-column="'+index+'"').replace('</button>',
    (state.sort===index?(state.reverse?" ▼":" ▲"):"")+'</button>')+'</th>').join("");
  const html=rows.map(({row,index})=>'<tr>'+fields.map((_,column)=>{
    const cell=esc(row[column]??"—");
    if (isBl) {
      if ((state.tab==="entities" || state.tab==="settlements") && column===0)
        return '<td><button type="button" data-action="detail" data-name="'+esc(row[0])+'">'+cell+'</button></td>';
      if (state.tab==="restores" && column===1)
        return '<td><button type="button" data-action="detail" data-name="'+esc(row[1]+" vs "+row[2])+'">'+cell+'</button></td>';
      if ((state.tab==="ruler" || state.tab==="battles" || state.tab==="deaths") && column===0)
        return '<td><button type="button" data-action="event" data-index="'+index+'">'+cell+'</button></td>';
      return '<td>'+cell+'</td>';
    }
    if (state.tab==="entities" && column===0) return '<td><button type="button" data-action="detail" data-name="'+esc(row[0])+'">'+cell+'</button></td>';
    if (state.tab!=="entities" && column===3) return '<td><button type="button" data-action="event" data-index="'+index+'">'+cell+'</button></td>';
    return '<td>'+cell+'</td>';
  }).join("")+'</tr>').join("");
  target.innerHTML='<div class="table"><table><thead><tr>'+header+'</tr></thead><tbody>'+html+
    '</tbody></table></div>'+pagination(state.view,items.length,120,"tablePage");
}

function dialog(title, html) {
  $("dialogTitle").textContent=tr(title);
  $("dialogBody").innerHTML=html;
  const element=$("dialog");
  if (element.hasAttribute("open")) return;
  if (typeof element.showModal==="function") element.showModal();
  else {element.classList.add("fallback");element.setAttribute("open","");}
}
function closeDialog() {
  const element=$("dialog");
  if (typeof element.close==="function") element.close();
  else element.removeAttribute("open");
}
function rawPage() {
  if (!state.raw) return;
  post("page",{id:state.raw.id,offset:state.raw.page*200,filter:state.raw.filter});
}
function showCategory(id) {
  const found=state.report.categories.find(c=>c.id===id);
  if (!found) return;
  state.raw={id,page:0,filter:""};
  dialog(found.label,'<div class="toolbar"><input id="rawFilter" type="search" aria-label="'+label("筛选")+
    '" placeholder="'+label("筛选")+'">'+button("rawExport","导出 TXT")+'</div><div id="rawResults"></div>');
  rawPage();
}
function showDetail(data) {
  if (data && data.bannerlord_detail) {
    dialog(data.bannerlord_detail.title || "编年史时间轴", wrap(data.bannerlord_detail.text || ""));
    return;
  }
  const e=data.entity;
  const cycles=data.cycles.map(c=>esc(c.start)+" → "+esc(c.end)+(c.inferred?" · "+label("推断"):"")).join("\n");
  const timed=e.history.map(event=>({date:event.date,text:event.kind+" "+event.actor+"\n"+event.raw}));
  if (e.found!=null) timed.push({date:[e.found,0,0],text:tr("建国")});
  for (const [year,actor] of e.puppet) timed.push({date:[year,0,0],text:tr("傀儡")+" "+actor});
  for (const [year,actor] of e.independent) timed.push({date:[year,0,0],text:tr("独立")+" "+actor});
  timed.sort((a,b)=>a.date[0]-b.date[0] || a.date[1]-b.date[1] || a.date[2]-b.date[2]);
  dialog(e.name,'<p class="muted">'+esc(e.base)+' · '+esc(e.form)+' · '+label(data.alive?"存续":"已灭亡")+
    '</p><section class="section"><h2>'+label("周期与断档")+'</h2><pre>'+cycles+'</pre></section>'+
    '<section class="section"><h2>'+label("年表（按时间）")+'</h2>'+timed.map(event=>'<div class="raw">'+
      wrap(event.date.join(" · ")+"  "+event.text)+'</div>').join("")+'</section>');
}
function settings() {
  const language='<label>'+label("选择语言")+' <select id="language">'+
    [["zh","中文"],["en","English"],["fr","Français"]].map(([key,name])=>
      '<option value="'+key+'" '+(state.lang===key?"selected":"")+'>'+name+'</option>').join("")+'</select></label>';
  dialog("设置",language+'<div class="actions">'+button("notice","关于本工具")+button("license","第三方许可")+
    button("help","帮助")+button("debug","Debug")+button("closeReport","关闭分析","", "danger")+'</div>');
}
function script() {
  const messages={
    zh:"仅处理内置规则未识别的事件。recognize(text, context) 可返回 null、自定义分类对象 {category: '…'}，或供内置规则重新识别的单行文本。context 包含 year、month、day、language。清空并保存可停用脚本。",
    en:"Runs on unmatched events. Return null, {category: '…'}, or a replacement line for the built-in rules. The context includes year, month, day and language. Clear and save to disable.",
    fr:"Traite les événements non reconnus. Renvoyez null, {category: '…'} ou une ligne pour les règles intégrées. Le contexte contient year, month, day et language.",
  };
  dialog("JavaScript 识别脚本",'<p>'+esc(messages[state.lang])+'</p><textarea id="code" aria-label="'+
    label("JavaScript 识别脚本")+'" autocapitalize="off" autocorrect="off" spellcheck="false">'+esc(state.source)+
    '</textarea><div class="actions"><input id="sample" aria-label="'+label("试运行原文")+'" placeholder="'+
    label("试运行原文")+'">'+button("example","填入示例")+button("test","试运行")+button("saveScript","保存","", "primary")+
    '</div><pre id="scriptOutput" aria-live="polite"></pre>');
}

const AI_PRESETS=[
  ["《史记》风卡拉迪亚通史","请根据提供的战史数据，用半文半白、类似《史记》/《资治通鉴》的史家笔法，撰写一篇结构严谨的编年史通史：分为「天下大势」「核心血战纪实」「名城兴替」「英烈与斩首录」「主角列传」五个章节，严禁编造数据中不存在的城池、人名或数字。"],
  ["当前战局深度战略推演","请作为军事参谋，深度分析当前正在进行的每一场战争：对比双方伤亡、攻城战绩、军力与多线作战压力，指出当前最危险的战线、最值得优先夺取的战略要地，以及给主角家族的下一步具体作战与外交建议。"],
  ["最惨烈战争与转折点复盘","请从数据中挑出伤亡最惨重、影响最深远的 2~3 场战争或关键战役，逐场复盘其起因、转折点、双方伤亡交换比、城池得失以及对后续大陆格局的连锁影响。"],
  ["列强兴衰与政治风波总结","请总结各大王国的兴衰轨迹（含已覆灭王国与豪门叛逃/城池叛乱），点评谁是当前卡拉迪亚真正霸主、谁已显露颓势，并梳理斩首/战死领主事件背后的派系恩怨。"],
  ["自由提问（在下方输入）",""]
];
function openAiDialog(cfg={}) {
  const opts=AI_PRESETS.map(([n],i)=>'<option value="'+i+'">'+esc(n)+'</option>').join("");
  dialog("AI 执笔 / 外部 API",
    '<p class="muted">直连 OpenAI / DeepSeek / 通义千问等 OpenAI 兼容接口（API Key 本地混淆保存）</p>'+
    '<div class="field"><label>API Base URL</label><input id="aiUrl" type="url" value="'+esc(cfg.baseUrl||"https://api.openai.com/v1")+'" placeholder="https://api.deepseek.com/v1"></div>'+
    '<div class="field"><label>API Key</label><input id="aiKey" type="password" value="'+esc(cfg.apiKey||"")+'" placeholder="sk-..."></div>'+
    '<div class="field"><label>模型名</label><input id="aiModel" type="text" value="'+esc(cfg.model||"gpt-4o-mini")+'" placeholder="gpt-4o-mini / deepseek-chat"></div>'+
    '<div class="field"><label>提示词预设</label><select id="aiPreset">'+opts+'</select></div>'+
    '<div class="field"><label>补充问题（可选）</label><textarea id="aiQuestion" rows="3" placeholder="留空则按上方预设生成"></textarea></div>'+
    '<div class="actions">'+button("aiTest","测试连接")+button("aiAsk","开始 AI 执笔","","primary")+button("aiCopy","复制结果")+'<small id="copyState"></small></div>'+
    '<pre id="aiOutput" style="white-space:pre-wrap;margin-top:10px">就绪：填好 API 信息后点击「测试连接」或「开始 AI 执笔」。</pre>');
}

window.timelineReceive=(event,value)=>{
  switch (event) {
    case "aiConfig": openAiDialog(value || {}); break;
    case "aiResult": if ($("aiOutput")) $("aiOutput").textContent=(value && value.text) || ""; break;
    case "settings":
      state.lang=value.lang; state.source=value.source; state.notices=value.notices; render();
      break;
    case "picked": state.filename=value; render(); break;
    case "busy": state.busy=value; render(); break;
    case "report":
    case "restored":
      state.report=value; state.restored=event==="restored"; state.tab="overview"; state.closed=false; render(); break;
    case "repaired":
      state.report=value.report; render();
      dialog("重新检查完成",wrap(num(value.count)+" · "+tr("已归类"))); break;
    case "closed":
      state.report=null;state.filename="";state.restored=false;state.closed=!value;state.tab="overview";render();break;
    case "detail": showDetail(value.value); break;
    case "page": {
      const request=value.request;
      if (!state.raw || !$("rawResults") || request.id!==state.raw.id || request.filter!==state.raw.filter ||
          request.offset!==state.raw.page*200) return;
      $("rawResults").innerHTML=value.value.lines.map(line=>'<div class="raw">'+wrap(line)+'</div>').join("")+
        pagination(state.raw.page,value.value.total,200,"rawPage");
      break;
    }
    case "scriptSaved": state.source=value; closeDialog(); break;
    case "copied": if ($("copyState")) $("copyState").textContent=tr("已复制到剪贴板");break;
    case "test": if ($("scriptOutput")) $("scriptOutput").textContent=JSON.stringify(value.value); break;
    case "debug":
      dialog("Debug",wrap("Timeline Analyzer 1.1.3\nRust · iOS\nQuickJS-ng 0.18.0\n"+
        (state.notices.valid ? "Self-check passed" : "Self-check failed")+"\nRules: "+value.value.rules+"\ndebug@hullcity.org.uk"));
      break;
    case "error":
      if ($("scriptOutput")) $("scriptOutput").textContent=value;
      else dialog("提示",wrap(value));
      break;
  }
};

function guarded(op, fields={}) {
  post(op,fields);
}
let pending;
let searchTimer;
$("pick").onclick=()=>post("pick");
$("analyze").onclick=()=>guarded("analyze");
if ($("aiBtn")) $("aiBtn").onclick=()=>post("aiLoadConfig");
$("script").onclick=script;
$("settings").onclick=settings;
$("dismiss").onclick=closeDialog;
document.addEventListener("change",event=>{
  if (event.target.id==="language") {state.lang=event.target.value;post("lang",{value:state.lang});render();settings();}
});
document.addEventListener("input",event=>{
  if (event.target.id==="filter") {state.query=event.target.value;state.view=0;table();}
  if (event.target.id==="rawFilter" && state.raw) {
    state.raw.filter=event.target.value.trim();state.raw.page=0;
    clearTimeout(searchTimer);searchTimer=setTimeout(rawPage,180);
  }
});
document.addEventListener("click",event=>{
  const target=event.target.closest("[data-action]");
  if (!target) return;
  const {action,tab,id,name,delta,column,index,level}=target.dataset;
  switch (action) {
    case "tab": state.tab=tab;state.query="";state.sort=-1;state.view=0;render();break;
    case "sort": state.reverse=state.sort===Number(column)&&!state.reverse;state.sort=Number(column);state.view=0;table();break;
    case "tablePage":state.view+=Number(delta);table();break;
    case "rawPage":if(state.raw){state.raw.page+=Number(delta);rawPage();}break;
    case "category":showCategory(Number(id));break;
    case "detail":post("detail",{name});break;
    case "event": {
      const row=state.report[state.tab][Number(index)];
      dialog("事件原文",'<pre id="eventText">'+esc(row[row.length-1])+'</pre><div class="actions">'+
        button("copy","复制原文")+'<small id="copyState" aria-live="polite"></small></div>');break;
    }
    case "copy":post("copy",{value:$("eventText").textContent});break;
    case "exportDialog":
      if (isCustomGame(state.report) || state.tab!=="entities") guarded("export",{kind:state.tab});
      else dialog("导出国家实体表",'<div class="actions">'+button("export","简单",'data-level="0"')+
        button("export","标准",'data-level="1"')+button("export","详细",'data-level="2"')+'</div>');
      break;
    case "export":closeDialog();guarded("export",{kind:"entities",level:Number(level)});break;
    case "rawExport":guarded("export",{id:state.raw.id,filter:state.raw.filter});break;
    case "repair":post("repair");break;
    case "notice":dialog("关于本工具",wrap(state.notices.notice?.[state.lang] || ""));break;
    case "license":dialog("第三方许可",wrap(state.notices.license || ""));break;
    case "help":dialog("语言支持说明",wrap(state.notices.help?.[state.lang] || ""));break;
    case "debug":post("debug");break;
    case "closeReport":closeDialog();post("closeReport");break;
    case "restore":post("restore");break;
    case "example":if(!$("code").value || $("code").value===state.source){$("code").value=example;$("sample").value="自定义：边境节庆";}break;
    case "test":post("test",{script:$("code").value,sample:$("sample").value});break;
    case "saveScript":post("saveScript",{script:$("code").value});break;
    case "aiTest":
      if ($("aiOutput")) $("aiOutput").textContent="正在测试 API 连接…";
      post("aiTest",{baseUrl:$("aiUrl").value,apiKey:$("aiKey").value,model:$("aiModel").value});
      break;
    case "aiAsk": {
      const sum=state.report?.summary || "";
      if (!sum) { if ($("aiOutput")) $("aiOutput").textContent="请先导入并分析一份日志文件后再调用 AI 执笔。"; break; }
      const idx=Number($("aiPreset").value)||0;
      const custom=$("aiQuestion").value.trim();
      const q=custom || (AI_PRESETS[idx] && AI_PRESETS[idx][1]) || AI_PRESETS[0][1];
      if ($("aiOutput")) $("aiOutput").textContent="正在请求大模型撰写战史分析，请稍候…";
      post("aiAsk",{baseUrl:$("aiUrl").value,apiKey:$("aiKey").value,model:$("aiModel").value,question:q,summary:sum});
      break;
    }
    case "aiCopy": if ($("aiOutput")) post("copy",{value:$("aiOutput").textContent}); break;
    case "continue":closeDialog();if(pending){const run=pending;pending=null;run();}break;
  }
});
render();
post("ready");
