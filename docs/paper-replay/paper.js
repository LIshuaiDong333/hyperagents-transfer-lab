"use strict";
const arms = {neither:"均不迁移", task:"仅解题器", meta:"仅改进器", both:"两者均迁移"};
const el = id => document.getElementById(id);
function node(tag, text, cls) {
  const n = document.createElement(tag);
  if (text !== undefined) n.textContent = text;
  if (cls) n.className = cls;
  return n;
}
async function read(path) {
  const r = await fetch(path);
  if (!r.ok) throw new Error("无法读取 " + path);
  return r.json();
}
function showResults(data) {
  const fmt = x => x.toFixed(3);
  function render() {
    const split=el("split").value, stat=el("stat").value;
    const scores=data.splits[split];
    const i=Number(el("source").value)-1;
    const bars=[], pairs=[];
    for (const [arm,name] of Object.entries(arms)) {
      const metric=scores[arm], value=metric[stat], ci=metric[stat+"_ci95"];
      const row=node("div",undefined,"bar-row"), track=node("div",undefined,"track");
      const interval=node("span",undefined,"interval"), dot=node("span",undefined,"dot");
      interval.style.left=(ci[0]*100)+"%"; interval.style.width=((ci[1]-ci[0])*100)+"%";
      dot.style.left=(value*100)+"%"; track.append(interval,dot); track.setAttribute("aria-hidden","true");
      row.setAttribute("aria-label",name+" "+fmt(value)+"，区间 "+fmt(ci[0])+" 至 "+fmt(ci[1]));
      row.title=name+" · 95% 区间 ["+fmt(ci[0])+", "+fmt(ci[1])+"]";
      row.append(node("span",name),track,node("strong",fmt(value))); bars.push(row);
      const cell=node("div",undefined,"cell");
      cell.append(node("span",name),node("strong",scores[arm].values[i].toFixed(2))); pairs.push(cell);
    }
    bars.push(node("p","横轴 0–1　● 组统计量　━ 95% 引导区间","chart-key"));
    el("bars").replaceChildren(...bars); el("pair").replaceChildren(...pairs);
    const label=stat==="median"?"中位数":"均值";
    el("summary").textContent="仅迁移改进器的"+label+"为 "+fmt(scores.meta[stat])+"，两者一起迁移为 "+fmt(scores.both[stat])+"。";
    const difference=scores.meta.values[i]-scores.task.values[i];
    el("pair-note").textContent="源运行 "+(i+1)+"：仅迁移改进器相对仅迁移解题器的差值为 "+(difference>=0?"+":"")+difference.toFixed(2)+"。";
  }
  for (const id of ["split","stat","source"]) el(id).addEventListener("change",render);
  render();
}
function showComponents(data) {
  function render() {
    const arm=el("filter").value, row=data.rows.find(r=>r.arm===arm);
    const changed=new Set(row.changed_files);
    el("files").replaceChildren(...data.files.map(name=>{
      const li=node("li"), flag=changed.has(name);
      li.append(node("code",name),node("span",flag?"携带修改":"初始版本",flag?"changed":""));return li;
    }));
    el("filter-note").textContent=arms[arm]+"这组共有 "+changed.size+" 个文件继承了示例补丁中的修改。";
  }
  el("filter").addEventListener("change",render); render();
}
Promise.all([read("data.json").then(showResults),read("components.json").then(showComponents)])
  .catch(e=>{el("failure").textContent=e.message;});
