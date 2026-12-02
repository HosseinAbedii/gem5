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
  if (selection === 1 && !supported) {
    $("work-structure").querySelector('[data-component="cores"]')?.click();
    return;
  }
  if (!Array.isArray(doc.sweep.cores)) openLesson("processes",true);
  const position = doc.sweep.cores.indexOf(selection);
  focusField = "cores";
  previewCase = position < 0 ? 1 : position + 1;
  updateArchitecture();
}
