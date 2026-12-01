"use strict";
const el = id => document.getElementById(id);
const labels = {neither:"均不迁移", task:"仅解题程序", meta:"仅改进程序", both:"同时迁移"};
const descriptions = {
  neither:"两个组件都从目标域的初始程序开始。",
  task:"沿用源域解题程序，改进程序从初始版本开始。",
  meta:"沿用源域改进程序，解题程序从初始版本开始。",
  both:"同时沿用源域选定的解题程序与改进程序。"
};
const percent = value => (100 * value).toFixed(1) + "%";
const pp = value => (value > 0 ? "+" : "") + (100 * value).toFixed(1).replace("-", "−");
const state = {report:null, seed:null, arm:"meta", domain:"target", candidate:0};
let hitAreas = [];

function node(tag, content, className) {
  const element = document.createElement(tag);
  if (content !== undefined) element.textContent = content;
  if (className) element.className = className;
  return element;
}
function selectValue(menu, options, selected) {
  menu.replaceChildren(...options.map(([value, name]) => new Option(name, String(value))));
  menu.value = String(selected);
}
function writePairs(target, pairs) {
  target.replaceChildren();
  for (const [key,value] of pairs) target.append(node("dt",key), node("dd",value));
}
function run() { return state.report.runs.find(r => r.seed === state.seed); }
function experiment() { return state.domain === "source" ? run().source : run().arms[state.arm]; }
function champion() { return state.domain === "source" ? experiment().selected : experiment().winner; }
function ancestry(archive, id) {
  const path = [];
  const byId = new Map(archive.map(n => [n.id,n]));
  let current = byId.get(id);
  while (current && !path.includes(current.id)) {
    path.push(current.id);
    current = byId.get(current.parent);
  }
  return path.reverse();
}
function setArm(arm) {
  state.arm = arm;
  el("condition").value = arm;
  if (state.domain === "target") state.candidate = champion();
  render();
}
function matrix() {
  el("matrix").replaceChildren();
  for (const arm of state.report.arms) {
    const summary = state.report.summary.find(s => s.arm === arm);
    const cell = node("button",undefined,"cell");
    cell.type = "button";
    cell.dataset.arm = arm;
    cell.setAttribute("aria-pressed", String(state.arm === arm));
    cell.setAttribute("aria-label",labels[arm] + "，中位提升 " + pp(summary.median_imp) + " 个百分点");
    cell.append(node("small",labels[arm]), node("strong",pp(summary.median_imp)));
    cell.addEventListener("click",()=>{setArm(arm); el("matrix").querySelector('[data-arm="'+arm+'"]').focus({preventScroll:true});});
    el("matrix").append(cell);
  }
  el("plate-note").textContent = descriptions[state.arm];
}
function scores() {
  const rows = run().arms;
  el("slope").replaceChildren();
  el("values").replaceChildren();
  for (const arm of state.report.arms) {
    const r = rows[arm];
    const line = node("button",undefined,"plot-row");
    line.type = "button";
    line.dataset.arm = arm;
    line.setAttribute("aria-pressed", String(state.arm === arm));
    line.setAttribute("aria-label",labels[arm] + "，起点 " + percent(r.root_test) + "，选中候选 " + percent(r.final_test));
    const track = node("span",undefined,"track");
    const segment = node("i",undefined,"segment");
    segment.style.left = (Math.min(r.root_test,r.final_test) * 100) + "%";
    segment.style.width = (Math.abs(r.root_test-r.final_test) * 100) + "%";
    const first = node("i",undefined,"dot start");
    first.style.left = 100 * r.root_test + "%";
    const last = node("i",undefined,"dot finish");
    last.style.left = 100 * r.final_test + "%";
    track.append(segment,first,last);
    line.append(node("span",labels[arm],"row-name"),track);
    line.addEventListener("click",()=>{setArm(arm);el("slope").querySelector('[data-arm="'+arm+'"]').focus({preventScroll:true});});
    el("slope").append(line);
    const tr = node("tr");
    for (const value of [labels[arm],percent(r.root_test),percent(r.final_test),pp(r.imp)+" pp"]) tr.append(node("td",value));
    el("values").append(tr);
  }
  const selected = rows[state.arm];
  el("pair-caption").textContent = "种子 " + state.seed + " · " + labels[state.arm] + "。从 " + percent(selected.root_test)
    + " 到 " + percent(selected.final_test) + "，相对自身起点 " + pp(selected.imp) + " 个百分点。";
  const b = state.report.budget;
  writePairs(el("budget"),[
    ["配对种子",state.report.seeds.length],["源域提案数",b.source_proposals],
    ["每个目标分支提案数",b.target_proposals],["每个目标分支保留样本",b.test_n]
  ]);
  const effects = state.report.paired_effects;
  const points = n => (n > 0 ? "+" : "") + (n*100).toFixed(2).replace("-","−");
  el("contrast-result").textContent = effects.map(e =>
    (e.base === "neither" ? "从初始解题程序出发" : "从移入的解题程序出发") +
    "，引入改进程序使最终测试分平均变化 " + points(e.mean) + " 个百分点，配对差值中位数为 " +
    points(e.median) + "。").join(" ");
  const examples = run().examples;
  const old = el("case-select").value;
  selectValue(el("case-select"),examples.map(r=>[r.id,r.id]),examples.some(r=>r.id===old) ? old : examples[0]?.id);
  el("case-select").disabled = !examples.length;
  example();
}
function example() {
  const box = el("case-evidence");
  box.replaceChildren();
  const row = run().examples.find(r=>r.id===el("case-select").value);
  if (!row) {box.textContent="这一种子的四组保留预测一致。";return;}
  const block = node("div",undefined,"query");
  block.append(node("small","实际查询"),node("strong",row.query),node("span","标注答案  "+row.answer));
  const table = node("table");
  const head = table.createTHead().insertRow();
  for (const name of ["迁移条件","返回书名","核验"]) head.append(node("th",name));
  const body = table.createTBody();
  for (const arm of state.report.arms) {
    const guess = row.predictions[arm], tr = body.insertRow();
    tr.append(node("td",labels[arm]),node("td",guess),node("td",guess===row.answer ? "命中" : "未命中"));
  }
  box.append(block,table);
}
function formatTask(task) {return Array.isArray(task) && task.length ? task.join(" → ") : "空操作序列";}
function formatMeta(meta) {return Object.entries(meta).map(([key,value])=>key+"="+value).join(" · ");}
function describeEdit(changes) {return changes && changes.length ? changes.join(" · ") : "沿用父代";}
function record() {
  const exp = experiment();
  const archive = exp.archive;
  const n = archive.find(item => item.id === state.candidate);
  const parent = archive.find(item => item.id === n.parent);
  el("record-title").textContent = "候选 #" + n.id + (n.id === champion() ? " · 验证集选中" : "");
  el("record-summary").textContent = "训练得分 " + percent(n.train) + "，验证得分 " + percent(n.validation) + "。";
  el("lineage").textContent = "祖先路径 " + ancestry(archive,n.id).map(i=>"#"+i).join(" → ");
  const taskP = [], metaP = [];
  if (parent) {
    taskP.push(["父代",formatTask(parent.task)],["编辑",describeEdit(n.edit.task)]);
    metaP.push(["父代",formatMeta(parent.meta)],["编辑",describeEdit(n.edit.meta)]);
  }
  taskP.push(["当前",formatTask(n.task)]);
  metaP.push(["当前",formatMeta(n.meta)]);
  writePairs(el("task-diff"),taskP);
  writePairs(el("meta-diff"),metaP);
}
function choose(id) {
  state.candidate = id;
  el("candidate").value = String(id);
  record();
  tree();
}
function tree() {
  const canvas = el("tree");
  if (!state.report) return;
  const archive = experiment().archive;
  const path = new Set(ancestry(archive,state.candidate));
  const levels = new Map();
  for (const entry of archive) {
    const depth = ancestry(archive,entry.id).length-1;
    if (!levels.has(depth)) levels.set(depth,[]);
    levels.get(depth).push(entry);
  }
  const depthCount = levels.size;
  const maxRows = Math.max(...[...levels.values()].map(g=>g.length));
  const width = canvas.getBoundingClientRect().width;
  const height = Math.max(width < 560 ? 165 : 180,maxRows * 22 + 42);
  const ratio = window.devicePixelRatio || 1;
  canvas.style.height = height + "px";
  canvas.width = Math.round(width * ratio);
  canvas.height = Math.round(height * ratio);
  const g = canvas.getContext("2d");
  g.scale(ratio,ratio);
  const pad = width < 500 ? 16 : 33;
  const points = new Map();
  for (const [depth,group] of levels) {
    for (const [k,n] of group.entries()) {
      const x = pad + depth * (width-2*pad)/Math.max(1,depthCount-1);
      const y = 13 + (k + 1) * (height-32)/(group.length+1);
      points.set(n.id,{x,y,id:n.id});
    }
  }
  for (const highlighted of [false,true]) {
    for (const n of archive) {
      const child = points.get(n.id), parent = points.get(n.parent);
      if (!parent || path.has(n.id)!==highlighted) continue;
      const middle = (child.x+parent.x)/2;
      g.beginPath();
      g.moveTo(parent.x,parent.y);
      g.bezierCurveTo(middle,parent.y,middle,child.y,child.x,child.y);
      g.strokeStyle = highlighted ? "#845034" : "#b5c2ad";
      g.lineWidth = highlighted ? 2.1 : 1;
      g.stroke();
    }
  }
  for (const p of points.values()) {
    const selected = p.id === state.candidate;
    g.beginPath();
    g.arc(p.x,p.y,selected ? 5 : 3.5,0,Math.PI*2);
    g.fillStyle = path.has(p.id) ? "#945534" : "#52735b"; g.fill();
    if (selected) {
      g.beginPath(); g.arc(p.x,p.y,8,0,Math.PI*2);g.strokeStyle="#945534";g.lineWidth=1;g.stroke();
      g.fillStyle="#66391e";g.font="12px Consolas,monospace";g.textAlign="center";g.fillText("#"+p.id,p.x,p.y-12);
    }
  }
  hitAreas = [...points.values()];
}
function selections() {
  const e = experiment();
  selectValue(el("candidate"),e.archive.map(n=>[n.id,"#"+n.id + (n.id === champion() ? " · 选中候选" : "")]),state.candidate);
  el("condition").disabled = state.domain === "source";
  el("archive-seed").textContent = "种子 " + state.seed + " ↑";
  el("graph-title").textContent = (state.domain === "source" ? "源域" : "目标域 · " + labels[state.arm]) + " / " + e.archive.length + " 个归档程序";
  record();
  tree();
}
function render() {matrix();scores();selections();}
async function init() {
  const res = await fetch("data/report.json");
  if (!res.ok) throw new Error("无法读取实测报告，可刷新后重试。");
  state.report = await res.json();
  state.seed = state.report.seeds[0];
  state.candidate = champion();
  selectValue(el("seed"),state.report.seeds.map(s=>[s,s]),state.seed);
  selectValue(el("condition"),state.report.arms.map(a=>[a,labels[a]]),state.arm);
  el("seed").onchange = () => {state.seed=Number(el("seed").value); state.candidate=champion();render();};
  el("domain").onchange = () => {state.domain=el("domain").value; state.candidate=champion();selections();};
  el("condition").onchange = () => setArm(el("condition").value);
  el("case-select").onchange = example;
  el("candidate").onchange = () => choose(Number(el("candidate").value));
  el("tree").onclick = event => {
    const box = el("tree").getBoundingClientRect();
    const d = p=>Math.hypot(p.x-(event.clientX-box.left),p.y-(event.clientY-box.top));
    const closest = hitAreas.reduce((a,b)=>d(a)<d(b) ? a : b);
    if (d(closest)<16) choose(closest.id);
  };
  new ResizeObserver(() => {if(state.report) tree();}).observe(el("tree").parentElement);
  render();
}
init().catch(error => {
  el("error").hidden = false;
  el("error").textContent = "实验数据载入失败。" + error.message;
});
