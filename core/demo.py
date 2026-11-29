"""Offline, rule-based analysis engine.

Produces the SAME JSON schema as the LLM so the UI never has to care which
engine answered. It is personalised by the student's skills, level, interests,
hours/week and total weeks, so demo mode is still a real, useful analysis.
"""
import math
import re

from core.knowledge import (
    NOT_SURE, ROLES, PRIORITY_WEIGHT, PRIORITY_ORDER,
)


def parse_list(text):
    """Split 'Python, basic math; SQL + Git' into clean lowercase tokens."""
    if isinstance(text, (list, tuple)):
        parts = [str(t) for t in text]
    else:
        parts = re.split(r"[,;\n+/]| and ", str(text or ""))
    seen, out = set(), []
    for p in parts:
        p = p.strip().lower()
        if len(p) >= 2 and p not in seen:
            seen.add(p)
            out.append(p)
    return out


def skill_status(user_skills, aliases):
    """Return 'have', 'partial' or None for one required skill."""
    best = None
    for u in user_skills:
        is_partial = any(w in u for w in ("basic", "beginner", "intro", "learning", "some "))
        for a in aliases:
            if u == a or (len(a) >= 4 and a in u) or (len(u) >= 4 and u in a):
                if not is_partial:
                    return "have"
                best = "partial"
    return best


def resolve_role(text):
    """Map free text to the closest role in the knowledge base."""
    t = (text or "").lower()
    if t in {r.lower() for r in ROLES}:
        return next(r for r in ROLES if r.lower() == t)
    best, best_hits = None, 0
    for name, data in ROLES.items():
        hits = sum(1 for k in data["keys"] if k in t)
        if hits > best_hits:
            best, best_hits = name, hits
    return best or "Backend Engineer"


def _coverage(role_data, user_skills):
    total = credit = 0
    for _, prio, _, aliases in role_data["skills"]:
        w = PRIORITY_WEIGHT[prio]
        total += w
        st = skill_status(user_skills, aliases)
        credit += w if st == "have" else (w * 0.5 if st == "partial" else 0)
    return credit / total if total else 0


def rank_roles(user_skills, interests):
    """Rank roles for 'Not sure' mode. Returns [(role, pct, reasoning)]."""
    ranked = []
    for name, data in ROLES.items():
        hit_terms = sorted({i for i in interests for k in data["interests"]
                            if k == i or (len(k) >= 4 and k in i) or (len(i) >= 4 and i in k)})
        interest_frac = min(1.0, len(hit_terms) / 2)
        cov = _coverage(data, user_skills)
        pct = int(round(100 * (0.55 * interest_frac + 0.45 * min(1.0, cov * 2.5))))
        pct = max(35, min(96, pct))
        have_n = sum(1 for _, _, _, al in data["skills"] if skill_status(user_skills, al))
        why_i = f"your interest in {', '.join(hit_terms[:3])}" if hit_terms else "your general profile"
        reasoning = (f"Matches {why_i} and you already touch {have_n} of "
                     f"{len(data['skills'])} core skills for this path.")
        ranked.append((pct + cov, name, pct, reasoning))
    ranked.sort(reverse=True)
    return [(n, p, r) for _, n, p, r in ranked]


def _span(a, b):
    return f"Week {a}" if a == b else f"Weeks {a}–{b}"


def _short(name):
    return name.split("(")[0].strip()


