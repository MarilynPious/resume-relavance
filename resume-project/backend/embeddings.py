# Lightweight embedding helper with safe fallback.
try:
    from sentence_transformers import SentenceTransformer, util
    _MODEL = SentenceTransformer('all-MiniLM-L6-v2')
except Exception:
    _MODEL = None

def semantic_similarity(a: str, b: str) -> float:
    '''
    Returns a float between 0.0 and 1.0 representing semantic similarity.
    If sentence-transformers is not available, falls back to simple token overlap.
    '''
    if not a or not b:
        return 0.0

    if _MODEL is not None:
        try:
            emb1 = _MODEL.encode(a, convert_to_tensor=True)
            emb2 = _MODEL.encode(b, convert_to_tensor=True)
            sim = util.cos_sim(emb1, emb2).item()
            return max(0.0, min(1.0, float(sim)))
        except Exception:
            pass

    # fallback: simple token overlap heuristic
    set_a = set(a.lower().split())
    set_b = set(b.lower().split())
    if not set_a or not set_b:
        return 0.0
    overlap = len(set_a & set_b) / max(1, min(len(set_a), len(set_b)))
    return float(max(0.0, min(1.0, overlap)))
