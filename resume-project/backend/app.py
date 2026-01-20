# backend/app.py
import os
import re
import json
import typing as t
from datetime import datetime

from fastapi import FastAPI, UploadFile, File, Form, HTTPException
from fastapi.middleware.cors import CORSMiddleware

# DB
from sqlalchemy import (
    create_engine, Column, Integer, String, Text, TIMESTAMP, Float
)
from sqlalchemy.orm import sessionmaker, declarative_base

# File parsing
import docx2txt
import fitz  # PyMuPDF

# scoring
from rapidfuzz import fuzz

# semantic model
MODEL = None
MODEL_NAME = "all-MiniLM-L6-v2"
try:
    from sentence_transformers import SentenceTransformer, util
    MODEL = SentenceTransformer(MODEL_NAME)
    print("Loaded model:", MODEL_NAME)
except Exception as e:
    MODEL = None
    print("No sentence-transformers. Fallback fuzzy only.", e)


# ---------------------
# Database setup
# ---------------------
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.environ.get("DATABASE_URL", "sqlite:///" + os.path.join(BASE_DIR, "resume_db.sqlite"))
engine = create_engine(DB_PATH, connect_args={"check_same_thread": False} if "sqlite" in DB_PATH else {})
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)
Base = declarative_base()


class Job(Base):
    __tablename__ = "jobs"
    id = Column(Integer, primary_key=True, index=True)
    title = Column(String(300))
    jd_text = Column(Text)
    required_skills = Column(Text)  # json list stored as text
    created_at = Column(TIMESTAMP, default=datetime.utcnow)


class Resume(Base):
    __tablename__ = "resumes"
    id = Column(Integer, primary_key=True, index=True)
    job_id = Column(Integer)
    filename = Column(String(300))
    text = Column(Text)
    score = Column(Integer)
    verdict = Column(String(50))
    missing = Column(Text)  # json list stored as text
    feedback = Column(Text)
    semantic_score = Column(Float, nullable=True)
    skills_score = Column(Float, nullable=True)
    created_at = Column(TIMESTAMP, default=datetime.utcnow)


Base.metadata.create_all(bind=engine)


# ---------------------
# Helpers: text parsing
# ---------------------
def extract_text_from_pdf_bytes(pdf_bytes: bytes) -> str:
    try:
        doc = fitz.open(stream=pdf_bytes, filetype="pdf")
        out = []
        for page in doc:
            out.append(page.get_text("text"))
        return " ".join(out)
    except Exception:
        return ""


async def extract_text_from_upload(upload_file: UploadFile) -> str:
    name = (upload_file.filename or "").lower()
    content = await upload_file.read()
    try:
        if name.endswith(".pdf"):
            return extract_text_from_pdf_bytes(content)
        elif name.endswith(".docx"):
            with open("temp_upload.docx", "wb") as tf:
                tf.write(content)
            text = docx2txt.process("temp_upload.docx") or ""
            try:
                os.remove("temp_upload.docx")
            except Exception:
                pass
            return text
        else:
            return content.decode("utf-8", errors="ignore")
    except Exception:
        return ""


def normalize_text(text: str) -> str:
    t = text.lower()
    t = re.sub(r"[^a-z0-9\s#+\.-]", " ", t)
    t = re.sub(r"\s+", " ", t).strip()
    return t


# ---------------------
# Skills & scoring logic
# ---------------------
STOPWORDS = {
    "and","the","with","for","looking","experience","required","requirements","skills",
    "skill","years","year","candidate","candidates","must","should","plus","including",
    "knowledge","ability","work","preferable","responsible","role","team","good","strong",
    "excellent","will","be","in","of","to","a","an","on","by","from","as","that","this",
    "using","use","etc"
}

SKILL_BANK = [
    "python","sql","power bi","powerbi","tableau","excel","pandas","numpy","r","matlab",
    "java","c++","c#","c","javascript","node.js","nodejs","react","angular","vue",
    "spring","django","flask","rest api","api","microservices","aws","azure","gcp",
    "docker","kubernetes","git","linux","bash","spark","hadoop","hive","etl","airflow",
    "kafka","nosql","mongodb","postgresql","mysql","oracle","redis","tensorflow",
    "pytorch","scikit-learn","machine learning","deep learning","nlp","computer vision",
    "data engineering","data science","business intelligence"
]

def normalize_skill(s: str) -> str:
    s = s.lower().strip()
    s = re.sub(r"[^a-z0-9\s#+\.-]", " ", s)
    s = re.sub(r"\s+", " ", s).strip()
    return s

def extract_skill_candidates_from_jd(jd_text: str, top_k: int = 20) -> t.List[str]:
    jd_norm = normalize_text(jd_text)
    jd_nospace = jd_norm.replace(" ", "")
    found, found_set = [], set()

    for skill in SKILL_BANK:
        s_norm = normalize_skill(skill)
        if re.search(r"\b" + re.escape(s_norm) + r"\b", jd_norm) or s_norm.replace(" ", "") in jd_nospace:
            if s_norm not in found_set:
                found.append(s_norm); found_set.add(s_norm)

    tokens = jd_norm.split()
    if len(found) < 3:
        freq = {}
        for tkn in tokens:
            if len(tkn) <= 2: continue
            if tkn.isdigit(): continue
            if tkn in STOPWORDS: continue
            freq[tkn] = freq.get(tkn, 0) + 1
        sorted_tokens = sorted(freq.items(), key=lambda x: -x[1])
        for tkn,_ in sorted_tokens[:top_k]:
            if tkn not in found_set:
                found.append(tkn); found_set.add(tkn)
    return list(dict.fromkeys(found))

