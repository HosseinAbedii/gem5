"use strict";

const hardwareTabs = {
  ruby: "Ruby / Garnet", cpu: "CPU", cores: "چیدمان هسته‌ها", l1i: "L1I", l1d: "L1D", l2: "L2", l3: "L3", ram: "RAM"
};
function hardwareDomain(target) {
  if(["noc","ruby","directory"].includes(target))return "ruby";
  if(target==="dram")return "ram";
  if(["l1i","l1d","l2","l3"].includes(target))return target;
  if(["prefetch","sram","cacti"].includes(target))return "l1d";
  return "cpu";
}
function drawInternals(view) {
  const svg=svgPiece("svg",{viewBox:"0 0 "+view.width+" "+view.height,role:"img","aria-label":view.title+" · "+view.explanation});
  svg.append(svgPiece("title",{},view.title),svgPiece("desc",{},view.explanation));
  for(const [op,...a] of view.marks){
    if(op==="rect"){
      const [x,y,width,height,fill,rx]=a;
      svg.append(svgPiece("rect",{x,y,width,height,rx,fill}));
    }else if(op==="text"){
      const [x,y,content,size,fill]=a;
      svg.append(svgPiece("text",{x,y,fill,"font-size":size,"text-anchor":"middle",direction:"ltr","unicode-bidi":"plaintext"},content));
    }else{
      const [points,stroke]=a;
      svg.append(svgPiece("polyline",{points:points.map(p=>p.join(",")).join(" "),stroke,fill:"none","stroke-width":2}));
    }
  }
  return svg;
}
function panDiagram(diagram) {
  const panel=el("div",null,"hardware-pan");
  const arrows=[[-1,"نمایش سمت چپ شکل"],[1,"نمایش سمت راست شکل"]].map(([direction,label])=>{
    const control=button("",()=>{if(control.getAttribute("aria-disabled")==="false")diagram.scrollLeft+=direction*diagram.clientWidth;},"","chevron");
    const name=translateUI(label);control.setAttribute("aria-label",name);control.title=name;
    panel.append(control);return control;
  });
  function sync() {
    arrows[0].setAttribute("aria-disabled",String(diagram.scrollLeft<=1));
    arrows[1].setAttribute("aria-disabled",String(diagram.scrollLeft+diagram.clientWidth>=diagram.scrollWidth-1));
  }
  diagram.addEventListener("scroll",sync,{passive:true});
  return {panel,sync};
}
function hardwareInspector(id) {
  const root=el("section",null,"hardware-inspector");root.id=id;
  const header=el("div",null,"hardware-head"), title=el("h2",translateUI("ساختار داخلی"));
  title.prepend(icon("chip"));title.id=id+"-title";root.setAttribute("aria-labelledby",title.id);
  const scope=el("span",null,"hardware-scope");header.append(title,scope);
  const tabs=el("div",null,"hardware-tabs");tabs.setAttribute("role","group");tabs.setAttribute("aria-label",translateUI("قطعهٔ روی شکل"));
  const content=el("div",null,"hardware-content");root.append(header,tabs,content);
  let models, readings, active="cpu", context="", lastTarget, lastSetting, syncPan;
  const diagramResize=id==="work-structure"?new ResizeObserver(()=>syncPan?.()):null;
  diagramResize?.observe(content);
  const buttons={};
  for(const [key,name] of Object.entries(hardwareTabs)){
    const b=button(translateUI(name),()=>{active=key;paint();},"hardware-tab");b.dir="auto";b.dataset.component=key;buttons[key]=b;tabs.append(b);
  }
  function paint(){
    if(!models)return;
    const view=models[active];
    for(const [key,b] of Object.entries(buttons))b.setAttribute("aria-pressed",String(key===active));
    scope.textContent=context;
    const figure=el("figure",null,"hardware-figure"),diagram=el("div",null,"hardware-graphic");
    diagram.tabIndex=0;diagram.setAttribute("role","region");diagram.setAttribute("aria-label",view.title);
    diagram.append(drawInternals(view));figure.append(diagram);
    if(diagramResize){
      const pan=panDiagram(diagram);figure.append(pan.panel);syncPan=pan.sync;
    }
    const description=el("div",null,"hardware-description");
    description.append(el("h3",view.title),el("p",view.explanation));
    const facts=el("dl",null,"hardware-facts");
    for(const [key,value] of view.facts){
      const pair=el("div"),valueNode=el("dd");valueNode.append(el("bdi",value));pair.append(el("dt",key),valueNode);facts.append(pair);
    }
    description.append(facts);
    if(readings){
      const observed=el("div",null,"hardware-measures");
      for(const key of view.metrics){
        const value=readings[key], definition=info.metrics[key];
        if(!Number.isFinite(value)||!definition)continue;
        const item=el("span");item.append(document.createTextNode(definition[0]+" "),el("bdi",format(value)+(definition[1]?" "+definition[1]:"")));observed.append(item);
      }
      if(observed.childElementCount)description.append(observed);
    }
    content.replaceChildren(figure,description);syncPan?.();
    if(view.activity?.length){
      const section=el("div",null,"per-core-stats");
      const heading=el("h3",translateUI("فعالیت ثبت‌شدهٔ هر هسته"));
      const wrap=el("div",null,"tablewrap"),table=el("table"),head=el("thead"),body=el("tbody"),labels=el("tr");
      wrap.tabIndex=0;wrap.setAttribute("role","region");wrap.setAttribute("aria-label",heading.textContent);
      table.setAttribute("aria-label",heading.textContent);
      for(const label of [translateUI("شمارهٔ هسته"),translateUI("دستورهای نهایی‌شده"),translateUI("چرخه‌ها"),"IPC"]){
        const th=el("th",label);th.scope="col";labels.append(th);
      }
      head.append(labels);
      for(const entry of view.activity){
        const row=el("tr"),th=el("th",format(entry.core));th.scope="row";row.append(th);
        for(const value of [entry.instructions,entry.cycles,entry.ipc])row.append(el("td",compactValue(value)));
        body.append(row);
      }
      table.append(head,body);wrap.append(table);section.append(heading,wrap);content.append(section);
    }
  }
  return {root,disconnect:()=>diagramResize?.disconnect(),update(pic,metrics,label){
    root.hidden=!pic?.internals;if(root.hidden)return;
    const target=pic.field==="cores"?"cores":hardwareDomain(pic.target);
    const setting=JSON.stringify([pic.field,pic.value,pic.processor]);
    for(const [key,b] of Object.entries(buttons))b.hidden=!pic.internals[key];
    if(lastTarget!==target || (!metrics && setting!==lastSetting) || !pic.internals[active])
      active=pic.internals[target]?target:Object.keys(pic.internals)[0];
    lastSetting=setting;lastTarget=target;models=pic.internals;readings=metrics;context=label;paint();
  }};
}
