"use strict";
const $ = id => document.getElementById(id);
const val = id => $(id).value;
const pct = x => x == null ? "—" : (100*x).toFixed(2)+"%";
const num = x => Math.round(x).toLocaleString("en-US");
const weeks = x => x.toFixed(3);
const signed = x => (x>0 ? "+" : x<0 ? "−" : "") + Math.abs(x).toFixed(2);
const points = x => signed(x*100)+" pp";
const labels = {"SARIMA13":"SARIMA (13)", "TimesFM mean":"TimesFM", "TimesFM median":"TimesFM · median",
  "Average":"History mean", "Last":"Last week", "Trend":"Linear trend", "Block P90":"Block P90",
  "Local":"Local history", "Network":"Network shares", "Transfer":"Previous generation", "AgeMatch":"Matched stage*"};
const nameOf = model => labels[model] || model;
function loadTable(key) {
  const [names, rows] = tables[key];
  return rows.map(row => Object.fromEntries(names.map((field,i) => [field,row[i]])));
}
function bar(x, max, label) {
  const width = Math.max(0, Math.min(100,100*x/max));
  return '<span class="bar" aria-hidden="true"><i style="width:'+width+'%"></i></span>'+label;
}
function row(cells, style="") {
  return '<tr class="'+style+'">'+cells.map(x=>'<td>'+x+'</td>').join("")+'</tr>';
}
function metrics(id, items) {
  $(id).innerHTML = items.map(([label,value,caption]) =>
    '<div><small>'+label+'</small><b>'+value+'</b><span>'+caption+'</span></div>').join("");
}
function listen(ids, render) {
  for (const id of ids) $(id).addEventListener("change",render);
  render();
}
