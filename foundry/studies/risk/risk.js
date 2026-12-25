"use strict";
const env = el("environment");
const plans = {cash:"Min cash",shared:"Shared",light:"5% cover",step:"6% cover",buffer:"10% cover"};
let selected = Object.hasOwn(plans,queryPlan()) ? queryPlan() : "step";
const scenario = {
  reference:"Cycle times and lot yields still vary. No disruption is added to the benchmark.",
  joint:"A disruption has a 10% chance of affecting every new lot. It adds seven days and cuts mean yield by four percentage points.",
  severe:"Raise the assumed shared-event chance to 25%. All new lots affected by the event take seven more days and lose four percentage points of mean yield.",
  independent:"Each new lot has its own 10% chance of a seven-day delay and four-point mean yield loss. The sampled release week is still shared.",
  cycle:"A shared event with 10% probability adds seven days to all new lots. Their yield distributions stay unchanged.",
  yield:"A shared event with 10% probability cuts every new lot’s mean yield by four percentage points. Cycle times follow the original benchmark.",
  later:"Apply the 10% shared delay and yield shock to later benchmark cohorts. The plans are frozen and the simulation uses a different seed."
};
options(env, data.ceilings.map(e=>[e.environment,e.label]), "joint");
const buttons = [...document.querySelectorAll("[data-plan]")];
function showRisk() {
  const condition = env.value, matches = r=>r.environment === condition;
  const rows = data.risk.filter(matches), row = rows.find(r=>r.plan===selected);
  const ceiling = data.ceilings.find(matches).ceiling_pct;
  const results = data.parts.filter(r=>matches(r) && r.plan===selected);
  const profile = data.profile.filter(r=>matches(r) && r.plan===selected);
  const shared = rows.find(r=>r.plan==="shared");
  const weak = [...results].sort((a,b)=>a.clear_pct-b.clear_pct)[0];
  const diff = row.premium_usd-shared.premium_usd;
  const cost = !diff?"shared capacity plan":(diff>0?"+":"−")+money(Math.abs(diff))+" vs shared";
  buttons.forEach(b=>b.setAttribute("aria-pressed",String(b.dataset.plan===selected)));
  el("assumption").textContent = scenario[condition]+" Cover percentages set minimum spare stock in study A.";
  fields([["All deadlines met",percent(row.all_clear_pct),number(row.successes)+" of "+number(row.paths)+" paths"],
          ["Mean gap",number(row.mean_short_die),"die across cutoffs"],["Worst 5% gap",number(row.cvar95_short_die),"mean die short · CVaR"],
          ["Premium",money(row.premium_usd),cost]]);
  const changes = row.paired_hit_gain_pp;
  const decision = selected==="cash"||selected==="shared"?
    "Pull-ins reduce early backlog. Both unbuffered plans have the same deadline result because the borrowed lots come out of W15." :
    "Extra cover moves joint success by "+(changes>=0?"+":"")+number(changes,2)+" percentage points versus the shared plan.";
  el("decision").innerHTML = "<b>"+plans[selected]+".</b> "+decision+" The mean premium plus delay charge is <b>"+money(row.mean_score_usd)+"</b>.";
  el("compare").innerHTML = rows.map(r=>'<div class="cmp '+(r.plan===selected?"chosen":"")+
    '"><div class="row smallrow"><b>'+plans[r.plan]+'</b><b>'+percent(r.all_clear_pct)+'</b></div>'+
    '<div class="track" aria-hidden="true"><i style="width:'+r.all_clear_pct+'%"></i><strong style="left:'+ceiling+'%"></strong></div></div>').join("");
  el("bound").textContent = "The dashed line is a "+percent(ceiling)+" upper bound from P1 arrivals alone. Even perfect yield cannot put this model above that bound.";
  el("products").innerHTML = rowsHTML(results.map(r=>[swatch(r.part),"W"+r.gate,percent(r.clear_pct),number(r.mean_short_die),number(r.cvar95_short_die)]));
  el("failure").textContent = weak.part+" has the lowest individual clearance rate. It is the only product to miss in "+number(weak.only_failed_product)+" of "+number(row.paths-row.successes)+" failed paths.";
  el("paired").textContent = selected==="cash"||selected==="shared"?
    "Cash-only saves $3,550 upfront but raises the modeled total by $1,659 in every paired path." :
    "The paired 95% margin for the gain vs shared is ±"+number(row.paired_hit_mc95_half_pp,2)+" points. It covers simulation noise only.";
  timeline("timeline",profile.map(r=>[r.mean_backlog]),"Mean backlog",[16,18,19,20]);
  el("end").textContent = "At W21 close, average stock is "+number(row.mean_end_stock)+" die and "+number(row.mean_transit)+" more good die are still in transit.";
  el("suggestion").textContent = ceiling<90 ?
    "A 90% joint commitment exceeds the P1 arrival ceiling here. Check for additional qualified P1 stock, faster completion or a later cutoff before offering that date." :
    "The P1 arrival ceiling leaves little room for yield loss at a 90% joint target. Check the fifth lot’s completion date and the remaining tested stock before committing.";
  const extra = rows.find(r=>r.plan==="buffer"), step = rows.find(r=>r.plan==="step");
  const added = extra.successes-step.successes, reduction = step.cvar95_short_die-extra.cvar95_short_die;
  el("tail").textContent = "Moving from 6% to 10% cover costs another $1,375. "+
    (added?number(added)+" more paths clear every deadline. ":"The same number of paths clear. ")+
    (reduction?"The worst 5% gap falls by "+number(reduction)+" die on average.":"The worst 5% gap also stays the same.");
  el("allocation").href = "../allocation/index.html?plan="+selected;
  el("sweep").hidden = condition!=="joint";
  el("cover").value = data.plans.find(p=>p.plan===selected).cover_pct;
  displayGrid();
}
function displayGrid() {
  const i = Number(el("cover").value), g = data.grid[i];
  el("gridLabel").textContent = i+"%";
  el("gridReadout").innerHTML = [["All clear",percent(g.all_clear_pct)],["Premium",money(g.premium_usd)],
    ["Worst 5% gap",number(g.cvar95_short_die)],["Lots · P1 / P4 / P9",[g.p1_lots,g.p4_lots,g.p9_lots].join(" / ")]].map(
      ([label,value])=>"<div><small>"+label+"</small><b>"+value+"</b></div>").join("");
  el("gridNote").textContent = "Reserve by product, in thousands of die, is "+[g.p1_bank_k,g.p4_bank_k,g.p9_bank_k].join(" / ")+". Expected premium plus delay is "+money(g.mean_score_usd)+".";
  el("cover").setAttribute("aria-valuetext",i+"% extra cover");
  el("less").disabled = i===0;
  el("more").disabled = i===data.grid.length-1;
  [...el("grid").children].forEach((bar,j)=>bar.classList.toggle("chosen",i===j));
}
// The range is the single accessible chart input. The bars also respond to direct taps.
function setCover(value) {
  const slider = el("cover");
  slider.value = value;
  slider.dispatchEvent(new Event("input",{bubbles:true}));
  slider.dispatchEvent(new Event("change",{bubbles:true}));
}
el("less").addEventListener("click",()=>setCover(Number(el("cover").value)-1));
el("more").addEventListener("click",()=>setCover(Number(el("cover").value)+1));
data.grid.forEach(g=>{
  const bar = document.createElement("span");
  bar.title=g.cover_pct+"% cover, "+percent(g.all_clear_pct)+" all clear";
  bar.style.height=g.all_clear_pct+"%";
  el("grid").append(bar);
});
el("grid").addEventListener("click",event=>{
  const rect = el("grid").getBoundingClientRect();
  setCover(Math.floor((event.clientX-rect.left)*data.grid.length/rect.width));
});
el("timing").innerHTML = rowsHTML(data.timing.map(t=>[t.part,t.days,percent(t.fit_pct),percent(t.lognormal_pct),percent(t.later_pct)]));
buttons.forEach(b=>b.addEventListener("click",()=>{selected=b.dataset.plan;showRisk()}));
env.addEventListener("change",showRisk);
el("cover").addEventListener("input",displayGrid);
showRisk();
