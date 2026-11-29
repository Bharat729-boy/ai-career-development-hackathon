"""Pathfinder AI: personalised AI career platform (Streamlit).

Flow: onboarding -> AI skill-gap analysis -> time-bound roadmap + tracker.
"""
import html
import json

import streamlit as st
import streamlit.components.v1 as components
from dotenv import load_dotenv

from core.knowledge import NOT_SURE, OTHER, ROLES
from core.llm import analyze, resolve_key, DEFAULT_MODELS
from tracker import tracker_html, tracker_height

load_dotenv()

st.set_page_config(page_title="Pathfinder AI", page_icon="🧭", layout="wide")

E = html.escape  # every model-generated string is escaped before hitting HTML

CSS = """
<style>
.block-container{padding-top:2rem;max-width:1150px;position:relative;z-index:1}

@keyframes iosAurora {
    0% {
        background-position: 8% 12%, 92% 18%, 50% 92%, 0% 50%;
    }
    50% {
        background-position: 22% 28%, 76% 32%, 38% 72%, 100% 50%;
    }
    100% {
        background-position: 8% 12%, 92% 18%, 50% 92%, 0% 50%;
    }
}

@keyframes iosSpringUp {
    0% {
        opacity: 0;
        transform: translateY(16px) scale(0.975);
    }
    70% {
        opacity: 1;
        transform: translateY(-2px) scale(1.005);
    }
    100% {
        opacity: 1;
        transform: translateY(0) scale(1);
    }
}

@keyframes iosGlossSweep {
    0% { left: -75%; opacity: 0; }
    25% { opacity: 0.75; }
    100% { left: 135%; opacity: 0; }
}

.stApp {
    background-color: #eef2ff;
    background-image:
        radial-gradient(circle at 8% 12%, rgba(99, 102, 241, 0.36) 0%, transparent 48%),
        radial-gradient(circle at 92% 18%, rgba(217, 70, 239, 0.25) 0%, transparent 46%),
        radial-gradient(circle at 50% 92%, rgba(6, 182, 212, 0.32) 0%, transparent 52%),
        linear-gradient(135deg, #e0e7ff 0%, #f5f3ff 48%, #cffafe 100%);
    background-size: 135% 135%, 135% 135%, 135% 135%, 220% 220%;
    background-attachment: fixed;
    animation: iosAurora 15s ease-in-out infinite;
}

section[data-testid="stSidebar"] > div:first-child {
    background: linear-gradient(180deg, rgba(255, 255, 255, 0.68), rgba(255, 255, 255, 0.44)) !important;
    backdrop-filter: blur(28px) saturate(185%) !important;
    -webkit-backdrop-filter: blur(28px) saturate(185%) !important;
    border-right: 1px solid rgba(255, 255, 255, 0.85) !important;
    box-shadow: inset -1px 0 0 rgba(255, 255, 255, 0.6), 8px 0 32px rgba(79, 70, 229, 0.08) !important;
    animation: iosSpringUp 0.55s cubic-bezier(0.32, 0.72, 0, 1) both;
}

[data-testid="stTextInput"] input,
[data-testid="stNumberInput"] input,
[data-testid="stSelectbox"] > div > div,
[data-testid="stMultiSelect"] > div > div {
    background: linear-gradient(155deg, rgba(255, 255, 255, 0.76), rgba(255, 255, 255, 0.46)) !important;
    backdrop-filter: blur(22px) saturate(175%) !important;
    -webkit-backdrop-filter: blur(22px) saturate(175%) !important;
    border: 1px solid rgba(255, 255, 255, 0.9) !important;
    box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.95), 0 4px 16px rgba(15, 23, 42, 0.05) !important;
    border-radius: 14px !important;
    color: #0f172a !important;
    transition: all 0.28s cubic-bezier(0.32, 0.72, 0, 1) !important;
}

[data-testid="stTextInput"] input:focus,
[data-testid="stNumberInput"] input:focus,
[data-testid="stSelectbox"] > div > div:hover {
    transform: translateY(-2px);
    background: linear-gradient(155deg, rgba(255, 255, 255, 0.9), rgba(255, 255, 255, 0.65)) !important;
    border-color: rgba(99, 102, 241, 0.55) !important;
    box-shadow: inset 0 1px 0 rgba(255, 255, 255, 1), 0 10px 24px rgba(79, 70, 229, 0.14) !important;
}

.stButton > button {
    position: relative;
    overflow: hidden;
    background: linear-gradient(155deg, rgba(255, 255, 255, 0.82), rgba(255, 255, 255, 0.52)) !important;
    color: #0f172a !important;
    backdrop-filter: blur(22px) saturate(180%) !important;
    -webkit-backdrop-filter: blur(22px) saturate(180%) !important;
    border: 1px solid rgba(255, 255, 255, 0.92) !important;
    box-shadow: inset 0 1px 0 rgba(255, 255, 255, 1), 0 6px 20px rgba(15, 23, 42, 0.07) !important;
    border-radius: 14px !important;
    font-weight: 700 !important;
    transition: all 0.28s cubic-bezier(0.32, 0.72, 0, 1) !important;
}

.stButton > button::before {
    content: "";
    position: absolute;
    top: 0;
    left: -75%;
    width: 50%;
    height: 100%;
    background: linear-gradient(90deg, transparent, rgba(255, 255, 255, 0.75), transparent);
    transform: skewX(-20deg);
    pointer-events: none;
    opacity: 0;
}

.stButton > button:hover {
    transform: translateY(-2px) scale(1.015) !important;
    background: linear-gradient(155deg, rgba(255, 255, 255, 0.94), rgba(255, 255, 255, 0.72)) !important;
    box-shadow: inset 0 1px 0 rgba(255, 255, 255, 1), 0 12px 28px rgba(79, 70, 229, 0.18) !important;
}

.stButton > button:hover::before {
    animation: iosGlossSweep 0.75s cubic-bezier(0.32, 0.72, 0, 1);
}

.stButton > button:active {
    transform: scale(0.96) !important;
}

.hero{
    position:relative;
    overflow:hidden;
    background:linear-gradient(135deg, rgba(79, 70, 229, 0.86), rgba(124, 58, 237, 0.84), rgba(139, 92, 246, 0.82));
    backdrop-filter:blur(26px) saturate(180%);
    -webkit-backdrop-filter:blur(26px) saturate(180%);
    border:1px solid rgba(255, 255, 255, 0.45);
    color:#fff;
    border-radius:24px;
    padding:28px 32px;
    margin-bottom:20px;
    box-shadow:inset 0 1.5px 0 rgba(255, 255, 255, 0.55), 0 18px 44px rgba(79, 70, 229, 0.24);
    animation:iosSpringUp 0.6s cubic-bezier(0.32, 0.72, 0, 1) both;
    transition:transform 0.35s cubic-bezier(0.32, 0.72, 0, 1), box-shadow 0.35s ease;
}
.hero:hover{
    transform:translateY(-3px);
    box-shadow:inset 0 1.5px 0 rgba(255, 255, 255, 0.68), 0 24px 52px rgba(79, 70, 229, 0.30);
}
.hero h1{margin:0;font-size:2.05rem;color:#fff;letter-spacing:-0.025em}
.hero p{margin:6px 0 0;opacity:.94;font-size:1.02rem}
.pillars{display:flex;gap:8px;margin-top:14px;flex-wrap:wrap}
.pillar{
    background:rgba(255, 255, 255, 0.18);
    backdrop-filter:blur(12px);
    -webkit-backdrop-filter:blur(12px);
    border:1px solid rgba(255, 255, 255, 0.36);
    box-shadow:inset 0 1px 0 rgba(255, 255, 255, 0.4);
    border-radius:999px;
    padding:6px 15px;
    font-weight:600;
    font-size:.88rem;
    transition:all 0.25s cubic-bezier(0.32, 0.72, 0, 1);
}
.pillar:hover{
    transform:translateY(-2px) scale(1.03);
    background:rgba(255, 255, 255, 0.30);
}
.pillar:active{transform:scale(0.97)}

.card{
    background:linear-gradient(155deg, rgba(255, 255, 255, 0.72), rgba(255, 255, 255, 0.42));
    backdrop-filter:blur(26px) saturate(180%);
    -webkit-backdrop-filter:blur(26px) saturate(180%);
    border:1px solid rgba(255, 255, 255, 0.88);
    box-shadow:inset 0 1.5px 0 rgba(255, 255, 255, 0.95), 0 12px 32px rgba(15, 23, 42, 0.08);
    border-radius:20px;
    padding:18px 22px;
    margin-bottom:14px;
    animation:iosSpringUp 0.65s cubic-bezier(0.32, 0.72, 0, 1) both;
    transition:transform 0.32s cubic-bezier(0.32, 0.72, 0, 1), box-shadow 0.32s ease, background 0.32s ease;
}
.card:hover{
    transform:translateY(-3px);
    background:linear-gradient(155deg, rgba(255, 255, 255, 0.84), rgba(255, 255, 255, 0.56));
    box-shadow:inset 0 1.5px 0 rgba(255, 255, 255, 1), 0 18px 40px rgba(79, 70, 229, 0.12);
}
.card h4{margin:0 0 6px 0;font-size:1.04rem}
.muted{color:#475569;font-size:.9rem}
.badge{
    display:inline-block;
    border-radius:999px;
    padding:4px 12px;
    margin:3px 4px 3px 0;
    font-size:.85rem;
    font-weight:600;
    backdrop-filter:blur(12px);
    -webkit-backdrop-filter:blur(12px);
    box-shadow:inset 0 1px 0 rgba(255, 255, 255, 0.7);
    transition:transform 0.22s cubic-bezier(0.32, 0.72, 0, 1);
}
.badge:hover{transform:translateY(-2px) scale(1.03)}
.b-green{background:rgba(220,252,231,0.78);color:#166534;border:1px solid rgba(134,239,172,0.9)}
.b-red{background:rgba(254,226,226,0.78);color:#991b1b;border:1px solid rgba(252,165,165,0.9)}
.b-amber{background:rgba(254,243,199,0.78);color:#92400e;border:1px solid rgba(252,211,77,0.9)}
.b-blue{background:rgba(224,231,255,0.78);color:#3730a3;border:1px solid rgba(165,180,252,0.9)}

.gauge{
    width:154px;height:154px;border-radius:50%;margin:auto;display:grid;place-items:center;
    background:conic-gradient(var(--c) calc(var(--p)*1%),rgba(255,255,255,0.45) 0);
    box-shadow:0 10px 28px rgba(79,70,229,0.14);
    transition:transform 0.35s cubic-bezier(0.32, 0.72, 0, 1);
}
.gauge:hover{transform:scale(1.05)}
.gauge-in{
    width:116px;height:116px;border-radius:50%;
    background:linear-gradient(160deg, rgba(255, 255, 255, 0.86), rgba(255, 255, 255, 0.58));
    backdrop-filter:blur(18px) saturate(180%);
    -webkit-backdrop-filter:blur(18px) saturate(180%);
    border:1px solid rgba(255, 255, 255, 0.95);
    box-shadow:inset 0 1.5px 0 rgba(255, 255, 255, 1);
    display:flex;flex-direction:column;align-items:center;justify-content:center;
}
.gauge-in b{font-size:2rem;line-height:1}.gauge-in span{font-size:.75rem;color:#64748b;font-weight:700;letter-spacing:.05em}

.gap{
    display:flex;gap:12px;align-items:flex-start;padding:10px 10px;
    border-radius:12px;
    border-bottom:1px solid rgba(148,163,184,0.2);
    transition:all 0.25s cubic-bezier(0.32, 0.72, 0, 1);
}
.gap:hover{transform:translateX(4px);background:rgba(255,255,255,0.45)}
.gap:last-child{border-bottom:none}
.num{background:linear-gradient(135deg,#4f46e5,#7c3aed);color:#fff;border-radius:50%;min-width:26px;height:26px;display:grid;place-items:center;font-weight:700;font-size:.82rem;box-shadow:0 4px 12px rgba(79,70,229,0.28)}

table.rm{width:100%;border-collapse:collapse;font-size:.92rem}
table.rm th{background:rgba(255, 255, 255, 0.62);backdrop-filter:blur(14px);text-align:left;padding:10px;border-bottom:2px solid rgba(148,163,184,0.28)}
table.rm td{padding:10px;border-bottom:1px solid rgba(148,163,184,0.18);vertical-align:top}
table.rm tr{transition:background 0.22s ease}
table.rm tbody tr:hover{background:rgba(255, 255, 255, 0.45)}
table.rm ul{margin:0;padding-left:18px}
.lvl{font-size:.75rem;font-weight:800;text-transform:uppercase;letter-spacing:.05em;color:#7c3aed}
</style>
"""
st.markdown(CSS, unsafe_allow_html=True)

