import datetime
import hashlib
import os
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st
from fpdf import FPDF
from supabase import create_client

# --- PAGE CONFIG ---
st.set_page_config(
    page_title="Analyst Launchpad",
    page_icon="🚀",
    layout="wide",
    initial_sidebar_state="collapsed",
)

# --- CUSTOM SAAS CSS ---
st.markdown(
    """
    <style>
        .main .block-container {
            padding-top: 1.5rem;
            padding-bottom: 3rem;
            max-width: 1120px;
        }
        .kpi-card {
            background: linear-gradient(145deg, #161b26 0%, #1d2433 100%);
            border: 1px solid #2d3748;
            border-radius: 14px;
            padding: 16px 20px;
            text-align: left;
            box-shadow: 0 4px 12px rgba(0, 0, 0, 0.25);
        }
        .kpi-label {
            color: #94a3b8;
            font-size: 0.78rem;
            font-weight: 600;
            text-transform: uppercase;
            letter-spacing: 0.05em;
            margin-bottom: 4px;
        }
        .kpi-value {
            color: #f8fafc;
            font-size: 1.75rem;
            font-weight: 800;
            line-height: 1.1;
        }
        .job-card {
            background: #131823;
            border: 1px solid #2a3347;
            border-radius: 18px;
            padding: 24px 26px;
            margin-bottom: 14px;
            box-shadow: 0 10px 30px rgba(0, 0, 0, 0.35);
        }
        .job-title {
            font-size: 1.45rem;
            font-weight: 800;
            color: #f8fafc;
            margin-bottom: 4px;
        }
        .job-meta {
            color: #94a3b8;
            font-size: 0.95rem;
            margin-bottom: 14px;
        }
        .score-badge {
            display: inline-block;
            background: linear-gradient(90deg, #0d9488, #14b8a6);
            color: #042f2e;
            font-weight: 800;
            font-size: 0.85rem;
            padding: 5px 12px;
            border-radius: 999px;
            margin-bottom: 10px;
        }
        .pill {
            display: inline-block;
            padding: 4px 11px;
            margin: 3px 5px 3px 0;
            border-radius: 999px;
            font-size: 0.78rem;
            font-weight: 600;
        }
        .pill-skill { background: rgba(56, 189, 248, 0.14); color: #7dd3fc; border: 1px solid rgba(56, 189, 248, 0.3); }
        .pill-teal  { background: rgba(20, 184, 166, 0.16); color: #5eead4; border: 1px solid rgba(20, 184, 166, 0.35); }
        .pill-amber { background: rgba(245, 158, 11, 0.16); color: #fcd34d; border: 1px solid rgba(245, 158, 11, 0.35); }
        .pill-coral { background: rgba(244, 63, 94, 0.15);  color: #fda4af; border: 1px solid rgba(244, 63, 94, 0.35); }
        .pill-slate { background: rgba(148, 163, 184, 0.15); color: #cbd5e1; border: 1px solid rgba(148, 163, 184, 0.3); }
        .section-title {
            font-size: 1.05rem;
            font-weight: 700;
            color: #e2e8f0;
            margin-top: 8px;
            margin-bottom: 8px;
        }
        div.stButton > button {
            border-radius: 10px;
            font-weight: 700;
            padding: 0.55rem 1rem;
        }
    </style>
    """,
    unsafe_allow_html=True,
)

# --- CANDIDATE PROFILE (USED BY PDF GENERATOR) ---
CANDIDATE_NAME = "Christopher Tautimez Cordova"
CANDIDATE_LOCATION = "Tucson, AZ"
CANDIDATE_LINKEDIN = "https://www.linkedin.com/in/christopher-tautimez"
CANDIDATE_KAGGLE = "https://www.kaggle.com/christophertautimez"

CORE_SKILLS = {
    "SQL", "BigQuery", "MySQL", "PostgreSQL",
    "Python", "pandas", "Tableau", "Excel", "KPI / Reporting",
}


