"use strict";

function coherenceTimeline(row, runId) {
  const trace=row.coherence, steps=trace.steps;
  const panel=el("section",null,"coherence-replay");
  const heading=el("h3",translateUI("مالک این خط کش کیست؟"));
  panel.setAttribute("aria-label",heading.textContent);
  const scope=el("p",translateUI("در MI_example هر خط فقط یک مالک معتبر دارد. مرحله‌ها را جابه‌جا کنید تا اثر هر خواندن و نوشتن را در کش هسته‌های دیگر ببینید."));
  const controls=el("div",null,"coherence-controls");
  controls.dir="ltr";
  const previous=button(translateUI("گام قبل"),()=>move(step-1),"hardware-tab");
  const next=button(translateUI("گام بعد"),()=>move(step+1),"hardware-tab");
  const scrub=el("input");scrub.type="range";scrub.dir="ltr";scrub.min=1;scrub.max=steps.length;
  scrub.setAttribute("aria-label",translateUI("گام ثبت‌شدهٔ مهمان"));
  scrub.oninput=()=>move(Number(scrub.value)-1);
  controls.append(previous,scrub,next);
  const choice=el("select"), lineLabel=el("label",translateUI("خط کش زیر نظر"));
  for(const button of [previous,next])button.dir=labLanguage==="fa"?"rtl":"ltr";
  const auto=el("option",translateUI("خط همان دسترسی"));auto.value="auto";choice.append(auto);
  trace.addresses.forEach((value,i)=>{const o=el("option",value);o.value=i;choice.append(o);});
  lineLabel.append(choice);lineLabel.hidden=trace.addresses.length<2;choice.onchange=paint;
  const literal=text=>{
    const value=el("bdi",text);
    value.dir="ltr";
    return value;
  };
  const action=el("strong"), tick=literal(), status=el("div",null,"coherence-status");
  status.setAttribute("aria-live","polite");status.append(action,tick);
  const word=el("p",null,"coherence-word");
  const cards=el("div",null,"coherence-cards");
  const raw=el("details",null,"coherence-events");
  raw.append(el("summary",translateUI("گذارهای ثبت‌شدهٔ Ruby در این گام")));
  const records=el("ul");raw.append(records);
  const source="/api/runs/"+runId+"/files/case-"+String(row.case).padStart(3,"0")+"/protocol.trace.gz?download";
  const note=el("p",translateUI("این نما فقط خط‌های دادهٔ آزمایش را دنبال می‌کند. بسته‌ها، فلیت‌ها و زمان در نمودارهای مقایسه، کل اجرا و همگام‌سازی هسته‌ها را هم در بر می‌گیرند."),"coherence-scope");
  panel.append(heading,scope,controls,lineLabel,status,word,cards,raw,note,link(translateUI("دریافت ردپای اصلی Ruby"),source,"download-link","download"));
  const names={read:translateUI("خواندن"),write:translateUI("نوشتن"),reread:translateUI("بازخوانی")};
  const coreLabel=translateUI("هسته"), roundLabel=translateUI("دور"),stepLabel=translateUI("گام");
  let step;
  function paint() {
    const current=steps[step], line=choice.value==="auto"?current.line:Number(choice.value);
    const states=current.states[line], before=step?steps[step-1].states[line]:states.map(()=>"I");
    const title=stepLabel+" "+format(step+1)+"/"+format(steps.length)+" · "+roundLabel+" "+format(current.round)+" · "+names[current.op]+" · "+coreLabel+" "+format(current.core);
    action.replaceChildren(stepLabel+" ",literal(format(step+1)+"/"+format(steps.length)),
      " · "+roundLabel+" "+format(current.round)+" · "+names[current.op]+" · "+coreLabel+" "+format(current.core));
    tick.textContent=trace.addresses[line]+"  ·  "+format(current.tick)+" tick";
    word.replaceChildren(translateUI("دسترسی این گام")+" · ",literal(trace.addresses[current.line]),
      " · "+translateUI("مقدار کلمه")+" ",literal(format(current.word)), " · ",literal(format(current.access_ns)+" ns"));
    scrub.setAttribute("aria-valuetext",title);
    cards.replaceChildren();records.replaceChildren();
    states.forEach((state,i)=>{
      const card=el("div",null,"coherence-cache"+(state==="M"?" owns":""));
      const label=el("strong",coreLabel+" "+format(i)+" · L1");
      const transition=literal(before[i]===state?state:before[i]+" → "+state);
      const meaning=state==="M"?translateUI("مالک معتبر"):state==="I"?translateUI("نامعتبر"):translateUI("در حال گذار");
      card.append(label,transition,el("span",meaning));cards.append(card);
    });
    for(const ev of current.events.filter(e=>e.line===line)){
      const item=el("li");item.append(el("span",coreLabel+" "+format(ev.core)),literal(ev.event+" · "+ev.before+" → "+ev.after),literal(format(ev.tick)+" tick"));
      records.append(item);
    }
    if(!records.childElementCount)records.append(el("li",translateUI("در این گام برای خط انتخابی گذاری ثبت نشد.")));
  }
  function move(value){
    step=Math.max(0,Math.min(steps.length-1,value));scrub.value=step+1;
    previous.disabled=step===0;next.disabled=step===steps.length-1;paint();
  }
  move(steps.findIndex(s=>s.op==="write"));return panel;
}