EDU_OPTIONS = ["1st Year", "2nd Year", "3rd Year", "4th Year", "Graduated / Working"]
ROLE_OPTIONS = [NOT_SURE] + list(ROLES) + [OTHER]

DEFAULTS = {
    "edu_year": "2nd Year", "branch": "", "level": "Beginner", "skills": "", "interests": "",
    "role_choice": ROLE_OPTIONS[1], "custom_role": "", "hours": 10, "weeks": 12,
}
for k, v in DEFAULTS.items():
    st.session_state.setdefault(k, v)


def load_sample():
    st.session_state.update({
        "edu_year": "2nd Year", "branch": "CSE", "level": "Beginner",
        "skills": "Python, basic math", "interests": "AI, machine learning, building cool apps",
        "role_choice": "AI/ML Engineer", "custom_role": "", "hours": 10, "weeks": 12,
    })


def clear_form():
    st.session_state.update(DEFAULTS)
    st.session_state.pop("analysis", None)


# --------------------------------------------------------------------------
# Sidebar: provider + runtime API key (never stored, never written to disk)
# --------------------------------------------------------------------------
with st.sidebar:
    st.markdown("### ⚙️ AI Engine")
    provider = st.selectbox("Provider", ["Gemini", "OpenAI", "Offline demo mode"])
    ui_key = ""
    model = ""
    if provider in DEFAULT_MODELS:
        ui_key = st.text_input(f"{provider} API key (optional)", type="password",
                               help="Used only for this session. You can also set it in a .env file.")
        model = st.text_input("Model", value=DEFAULT_MODELS[provider])
        if resolve_key(provider, ui_key):
            st.success("API key detected: live AI is on.")
        else:
            st.info("No key found: the offline demo engine will answer.")
    else:
        st.info("Offline mode uses a built-in rule-based engine. No key or internet needed.")
    st.divider()
    st.caption("If the API fails or is rate-limited, Pathfinder automatically falls back to the "
               "offline engine so you always get a result.")

