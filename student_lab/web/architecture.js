"use strict";

let focusField = null, previewCase = 1, previewSerial = 0, previewTimer, previewKey = "";
let processorKey = "", jsonExperiment = null, previewedCpu = null;

function compatibleFields(model, experiment) {
  const cpus = experiment.sweep.cpu ?? [experiment.parameters.cpu ?? model.base.cpu];
  return model.fields.filter(k => !model.availability?.[k] || (cpus.length && cpus.every(c => model.availability[k].includes(cpuFamily(c,experiment)))));
}
function currentFields() { return compatibleFields(current(), doc); }
function formExperiment() {
  const cpus=doc.sweep.cpu ?? [doc.parameters.cpu];
  const availability=current().availability ?? {};
  const out={...doc,parameters:Object.fromEntries(Object.entries(doc.parameters).filter(([k])=>!availability[k] || cpus.some(c=>availability[k].includes(cpuFamily(c,doc)))))};
  const ids=new Set([doc.parameters.cpu,...cpus]), profiles=Object.fromEntries([...ids].filter(k=>profileFor(k,doc)).map(k=>[k,profileFor(k,doc)]));
  if(Object.keys(profiles).length)out.processors=profiles;else delete out.processors;
  return out;
}
function processorControls() {
  const source = mode === "json" ? jsonExperiment : doc;
  const host = $("cpu-controls");
  if (!source) { host.hidden=true; processorKey=""; return; }
  host.hidden=false;
  const model=info.lessons[source.lesson], cpus=processorOptions(model,source), compared=Object.hasOwn(source.sweep,"cpu");
  const selected=compared ? source.sweep.cpu : [source.parameters.cpu ?? model.base.cpu];
  const signature=JSON.stringify([source.lesson,selected,cpus,mode,compared,source.parameters.cores,source.sweep.cores]);
  if (signature===processorKey) return;
  processorKey=signature;
  const oldFocus=host.contains(document.activeElement) ? document.activeElement.id : null;
  host.replaceChildren();
  const header=el("div",null,"processor-head");
  const label=el("strong",translateUI("مدل پردازنده")); header.append(icon("chip"),label); host.append(header);
  if (cpus.length>1 && mode==="form") {
    const toggle=el("div",null,"processor-modes");toggle.setAttribute("role","group");toggle.setAttribute("aria-label",translateUI("روش انتخاب پردازنده"));
    [[false,translateUI("یک مدل")],[true,translateUI("مقایسه")]].forEach(([multi,text])=>{
      const b=button(text,()=>{
        if (multi===compared) return;
        if (multi && Object.keys(doc.sweep).length>=3) { feedback(translateUI("ابتدا یکی از سه محور مقایسه را حذف کنید.")); return; }
        if (multi) doc.sweep.cpu=selected.some(id=>profileFor(id,source)) ? [...new Set([...selected,cpuFamily(selected[0],source)])] : [...model.cpus];
        else { doc.parameters.cpu=selected.includes(previewedCpu)?previewedCpu:selected[0] ?? cpus[0]; delete doc.sweep.cpu; }
        changeProcessor();
      });
      b.id=multi?"cpu-compare":"cpu-single"; b.setAttribute("aria-pressed",String(multi===compared));toggle.append(b);
    });header.append(toggle);
    if (compared) {
      const choices=el("div",null,"cpu-choices");choices.setAttribute("role","group");choices.setAttribute("aria-label",translateUI("پردازنده‌های تحت مقایسه"));
      for (const id of cpus) {
        const c=el("input"); c.type="checkbox";c.id="cpu-choice-"+id;c.checked=selected.includes(id);
        const item=el("label");item.title=profileFor(id,source)?.simobject ?? info.processors[id]?.[1];item.append(c,el("bdi",cpuName(id,source)));
        c.onchange=()=>{doc.sweep.cpu=c.checked ? [...selected,id] : selected.filter(k=>k!==id);changeProcessor(c.checked ? id : previewedCpu);};
        choices.append(item);
      }
      host.append(choices);
    } else {
      const select=selectField({options:Object.fromEntries(cpus.map(id=>[id,cpuName(id,source)]))},selected[0]);
      select.id="base-cpu";select.setAttribute("aria-label",translateUI("مدل پردازنده"));select.dir="ltr";
      select.onchange=()=>{doc.parameters.cpu=select.value;changeProcessor();};host.append(select);
    }
  } else {
    const fixed=el("div",selected.map(id=>cpuName(id,source)).join(" / "),"cpu-fixed");fixed.dir="ltr";host.append(fixed);
  }
  const help = cpus.length===1 ? translateUI("این آزمایش به ساختار داخلی همین پردازنده وابسته است.") :
    !compared && selected.length ? (profileFor(selected[0],source)?.simobject ?? info.processors[selected[0]]?.[1]) : translateUI("هر مدل انتخاب‌شده، همین برنامه را جداگانه اجرا می‌کند.");
  host.append(el("small",help,"cpu-help"));
  if (cpus.length===1 && mode==="form") host.append(button(translateUI("انتخاب مدل در کارگاه پردازنده‌ها"),()=>openLesson("cpu",true),"cpu-workshop"));
  if(mode==="form") {
    const add=button(translateUI("ساخت یا افزودن پردازنده"),openProcessor,"profile-open","plus");add.id="add-processor";host.append(add);
  }
  host.append(coreCountControls(source));
  if (oldFocus) $(oldFocus)?.focus({preventScroll:true});
}
function changeProcessor(preferred = null) {
  const allowed=currentFields(), removed=Object.keys(doc.sweep).filter(k=>!allowed.includes(k));
  removed.forEach(k=>delete doc.sweep[k]);
  focusField="cpu";
  const axes=Object.keys(doc.sweep), index=doc.sweep.cpu?.indexOf(preferred) ?? -1;
  const stride=axes.slice(axes.indexOf("cpu")+1).reduce((n,k)=>n*doc.sweep[k].length,1);
  previewCase=index>0 ? 1+index*stride : 1;
  renderAxes();renderFields(true);
  if(!doc.sweep.cpu && doc.lesson==="cpu"){
    const knob=({o3:"iq",minor:"minor_width",atomic:"atomic_width",noncaching:"atomic_width"})[cpuFamily(doc.parameters.cpu,doc)];
    const group=$("field-"+knob)?.closest("details");if(group)group.open=true;
  }
  bump();
  feedback(removed.length ? translateUI("محور ناسازگار با این پردازنده از مقایسه برداشته شد. ")+removed.map(k=>info.fields[k].label).join(translateUI("، ")) : "");
}