# --- SUPABASE CONNECTION ---
def get_secret(key: str, default: str = "") -> str:
    try:
        return st.secrets.get(key, os.environ.get(key, default))
    except Exception:
        return os.environ.get(key, default)


SUPABASE_URL = get_secret("SUPABASE_URL")
SUPABASE_KEY = (
    get_secret("SUPABASE_SECRET_KEY")
    or get_secret("SUPABASE_SERVICE_ROLE_KEY")
    or get_secret("SUPABASE_PUBLISHABLE_KEY")
    or get_secret("SUPABASE_KEY")
    or get_secret("SUPABASE_ANON_KEY")
)

if not SUPABASE_URL or not SUPABASE_KEY:
    st.error("Missing Supabase credentials. Add `SUPABASE_URL` and `SUPABASE_SECRET_KEY` in Streamlit Secrets.")
    st.stop()

supabase = create_client(SUPABASE_URL, SUPABASE_KEY)


# --- HELPERS ---
def safe_latin1(text: str) -> str:
    """FPDF built-in Helvetica expects latin-1; strip/replace smart punctuation."""
    replacements = {
        "\u2013": "-", "\u2014": "-", "\u2018": "'", "\u2019": "'",
        "\u201c": '"', "\u201d": '"', "\u2022": "-", "\u2026": "...",
    }
    for k, v in replacements.items():
        text = text.replace(k, v)
    return text.encode("latin-1", "replace").decode("latin-1")


def generate_cover_letter_pdf(title: str, company: str, matched_skills: list[str]) -> bytes:
    today_str = datetime.date.today().strftime("%B %d, %Y")
    top_skills = ", ".join(matched_skills[:5]) if matched_skills else "SQL, Python, Tableau, and Excel"

    body = (
        f"Dear Hiring Team at {company},\n\n"
        f"I am excited to apply for the {title} role at {company}. I recently completed the "
        f"Google Data Analytics Certificate and bring hands-on project experience applying {top_skills} "
        f"to clean messy datasets, uncover actionable trends, and build stakeholder-ready dashboards.\n\n"
        f"My recent portfolio work includes a 12-month Chicago Divvy Bikeshare case study and a "
        f"Credit Risk Loan exploratory analysis built in Google Sheets, BigQuery SQL, and Tableau—"
        f"published on Kaggle ({CANDIDATE_KAGGLE}). Beyond static case studies, I built Analyst Launchpad, "
        f"an automated job-aggregation pipeline using Python, Supabase PostgreSQL, GitHub Actions, and Streamlit.\n\n"
        f"Before pivoting into analytics, I built a strong foundation in high-accountability compliance, "
        f"documentation accuracy, and calm operational problem-solving as a correctional officer. I take pride "
        f"in auditing details, flagging discrepancies early, and turning raw records into clear decisions.\n\n"
        f"Thank you for your time and consideration. I would welcome the chance to discuss how my analytical "
        f"skills and work ethic can support {company}.\n\n"
        f"Best regards,\n"
        f"{CANDIDATE_NAME}\n"
        f"{CANDIDATE_LOCATION}\n"
        f"LinkedIn: {CANDIDATE_LINKEDIN}\n"
        f"Kaggle: {CANDIDATE_KAGGLE}"
    )

    pdf = FPDF()
    pdf.set_auto_page_break(auto=True, margin=18)
    pdf.add_page()
    pdf.set_font("Helvetica", "B", 16)
    pdf.cell(0, 10, safe_latin1(CANDIDATE_NAME), ln=True)
    pdf.set_font("Helvetica", "", 10)
    pdf.set_text_color(90, 90, 90)
    pdf.cell(0, 6, safe_latin1(f"{CANDIDATE_LOCATION}  |  {CANDIDATE_LINKEDIN}  |  {CANDIDATE_KAGGLE}"), ln=True)
    pdf.ln(6)
    pdf.set_text_color(30, 30, 30)
    pdf.set_font("Helvetica", "", 11)
    pdf.cell(0, 6, safe_latin1(today_str), ln=True)
    pdf.ln(4)
    pdf.set_font("Helvetica", "B", 11)
    pdf.cell(0, 6, safe_latin1(f"Re: {title} - {company}"), ln=True)
    pdf.ln(4)
    pdf.set_font("Helvetica", "", 11)
    pdf.multi_cell(0, 6.2, safe_latin1(body))

    return bytes(pdf.output())