def semantic_similarity_score(jd_text: str, resume_text: str) -> float:
    try:
        if MODEL:
            jd_emb = MODEL.encode(jd_text, convert_to_tensor=True)
            res_emb = MODEL.encode(resume_text, convert_to_tensor=True)
            sim = util.cos_sim(jd_emb, res_emb).item()
            return float(max(0.0, sim)) * 100.0
        else:
            jnorm, rnorm = normalize_text(jd_text), normalize_text(resume_text)
            return float((fuzz.token_sort_ratio(jnorm, rnorm) + fuzz.token_set_ratio(jnorm, rnorm)) / 2.0)
    except Exception:
        return 0.0

def skills_overlap_score(required_skills: t.List[str], resume_text: str) -> t.Tuple[float, t.List[str]]:
    resume_norm = normalize_text(resume_text)
    resume_nospace = resume_norm.replace(" ", "")
    cleaned_skills = [normalize_skill(s) for s in required_skills if s and normalize_skill(s) not in STOPWORDS]
    found, missing = [], []
    for s_norm in cleaned_skills:
        s_nospace = s_norm.replace(" ", "")
        matched = False
        if s_norm in resume_norm or s_nospace in resume_nospace:
            matched = True
        if not matched and fuzz.partial_ratio(s_nospace, resume_nospace) >= 65:
            matched = True
        if not matched and fuzz.token_set_ratio(s_norm, resume_norm) >= 65:
            matched = True
        if matched: found.append(s_norm)
        else: missing.append(s_norm)
    score = int((len(found) / len(cleaned_skills)) * 100) if cleaned_skills else 0
    return float(score), missing

def final_score(semantic: float, skills: float, w_sem: float=0.6, w_skills: float=0.4) -> int:
    return int((w_sem*semantic) + (w_skills*skills))

def verdict_from_score(s: int) -> str:
    if s >= 65: return "High"
    if s >= 50: return "Medium"
    return "Low"


# ---------------------
# FastAPI app
# ---------------------
app = FastAPI(title="Resume Relevance Scorer")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"], allow_methods=["*"], allow_headers=["*"],
)

def get_db():
    db = SessionLocal()
    try: yield db
    finally: db.close()

@app.get("/health")
def health(): return {"status": "ok", "model_loaded": MODEL is not None}

@app.post("/upload_jd/")
async def upload_jd(title: str = Form(...), jd_file: UploadFile = File(None), jd_text: str = Form(None)):
    content = ""
    if jd_file: content = await extract_text_from_upload(jd_file)
    elif jd_text: content = jd_text
    else: raise HTTPException(400, "Provide jd_file or jd_text")
    req_skills = extract_skill_candidates_from_jd(content, top_k=15)
    db = next(get_db())
    j = Job(title=title, jd_text=content, required_skills=json.dumps(req_skills))
    db.add(j); db.commit(); db.refresh(j)
    return {"job_id": j.id, "title": j.title, "required_skills": req_skills, "created_at": str(j.created_at)}

@app.post("/upload_resume/")
async def upload_resume(job_id: int = Form(...), resume_file: UploadFile = File(...)):
    db = next(get_db())
    job = db.query(Job).filter(Job.id==job_id).first()
    if not job: raise HTTPException(404, "job_id not found")
    resume_text = await extract_text_from_upload(resume_file)
    if not resume_text: resume_text = (await resume_file.read()).decode("utf-8", errors="ignore")
    req_skills = json.loads(job.required_skills or "[]")
    sem_score = semantic_similarity_score(job.jd_text, resume_text)
    skills_score, missing = skills_overlap_score(req_skills, resume_text)
    final = final_score(sem_score, skills_score)
    verdict = verdict_from_score(final)
    feedback = "Good match." if not missing else f"Add skills: {', '.join(missing)}"
    r = Resume(job_id=job.id, filename=resume_file.filename, text=resume_text,
               score=final, verdict=verdict, missing=json.dumps(missing),
               feedback=feedback, semantic_score=sem_score, skills_score=skills_score)
    db.add(r); db.commit(); db.refresh(r)
    return {"id": r.id, "job_id": r.job_id, "filename": r.filename, "score": r.score,
            "verdict": r.verdict, "missing": missing, "feedback": r.feedback,
            "semantic_score": r.semantic_score, "skills_score": r.skills_score,
            "created_at": str(r.created_at)}

@app.get("/jobs/")
def list_jobs():
    db = next(get_db())
    rows = db.query(Job).all()
    return [{"id": j.id,"title": j.title,
             "required_skills": json.loads(j.required_skills or "[]"),
             "created_at": str(j.created_at)} for j in rows]

@app.get("/resumes/")
def list_resumes():
    db = next(get_db())
    rows = db.query(Resume).all()
    return [{"id": r.id,"job_id": r.job_id,"filename": r.filename,"score": r.score,
             "verdict": r.verdict,"missing": json.loads(r.missing or "[]"),
             "feedback": r.feedback,"semantic_score": r.semantic_score,
             "skills_score": r.skills_score,"created_at": str(r.created_at)} for r in rows]

@app.get("/shortlisted/{job_id}")
def shortlisted(job_id: int):
    db = next(get_db())
    rows = db.query(Resume).filter(Resume.job_id==job_id, Resume.verdict=="High").all()
    return [{"id": r.id,"job_id": r.job_id,"filename": r.filename,"score": r.score,
             "verdict": r.verdict,"missing": json.loads(r.missing or "[]"),
             "feedback": r.feedback,"semantic_score": r.semantic_score,
             "skills_score": r.skills_score,"created_at": str(r.created_at)} for r in rows]
