import base64
import csv
import datetime
import io
import json
import re
import sqlite3
from fpdf import FPDF
from pypdf import PdfReader
import streamlit as st
import streamlit.components.v1 as components
from supabase import create_client

st.set_page_config(page_title="Analyst Launchpad", page_icon="📊", layout="centered")

supabase = create_client(st.secrets["SUPABASE_URL"], st.secrets["SUPABASE_PUBLISHABLE_KEY"])

SKILL_CHECKS = {
    "SQL": r"\bsql\b",
    "BigQuery": r"\bbigquery\b",
    "MySQL": r"\bmysql\b",
    "PostgreSQL": r"\bpostgres(?:ql)?\b",
    "Python": r"\bpython\b",
    "pandas": r"\bpandas\b",
    "Tableau": r"\btableau\b",
    "Power BI": r"\bpower\s*bi\b",
    "Excel": r"\b(?:excel|spreadsheets?|google\s*sheets)\b",
    "ETL / Pipelines": r"\b(?:etl|data\s*pipelines?|ingestion|data\s*warehouse)\b",
    "APIs": r"\b(?:apis?|rest\s*api|json)\b",
    "Data QA / Privacy": r"\b(?:data\s*quality|qa|reconcil|pii|privacy|compliance)\b",
    "KPI / Reporting": r"\b(?:kpis?|dashboards?|reporting|variance)\b",
}

FLAG_CHECKS = {
    "Contractor / 1099": r"\b(?:contractor|1099|independent\s+contractor|c2c|corp[-\s]to[-\s]corp)\b",
    "Travel Required": r"\b(?:travel\s+(?:is\s+)?required|traveling\s+in|onsite\s+projects|up\s+to\s+\d+%\s+travel)\b",
    "Hybrid": r"\bhybrid\b",
    "Part-Time": r"\bpart[-\s]?time\b",
}

RESUME_BULLET_BANK = [
    {
        "category": "Data Engineering & Automation",
        "project": "Automated Job & Market Data Pipeline (Analyst Launchpad)",
        "tags": {"python", "postgresql", "sql", "etl / pipelines", "apis", "data qa / privacy"},
        "bullet": "Engineered an end-to-end automated ETL pipeline using Python, GitHub Actions, and PostgreSQL (Supabase) to ingest, clean, and normalize daily market records from 10+ REST APIs and RSS feeds.",
    },
    {
        "category": "Data Engineering & Automation",
        "project": "Automated Job & Market Data Pipeline (Analyst Launchpad)",
        "tags": {"python", "sql", "data qa / privacy", "etl / pipelines"},
        "bullet": "Implemented regex schema validation, HTML sanitization, and 24-character SHA-256 hash deduplication to eliminate duplicate records and enforce strict data quality rules.",
    },
    {
        "category": "Risk, Finance & Compliance",
        "project": "Credit Risk & Loan Default Exploratory Analysis",
        "tags": {"sql", "bigquery", "tableau", "kpi / reporting", "data qa / privacy"},
        "bullet": "Queried and segmented borrower loan records in Google BigQuery to evaluate default rates across credit grades, debt-to-income (DTI) brackets, interest rate tiers, and loan intent categories.",
    },
    {
        "category": "Risk, Finance & Compliance",
        "project": "Credit Risk & Loan Default Exploratory Analysis",
        "tags": {"tableau", "sql", "bigquery", "kpi / reporting"},
        "bullet": "Identified high-risk borrower segments and delinquency drivers, building an interactive Tableau dashboard to visualize risk exposure and support data-driven underwriting thresholds.",
    },
    {
        "category": "Product & Behavioral Analytics",
        "project": "Chicago Divvy Bikeshare Behavioral Analysis",
        "tags": {"sql", "bigquery", "excel", "tableau", "data qa / privacy"},
        "bullet": "Cleaned, standardized, and merged 12 monthly trip datasets totaling 4.68M+ rides using Google Sheets and BigQuery SQL, removing null coordinates, test entries, and duration anomalies.",
    },
    {
        "category": "Product & Behavioral Analytics",
        "project": "Chicago Divvy Bikeshare Behavioral Analysis",
        "tags": {"tableau", "sql", "kpi / reporting"},
        "bullet": "Uncovered behavioral differences between casual riders and annual members—including a 51% longer average trip duration and an 86% weekend ride surge—to design targeted conversion recommendations.",
    },
    {
        "category": "Retail, Pricing & Margin Analysis",
        "project": "Retail Profitability & Discount Impact Analysis (Superstore)",
        "tags": {"sql", "python", "pandas", "tableau", "kpi / reporting", "excel"},
        "bullet": "Analyzed multi-year regional sales, profit margins, and discounting tiers using Python (pandas) and SQL to isolate negative-margin product sub-categories and state-level revenue leakage.",
    },
    {
        "category": "Compliance, Auditing & Operations",
        "project": "Correctional Officer | CoreCivic",
        "tags": {"data qa / privacy", "kpi / reporting"},
        "bullet": "Conduct daily institutional security audits, compliance inspections, and multi-shift accountability counts with 100% documentation accuracy to maintain strict regulatory compliance.",
    },
    {
        "category": "Compliance, Auditing & Operations",
        "project": "Correctional Officer | CoreCivic",
        "tags": {"data qa / privacy", "kpi / reporting"},
        "bullet": "Analyze behavioral patterns, incident logs, and operational anomalies across 12- to 16-hour shifts to proactively mitigate risk and author audit-ready compliance reports safeguarding PII.",
    },
    {
        "category": "Inventory & Cost Control",
        "project": "Line Cook & Kitchen Operations | Tucson, AZ",
        "tags": {"excel", "kpi / reporting", "data qa / privacy"},
        "bullet": "Tracked daily prep par levels, FIFO inventory rotation, and portioning metrics to reduce food spoilage, flag par-level variances early, and protect kitchen gross profit margins.",
    },
]


def compute_skills_and_flags(job: dict) -> tuple[list[str], list[str]]:
    skills = job.get("matched_skills") or []
    flags = job.get("work_flags") or []
    if skills and isinstance(skills, list):
        return skills, flags if isinstance(flags, list) else []

    text = f"{job.get('title', '')} {job.get('description', '')}"
    computed_skills = [k for k, pat in SKILL_CHECKS.items() if re.search(pat, text, re.IGNORECASE)]
    computed_flags = [k for k, pat in FLAG_CHECKS.items() if re.search(pat, text, re.IGNORECASE)]
    return computed_skills, computed_flags


