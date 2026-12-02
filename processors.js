"use strict";

function profileFor(id, experiment) {
  return experiment?.processors?.[id] ?? info.processor_library?.[id];
}
function cpuFamily(id, experiment) { return profileFor(id,experiment)?.family ?? id; }
function processorOptions(model, experiment) {
  if (["parallel_roi","coherence"].includes(model.workload)) return model.cpus;
  const profiles={...info.processor_library,...experiment?.processors};
  return [...model.cpus,...Object.keys(profiles).filter(id=>model.cpus.includes(profiles[id].family))];
}
function cpuName(id, experiment) {
  const profile=profileFor(id,experiment);
  if (!profile) return info.processors[id]?.[0] ?? id;
  const all={...info.processor_library,...experiment?.processors};
  return Object.values(all).filter(p=>p.name===profile.name).length>1 ? profile.name+" · "+id.slice(-5) : profile.name;
}
function settingLabel(key,value,experiment) {
  return key==="cpu" ? cpuName(value,experiment) : info.fields[key]?.options?.[value] ?? value;
}
function profileFields(source) {
  const selected=source.sweep.cpu ?? [source.parameters.cpu];
  return selected.map(id=>profileFor(id,source)?.parameters ?? {});
}
function resultMetric(data,key) { return data.metric_definitions?.[key] ?? info.metrics[key]; }

function resultProfiles(data) {
  const section=el("details",null,"profile-result"), selected=new Set(data.rows.map(row=>row.parameters.processor_id).filter(Boolean));
  section.append(el("summary",translateUI("پردازنده‌های ساخته‌شده در این اجرا")));section.open=selected.size<=2;
  for(const id of selected) {
    const p=data.experiment.processors[id], card=el("article"), head=el("h3",p.name);
    head.append(el("bdi",p.simobject));card.append(head);
    const fields=Object.entries(p.parameters).map(([k,v])=>info.fields[k].label+" "+settingLabel(k,v,data.experiment)+(info.fields[k].unit?" "+info.fields[k].unit:""));
    for(const [k,v] of Object.entries(p.native))fields.push(k+" = "+v);
    if(fields.length)card.append(el("p",translateUI("تنظیمات ذخیره‌شده · ")+fields.join(translateUI("، "))));
    if(p.counters.length) {
      const stats=el("p",translateUI("شمارنده‌های هستهٔ صفر · "));p.counters.forEach((s,i)=>{if(i)stats.append(" / ");stats.append(el("bdi",s));});card.append(stats);
    }
    section.append(card);
  }
  section.append(el("p",translateUI("مقدار هر محور در جدول حالت‌ها ثبت شده است. خط تیره یعنی برای آن حالت مقداری ثبت نشده است."),"hint"));
  return section;
}

