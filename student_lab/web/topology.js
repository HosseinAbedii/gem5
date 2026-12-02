"use strict";

function coreCountControls(source) {
  const panel=el("section",null,"core-counts");
  const title=el("strong",translateUI("هسته‌های پردازنده"));title.id="core-count-title";
  panel.setAttribute("aria-labelledby",title.id);panel.append(title);
  const supported=info.lessons[source.lesson].fields.includes("cores");
  const count=source.parameters.cores??1, axis=source.sweep.cores;
  const summary=axis?axis.map(format).join(" / "):format(count);
  if(mode==="json"){
    panel.append(el("bdi",summary));return panel;
  }
  const choices=el("div",null,"core-choices");
  choices.setAttribute("role","group");choices.setAttribute("aria-labelledby",title.id);
  for(const [value,name] of [[1,"۱ هسته"],[2,"۲ هسته"],[4,"۴ هسته"],["compare","مقایسهٔ ۱، ۲ و ۴"]]){
    const b=button(translateUI(name),()=>chooseCoreCount(value,supported),"hardware-tab");b.id="core-count-"+value;
    b.setAttribute("aria-pressed",String(value==="compare"?axis?.length===3:!axis&&count===value));choices.append(b);
  }
  panel.append(choices);
  if(!supported)panel.append(el("small",translateUI("این برنامه تک‌هسته‌ای است. انتخاب چند هسته، کارگاه پردازش موازی را با همین مدل پردازنده باز می‌کند."),"cpu-help"));
  return panel;
}
function chooseCoreCount(selection,supported){
  if(!supported && selection===1){
    $("work-structure")?.querySelector('[data-component="cores"]')?.click();return;
  }
  const compare=selection==="compare";
  if(!supported){
    remember();
    const model=info.lessons.processes;
    const source=formExperiment(),next=copy(model.template);
    const id=source.sweep.cpu?.includes(previewedCpu)?previewedCpu:source.sweep.cpu?.[0]??source.parameters.cpu;
    next.parameters.cpu=id;
    const profile=profileFor(id,source);
    if(profile)next.processors={[id]:profile};
    const selected={...source.parameters};
    let position=previewCase-1;
    for(const [key,values] of Object.entries(source.sweep).reverse()){
      if(values.length){selected[key]=values[position%values.length];position=Math.floor(position/values.length);}
    }
    for(const key of model.fields){
      if(["cpu","cores"].includes(key)||!Object.hasOwn(selected,key))continue;
      if(model.availability?.[key]&&!model.availability[key].includes(cpuFamily(id,source)))continue;
      next.parameters[key]=selected[key];
    }
    next.sweep=source.sweep.l3_kib&&cpuFamily(id,source)!=="noncaching"?{l3_kib:[...source.sweep.l3_kib]}:{};
    if(compare)next.sweep.cores=[1,2,4];else next.parameters.cores=selection;
    adopt(next);route("#model=processes");focusField="cores";bump();
    $("lesson-title").focus({preventScroll:true});window.scrollTo(0,0);return;
  }
  if(compare && !doc.sweep.cores && Object.keys(doc.sweep).length===3){
    feedback(translateUI("ابتدا یکی از سه محور مقایسه را حذف کنید."));return;
  }
  if(compare){doc.sweep.cores=[1,2,4];}
  else {delete doc.sweep.cores;doc.parameters.cores=selection;}
  focusField="cores";previewCase=1;renderAxes();renderFields(true);bump();
  $("core-count-"+selection)?.focus({preventScroll:true});
}