def extract_resume_profile(uploaded_file) -> dict:
    reader = PdfReader(uploaded_file)
    full_text = "\n".join(page.extract_text() or "" for page in reader.pages)
    skills = [k for k, pat in SKILL_CHECKS.items() if re.search(pat, full_text, re.IGNORECASE)]
    domain_terms = set(
        re.findall(
            r"\b(aml|fraud|risk|compliance|credit|underwriting|audit|pii|etl|pipeline|dashboard|kpi|inventory|margin|bilingual|spanish)\b",
            full_text.lower(),
        )
    )
    return {
        "raw_text": full_text,
        "skills": skills,
        "domain_terms": domain_terms,
    }


def score_job_against_resume(job: dict, resume_profile: dict | None) -> tuple[int, list[str]]:
    job_skills, _ = compute_skills_and_flags(job)
    if not resume_profile:
        base_pct = min(98, max(55, 50 + len(job_skills) * 8))
        return base_pct, job_skills

    res_skills = set(resume_profile["skills"])
    overlap_skills = [s for s in job_skills if s in res_skills]
    job_text = f"{job.get('title', '')} {job.get('description', '')}".lower()
    job_domains = set(
        re.findall(
            r"\b(aml|fraud|risk|compliance|credit|underwriting|audit|pii|etl|pipeline|dashboard|kpi|inventory|margin|bilingual|spanish)\b",
            job_text,
        )
    )
    domain_overlap = len(resume_profile["domain_terms"] & job_domains)

    if job_skills:
        skill_ratio = len(overlap_skills) / len(job_skills)
        score = int(round(45 + skill_ratio * 42 + min(12, domain_overlap * 4)))
    else:
        score = int(round(58 + min(25, domain_overlap * 6)))

    return min(99, max(45, score)), (overlap_skills or job_skills)


def generate_cover_letter(job: dict) -> str:
    today_str = datetime.date.today().strftime("%B %d, %Y")
    title = job.get("title") or "Junior Data Analyst"
    company = job.get("company") or "Hiring Team"
    skills, _ = compute_skills_and_flags(job)
    top_skills = ", ".join(skills[:5]) if skills else "SQL, Python (pandas), Excel, and Tableau"

    return f"""Christopher Tautimez Cordova
Tucson, AZ
(520) 475-8221 • christophertucson@gmail.com • https://www.linkedin.com/in/christopher-tautimez

{today_str}

Hiring Manager
{company}

Re: Application for {title}

Dear Hiring Manager,

I am excited to apply for the {title} position at {company}. With hands-on experience in {top_skills}, automated data ingestion pipelines, and high-accountability operational data review, I enjoy turning complex, messy datasets into accurate, actionable reporting that teams can rely on.

In my recent analytics and data engineering work, I have focused on measurable data accuracy and practical problem-solving:
• SQL & Exploratory Data Analysis: Built end-to-end SQL (BigQuery and MySQL) and Tableau projects—including a 12-month Chicago Divvy bikeshare analysis and a Credit Risk exploratory analysis—unifying multi-file datasets, uncovering behavioral trends, and delivering clear KPI dashboards.
• Automated Pipelines & Data Quality: Engineered a production Python, GitHub Actions, and PostgreSQL (Supabase) ingestion pipeline that pulls structured records from 10+ REST APIs and RSS feeds, normalizes HTML/text schemas, enforces SHA-256 deduplication, and logs daily sync integrity.
• Compliance, Privacy & Operational Discipline: Working full-time in a demanding correctional environment has trained me to handle sensitive records under strict privacy and security standards, investigate anomalies methodically, and communicate clear findings under pressure.

Having earned my Google Data Analytics Certificate while balancing 12- to 16-hour shifts, I bring strong self-direction, rapid tool adaptability, and attention to detail. Thank you for your time and consideration—I welcome the opportunity to discuss how I can contribute to {company}.

Sincerely,

Christopher Tautimez Cordova"""


