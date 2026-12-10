"use strict";

function compareRuns(state, result) {
  const panel=el("section",null,"compare-panel");
  panel.setAttribute("aria-label",translateUI("مقایسهٔ اندازه‌گیری‌ها"));
  const heading=el("h2",translateUI("مقایسهٔ اندازه‌گیری‌ها"));heading.prepend(icon("compare"));
  const hint=el("p",translateUI("حالت پایه نقطهٔ شروع است. حالت دوم را انتخاب کنید تا تغییر تنظیمات و نتیجه را کنار هم ببینید."),"hint");
  const controls=el("div",null,"compare-controls"), output=el("div",null,"compare-output");
  const status=el("p",null,"compare-status");status.setAttribute("role","status");
  const reportGuide=el("details",null,"compare-report-guide");
  reportGuide.append(el("summary",translateUI("در گزارش چه بنویسم؟")));
  const prompts=el("ol");
  for(const prompt of [
    "بگویید چه چیزی را عوض کردید و چه تنظیم‌هایی ثابت ماندند.",
    "عدد هر دو حالت را با واحد و نام شاخص بنویسید.",
    "با کمک نمودار یا یک شمارنده توضیح دهید این نتیجه دربارهٔ همین برنامه چه می‌گوید."
  ])prompts.append(el("li",translateUI(prompt)));
  reportGuide.append(prompts);
  panel.append(heading,hint,controls,status,reportGuide,output);
  const percent=new Intl.NumberFormat(numberLocale,{style:"percent",maximumSignificantDigits:5,signDisplay:"exceptZero"});
  const history=runs.filter(r=>r.id!==state.id && r.lesson===state.lesson && r.status==="complete");
  const source=el("select"), reference=el("select"), target=el("select");
  for(const [text,input,id] of [["حالت پایه",reference,"comparison-base"],["حالت دوم",target,"comparison-target"],["حالت پایه از کدام اجرا؟",source,"comparison-source"]]){
    input.id=id;
    const label=el("label",translateUI(text));label.htmlFor=id;
    if(input===source){label.className="compare-source";label.hidden=!history.length;}
    label.append(input);controls.append(label);
  }
  source.add(new Option(translateUI("همین اجرا"),state.id));
  for(const r of history)source.add(new Option(stamp(r.created)+" · "+r.id,r.id));
  function describe(row,data){
    const labels=Object.entries(row.settings).map(([k,v])=>
      [info.fields[k].label,settingLabel(k,v,data.experiment),info.fields[k].unit].filter(v=>v!=="" && v!=null).join(" "));
    if(row.parameters.processor_name && !Object.hasOwn(row.settings,"cpu"))labels.unshift(row.parameters.processor_name);
    return translateUI("حالت ")+format(row.case)+(labels.length?" · "+labels.join(" / "):"");
  }
  function options(select,data){
    select.replaceChildren(...data.rows.map(r=>new Option(describe(r,data),r.case)));
  }
  options(reference,result);options(target,result);target.selectedIndex=Math.min(1,result.rows.length-1);
  const preferenceKey="gem5-compare:"+location.pathname+":"+state.id;
  let saved;
  try { saved=JSON.parse(sessionStorage.getItem(preferenceKey)); } catch {}
  let showAll=saved?.showAll===true;
  let baseData=result, baseSource=state.id, generation=0;
  function restoreCase(select,value) {
    if([...select.options].some(option=>option.value===value)) select.value=value;
  }
  function rememberPair() {
    if(siteTourPreview) return;
    try {
      sessionStorage.setItem(preferenceKey,JSON.stringify({
        source:baseSource, reference:reference.value, target:target.value, showAll
      }));
    } catch {}
  }
  function paint() {
    output.replaceChildren();
    const a=baseData.rows[reference.selectedIndex], b=result.rows[target.selectedIndex];if(!a || !b)return;
    for(const select of [source,reference,target])select.title=select.selectedOptions[0]?.textContent ?? "";
    const differences=[], lesson=info.lessons[state.lesson];
    const fields=new Set([...lesson.fields,...Object.keys(a.parameters),...Object.keys(b.parameters)]);
    // These workshops expose one cache size under a classroom name.
    if (state.lesson==="cacti") fields.delete("l1d_kib");
    if (state.lesson==="parallel_roi") fields.delete("l2_kib");
    const familyA=a.parameters.cpu, familyB=b.parameters.cpu;
    for(const k of fields){
      if(k.startsWith("processor_"))continue;
      if(k.startsWith("l3_") && k!=="l3_kib" && !a.parameters.l3_kib && !b.parameters.l3_kib)continue;
      if(k!=="cpu" && !k.startsWith("native_") && !info.fields[k])continue;
      const allowed=lesson.availability?.[k] ?? info.lessons.cpu.availability[k];
      const fa=allowed && !allowed.includes(familyA), fb=allowed && !allowed.includes(familyB);
      const effective=(row,skip)=>{
        if(skip)return null;
        if(k==="cpu")return row.parameters.processor_class ?? ("Riscv"+info.processors[row.parameters.cpu][0]);
        return row.parameters[k] ?? info.fields[k]?.default ?? null;
      };
      const v1=effective(a,fa),v2=effective(b,fb);
      const profileChanged=k==="cpu" && a.parameters.processor_id!==b.parameters.processor_id;
      if(v1===v2 && !profileChanged)continue;
      const val=(v,row,d)=>v==null?"—":k==="cpu"?row.parameters.processor_name ?? v:info.fields[k]?settingLabel(k,v,d.experiment):String(v);
      const field=info.fields[k];
      const title=field ? field.label+(field.unit?" ("+field.unit+")":"") : k.replace(/^native_/,"");
      differences.push([title,val(v1,a,baseData),val(v2,b,result)]);
    }
    const compatible=Boolean(baseData.guest_sha256 && result.version && result.workload) && baseData.guest_sha256===result.guest_sha256 && baseData.workload===result.workload && baseData.version===result.version;
    const same=baseSource===state.id && a.case===b.case;
    const text=same?translateUI("هر دو انتخاب یک حالت‌اند. برای مقایسه، یکی از حالت‌ها را عوض کنید."):
      !compatible?translateUI("اطلاعات برنامه، بازهٔ سنجش یا نسخهٔ gem5 یکسان نیست یا ثبت نشده است. برای سنجش اثر یک تنظیم، دو حالت با شرایط یکسان انتخاب کنید."):
      familyA!==familyB && differences.length>1?translateUI("مدل پردازنده عوض شده است. در فهرست زیر می‌بینید کدام تنظیم‌ها تغییر کرده‌اند یا فقط در یکی از دو مدل وجود دارند."):
      differences.length>1?translateUI("چند تنظیم با هم تغییر کرده‌اند. اختلاف اعداد اثر مجموع تغییرات را نشان می‌دهد."):
      differences.length===1?translateUI("در این مقایسه یک تنظیم تغییر کرده است."):translateUI("تنظیمات ثبت‌شدهٔ دو حالت یکسان‌اند.");
    const cases=el("dl",null,"compare-cases");
    for(const [label,row,data] of [["حالت پایه",a,baseData],["حالت دوم",b,result]]){
      const selection=el("div",null,"compare-case");
      selection.append(el("dt",translateUI(label)),el("dd",describe(row,data)));
      if(Number.isFinite(row.metrics.time_us)){
        const measurement=el("dd",null,"compare-case-time");
        const amount=el("bdi",format(row.metrics.time_us)+" µs");amount.dir="ltr";
        measurement.append(el("span",translateUI("زمان شبیه‌سازی")),amount);
        selection.append(measurement);
      }
      cases.append(selection);
    }
    output.append(cases);
    const reading=el("div",null,"compare-reading");
    reading.append(el("h3",translateUI("نتیجهٔ مقایسه")));
    if(!same && compatible && a.metrics.time_us>0 && b.metrics.time_us>0){
      const ratio=a.metrics.time_us/b.metrics.time_us;
      const delta=100*Math.abs(b.metrics.time_us/a.metrics.time_us-1);
      const phrasing=ratio===1?translateUI("زمان شبیه‌سازی در دو حالت برابر بود."):
        ratio>1?translateUI("زمان حالت دوم {0}٪ کمتر از حالت پایه بود."):translateUI("زمان حالت دوم {0}٪ بیشتر از حالت پایه بود.");
      reading.append(el("strong",phrasing.replace(/\{0\}([%٪])/u,(_,symbol)=>"\u2066"+compactValue(delta)+symbol+"\u2069")));
      const formula=el("p",translateUI("شتاب نسبت به مرجع")+" = ","compare-speed");
      const values=el("bdi",format(a.metrics.time_us)+" µs / "+format(b.metrics.time_us)+" µs = "+compactValue(ratio)+"×");
      values.dir="ltr";formula.append(values);reading.append(formula);
    }
    reading.append(el("p",text,"compare-context"));output.append(reading);
    status.textContent=[reading.querySelector("strong")?.textContent,text].filter(Boolean).join(" ");
    if(differences.length){
      const summary=el("details",null,"compare-diff");summary.open=differences.length<=4;
      summary.append(el("summary",translateUI("تنظیمات متفاوت")));
      const list=el("ul");for(const [k,v1,v2] of differences){
        const li=el("li");li.append(el("strong",k),el("bdi",v1),el("span","→"),el("bdi",v2));list.append(li);
      }summary.append(list);output.append(summary);
    }
    const metrics=[...new Set([...lesson.metrics,...Object.keys(result.metric_definitions||{}),...Object.keys(baseData.metric_definitions||{}),
      ...Object.keys(a.metrics),...Object.keys(b.metrics)])];
    function definition(k){return resultMetric(result,k) ?? resultMetric(baseData,k) ?? [k,""];}
    const legend=el("div",null,"compare-legend");legend.append(el("span",translateUI("حالت پایه"),"base"),el("span",translateUI("حالت دوم"),"chosen"));output.append(legend);
    const grid=el("div",null,"compare-bars");
    const ns="http://www.w3.org/2000/svg";
    for(const k of lesson.metrics){
      const vals=[a.metrics[k],b.metrics[k]], [name,unit]=definition(k);
      const card=el("div",null,"compare-card");card.append(el("strong",name+(unit?" ("+unit+")":"")));
      const finite=vals.filter(Number.isFinite), lo=Math.min(0,...finite),hi=Math.max(0,...finite);
      for(let i=0;i<2;i++){
        const val=vals[i],line=el("div",null,"paired-row "+(i?"chosen":"base"));
        const svg=document.createElementNS(ns,"svg");svg.setAttribute("viewBox","0 0 100 8");svg.setAttribute("preserveAspectRatio","none");svg.setAttribute("aria-hidden","true");
        if(Number.isFinite(val)&&hi>lo){const rect=document.createElementNS(ns,"rect");
          rect.setAttribute("x",100*(Math.min(0,val)-lo)/(hi-lo));rect.setAttribute("y",0);rect.setAttribute("height",8);
          rect.setAttribute("width",100*Math.abs(val)/(hi-lo));svg.append(rect);}
        const amount=el("bdi",compactValue(val));amount.title=format(val);
        line.append(svg,amount);card.append(line);
      }grid.append(card);
    }
    output.append(grid);
    const wrap=el("div",null,"tablewrap"),table=el("table"),head=el("thead"),tr=el("tr"),body=el("tbody");
    wrap.tabIndex=0;wrap.setAttribute("role","region");wrap.setAttribute("aria-label",translateUI("جدول مقایسهٔ شاخص‌ها"));
    for(const s of [translateUI("شاخص"),translateUI("حالت پایه"),translateUI("حالت دوم"),translateUI("اختلاف"),translateUI("درصد تغییر")]){const th=el("th",s);th.scope="col";tr.append(th);}
    head.append(tr);table.append(head,body);wrap.append(table);
    const all=el("input");all.type="checkbox";all.checked=showAll;const toggle=el("label",null,"compare-all");toggle.append(all,document.createTextNode(translateUI("همهٔ شمارنده‌های ثبت‌شده")));output.append(toggle,wrap);
    function tableRows(){
      body.replaceChildren();
      for(const k of all.checked?metrics:metrics.filter(k=>lesson.metrics.includes(k)||result.metric_definitions?.[k]||baseData.metric_definitions?.[k])){
        const [name,unit]=definition(k), v1=a.metrics[k],v2=b.metrics[k],row=el("tr");
        const both=Number.isFinite(v1)&&Number.isFinite(v2),d=both?v2-v1:null;
        const signed=v=>(v>0?"+":"")+format(v);
        const title=el("th",name+(unit?" ("+unit+")":""));title.scope="row";row.append(title);
        for(const v of [format(v1),format(v2),both?signed(d)+(unit==="%"?" pp":""):"—",both&&v1!==0?percent.format(d/Math.abs(v1)):"—"]){
          const td=el("td"),value=el("bdi",v);value.dir="ltr";td.append(value);row.append(td);
        }body.append(row);
      }
    }
    all.onchange=()=>{
      showAll=all.checked;
      tableRows();rememberPair();
    };
    tableRows();
    const trace=el("div",null,"comparison-print-heading");
    trace.append(el("h2",lesson.title),
      el("p",translateUI("حالت پایه")+" · "+baseData.id+" · "+describe(a,baseData)),
      el("p",translateUI("حالت دوم")+" · "+result.id+" · "+describe(b,result)),
      el("p","gem5 "+baseData.version+" / "+result.version));
    output.prepend(trace);
    const print=button(translateUI("چاپ یا ذخیرهٔ این مقایسه به PDF"),()=>{
      const changed=output.querySelector(".compare-diff"), wasOpen=changed?.open;
      if(changed)changed.open=true;
      document.body.classList.add("print-selection");
      window.addEventListener("afterprint",()=>{
        document.body.classList.remove("print-selection");
        if(changed)changed.open=wasOpen;
      },{once:true});
      window.print();
    },"soft print-comparison","file");
    output.append(print);
    output.append(el("p",translateUI("خط تیره یعنی مقدار موجود نیست یا مرجع درصد تغییر صفر است. تغییر مطلق نرخ‌ها بر حسب واحد درصد (pp) است."),"hint"));
  }
  async function loadSource(preferredCase) {
    const serial=++generation, requested=source.value;
    reference.disabled=true;
    output.inert=true;output.setAttribute("aria-busy","true");
    status.classList.add("is-visible");status.textContent=translateUI("در حال خواندن اجرای مرجع…");
    try{
      const data=requested===state.id?result:(await request("/api/runs/"+requested)).result;
      if(serial!==generation)return;
      if(!data?.rows?.length) throw Error();
      options(reference,data);baseData=data;baseSource=requested;
      restoreCase(reference,preferredCase);
      status.classList.remove("is-visible");paint();rememberPair();
    }catch{
      if(serial!==generation)return;
      source.value=baseSource;
      paint();
      status.textContent=translateUI("اجرای قبلی خوانده نشد. برای تلاش دوباره، یک اجرا انتخاب کنید.");
    }finally{
      if(serial===generation){
        reference.disabled=false;output.inert=false;output.removeAttribute("aria-busy");
      }
    }
  }
  source.onchange=()=>loadSource();
  function updateSelection(){
    if(reference.disabled)return;
    status.classList.remove("is-visible");paint();rememberPair();
  }
  reference.onchange=target.onchange=updateSelection;
  restoreCase(target,saved?.target);
  restoreCase(source,saved?.source);
  if(source.value===state.id){
    if(source.value===saved?.source) restoreCase(reference,saved.reference);
    paint();
  } else loadSource(saved.reference);
  return {panel,selectTarget(id){
    if(!result.rows.some(row=>row.case===id))return;
    target.value=String(id);updateSelection();
  }};
}