# --------------------------------------------------------------------------
# Hero
# --------------------------------------------------------------------------
st.markdown("""
<div class="hero">
  <h1>🧭 Pathfinder AI</h1>
  <p>Your personalised, time-bound path from where you are to the tech career you want.</p>
  <div class="pillars">
    <span class="pillar">01 · Where do I stand?</span>
    <span class="pillar">02 · What do I need?</span>
    <span class="pillar">03 · What do I do next?</span>
  </div>
</div>
""", unsafe_allow_html=True)

# --------------------------------------------------------------------------
# Onboarding
# --------------------------------------------------------------------------
st.subheader("Tell us about you")
b1, b2, _ = st.columns([1.3, 1, 3])
b1.button("⚡ Load Sample Student Profile", on_click=load_sample, use_container_width=True)
b2.button("Clear", on_click=clear_form, use_container_width=True)

c1, c2, c3 = st.columns(3)
c1.selectbox("Education / Year", EDU_OPTIONS, key="edu_year")
c2.text_input("Branch / Course", key="branch", placeholder="e.g. CSE, BCA, ECE")
c3.radio("Current level", ["Beginner", "Intermediate"], key="level", horizontal=True)

d1, d2 = st.columns(2)
d1.text_area("Current skills (comma-separated)", key="skills", height=90,
             placeholder="e.g. Python, basic math, HTML")