def build_interview_questions(title: str, matched_skills: list[str]) -> list[str]:
    qs = [
        f"Walk me through a project where you cleaned messy data and turned it into a decision (e.g., your Divvy Bikeshare or Credit Risk case study).",
        f"Why are you interested in the {title} role, and how does your compliance/operations background help you spot data issues?",
    ]
    skill_set = {s.lower() for s in (matched_skills or [])}
    if any("sql" in s or "query" in s for s in skill_set):
        qs.append("SQL Drill: Explain the difference between INNER JOIN and LEFT JOIN, and how you'd deduplicate rows using ROW_NUMBER() OVER (...).")
    if "python" in skill_set or "pandas" in skill_set:
        qs.append("Python Drill: How do you handle missing values and outliers in pandas before aggregating a summary table?")
    if "tableau" in skill_set or "power bi" in skill_set or "kpi / reporting" in skill_set:
        qs.append("BI Drill: How do you decide which 3–4 KPIs belong at the top of an executive dashboard?")
    if "data qa / privacy" in skill_set:
        qs.append("QA Drill: Describe a step-by-step check you'd run to reconcile source data against a migrated or transformed report.")
    return qs


def compute_fit_score(row) -> int:
    skills = set(row.get("matched_skills") or [])
    flags = set(row.get("work_flags") or [])
    score = 35
    score += min(len(skills & CORE_SKILLS) * 9, 45)
    if "No-Degree Signal" in flags:
        score += 12
    if row.get("salary_min") or row.get("salary_max"):
        score += 8
    if "Stretch Role (II)" in flags:
        score -= 5
    return max(10, min(99, score))


def format_salary(sal_min, sal_max) -> str:
    try:
        lo = int(sal_min) if pd.notna(sal_min) and sal_min else 0
        hi = int(sal_max) if pd.notna(sal_max) and sal_max else 0
    except Exception:
        return "Salary Unlisted"
    if lo and hi:
        return f"${lo:,.0f} – ${hi:,.0f}"
    if hi:
        return f"Up to ${hi:,.0f}"
    if lo:
        return f"From ${lo:,.0f}"
    return "Salary Unlisted"


def days_since(iso_ts: str) -> int:
    try:
        dt = pd.to_datetime(iso_ts, utc=True)
        return max(0, (pd.Timestamp.now(tz="UTC") - dt).days)
    except Exception:
        return 0


# --- DATA LOADING ---
@st.cache_data(ttl=300, show_spinner=False)
def load_jobs() -> pd.DataFrame:
    res = supabase.table("jobs").select("*").order("created_at", desc=True).limit(1000).execute()
    rows = res.data or []
    if not rows:
        return pd.DataFrame()
    df = pd.DataFrame(rows)
    for col in ("matched_skills", "work_flags"):
        if col not in df.columns:
            df[col] = [[] for _ in range(len(df))]
        df[col] = df[col].apply(lambda x: x if isinstance(x, list) else [])
    df["fit_score"] = df.apply(compute_fit_score, axis=1)
    df["days_old"] = df["created_at"].apply(days_since) if "created_at" in df.columns else 0
    return df


def update_job_status(job_id, new_status: str):
    supabase.table("jobs").update({"status": new_status}).eq("id", job_id).execute()
    load_jobs.clear()


# --- SIDEBAR CONTROLS ---
with st.sidebar:
    st.markdown("### ⚙️ Launchpad Controls")
    min_sal_filter = st.slider("Minimum Salary Floor ($)", 0, 100000, 47000, step=1000)
    show_stretch = st.toggle("Include Stretch Roles (II)", value=True)
    only_no_degree = st.toggle("Only No-Degree Signal", value=False)
    st.divider()
    if st.button("🔄 Refresh Job Cache", use_container_width=True):
        load_jobs.clear()
        st.toast("Cache cleared — pulling fresh jobs!", icon="🔄")
        st.rerun()
    st.caption("Analyst Launchpad • Live Supabase Sync")