function svgPiece(tag, props, label) {
  const node=document.createElementNS("http://www.w3.org/2000/svg",tag);
  Object.entries(props).forEach(([k,v])=>node.setAttribute(k,String(v)));
  if (label!=null) node.textContent=label;
  return node;
}
function circuit(scene, onPart) {
  const svg=svgPiece("svg",{viewBox:"0 0 "+scene.width+" "+scene.height,dir:"ltr",role:onPart?"group":"img",
    "aria-label":translateUI("نمای شماتیک معماری، ")+scene.part});
  svg.append(svgPiece("title",{},scene.part+" · "+scene.explanation));
  scene.edges.forEach(points=>{
    const d=points.map(p=>p.join(",")).join(" ");
    svg.append(svgPiece("polyline",{points:d,fill:"none",stroke:"#81b9bb","stroke-width":2}));
    const [x,y]=points.at(-1), [px,py]=points.at(-2);
    const angle=Math.atan2(y-py,x-px)*180/Math.PI;
    svg.append(svgPiece("path",{d:"M -6 -3 L 0 0 L -6 3",transform:"translate("+x+" "+y+") rotate("+angle+")",stroke:"#a5dad1",fill:"none","stroke-width":2}));
  });
  for (const n of scene.nodes) {
    const active=n.key===scene.target || n.changed;
    const g=svgPiece("g",{transform:"translate("+n.x+" "+n.y+")",class:"circuit-part"+(active?" is-active":""),"data-part":n.key});
    const canEdit=onPart && n.fields.some(k=>currentFields().includes(k));
    if(canEdit) {
      g.setAttribute("tabindex","0");g.setAttribute("role","button");g.setAttribute("aria-label",translateUI("تنظیم ")+n.name);
      const choose=()=>onPart(n);
      g.addEventListener("click",choose);g.addEventListener("keydown",ev=>{if(["Enter"," "].includes(ev.key)){ev.preventDefault();choose();}});
    }
    g.append(svgPiece("title",{},n.name+(n.measured?" · "+n.measured:"")+(canEdit?translateUI(" · رفتن به تنظیمات"):"")));
    g.append(svgPiece("rect",{x:1,y:1,width:104,height:75,rx:8,fill:active?"#204452":"#193744",
      stroke:active?"#ffd68f":"#65858e","stroke-width":active?2.8:1.2,class:"part-frame"}));
    const art=svgPiece("g",{transform:n.reading?"translate(22 3) scale(.83)":"translate(15 7)"});
    for(const shape of n.glyph) {
      if(shape[0]==="rect") {
        const [,x,y,w,h,fill,rx]=shape;art.append(svgPiece("rect",{x,y,width:w,height:h,fill,rx}));
      } else {
        const [,pts,stroke,width]=shape;art.append(svgPiece("polyline",{points:pts.map(p=>p.join(",")).join(" "),fill:"none",stroke,"stroke-width":width,"stroke-linejoin":"round"}));
      }
    }
    g.append(art,svgPiece("text",{x:53,y:n.reading?45:56,"text-anchor":"middle",class:"part-name"},n.title),
      svgPiece("text",{x:53,y:n.reading?58:70,"text-anchor":"middle",class:"part-size"},n.value));
    if(n.reading)g.append(svgPiece("text",{x:53,y:72,"text-anchor":"middle",class:"part-reading"},n.reading));
    if(active)g.append(svgPiece("rect",{x:6,y:5,width:6,height:6,rx:2,fill:"#ffd68f"}));svg.append(g);
  }
  return svg;
}
const partNotes = {
  ruby:translateUI("کنترلر Ruby وضعیت خط را نگه می‌دارد. در MI_example دسترسی از هستهٔ دیگر می‌تواند مالکیت را منتقل کند."),
  noc:translateUI("Garnet پیام‌های درخواست و پاسخ را به صورت فلیت از پیوندهای شبکه عبور می‌دهد."),
  directory:translateUI("دایرکتوری درخواست خط را به مالک آن یا به حافظه هدایت می‌کند."),
  work:translateUI("برنامهٔ مهمان دستورها و نشانی‌های دسترسی را تولید می‌کند."),
  core:translateUI("هسته دستور را اجرا می‌کند و برای واکشی کد یا خواندن و نوشتن داده درخواست می‌فرستد."),
  l1d:translateUI("خط داده ابتدا در کش خصوصی هسته جست‌وجو می‌شود. در صورت پیدا شدن، پاسخ از همین سطح برمی‌گردد."),
  l1i:translateUI("واحد واکشی، خط دستور را در کش خصوصی کد جست‌وجو می‌کند."),
  l3:translateUI("آخرین کش مشترک درخواست را بررسی می‌کند. برخورد در L3 می‌تواند یک مراجعه به DRAM را حذف کند."),
  l2:translateUI("اگر خط در L1 پیدا نشود، درخواست می‌تواند از L2 پاسخ بگیرد."),
  dram:translateUI("کنترلر حافظه به حافظهٔ اصلی دسترسی دارد. درخواست‌های خارج از کش می‌توانند به اینجا برسند."),
  prefetch:translateUI("پیش‌واکش، خطی را پیش از تقاضای برنامه برای سطح انتخاب‌شده درخواست می‌کند."),
  fetch1:translateUI("مرحلهٔ اول Minor بلوک دستورها را از حافظه درخواست می‌کند."),
  fetch2:translateUI("مرحلهٔ دوم Minor دستورها را از بلوک واکشی‌شده جدا کرده و به رمزگشایی می‌فرستد."),
  fetch:translateUI("واحد واکشی از نشانی مسیر فعلی، دستور می‌گیرد."),decode:translateUI("رمزگشا دستور واکشی‌شده را برای مرحلهٔ بعد آماده می‌کند."),
  predict:translateUI("پیش‌بین مسیر احتمالی بعدی را به واحد واکشی پیشنهاد می‌کند."),
  rename:translateUI("ثبات‌های معماری به ثبات‌های فیزیکی نگاشت می‌شوند تا وابستگی‌های کاذب مانع اجرا نشوند."),
  dispatch:translateUI("دستور به صف مناسب برای ادامهٔ پردازش فرستاده می‌شود."),
  iq:translateUI("دستور منتظر آماده‌شدن عملوندها و امکان صدور می‌ماند."),lq:translateUI("صف، درخواست بارگذاری را تا رسیدن داده دنبال می‌کند."),
  rob:translateUI("دستورها در ترتیب اصلی ثبت می‌شوند، حتی اگر ترتیب اجرای آن‌ها فرق کند."),
  issue:translateUI("دستورهای آماده برای اجرا انتخاب می‌شوند."),execute:translateUI("واحد اجرا عملیات دستور را انجام می‌دهد."),
  commit:translateUI("نتیجهٔ دستورها به ترتیب برنامه نهایی می‌شود."),sram:translateUI("تعداد بیت‌های داده و اندازهٔ سلول، مساحت تخمینی آرایه را مشخص می‌کنند."),
  cacti:translateUI("مدل فیزیکی کش با ظرفیت و هندسهٔ انتخابی، انرژی دسترسی و مساحت را برآورد می‌کند.")
};
function walkControls(scene, diagram) {
  const panel=el("div",null,"walk-controls"), note=el("span");note.setAttribute("role","status");
  const next=button(translateUI("راهنمای گام‌به‌گام شکل"),advance,"walk-next","nodes");
  const end=button(translateUI("بستن راهنما"),reset,"walk-end");end.hidden=true;
  let index=-1;
  function reset(){
    index=-1;diagram.querySelector(".walk-node")?.classList.remove("walk-node");
    next.replaceChildren(icon("nodes"),translateUI("راهنمای گام‌به‌گام شکل"));end.hidden=true;note.textContent="";
  }
  function advance(){
    if(index+1>=scene.walk.length){reset();return;}
    diagram.querySelector(".walk-node")?.classList.remove("walk-node");
    const id=scene.walk[++index], part=scene.nodes.find(n=>n.key===id);
    diagram.querySelector('[data-part="'+id+'"]')?.classList.add("walk-node");
    note.textContent=translateUI("گام ")+format(index+1)+translateUI(" از ")+format(scene.walk.length)+" · "+part.name+" — "+partNotes[id]+(part.measured?" "+part.measured:"");
    next.textContent=index+1===scene.walk.length?translateUI("پایان مرور"):translateUI("گام بعد");end.hidden=index+1===scene.walk.length;
  }
  panel.append(next,end,note);return panel;
}
function mapLabel(pic) {
  const label=el("strong",pic.part+" · "+info.fields[pic.field].label+" ");
  const value=el("bdi",pic.value+(pic.unit?" "+pic.unit:""));label.append(value);return label;
}

