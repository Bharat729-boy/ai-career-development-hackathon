"""LLM client (Gemini / OpenAI) with strict-JSON output, validation and fallback.

No secrets live in code: keys come from the UI field or environment variables.
"""
import json
import os
import re

import requests

from core import demo
from core.knowledge import NOT_SURE

DEFAULT_MODELS = {"Gemini": "gemini-2.5-flash", "OpenAI": "gpt-4o-mini"}
TIMEOUT = 60


class LLMError(Exception):
    """Raised for any recoverable provider problem (auth, quota, bad JSON)."""


SCHEMA_EXAMPLE = """{
  "discovery": [ {"role": "string", "match_percent": 0, "reasoning": "string"} ] or null,
  "target_role": "string",
  "where_do_i_stand": {
    "readiness_score": 0,
    "summary": "one sentence",
    "strengths": ["string"],
    "honest_assessment": "2-3 sentences, honest and specific to this student"
  },
  "what_do_i_need": {
    "skills_you_have": [ {"skill": "string", "note": "string"} ],
    "skill_gaps": [ {"skill": "string", "priority": "Critical|High|Medium", "why": "string", "hours_needed": 0} ]
  },
  "what_next": {
    "roadmap": [ {"phase": "Phase 1", "weeks": "Weeks 1-3", "focus": "string", "tasks": ["string"],
                  "deliverable": "string", "hours_total": 0, "readiness_gain": 0} ],
    "projects": [ {"level": "Beginner|Intermediate|Capstone", "title": "string", "problem": "string",
                   "tech_stack": ["string"], "resume_impact": "string", "readiness_boost": 0} ],
    "interview_checklist": ["string"]
  }
}"""

SYSTEM_PROMPT = (
    "You are a rigorous tech career coach for students. You reply with ONE valid JSON object only: "
    "no markdown, no commentary. Be specific, honest and personalised; never give generic advice."
)


def build_prompt(profile):
    hours = int(profile["hours_per_week"])
    weeks = int(profile["weeks"])
    target = profile["target_role"]
    discover = target == NOT_SURE
    role_rule = (
        "The student is NOT SURE of their target role. Put the 2 best-matching career paths in "
        '"discovery" (with match_percent and reasoning tied to their skills/interests), then analyse '
        'the top path as the primary target and set "target_role" to it.'
        if discover else
        f'The target role is "{target}". Set "discovery" to null and "target_role" to "{target}".'
    )
    return f"""Analyse this student and answer the three questions: where do I stand, what do I need, what do I do next.

STUDENT PROFILE
- Education / year: {profile['education']}
- Current level: {profile['level']}
- Current skills: {profile['skills'] or 'none listed'}
- Interests: {profile['interests'] or 'none listed'}
- Target role: {target}
- Available time: {hours} hours/week for {weeks} weeks (= {hours * weeks} total hours)

RULES
1. {role_rule}
2. readiness_score is an honest 0-100 integer based ONLY on the listed skills vs the role's real requirements.
3. skills_you_have: only skills the student actually listed (mark shallow ones "Foundation only").
4. skill_gaps: 5-8 items sorted by priority (Critical first). hours_needed must be realistic for a {profile['level']} student.
5. roadmap: phases must cover EXACTLY weeks 1-{weeks} with no gaps (e.g. "Weeks 1-3"). Use 3-4 phases (fewer if weeks < 9).
   Each phase hours_total = hours/week x weeks in that phase ({hours} x phase weeks). Total learning load must fit {hours * weeks} hours.
   3-5 concrete tasks per phase and ONE verifiable deliverable. The last phase must focus on projects, portfolio and interview prep.
6. readiness_gain per phase and readiness_boost per project are percentage points; the sum of all of them must roughly equal (100 - readiness_score) x 0.9.
7. projects: exactly 3, ordered Beginner -> Intermediate -> Capstone, using tools the student can learn in the time available.
8. interview_checklist: 5-6 role-specific items.
9. Mention the student's own skills/interests/time constraints where relevant. Avoid boilerplate.

Return JSON matching exactly this shape:
{SCHEMA_EXAMPLE}"""


