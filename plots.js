"use strict";

const plotColors=["#a44120","#315d80","#167164","#715482","#8a661d","#5f675c"];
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
const plotFont="Tahoma, DejaVu Sans, sans-serif";
const plotCanvas=document.createElement("canvas").getContext("2d");
const plotRTL=value=>/[\u0621-\u064A\u066E-\u06D3]/u.test(value);
const plotPercent=new Intl.NumberFormat(numberLocale,{style:"percent",maximumSignificantDigits:5});
function plotMeasure(value,size=12,weight=400){
  plotCanvas.font=weight+" "+size+"px "+plotFont;
  return Math.ceil(plotCanvas.measureText(value).width);
}
function plotLines(value,maxWidth,size=12,weight=400){
  const words=String(value).trim().split(/\s+/u),lines=[];
  let line="";
  for(const word of words){
    const candidate=line?line+" "+word:word;
    if(plotMeasure(candidate,size,weight)<=maxWidth){line=candidate;continue;}
    if(line)lines.push(line);
    line="";
    for(const char of word){
      if(line&&plotMeasure(line+char,size,weight)>maxWidth){lines.push(line);line="";}
      line+=char;
    }
  }
  if(line)lines.push(line);
  return lines;
}
function plotText(parent,x,y,value,opts={}){
  const {anchor="middle",size=13,color=plotMute,lines=[value],...extra}=opts;
  const rtl=plotRTL(value), align=anchor==="middle"?anchor:rtl?(anchor==="start"?"end":"start"):anchor;
  lines.forEach((line,i)=>{
    const node=svgPiece("text",{x,y:y+i*(size+4),"text-anchor":align,"font-size":size,fill:color,direction:rtl?"rtl":"ltr",...extra},line);
    parent.append(node);
  });
}
function plotTicks(svg,ticks,px,y,width,present){
  let edge=0;
  const labels=ticks.map(value=>{
    const text=present(value), half=plotMeasure(text,11)/2;
    return {text,half,x:Math.min(width-half-4,Math.max(half+4,px(value)))};
  });
  const last=labels.at(-1);
  labels.forEach(({text,half,x},i)=>{
    if(i>0&&i<labels.length-1&&(x-half<edge+4||x+half>last.x-last.half-4))return;
    if(i&&x-half<edge+3)return;
    plotText(svg,x,y,text,{size:11});
    edge=x+half;
  });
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
  const metric=(lesson==="ram"&&nums.includes("dram_latency_ns")?"dram_latency_ns":model.metrics.find(k=>k!=="time_us"&&nums.includes(k)))??nums[0]??keys[0];
  const available=["bars"];
  if(axes.length)available.unshift("sweep");
  if(axes.length>=2)available.splice(1,0,"matrix");
  if(nums.length>=2&&data.rows.length>=2)available.push("scatter");
  if(mixes.length)available.push("parts");
  return {axes,nums,mixes,available,view:axes.length?"sweep":mix?"parts":"bars",axis:x,metric,
    group:axes.find(k=>k!==x),slice:0,batch:0,order:"asc",mix,xmetric:lesson==="ram"?"dram_read_bw":nums.find(k=>k!==metric)};
}

