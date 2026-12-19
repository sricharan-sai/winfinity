"""
Automated Competency Mapping Engine for CAPACITY CONNECT.

Performs deterministic, explainable matching between trainee learning requirements
and real Trainer profile records stored in the database (skills, specialization,
qualifications, years of experience, certifications, and verified ratings).
No random or fabricated scores are ever generated.
"""

from __future__ import annotations

import math
import re
from typing import Any

from models import Course, Trainer, User

TOKEN_RE = re.compile(r"[a-z0-9\+#]+")

STOP_WORDS = {
    "a", "an", "the", "and", "or", "in", "on", "of", "for", "to", "with", "using",
    "want", "learn", "need", "looking", "course", "training", "skill", "skills",
    "subject", "basic", "basics", "advanced", "intermediate", "fundamentals",
    "introduction", "intro", "guide", "mastering", "complete", "pro", "level",
}

# Domain synonym & adjacency expansion for realistic competency matching
SKILL_SYNONYMS: dict[str, set[str]] = {
    "python": {"py", "python3", "django", "flask", "fastapi", "pandas", "numpy"},
    "ml": {"machine learning", "ai", "artificial intelligence", "deep learning", "scikit", "tensorflow", "pytorch"},
    "machine learning": {"ml", "ai", "artificial intelligence", "data science", "deep learning", "nlp"},
    "ai": {"artificial intelligence", "machine learning", "ml", "deep learning", "llm", "genai"},
    "data science": {"analytics", "pandas", "numpy", "statistics", "visualization", "machine learning", "sql"},
    "data analysis": {"analytics", "data science", "excel", "power bi", "tableau", "sql", "pandas"},
    "javascript": {"js", "typescript", "node", "nodejs", "react", "vue", "angular", "frontend"},
    "web": {"html", "css", "javascript", "react", "flask", "django", "frontend", "backend", "fullstack"},
    "java": {"spring", "spring boot", "jvm", "hibernate", "microservices"},
    "cloud": {"aws", "azure", "gcp", "docker", "kubernetes", "devops", "terraform"},
    "devops": {"docker", "kubernetes", "ci/cd", "cicd", "jenkins", "terraform", "linux", "cloud"},
    "cybersecurity": {"security", "infosec", "pentesting", "owasp", "siem", "soc", "ethical hacking", "network security"},
    "sql": {"mysql", "postgresql", "postgres", "database", "dbms", "rdbms", "queries"},
    "ui": {"ux", "ui/ux", "figma", "design", "prototyping", "wireframing", "accessibility"},
    "ux": {"ui", "ui/ux", "figma", "user research", "design thinking", "usability"},
    "leadership": {"management", "agile", "scrum", "product management", "communication", "coaching"},
    "agile": {"scrum", "kanban", "project management", "leadership", "jira"},
    "react": {"javascript", "typescript", "frontend", "nextjs", "redux", "web"},
}

QUALIFICATION_WEIGHTS = [
    (("ph.d", "phd", "doctorate"), 1.0),
    (("m.tech", "mtech", "m.sc", "msc", "mba", "master", "m.s", "me "), 0.85),
    (("b.tech", "btech", "b.e", "b.sc", "bsc", "bachelor", "bca", "bba", "b.s"), 0.68),
    (("diploma", "pg diploma", "certified", "associate"), 0.55),
]


def _normalize(text: str | None) -> str:
    return re.sub(r"\s+", " ", (text or "").lower()).strip()


def _tokenize(text: str | None) -> list[str]:
    norm = _normalize(text)
    tokens = TOKEN_RE.findall(norm)
    return [t for t in tokens if len(t) > 1 and t not in STOP_WORDS]


def _extract_phrases(raw: str | None) -> list[str]:
    if not raw:
        return []
    parts = re.split(r"[,;/|\n]+", raw)
    return [_normalize(p) for p in parts if _normalize(p)]


