# backend/scoring.py
from sentence_transformers import SentenceTransformer, util
from fuzzywuzzy import fuzz

# Load embeddings model
model = SentenceTransformer("all-MiniLM-L6-v2")

# Weights for combining scores
HARD_WEIGHT = 0.6
SEM_WEIGHT = 0.4

def semantic_similarity(text1: str, text2: str) -> float:
    """
    Compute semantic similarity between resume and JD using embeddings.
    Returns a value between 0 and 1.
    """
    try:
        emb1 = model.encode(text1, convert_to_tensor=True)
        emb2 = model.encode(text2, convert_to_tensor=True)
        sim = util.pytorch_cos_sim(emb1, emb2).item()
        return round(float(sim), 3)
    except Exception as e:
        print("Error in semantic similarity:", e)
        return 0.0

def hard_skill_score(resume_text: str, required_skills: list) -> (float, list):
    """
    Check required skills in resume.
    Returns match_score (0–1) and list of missing skills.
    """
    resume = (resume_text or "").lower()
    if not required_skills:
        return 1.0, []

    per_skill = 1.0 / len(required_skills)
    score = 0
    missing = []

    for skill in required_skills:
        sk = skill.lower()
        if sk in resume:
            score += per_skill
        else:
            # fuzzy matching (70% cutoff)
            if fuzz.partial_ratio(sk, resume) >= 70:
                score += per_skill * 0.7
            else:
                missing.append(skill)

    return min(1.0, score), missing

def compute_final_score(resume_text: str, jd_text: str, required_skills: list) -> dict:
    """
    Compute the final score combining semantic and hard-skill matches.
    Returns JSON-friendly dict.
    """
    try:
        # Individual scores
        hard, missing = hard_skill_score(resume_text, required_skills)
        sem = semantic_similarity(resume_text, jd_text)

        # Weighted final
        final_float = HARD_WEIGHT * hard + SEM_WEIGHT * sem
        final_score = int(round(final_float * 100))

        # Adjust thresholds for hackathon demo (so results are not all "Low")
        if final_score >= 65:
            verdict = "High"
        elif final_score >= 50:
            verdict = "Medium"
        else:
            verdict = "Low"

        # Always return safe structure
        return {
            "score": final_score,
            "hard_score": round(hard, 3),
            "semantic_score": round(sem, 3),
            "verdict": verdict,
            "missing": missing,
            "feedback": (
                "Excellent match. Highlight measurable achievements."
                if verdict == "High"
                else (
                    f"Add skills: {', '.join(missing)}"
                    if missing
                    else "Improve project details and keywords."
                )
            ),
        }

    except Exception as e:
        return {
            "score": None,
            "hard_score": None,
            "semantic_score": None,
            "verdict": "Low",
            "missing": required_skills or [],
            "feedback": "Error in scoring. Please retry.",
            "error": str(e),
        }