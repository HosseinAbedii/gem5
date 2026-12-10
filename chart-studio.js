"use strict";

function chartStudio(data, keys, onInspect, onCompare) {
  const panel=el("section",null,"chart-studio");
  const heading=el("h2",translateUI("نمودارهای آزمایش"));heading.prepend(icon("chart"));panel.append(heading);
  const cfg=plotPreset(data,keys);
  const modes=el("div",null,"plot-modes");modes.setAttribute("role","group");modes.setAttribute("aria-label",translateUI("نوع نمودار"));
  const controls=el("div",null,"plot-controls"),figure=el("figure",null,"plot-figure");
  const stage=el("div",null,"plot-stage");stage.tabIndex=0;
  stage.setAttribute("role","region");stage.setAttribute("aria-label",translateUI("نمودار قابل بررسی"));
  const caption=el("figcaption",null,"plot-caption"),detail=el("p",null,"plot-detail");
  detail.setAttribute("role","status");
  const inspect=button(translateUI("دیدن ساختار همین حالت"),()=>{
    const active=$("result-structure")?.querySelector(".hardware-tab[aria-pressed=true]");
    if(active){active.focus({preventScroll:true});active.scrollIntoView({block:"center"});}
  },"text-btn","chip");
  const compare=button(translateUI("مقایسهٔ این حالت"),()=>onCompare(selected),"text-btn","compare");
  const actions=el("div",null,"plot-case-actions");actions.hidden=true;
  compare.hidden=data.rows.length<2;
  const keyHint=el("p",translateUI("با کلیدهای جهت بین نقطه‌ها حرکت کنید. با Enter یا Space یک حالت را انتخاب کنید."),"plot-key-hint");
  keyHint.id="plot-key-hint";
  stage.setAttribute("aria-describedby",keyHint.id);
  actions.append(inspect,compare);figure.append(stage,caption,keyHint,detail,actions);
  const tools=el("div",null,"plot-tools");
  const saved=button(translateUI("ذخیرهٔ نمودار SVG"),download,"soft","download");saved.id="save-study-chart";
  const print=button(translateUI("چاپ یا PDF نمودار"),()=>{
    document.body.classList.add("print-study-chart");
    window.addEventListener("afterprint",()=>document.body.classList.remove("print-study-chart"),{once:true});window.print();
  },"soft","file");
  tools.append(saved,print);const companion=el("div",null,"plot-companion");
  panel.append(modes,controls,figure,tools,companion);
  const labels=cfg.available.map(view=>{
    const b=button(translateUI(plotViews[view]),()=>{cfg.view=view;render();},"plot-mode");
    b.dataset.view=view;modes.append(b);return b;
  });
  const control=(name,label,opts,value,onChange)=>{
    const l=el("label",translateUI(label)),s=selectField({options:opts},value);
    s.id=name;s.title=s.selectedOptions[0]?.textContent??"";l.htmlFor=s.id;l.append(s);controls.append(l);
    s.onchange=()=>{onChange(s.value);render();$(name)?.focus({preventScroll:true});};
  };
  const names=(ks,formatKey)=>Object.fromEntries(ks.map(k=>[k,formatKey(k)]));
  let selected=null,visibleSvg,alternate,alternateStage;
  let plotWidth=690;
  function selectCase(row,text,axis){
    selected=row.case;detail.textContent=text;
    actions.hidden=false;markSelected();onInspect(row.case,axis);
  }
  function markSelected(){
    for(const node of panel.querySelectorAll("[data-case]")){
      const active=node.dataset.case.split(",").includes(String(selected));
      node.classList.toggle("plot-selected",active);node.setAttribute("aria-pressed",String(active));
    }
  }
  const descriptions={
    sweep:"هر سری یک تنظیم ثابت دارد. یک نقطه را برای دیدن مقدار و سخت‌افزار همان حالت انتخاب کنید.",
    matrix:"هر خانه یک ترکیب از دو تنظیم است. عدد داخل خانه مقدار اندازه‌گیری‌شده است.",
    scatter:"هر نقطه یک حالت است. مربع، حالت‌هایی با دو مقدار یکسان را نشان می‌دهد؛ با انتخاب دوباره بین آن‌ها جابه‌جا شوید.",
    parts:"عرض هر بخش سهم آن از مجموع همان حالت است. با انتخاب میله مقدار هر دو مؤلفه را بخوانید.",
    bars:"همهٔ حالت‌ها یک مقیاس و مبدأ صفر دارند. ترتیب نمایش را می‌توانید عوض کنید."
  };
  function render(){
    controls.replaceChildren();labels.forEach(b=>b.setAttribute("aria-pressed",String(b.dataset.view===cfg.view)));
    if(cfg.view!=="parts"){
      control("chart-metric","شاخص نمودار",names(cfg.nums.length?cfg.nums:keys,k=>metricLabel(data,k)),cfg.metric,v=>{
        cfg.metric=v;if(cfg.xmetric===v)cfg.xmetric=cfg.nums.find(k=>k!==v);
      });
    }
    const grid=cfg.view==="sweep"||cfg.view==="matrix";
    if(grid){
      control("plot-axis","محور افقی",names(cfg.axes,k=>info.fields[k].label),cfg.axis,v=>{
        cfg.axis=v;cfg.group=cfg.axes.find(k=>k!==v);cfg.slice=0;cfg.batch=0;
      });
      const others=cfg.axes.filter(k=>k!==cfg.axis);
      if(others.length>1){
        control("plot-series","گروه‌بندی",names(others,k=>info.fields[k].label),cfg.group,v=>{cfg.group=v;cfg.slice=0;cfg.batch=0;});
        const facet=others.find(k=>k!==cfg.group),values=domainValues(data,facet);
        control("plot-slice",translateUI("ثابت")+" · "+info.fields[facet].label,
          Object.fromEntries(values.map((v,i)=>[i,plotAxisValue(data,facet,v)])),cfg.slice,v=>{cfg.slice=Number(v);});
      }
      if(cfg.view==="sweep"&&cfg.group){
        const groups=domainValues(data,cfg.group);
        if(groups.length>6)control("series-page","سری‌های قابل نمایش",
          Object.fromEntries(Array.from({length:Math.ceil(groups.length/6)},(_,i)=>[i,format(i*6+1)+" – "+format(Math.min(i*6+6,groups.length))])),cfg.batch,v=>{cfg.batch=Number(v);});
      }
    }else if(cfg.view==="scatter"){
      const options=cfg.nums.filter(k=>k!==cfg.metric);
      if(!options.includes(cfg.xmetric))cfg.xmetric=options[0];
      control("plot-x-metric","شاخص محور افقی",names(options,k=>metricLabel(data,k)),cfg.xmetric,v=>{cfg.xmetric=v;});
    }else if(cfg.view==="parts"){
      control("plot-mixture","ترکیب اندازه‌گیری",names(cfg.mixes,k=>translateUI(plotMixtures[k].name)),cfg.mix,v=>{cfg.mix=v;});
    }else{
      control("plot-order","ترتیب میله‌ها",{asc:translateUI("کم به زیاد"),desc:translateUI("زیاد به کم"),case:translateUI("شمارهٔ حالت")},cfg.order,v=>{cfg.order=v;});
    }
    caption.textContent=translateUI(descriptions[cfg.view]);detail.textContent="";actions.hidden=true;selected=null;
    companion.replaceChildren();
    alternate=undefined;alternateStage=undefined;
    // A second view gives context without repeating the selected measurement.
    if(cfg.view!=="matrix"&&cfg.axes.length>1)alternate={...cfg,view:"matrix",metric:data.experiment.lesson==="ram"?"dram_read_bw":info.lessons[data.experiment.lesson].metrics[0]};
    else if(cfg.view!=="parts"&&cfg.mix)alternate={...cfg,view:"parts"};
    else if(cfg.view!=="sweep"&&cfg.axes.length)alternate={...cfg,view:"sweep",metric:info.lessons[data.experiment.lesson].metrics[0]};
    if(alternate){
      const summary=el("details",null,"companion-plot");summary.open=data.rows.length<=12;
      summary.append(el("summary",translateUI("نمودار مکمل")+" · "+translateUI(plotViews[alternate.view])));
      alternateStage=el("div",null,"plot-stage compact-stage");alternateStage.setAttribute("role","region");
      alternateStage.setAttribute("aria-label",translateUI("نمودار مکمل"));
      alternateStage.setAttribute("aria-describedby",keyHint.id);
      summary.append(alternateStage);companion.append(summary);
    }
    renderPlots();
  }
  function renderPlots(){
    const draw=(options,target)=>{
      const axis=["matrix","sweep"].includes(options.view)?options.axis:null;
      const focused=document.activeElement?.closest?.("[data-case]");
      const restore=target.contains(focused)?focused.dataset.case:null;
      const svg=makePlot(data,options,(row,note)=>selectCase(row,note,axis),plotWidth);
      target.replaceChildren(svg);
      target.tabIndex=svg.querySelector("[data-case]") ? -1 : 0;
      if(restore)Array.from(svg.querySelectorAll("[data-case]")).find(node=>node.dataset.case===restore)?.focus({preventScroll:true});
      return svg;
    };
    visibleSvg=draw(cfg,stage);
    if(alternateStage)draw(alternate,alternateStage);
    markSelected();
  }
  const resizeObserver=new ResizeObserver(([entry])=>{
    if(!panel.isConnected){resizeObserver.disconnect();return;}
    const width=Math.floor(entry.contentRect.width);
    if(width>0&&width!==plotWidth){plotWidth=width;renderPlots();}
  });
  resizeObserver.observe(stage);
  function download(){
    const clone=visibleSvg.cloneNode(true);clone.setAttribute("role","img");
    for(const n of clone.querySelectorAll("[tabindex]")){n.removeAttribute("tabindex");n.removeAttribute("role");n.removeAttribute("aria-pressed");}
    const url=URL.createObjectURL(new Blob([new XMLSerializer().serializeToString(clone)],{type:"image/svg+xml;charset=utf-8"}));
    const a=el("a");a.href=url;a.download=[data.id,cfg.view,cfg.view==="parts"?cfg.mix:cfg.metric,labLanguage].join("-")+".svg";
    document.body.append(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(url),2000);
  }
  render();
  return panel;
}