# --------------------------------------------------------------------------
# Provider calls
# --------------------------------------------------------------------------
def _post(url, headers, payload, provider):
    try:
        r = requests.post(url, headers=headers, json=payload, timeout=TIMEOUT)
    except requests.RequestException as e:
        raise LLMError(f"Could not reach {provider} ({type(e).__name__}).")
    if r.status_code == 429:
        raise LLMError(f"{provider} rate limit or quota reached.")
    if r.status_code in (400, 401, 403):
        raise LLMError(f"{provider} rejected the request (HTTP {r.status_code}). Check the API key and model name.")
    if r.status_code >= 400:
        raise LLMError(f"{provider} returned HTTP {r.status_code}.")
    try:
        return r.json()
    except ValueError:
        raise LLMError(f"{provider} returned a non-JSON response.")


def call_gemini(key, model, prompt):
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
    payload = {
        "systemInstruction": {"parts": [{"text": SYSTEM_PROMPT}]},
        "contents": [{"role": "user", "parts": [{"text": prompt}]}],
        "generationConfig": {"responseMimeType": "application/json", "temperature": 0.4},
    }
    data = _post(url, {"x-goog-api-key": key, "Content-Type": "application/json"}, payload, "Gemini")
    try:
        return data["candidates"][0]["content"]["parts"][0]["text"]
    except (KeyError, IndexError, TypeError):
        raise LLMError("Gemini returned an empty or blocked response.")


def call_openai(key, model, prompt):
    payload = {
        "model": model,
        "temperature": 0.4,
        "response_format": {"type": "json_object"},
        "messages": [{"role": "system", "content": SYSTEM_PROMPT},
                     {"role": "user", "content": prompt}],
    }
    data = _post("https://api.openai.com/v1/chat/completions",
                 {"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
                 payload, "OpenAI")
    try:
        return data["choices"][0]["message"]["content"]
    except (KeyError, IndexError, TypeError):
        raise LLMError("OpenAI returned an empty response.")


# --------------------------------------------------------------------------
# JSON parsing + validation
# --------------------------------------------------------------------------
def parse_json(text):
    text = (text or "").strip()
    text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text, flags=re.I)
    try:
        return json.loads(text)
    except ValueError:
        a, b = text.find("{"), text.rfind("}")
        if a != -1 and b > a:
            try:
                return json.loads(text[a:b + 1])
            except ValueError:
                pass
    raise LLMError("The model did not return valid JSON.")


def _s(v, default=""):
    return str(v).strip() if v is not None and str(v).strip() else default


def _num(v, lo=0, hi=1000, default=0):
    try:
        return max(lo, min(hi, float(v)))
    except (TypeError, ValueError):
        return default


def _strs(v):
    if isinstance(v, str):
        v = [v]
    return [_s(x) for x in v if _s(x)] if isinstance(v, list) else []


def _dicts(v):
    return [x for x in v if isinstance(x, dict)] if isinstance(v, list) else []