def build_tailored_kit(title: str, company: str, jd_text: str) -> dict:
    combined = f"{title} {jd_text}".lower()
    detected_skills = [k for k, pat in SKILL_CHECKS.items() if re.search(pat, combined, re.IGNORECASE)]
    skill_set = {s.lower() for s in detected_skills}

    is_risk_aml = bool(re.search(r"\b(aml|fraud|risk|compliance|credit|kyc|sar|underwriting|audit)\b", combined))
    is_ops_supply = bool(re.search(r"\b(operations|supply\s*chain|logistics|inventory|workforce|capacity)\b", combined))
    is_bi_report = bool(re.search(r"\b(tableau|power\s*bi|dashboard|kpi|reporting|business\s*intelligence)\b", combined))

    if is_risk_aml:
        focus_label = "Risk, Fraud & Compliance Analytics"
        summary = (
            f"Detail-oriented {title} and Google Data Analytics Certificate graduate with hands-on experience in "
            f"SQL (BigQuery, MySQL, PostgreSQL), Python (pandas), and Tableau, specializing in risk segmentation, "
            f"anomaly investigation, and regulatory compliance auditing. Proven track record of 100% documentation "
            f"accuracy and strict PII protection in high-accountability environments. Bilingual (English/Spanish)."
        )
    elif is_ops_supply:
        focus_label = "Operations, Inventory & Margin Analytics"
        summary = (
            f"Analytical {title} and Google Data Analytics Certificate graduate skilled in SQL, Python (pandas), "
            f"Excel, and Tableau with hands-on operational background in inventory variance tracking, workflow "
            f"optimization, and root-cause reporting. Proven ability to clean multi-million-row datasets and build "
            f"automated reporting pipelines that eliminate bottlenecks and protect margins. Bilingual (English/Spanish)."
        )
    elif is_bi_report:
        focus_label = "Business Intelligence & KPI Reporting"
        summary = (
            f"Detail-oriented {title} and Google Data Analytics Certificate graduate with practical expertise in "
            f"SQL (BigQuery, MySQL, PostgreSQL), Tableau, Excel/Google Sheets, and Python. Experienced in unifying "
            f"multi-source datasets, automating ETL pipelines, and building executive KPI dashboards that translate "
            f"raw operational and financial data into clear business decisions. Bilingual (English/Spanish)."
        )
    else:
        focus_label = "Core Data & SQL Analytics"
        summary = (
            f"Detail-oriented {title} and Google Data Analytics Certificate graduate with hands-on experience in "
            f"SQL (BigQuery, MySQL, PostgreSQL), Python (pandas, NumPy), Tableau, and Excel/Google Sheets. Proven "
            f"track record of 100% documentation accuracy, automated ETL pipeline development, and cleaning "
            f"multi-million-row datasets to deliver actionable insights. Bilingual (English/Spanish)."
        )

    scored_bullets = []
    for item in RESUME_BULLET_BANK:
        overlap = len(item["tags"] & skill_set)
        if is_risk_aml and "Risk" in item["category"]:
            overlap += 3
        if is_risk_aml and "Compliance" in item["category"]:
            overlap += 2
        if is_ops_supply and ("Inventory" in item["category"] or "Retail" in item["category"]):
            overlap += 3
        if is_bi_report and ("Behavioral" in item["category"] or "Retail" in item["category"]):
            overlap += 2
        scored_bullets.append((overlap, item))

    scored_bullets.sort(key=lambda x: x[0], reverse=True)
    top_bullets = [b[1] for b in scored_bullets[:6]]

    star_stories = [
        {
            "prompt": "Tell me about a time you identified an anomaly or prevented an operational/compliance failure.",
            "star": (
                "• Situation: During 12- to 16-hour institutional shifts at CoreCivic, accurate headcounts, movement logs, and compliance audits are critical to facility safety and regulatory standards.\n"
                "• Task: Ensure 100% documentation accuracy across daily inspections while spotting behavioral or procedural anomalies early.\n"
                "• Action: Cross-checked shift logs against physical audit checkpoints, standardized how incident details were recorded under tight deadlines, and escalated early behavioral pattern shifts.\n"
                "• Result: Maintained a 100% audit-accuracy record with zero compliance deficiencies—the exact investigative rigor I bring to data QA, fraud/AML triage, and anomaly reporting."
            ),
        },
        {
            "prompt": "Walk me through a messy dataset you cleaned and turned into an actionable business recommendation.",
            "star": (
                "• Situation: Analyzed 12 monthly Chicago Divvy bikeshare files totaling over 4.68 million rides to understand how casual riders differed from annual members.\n"
                "• Task: Merge inconsistent monthly schemas and isolate actionable behavioral drivers for a membership conversion strategy.\n"
                "• Action: Cleaned and unified all 12 tables in BigQuery SQL and Google Sheets, filtering out null coordinates, test stations, and negative/zero-second trip anomalies before segmenting ride duration and day-of-week patterns in Tableau.\n"
                "• Result: Discovered casual riders averaged 51% longer trips and surged 86% on weekends, backing a targeted weekend-pass-to-annual-membership campaign."
            ),
        },
        {
            "prompt": "How have you used automation or technical tools to solve a real workflow problem?",
            "star": (
                "• Situation: Manually searching multiple job boards for entry-level data roles without a 4-year degree requirement was repetitive and prone to duplicate listings.\n"
                "• Task: Build an automated daily ingestion and filtering system tailored to exact salary, location, and skill criteria.\n"
                "• Action: Built a Python + GitHub Actions + PostgreSQL (Supabase) pipeline pulling from 10+ REST APIs/RSS feeds with regex validation and 24-character SHA-256 deduplication, paired with a mobile Streamlit dashboard.\n"
                "• Result: Automated daily collection, eliminated duplicate entries, and created a live tracking and SQL practice environment."
            ),
        },
    ]

    tech_questions = [
        "How do you deduplicate records in SQL when two rows share the same ID but have different timestamps? (Use `ROW_NUMBER() OVER (PARTITION BY id ORDER BY updated_at DESC)` in a CTE and filter `WHERE rn = 1`.)",
        "What is the difference between `WHERE` and `HAVING`? (`WHERE` filters individual rows before aggregation; `HAVING` filters grouped results after `GROUP BY`.)",
        "How do you handle `NULL` values when calculating averages or conversion rates in SQL? (Use `COALESCE(col, 0)` when missing means zero, or `COUNT(col)` vs `COUNT(*)` intentionally so nulls don't skew denominators.)",
    ]
    if is_risk_aml:
        tech_questions.append(
            "How would you write a SQL query to flag structuring or rapid-velocity transactions? (Use a window function like `SUM(amount) OVER (PARTITION BY account_id ORDER BY tx_time RANGE BETWEEN INTERVAL '24' HOUR PRECEDING AND CURRENT ROW)` and filter near-threshold clusters.)"
        )
    if "Python" in detected_skills or "pandas" in detected_skills:
        tech_questions.append(
            "In Python `pandas`, how do you inspect and clean missing values and duplicates? (`df.isna().sum()`, `df.drop_duplicates(subset=[...])`, `pd.to_numeric(..., errors='coerce')`, and `fillna()`.)"
        )

    return {
        "focus_label": focus_label,
        "detected_skills": detected_skills,
        "summary": summary,
        "top_bullets": top_bullets,
        "star_stories": star_stories,
        "tech_questions": tech_questions,
    }

def sanitize_pdf_text(text: str) -> str:
    replacements = {
        "•": "-",
        "—": "-",
        "–": "-",
        "’": "'",
        "‘": "'",
        "“": '"',
        "”": '"',
        "…": "...",
    }
    for k, v in replacements.items():
        text = text.replace(k, v)
    return text.encode("latin-1", "replace").decode("latin-1")