d2.text_area("Interests", key="interests", height=90,
             placeholder="e.g. AI, building web apps, data, games")

e1, e2, e3 = st.columns([1.4, 1, 1])
e1.selectbox("Target role", ROLE_OPTIONS, key="role_choice")
if st.session_state["role_choice"] == OTHER:
    e1.text_input("Your target role", key="custom_role", placeholder="e.g. Cybersecurity Analyst")
e2.slider("Hours available per week", 2, 40, key="hours")
e3.slider("Target timeline (weeks)", 2, 52, key="weeks")

go = st.button("🚀 Analyse my career path", type="primary", use_container_width=True)

if go:
    ss = st.session_state
    target = ss["custom_role"].strip() if ss["role_choice"] == OTHER else ss["role_choice"]
    if not target:
        target = NOT_SURE
    profile = {
        "education": f"{ss['edu_year']}" + (f", {ss['branch'].strip()}" if ss["branch"].strip() else ""),
        "level": ss["level"], "skills": ss["skills"].strip(), "interests": ss["interests"].strip(),
        "target_role": target, "hours_per_week": int(ss["hours"]), "weeks": int(ss["weeks"]),
    }
    with st.spinner("Analysing your profile and building your roadmap..."):
        out = analyze(profile, provider, ui_key, model)
    ss["analysis"] = {"profile": profile, **out}

