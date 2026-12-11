const $=id=>document.getElementById(id);
async function api(url,opt){const r=await fetch(url,opt);const d=await r.json();if(!r.ok)throw new Error(d.error||"Request failed");return d}
function toast(m){const t=$("toast");t.textContent=m;t.style.display="block";clearTimeout(t._t);t._t=setTimeout(()=>t.style.display="none",4500)}
function showError(e){if(e)console.warn("AWS fallback:",e)}
function bar(v){const c=v>85?"hot":v>65?"warn":"";return `<span class="bar"><i class="${c}" style="width:${Math.min(v,100)}%"></i></span>${v}%`}
const esc=s=>String(s).replace(/[&<>]/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;"}[c]));
async function loadMode(){const m=await api("/api/mode");const b=$("modeBadge");b.textContent=m.simulation?"Simulation Mode":"Live AWS (read-only)";b.className="badge "+(m.simulation?"sim":"live");return m}
$("modeBtn").onclick=async()=>{const m=await api("/api/mode");await api("/api/mode",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({simulation:!m.simulation})});await loadMode();window.refreshAll&&window.refreshAll();toast("Mode changed")};
const charts={};function chart(id,cfg){if(charts[id])charts[id].destroy();charts[id]=new Chart($(id),cfg)}
let selected=null,instances=[];
async function loadMonitoring(){
  try{
    const d=await api("/api/monitoring");instances=d.instances;showError(d.error);
    $("kRun").textContent=d.summary.running;$("kTotal").textContent=d.summary.total;
    $("kCpu").textContent=d.summary.avg_cpu+"%";$("kMem").textContent=d.summary.avg_memory+"%";
    $("srcNote").textContent="Data source: "+d.source+". Updated "+new Date().toLocaleTimeString();
    if(!selected&&instances.length)selected=instances[0].id;
    $("instBody").innerHTML=instances.length?instances.map(i=>`<tr class="click ${i.id===selected?"sel":""}" data-id="${i.id}">
      <td>${esc(i.name)}</td><td>${i.id}</td><td>${i.type}</td><td class="st-${i.state}">${i.state}</td><td>${i.az}</td>
      <td>${bar(i.cpu)}</td><td>${bar(i.memory)}</td></tr>`).join(""):'<tr><td colspan="7">No EC2 instances found in this region.</td></tr>';
    document.querySelectorAll("#instBody tr.click").forEach(r=>r.onclick=()=>{selected=r.dataset.id;loadMonitoring()});
    chart("barChart",{type:"bar",data:{labels:instances.map(i=>i.name),datasets:[
      {label:"CPU %",data:instances.map(i=>i.cpu),backgroundColor:"#0f766e"},
      {label:"Memory %",data:instances.map(i=>i.memory),backgroundColor:"#d9a441"}]},
      options:{scales:{y:{max:100,beginAtZero:true}}}});
    await loadTrend();await loadHistory();
  }catch(e){showError(e.message)}
}
async function loadTrend(){
  if(!selected)return;const t=await api("/api/cpu-trend/"+selected);
  const n=(instances.find(i=>i.id===selected)||{}).name||selected;
  $("trendTitle").textContent="CPU trend (last hour): "+n;
  chart("trendChart",{type:"line",data:{labels:t.labels,datasets:[{label:"CPU %",data:t.values,borderColor:"#0f766e",tension:.3}]},
    options:{scales:{y:{max:100,beginAtZero:true}}}});
}
async function loadHistory(){
  const h=await api("/api/history");
  $("histBody").innerHTML=h.length?h.map(r=>`<tr><td>${r.ts}</td><td>${r.instance_id}</td><td>${r.cpu}</td><td>${r.memory}</td><td>${r.source}</td></tr>`).join(""):'<tr><td colspan="5">No readings yet.</td></tr>';
}
window.refreshAll=loadMonitoring;$("refresh").onclick=loadMonitoring;
loadMode().then(loadMonitoring);setInterval(loadMonitoring,15000);
