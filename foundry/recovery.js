/* model is the same set of seven plans and three paths used in the printed brief. */
(() => {
  "use strict";
  const byId = id => document.getElementById(id);
  const num = n => n.toLocaleString("en-US");
  const usd = n => "$" + num(n);
  const cells = (a,tag="td") => a.map(v=>"<"+tag+">"+v+"</"+tag+">").join("");
  const choice = byId("choice");
  const release = byId("scenario");
  const labels = ["Starts","Cycle slip","Yield"];
  const formulas = ["2 × 22,500","5 × 22,500","825,000 × 6%"];
  const colors = ["#344d74","#ba6a23","#00907a"];
  Object.values(model.loss).forEach((n,i) => {
    byId("flow").innerHTML += '<div style="background:'+colors[i]+';width:'+100*n/model.gap+'%"></div>';
    byId("loss").innerHTML += "<tr>"+cells(['<span class="swatch" style="background:'+colors[i]+'"></span>'+labels[i],formulas[i],num(n)])+"</tr>";
  });
  const names = {
    "Wait":"Wait for the delayed lots", "New starts":"Start five new lots",
    "Pull only":"Advance five lots only", "Base cover":"Release 102,000 reserve die",
    "Min. spend":"Release 107,000 reserve die",
    "Selected":"Recommended · reserve + 4 lots", "Full pull":"Reserve + five early lots"
  };
  for (const [name,action] of Object.entries(model.plans)) {
    const selected = name === "Selected";
    choice.add(new Option(names[name],name,selected,selected));
    const button = '<button type="button" class="pick-action" data-action="'+name+'" aria-label="'+names[name]+'">'+(selected?"Recommended":name)+'</button>';
    byId("comparison").innerHTML += "<tr>"+cells([button,action.bank_k,action.pull,action.start,usd(action.premium_usd),
      action.clear?"W"+action.clear:">W21",num(action.worst_die_weeks/1000)])+"</tr>";
  }
  byId("comparison").addEventListener("click", e => {
    const b = e.target.closest("tr")?.querySelector("button");
    if (b) {
      choice.value = b.dataset.action;
      choice.dispatchEvent(new Event("change", {bubbles:true}));
    }
  });
  for (const p of model.rates) {
    byId("rates").innerHTML += "<tr>"+cells([p.rate,p.bank_k,p.pull,p.start,usd(p.premium_usd),usd(p.score_usd)])+"</tr>";
  }

  const chart = byId("backlog-chart");
  function draw() {
    const values = name => [model.gap,...model.plans[name].paths[release.value].map(r=>r.backlog)];
    const y = n => 156-134*n/model.gap;
    const width = Math.max(245, Math.round(chart.clientWidth));
    const x = i => 32+(width-49)*i/9;
    const path = series => series.map((n,i)=>(i?"L":"M")+x(i)+" "+y(n)).join(" ");
    const picked = values(choice.value);
    const waiting = values("Wait");
    let svg = '<svg role="img" aria-label="Weekly backlog, thousands of die, W12 through W21. '+picked.map(n=>num(n/1000)).join(", ")+'." viewBox="0 0 '+width+' 188">';
    for (const t of [0,50,100,150,200]) {
      svg += '<path d="M32 '+y(t*1000)+'H'+(width-14)+'" stroke="#dfe6ed"/><text text-anchor="end" x="25" y="'+(y(t*1000)+4)+'">'+t+'</text>';
    }
    svg += '<path d="M'+x(4)+' 20V156" stroke="#a36921" stroke-dasharray="3 3"/><text class="target-text" x="'+x(4)+'" y="12" text-anchor="middle">W16 target</text>';
    svg += '<path d="'+path(picked)+' L'+x(9)+' 156H32Z" fill="#088974" fill-opacity=".08"/>';
    svg += '<path d="'+path(waiting)+'" fill="none" stroke="#6a7b96" stroke-width="2" stroke-dasharray="5 4"/>';
    svg += '<path d="'+path(picked)+'" fill="none" stroke="#00705e" stroke-width="2.7" stroke-linejoin="round"/>';
    picked.forEach((n,i) => {
      svg += '<circle cx="'+x(i)+'" cy="'+y(n)+'" r="3.4" stroke="white" stroke-width="1.1" fill="#00705e"><title>W'+(i+12)+' · '+num(n)+' die</title></circle>';
      if (width > 370 || i % 2 === 0 || i === 9) {
        svg += '<text x="'+x(i)+'" y="177" text-anchor="middle">W'+(i+12)+'</text>';
      }
    });
    chart.innerHTML = svg+"</svg>";
  }

  function show() {
    const plan = model.plans[choice.value], rows = plan.paths[release.value];
    const last = Math.max(12,...rows.filter(r=>r.backlog).map(r=>r.week));
    const late = rows.reduce((total,r)=>total+r.backlog,0);
    const score = plan.premium_usd+.02*late;
    const released = rows.find(r=>r.delayed);
    byId("when").textContent = last===21?"Still open":"W"+(last+1);
    byId("deadline").textContent = last<16?"Meets W16 target":"Misses W16 target";
    byId("when").classList.toggle("miss",last>=16);
    byId("spend").textContent = usd(plan.premium_usd);
    byId("exposure").textContent = num(late);
    byId("total").textContent = usd(score);
    const outcome = byId("outcome");
    outcome.classList.toggle("warn",last>=16);
    const desc = [];
    if (plan.bank_k) desc.push(num(plan.bank_k*1000)+" reserve die in W14");
    if (plan.pull) desc.push(plan.pull+" lots advanced from W15 to W13");
    if (plan.start) desc.push(plan.start+" additional starts delivered in W21");
    outcome.textContent = (desc.length?desc.join(" and "):"No additional supply or early shipments")+
      ". The five delayed lots deliver "+num(released.delayed)+" die in W"+released.week+".";
    const benchmark = model.plans["Wait"].paths[release.value].reduce((total,r)=>total+r.backlog,0);
    const change = usd(Math.abs(.02*benchmark-score));
    byId("change").textContent = choice.value==="Wait" ?
      "Waiting leaves "+num(rows.at(-1).backlog)+" die outstanding at the end of W21." :
      "Compared with waiting, this plan avoids "+num(benchmark-late)+" late die-weeks and costs "+change+(.02*benchmark>=score?" less":" more")+" including delay charges.";
    document.querySelectorAll(".pick-action").forEach(b => {
      const on = b.dataset.action === choice.value;
      b.closest("tr").classList.toggle("active",on);
      b.setAttribute("aria-pressed",String(on));
    });
    let table="<thead><tr>"+cells(["Good die (k)",...rows.map(r=>"W"+r.week)],"th")+"</tr></thead><tbody>";
    for (const [field,label] of Object.entries({receipts:"Receipts",shipped:"Shipped",backlog:"Ending backlog",stock:"Ending stock"})) {
      table+='<tr><td>'+label+'</td>'+rows.map(r=>'<td class="'+(field==="backlog"?(r[field]?"late":"on"):"")+'">'+num(r[field]/1000)+'</td>').join("")+"</tr>";
    }
    byId("timeline").innerHTML = table+"</tbody>";
    draw();
  }
  choice.onchange=show;
  release.onchange=show;
  new ResizeObserver(draw).observe(chart);
  show();
})();