function pickPart(node) {
  const candidates=node.fields.filter(k=>currentFields().includes(k));
  const field=candidates.includes(focusField)?focusField:candidates.find(k=>Object.hasOwn(doc.sweep,k)) ?? candidates[0];
  if(!field)return;
  focusField=field;
  let input;
  if(field==="cpu")input=$("base-cpu") ?? $("cpu-controls").querySelector("input,button");
  else input=$("axis-values-"+field) ?? document.querySelector('#axes .axis[data-field="'+field+'"] input') ?? $("field-"+field);
  if(input) { const details=input.closest("details");if(details)details.open=true;input.focus(); }
  updateArchitecture();
}
let workInternals;
function resetArchitecture() {
  $("work-internals").hidden=true;workInternals=null;
  focusField=null;previewCase=1;previewKey="";processorKey="";jsonExperiment=null;previewedCpu=null;
}
function updateArchitecture() {
  processorControls();
  const source=mode==="json"?jsonExperiment:formExperiment();
  const available=source ? compatibleFields(info.lessons[source.lesson],source) : [];
  const field=available.includes(focusField)?focusField:null;
  const count=mode==="json"?jsonState.count:formSummary().total;
  const okay=source && (mode==="json"?!jsonState.error && count!=null:!formSummary().error);
  if(previewCase>count || previewCase<1)previewCase=1;
  const key=okay ? JSON.stringify([source,field,previewCase,mode]) : "invalid";
  if(previewKey===key)return;
  previewKey=key;clearTimeout(previewTimer);const serial=++previewSerial;
  const map=$("diagram"), caption=$("map-caption");
  const stand=$("work-internals");
  if(!okay) {
    stand.hidden=true;
    $("tune-cpu").hidden=true;previewedCpu=null;
    map.replaceChildren();$("map-walk").replaceChildren();$("map-case-label").hidden=true;
    caption.textContent=mode==="json" && !jsonState.error?translateUI("در حال بررسی تنظیمات…"):translateUI("با اصلاح ورودی، نقشهٔ همین تنظیمات نمایش داده می‌شود.");
    return;
  }
  previewTimer=setTimeout(async()=>{
    try {
      const data=await request("/api/architecture",{experiment:source,field,case:previewCase});
      if(serial!==previewSerial)return;
      const pic=data.scene;previewedCpu=pic.processor;
      if(!workInternals){workInternals=hardwareInspector("work-structure");stand.replaceChildren(workInternals.root);}
      stand.hidden=false;workInternals.update(pic,null,translateUI("پیش‌نمایش تنظیمات")+translateUI(" · حالت ")+format(data.case));
      $("tune-cpu").hidden=mode!=="form" || !doc.sweep.cpu || doc.lesson!=="cpu";
      map.replaceChildren(circuit(pic,mode==="form"?pickPart:null));
      caption.replaceChildren(mapLabel(pic),el("span",pic.explanation));
      $("map-walk").replaceChildren(walkControls(pic,map));
      const picker=$("map-case");picker.replaceChildren();
      data.cases.forEach((v,i)=>{const o=el("option",translateUI("حالت ")+format(i+1)+(v?" · "+v:""));o.value=i+1;picker.append(o);});
      picker.value=data.case;$("map-case-label").hidden=data.cases.length<2;
      $("view-edit-map").textContent=translateUI("روی نقشه · ")+pic.part;
    } catch(e) { if(serial===previewSerial){stand.hidden=true;map.replaceChildren();caption.textContent=e.message;previewKey="";} }
  },50);
}
function architectureResult(state, data) {
  const panel=el("section",null,"arch-result");panel.setAttribute("aria-label",translateUI("تغییر در معماری"));
  const heading=el("div",null,"arch-result-head"), name=el("h2",translateUI("تغییر در معماری"));
  name.prepend(icon("nodes"));heading.append(name);panel.append(heading);
  const doc=data.experiment, model=info.lessons[doc.lesson];
  const axes=Object.keys(doc.sweep);
  const keys=axes.length ? axes : compatibleFields(model,doc);
  const fieldLabel=el("label",translateUI("پارامتر روی نقشه")),fieldSelect=selectField({options:Object.fromEntries(keys.map(k=>[k,info.fields[k].label]))},keys[0]);
  fieldSelect.id="structure-result-field";fieldLabel.append(fieldSelect);
  const caseLabel=el("label",translateUI("حالت اندازه‌گیری")),caseSelect=el("select");
  for (const r of data.rows){
    const settings=Object.entries(r.settings).map(([k,v])=>String(settingLabel(k,v,doc))+(info.fields[k].unit?" "+info.fields[k].unit:""));
    const o=el("option",translateUI("حالت ")+format(r.case)+(settings.length?" · "+settings.join(translateUI("، ")):""));
    o.value=r.case;caseSelect.append(o);
  }
  caseSelect.id="structure-result-case";caseLabel.append(caseSelect);heading.append(fieldLabel,caseLabel);
  const timeline=el("div");if(data.workload==="coherence")panel.append(timeline);
  const figure=el("figure",null,"measured-figure"), controls=el("div",null,"frame-tabs");
  const legend=el("small",translateUI("عددهای طلایی روی قطعه‌ها از آمار همین حالت‌اند."),"reading-legend");
  controls.setAttribute("role","group");controls.setAttribute("aria-label",translateUI("نمای مرجع و حالت انتخابی"));
  const diagram=el("div",null,"circuit"),caption=el("figcaption",null,"map-caption");
  const walk=el("div");figure.append(controls,diagram,caption,legend,walk);panel.append(figure);
  const inside=hardwareInspector("result-structure");inside.root.hidden=true;panel.append(inside.root);
  const evidence=el("div",null,"arch-evidence");evidence.setAttribute("aria-live","polite");panel.append(evidence);
  let generation=0, selected=null;
  function show(view) {
    selected=view.selected.case;caseSelect.value=selected;fieldSelect.value=view.field;
    const frames=[view.reference,view.selected].filter(Boolean);
    const buttons=[];
    function display(i) {
      const frame=frames[i], pic=frame.scene;
      const label=pic.hardware_source==="recorded"?translateUI("پیکربندی ثبت‌شدهٔ gem5"):translateUI("تنظیمات ذخیره‌شدهٔ آزمایش");
      const row=data.rows.find(r=>r.case===frame.case);
      if(row?.coherence)timeline.replaceChildren(coherenceTimeline(row,state.id));
      inside.update(pic,row?.metrics,label+translateUI(" · حالت ")+format(frame.case));
      buttons.forEach((b,j)=>b.setAttribute("aria-pressed",String(i===j)));
      diagram.replaceChildren(circuit(pic));
      caption.replaceChildren(mapLabel(pic),el("span",pic.explanation));
      walk.replaceChildren(walkControls(pic,diagram));
    }
    controls.replaceChildren();
    frames.forEach((f,i)=>{
      const b=button((view.reference && i===0 ? translateUI("مرجع") : translateUI("انتخابی"))+translateUI(" · حالت ")+format(f.case),()=>display(i));
      buttons.push(b);controls.append(b);
    });
    display(frames.length-1);
    evidence.replaceChildren();
    const compare=Boolean(view.reference);
    const line=el("p",compare ? translateUI("مقایسهٔ حالت ")+format(view.reference.case)+translateUI(" با حالت ")+format(selected)+(view.field==="cpu" && doc.processors?translateUI(" با تغییر پردازندهٔ انتخابی."):translateUI(" با ثابت بودن سایر تنظیمات.")) :
      translateUI("اندازه‌گیری همین حالت از آمار gem5."),"evidence-context");
    evidence.append(line);
    if(view.finding)evidence.append(el("p",view.finding,"arch-finding"));
    const grid=el("div",null,"evidence-grid");
    for(const entry of view.evidence){
      const metric=el("div",null,"evidence-item"), v=entry.value, before=entry.before;
      metric.append(el("span",entry.label+(entry.unit?" ("+entry.unit+")":"")));
      const values=el("div",null,"evidence-values");
      if(compare) values.append(el("bdi",compactValue(before)),el("span","←"),el("bdi",compactValue(v)));
      else values.append(el("bdi",compactValue(v)));
      metric.append(values);
      if(compare && before!=null && v!=null){
        const diff=v-before;metric.append(el("small",diff ? compactValue(Math.abs(diff))+(entry.unit==="%"?translateUI(" واحد درصد "):" ")+(diff>0?translateUI("افزایش"):translateUI("کاهش")) : translateUI("بدون تغییر")));
      }else if(v==null || (compare && before==null))metric.append(el("small",translateUI("برای این مدل ثبت نشده است")));
      grid.append(metric);
    }
    evidence.append(grid);
  }
  async function load(field,which) {
    const serial=++generation;panel.setAttribute("aria-busy","true");
    try {
      const value=await request("/api/runs/"+state.id+"/architecture",{field,case:which});
      if(serial===generation)show(value);
    }catch(e){if(serial===generation){inside.root.hidden=true;diagram.replaceChildren();controls.replaceChildren();caption.textContent=e.message;evidence.replaceChildren();}}
    finally{if(serial===generation)panel.setAttribute("aria-busy","false");}
  }
  fieldSelect.onchange=()=>load(fieldSelect.value,null);
  caseSelect.onchange=()=>load(fieldSelect.value,Number(caseSelect.value));
  const firstShared=data.workload==="coherence"?data.rows.find(r=>r.parameters.line_layout==="shared"):null;
  load(axes[0] ?? null,firstShared?.case??null);return panel;
}