def generate(profile):
    skills = parse_list(profile.get("skills"))
    interests = parse_list(profile.get("interests"))
    hours = max(1, int(profile.get("hours_per_week") or 10))
    weeks = max(2, int(profile.get("weeks") or 12))
    level = profile.get("level") or "Beginner"
    target = (profile.get("target_role") or "").strip()

    discovery = None
    if not target or target == NOT_SURE:
        ranked = rank_roles(skills, interests)
        discovery = [{"role": n, "match_percent": p, "reasoning": r} for n, p, r in ranked[:2]]
        role_key = ranked[0][0]
        display = role_key
    else:
        role_key = resolve_role(target)
        display = target
    role = ROLES[role_key]

    # ---- Skill diagnosis -------------------------------------------------
    mult = 0.8 if level == "Intermediate" else 1.0
    have, gaps = [], []
    total_w = credit = 0
    why = {
        "Critical": f"Core requirement for {display} roles; nearly every job description lists it.",
        "High": "Frequently tested in interviews and used in real projects.",
        "Medium": "A differentiator that makes your portfolio stand out.",
    }
    for name, prio, h, aliases in role["skills"]:
        w = PRIORITY_WEIGHT[prio]
        total_w += w
        st = skill_status(skills, aliases)
        if st == "have":
            credit += w
            have.append({"skill": name, "note": "Already in your toolkit"})
        elif st == "partial":
            credit += w * 0.5
            have.append({"skill": name, "note": "Foundation only: deepen it"})
            gaps.append({"skill": name, "priority": prio,
                         "why": "You know the basics, but interview-level depth is missing.",
                         "hours_needed": max(2, round(h * 0.5 * mult))})
        else:
            gaps.append({"skill": name, "priority": prio, "why": why[prio],
                         "hours_needed": max(2, round(h * mult))})
    score = max(5, min(95, round(100 * credit / total_w)))
    gaps.sort(key=lambda g: (PRIORITY_ORDER[g["priority"]], -g["hours_needed"]))

    # ---- Time calibration -------------------------------------------------
    total_hours = hours * weeks
    needed = sum(g["hours_needed"] for g in gaps)
    n = min(4, max(1, weeks // 3))
    skill_budget = total_hours * (0.75 if n == 1 else 0.6)
    factor = min(1.0, skill_budget / needed) if needed else 1.0
    compressed = factor < 1.0
    if compressed:
        for g in gaps:
            g["hours_needed"] = max(2, round(g["hours_needed"] * factor))

    if not needed:
        feasibility = "You already cover the core skills, so the plan focuses on projects and interview prep."
    elif compressed:
        feasibility = (f"Time is tight: the full gap list needs more than the {total_hours} hours you have, "
                       f"so the roadmap tackles Critical skills first and keeps depth lighter on the rest.")
    else:
        feasibility = (f"Your {total_hours} total hours ({hours} hrs/week × {weeks} weeks) comfortably cover "
                       f"the ~{needed} hours of learning plus project time.")

    # ---- Roadmap ----------------------------------------------------------
    projects = [dict(p) for p in role["projects"]]
    remaining = 100 - score
    boosts = [0.05, 0.07, 0.08]
    for p, b in zip(projects, boosts):
        p["readiness_boost"] = round(remaining * b, 1)

    if n > 1:
        sp = min(n - 1, max(1, len(gaps)))
        n = sp + 1
    else:
        sp = 1
    base_w, extra = divmod(weeks, n)
    spans, start = [], 1
    for i in range(n):
        w = base_w + (1 if i < extra else 0)
        spans.append((start, start + w - 1))
        start += w

    skills_gain_total = remaining * (0.75 if n == 1 else 0.55)
    chunk_size = max(1, math.ceil(len(gaps) / sp)) if gaps else 1
    chunks = [gaps[i:i + chunk_size] for i in range(0, len(gaps), chunk_size)] or [[]]
    while len(chunks) > sp and len(chunks) > 1:
        chunks[-2].extend(chunks.pop())
    all_w = sum(PRIORITY_WEIGHT[g["priority"]] for g in gaps) or 1

    roadmap = []
    for i, chunk in enumerate(chunks):
        a, b = spans[i]
        cw = sum(PRIORITY_WEIGHT[g["priority"]] for g in chunk)
        gain = skills_gain_total * cw / all_w if gaps else skills_gain_total
        tasks = [f"Master {_short(g['skill'])} (~{g['hours_needed']}h): follow one structured course, "
                 f"then apply it in a small exercise" for g in chunk]
        tasks.append("Push notes and exercises to a public GitHub repo")
        names = [_short(g["skill"]) for g in chunk]
        focus = ", ".join(names) if names else "Deepen existing strengths"
        deliverable = (f"GitHub mini-repo demonstrating {' + '.join(names[:2])}" if names
                       else "Polished repo showing your strongest skill")
        if n == 1:
            tasks.append(f"Build a mini-version of Project 1: {projects[0]['title']}")
            deliverable += f" and a working {projects[0]['title']} prototype"
        roadmap.append({"phase": f"Phase {i + 1}", "weeks": _span(a, b), "focus": focus,
                        "tasks": tasks, "deliverable": deliverable,
                        "hours_total": hours * (b - a + 1), "readiness_gain": round(gain, 1)})

    if n > 1:
        a, b = spans[-1]
        roadmap.append({
            "phase": f"Phase {n}", "weeks": _span(a, b),
            "focus": "Projects, portfolio and interview readiness",
            "tasks": [
                f"Ship Project 1 and Project 2, then the capstone: {projects[2]['title']}",
                "Write a README with screenshots and a 60-second demo video per project",
                "Write 3 quantified resume bullets per project",
                f"Run a mock interview using the {role_key} checklist",
                "Publish your portfolio and update LinkedIn/GitHub profile",
            ],
            "deliverable": f"Deployed capstone ({projects[2]['title']}) + resume-ready portfolio",
            "hours_total": hours * (b - a + 1),
            "readiness_gain": round(remaining * 0.15, 1),
        })

    # ---- Narrative --------------------------------------------------------
    strengths = [h["skill"] for h in have if "Foundation" not in h["note"]]
    interest_txt = f" Your interests ({', '.join(interests[:3])}) fit this path." if interests else ""
    crit = [g for g in gaps if g["priority"] == "Critical"]
    assessment = (
        f"You cover {len(have)} of {len(role['skills'])} core skills for {display} "
        f"({level.lower()} level).{interest_txt} "
        f"{len(crit)} critical gap{'s' if len(crit) != 1 else ''} stand between you and "
        f"internship-ready. {feasibility}"
    )
    summary = (f"You are about {score}% ready for {display}. "
               f"Closing the gaps in {weeks} weeks at {hours} hrs/week is "
               f"{'tight but possible' if compressed else 'realistic'}.")

    return {
        "discovery": discovery,
        "target_role": display,
        "where_do_i_stand": {
            "readiness_score": score, "summary": summary,
            "strengths": strengths or ["Motivation and a clear time budget"],
            "honest_assessment": assessment,
        },
        "what_do_i_need": {"skills_you_have": have, "skill_gaps": gaps},
        "what_next": {"roadmap": roadmap, "projects": projects,
                      "interview_checklist": list(role["checklist"])},
    }
