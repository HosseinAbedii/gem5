"use strict";

const plotColors=["#087c71","#325cb0","#a65015","#8553a0","#27728b","#86583d"];
const plotInk="#203d46", plotMute="#49646d", plotGrid="#d7e4e6";
const plotNum=new Intl.NumberFormat(numberLocale,{maximumSignificantDigits:5});
const plotViews={
  sweep:"اثر پارامتر", matrix:"نقشهٔ حرارتی",
  scatter:"رابطهٔ دو شاخص", parts:"سهم اجزا", bars:"رتبه‌بندی حالت‌ها"
};
const plotMixtures={
  l3:{name:"برخورد و خطای تقاضا در L3",keys:["l3_hits","l3_misses"],labels:["برخورد","خطای کش"],unit:""},
  traffic:{name:"ترافیک خواندن و نوشتن DRAM",keys:["dram_read_bytes","dram_write_bytes"],labels:["خواندن","نوشتن"],unit:"B"},
  cache:{name:"برخورد و خطای تقاضا در L1D",keys:["l1d_rate"],labels:["برخورد","خطای کش"],unit:"%"},
  energy:{name:"انرژی پویا و نشتی L1D",keys:["cache_dynamic_nj","cache_leakage_nj"],labels:["پویا","نشتی"],unit:"nJ"},
  mshr:{name:"برخورد و خطای MSHR",keys:["mshr_hits","mshr_misses"],labels:["برخورد","خطای MSHR"],unit:""}
};
function mixValues(row,key){
  const values=plotMixtures[key].keys.map(k=>row.metrics[k]);
  if(!values.every(v=>Number.isFinite(v)&&v>=0))return null;
  if(key==="cache")return values[0]<=100?[100-values[0],values[0]]:null;
  return values;
}
function plotScale(values,zero=false){
  let lo=Math.min(...values),hi=Math.max(...values);
  if(zero){lo=Math.min(0,lo);hi=Math.max(0,hi);}
  if(lo===hi){
    const spread=Math.abs(lo)*.04||1;
    if(lo===0)hi=spread;else{lo-=spread;hi+=spread;}
  }
  const raw=(hi-lo)/4, power=10**Math.floor(Math.log10(raw)),unit=raw/power;
  const step=(unit<=1?1:unit<=2?2:unit<=2.5?2.5:unit<=5?5:10)*power;
  const bottom=Math.floor(lo/step)*step,top=Math.ceil(hi/step)*step;
  const ticks=Array.from({length:Math.round((top-bottom)/step)+1},(_,i)=>Number((bottom+i*step).toPrecision(13)));
  return {ticks,ratio:v=>(v-bottom)/(top-bottom)};
}
function metricLabel(data,key){
  const [name,unit]=resultMetric(data,key)??[key,""];return name+(unit?" ("+unit+")":"");
}
function caseLabel(row,data){
  const values=Object.entries(row.settings).map(([k,v])=>[info.fields[k].label,settingLabel(k,v,data.experiment),info.fields[k].unit].filter(v=>v!==""&&v!=null).join(" "));
  if(row.parameters.processor_name&&!Object.hasOwn(row.settings,"cpu"))values.unshift(row.parameters.processor_name);
  return translateUI("حالت ")+format(row.case)+(values.length?" · "+values.join(" / "):"");
}
function plotText(parent,x,y,value,opts={}){
  const {anchor="middle",size=13,color=plotMute,...extra}=opts;
  const node=svgPiece("text",{x,y,"text-anchor":anchor,"font-size":size,fill:color,...extra},value);
  parent.append(node);return node;
}
function plotLine(parent,x1,y1,x2,y2,stroke=plotGrid,extra={}){
  parent.append(svgPiece("line",{x1,y1,x2,y2,stroke,...extra}));
}
function plotMark(parent,x,y,i,size=5){
  const fill=plotColors[i%plotColors.length],props={fill,stroke:"#fff","stroke-width":1.3};
  let node;
  switch(i%6){
    case 1:node=svgPiece("rect",{x:x-size,y:y-size,width:2*size,height:2*size,rx:1.5,...props});break;
    case 2:node=svgPiece("path",{d:"M "+x+" "+(y-size*1.3)+" l "+size*1.2+" "+size*2.15+" h "+(-size*2.4)+" z",...props});break;
    case 3:node=svgPiece("path",{d:"M "+x+" "+(y-size*1.4)+" l "+size*1.2+" "+size*1.4+" -"+size*1.2+" "+size*1.4+" -"+size*1.2+" -"+size*1.4+" z",...props});break;
    case 4:node=svgPiece("rect",{x:x-size*1.4,y:y-size*.72,width:size*2.8,height:size*1.44,rx:3,...props});break;
    case 5:node=svgPiece("circle",{cx:x,cy:y,r:size,stroke:fill,fill:"white","stroke-width":2.5});break;
    default:node=svgPiece("circle",{cx:x,cy:y,r:size,...props});
  }
  parent.append(node);
}
function domainValues(data,key){
  const values=[...new Set(data.rows.map(row=>row.settings[key]))];
  return values.every(Number.isFinite)?values.sort((a,b)=>a-b):values;
}
function plotAxisValue(data,key,value){
  if(key==="l3_kib" && value===0)return translateUI("خاموش");
  return typeof value==="number"?format(value):String(settingLabel(key,value,data.experiment));
}
function plotPreset(data,keys){
  const lesson=data.experiment.lesson, model=info.lessons[lesson];
  const axes=Object.keys(data.experiment.sweep).filter(k=>domainValues(data,k).length>1);
  const x=axes.find(k=>domainValues(data,k).every(Number.isFinite))??axes[0];
  const nums=keys.filter(k=>data.rows.some(r=>Number.isFinite(r.metrics[k])));
  const mixes=Object.keys(plotMixtures).filter(k=>data.rows.some(r=>mixValues(r,k)));
  const mix=lesson==="l3"&&mixes.includes("l3")?"l3":lesson==="ram"&&mixes.includes("traffic")?"traffic":lesson==="cacti"&&mixes.includes("energy")?"energy":lesson==="mshr"&&mixes.includes("mshr")?"mshr":mixes.includes("cache")?"cache":mixes[0];
  const metric=(lesson==="ram"?"dram_latency_ns":model.metrics.find(k=>k!=="time_us"&&nums.includes(k)))??nums[0]??keys[0];
  const available=["bars"];
  if(axes.length)available.unshift("sweep");
  if(axes.length>=2)available.splice(1,0,"matrix");
  if(nums.length>=2&&data.rows.length>=2)available.push("scatter");
  if(mixes.length)available.push("parts");
  return {axes,nums,mixes,available,view:axes.length?"sweep":mix?"parts":"bars",axis:x,metric,
    group:axes.find(k=>k!==x),slice:0,batch:0,order:"asc",mix,xmetric:lesson==="ram"?"dram_read_bw":nums.find(k=>k!==metric)};
}