function watchArchitecture() {
  $("tune-cpu").onclick=()=>{
    if(!previewedCpu || !doc.sweep.cpu?.includes(previewedCpu))return;
    doc.parameters.cpu=previewedCpu;delete doc.sweep.cpu;changeProcessor();$("base-cpu")?.focus();
  };
  $("map-case").onchange=e=>{previewCase=Number(e.target.value);updateArchitecture();};
  $("view-edit-map").onclick=()=>{$("architecture-view").focus();$("architecture-view").scrollIntoView({block:"center"});};
  function locate(e) {
    const target=e.target.closest("[data-field]");
    if(!target || focusField===target.dataset.field)return;
    focusField=target.dataset.field;
    const sizes=doc.sweep.l3_kib;
    if(focusField.startsWith("l3_") && focusField!=="l3_kib" && sizes?.some(n=>n>0)){
      const axes=Object.keys(doc.sweep), stride=axes.slice(axes.indexOf("l3_kib")+1).reduce((n,k)=>n*doc.sweep[k].length,1);
      const slot=Math.floor((previewCase-1)/stride)%sizes.length;
      if(sizes[slot]===0)previewCase+=(sizes.findIndex(n=>n>0)-slot)*stride;
    }
    updateArchitecture();
  }
  $("form-pane").addEventListener("focusin",locate);
  $("form-pane").addEventListener("change",locate);
  $("cpu-controls").addEventListener("focusin",event=>{
    const field=event.target.closest(".core-counts")&&current().fields.includes("cores")?"cores":"cpu";
    if(focusField!==field){focusField=field;updateArchitecture();}
  });
  const raw=$("json-box");
  function locateJson() {
    const key=[...raw.value.slice(0,raw.selectionStart).split("\n").at(-1).matchAll(/"([a-z][a-z0-9_]*)"/g)]
      .map(m=>m[1]).find(k=>Object.hasOwn(info.fields,k));
    if(key && key!==focusField){focusField=key;updateArchitecture();}
  }
  raw.addEventListener("keyup",locateJson);raw.addEventListener("click",locateJson);
}