def generate_tailored_resume_pdf(title: str, company: str, kit: dict) -> bytes:
    pdf = FPDF(format="Letter")
    pdf.set_margins(15, 13, 15)
    pdf.set_auto_page_break(auto=True, margin=13)
    pdf.add_page()

    usable_w = pdf.w - pdf.l_margin - pdf.r_margin

    def write_line(h: float, text: str, style: str = "", size: float = 9.2):
        pdf.set_x(pdf.l_margin)
        pdf.set_font("Helvetica", style, size)
        pdf.multi_cell(usable_w, h, sanitize_pdf_text(text))

    pdf.set_x(pdf.l_margin)
    pdf.set_font("Helvetica", "B", 16)
    pdf.cell(usable_w, 7, "CHRISTOPHER TAUTIMEZ CORDOVA", ln=True, align="C")

    pdf.set_x(pdf.l_margin)
    pdf.set_font("Helvetica", "", 9.5)
    pdf.cell(usable_w, 5, "Tucson, AZ  |  (520) 475-8221  |  christophertucson@gmail.com", ln=True, align="C")

    pdf.set_x(pdf.l_margin)
    pdf.set_text_color(15, 82, 186)
    pdf.cell(
        usable_w,
        5,
        "linkedin.com/in/christopher-tautimez   |   kaggle.com/christophertautimez",
        ln=True,
        align="C",
        link="https://www.kaggle.com/christophertautimez",
    )
    pdf.set_text_color(0, 0, 0)
    pdf.ln(2)

    def section_header(label: str):
        pdf.set_x(pdf.l_margin)
        pdf.set_font("Helvetica", "B", 10.5)
        pdf.set_text_color(20, 40, 75)
        pdf.cell(usable_w, 6, label, ln=True)
        y = pdf.get_y()
        pdf.set_draw_color(180, 190, 205)
        pdf.line(pdf.l_margin, y, pdf.w - pdf.r_margin, y)
        pdf.ln(1.5)
        pdf.set_text_color(0, 0, 0)

    section_header("PROFESSIONAL SUMMARY")
    write_line(4.5, kit["summary"], size=9.5)
    pdf.ln(2)

    section_header("TECHNICAL SKILLS")
    matched_str = ", ".join(kit["detected_skills"]) if kit["detected_skills"] else "SQL, Python, Tableau, Excel"
    skill_lines = [
        f"Role-Matched Stack: {matched_str}",
        "Querying & Databases: SQL, Google BigQuery, MySQL, PostgreSQL (Supabase), SQLite, CTEs, Window Functions",
        "Programming & Automation: Python (pandas, NumPy, Requests), REST APIs, JSON/XML Parsing, GitHub Actions, Streamlit",
        "BI, Spreadsheets & Compliance: Tableau, Excel (Pivot Tables, XLOOKUP, Power Query), Google Sheets, Data QA, PII Privacy",
        "Languages: English (Native), Spanish (Native / Full Professional Proficiency)",
    ]
    for line in skill_lines:
        write_line(4.3, f"- {line}")
    pdf.ln(2)

    section_header("DATA ANALYTICS & ENGINEERING PROJECTS")
    project_bullets: dict[str, list[str]] = {}
    for b in kit["top_bullets"]:
        if "CoreCivic" in b["project"] or "Line Cook" in b["project"]:
            continue
        project_bullets.setdefault(b["project"], []).append(b["bullet"])

    fallback_projects = {
        "Automated Job & Market Data Pipeline (Analyst Launchpad)": [
            "Engineered an end-to-end automated ETL pipeline using Python, GitHub Actions, and PostgreSQL (Supabase) to ingest, clean, and normalize daily market records from 10+ REST APIs and RSS feeds."
        ],
        "Credit Risk & Loan Default Exploratory Analysis": [
            "Queried and segmented borrower loan records in Google BigQuery to evaluate default rates across credit grades, debt-to-income (DTI) brackets, and loan intent categories, visualizing risk in Tableau."
        ],
        "Chicago Divvy Bikeshare Behavioral Analysis": [
            "Cleaned, standardized, and merged 12 monthly trip datasets totaling 4.68M+ rides using Google Sheets and BigQuery SQL, uncovering a 51% longer trip duration and 86% weekend surge among casual riders."
        ],
    }
    for proj_name, bullets in fallback_projects.items():
        if len(project_bullets) < 3 and proj_name not in project_bullets:
            project_bullets[proj_name] = bullets

    for proj_name, bullets in list(project_bullets.items())[:3]:
        write_line(4.8, proj_name, style="B", size=9.6)
        for blt in bullets:
            write_line(4.3, f"- {blt}")
        pdf.ln(1)

    section_header("PROFESSIONAL EXPERIENCE")
    experiences = [
        (
            "Correctional Officer | CoreCivic - Eloy, AZ | 08/2025 - Present",
            [
                "Conduct daily institutional security audits, compliance inspections, and multi-shift accountability counts with 100% documentation accuracy to maintain strict regulatory compliance.",
                "Analyze behavioral patterns, incident logs, and operational anomalies across 12- to 16-hour shifts to proactively mitigate risk and author audit-ready compliance reports safeguarding PII.",
            ],
        ),
        (
            "Line Cook & Kitchen Operations | Cafe A La C'Art & Tucson Restaurants - Tucson, AZ | 08/2020 - 07/2025",
            [
                "Tracked daily prep par levels, FIFO inventory rotation, and portioning metrics to reduce food spoilage, flag par-level variances early, and protect kitchen gross profit margins.",
                "Optimized station workflows and ticket execution sequence during peak rushes while maintaining 100% health and safety compliance.",
            ],
        ),
    ]
    for role_header, exp_bullets in experiences:
        write_line(4.8, role_header, style="B", size=9.6)
        for blt in exp_bullets:
            write_line(4.3, f"- {blt}")
        pdf.ln(1)

    section_header("EDUCATION & CERTIFICATIONS")
    write_line(4.6, "Google Data Analytics Professional Certificate | Coursera | Completed Dec 2026", style="B", size=9.5)
    write_line(4.4, "- SQL data extraction, R/Python data cleaning, spreadsheet modeling, statistical analysis, and Tableau storytelling.")
    write_line(4.6, "Tableau Desktop Specialist Coursework | Coursera | 2026", style="B", size=9.5)

    return bytes(pdf.output())


