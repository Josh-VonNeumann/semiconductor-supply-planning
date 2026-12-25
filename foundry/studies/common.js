"use strict";
const data = window.STUDY;
const el = id => document.getElementById(id);
const number = (n, d=0) => Number(n).toLocaleString("en-US", {minimumFractionDigits:d, maximumFractionDigits:d});
const money = n => "$" + number(n);
const percent = n => number(n, 2) + "%";
const parts = ["P1", "P4", "P9"];
const swatch = p => '<i aria-hidden="true" class="dot '+p.toLowerCase()+'"></i>'+p;
const queryPlan = () => new URLSearchParams(location.search).get("plan");
function fields(items) {
  el("strip").innerHTML = items.map(([label,value,detail]) =>
    '<div><small>'+label+'</small><b>'+value+'</b><span>'+detail+'</span></div>').join("");
}
function options(select, items, key) {
  items.forEach(([v,text]) => select.add(new Option(text,v)));
  if (items.some(([v])=>v === key)) select.value = key;
}
function timeline(id, rows, label, focus=[]) {
  const tallest = Math.max(1, ...rows.map(row=>row.reduce((x,y)=>x+y,0)));
  el(id).innerHTML = rows.map((row,j) => {
    const y = row.reduce((a,b)=>a+b,0), week = j+13;
    const bars = row.map((v,i)=> v ? '<i class="'+parts[i].toLowerCase()+'" style="height:'+v/tallest*106+'px"></i>' : "").join("");
    const full = "W"+week+", "+label+" "+number(y)+" die";
    return '<div class="col" role="img" aria-label="'+full+'" title="'+full+'"><b>'+
      (y ? (y<1000?"<1":number(y/1000)) : "0")+'</b><div class="bar">'+bars+
      '</div><span class="tick '+(focus.includes(week)?"focus":"")+'">W'+week+'</span></div>';
  }).join("");
}
function rowsHTML(rows) {
  return rows.map(row => "<tr>"+ row.map(field => "<td>"+field+"</td>").join("")+"</tr>").join("");
}
if (location.protocol === "https:") {
  document.querySelectorAll("a[data-source]").forEach(a=>{
    a.href="https://github.com/Josh-VonNeumann/semiconductor-supply-planning/tree/main/foundry/studies"+a.dataset.source;
  });
}