def normalize(d, profile):
    """Coerce model output into the exact schema the UI renders. Raises LLMError if unusable."""
    if not isinstance(d, dict):
        raise LLMError("Model output was not a JSON object.")
    w = d.get("where_do_i_stand")
    n = d.get("what_do_i_need")
    x = d.get("what_next")
    if not all(isinstance(s, dict) for s in (w, n, x)):
        raise LLMError("Model output is missing one of the three required sections.")

    have = []
    for it in (n.get("skills_you_have") or []):
        if isinstance(it, dict) and _s(it.get("skill")):
            have.append({"skill": _s(it["skill"]), "note": _s(it.get("note"), "In your toolkit")})
        elif isinstance(it, str) and it.strip():
            have.append({"skill": it.strip(), "note": "In your toolkit"})

    gaps = []
    for it in _dicts(n.get("skill_gaps")):
        if not _s(it.get("skill")):
            continue
        prio = _s(it.get("priority"), "Medium").title()
        gaps.append({"skill": _s(it["skill"]),
                     "priority": prio if prio in ("Critical", "High", "Medium") else "Medium",
                     "why": _s(it.get("why"), "Needed for the target role."),
                     "hours_needed": int(_num(it.get("hours_needed"), 1, 500, 10))})
    order = {"Critical": 0, "High": 1, "Medium": 2}
    gaps.sort(key=lambda g: order[g["priority"]])

    roadmap = []
    for i, it in enumerate(_dicts(x.get("roadmap"))):
        tasks = _strs(it.get("tasks"))
        if not tasks:
            continue
        roadmap.append({"phase": _s(it.get("phase"), f"Phase {i + 1}"),
                        "weeks": _s(it.get("weeks"), "—"),
                        "focus": _s(it.get("focus"), "Focus"),
                        "tasks": tasks,
                        "deliverable": _s(it.get("deliverable"), "Working deliverable"),
                        "hours_total": int(_num(it.get("hours_total"), 0, 5000, 0)),
                        "readiness_gain": round(_num(it.get("readiness_gain"), 0, 100, 0), 1)})

    projects = []
    for it in _dicts(x.get("projects"))[:3]:
        if not _s(it.get("title")):
            continue
        projects.append({"level": _s(it.get("level"), "Project"),
                         "title": _s(it["title"]),
                         "problem": _s(it.get("problem")),
                         "tech_stack": _strs(it.get("tech_stack")),
                         "resume_impact": _s(it.get("resume_impact")),
                         "readiness_boost": round(_num(it.get("readiness_boost"), 0, 100, 0), 1)})

    if not roadmap or not projects or not (have or gaps):
        raise LLMError("Model output was incomplete (roadmap, projects or skills missing).")

    discovery = None
    if profile["target_role"] == NOT_SURE:
        disc = []
        for it in _dicts(d.get("discovery"))[:2]:
            if _s(it.get("role")):
                disc.append({"role": _s(it["role"]),
                             "match_percent": int(_num(it.get("match_percent"), 0, 100, 70)),
                             "reasoning": _s(it.get("reasoning"))})
        discovery = disc or None

    target = _s(d.get("target_role"), profile["target_role"])
    return {
        "discovery": discovery,
        "target_role": target,
        "where_do_i_stand": {
            "readiness_score": int(_num(w.get("readiness_score"), 0, 100, 30)),
            "summary": _s(w.get("summary")),
            "strengths": _strs(w.get("strengths")),
            "honest_assessment": _s(w.get("honest_assessment")),
        },
        "what_do_i_need": {"skills_you_have": have, "skill_gaps": gaps},
        "what_next": {"roadmap": roadmap, "projects": projects,
                      "interview_checklist": _strs(x.get("interview_checklist"))},
    }


# --------------------------------------------------------------------------
# Public entry point
# --------------------------------------------------------------------------
def resolve_key(provider, ui_key):
    """UI key wins; otherwise the environment (.env is loaded by the app)."""
    if ui_key and ui_key.strip():
        return ui_key.strip()
    env = {"Gemini": "GEMINI_API_KEY", "OpenAI": "OPENAI_API_KEY"}.get(provider)
    return (os.getenv(env) or "").strip() if env else ""


def analyze(profile, provider="Gemini", ui_key="", model=""):
    """Return {'result': dict, 'source': str, 'live': bool, 'warning': str|None}.

    Never raises: any provider problem silently degrades to the offline engine
    with a clear warning, so the demo cannot crash.
    """
    def fallback(msg):
        return {"result": demo.generate(profile), "source": "Offline demo engine",
                "live": False, "warning": msg}

    if provider not in DEFAULT_MODELS:
        return fallback(None)
    key = resolve_key(provider, ui_key)
    if not key:
        return fallback(f"No {provider} API key found, so the offline demo engine answered. "
                        "Add a key in the sidebar or .env for live AI.")
    model = (model or "").strip() or os.getenv(f"{provider.upper()}_MODEL") or DEFAULT_MODELS[provider]
    call = call_gemini if provider == "Gemini" else call_openai
    prompt = build_prompt(profile)

    last_err = None
    for attempt in range(2):
        try:
            result = normalize(parse_json(call(key, model, prompt)), profile)
            return {"result": result, "source": f"{provider} · {model}", "live": True, "warning": None}
        except LLMError as e:
            last_err = str(e)
            if "rate limit" in last_err or "rejected" in last_err or "reach" in last_err:
                break  # retrying will not help
        except Exception as e:  # defensive: never crash the UI
            last_err = f"Unexpected error ({type(e).__name__})."
            break
    return fallback(f"{last_err} Showing the offline demo engine's analysis instead.")