def render_swipe_deck(supabase_url: str, supabase_key: str, jobs: list):
    enriched_jobs = []
    for j in jobs:
        skills, flags = compute_skills_and_flags(j)
        override_skills = j.get("_override_skills")
        override_pct = j.get("_override_match_pct")
        final_skills = override_skills if override_skills is not None else skills
        match_pct = override_pct if override_pct is not None else min(98, max(55, 50 + len(skills) * 8))
        copy_j = dict(j)
        copy_j["_skills"] = final_skills
        copy_j["_flags"] = flags
        copy_j["_match_pct"] = match_pct
        copy_j["_cover_letter"] = generate_cover_letter(j)
        enriched_jobs.append(copy_j)

    jobs_json = json.dumps(enriched_jobs)
    html_code = f"""
    <!DOCTYPE html>
    <html>
    <head>
    <meta name="viewport" content="width=device-width, initial-scale=1.0, user-scalable=no">
    <style>
      * {{ box-sizing: border-box; font-family: -apple-system, BlinkMacSystemFont, sans-serif; }}
      body {{ margin: 0; padding: 6px; background: transparent; color: #f8fafc; overflow-x: hidden; }}
      .deck-wrapper {{ max-width: 460px; margin: 0 auto; position: relative; min-height: 540px; }}
      .card {{
        background: linear-gradient(160deg, #1e293b 0%, #0f172a 100%);
        border: 1px solid #334155;
        border-radius: 20px;
        padding: 20px;
        min-height: 430px;
        display: flex;
        flex-direction: column;
        justify-content: space-between;
        box-shadow: 0 14px 30px rgba(0,0,0,0.45);
        touch-action: pan-y;
        user-select: none;
        transition: transform 0.25s ease, opacity 0.25s ease;
        position: relative;
      }}
      .card.dragging {{ transition: none; }}
      .badge-row {{ display: flex; gap: 6px; flex-wrap: wrap; margin-bottom: 10px; }}
      .badge {{
        background: rgba(56, 189, 248, 0.15);
        color: #38bdf8;
        border: 1px solid rgba(56, 189, 248, 0.35);
        padding: 3px 9px;
        border-radius: 999px;
        font-size: 11.5px;
        font-weight: 600;
      }}
      .badge.green {{
        background: rgba(34, 197, 94, 0.16);
        color: #4ade80;
        border-color: rgba(34, 197, 94, 0.4);
      }}
      .badge.amber {{
        background: rgba(251, 191, 36, 0.16);
        color: #fbbf24;
        border-color: rgba(251, 191, 36, 0.4);
      }}
      .badge.red {{
        background: rgba(248, 113, 113, 0.18);
        color: #fca5a5;
        border-color: rgba(248, 113, 113, 0.45);
      }}
      h2 {{ margin: 0 0 5px 0; font-size: 21px; line-height: 1.25; color: #ffffff; }}
      .company {{ font-size: 14.5px; color: #94a3b8; margin-bottom: 10px; font-weight: 500; }}
      .salary {{ font-size: 19px; font-weight: 700; color: #4ade80; margin-bottom: 10px; }}
      .skills-line {{ font-size: 12.5px; color: #7dd3fc; margin-bottom: 10px; font-weight: 600; }}
      .desc {{ font-size: 13.5px; line-height: 1.48; color: #cbd5e1; max-height: 145px; overflow-y: auto; }}
      .stamp {{
        position: absolute; top: 20px; padding: 6px 14px; border-radius: 10px;
        font-size: 22px; font-weight: 800; letter-spacing: 1px; opacity: 0; pointer-events: none;
      }}
      .stamp.nope {{ right: 18px; color: #f87171; border: 3px solid #f87171; transform: rotate(12deg); }}
      .stamp.apply {{ left: 18px; color: #4ade80; border: 3px solid #4ade80; transform: rotate(-12deg); }}
      .controls {{ display: flex; justify-content: center; gap: 22px; margin-top: 16px; }}
      .btn-circle {{
        width: 60px; height: 60px; border-radius: 50%; border: none; font-size: 25px;
        cursor: pointer; display: flex; align-items: center; justify-content: center;
        box-shadow: 0 6px 16px rgba(0,0,0,0.35);
      }}
      .btn-nope {{ background: #1e293b; color: #f87171; border: 2px solid #f87171; }}
      .btn-info {{ background: #1e293b; color: #4ade80; border: 2px solid #4ade80; }}
      .counter {{ text-align: center; color: #64748b; font-size: 12.5px; margin-top: 10px; }}
      .detail-actions {{ display: flex; flex-direction: column; gap: 9px; margin-top: 14px; }}
      .action-btn {{
        display: block; width: 100%; text-align: center; padding: 12px; border-radius: 12px;
        font-weight: 700; font-size: 14.5px; text-decoration: none; border: none; cursor: pointer;
      }}
      .primary {{ background: #22c55e; color: #052e16; }}
      .secondary {{ background: #38bdf8; color: #082f49; }}
      .purple {{ background: #c084fc; color: #2e1065; }}
      .danger {{ background: rgba(248, 113, 113, 0.18); color: #f87171; border: 1px solid #f87171; }}
      .ghost {{ background: #334155; color: #e2e8f0; }}
      .cl-box {{
        width: 100%; height: 140px; background: #0b1120; color: #e2e8f0;
        border: 1px solid #475569; border-radius: 10px; padding: 10px; font-size: 12px;
        margin-top: 8px; font-family: inherit;
      }}
    </style>
    </head>
    <body>
      <div class="deck-wrapper" id="app"></div>
      <script>
        const SUPABASE_URL = {json.dumps(supabase_url)};
        const SUPABASE_KEY = {json.dumps(supabase_key)};
        let jobs = {jobs_json};
        let index = 0;
        let detailMode = false;
        let showCoverLetter = false;

        async function updateJob(jobId, payload) {{
          try {{
            await fetch(`${{SUPABASE_URL}}/rest/v1/jobs?id=eq.${{jobId}}`, {{
              method: "PATCH",
              headers: {{
                "apikey": SUPABASE_KEY,
                "Authorization": `Bearer ${{SUPABASE_KEY}}`,
                "Content-Type": "application/json",
                "Prefer": "return=minimal"
              }},
              body: JSON.stringify(payload)
            }});
          }} catch (e) {{
            console.error("Update failed:", e);
          }}
        }}

        function copyCoverLetter() {{
          const box = document.getElementById("cl-text");
          if (!box) return;
          box.select();
          navigator.clipboard.writeText(box.value);
          const btn = document.getElementById("copy-cl-btn");
          if (btn) btn.innerText = "✅ Copied Cover Letter!";
        }}

        function render() {{
          const root = document.getElementById("app");
          if (index >= jobs.length) {{
            root.innerHTML = `
              <div class="card" style="justify-content:center; text-align:center;">
                <h2>All Caught Up!</h2>
                <p class="company">You've swiped through all matching listings for this filter. Check back after the next daily sync.</p>
              </div>`;
            return;
          }}

          const job = jobs[index];
          const salMin = Number(job.salary_min || 47000).toLocaleString();
          const salMax = Number(job.salary_max || job.salary_min || 47000).toLocaleString();
          const expLabel = job.experience_required || "0–1 Yr Filter";
          const skills = job._skills || [];
          const flags = job._flags || [];
          const matchPct = job._match_pct || 70;
          const desc = (job.description || "Tap 'Open Job Posting' below to view full responsibilities.").replace(/<[^>]*>?/gm, "");

          const flagBadges = flags.map(f => `<span class="badge red">⚠️ ${{f}}</span>`).join("");
          const skillsText = skills.length ? `Matched Stack: ${{skills.join(" • ")}}` : "Core Analyst Match";

          if (detailMode) {{
            const clSection = showCoverLetter
              ? `<textarea class="cl-box" id="cl-text">${{job._cover_letter}}</textarea>
                 <button class="action-btn secondary" id="copy-cl-btn" onclick="copyCoverLetter()">📋 Copy Cover Letter to Clipboard</button>`
              : `<button class="action-btn purple" onclick="toggleCL()">✍️ Draft Tailored Cover Letter</button>`;

            root.innerHTML = `
              <div class="card" id="card">
                <div class="stamp nope" id="stamp-nope">PASS</div>
                <div>
                  <div class="badge-row">
                    <span class="badge green">${{matchPct}}% Fit</span>
                    <span class="badge amber">Exp: ${{expLabel}}</span>
                    <span class="badge">${{job.location || "Remote"}}</span>
                    ${{flagBadges}}
                  </div>
                  <h2>${{job.title}}</h2>
                  <div class="company">${{job.company}}</div>
                  <div class="salary">$${{salMin}} – $${{salMax}} / yr</div>
                  <div class="skills-line">${{skillsText}}</div>
                  <div class="desc" style="max-height: 115px;">${{desc}}</div>
                </div>
                <div class="detail-actions">
                  <a class="action-btn primary" href="${{job.apply_url}}" target="_blank" rel="noopener">Open Job Posting & Apply ↗</a>
                  ${{clSection}}
                  <button class="action-btn secondary" onclick="markApplied()">✅ Mark as Applied & Next</button>
                  <button class="action-btn danger" onclick="swipeLeft()">✕ Discard & Next</button>
                  <button class="action-btn ghost" onclick="closeDetails()">← Back to Front</button>
                </div>
              </div>`;
            attachSwipeHandlers(true);
            return;
          }}

          root.innerHTML = `
            <div class="card" id="card">
              <div class="stamp nope" id="stamp-nope">PASS</div>
              <div class="stamp apply" id="stamp-apply">DETAILS</div>
              <div>
                <div class="badge-row">
                  <span class="badge green">${{matchPct}}% Fit</span>
                  <span class="badge amber">Exp: ${{expLabel}}</span>
                  <span class="badge">${{job.location || "Remote"}}</span>
                  <span class="badge">${{job.source_platform || "Feed"}}</span>
                  ${{flagBadges}}
                </div>
                <h2>${{job.title}}</h2>
                <div class="company">${{job.company}}</div>
                <div class="salary">$${{salMin}} – $${{salMax}} / yr</div>
                <div class="skills-line">${{skillsText}}</div>
                <div class="desc">${{desc}}</div>
              </div>
              <div class="counter">Swipe left to pass • Swipe right to apply & draft cover letter (${{index + 1}} of ${{jobs.length}})</div>
            </div>
            <div class="controls">
              <button class="btn-circle btn-nope" onclick="swipeLeft()" aria-label="Discard">✕</button>
              <button class="btn-circle btn-info" onclick="swipeRight()" aria-label="Details and Apply">★</button>
            </div>`;

          attachSwipeHandlers(false);
        }}

        function toggleCL() {{
          showCoverLetter = true;
          render();
        }}

        function swipeLeft() {{
          const card = document.getElementById("card");
          if (card) card.style.transform = "translateX(-140%) rotate(-18deg)";
          const job = jobs[index];
          updateJob(job.id, {{ status: "dismissed" }});
          setTimeout(() => {{ index++; detailMode = false; showCoverLetter = false; render(); }}, 200);
        }}

        function swipeRight() {{
          const card = document.getElementById("card");
          if (card) card.style.transform = "translateX(140%) rotate(18deg)";
          setTimeout(() => {{ detailMode = true; showCoverLetter = false; render(); }}, 200);
        }}

        function markApplied() {{
          const job = jobs[index];
          updateJob(job.id, {{
            status: "applied",
            stage: "Applied",
            applied_at: new Date().toISOString()
          }});
          index++;
          detailMode = false;
          showCoverLetter = false;
          render();
        }}

        function closeDetails() {{
          detailMode = false;
          showCoverLetter = false;
          render();
        }}

        function attachSwipeHandlers(isDetail) {{
          const card = document.getElementById("card");
          const nopeStamp = document.getElementById("stamp-nope");
          const applyStamp = document.getElementById("stamp-apply");
          let startX = 0, currentX = 0, dragging = false;

          card.addEventListener("touchstart", (e) => {{
            startX = e.touches[0].clientX;
            dragging = true;
            card.classList.add("dragging");
          }}, {{ passive: true }});

          card.addEventListener("touchmove", (e) => {{
            if (!dragging) return;
            currentX = e.touches[0].clientX - startX;
            card.style.transform = `translateX(${{currentX}}px) rotate(${{currentX * 0.05}}deg)`;
            if (nopeStamp) nopeStamp.style.opacity = currentX < -30 ? Math.min(1, (-currentX - 30) / 80) : 0;
            if (applyStamp) applyStamp.style.opacity = currentX > 30 ? Math.min(1, (currentX - 30) / 80) : 0;
          }}, {{ passive: true }});

          card.addEventListener("touchend", () => {{
            if (!dragging) return;
            dragging = false;
            card.classList.remove("dragging");
            if (currentX < -95) {{
              swipeLeft();
            }} else if (!isDetail && currentX > 95) {{
              swipeRight();
            }} else {{
              card.style.transform = "";
              if (nopeStamp) nopeStamp.style.opacity = 0;
              if (applyStamp) applyStamp.style.opacity = 0;
            }}
            currentX = 0;
          }});
        }}

        render();
      </script>
    </body>
    </html>
    """
    components.html(html_code, height=620)