# --------------------------------------------------------------------------
# Results
# --------------------------------------------------------------------------
A = st.session_state.get("analysis")
if not A:
    st.info("Fill in your details (or click **Load Sample Student Profile**) and press **Analyse**.")
    st.stop()

R, P = A["result"], A["profile"]
S = R["where_do_i_stand"]
N = R["what_do_i_need"]
X = R["what_next"]

if A["live"]:
    st.success(f"Live AI analysis by {A['source']}")
else:
    st.warning(f"{A['source']}" + (f": {A['warning']}" if A.get("warning") else ""))

# --- Career discovery (only in "Not sure" mode) ---
if R.get("discovery"):
    st.markdown("## 🔎 Career Discovery: your top matches")
    cols = st.columns(len(R["discovery"]))
    for i, (col, d) in enumerate(zip(cols, R["discovery"])):
        col.markdown(
            f"<div class='card'><span class='lvl'>{'Best match' if i == 0 else 'Runner-up'}</span>"
            f"<h4>{E(d['role'])} · {d['match_percent']}% match</h4>"
            f"<div class='muted'>{E(d['reasoning'])}</div></div>", unsafe_allow_html=True)
    st.caption(f"The deep-dive below focuses on **{R['target_role']}**.")

st.markdown(f"## Your plan for **{E(R['target_role'])}**")
tab1, tab2, tab3 = st.tabs(["01 · Where do I stand?", "02 · What do I need?", "03 · What do I do next?"])

# --- Tab 1 ---
with tab1:
    score = S["readiness_score"]
    colour = "#16a34a" if score >= 70 else "#f59e0b" if score >= 40 else "#ef4444"
    g, t = st.columns([1, 2.2])
    g.markdown(f"<div class='card'><div class='gauge' style='--p:{score};--c:{colour}'>"
               f"<div class='gauge-in'><b>{score}%</b><span>READY</span></div></div></div>",
               unsafe_allow_html=True)
    badges = "".join(f"<span class='badge b-green'>{E(s)}</span>" for s in S["strengths"])
    t.markdown(
        f"<div class='card'><h4>Honest assessment</h4>"
        f"<p><b>{E(S['summary'])}</b></p><p>{E(S['honest_assessment'])}</p>"
        f"<div class='muted' style='margin-bottom:4px'>Your strengths</div>{badges}</div>",
        unsafe_allow_html=True)
    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Skills you have", len(N["skills_you_have"]))
    m2.metric("Skill gaps", len(N["skill_gaps"]))
    m3.metric("Total study hours", P["hours_per_week"] * P["weeks"])
    m4.metric("Hours/week × weeks", f"{P['hours_per_week']} × {P['weeks']}")