# --- LOAD DATA ---
df = load_jobs()

# --- HEADER ---
st.markdown(
    "<h1 style='margin-bottom:0;'>🚀 Analyst Launchpad</h1>"
    "<p style='color:#94a3b8; margin-top:2px;'>Automated Junior Data Analyst Swipe Deck, CRM, PDF Generator & Skill Analytics</p>",
    unsafe_allow_html=True,
)

# --- TOP KPI RIBBON ---
if not df.empty:
    total_new = int((df["status"] == "new").sum())
    total_applied = int(df["status"].isin(["applied", "interview", "offer"]).sum())
    total_interviews = int(df["status"].isin(["interview", "offer"]).sum())
    resp_rate = (total_interviews / total_applied * 100) if total_applied > 0 else 0.0
    no_deg_count = int(df["work_flags"].apply(lambda f: "No-Degree Signal" in f).sum())
else:
    total_new = total_applied = no_deg_count = 0
    resp_rate = 0.0

k1, k2, k3, k4 = st.columns(4)
with k1:
    st.markdown(f"<div class='kpi-card'><div class='kpi-label'>New in Deck</div><div class='kpi-value'>{total_new}</div></div>", unsafe_allow_html=True)
with k2:
    st.markdown(f"<div class='kpi-card'><div class='kpi-label'>Applied</div><div class='kpi-value'>{total_applied}</div></div>", unsafe_allow_html=True)
with k3:
    st.markdown(f"<div class='kpi-card'><div class='kpi-label'>Response Rate</div><div class='kpi-value'>{resp_rate:.1f}%</div></div>", unsafe_allow_html=True)
with k4:
    st.markdown(f"<div class='kpi-card'><div class='kpi-label'>No-Degree Matches</div><div class='kpi-value'>{no_deg_count}</div></div>", unsafe_allow_html=True)

st.write("")

# --- TABS ---
tab_deck, tab_tracker, tab_insights, tab_add = st.tabs([
    "🔥 Swipe Deck",
    "📋 Applications CRM & Prep",
    "📊 Insights & LinkedIn",
    "➕ Add External Job",
])