def _expand_query_terms(query_phrases: list[str], query_tokens: set[str]) -> set[str]:
    expanded = set(query_tokens)
    for phrase in query_phrases:
        expanded.add(phrase)
        if phrase in SKILL_SYNONYMS:
            expanded.update(SKILL_SYNONYMS[phrase])
    for tok in list(query_tokens):
        if tok in SKILL_SYNONYMS:
            expanded.update(SKILL_SYNONYMS[tok])
    return expanded


def _qualification_score(qual_text: str | None) -> float:
    norm = _normalize(qual_text)
    if not norm:
        return 0.40
    for keywords, score in QUALIFICATION_WEIGHTS:
        if any(kw in norm for kw in keywords):
            return score
    return 0.50


def _experience_score(years: int, max_years_pool: int) -> float:
    years = max(0, int(years or 0))
    # Smooth diminishing curve up to 12+ years, blended with pool-relative position
    absolute = min(1.0, math.log1p(years) / math.log1p(12))
    relative = min(1.0, years / max(1, max_years_pool)) if max_years_pool > 0 else 0.0
    return round(0.70 * absolute + 0.30 * relative, 4)


def _match_skills(
    query_phrases: list[str],
    query_tokens: set[str],
    expanded_terms: set[str],
    trainer_skills: list[str],
    trainer_blob: str,
) -> tuple[float, list[str], list[str]]:
    """Return (skill_score 0..1, matched_skills, adjacent_matches)."""
    if not query_phrases and not query_tokens:
        return 0.0, [], []

    matched_exact: list[str] = []
    matched_adjacent: list[str] = []

    trainer_skill_norm = [(s, _normalize(s)) for s in trainer_skills]

    # Check direct coverage of each trainee-requested phrase
    phrase_hits = 0.0
    for qp in query_phrases:
        qp_tokens = set(_tokenize(qp))
        direct_hit = False
        adjacent_hit = False

        for orig, low in trainer_skill_norm:
            if qp == low or qp in low or low in qp:
                direct_hit = True
                if orig not in matched_exact:
                    matched_exact.append(orig)
            elif qp_tokens and qp_tokens.issubset(set(_tokenize(low))):
                direct_hit = True
                if orig not in matched_exact:
                    matched_exact.append(orig)

        if not direct_hit and qp in trainer_blob:
            direct_hit = True

        if not direct_hit:
            syns = SKILL_SYNONYMS.get(qp, set())
            for tok in qp_tokens:
                syns = syns.union(SKILL_SYNONYMS.get(tok, set()))
            for orig, low in trainer_skill_norm:
                low_tokens = set(_tokenize(low))
                if any(s in low or s in low_tokens for s in syns):
                    adjacent_hit = True
                    if orig not in matched_exact and orig not in matched_adjacent:
                        matched_adjacent.append(orig)

        if direct_hit:
            phrase_hits += 1.0
        elif adjacent_hit:
            phrase_hits += 0.45

    phrase_ratio = phrase_hits / max(1, len(query_phrases))

    # Token overlap between query tokens and trainer skill/profile tokens
    trainer_skill_tokens = set(_tokenize(" ".join(trainer_skills)))
    trainer_blob_tokens = set(_tokenize(trainer_blob))

    direct_tok_hits = len(query_tokens & trainer_skill_tokens) / max(1, len(query_tokens))
    blob_tok_hits = len(query_tokens & trainer_blob_tokens) / max(1, len(query_tokens))
    syn_tok_hits = len((expanded_terms - query_tokens) & trainer_skill_tokens) / max(
        1, max(1, len(expanded_terms - query_tokens))
    )

    combined = min(
        1.0,
        0.55 * phrase_ratio
        + 0.25 * direct_tok_hits
        + 0.12 * blob_tok_hits
        + 0.08 * min(1.0, syn_tok_hits * 2.5),
    )

    # Also capture any trainer skills that match individual query tokens
    for orig, low in trainer_skill_norm:
        if any(tok in low for tok in query_tokens) and orig not in matched_exact:
            matched_exact.append(orig)

    return round(combined, 4), matched_exact, matched_adjacent