def run_sqlite_drill(csv_text: str, user_sql: str):
    conn = sqlite3.connect(":memory:")
    cur = conn.cursor()
    reader = csv.reader(io.StringIO(csv_text.strip()))
    rows = list(reader)
    if len(rows) < 2:
        raise ValueError("Dataset CSV is empty.")
    headers = [re.sub(r"[^a-zA-Z0-9_]", "_", h.strip()) for h in rows[0]]
    data_rows = rows[1:]

    col_defs = []
    for idx, col in enumerate(headers):
        sample_vals = [r[idx] for r in data_rows if idx < len(r) and r[idx] != ""]
        is_num = all(re.match(r"^-?\d+(\.\d+)?$", v.strip()) for v in sample_vals) if sample_vals else False
        col_defs.append(f'"{col}" {"REAL" if is_num else "TEXT"}')

    cur.execute(f"CREATE TABLE drill_data ({', '.join(col_defs)});")
    placeholders = ", ".join(["?"] * len(headers))
    typed_rows = []
    for r in data_rows:
        row_vals = []
        for idx in range(len(headers)):
            val = r[idx].strip() if idx < len(r) else ""
            if re.match(r"^-?\d+$", val):
                row_vals.append(int(val))
            elif re.match(r"^-?\d+\.\d+$", val):
                row_vals.append(float(val))
            else:
                row_vals.append(val)
        typed_rows.append(row_vals)

    cur.executemany(f"INSERT INTO drill_data VALUES ({placeholders});", typed_rows)
    conn.commit()

    clean_sql = user_sql.strip().rstrip(";")
    if not clean_sql.lower().startswith(("select", "with")):
        raise ValueError("Only SELECT or WITH queries are allowed in the sandbox.")

    cur.execute(clean_sql)
    result_cols = [desc[0] for desc in cur.description] if cur.description else []
    result_rows = cur.fetchall()
    conn.close()
    return [dict(zip(result_cols, r)) for r in result_rows]


