"""Interactive progress tracker + Readiness Simulator.

Rendered as a self-contained HTML component. Checkbox state is saved in the
browser's localStorage (wrapped in try/catch with an in-memory fallback), and
ticking items live-updates the progress bar and the projected readiness %.
"""
import hashlib
import json

HTML = """
<!doctype html><html><head><meta charset="utf-8">
<style>
  *{box-sizing:border-box}
  body{margin:0;font-family:"Source Sans Pro",-apple-system,Segoe UI,Roboto,sans-serif;color:#0f172a;background:transparent}
  .sim{display:grid;grid-template-columns:1fr 1fr;gap:12px;margin-bottom:14px}
  @media(max-width:620px){.sim{grid-template-columns:1fr}}
  .card{background:#fff;border:1px solid #e2e8f0;border-radius:14px;padding:14px 16px}
  .lbl{font-size:12px;font-weight:700;color:#64748b;text-transform:uppercase;letter-spacing:.04em}
  .big{font-size:34px;font-weight:800;line-height:1.1;margin:4px 0}
  .bar{height:12px;background:#e2e8f0;border-radius:99px;overflow:hidden;margin-top:8px;position:relative}
  .bar i{display:block;height:100%;border-radius:99px;transition:width .35s ease}
  .base{background:#94a3b8;position:absolute;left:0;top:0}
  .proj{background:#16a34a;position:absolute;left:0;top:0}
  .prog{background:#4f46e5}
  .sub{font-size:13px;color:#475569;margin-top:6px}
  h4{margin:16px 0 8px;font-size:15px}
  .phase{margin-bottom:10px}
  .phead{display:flex;justify-content:space-between;gap:8px;flex-wrap:wrap;margin-bottom:6px}
  .phead b{font-size:14px}.tag{font-size:12px;background:#eef2ff;color:#3730a3;border-radius:99px;padding:2px 10px;font-weight:600}
  label.row{display:flex;gap:10px;align-items:flex-start;padding:8px 10px;border-radius:10px;cursor:pointer;font-size:14px;line-height:1.35}
  label.row:hover{background:#f1f5f9}
  label.row input{margin-top:3px;width:17px;height:17px;accent-color:#16a34a;flex:none}
  label.row.done span.t{text-decoration:line-through;color:#94a3b8}
  .gain{margin-left:auto;font-size:12px;font-weight:700;color:#15803d;white-space:nowrap;padding-left:8px}
  button{background:#fff;border:1px solid #cbd5e1;border-radius:10px;padding:7px 14px;font-size:13px;font-weight:600;cursor:pointer;color:#334155}
  button:hover{background:#f1f5f9}
  .note{font-size:12px;color:#94a3b8;margin-top:8px}
</style></head><body>
<div class="sim">
  <div class="card"><div class="lbl">Milestone progress</div>
    <div class="big" id="pct">0%</div>
    <div class="bar"><i class="prog" id="pbar" style="width:0%"></i></div>
    <div class="sub" id="pcount"></div></div>
  <div class="card"><div class="lbl">Readiness simulator</div>
    <div class="big"><span id="from"></span> → <span id="to" style="color:#16a34a"></span></div>
    <div class="bar"><i class="base" id="bbar"></i><i class="proj" id="rbar"></i></div>
    <div class="sub" id="rnote">Tick milestones and projects to see your readiness grow.</div></div>
</div>
<div id="root"></div>
<div style="margin-top:10px"><button id="reset">Reset progress</button>
<div class="note">Progress is saved in this browser (localStorage).</div></div>
<script>
const DATA = __DATA__;
const KEY = "__KEY__";
let state = {};
const mem = {};
function load(){ try{ const raw = localStorage.getItem(KEY); if(raw) state = JSON.parse(raw)||{}; }catch(e){ state = mem.s||{}; } }
function save(){ try{ localStorage.setItem(KEY, JSON.stringify(state)); }catch(e){ mem.s = state; } }
function el(tag, cls, text){ const e=document.createElement(tag); if(cls) e.className=cls; if(text!==undefined) e.textContent=text; return e; }

const items = [];
function addItem(id, text, gain){ items.push({id, gain}); return {id, text, gain}; }

function buildRow(it){
  const lab = el("label","row"); const cb = document.createElement("input"); cb.type="checkbox"; cb.dataset.id=it.id;
  cb.checked = !!state[it.id];
  const t = el("span","t",it.text); const g = el("span","gain","+"+it.gain.toFixed(1)+"%");
  lab.append(cb,t,g); if(cb.checked) lab.classList.add("done");
  cb.addEventListener("change",()=>{ state[it.id]=cb.checked; lab.classList.toggle("done",cb.checked); save(); update(); });
  return lab;
}

function render(){
  const root = document.getElementById("root"); root.innerHTML=""; items.length=0;
  DATA.phases.forEach((p,pi)=>{
    const box = el("div","card phase");
    const h = el("div","phead"); h.append(el("b","",p.phase+" · "+p.focus), el("span","tag",p.weeks));
    box.append(h);
    const per = p.tasks.length ? p.gain/p.tasks.length : 0;
    p.tasks.forEach((t,ti)=> box.append(buildRow(addItem("p"+pi+"t"+ti, t, per))));
    const d = el("div","sub","Deliverable: "+p.deliverable); d.style.margin="4px 10px 0"; box.append(d);
    root.append(box);
  });
  root.append(el("h4","","Projects (each one boosts your readiness)"));
  const pb = el("div","card");
  DATA.projects.forEach((p,i)=> pb.append(buildRow(addItem("proj"+i, p.level+": "+p.title, p.boost))));
  root.append(pb);
  update();
}

function update(){
  let done=0, gain=0;
  items.forEach(i=>{ if(state[i.id]){ done++; gain+=i.gain; } });
  const total = items.length, pct = total? Math.round(100*done/total):0;
  const base = DATA.base, proj = Math.min(100, Math.round(base+gain));
  document.getElementById("pct").textContent = pct+"%";
  document.getElementById("pbar").style.width = pct+"%";
  document.getElementById("pcount").textContent = done+" of "+total+" milestones complete";
  document.getElementById("from").textContent = base+"%";
  document.getElementById("to").textContent = proj+"%";
  document.getElementById("bbar").style.width = base+"%";
  document.getElementById("rbar").style.width = proj+"%";
  document.getElementById("rbar").style.opacity = .85;
  document.getElementById("bbar").style.zIndex = 2;
  document.getElementById("rnote").textContent = proj>base ? "+"+(proj-base)+" points from completed work. Keep going!" : "Tick milestones and projects to see your readiness grow.";
}

document.getElementById("reset").addEventListener("click",()=>{ state={}; save(); render(); });
load(); render();
</script></body></html>
"""