function makePlot(data, cfg, inspect, compact=false){
  const {view,metric,axis,group}=cfg;
  const baseWidth=compact?400:690, left=compact?60:76, right=23, top=59;
  let width=baseWidth,height=295;
  const usedAxes=(view==="sweep"||view==="matrix")?cfg.axes:[];
  const facet=usedAxes.find(k=>k!==axis&&k!==group);
  const fixed=facet?domainValues(data,facet)[cfg.slice]??domainValues(data,facet)[0]:null;
  let rows=facet?data.rows.filter(r=>r.settings[facet]===fixed):data.rows.slice();
  const xs=usedAxes.length?domainValues(data,axis):[], ys=group&&usedAxes.length?domainValues(data,group):[null];
  const groups=view==="sweep"?ys.slice(6*cfg.batch,6*cfg.batch+6):ys;
  if(view==="sweep"&&group)rows=rows.filter(r=>groups.includes(r.settings[group]));
  const numeric=xs.length>0&&xs.every(Number.isFinite), matrix=view==="matrix", sorted=view==="bars", parts=view==="parts";
  if(matrix||view==="sweep"&&!numeric)width=Math.max(width,104+xs.length*(matrix?88:86));
  const yLabel=metricLabel(data,metric);
  const chartTitle=parts?translateUI(plotMixtures[cfg.mix].name):yLabel;
  const fieldLabel=k=>info.fields[k].label+(info.fields[k].unit?" ("+info.fields[k].unit+")":"");
  const shrink=(s,n)=>s.length>n?s.slice(0,n-1)+"…":s;
  const bodyBottom=compact?202:224, plotRight=width-right;
  if(matrix)height=132+ys.length*42;else if(parts||sorted)height=100+rows.length*39;
  const wrapY=bodyBottom+58;
  if(view==="sweep")height=wrapY+(group?groups.length*21+9:6);
  if(view==="scatter")height=bodyBottom+68;
  const svg=svgPiece("svg",{width,height,viewBox:"0 0 "+width+" "+height,
    role:"group","aria-label":chartTitle,"font-family":"Tahoma, DejaVu Sans, sans-serif",direction:"ltr"});
  svg.classList.add("study-svg");if(width>baseWidth)svg.classList.add("wide-plot");
  svg.dataset.view=view;svg.append(svgPiece("title",{},chartTitle+" · "+translateUI(plotViews[view])),
    svgPiece("desc",{},info.lessons[data.experiment.lesson].title+" · "+data.id),
    svgPiece("rect",{width:"100%",height:"100%",fill:"#ffffff"}));
  const isFa=labLanguage==="fa", titleX=isFa?width-14:14;
  plotText(svg,titleX,23,chartTitle,{anchor:isFa?"end":"start",size:compact?14:16,color:plotInk,"font-weight":700});
  if(facet)plotText(svg,titleX,44,fieldLabel(facet)+" = "+plotAxisValue(data,facet,fixed),{anchor:isFa?"end":"start",size:12});
  const present=v=>Number.isFinite(v)?plotNum.format(v):"—";
  const linkMark=(parent,items,description,shape)=>{
    const g=svgPiece("g",{tabindex:"0",role:"button","aria-label":description,"data-case":items.map(r=>r.case).join(",")});
    g.append(svgPiece("title",{},description));shape(g);parent.append(g);
    let next=0;
    function choose(){inspect(items[next%items.length],description);next++;}
    g.addEventListener("click",choose);g.addEventListener("keydown",ev=>{if(ev.key==="Enter"||ev.key===" "){ev.preventDefault();choose();}});
  };
  function empty(){plotText(svg,width/2,80,translateUI("برای این شاخص مقداری ثبت نشده است."),{size:13});svg.setAttribute("height","114");svg.setAttribute("viewBox","0 0 "+width+" 114");return svg;}
  const vals=rows.map(r=>r.metrics[metric]).filter(Number.isFinite);
  function axesY(scale){
    const py=v=>bodyBottom-scale.ratio(v)*(bodyBottom-top);
    for(const t of scale.ticks){const y=py(t);plotLine(svg,left,y,plotRight,y);plotText(svg,left-8,y+4,present(t),{anchor:"end",size:12});}
    return py;
  }
  function xTitle(text){plotText(svg,(left+plotRight)/2,bodyBottom+42,text,{size:13,color:plotInk});}
  if(view==="sweep"){
    if(!vals.length)return empty();
    const py=axesY(plotScale(vals));
    const dx=Math.max(1,xs.length-1),span=plotRight-left-24;
    const px=v=>left+12+(numeric?(v-xs[0])/(xs.at(-1)-xs[0]):xs.indexOf(v)/dx)*span;
    const step=Math.ceil(xs.length/(compact?4:8));
    xs.forEach((v,i)=>{if(i%step===0||i===xs.length-1)plotText(svg,px(v),bodyBottom+18,shrink(plotAxisValue(data,axis,v),13),{size:12});});
    xTitle(fieldLabel(axis));
    groups.forEach((g,i)=>{
      const points=xs.map(v=>rows.find(r=>r.settings[axis]===v&&(!group||r.settings[group]===g)));
      let previous=null;
      for(const row of points){
        const val=row?.metrics[metric];if(!Number.isFinite(val)){previous=null;continue;}
        const x=px(row.settings[axis])+(numeric?0:(i-(groups.length-1)/2)*4), y=py(val);
        if(numeric&&previous)plotLine(svg,previous.x,previous.y,x,y,plotColors[i],{"stroke-width":2.5,"stroke-dasharray":["none","8 3","3 3","10 3 2 3","5 2","2 2"][i]});
        previous={x,y};
      }
      for(const row of points){
        if(!row||!Number.isFinite(row.metrics[metric]))continue;
        const x=px(row.settings[axis])+(numeric?0:(i-(groups.length-1)/2)*4),y=py(row.metrics[metric]);
        linkMark(svg,[row],caseLabel(row,data)+" · "+yLabel+" "+format(row.metrics[metric]),g=>{
          g.append(svgPiece("circle",{cx:x,cy:y,r:10,fill:"transparent"}));plotMark(g,x,y,i,5.7);
        });
      }
      if(group){
        const y=wrapY+i*21;plotMark(svg,left,y,i);plotText(svg,left+14,y+4,fieldLabel(group)+" · "+plotAxisValue(data,group,g),{anchor:"start",size:12});
      }
    });
  }else if(matrix){
    const mx=compact?87:125,cell=(plotRight-mx)/xs.length;
    const lo=vals.length?Math.min(...vals):0,hi=vals.length?Math.max(...vals):0;
    plotText(svg,(mx+plotRight)/2,top-12,fieldLabel(axis),{color:plotInk});
    plotText(svg,mx-8,top+14,shrink(fieldLabel(group),19),{anchor:"end",size:11});
    xs.forEach((v,i)=>plotText(svg,mx+(i+.5)*cell,top+14,shrink(plotAxisValue(data,axis,v),15),{size:12}));
    ys.forEach((v,j)=>{
      const cy=top+24+j*42;
      plotText(svg,mx-8,cy+23,shrink(plotAxisValue(data,group,v),compact?11:17),{anchor:"end",size:12});
      xs.forEach((x,i)=>{
        const row=rows.find(r=>r.settings[group]===v&&r.settings[axis]===x),val=row?.metrics[metric];
        const shade=Number.isFinite(val)?(hi === lo ? .5 : (val-lo)/(hi-lo)):null;
        const level=shade===null?-1:Math.round(shade*4);
        const color=["#ebf5f2","#cce7dd","#93c5b7","#387d72","#11564e"][level]??"#edf0f1";
        function tile(parent){
          parent.append(svgPiece("rect",{x:mx+i*cell+2,y:cy,width:cell-4,height:37,rx:5,fill:color}));
          plotText(parent,mx+(i+.5)*cell,cy+23,present(val),{color:level>=3?"#fff":plotInk,size:13,"font-weight":700});
        }
        if(row)linkMark(svg,[row],caseLabel(row,data)+" · "+yLabel+" "+(Number.isFinite(val)?format(val):"—"),tile);else tile(svg);
      });
    });
    plotText(svg,(mx+plotRight)/2,height-10,vals.length ? translateUI("روشن تا تیره")+"   "+present(lo)+" – "+present(hi) : translateUI("برای این شاخص مقداری ثبت نشده است."),{size:12});
  }else if(view==="scatter"){
    rows=rows.filter(r=>Number.isFinite(r.metrics[cfg.xmetric])&&Number.isFinite(r.metrics[metric]));
    if(!rows.length)return empty();
    const sx=plotScale(rows.map(r=>r.metrics[cfg.xmetric])), py=axesY(plotScale(rows.map(r=>r.metrics[metric])));
    const px=v=>left+sx.ratio(v)*(plotRight-left);
    for(const t of sx.ticks){const x=px(t);plotLine(svg,x,top,x,bodyBottom,plotGrid,{"stroke-dasharray":"2 4"});plotText(svg,x,bodyBottom+18,present(t),{size:12});}
    xTitle(metricLabel(data,cfg.xmetric));
    const clusters=new Map();
    for(const r of rows){const pair=[r.metrics[cfg.xmetric],r.metrics[metric]].join("/");if(!clusters.has(pair))clusters.set(pair,[]);clusters.get(pair).push(r);}
    for(const items of clusters.values()){
      const r=items[0],x=px(r.metrics[cfg.xmetric]),y=py(r.metrics[metric]);
      const ids=items.map(row=>format(row.case)).join(", ");
      linkMark(svg,items,translateUI("حالت ")+ids+" · "+metricLabel(data,cfg.xmetric)+" "+format(r.metrics[cfg.xmetric])+" · "+yLabel+" "+format(r.metrics[metric]),g=>{
        g.append(svgPiece("circle",{cx:x,cy:y,r:11,fill:"transparent"}));plotMark(g,x,y,items.length>1?1:0,items.length>1?7:5.5);
        if(clusters.size<=12)plotText(g,x+(x>plotRight-30?-10:9),y-6,items.length>1?"×"+format(items.length):format(r.case),{anchor:x>plotRight-30?"end":"start",size:11,color:plotInk});
      });
    }
  }else{
    if(sorted&&!vals.length)return empty();
    if(sorted&&cfg.order!=="case")rows.sort((a,b)=>{
      const va=a.metrics[metric],vb=b.metrics[metric];if(!Number.isFinite(va))return Number.isFinite(vb)?1:a.case-b.case;if(!Number.isFinite(vb))return -1;
      return (cfg.order==="asc"?va-vb:vb-va)||a.case-b.case;
    });
    const sx=sorted?plotScale(vals,true):null;
    const start=compact?56:76,end=width-(compact?84:110),span=end-start,px=v=>start+sx.ratio(v)*span;
    let ky=52;
    if(parts){
      const def=plotMixtures[cfg.mix];def.labels.forEach((label,i)=>{const x=start+i*(compact?135:185);plotMark(svg,x,ky-4,i);plotText(svg,x+12,ky,translateUI(label),{anchor:"start",size:12});});
    }else{
      const ticks=compact?sx.ticks.filter((t,i)=>i%2===0||i===sx.ticks.length-1):sx.ticks;
      for(const t of ticks)plotText(svg,px(t),ky,present(t),{size:11});
    }
    rows.forEach((row,i)=>{
      const y=61+i*39,val=row.metrics[metric],values=parts?mixValues(row,cfg.mix):null;
      const sum=values?values[0]+values[1]:null;
      const detail=parts?(values?plotMixtures[cfg.mix].labels.map((l,j)=>translateUI(l)+" "+format(values[j])+" "+plotMixtures[cfg.mix].unit).join(" / "):"—"):yLabel+" "+format(val);
      linkMark(svg,[row],caseLabel(row,data)+" · "+detail,g=>{
        plotText(g,start-10,y+16,format(row.case),{anchor:"end",size:13});
        g.append(svgPiece("rect",{x:start,y:y+4,width:span,height:15,rx:4,fill:"#eef3f3"}));
        if(parts&&sum>0){
          const cut=span*values[0]/sum;
          for(const [x,w,c] of [[start,cut,plotColors[0]],[start+cut,span-cut,plotColors[1]]])if(w>0)g.append(svgPiece("rect",{x,y:y+4,width:w,height:15,fill:c}));
        }else if(sorted&&Number.isFinite(val)){
          g.append(svgPiece("rect",{x:Math.min(px(0),px(val)),y:y+4,width:Math.abs(px(val)-px(0)),height:15,rx:3,fill:plotColors[0]}));
          if(val===0)plotLine(g,px(0),y+3,px(0),y+20,plotInk);
        }
        plotText(g,end+8,y+16,parts?(sum>0?present(100*values[0]/sum)+"%":"—"):present(val),{anchor:"start",size:12,color:plotInk});
      });
    });
    const key=parts?translateUI("عدد کنار میله سهم مؤلفهٔ اول است."):translateUI("شمارهٔ هر سطر، شناسهٔ حالت است.");
    plotText(svg,width/2,height-10,key,{size:12});
  }
  return svg;
}
