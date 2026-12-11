const $=id=>document.getElementById(id);
async function api(url,opt){const r=await fetch(url,opt);const d=await r.json();if(!r.ok)throw new Error(d.error||"Request failed");return d}
function toast(m){const t=$("toast");t.textContent=m;t.style.display="block";clearTimeout(t._t);t._t=setTimeout(()=>t.style.display="none",4500)}
function showError(e){if(e)console.warn("AWS fallback:",e)}
function bar(v){const c=v>85?"hot":v>65?"warn":"";return `<span class="bar"><i class="${c}" style="width:${Math.min(v,100)}%"></i></span>${v}%`}
const esc=s=>String(s).replace(/[&<>]/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;"}[c]));
async function loadMode(){const m=await api("/api/mode");const b=$("modeBadge");b.textContent=m.simulation?"Simulation Mode":"Live AWS (read-only)";b.className="badge "+(m.simulation?"sim":"live");return m}
$("modeBtn").onclick=async()=>{const m=await api("/api/mode");await api("/api/mode",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({simulation:!m.simulation})});await loadMode();window.refreshAll&&window.refreshAll();toast("Mode changed")};
const charts={};function chart(id,cfg){if(charts[id])charts[id].destroy();charts[id]=new Chart($(id),cfg)}
async function loadOpt(){
  try{
    const m=await loadMode();const d=await api("/api/optimization");showError(d.error);
    const c=d.cost,f=v=>"$"+v.toLocaleString(undefined,{minimumFractionDigits:2,maximumFractionDigits:2});
    $("kCur").textContent=f(c.current_monthly);$("kSave").textContent=f(c.potential_savings);
    $("kOpt").textContent=f(c.optimised_monthly);$("kYear").textContent=f(c.annual_savings);
    $("simNote").textContent=m.simulation?"Apply buttons change the simulated fleet only.":"Live mode is read-only. Switch to Simulation Mode to apply actions.";
    $("recBody").innerHTML=d.recommendations.map(r=>`<tr><td>${esc(r.name)}</td><td>${r.current_type}</td><td>${bar(r.cpu)}</td><td>${bar(r.memory)}</td>
      <td class="act ${r.action}">${r.action.replace("_"," ")}</td><td>${r.target_type}</td><td>$${r.monthly_savings}</td><td>${esc(r.reason)}</td>
      <td>${r.action==="NO_ACTION"?"":`<button data-i="${r.instance_id}" data-a="${r.action}" ${m.simulation?"":"disabled"}>Apply</button>`}</td></tr>`).join("")||'<tr><td colspan="9">No instances to analyse.</td></tr>';
    document.querySelectorAll("#recBody button").forEach(b=>b.onclick=()=>apply(b.dataset.i,b.dataset.a));
    chart("costChart",{type:"bar",data:{labels:d.instances.map(i=>i.name),datasets:[{label:"Monthly cost ($)",data:d.instances.map(i=>i.monthly_cost),backgroundColor:"#0f766e"}]},options:{scales:{y:{beginAtZero:true}}}});
    chart("saveChart",{type:"bar",data:{labels:["Current","Optimised"],datasets:[{label:"Monthly cost ($)",data:[c.current_monthly,c.optimised_monthly],backgroundColor:["#b36b00","#0f766e"]}]},options:{plugins:{legend:{display:false}},scales:{y:{beginAtZero:true}}}});
    loadHist();
  }catch(e){showError(e.message)}
}
async function apply(instance_id,action){
  try{const r=await api("/api/simulate",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({instance_id,action})});toast(r.message);loadOpt()}
  catch(e){toast(e.message)}
}
async function loadHist(){
  const h=await api("/api/optimization-history");
  $("optBody").innerHTML=h.length?h.map(r=>`<tr><td>${r.ts}</td><td>${r.instance_id}</td><td>${r.action}</td><td>${r.old_type}</td><td>${r.new_type}</td><td>$${r.monthly_savings}</td><td>${r.mode}</td></tr>`).join(""):'<tr><td colspan="7">No optimizations applied yet.</td></tr>';
}
$("reset").onclick=async()=>{await api("/api/simulate/reset",{method:"POST"});toast("Simulation reset");loadOpt()};
window.refreshAll=loadOpt;$("refresh").onclick=loadOpt;loadOpt();