def recommend_trainers(
    query: str,
    min_experience: int = 0,
    department: str | None = None,
    limit: int = 20,
) -> dict[str, Any]:
    """
    Evaluate all approved, active trainers against the trainee's skill query.

    Scoring Breakdown (total = 100 points):
      - Skill Match:            55%
      - Specialization Match:   15%
      - Experience Depth:       15%
      - Qualifications & Certs: 10%
      - Learner Rating:          5%

    Trainers with zero skill & zero specialization relevance are clearly labeled
    and ranked below relevant candidates so trainees see genuine competency ranking.
    """
    cleaned_query = (query or "").strip()
    query_phrases = _extract_phrases(cleaned_query)
    query_tokens = set(_tokenize(cleaned_query))
    if not query_phrases and query_tokens:
        query_phrases = sorted(query_tokens)
    expanded_terms = _expand_query_terms(query_phrases, query_tokens)

    q = (
        Trainer.query.join(User, Trainer.user_id == User.id)
        .filter(User.role == "trainer", User.approval_status == "approved", User.is_active.is_(True))
    )
    if min_experience and int(min_experience) > 0:
        q = q.filter(Trainer.years_experience >= int(min_experience))
    if department and department.strip() and department.strip().lower() != "all":
        q = q.filter(User.department == department.strip())

    trainers = q.all()
    if not trainers:
        return {
            "query": cleaned_query,
            "query_terms": query_phrases,
            "total_evaluated": 0,
            "matched_count": 0,
            "results": [],
        }

    max_exp = max((t.years_experience or 0) for t in trainers) or 1
    results: list[dict[str, Any]] = []

    for trainer in trainers:
        user = trainer.user
        approved_courses = [
            c for c in trainer.courses if c.approval_status == "approved" and c.is_published
        ]
        course_text = " ".join(
            f"{c.title} {c.category} {c.skills_covered or ''}" for c in approved_courses
        )
        trainer_skills = trainer.skill_list
        spec_norm = _normalize(trainer.specialization)
        qual_full = f"{trainer.qualifications or ''} {user.qualification or ''}".strip()
        certs_text = trainer.certifications or ""
        achievements_text = trainer.achievements or ""
        trainer_blob = _normalize(
            f"{trainer.specialization} {' '.join(trainer_skills)} {course_text} {trainer.bio or ''} {certs_text}"
        )

        # 1. Skill Match (55%)
        skill_score, matched_skills, adjacent_skills = _match_skills(
            query_phrases, query_tokens, expanded_terms, trainer_skills, trainer_blob
        )

        # 2. Specialization & Course Alignment (15%)
        spec_tokens = set(_tokenize(f"{trainer.specialization} {course_text}"))
        if query_tokens:
            spec_phrase_hit = 1.0 if any(qp in spec_norm for qp in query_phrases) else 0.0
            spec_tok_hit = len(query_tokens & spec_tokens) / len(query_tokens)
            spec_adj_hit = 0.45 if (expanded_terms - query_tokens) & spec_tokens else 0.0
            spec_score = min(1.0, max(spec_phrase_hit, spec_tok_hit * 0.95, spec_adj_hit))
        else:
            spec_score = 0.0

        # 3. Experience Score (15%)
        exp_score = _experience_score(trainer.years_experience, max_exp)

        # 4. Qualification & Certifications (10%)
        qual_base = _qualification_score(qual_full)
        cert_count = len(_extract_phrases(certs_text))
        cert_bonus = min(1.0, cert_count * 0.25)
        qual_cert_score = round(0.65 * qual_base + 0.35 * cert_bonus, 4)

        # 5. Verified Rating Score (5%)
        rating_val = float(trainer.rating_avg or 0.0)
        rating_score = min(1.0, rating_val / 5.0) if rating_val > 0 else 0.50

        # Determine if trainer has genuine topical relevance
        has_direct_relevance = bool(matched_skills) or spec_score >= 0.40 or skill_score >= 0.25
        has_any_relevance = has_direct_relevance or bool(adjacent_skills) or skill_score > 0.0 or spec_score > 0.0

        raw_weighted = (
            skill_score * 55.0
            + spec_score * 15.0
            + exp_score * 15.0
            + qual_cert_score * 10.0
            + rating_score * 5.0
        )

        # Gate base credentials if there is NO skill/specialization relevance so unrelated trainers
        # never look like high matches just because they have 10 years experience in another field.
        if not query_tokens:
            # No query entered: rank purely by verified expertise profile
            final_pct = round(
                (exp_score * 40.0 + qual_cert_score * 30.0 + rating_score * 30.0), 1
            )
        elif not has_any_relevance:
            final_pct = round(min(22.0, raw_weighted * 0.45), 1)
        elif not has_direct_relevance:
            final_pct = round(min(58.0, raw_weighted), 1)
        else:
            final_pct = round(min(99.5, max(raw_weighted, 0.0)), 1)

        if not query_tokens:
            fit_label = "Top Expert"
            fit_tier = "strong"
        elif final_pct >= 78:
            fit_label = "Best Match"
            fit_tier = "excellent"
        elif final_pct >= 58:
            fit_label = "Strong Match"
            fit_tier = "strong"
        elif final_pct >= 35:
            fit_label = "Partial Match"
            fit_tier = "partial"
        else:
            fit_label = "Low Relevance"
            fit_tier = "low"

        # Identify which of the query terms were covered
        unmatched_query = [
            qp for qp in query_phrases
            if not any(qp in _normalize(s) or _normalize(s) in qp for s in matched_skills)
            and qp not in spec_norm
            and qp not in trainer_blob
        ]

        results.append(
            {
                "trainer_id": trainer.id,
                "user_id": user.id,
                "full_name": user.full_name,
                "initials": user.initials,
                "avatar_path": user.avatar_path,
                "department": user.department,
                "specialization": trainer.specialization,
                "years_experience": trainer.years_experience,
                "qualifications": trainer.qualifications or user.qualification,
                "skills": trainer_skills,
                "certifications": [c.strip() for c in certs_text.split(",") if c.strip()],
                "achievements": achievements_text,
                "bio": trainer.bio or "",
                "rating_avg": round(rating_val, 1),
                "availability_status": trainer.availability_status,
                "match_percentage": final_pct,
                "fit_label": fit_label,
                "fit_tier": fit_tier,
                "is_relevant": has_any_relevance if query_tokens else True,
                "matched_skills": matched_skills,
                "adjacent_skills": adjacent_skills,
                "unmatched_terms": unmatched_query,
                "breakdown": {
                    "skill_score": round(skill_score * 55.0, 1),
                    "skill_max": 55,
                    "skill_pct": round(skill_score * 100),
                    "spec_score": round(spec_score * 15.0, 1),
                    "spec_max": 15,
                    "spec_pct": round(spec_score * 100),
                    "exp_score": round(exp_score * 15.0, 1),
                    "exp_max": 15,
                    "exp_pct": round(exp_score * 100),
                    "qual_score": round(qual_cert_score * 10.0, 1),
                    "qual_max": 10,
                    "qual_pct": round(qual_cert_score * 100),
                    "rating_score": round(rating_score * 5.0, 1),
                    "rating_max": 5,
                    "rating_pct": round(rating_score * 100),
                },
                "courses": [
                    {
                        "id": c.id,
                        "title": c.title,
                        "category": c.category,
                        "level": c.level,
                        "duration_hours": c.duration_hours,
                    }
                    for c in approved_courses
                ],
                "active_course_count": len(approved_courses),
            }
        )

    results.sort(
        key=lambda r: (
            1 if r["is_relevant"] else 0,
            r["match_percentage"],
            r["breakdown"]["skill_pct"],
            r["years_experience"],
            r["rating_avg"],
        ),
        reverse=True,
    )

    matched_count = sum(1 for r in results if r["is_relevant"] and r["match_percentage"] >= 35)
    return {
        "query": cleaned_query,
        "query_terms": query_phrases,
        "total_evaluated": len(results),
        "matched_count": matched_count,
        "results": results[:limit],
    }
