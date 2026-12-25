"use strict";
const plan = el("plan"), selector = el("part");
const findPlan = key => data.plans.find(p=>p.plan === key);
const byPlan = (rows, key) => rows.filter(r=>r.plan === key);
const order = ["silo","cash","shared","no_ot","expanded","light","step","buffer"];
options(plan, order.map(key=>[key,findPlan(key).label]), order.includes(queryPlan()) ? queryPlan() : "shared");
const decisions = {
  shared:["Use three slots for P4 and two for P1.", "Leave P9 on its original schedule. Book one eight-hour block each for lithography and dry etch."],
  silo:["The separate requests cannot run together.", "The teams ask for nine early lots and exceed both base hour budgets. Even buying extra tool time cannot create four more pull-in slots."],
  cash:["Skip all five pull-ins to minimize cash.", "All deadlines still hold on paper. The trade-off is more backlog before W15."],
  no_ot:["No feasible mix at 150,000 reserve die.", "Protect the deadlines by negotiating extra tool hours or a higher limit on qualified stock."],
  expanded:["Get written approval for the higher release limit.", "This plan needs 158,000 qualified die at the same unit prices. It avoids both overtime charges."],
  light:["Buy enough cover to absorb small yield losses.", "Four P1 starts still suffice, but this plan uses all 110,000 qualified P1 reserve die."],
  step:["A fifth P1 lot is now mandatory.", "A 6% floor requires 5,280 extra P1 die. Four starts and the full P1 bank can leave only 5,000."],
  buffer:["Protect against a larger shortfall.", "The same 15 starts as at 6% now need another 10,000 reserve die, split between P4 and P9."]
};
const takeaways = {
  shared:"Against the minimum-premium plan, pay $3,550 more to remove 187,400 late die-weeks. At the assumed delay rates that avoids $5,209 in modeled charges, a net improvement of $1,659.",
  cash:"The additional $3,550 for five early lots buys time. At the assumed rates it cuts the delay charge by $5,209. Both plans ship the same cumulative quantity by W15.",
  silo:"Compare these requests with the shared plan. The quoted total excludes the cost of missing capacity and cannot be treated as an achievable saving.",
  expanded:"This alternative costs $480 less in premiums than buying overtime, before any fee for raising the bank limit. A quote above the $736 difference in total score would reverse the ranking.",
  light:"The P1 limit is the next constraint. Compare 5% with 6% cover. A change of one percentage point forces the model to buy an entire extra P1 lot.",
  step:"The extra P1 start uses the last allowed start for this product. The plan costs $3,315 more in premiums than 5% cover. Test whether the fifth lot is likely to finish by W20.",
  buffer:"The P1 order stays unchanged from 6% cover. Confirm whether smaller P4 and P9 shortfalls in severe cases justify the extra $1,375 in premiums."
};
function meter(name, values, cap, unit, places=0) {
  const total = values.reduce((a,b)=>a+b,0);
  const scale = Math.max(total,cap);
  const over = total > cap + .00001;
  const display = number(total,places)+" / "+number(cap)+unit;
  const breakdown = values.map((v,i)=>parts[i]+" "+number(v,places)+unit).join(", ");
  return '<div class="row smallrow"><b>'+name+'</b><span class="'+(over?"rust":"")+'">'+display+(over?" · over":"")+
    '</span></div><div class="track" role="img" title="'+breakdown+'" aria-label="'+name+' '+display+'. '+breakdown+'">'+
    values.map((v,i)=>v?'<i class="'+parts[i].toLowerCase()+'" style="width:'+100*v/scale+'%"></i>':"").join("")+
    (over?'<i class="limit" style="width:'+100*(scale-cap)/scale+'%"></i>':"")+'</div>';
}
function ledger() {
  const id = selector.value;
  const action = byPlan(data.actions,plan.value).find(a=>a.part===id);
  if (!action) return;
  el("ledger").innerHTML = byPlan(data.ledger,plan.value).filter(r=>r.part===id).map(r =>
    '<tr class="'+([16,action.gate].includes(r.week)?"on":"")+'"><td>W'+r.week+'</td>'+
    [r.opening_net,r.due,r.receipts,r.shipped,r.stock,r.backlog].map(n=>"<td>"+number(n)+"</td>").join("")+"</tr>").join("");
}
function update() {
  const k = plan.value, record = findPlan(k), status = record.status;
  const infeasible = status==="infeasible", approved = status==="feasible";
  el("badge").textContent = {feasible:"Meets modeled deadlines",infeasible:"Infeasible",conditional:"Needs bank approval",overbooked:"Over capacity"}[status];
  el("badge").className = "flag" + (approved ? "" : " warn");
  el("decision").className = "summary" + (approved ? "" : " warn");
  el("decision").innerHTML = "<b>"+decisions[k][0]+"</b> "+decisions[k][1];
  el("feasible").hidden = infeasible;
  el("infeasible").hidden = !infeasible;
  // The shared navigation carries approved orders into the risk study.
  if (infeasible) {
    fields([["Current bank","150,000","qualified die"],["Minimum bank",number(data.min_bank*1000),"if no overtime"],
            ["Extra release","+8,000","die to negotiate"],["Or buy overtime",data.min_blocks+" blocks","at current bank limit"]]);
    return;
  }
  fields([["Premium",money(record.premium_usd),"incremental cash"],["Delay charge",money(record.delay_usd),"modeled backlog cost"],
          ["Total score",money(record.score_usd),approved?"cash + delay charge":"conditional comparison"],
          ["Late die-weeks",number(record.late_die_weeks),"W13 through W21"]]);
  const actions = byPlan(data.actions,k);
  el("actions").innerHTML = rowsHTML(actions.map(a=>[swatch(a.part),a.pull,number(1000*a.bank_k),a.lots,"W"+a.gate]));
  el("totals").innerHTML = rowsHTML([["Total",record.pulled,number(1000*record.bank_k),record.starts,""]]);
  el("supply").textContent = "Closing stock in W21 is "+number(record.terminal_stock)+" die. The score assigns this stock no resale value or holding charge.";
  el("loads").innerHTML = ["Lithography","Dry etch"].map((t,j)=>
    meter(t,actions.map((a,i)=>a.lots*data.load[j][i]),data.base_hours[j]+data.block_hours*(j?record.etch_blocks:record.litho_blocks)," h",2)).join("")+
    meter("Early delivery",actions.map(a=>a.pull),data.slots," lots")+
    meter("Bank release",actions.map(a=>a.bank_k),record.bank_cap_k,"k die");
  el("hours").textContent = "Base hours are 120 and 66. Added hours are "+record.litho_blocks*8+" and "+record.etch_blocks*8+
    " respectively."+(k==="silo"?" Stripes show excess demand.":"");
  const weeks = byPlan(data.ledger,k);
  timeline("timeline",Array.from({length:9},(_,j)=>weeks.filter(r=>r.week===13+j).map(r=>r.backlog)),"Backlog",[16,18,19,20]);
  el("takeaway").textContent = takeaways[k];
  el("trade").textContent = approved ? "Study B keeps these decisions fixed and changes realized yield and cycle time." :
    "Study B compares plans under the original shared limits. It opens with the standard shared plan.";
  el("risk").href = "../risk/index.html?plan="+(approved?k:"shared");
  el("risk").textContent = approved?"Stress-test this plan →":"Stress-test the shared plan →";
  ledger();
}
el("key").innerHTML = parts.map(p=>"<span>"+swatch(p)+"</span>").join("");
el("source").innerHTML = rowsHTML(data.routes.map((r,i)=>[r.part,r.steps,r.litho_visits,number(data.load[0][i],3),r.etch_visits,number(data.load[1][i],3)]));
plan.addEventListener("change",update);
selector.addEventListener("change",ledger);
el("buy").addEventListener("click",()=>{plan.value="shared";update();plan.focus()});
el("add").addEventListener("click",()=>{plan.value="expanded";update();plan.focus()});
update();
