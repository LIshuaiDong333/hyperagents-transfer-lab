"use strict";
(async function sourceSelection() {
  const el = id => document.getElementById(id);
  const labels = {neither:"均不迁移", task:"仅解题程序", meta:"仅改进程序", both:"同时迁移"};
  function row(cells) {
    const tr = document.createElement("tr");
    for (const text of cells) tr.insertCell().textContent = text;
    return tr;
  }
  try {
    const response = await fetch("data/source-selection.json");
    if (!response.ok) throw new Error("选择策略重放未加载。");
    const {runs} = await response.json();
    for (const run of runs) el("selector-seed").add(new Option(run.seed, run.seed));
    function render() {
      const strategy = el("selector-choice").value, seed = el("selector-seed").value;
      const cases = runs.filter(r => seed === "all" || String(r.seed) === seed);
      const items = cases.reduce((s,r) => s + r.test_count, 0);
      const changed = cases.filter(r => r.selected[strategy] !== r.selected.reference).length;
      el("selector-result").textContent = "在 " + cases.length + " 棵源归档树中，有 " + changed + " 棵更换了迁移节点。每组使用相同的 " + items + " 条留出查询，终点候选按目标验证集选定。";
      el("selector-rows").replaceChildren(...Object.entries(labels).map(([arm,name]) => {
        let initial=0, final=0, reference=0;
        for (const r of cases) {
          const chosen = r.nodes[r.selected[strategy]].arms[arm];
          initial += chosen.initial; final += chosen.final;
          reference += r.nodes[r.selected.reference].arms[arm].final;
        }
        const delta = final - reference;
        return row([name, initial + " / " + items, final + " / " + items, (delta > 0 ? "+" : "") + delta]);
      }));
      el("selector-nodes").replaceChildren(...cases.map(r => {
        const id=r.selected[strategy], node=r.nodes[id];
        return row([r.seed, "#" + id, "#" + r.selected.reference, (node.source_validation * 100).toFixed(1) + "%"]);
      }));
    }
    el("selector-choice").addEventListener("change", render);
    el("selector-seed").addEventListener("change", render);
    render();
  } catch (error) {
    el("selector-result").textContent = "选择策略重放暂不可用。请打开重放数据核对。";
  }
})();