let processorProbe, openingProcessor=0, statsGeneration=0;
function recordedPicker(cls) {
  const panel=$("profile-recorded"), query=$("recorded-query"), list=$("recorded-options"), status=$("recorded-status");
  const generation=++statsGeneration;
  panel.open=false;query.hidden=true;$("recorded-label").hidden=true;query.value="";list.replaceChildren();status.textContent="";
  let loaded=false;
  panel.ontoggle=async()=>{
    if(!panel.open || loaded)return;
    loaded=true;status.textContent=translateUI("در حال خواندن آمار اجرای ذخیره‌شده…");
    try{
      const data=await request("/api/processor-stats?class="+encodeURIComponent(cls));
      if(generation!==statsGeneration)return;
      if(!data.stats.length){status.textContent=translateUI("پس از یک اجرای موفق با این کلاس، شمارنده‌های منتشرشدهٔ آن اینجا ظاهر می‌شوند.");return;}
      query.hidden=false;$("recorded-label").hidden=false;
      function choose(stat) {
        const known=[...$("profile-suggested").querySelectorAll("input")].find(e=>e.value===stat);
        const box=$("profile-counters"), extra=box.value.trim().split(/[,،\s]+/).filter(Boolean);
        if(known?.checked || extra.includes(stat)){profileNotice(translateUI("این شمارنده قبلاً انتخاب شده است."));return;}
        if(extra.length+$("profile-suggested").querySelectorAll(":checked").length>=4){profileNotice(translateUI("برای افزودن شمارنده، یکی از چهار انتخاب قبلی را بردارید."),true);return;}
        if(known)known.checked=true;else box.value=[...extra,stat].join(", ");
        profileNotice(translateUI("شمارندهٔ ")+stat+translateUI(" به گزارش این مدل اضافه شد."));
      }
      function paint() {
        const term=query.value.trim().toLowerCase(), matches=data.stats.filter(s=>s.toLowerCase().includes(term));
        const count=Math.min(matches.length,12);
        status.textContent=format(count)+translateUI(" از ")+format(matches.length)+translateUI(" شمارنده · حالت ")+format(data.case)+translateUI(" از اجرای ")+data.run;
        list.replaceChildren(...matches.slice(0,count).map(s=>button(s,()=>choose(s),"recorded-stat")));
      }
      query.oninput=paint;paint();
    }catch(err){if(generation===statsGeneration){status.textContent=err.message;loaded=false;}}
  };
}
function profileInput(key, spec, value, native, pinned=true) {
  const label=el("label"), title=el("span",native?key:spec.label);
  if(spec.unit)title.append(el("bdi",spec.unit,"unit"));
  const input=spec.options?selectField(spec,value):el("input");
  if(!spec.options) {
    input.type="number";input.dir="ltr";input.step="1";input.min=spec.min;input.max=spec.max;
    input.value=value ?? "";input.required=!native;
    if(native)input.placeholder=spec.min+" – "+spec.max;
  }
  input.id=(native?"native-":"profile-")+key;input.dataset.key=key;
  if(native){label.append(title,input);return label;}
  const wrap=el("div",null,"profile-control"), check=el("input");
  check.type="checkbox";check.checked=pinned;check.setAttribute("aria-label",translateUI("ذخیرهٔ ")+spec.label+translateUI(" در مدل"));
  check.onchange=()=>{input.disabled=!check.checked;};input.disabled=!pinned;
  label.append(check,title);input.setAttribute("aria-label",spec.label);wrap.append(label,input);return wrap;
}
function fillProfile(profile, preserveName=false) {
  const cls=$("profile-class").value, descriptor=processorProbe.classes[cls];
  if (!descriptor)return;
  $("profile-recorded").hidden=true;
  const family=descriptor.family, knobs=$("profile-knobs"), native=$("profile-native");
  if(!preserveName)$("profile-name").value=profile?.name ?? "";
  knobs.replaceChildren();native.replaceChildren();$("profile-suggested").replaceChildren();
  const inherited=(!profile && cpuFamily(doc.parameters.cpu,doc)===family) ? doc.parameters : {};
  const allowed=info.processor_knobs;
  const keys=["clock_mhz",...Object.keys(allowed).filter(k=>info.fields[k].group!==translateUI("کش و حافظه") && allowed[k].includes(family))];
  for (const k of keys) {
    const spec=info.fields[k], value=profile?.parameters[k] ?? inherited[k] ?? spec.default;
    knobs.append(profileInput(k,spec,value,false,!profile || Object.hasOwn(profile.parameters,k)));
  }
  for(const [k,[min,max]] of Object.entries(descriptor.native)) native.append(profileInput(k,{min,max},profile?.native[k],true));
  $("native-section").hidden=!native.children.length;$("native-section").open=Boolean(profile && Object.keys(profile.native).length);
  const known=processorProbe.suggestions[family], wanted=profile?.counters ?? known.slice(0,2);
  for (const stat of known) {
    const choice=el("label"), input=el("input");input.type="checkbox";input.value=stat;input.checked=wanted.includes(stat);
    const description=el("span",processorProbe.counters[stat][0]);description.append(el("bdi",stat));
    choice.append(input,description);$("profile-suggested").append(choice);
  }
  $("profile-counters").value=wanted.filter(s=>!known.includes(s)).join(", ");
  function preview() {
    const surface=$("profile-architecture"), path=el("ol"), value=k=>document.getElementById("profile-"+k)?.value;
    const steps=family==="o3"?[[translateUI("واکشی"),"Fetch"],[translateUI("صف دستور"),"IQ × "+value("iq")],[translateUI("صدور"),"Issue × "+value("issue_width")],[translateUI("نهایی‌سازی"),"Commit × "+value("commit_width")]]:
      family==="minor"?[[translateUI("واکشی اول"),"Fetch1"],[translateUI("واکشی دوم"),"Fetch2"],[translateUI("رمزگشایی"),"Decode × "+value("minor_width")],[translateUI("اجرا"),"Execute"]]:
      [[translateUI("دستور"),"RISC-V"],[family==="timing"?translateUI("هستهٔ ترتیبی"):translateUI("هستهٔ اتمی"),family==="timing"?"Timing":"Width × "+value("atomic_width")],
       [family==="noncaching"?translateUI("حافظهٔ مستقیم"):translateUI("درخواست حافظه"),family==="noncaching"?"DRAM":"Memory"]];
    for(const [name,measure] of steps){const stage=el("li");stage.append(el("strong",name),el("bdi",measure));path.append(stage);}
    surface.replaceChildren(el("p",info.processors[family][1]),path);
  }
  knobs.oninput=preview;preview();
  const compatible=!["parallel_roi","coherence"].includes(current().workload) && current().cpus.includes(family);
  $("profile-save").textContent=compatible?translateUI("ذخیره و انتخاب پردازنده"):translateUI("ذخیره و باز کردن کارگاه پردازنده");
  $("profile-save-hint").textContent=compatible?translateUI("در آزمایش، محور مقایسه بر مقدار ذخیره‌شدهٔ مدل اولویت دارد."):translateUI("این خانواده را می‌توانید در کارگاه مدل‌های پردازنده اجرا کنید.");
}
function readProfile() {
  const cls=$("profile-class").value, descriptor=processorProbe.classes[cls];
  function values(host) {
    return Object.fromEntries([...$(host).querySelectorAll("[data-key]")].filter(e=>!e.disabled && e.value.trim()!=="")
      .map(e=>[e.dataset.key,e.tagName==="SELECT"?e.value:Number(e.value)]));
  }
  const picked=[...$("profile-suggested").querySelectorAll(":checked")].map(e=>e.value);
  const extra=$("profile-counters").value.trim().split(/[,،\s]+/).filter(Boolean);
  return {version:1,name:$("profile-name").value.trim(),family:descriptor.family,simobject:cls,config_type:descriptor.config_type,
    parameters:values("profile-knobs"),native:values("profile-native"),counters:[...picked,...extra]};
}
function profileNotice(message, error=false) {
  const line=$("processor-message");line.textContent=message;line.classList.toggle("error",error);
  if(error)line.scrollIntoView({block:"nearest"});
}
async function openProcessor() {
  const token=++openingProcessor, dialog=$("processor-dialog"), form=$("processor-form");
  form.hidden=true;$("profile-export").disabled=true;$("profile-import").disabled=true;$("profile-source").disabled=true;
  $("processor-close").onclick=()=>dialog.close();
  dialog.showModal();profileNotice(translateUI("در حال خواندن کلاس‌های نمونهٔ RISC-V…"));
  try {
    const probe=await request("/api/processor-classes");
    if(token!==openingProcessor || !dialog.open)return;
    processorProbe=probe;
    const classes=Object.keys(probe.classes);if(!classes.length)throw Error(translateUI("در این ساخت، کلاس سازگار برای این کارگاه پیدا نشد."));
    const profiles={...info.processor_library,...doc.processors};
    const source=$("profile-source");source.replaceChildren(new Option(translateUI("پردازندهٔ تازه"),""));
    Object.entries(profiles).forEach(([id])=>source.add(new Option(cpuName(id,doc),id)));
    const select=$("profile-class");select.replaceChildren(...classes.map(k=>new Option(k,k)));
    function load(profile) {
      if(profile && !Object.hasOwn(probe.classes,profile.simobject))throw Error(translateUI("کلاس این مدل در فهرست نمونه‌های دمو وجود ندارد."));
      select.value=profile?.simobject ?? classes.find(k=>probe.classes[k].family===cpuFamily(doc.parameters.cpu,doc)) ?? classes[0];
      fillProfile(profile);form.hidden=false;
      profileNotice(profile?translateUI("با تغییر این مدل و ذخیره، نسخهٔ تازه‌ای به کتابخانه اضافه می‌شود."):"");
    }
    const selected=doc.sweep.cpu?.includes(previewedCpu)?previewedCpu:doc.parameters.cpu;
    source.value=profileFor(selected,doc)?selected:"";source.disabled=false;
    source.onchange=()=>{try{load(profiles[source.value]);}catch(e){profileNotice(e.message,true);form.hidden=true;}};
    select.onchange=()=>{fillProfile(null,true);profileNotice("");};
    $("profile-export").disabled=false;$("profile-import").disabled=false;
    $("profile-import").onclick=()=>$("profile-file").click();
    $("profile-file").onchange=async e=>{
      const file=e.target.files[0];if(!file)return;
      try{
        if(file.size>32768)throw Error(translateUI("فایل تعریف پردازنده باید کمتر از ۳۲ کیلوبایت باشد."));
        let value;try{value=JSON.parse(await file.text());}catch{throw Error(translateUI("فایل JSON خوانده نشد."));}
        const checked=await request("/api/processor-check",value);
        source.value="";load(checked);profileNotice(translateUI("مدل از فایل خوانده شد. برای افزودن به کتابخانه آن را ذخیره کنید."));
      }catch(err){profileNotice(err.message,true);}finally{e.target.value="";}
    };
    $("profile-export").onclick=()=>{
      if(form.hidden || !form.reportValidity())return;
      request("/api/processor-check",readProfile()).then(value=>downloadJson(value,"processor.json")).catch(err=>profileNotice(err.message,true));
    };
    form.onsubmit=async ev=>{
      ev.preventDefault();const save=$("profile-save");save.disabled=true;
      try{
        const result=await request("/api/processors",readProfile());
        info.processor_library[result.id]=result.processor;
        const incompatible=["parallel_roi","coherence"].includes(current().workload) || !current().cpus.includes(result.processor.family);
        if(incompatible)openLesson("cpu",true,false);
        doc.processors={...doc.processors,[result.id]:result.processor};doc.parameters.cpu=result.id;delete doc.sweep.cpu;
        processorKey="";dialog.close();changeProcessor();feedback(translateUI("پردازندهٔ «")+result.processor.name+translateUI("» ذخیره و برای آزمایش انتخاب شد."),true);
        $("base-cpu")?.focus({preventScroll:true});
      }catch(err){profileNotice(err.message,true);}finally{save.disabled=false;}
    };
    load(profiles[source.value]);$("profile-name").focus({preventScroll:true});
  }catch(e){profileNotice(e.message,true);}
}