def tracker_key(result, profile):
    """Stable storage key so each distinct plan keeps its own progress."""
    raw = json.dumps(
        [result["target_role"], profile["weeks"], profile["hours_per_week"],
         result["where_do_i_stand"]["readiness_score"],
         [p["title"] for p in result["what_next"]["projects"]]],
        sort_keys=True)
    return "pathfinder_progress_" + hashlib.sha1(raw.encode()).hexdigest()[:12]


def tracker_html(result, profile):
    wn = result["what_next"]
    data = {
        "base": result["where_do_i_stand"]["readiness_score"],
        "phases": [{"phase": p["phase"], "weeks": p["weeks"], "focus": p["focus"],
                    "tasks": p["tasks"], "deliverable": p["deliverable"],
                    "gain": p["readiness_gain"]} for p in wn["roadmap"]],
        "projects": [{"level": p["level"], "title": p["title"], "boost": p["readiness_boost"]}
                     for p in wn["projects"]],
    }
    payload = json.dumps(data).replace("<", "\\u003c")
    return HTML.replace("__DATA__", payload).replace("__KEY__", tracker_key(result, profile))


def tracker_height(result):
    wn = result["what_next"]
    rows = sum(len(p["tasks"]) for p in wn["roadmap"]) + len(wn["projects"])
    return 330 + rows * 42 + len(wn["roadmap"]) * 70
