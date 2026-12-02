"use strict";

function compareRuns(state, result) {
  const panel=el("section",null,"compare-panel");
  panel.setAttribute("aria-label",translateUI("مقایسهٔ اندازه‌گیری‌ها"));
  const heading=el("h2",translateUI("مقایسهٔ اندازه‌گیری‌ها"));heading.prepend(icon("compare"));
  const hint=el("p",translateUI("مرجع و حالت مورد بررسی را انتخاب کنید. هر جفت میله مقیاس مشترک همان شاخص را دارد."),"hint");
  const controls=el("div",null,"compare-controls"), output=el("div",null,"compare-output");
  output.setAttribute("aria-live","polite");panel.append(heading,hint,controls,output);
  const percent=new Intl.NumberFormat(numberLocale,{style:"percent",maximumSignificantDigits:5,signDisplay:"exceptZero"});
  const history=runs.filter(r=>r.id!==state.id && r.lesson===state.lesson && r.status==="complete");
  const source=el("select"), reference=el("select"), target=el("select");
  for(const [text,input,id] of [[translateUI("اجرای مرجع"),source,"comparison-source"],[translateUI("حالت مرجع"),reference,"comparison-base"],[translateUI("حالت مورد بررسی"),target,"comparison-target"]]){
    input.id=id;const label=el("label",text);label.htmlFor=id;label.append(input);controls.append(label);
  }
  source.add(new Option(translateUI("همین اجرا"),state.id));
  for(const r of history)source.add(new Option(stamp(r.created)+" · "+r.id,r.id));
  function describe(row,data){
    const labels=Object.entries(row.settings).map(([k,v])=>
      [info.fields[k].label,settingLabel(k,v,data.experiment),info.fields[k].unit].filter(v=>v!=="" && v!=null).join(" "));
    if(row.parameters.processor_name && !Object.hasOwn(row.settings,"cpu"))labels.unshift(row.parameters.processor_name);
    return format(row.case)+(labels.length?" · "+labels.join(" / "):"");
  }
  function options(select,data){
    select.replaceChildren(...data.rows.map(r=>new Option(describe(r,data),r.case)));
  }
  options(reference,result);options(target,result);target.selectedIndex=Math.min(1,result.rows.length-1);
  let baseData=result, generation=0;
  function paint() {
    output.replaceChildren();
    const a=baseData.rows[reference.selectedIndex], b=result.rows[target.selectedIndex];if(!a || !b)return;
    for(const select of [source,reference,target])select.title=select.selectedOptions[0]?.textContent ?? "";
    const differences=[], lesson=info.lessons[state.lesson];
    const fields=new Set([...lesson.fields,...Object.keys(a.parameters),...Object.keys(b.parameters)]);
    const familyA=a.parameters.cpu, familyB=b.parameters.cpu;
    for(const k of fields){
      if(k.startsWith("processor_"))continue;
      if(k.startsWith("l3_") && k!=="l3_kib" && !a.parameters.l3_kib && !b.parameters.l3_kib)continue;
      if(k!=="cpu" && !k.startsWith("native_") && !info.fields[k])continue;
      const allowed=info.lessons.cpu.availability[k];
      const fa=allowed && !allowed.includes(familyA), fb=allowed && !allowed.includes(familyB);
      const effective=(row,skip)=>{
        if(skip)return null;
        if(k==="cpu")return row.parameters.processor_class ?? ("Riscv"+info.processors[row.parameters.cpu][0]);
        return row.parameters[k] ?? info.fields[k]?.default ?? null;
      };
      const v1=effective(a,fa),v2=effective(b,fb);
      if(v1===v2)continue;
      const val=(v,d)=>v==null?"—":k==="cpu"?v:info.fields[k]?settingLabel(k,v,d.experiment):String(v);
      const field=info.fields[k];
      const title=field ? field.label+(field.unit?" ("+field.unit+")":"") : k.replace(/^native_/,"");
      differences.push([title,val(v1,baseData),val(v2,result)]);
    }
    const compatible=Boolean(baseData.guest_sha256 && result.version && result.workload) && baseData.guest_sha256===result.guest_sha256 && baseData.workload===result.workload && baseData.version===result.version;
    const same=source.value===state.id && a.case===b.case;
    const text=!compatible?translateUI("نسخهٔ شبیه‌ساز، برنامه یا بازهٔ سنجش متفاوت است. تغییر عدد را به یک پارامتر نسبت ندهید."):
      same?translateUI("مرجع و انتخاب فعلی یک حالت هستند."):differences.length>1?translateUI("چند تنظیم تغییر کرده‌اند. این مقایسه اثر مجموع تغییرات را نشان می‌دهد."):
      differences.length===1?translateUI("یک تنظیم تغییر کرده است. برنامه، بازهٔ سنجش و نسخهٔ gem5 یکسان‌اند."):translateUI("تنظیمات، برنامه و نسخهٔ شبیه‌ساز یکسان‌اند.");
    const reading=el("div",null,"compare-reading");
    reading.append(el("h3",translateUI("برداشت از این مقایسه")));
    if(!same && compatible && a.metrics.time_us>0 && b.metrics.time_us>0){
      const ratio=a.metrics.time_us/b.metrics.time_us;
      const delta=100*Math.abs(b.metrics.time_us/a.metrics.time_us-1);
      const phrasing=ratio===1?translateUI("زمان شبیه‌سازی در دو حالت برابر بود."):
        ratio>1?translateUI("زمان حالت انتخابی {0}٪ کمتر از مرجع بود."):translateUI("زمان حالت انتخابی {0}٪ بیشتر از مرجع بود.");
      reading.append(el("strong",phrasing.replace(/\{0\}([%٪])/u,(_,symbol)=>"\u2066"+compactValue(delta)+symbol+"\u2069")));
      const formula=el("p",translateUI("شتاب نسبت به مرجع")+" = ","compare-speed");
      const values=el("bdi",format(a.metrics.time_us)+" µs / "+format(b.metrics.time_us)+" µs = "+compactValue(ratio)+"×");
      values.dir="ltr";formula.append(values);reading.append(formula);
    }
    reading.append(el("p",text,"compare-context"));output.append(reading);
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
    const legend=el("div",null,"compare-legend");legend.append(el("span",translateUI("مرجع"),"base"),el("span",translateUI("انتخابی"),"chosen"));output.append(legend);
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
    for(const s of [translateUI("شاخص"),translateUI("مرجع"),translateUI("انتخابی"),translateUI("تغییر مطلق"),translateUI("تغییر نسبی")]){const th=el("th",s);th.scope="col";tr.append(th);}
    head.append(tr);table.append(head,body);wrap.append(table);
    const all=el("input");all.type="checkbox";const toggle=el("label",null,"compare-all");toggle.append(all,document.createTextNode(translateUI("همهٔ شمارنده‌های ثبت‌شده")));output.append(toggle,wrap);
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
    all.onchange=tableRows;tableRows();
    const trace=el("div",null,"comparison-print-heading");
    trace.append(el("h2",lesson.title),
      el("p",translateUI("مرجع")+" · "+baseData.id+" · "+describe(a,baseData)),
      el("p",translateUI("انتخابی")+" · "+result.id+" · "+describe(b,result)),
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
  source.onchange=async()=>{
    const serial=++generation;reference.disabled=true;output.textContent=translateUI("در حال خواندن اجرای مرجع…");
    try{
      const data=source.value===state.id?result:(await request("/api/runs/"+source.value)).result;
      if(serial!==generation)return;baseData=data;options(reference,data);reference.disabled=false;paint();
    }catch(e){if(serial===generation)output.textContent=e.message;}
  };
  reference.onchange=target.onchange=()=>{if(!reference.disabled)paint();};paint();return panel;
}