st.title("📊 Analyst Launchpad")
tab1, tab2, tab3, tab4 = st.tabs(["💼 Swipe Jobs", "🛠️ Daily Drill", "✅ Applied", "🎯 Tailor & Prep"])

with tab1:
    c1, c2 = st.columns([2, 1])
    with c1:
        loc_filter = st.radio("Location", ["All", "Remote", "Tucson"], horizontal=True)
    with c2:
        fresh_only = st.toggle("Last 3 Days", value=False)
    w2_only = st.toggle("Hide Contractor / 1099 Roles", value=False)

    uploaded_resume = st.file_uploader(
        "📄 Upload Resume PDF to Rank & Filter Matching Jobs",
        type=["pdf"],
        key="resume_matcher_pdf",
    )
    resume_profile = None
    strong_match_only = False
    if uploaded_resume is not None:
        try:
            resume_profile = extract_resume_profile(uploaded_resume)
            st.caption(
                f"Detected Resume Stack: {', '.join(resume_profile['skills']) or 'Core Analytics'}"
            )
            strong_match_only = st.toggle("Strong Resume Match Only (70%+ Fit)", value=True)
        except Exception as pdf_err:
            st.warning(f"Could not read PDF text: {pdf_err}")

    res = (
        supabase.table("jobs")
        .select("*")
        .eq("status", "new")
        .order("created_at", desc=True)
        .limit(80)
        .execute()
    )
    jobs = res.data or []

    if loc_filter != "All":
        jobs = [j for j in jobs if loc_filter.lower() in (j.get("location") or "").lower()]

    if fresh_only:
        cutoff = datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(days=3)
        filtered_fresh = []
        for j in jobs:
            try:
                created_dt = datetime.datetime.fromisoformat((j.get("created_at") or "").replace("Z", "+00:00"))
                if created_dt >= cutoff:
                    filtered_fresh.append(j)
            except Exception:
                filtered_fresh.append(j)
        jobs = filtered_fresh

    if w2_only:
        jobs = [
            j
            for j in jobs
            if "Contractor / 1099" not in compute_skills_and_flags(j)[1]
        ]

    scored_jobs = []
    for j in jobs:
        fit_pct, matched_list = score_job_against_resume(j, resume_profile)
        if strong_match_only and fit_pct < 70:
            continue
        j_copy = dict(j)
        j_copy["_override_match_pct"] = fit_pct
        j_copy["_override_skills"] = matched_list
        scored_jobs.append(j_copy)

    if resume_profile:
        scored_jobs.sort(key=lambda x: x["_override_match_pct"], reverse=True)
    jobs = scored_jobs

    if not jobs:
        st.info("No matching unreviewed jobs for these filters. Try widening your filter or check back after the next sync.")
    else:
        render_swipe_deck(
            st.secrets["SUPABASE_URL"],
            st.secrets["SUPABASE_PUBLISHABLE_KEY"],
            jobs,
        )

with tab2:
    all_drills_res = (
        supabase.table("daily_drills")
        .select("drill_date, completed")
        .order("drill_date", desc=True)
        .limit(30)
        .execute()
    )
    drills_list = all_drills_res.data or []
    streak = 0
    for idx, d in enumerate(drills_list):
        if d.get("completed"):
            streak += 1
        elif idx == 0:
            # Don't reset the streak to 0 just because today's drill isn't done yet
            continue
        else:
            break

    drill_res = supabase.table("daily_drills").select("*").order("drill_date", desc=True).limit(1).execute()
    if drill_res.data:
        drill = drill_res.data[0]
        top_cols = st.columns([2, 1])
        with top_cols[0]:
            st.badge(drill["tool_focus"])
        with top_cols[1]:
            st.markdown(f"**🔥 Streak: {streak} day{'s' if streak != 1 else ''}**")

        st.subheader(drill["scenario_title"])
        st.write(drill["business_question"])

        if drill.get("dataset_csv"):
            with st.expander("📋 Preview `drill_data` Table & Download CSV", expanded=True):
                preview_rows = list(csv.DictReader(io.StringIO(drill["dataset_csv"].strip())))
                st.dataframe(preview_rows, use_container_width=True, hide_index=True)
                st.download_button(
                    "📥 Download Practice CSV",
                    data=drill["dataset_csv"],
                    file_name=f"drill_{drill['drill_date']}.csv",
                    mime="text/csv",
                    use_container_width=True,
                )

            st.markdown("**💻 Live SQL Sandbox (`table: drill_data`)**")
            default_query = "SELECT *\nFROM drill_data\nLIMIT 10;"
            user_sql = st.text_area("Write your SQL query:", value=default_query, height=130, key="sql_sandbox")
            if st.button("▶️ Run Query", type="primary", use_container_width=True):
                try:
                    out_rows = run_sqlite_drill(drill["dataset_csv"], user_sql)
                    if out_rows:
                        st.dataframe(out_rows, use_container_width=True, hide_index=True)
                    else:
                        st.info("Query executed successfully (0 rows returned).")
                except Exception as err:
                    st.error(f"SQL Error: {err}")

        with st.expander("💡 Need a hint?"):
            st.write(drill.get("hints", ""))

        if drill.get("expected_sql"):
            with st.expander("✅ Reference Solution"):
                st.code(drill["expected_sql"], language="sql")

        done = st.checkbox("Mark today's drill complete", value=drill["completed"])
        if done != drill["completed"]:
            supabase.table("daily_drills").update({"completed": done}).eq("id", drill["id"]).execute()
            st.rerun()
    else:
        st.info("No drill loaded yet for today.")