# ==========================================
# TAB 1: SWIPE DECK + TAILORED PDF GENERATOR
# ==========================================
with tab_deck:
    if df.empty:
        st.info("No jobs in Supabase yet. Run your GitHub Actions `Daily Job Sync` workflow to populate the deck.")
    else:
        deck_df = df[df["status"] == "new"].copy()
        if not show_stretch:
            deck_df = deck_df[~deck_df["work_flags"].apply(lambda f: "Stretch Role (II)" in f)]
        if only_no_degree:
            deck_df = deck_df[deck_df["work_flags"].apply(lambda f: "No-Degree Signal" in f)]
        if min_sal_filter > 0:
            def _sal_ok(row):
                hi = row.get("salary_max") or 0
                lo = row.get("salary_min") or 0
                if pd.isna(hi): hi = 0
                if pd.isna(lo): lo = 0
                if hi == 0 and lo == 0:
                    return True
                return max(hi, lo) >= min_sal_filter
            deck_df = deck_df[deck_df.apply(_sal_ok, axis=1)]

        deck_df = deck_df.sort_values(by=["fit_score", "created_at"], ascending=[False, False]).reset_index(drop=True)

        if deck_df.empty:
            st.success("🎉 You're all caught up on matching roles!")
            st.markdown(
                "**Daily Practice Prompt:** Grab your latest Chicago Divvy or Credit Risk table in BigQuery and write one query that finds the **top 3 segments by variance** using a CTE and `RANK() OVER (...)`."
            )
        else:
            job = deck_df.iloc[0]
            sal_text = format_salary(job.get("salary_min"), job.get("salary_max"))
            skills_html = "".join(f"<span class='pill pill-skill'>{s}</span>" for s in job["matched_skills"])
            flags_html = ""
            for fl in job["work_flags"]:
                cls = "pill-teal" if fl == "No-Degree Signal" else ("pill-amber" if "Stretch" in fl else "pill-coral")
                flags_html += f"<span class='pill {cls}'>{fl}</span>"

            st.caption(f"Showing top match **1 of {len(deck_df)}** (sorted by Fit Score)")
            st.markdown(
                f"""
                <div class='job-card'>
                    <div class='score-badge'>⚡ {job['fit_score']}% Fit Score</div>
                    <div class='job-title'>{job['title']}</div>
                    <div class='job-meta'>
                        <b>{job['company']}</b> • {job.get('location', 'Remote')} • <b>{sal_text}</b> • Source: <i>{job.get('source_platform', 'Feed')}</i>
                    </div>
                    <div style='margin-bottom:8px;'>{flags_html}{skills_html or "<span class='pill pill-slate'>General Analytics</span>"}</div>
                </div>
                """,
                unsafe_allow_html=True,
            )

            with st.expander("📄 Read Full Job Description", expanded=False):
                st.write(job.get("description") or "No description provided—open the link below to view the full posting.")

            pdf_bytes = generate_cover_letter_pdf(job["title"], job["company"], job["matched_skills"])
            safe_company = "".join(ch for ch in job["company"] if ch.isalnum() or ch in ("_", "-"))[:25] or "Company"

            c1, c2, c3, c4, c5 = st.columns(5)
            with c1:
                if st.button("⏭️ Skip", use_container_width=True):
                    update_job_status(job["id"], "skipped")
                    st.toast(f"Skipped {job['company']}", icon="⏭️")
                    st.rerun()
            with c2:
                if st.button("🔖 Save", use_container_width=True):
                    update_job_status(job["id"], "saved")
                    st.toast(f"Saved {job['title']}!", icon="🔖")
                    st.rerun()
            with c3:
                if st.button("✅ Applied", type="primary", use_container_width=True):
                    update_job_status(job["id"], "applied")
                    st.toast(f"Applied to {job['company']}! 🚀", icon="✅")
                    st.rerun()
            with c4:
                st.download_button(
                    label="📥 Letter PDF",
                    data=pdf_bytes,
                    file_name=f"Cover_Letter_{safe_company}.pdf",
                    mime="application/pdf",
                    use_container_width=True,
                )
            with c5:
                st.link_button("🔗 Posting", job.get("apply_url") or "#", use_container_width=True)