# --- Tab 2 ---
with tab2:
    l, r = st.columns([1, 1.5])
    have = "".join(f"<span class='badge b-green' title='{E(h['note'])}'>✓ {E(h['skill'])}</span>"
                   for h in N["skills_you_have"]) or "<span class='muted'>Nothing listed yet. That's okay!</span>"
    l.markdown(f"<div class='card'><h4>✅ Skills you have</h4>{have}</div>", unsafe_allow_html=True)
    rows = ""
    for i, gp in enumerate(N["skill_gaps"], 1):
        cls = {"Critical": "b-red", "High": "b-amber", "Medium": "b-blue"}[gp["priority"]]
        rows += (f"<div class='gap'><div class='num'>{i}</div><div>"
                 f"<b>{E(gp['skill'])}</b> <span class='badge {cls}'>{gp['priority']}</span>"
                 f"<span class='muted'> · ~{gp['hours_needed']}h</span>"
                 f"<div class='muted'>{E(gp['why'])}</div></div></div>")
    r.markdown(f"<div class='card'><h4>🎯 Skill gaps to bridge (priority order)</h4>{rows}</div>",
               unsafe_allow_html=True)

# --- Tab 3 ---
with tab3:
    st.markdown(f"#### 🗓️ Roadmap: {P['weeks']} weeks at {P['hours_per_week']} hrs/week")
    body = ""
    for ph in X["roadmap"]:
        tasks = "".join(f"<li>{E(x)}</li>" for x in ph["tasks"])
        body += (f"<tr><td><b>{E(ph['weeks'])}</b><br><span class='muted'>{E(ph['phase'])}</span></td>"
                 f"<td>{E(ph['focus'])}</td><td><ul>{tasks}</ul></td>"
                 f"<td>{E(ph['deliverable'])}</td><td>{ph['hours_total']}h</td></tr>")
    st.markdown(
        "<div class='card' style='padding:0;overflow-x:auto'><table class='rm'><tr><th>When</th><th>Focus</th>"
        f"<th>Key tasks</th><th>Deliverable</th><th>Hours</th></tr>{body}</table></div>",
        unsafe_allow_html=True)

    st.markdown("#### 🛠️ 3 tailored projects")
    pc = st.columns(len(X["projects"]))
    for col, p in zip(pc, X["projects"]):
        stack = "".join(f"<span class='badge b-blue'>{E(s)}</span>" for s in p["tech_stack"])
        col.markdown(
            f"<div class='card'><span class='lvl'>{E(p['level'])}</span><h4>{E(p['title'])}</h4>"
            f"<div class='muted'>{E(p['problem'])}</div><div style='margin:8px 0'>{stack}</div>"
            f"<div><b>Resume impact:</b> <span class='muted'>{E(p['resume_impact'])}</span></div>"
            f"<div style='margin-top:6px'><span class='badge b-green'>+{p['readiness_boost']}% readiness</span></div>"
            f"</div>", unsafe_allow_html=True)

    st.markdown("#### ✅ Progress tracker & Readiness Simulator")
    if hasattr(st, "iframe"):  # newer Streamlit (components.html is being retired)
        st.iframe(tracker_html(R, P), height=tracker_height(R))
    else:
        components.html(tracker_html(R, P), height=tracker_height(R), scrolling=True)

    if X["interview_checklist"]:
        st.markdown("#### 🎤 Interview & portfolio readiness checklist")
        items = "".join(f"<li>{E(c)}</li>" for c in X["interview_checklist"])
        st.markdown(f"<div class='card'><ul style='margin:0'>{items}</ul></div>", unsafe_allow_html=True)

    st.download_button("⬇️ Download my plan (JSON)", data=json.dumps({"profile": P, "plan": R}, indent=2),
                       file_name="pathfinder_plan.json", mime="application/json")
