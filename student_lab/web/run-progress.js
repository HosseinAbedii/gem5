"use strict";

const phaseNames = {
  queued: "در صف", prepare: "آماده‌سازی برنامه",
  simulate: "شبیه‌سازی در gem5", measure: "بررسی خروجی و خواندن آمار",
  replay: "بازاجرای انرژی DRAM", case_done: "حالت تکمیل شد",
  report: "ساخت نمودارها و PDF", complete: "گزارش آماده است",
  failed: "اجرا با خطا پایان یافت", cancelled: "اجرا متوقف شد", interrupted: "اجرا قطع شد"
};
function elapsedLabel(start,end) {
  const seconds=Math.max(0,Math.floor((end-Date.parse(start))/1000));
  return Number.isFinite(seconds)?format(Math.floor(seconds/60))+" "+translateUI("دقیقه")+" · "+format(seconds%60)+" "+translateUI("ثانیه"):"—";
}
function updateRunClock() {
  const clock=$("live-elapsed");
  if(clock)clock.textContent=elapsedLabel(clock.dataset.start,Date.now());
}
function runTimeline(state, experiment) {
  const completed=state.status==="complete", pending=live(state.status);
  const panel=el(completed?"details":"section",null,"run-timeline");
  const heading=el(completed?"summary":"h2",translateUI("روند اجرای آزمایش"));heading.prepend(icon("clock"));panel.append(heading);
  const phase=state.phase ?? (pending?(state.current?"simulate":"queued"):state.status);
  const phaseLabel=key=>translateUI(phaseNames[key] ?? key);
  const events=state.events ?? [];
  const completedCases=state.done===state.total;
  const stopped=!pending&&!completed;
  const lastStage=stopped ? [...events].reverse().find(e=>["prepare","simulate","measure","replay","case_done","report"].includes(e.phase))?.phase : phase;
  const level=lastStage==="report"||completed?2:["simulate","measure","replay","case_done"].includes(lastStage)?1:0;
  const list=el("ol",null,"run-steps");
  [translateUI("آماده‌سازی"),translateUI("اجرای حالت‌ها"),translateUI("ساخت گزارش")].forEach((label,i)=>{
    const step=el("li");const reached=completed||i<level;
    step.className=reached?"is-done":!stopped && i===level?"is-current":"";
    if(pending&&i===level)step.setAttribute("aria-current","step");
    const mark=el("span",reached?null:format(i+1),"step-mark");if(reached)mark.append(icon("check"));
    step.append(mark,el("span",label));list.append(step);
  });
  const count=el("div",null,"run-count");count.append(el("strong",format(state.done)+translateUI(" از ")+format(state.total)),el("span",translateUI("حالت تکمیل‌شده")));
  const percent=new Intl.NumberFormat(numberLocale,{style:"percent",maximumFractionDigits:0});
  if(state.total)count.append(el("span","("+percent.format(state.done/state.total)+")"));
  if(pending||state.started_at&&events.length){
    const elapsed=el("bdi",null,"elapsed");
    if(pending){elapsed.id="live-elapsed";elapsed.dataset.start=state.started_at??state.created;}
    else elapsed.textContent=elapsedLabel(state.started_at,Date.parse(events.at(-1).at));
    count.append(el("span",translateUI("زمان سپری‌شده"),"run-elapsed-label"),elapsed);
  }
  const meter=el("progress",null,"run-progress");meter.max=state.total;meter.value=state.done;meter.setAttribute("aria-label",translateUI("پیشرفت شبیه‌سازی"));
  panel.append(list,count,meter);
  if(pending){
    const description=el("p",phaseLabel(phase),"phase-now");description.setAttribute("role","status");
    if(state.current && !completedCases){
      description.append(document.createTextNode(" · "+translateUI("حالت ")+format(state.current)));
      for(const [key,val] of Object.entries(state.case_settings??{})){
        const field=info.fields[key];if(field)description.append(el("span",[field.label,settingLabel(key,val,experiment),field.unit].filter(Boolean).join(" "),"phase-setting"));
      }
    }
    panel.append(description);
  }
  if(events.length){
    const history=el("ol",null,"run-log");
    for(const entry of (pending?events.slice(-7):events.slice()).reverse()){
      const time=el("time",new Date(entry.at).toLocaleTimeString(numberLocale,{hour:"2-digit",minute:"2-digit",second:"2-digit"}));
      time.dateTime=entry.at;time.dir="ltr";const item=el("li");const label=phaseLabel(entry.phase);
      item.append(time,el("span",label+(entry.case?" · "+translateUI("حالت ")+format(entry.case):"")));history.append(item);
    }
    panel.append(el("h3",pending?translateUI("آخرین رویدادها"):translateUI("رویدادهای ثبت‌شده")),history);
  }
  return panel;
}