# ==========================================
# TAB 2: APPLICATIONS CRM + INTERVIEW PREP
# ==========================================
with tab_tracker:
    if df.empty:
        st.info("No tracked jobs yet.")
    else:
        status_filter = st.multiselect(
            "Filter by stage",
            ["saved", "applied", "interview", "offer", "rejected", "skipped"],
            default=["saved", "applied", "interview", "offer"],
        )
        tdf = df[df["status"].isin(status_filter)].copy()
        if tdf.empty:
            st.write("No jobs in the selected stages yet.")
        else:
            tdf["follow_up"] = tdf.apply(
                lambda r: "⏰ Follow up now (7+ days)" if (r["status"] == "applied" and r["days_old"] >= 7) else "—",
                axis=1,
            )
            st.dataframe(
                tdf[["fit_score", "status", "follow_up", "title", "company", "location", "source_platform", "apply_url"]],
                use_container_width=True,
                hide_index=True,
                column_config={
                    "apply_url": st.column_config.LinkColumn("Link", display_text="Open"),
                    "fit_score": st.column_config.ProgressColumn("Fit %", min_value=0, max_value=100, format="%d%%"),
                    "follow_up": st.column_config.TextColumn("Reminder"),
                },
            )

            st.markdown("<div class='section-title'>Quick Stage Update & Interview Prep</div>", unsafe_allow_html=True)
            col_a, col_b, col_c = st.columns([3, 2, 1])
            with col_a:
                options = {f"{r['title']} — {r['company']}": r["id"] for _, r in tdf.iterrows()}
                selected_label = st.selectbox("Select application", list(options.keys()), label_visibility="collapsed")
            with col_b:
                new_stage = st.selectbox("Move to", ["saved", "applied", "interview", "offer", "rejected"], label_visibility="collapsed")
            with col_c:
                if st.button("Update", use_container_width=True):
                    update_job_status(options[selected_label], new_stage)
                    st.toast(f"Moved to {new_stage}!", icon="📋")
                    st.rerun()

            selected_id = options[selected_label]
            selected_row = tdf[tdf["id"] == selected_id].iloc[0]

            with st.expander(f"🎯 Interview Prep & Notes — {selected_row['company']}", expanded=True):
                p1, p2 = st.columns(2)
                with p1:
                    st.markdown("**Tailored Practice Questions:**")
                    for q in build_interview_questions(selected_row["title"], selected_row["matched_skills"]):
                        st.markdown(f"- {q}")
                with p2:
                    int_date = st.date_input("Interview Date (session note)", value=datetime.date.today(), key=f"dt_{selected_id}")
                    recruiter_notes = st.text_area(
                        "Recruiter / Follow-Up Notes (local scratchpad)",
                        placeholder=f"e.g. Sent LinkedIn note to hiring manager for {selected_row['title']}...",
                        height=110,
                        key=f"notes_{selected_id}",
                    )
                    if recruiter_notes:
                        st.caption(f"Draft saved in session for interview on {int_date.strftime('%b %d, %Y')}.")

# ==========================================
# TAB 3: INSIGHTS & LINKEDIN BUILD-IN-PUBLIC
# ==========================================
with tab_insights:
    if df.empty:
        st.info("Add or sync jobs to unlock analytics.")
    else:
        col_left, col_right = st.columns(2)

        with col_left:
            st.markdown("<div class='section-title'>Application Funnel</div>", unsafe_allow_html=True)
            stage_counts = {
                "New": int((df["status"] == "new").sum()),
                "Saved": int((df["status"] == "saved").sum()),
                "Applied": int(df["status"].isin(["applied", "interview", "offer"]).sum()),
                "Interview": int(df["status"].isin(["interview", "offer"]).sum()),
                "Offer": int((df["status"] == "offer").sum()),
            }
            fig_funnel = go.Figure(go.Funnel(
                y=list(stage_counts.keys()),
                x=list(stage_counts.values()),
                marker={"color": ["#38bdf8", "#818cf8", "#14b8a6", "#f59e0b", "#10b981"]},
            ))
            fig_funnel.update_layout(margin=dict(l=10, r=10, t=10, b=10), paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)", font_color="#e2e8f0", height=300)
            st.plotly_chart(fig_funnel, use_container_width=True)

        with col_right:
            st.markdown("<div class='section-title'>Top Requested Skills</div>", unsafe_allow_html=True)
            skill_counts = {}
            for skills in df["matched_skills"]:
                for s in skills:
                    skill_counts[s] = skill_counts.get(s, 0) + 1
            if skill_counts:
                sdf = pd.DataFrame(list(skill_counts.items()), columns=["Skill", "Count"]).sort_values("Count", ascending=True)
                fig_skills = px.bar(sdf, x="Count", y="Skill", orientation="h", color_discrete_sequence=["#14b8a6"])
                fig_skills.update_layout(margin=dict(l=10, r=10, t=10, b=10), paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)", font_color="#e2e8f0", height=300)
                st.plotly_chart(fig_skills, use_container_width=True)
            else:
                st.caption("Skill tags will appear as jobs sync.")

        st.markdown("<div class='section-title'>Jobs by Source Feed</div>", unsafe_allow_html=True)
        src_df = df["source_platform"].value_counts().reset_index()
        src_df.columns = ["Source", "Jobs"]
        fig_src = px.bar(src_df, x="Source", y="Jobs", color_discrete_sequence=["#f43f5e"])
        fig_src.update_layout(margin=dict(l=10, r=10, t=10, b=10), paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)", font_color="#e2e8f0", height=260)
        st.plotly_chart(fig_src, use_container_width=True)

        st.divider()
        st.markdown("<div class='section-title'>📣 LinkedIn 'Build in Public' Post & Screenshot Checklist</div>", unsafe_allow_html=True)
        top_skill = max(skill_counts, key=skill_counts.get) if skill_counts else "SQL"
        top_skill_pct = (skill_counts.get(top_skill, 0) / len(df) * 100) if skill_counts else 0
        post_text = (
            f"Instead of endlessly refreshing job boards, I built my own data pipeline to hunt for junior analyst roles 🚀\n\n"
            f"Meet Analyst Launchpad — automated with Python, Supabase (PostgreSQL), GitHub Actions, Plotly & Streamlit.\n\n"
            f"What it's pulled so far:\n"
            f"• {len(df)} junior/entry-level analyst postings across {df['source_platform'].nunique()} automated feeds (Adzuna, Greenhouse, Lever, Ashby & more)\n"
            f"• {top_skill} shows up in {top_skill_pct:.0f}% of live descriptions\n"
            f"• {no_deg_count} postings included explicit 'no-degree / equivalent experience' signals\n\n"
            f"It scores every role against my stack, generates a tailored cover letter PDF in one click, and tracks my application funnel.\n\n"
            f"If you're hiring a hungry junior analyst who loves turning messy data into clean tools, let's connect! Portfolio on Kaggle: {CANDIDATE_KAGGLE}\n\n"
            f"#DataAnalytics #SQL #Python #Streamlit #BuildInPublic #EntryLevelJobs"
        )
        st.text_area("Copy & paste straight to LinkedIn:", post_text, height=230)
        st.markdown(
            "**3 Screenshots to Attach:**\n"
            "1. **Swipe Deck** showing the Top KPI Ribbon + a high-scoring job card.\n"
            "2. **Insights Tab** showing the Plotly Application Funnel & Top Requested Skills bar chart.\n"
            "3. **GitHub Actions** showing your green twice-daily `Daily Job Sync` run."
        )