function makePlot(data,cfg,inspect,stageWidth=690){
  const {view,metric,axis,group}=cfg;
  const matrix=view==="matrix", sweep=view==="sweep", scatter=view==="scatter", parts=view==="parts";
  const usedAxes=(sweep||matrix)?cfg.axes:[];
  const facet=usedAxes.find(key=>key!==axis&&key!==group);
  const fixed=facet?domainValues(data,facet)[cfg.slice]??domainValues(data,facet)[0]:null;
  let rows=facet?data.rows.filter(row=>row.settings[facet]===fixed):data.rows.slice();
  const xs=usedAxes.length?domainValues(data,axis):[], ys=group&&usedAxes.length?domainValues(data,group):[null];
  const groups=sweep?ys.slice(6*cfg.batch,6*cfg.batch+6):ys;
  if(sweep&&group)rows=rows.filter(row=>groups.includes(row.settings[group]));
  if(scatter)rows=rows.filter(row=>Number.isFinite(row.metrics[cfg.xmetric])&&Number.isFinite(row.metrics[metric]));
  const values=rows.map(row=>row.metrics[metric]).filter(Number.isFinite);
  const numeric=xs.length>0&&xs.every(Number.isFinite);
  const present=value=>Number.isFinite(value)?plotNum.format(value):"—";
  const fieldLabel=key=>info.fields[key].label+(info.fields[key].unit?" ("+info.fields[key].unit+")":"");
  const yLabel=metricLabel(data,metric), chartTitle=parts?translateUI(plotMixtures[cfg.mix].name):yLabel;
  const chartScale=values.length?plotScale(values,view==="bars"):null;
  const yAxisMargin=sweep||scatter?Math.max(39,...(chartScale?.ticks??[]).map(t=>plotMeasure(present(t),11)+14)):0;
  const rowLabelWidth=Math.round(Math.min(135,Math.max(70,stageWidth*.3)));
  const pad=12;
  let width=Math.max(200,stageWidth);
  if(matrix)width=Math.max(width,rowLabelWidth+xs.length*72+pad);
  else if(sweep&&!numeric)width=Math.max(width,yAxisMargin+xs.length*69+pad);
  const visibleWidth=Math.min(width,stageWidth);
  const isFa=labLanguage==="fa", titleX=isFa?visibleWidth-pad:pad;
  const titleSize=stageWidth<350?14:16;
  const titleLines=plotLines(chartTitle,visibleWidth-2*pad,titleSize,700);
  let titleBottom=23+(titleLines.length-1)*(titleSize+4);
  const svg=svgPiece("svg",{width,role:"group","aria-label":chartTitle,"font-family":plotFont,direction:"ltr"});
  svg.classList.add("study-svg");
  if(width>stageWidth)svg.classList.add("wide-plot");
  svg.dataset.view=view;
  svg.append(svgPiece("title",{},chartTitle+" · "+translateUI(plotViews[view])),
    svgPiece("desc",{},info.lessons[data.experiment.lesson].title+" · "+data.id),
    svgPiece("rect",{width:"100%",height:"100%",fill:"#ffffff"}));
  plotText(svg,titleX,23,chartTitle,{anchor:isFa?"end":"start",size:titleSize,color:plotInk,"font-weight":700,lines:titleLines});
  if(facet){
    const name=fieldLabel(facet)+" = "+plotAxisValue(data,facet,fixed),lines=plotLines(name,visibleWidth-2*pad);
    plotText(svg,titleX,titleBottom+20,name,{anchor:isFa?"end":"start",size:12,lines});
    titleBottom+=20+(lines.length-1)*16;
  }
  function finish(height){
    svg.setAttribute("height",height);
    svg.setAttribute("viewBox","0 0 "+width+" "+height);
    return svg;
  }
  const marks=[];
  let tabStop;
  function setTabStop(mark){
    tabStop?.setAttribute("tabindex","-1");
    tabStop=mark;mark.setAttribute("tabindex","0");
  }
  svg.addEventListener("keydown",event=>{
    if(event.altKey || event.ctrlKey || event.metaKey || event.shiftKey) return;
    const i=marks.indexOf(event.target);
    if(i<0) return;
    const stride=matrix?xs.length:1;
    const positions={Home:0,End:marks.length-1,ArrowRight:i+1,ArrowLeft:i-1,ArrowDown:i+stride,ArrowUp:i-stride};
    if(!Object.hasOwn(positions,event.key)) return;
    event.preventDefault();
    marks[Math.max(0,Math.min(marks.length-1,positions[event.key]))].focus();
  });
  function linkMark(items,description,shape,detail){
    const g=svgPiece("g",{tabindex:"-1",role:"button","aria-label":description,"data-case":items.map(row=>row.case).join(",")});
    marks.push(g);
    if(!tabStop) setTabStop(g);
    g.addEventListener("focus",()=>setTabStop(g));
    g.append(svgPiece("title",{},description));shape(g);svg.append(g);
    let next=0;
    function choose(){
      const row=items[next++%items.length];
      setTabStop(g);inspect(row,detail ? detail(row) : description);
    }
    g.addEventListener("click",choose);
    g.addEventListener("keydown",ev=>{
      if(ev.key==="Enter" || ev.key===" "){ev.preventDefault();if(!ev.repeat) choose();}
    });
  }
  if(!values.length&&!parts&&!matrix){
    const message=translateUI("برای این شاخص مقداری ثبت نشده است."), lines=plotLines(message,width-2*pad);
    plotText(svg,width/2,titleBottom+28,message,{size:12,lines});
    return finish(titleBottom+28+lines.length*16);
  }
  function legend(y,items){
    items.forEach((text,i)=>{
      const x=isFa?width-pad-5:pad+5, textX=x+(isFa?-13:13);
      const lines=plotLines(text,width-2*pad-18);
      plotMark(svg,x,y-4,i);
      plotText(svg,textX,y,text,{anchor:isFa?"end":"start",size:12,lines});
      y+=lines.length*16+5;
    });
    return y;
  }
  if(sweep||scatter){
    const top=titleBottom+30, bottom=top+(stageWidth<350?143:170);
    const left=yAxisMargin;
    const pxScale=scatter?plotScale(rows.map(row=>row.metrics[cfg.xmetric])):null;
    const right=width-((numeric||scatter)?24:pad);
    const span=right-left;
    const ratio=pxScale?.ratio??(value=>(value-xs[0])/(xs.at(-1)-xs[0]));
    const px=value=>left+span*((numeric||scatter)?ratio(value):(xs.indexOf(value)+.5)/xs.length);
    const py=value=>bottom-(bottom-top)*chartScale.ratio(value);
    for(const t of chartScale.ticks){
      const y=py(t);plotLine(svg,left,y,right,y);
      plotText(svg,left-8,y+4,present(t),{anchor:"end",size:11});
    }
    let y=bottom+19;
    if(scatter){
      for(const t of pxScale.ticks)plotLine(svg,px(t),top,px(t),bottom,plotGrid,{"stroke-dasharray":"2 4"});
      plotTicks(svg,pxScale.ticks,px,y,width,present);
    }else if(numeric){
      plotTicks(svg,xs,px,y,width,value=>plotAxisValue(data,axis,value));
    }else{
      const names=xs.map(value=>plotAxisValue(data,axis,value)),lines=names.map(name=>plotLines(name,span/xs.length-6,11));
      xs.forEach((value,i)=>plotText(svg,px(value),y,names[i],{size:11,lines:lines[i]}));
      y+=(Math.max(...lines.map(label=>label.length))-1)*15;
    }
    const label=scatter?metricLabel(data,cfg.xmetric):fieldLabel(axis), lines=plotLines(label,width-2*pad);
    plotText(svg,width/2,y+22,label,{size:12,lines,color:plotInk});
    y+=22+lines.length*16;
    if(sweep){
      groups.forEach((groupValue,i)=>{
        const points=xs.map(value=>rows.find(row=>row.settings[axis]===value&&(!group||row.settings[group]===groupValue)));
        let previous=null;
        const xPos=row=>px(row.settings[axis])+(numeric?0:(i-(groups.length-1)/2)*5);
        for(const row of points){
          const value=row?.metrics[metric];
          if(!Number.isFinite(value)){previous=null;continue;}
          const x=xPos(row), y=py(value);
          if(numeric&&previous)plotLine(svg,previous.x,previous.y,x,y,plotColors[i],{"stroke-width":2.5,"stroke-dasharray":["none","8 3","3 3","10 3 2 3","5 2","2 2"][i]});
          previous={x,y};
        }
        for(const row of points){
          if(!Number.isFinite(row?.metrics[metric]))continue;
          const x=xPos(row), y=py(row.metrics[metric]);
          linkMark([row],caseLabel(row,data)+" · "+yLabel+" "+format(row.metrics[metric]),g=>{
            g.append(svgPiece("circle",{cx:x,cy:y,r:12,fill:"transparent"}));plotMark(g,x,y,i,5.7);
          });
        }
      });
      if(group)y=legend(y+5,groups.map(value=>fieldLabel(group)+" · "+plotAxisValue(data,group,value)));
    }else{
      const clusters=new Map();
      for(const row of rows){
        const pair=[row.metrics[cfg.xmetric],row.metrics[metric]].join("/");
        if(!clusters.has(pair))clusters.set(pair,[]);
        clusters.get(pair).push(row);
      }
      const occupied=[];
      for(const items of clusters.values()){
        const row=items[0],x=px(row.metrics[cfg.xmetric]),y=py(row.metrics[metric]);
        const ids=items.map(item=>format(item.case)).join(", ");
        const readings=metricLabel(data,cfg.xmetric)+" "+format(row.metrics[cfg.xmetric])+" · "+yLabel+" "+format(row.metrics[metric]);
        linkMark(items,translateUI("حالت ")+ids+" · "+readings,g=>{
          g.append(svgPiece("circle",{cx:x,cy:y,r:12,fill:"transparent"}));plotMark(g,x,y,items.length>1?1:0,items.length>1?7:5.5);
          const text=items.length>1?"×"+format(items.length):format(row.case);
          const size=11,w=plotMeasure(text,size),tx=x+w+14>width?x-w-10:x+9,ty=y-7;
          if(clusters.size<=12&&!occupied.some(r=>tx+w>r.x&&r.x+r.w>tx&&Math.abs(ty-r.y)<size)){
            plotText(g,tx,ty,text,{anchor:"start",size,color:plotInk});
            occupied.push({x:tx,y:ty,w});
          }
        },active=>caseLabel(active,data)+" · "+readings);
      }
    }
    return finish(y+3);
  }
  if(matrix){
    const cell=(width-rowLabelWidth-pad)/xs.length;
    const lo=values.length?Math.min(...values):0,hi=values.length?Math.max(...values):0;
    const xLabel=fieldLabel(axis), xLines=plotLines(xLabel,width-rowLabelWidth-pad);
    const columns=xs.map(value=>plotAxisValue(data,axis,value));
    const colLines=columns.map(label=>plotLines(label,cell-8,11));
    const vertical=fieldLabel(group), verticalLines=plotLines(vertical,rowLabelWidth-pad-6,11);
    const start=titleBottom+24+xLines.length*16, center=(rowLabelWidth+width-pad)/2;
    plotText(svg,center,titleBottom+22,xLabel,{color:plotInk,size:12,lines:xLines});
    plotText(svg,rowLabelWidth-7,start,vertical,{anchor:"end",size:11,lines:verticalLines});
    columns.forEach((name,i)=>plotText(svg,rowLabelWidth+(i+.5)*cell,start,name,{size:11,lines:colLines[i]}));
    let y=start+Math.max(verticalLines.length,...colLines.map(label=>label.length))*15-3;
    ys.forEach(value=>{
      const name=plotAxisValue(data,group,value),lines=plotLines(name,rowLabelWidth-pad-6,11);
      const rowHeight=Math.max(39,lines.length*15+10);
      plotText(svg,rowLabelWidth-7,y+rowHeight/2+3-(lines.length-1)*7.5,name,{anchor:"end",size:11,lines});
      xs.forEach((x,i)=>{
        const row=rows.find(item=>item.settings[group]===value&&item.settings[axis]===x),val=row?.metrics[metric];
        const shade=Number.isFinite(val)?(hi===lo?.5:(val-lo)/(hi-lo)):null;
        const level=shade===null?-1:Math.round(shade*4);
        const color=["#ebf5f2","#cce7dd","#93c5b7","#387d72","#11564e"][level]??"#edf0f1";
        function tile(parent){
          parent.append(svgPiece("rect",{x:rowLabelWidth+i*cell+2,y,width:cell-4,height:rowHeight-4,rx:5,fill:color}));
          plotText(parent,rowLabelWidth+(i+.5)*cell,y+rowHeight/2+3,present(val),{color:level>=3?"#fff":plotInk,size:12,"font-weight":700});
        }
        if(row)linkMark([row],caseLabel(row,data)+" · "+yLabel+" "+(Number.isFinite(val)?format(val):"—"),tile);else tile(svg);
      });
      y+=rowHeight;
    });
    const key=values.length?translateUI("روشن تا تیره"):translateUI("برای این شاخص مقداری ثبت نشده است.");
    const keyLines=plotLines(key,width-2*pad);
    plotText(svg,width/2,y+14,key,{size:12,lines:keyLines});
    y+=keyLines.length*16;
    if(values.length){
      const colors=["#ebf5f2","#cce7dd","#93c5b7","#387d72","#11564e"];
      const legendX=width/2-30, swatch=12;
      colors.forEach((color,i)=>svg.append(svgPiece("rect",{x:legendX+i*swatch,y:y+3,width:swatch,height:8,fill:color})));
      plotText(svg,legendX-6,y+11,present(lo),{anchor:"end",size:11});
      plotText(svg,legendX+colors.length*swatch+6,y+11,present(hi),{anchor:"start",size:11});
      y+=16;
    }
    return finish(y+8);
  }
  if(!parts&&cfg.order!=="case")rows.sort((a,b)=>{
    const va=a.metrics[metric],vb=b.metrics[metric];if(!Number.isFinite(va))return Number.isFinite(vb)?1:a.case-b.case;if(!Number.isFinite(vb))return -1;
    return (cfg.order==="asc"?va-vb:vb-va)||a.case-b.case;
  });
  const mixture=parts?plotMixtures[cfg.mix]:null;
  const labels=rows.map(row=>{
    const values=parts?mixValues(row,cfg.mix):null, sum=values?values[0]+values[1]:0;
    return {values,sum,amount:parts?(sum>0?plotPercent.format(values[0]/sum):"—"):present(row.metrics[metric])};
  });
  const start=Math.max(35,...rows.map(row=>plotMeasure(format(row.case),12)+22));
  const end=width-Math.max(58,...labels.map(row=>plotMeasure(row.amount,12)+22)),span=end-start;
  const px=value=>start+chartScale.ratio(value)*span;
  let y=titleBottom+25;
  if(parts)y=legend(y,mixture.labels.map(translateUI));
  else{plotTicks(svg,chartScale.ticks,px,y,width,present);y+=9;}
  rows.forEach((row,i)=>{
    const val=row.metrics[metric], {values,sum,amount}=labels[i];
    const detail=parts?(values?mixture.labels.map((label,j)=>[translateUI(label),format(values[j]),mixture.unit].filter(Boolean).join(" ")).join(" / "):"—"):yLabel+" "+format(val);
    linkMark([row],caseLabel(row,data)+" · "+detail,g=>{
      const track=y+4;
      plotText(g,start-10,y+16,format(row.case),{anchor:"end",size:12});
      g.append(svgPiece("rect",{x:start,y:track,width:span,height:15,rx:4,fill:"#eef3f3"}));
      if(parts&&sum>0){
        const cut=span*values[0]/sum;
        for(const [x,w,c] of [[start,cut,plotColors[0]],[start+cut,span-cut,plotColors[1]]])if(w>0)g.append(svgPiece("rect",{x,y:track,width:w,height:15,fill:c}));
      }else if(!parts&&Number.isFinite(val)){
        g.append(svgPiece("rect",{x:Math.min(px(0),px(val)),y:track,width:Math.abs(px(val)-px(0)),height:15,rx:3,fill:plotColors[0]}));
        if(val===0)plotLine(g,px(0),y+3,px(0),y+20,plotInk);
      }
      plotText(g,end+8,y+16,amount,{anchor:"start",size:12,color:plotInk});
    });
    y+=34;
  });
  const key=parts?translateUI("عدد کنار میله سهم مؤلفهٔ اول است."):translateUI("شمارهٔ هر سطر، شناسهٔ حالت است.");
  const keyLines=plotLines(key,width-2*pad);
  plotText(svg,width/2,y+8,key,{size:12,lines:keyLines});
  return finish(y+keyLines.length*16+6);
}
