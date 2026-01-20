import streamlit as st
import requests
import pandas as pd
import matplotlib.pyplot as plt
import json
import re

# Backend endpoints
BACKEND_BASE = "http://localhost:8000"
UPLOAD_JD_URL = f"{BACKEND_BASE}/upload_jd/"
UPLOAD_RESUME_URL = f"{BACKEND_BASE}/upload_resume/"

st.set_page_config(page_title="Resume Analyzer Dashboard", layout="wide", page_icon="📊")

# ---------------------
# Elegant Dark Theme Styling
# ---------------------
st.markdown("""
    <style>
    .stApp {
        background-color: #1e1e2f;
        color: #e0e0e0;
    }
    h1, h2, h3 {
        color: #f5f5f5;
        font-family: 'Segoe UI', sans-serif;
        font-weight: 600;
    }
    div.stButton > button {
        background: linear-gradient(90deg, #0044cc, #0066ff);
        color: white;
        border-radius: 6px;
        border: none;
        font-weight: 600;
        padding: 0.6em 1.2em;
    }
    div.stButton > button:hover {
        transform: scale(1.03);
        background: linear-gradient(90deg, #0066ff, #0044cc);
    }
    section[data-testid="stSidebar"] {
        background-color: #252538;
    }
    </style>
""", unsafe_allow_html=True)

# ---------------------
# Sidebar
# ---------------------
st.sidebar.image("https://img.icons8.com/ios-filled/100/ffffff/business.png", width=60)
st.sidebar.title("Resume Analyzer")
st.sidebar.markdown("*Business Workflow Edition*")
st.sidebar.markdown("---")
st.sidebar.info("Placement team uploads JD → Students upload resumes → Analyze → Shortlist")

# ---------------------
# Main UI
# ---------------------
st.title("Resume Relevance Analyzer")
st.markdown("A *professional tool* for automated resume evaluation following the placement workflow.")

st.markdown("---")

# === Step 0: Student Upload Section (Google Form) ===
st.header("🧑‍🎓 Student Resume Submission")
st.write("Students submit resumes via the official placement portal. The placement team collects and processes them here.")
st.markdown(
    "<a href='https://docs.google.com/forms/d/e/1FAIpQLSdgdzeLVrW1yCBsJwPB2_uYMCnGNCDS41h_J4tfgS_msO4o_A/viewform?usp=header' target='_blank' style='color:#0099ff; font-weight:600;'>📎 Submit Resume (Google Form)</a>",
    unsafe_allow_html=True
)
st.divider()

# === Step 1: Job Requirement Upload (Placement Team) ===
st.header("📌 Upload Job Requirement (JD)")
job_title = st.text_input("🏢 Job Title", placeholder="e.g. Data Scientist")
jd_text = st.text_area("📄 Job Description (Optional if JD File uploaded)", placeholder="Paste the job description here...")
jd_file = st.file_uploader("📂 Upload JD File (PDF/DOCX/TXT)", type=["pdf", "docx", "txt"])

results = []

# ---------------------
# Helpers
# ---------------------
def post_jd_get_job_id(title: str, jd_file_obj, jd_text_str):
    """Send JD to backend and return job_id."""
    try:
        if jd_file_obj is not None:
            files = {"jd_file": (jd_file_obj.name, jd_file_obj.getvalue())}
            data = {"title": title}
            resp = requests.post(UPLOAD_JD_URL, files=files, data=data, timeout=30)
        elif jd_text_str:
            data = {"title": title, "jd_text": jd_text_str}
            resp = requests.post(UPLOAD_JD_URL, data=data, timeout=30)
        else:
            raise ValueError("No JD provided")

        resp.raise_for_status()
        j = resp.json()
        job_id = j.get("job_id") or j.get("id")
        if not job_id:
            raise ValueError(f"Unexpected JD response: {j}")
        return int(job_id)
    except Exception as e:
        raise RuntimeError(f"Failed to create job (JD): {e}")

def post_resume_with_job(resume_obj, job_id: int):
    """Upload a single resume with job_id to backend and return parsed JSON result."""
    try:
        files = {"resume_file": (resume_obj.name, resume_obj.getvalue())}
        data = {"job_id": str(job_id)}
        resp = requests.post(UPLOAD_RESUME_URL, files=files, data=data, timeout=60)
        if resp.status_code != 200:
            raise RuntimeError(f"{resp.status_code} - {resp.text}")
        return resp.json()
    except Exception as e:
        raise RuntimeError(f"Error analyzing {resume_obj.name}: {e}")