# ==========================================
# TAB 4: ADD EXTERNAL JOB
# ==========================================
with tab_add:
    st.markdown("<div class='section-title'>Log an External Job (Indeed, LinkedIn, Referral)</div>", unsafe_allow_html=True)
    with st.form("add_external_form", clear_on_submit=True):
        c1, c2 = st.columns(2)
        with c1:
            ex_title = st.text_input("Job Title *")
            ex_company = st.text_input("Company *")
            ex_loc = st.text_input("Location", value="Remote")
        with c2:
            ex_url = st.text_input("Job Posting URL *")
            ex_source = st.selectbox("Source", ["Indeed", "LinkedIn", "Company Site", "Referral", "Other"])
            ex_status = st.selectbox("Initial Status", ["applied", "saved", "interview"])
        ex_desc = st.text_area("Notes / Description (optional)", height=120)
        submitted = st.form_submit_button("💾 Save to Tracker", type="primary")
        if submitted:
            if not (ex_title and ex_company and ex_url):
                st.warning("Title, Company, and URL are required.")
            else:
                dedup_key = hashlib.sha256(f"{ex_title}|{ex_company}|{ex_url}".encode()).hexdigest()[:24]
                supabase.table("jobs").upsert({
                    "dedup_key": dedup_key,
                    "title": ex_title.strip(),
                    "company": ex_company.strip(),
                    "location": ex_loc.strip(),
                    "apply_url": ex_url.strip(),
                    "description": ex_desc.strip(),
                    "source_platform": ex_source,
                    "status": ex_status,
                    "matched_skills": [],
                    "work_flags": [],
                    "created_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
                }, on_conflict="dedup_key").execute()
                load_jobs.clear()
                st.toast(f"Added {ex_title} at {ex_company}!", icon="✅")