with tab3:
    applied_res = (
        supabase.table("jobs")
        .select("*")
        .eq("status", "applied")
        .order("created_at", desc=True)
        .execute()
    )
    applied_jobs = applied_res.data or []
    stages = ["Applied", "Screening", "Interviewing", "Offer", "Rejected"]

    if not applied_jobs:
        st.info("Jobs you swipe right on and mark as applied will appear here.")
    else:
        active_count = sum(1 for j in applied_jobs if (j.get("stage") or "Applied") != "Rejected")
        interview_count = sum(1 for j in applied_jobs if (j.get("stage") or "") in ("Screening", "Interviewing", "Offer"))
        m1, m2, m3 = st.columns(3)
        m1.metric("Total Applied", len(applied_jobs))
        m2.metric("Active Pipeline", active_count)
        m3.metric("Interviews / Offers", interview_count)

        now_utc = datetime.datetime.now(datetime.timezone.utc)
        for job in applied_jobs:
            current_stage = job.get("stage") if job.get("stage") in stages else "Applied"
            applied_stamp = job.get("applied_at") or job.get("created_at")
            needs_followup = False
            days_ago = 0
            if applied_stamp:
                try:
                    dt = datetime.datetime.fromisoformat(applied_stamp.replace("Z", "+00:00"))
                    days_ago = max(0, (now_utc - dt).days)
                    if current_stage == "Applied" and days_ago >= 7:
                        needs_followup = True
                except Exception:
                    pass

            with st.container(border=True):
                header_text = f"{job['title']} — {job['company']}"
                if needs_followup:
                    st.warning(f"⏰ Follow Up Today ({days_ago}d since applying)")
                st.subheader(header_text)
                st.caption(f"{job.get('location', 'Remote')} • Applied {days_ago}d ago • Stage: **{current_stage}**")

                s_col, l_col = st.columns([1, 1])
                with s_col:
                    new_stage = st.selectbox(
                        "Pipeline Stage",
                        stages,
                        index=stages.index(current_stage),
                        key=f"stage_{job['id']}",
                    )
                with l_col:
                    st.write("")
                    st.write("")
                    st.link_button("View Posting ↗", job["apply_url"], use_container_width=True)

                note_val = st.text_input(
                    "Recruiter / Interview Notes",
                    value=job.get("notes") or "",
                    placeholder="e.g. Phone screen Friday 10am with Sarah...",
                    key=f"note_{job['id']}",
                )

                if new_stage != current_stage or note_val != (job.get("notes") or ""):
                    if st.button("💾 Save Update", key=f"save_{job['id']}", use_container_width=True):
                        supabase.table("jobs").update(
                            {"stage": new_stage, "notes": note_val}
                        ).eq("id", job["id"]).execute()
                        st.rerun()

                with st.expander("✍️ View / Copy Tailored Cover Letter"):
                    st.text_area(
                        "Cover Letter",
                        value=generate_cover_letter(job),
                        height=220,
                        key=f"cl_{job['id']}",
                    )

with tab4:
    st.subheader("🎯 Dynamic Resume Matcher & Interview Prep")
    source_mode = st.radio(
        "Target Job Source",
        ["Pick from Saved / New Jobs", "Paste Any Job Description"],
        horizontal=True,
    )

    target_title = "Junior Data Analyst"
    target_company = "Target Company"
    target_jd = ""

    if source_mode == "Pick from Saved / New Jobs":
        all_jobs_res = (
            supabase.table("jobs")
            .select("id, title, company, description, status")
            .in_("status", ["new", "applied"])
            .order("created_at", desc=True)
            .limit(80)
            .execute()
        )
        job_choices = all_jobs_res.data or []
        if not job_choices:
            st.info("No saved or new jobs found yet. Switch to 'Paste Any Job Description' or run a sync.")
        else:
            labels = [
                f"{'✅' if j.get('status') == 'applied' else '🆕'} {j['title']} — {j['company']}"
                for j in job_choices
            ]
            picked_idx = st.selectbox("Select Job", range(len(labels)), format_func=lambda i: labels[i])
            chosen_job = job_choices[picked_idx]
            target_title = chosen_job.get("title") or target_title
            target_company = chosen_job.get("company") or target_company
            target_jd = chosen_job.get("description") or ""
    else:
        c_title, c_comp = st.columns(2)
        with c_title:
            target_title = st.text_input("Job Title", value="Junior Data Analyst")
        with c_comp:
            target_company = st.text_input("Company", value="")
        target_jd = st.text_area("Paste Job Description", height=160, placeholder="Paste responsibilities and requirements here...")

    if target_jd.strip():
        kit = build_tailored_kit(target_title, target_company, target_jd)
        st.success(f"**Detected Track:** {kit['focus_label']}")

        safe_company = re.sub(r"[^A-Za-z0-9]+", "_", target_company or "Tailored").strip("_")
        pdf_filename = f"Christopher_Tautimez_Cordova_Resume_{safe_company}.pdf"
        pdf_bytes = generate_tailored_resume_pdf(target_title, target_company, kit)
        b64_pdf = base64.b64encode(pdf_bytes).decode("utf-8")

        st.markdown(
            f"""
            <div style="display:flex; gap:10px; margin: 10px 0;">
              <a href="data:application/pdf;base64,{b64_pdf}" download="{pdf_filename}"
                 style="flex:1; text-align:center; background:#22c55e; color:#052e16; padding:12px;
                        border-radius:10px; font-weight:700; text-decoration:none;">
                📥 Save PDF to Files
              </a>
              <a href="data:application/pdf;base64,{b64_pdf}" target="_blank" rel="noopener"
                 style="flex:1; text-align:center; background:#38bdf8; color:#082f49; padding:12px;
                        border-radius:10px; font-weight:700; text-decoration:none;">
                👁️ Preview in New Tab ↗
              </a>
            </div>
            """,
            unsafe_allow_html=True,
        )

        if kit["detected_skills"]:
            st.markdown("**🔑 Matched ATS Keywords:** " + " • ".join(f"`{s}`" for s in kit["detected_skills"]))

        st.markdown("### 1. Tailored Professional Summary")
        st.text_area("Copy Summary into Resume:", value=kit["summary"], height=120, key="tailored_summary_box")

        st.markdown("### 2. Top Ranked Resume Bullets for This Role")
        formatted_bullets = "\n".join(f"• {b['bullet']}" for b in kit["top_bullets"])
        for b in kit["top_bullets"]:
            st.markdown(f"- **[{b['project']}]** {b['bullet']}")
        st.text_area("Copy Top 6 Bullets:", value=formatted_bullets, height=170, key="tailored_bullets_box")

        st.markdown("### 3. Role-Specific Interview Prep")
        with st.expander("🗣️ Behavioral STAR Stories (Anchored in Your Experience)", expanded=True):
            for st_item in kit["star_stories"]:
                st.markdown(f"**Q: {st_item['prompt']}**")
                st.text(st_item["star"])
                st.divider()

        with st.expander("💻 Likely Technical & SQL Questions"):
            for tq in kit["tech_questions"]:
                st.markdown(f"- {tq}")
    else:
        st.caption("Select a job above or paste a job description to generate tailored bullets, a custom PDF resume, and interview prep.")