# === Step 2: Upload Resumes ===
st.header("📌 Upload Student Resumes")
resume_files = st.file_uploader("Upload resumes (PDF/DOCX)", type=["pdf", "docx"], accept_multiple_files=True)

if st.button("⚡ Analyze Resumes"):
    if (not jd_file) and (not jd_text.strip()):
        st.error("Please upload a JD file or paste JD text (Step 1).")
    elif not resume_files:
        st.error("Please upload one or more resume files (Step 2).")
    else:
        try:
            with st.spinner("Uploading JD and creating job..."):
                job_id = post_jd_get_job_id(job_title or "Untitled Job", jd_file, jd_text.strip())
            st.success(f"Created job id: {job_id}")

            # Process resumes
            progress_bar = st.progress(0)
            total = len(resume_files)
            processed = 0
            results = []
            for resume in resume_files:
                try:
                    with st.spinner(f"Analyzing {resume.name}..."):
                        res_json = post_resume_with_job(resume, job_id)
                        normalized = {}
                        normalized['resume'] = res_json.get('resume') or res_json.get('filename') or getattr(resume, 'name', 'unknown')
                        normalized['score'] = res_json.get('score')
                        normalized['verdict'] = res_json.get('verdict')
                        missing = res_json.get('missing') or []
                        if isinstance(missing, str):
                            missing = [s.strip() for s in re.split(r'[;,]', missing) if s.strip()]
                        normalized['missing'] = missing
                        normalized['feedback'] = res_json.get('feedback') or ""
                        results.append(normalized)
                        st.write(f"✅ {resume.name} — analyzed")
                except Exception as rr:
                    st.error(str(rr))
                processed += 1
                progress_bar.progress(int(processed/total*100))

            if results:
                st.success("All done — results ready below.")
        except Exception as e:
            st.error(str(e))

# === Display Results ===
if results:
    st.header("📊 Analysis Results")
    df = pd.DataFrame(results)

    # Main scoreboard
    st.dataframe(df[["resume", "score", "verdict", "missing", "feedback"]])

    # ✅ Shortlisted Candidates styled exactly like scoreboard
    st.subheader("🏆 Shortlisted Candidates")
    shortlisted = df[df["verdict"] == "High"]

    if not shortlisted.empty:
        st.success("These candidates are shortlisted")
        st.dataframe(shortlisted[["resume", "score", "verdict", "feedback"]])
    else:
        st.warning("No high matches found yet.")

    # ------------------ Export Options ------------------
    st.subheader("📥 Export Results")

    # Download all results
    csv_all = df.to_csv(index=False).encode("utf-8")
    st.download_button(
        label="⬇️ Download All Results (CSV)",
        data=csv_all,
        file_name="resume_analysis_results.csv",
        mime="text/csv",
    )

    # Download shortlisted only
    if not shortlisted.empty:
        csv_short = shortlisted.to_csv(index=False).encode("utf-8")
        st.download_button(
            label="🏆 Download Shortlisted Candidates (CSV)",
            data=csv_short,
            file_name="shortlisted_candidates.csv",
            mime="text/csv",
        )

    # Score chart
    st.subheader("📈 Resume Scores Overview")
    plt.style.use("dark_background")
    fig, ax = plt.subplots(figsize=(8, 4))
    ax.bar(df["resume"], df["score"].fillna(0).astype(float), color="#0099ff")
    ax.set_xticklabels(df["resume"], rotation=45, ha="right", color="white")
    ax.set_ylabel("Score", color="white")
    ax.set_title("Resume Relevance Scores", color="white")
    st.pyplot(fig)

    # Skill radar chart
    st.subheader("🎯 Skill Coverage Radar")
    all_missing_lists = [m for m in df["missing"] if isinstance(m, (list, tuple))]
    all_skills = set().union(*all_missing_lists) if all_missing_lists else set()
    skill_counts = {skill: 0 for skill in all_skills}
    for missing in all_missing_lists:
        for skill in missing:
            skill_counts[skill] += 1
    if skill_counts:
        labels = list(skill_counts.keys())
        values = [len(df) - skill_counts[s] for s in labels]
        angles = [n / float(len(labels)) * 2 * 3.14159 for n in range(len(labels))]
        values += values[:1]
        angles += angles[:1]
        fig2, ax2 = plt.subplots(subplot_kw=dict(polar=True))
        ax2.plot(angles, values, "o-", linewidth=2, color="#0099ff")
        ax2.fill(angles, values, alpha=0.25, color="#0099ff")
        ax2.set_xticks(angles[:-1])
        ax2.set_xticklabels(labels, color="white")
        st.pyplot(fig2)
    else:
        st.info("Not enough skill data to build radar chart.")
