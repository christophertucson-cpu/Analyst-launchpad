import base64
from collections import Counter
import csv
import datetime
import html
import io
import json
import os
import re
import sqlite3
from fpdf import FPDF
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from pypdf import PdfReader
import streamlit as st
import streamlit.components.v1 as components
from supabase import create_client

st.set_page_config(page_title="Analyst Launchpad", page_icon="📊", layout="centered")

NL = chr(10)

st.markdown(
    """
    <style>
    /* --- 1. Base iOS Dark Canvas, Ambient Glow & Typography --- */
    .stApp {
        background:
            radial-gradient(circle at 12% 10%, rgba(56, 189, 248, 0.14) 0%, transparent 42%),
            radial-gradient(circle at 88% 82%, rgba(34, 197, 94, 0.11) 0%, transparent 45%),
            radial-gradient(circle at 50% 0%, #172033 0%, #090d16 55%, #05070c 100%) !important;
        background-attachment: fixed;
        color: #f8fafc;
        font-family: -apple-system, BlinkMacSystemFont, "SF Pro Display", "SF Pro Text", sans-serif;
    }

    /* --- 2. Hide Streamlit Chrome for Native Full-Screen Feel --- */
    header[data-testid="stHeader"],
    footer,
    #MainMenu {
        visibility: hidden;
        height: 0;
    }
    .block-container {
        padding-top: 1.4rem !important;
        padding-bottom: 6.5rem !important;
    }

    /* --- 2b. Top KPI Ribbon (Glass Cards) --- */
    .kpi-grid {
        display: grid;
        grid-template-columns: repeat(4, 1fr);
        gap: 10px;
        margin: 4px 0 14px 0;
    }
    .kpi-card {
        background: rgba(255, 255, 255, 0.06);
        backdrop-filter: blur(18px) saturate(150%);
        -webkit-backdrop-filter: blur(18px) saturate(150%);
        border: 1px solid rgba(255, 255, 255, 0.13);
        border-radius: 18px;
        padding: 12px 10px;
        text-align: center;
        box-shadow: 0 8px 22px rgba(0, 0, 0, 0.28), inset 0 1px 0 rgba(255, 255, 255, 0.14);
    }
    .kpi-label {
        color: #94a3b8;
        font-size: 10.5px;
        font-weight: 700;
        text-transform: uppercase;
        letter-spacing: 0.45px;
        margin-bottom: 3px;
    }
    .kpi-value {
        color: #ffffff;
        font-size: 1.35rem;
        font-weight: 800;
        line-height: 1.1;
    }

    /* --- 3. Natural iPhone Frosted Bubble Buttons & Cards --- */
    div.stButton > button,
    div.stDownloadButton > button,
    div.stLinkButton > a {
        border-radius: 999px !important;
        background: rgba(255, 255, 255, 0.08) !important;
        backdrop-filter: blur(18px) saturate(160%);
        -webkit-backdrop-filter: blur(18px) saturate(160%);
        border: 1px solid rgba(255, 255, 255, 0.16) !important;
        color: #f8fafc !important;
        font-weight: 600 !important;
        box-shadow: 0 6px 18px rgba(0, 0, 0, 0.28), inset 0 1px 0 rgba(255, 255, 255, 0.18);
        transition: transform 0.22s cubic-bezier(0.34, 1.56, 0.64, 1),
                    background 0.2s ease,
                    box-shadow 0.2s ease !important;
    }
    div.stButton > button:hover,
    div.stDownloadButton > button:hover,
    div.stLinkButton > a:hover {
        background: rgba(255, 255, 255, 0.14) !important;
        transform: translateY(-1px) scale(1.015);
    }
    div.stButton > button:active,
    div.stDownloadButton > button:active,
    div.stLinkButton > a:active {
        transform: scale(0.95, 0.92) !important;
    }
    div.stButton > button[kind="primary"] {
        background: linear-gradient(135deg, rgba(34, 197, 94, 0.92), rgba(16, 185, 129, 0.88)) !important;
        color: #052e16 !important;
        border: 1px solid rgba(134, 239, 172, 0.5) !important;
    }

    div[data-testid="stVerticalBlockBorderWrapper"],
    div[data-testid="stExpander"] {
        border-radius: 22px !important;
        background: rgba(255, 255, 255, 0.05) !important;
        backdrop-filter: blur(18px) saturate(140%);
        -webkit-backdrop-filter: blur(18px) saturate(140%);
        border: 1px solid rgba(255, 255, 255, 0.12) !important;
        box-shadow: 0 10px 28px rgba(0, 0, 0, 0.32), inset 0 1px 0 rgba(255, 255, 255, 0.10);
        overflow: hidden;
    }

    /* --- 4. Sticky Bottom iOS Glass Tab Bar with Tap Pill Glide --- */
    div[data-baseweb="tab-list"] {
        position: fixed !important;
        bottom: 14px !important;
        left: 50% !important;
        transform: translateX(-50%) !important;
        width: calc(100% - 24px) !important;
        max-width: 440px !important;
        z-index: 9999 !important;
        background: rgba(15, 23, 42, 0.72) !important;
        backdrop-filter: blur(24px) saturate(180%) !important;
        -webkit-backdrop-filter: blur(24px) saturate(180%) !important;
        border: 1px solid rgba(255, 255, 255, 0.16) !important;
        border-radius: 999px !important;
        padding: 5px !important;
        gap: 4px !important;
        box-shadow: 0 14px 36px rgba(0, 0, 0, 0.55), inset 0 1px 0 rgba(255, 255, 255, 0.22) !important;
        justify-content: space-between !important;
    }
    button[data-baseweb="tab"] {
        flex: 1 1 0 !important;
        border-radius: 999px !important;
        padding: 9px 6px !important;
        color: #94a3b8 !important;
        font-weight: 600 !important;
        font-size: 12px !important;
        white-space: nowrap !important;
        border: none !important;
        background: transparent !important;
        transition: color 0.25s ease,
                    background 0.28s cubic-bezier(0.22, 1, 0.36, 1),
                    transform 0.22s cubic-bezier(0.34, 1.56, 0.64, 1) !important;
        z-index: 1;
    }
    button[data-baseweb="tab"]:active {
        transform: scale(0.94);
    }
    button[data-baseweb="tab"][aria-selected="true"] {
        background: rgba(255, 255, 255, 0.18) !important;
        color: #ffffff !important;
        box-shadow: 0 4px 12px rgba(0, 0, 0, 0.32), inset 0 1px 0 rgba(255, 255, 255, 0.25);
    }
    div[data-baseweb="tab-highlight"],
    div[data-baseweb="tab-border"] {
        display: none !important;
    }

    /* --- 5. Smooth Slide-Up Fade on Tab Panels --- */
    div[data-baseweb="tab-panel"] {
        animation: iosTabIn 0.28s cubic-bezier(0.22, 1, 0.36, 1);
    }
    @keyframes iosTabIn {
        from { opacity: 0; transform: translateY(8px); }
        to   { opacity: 1; transform: translateY(0); }
    }

    /* --- 6. Toggle Squash Pill --- */
    div[data-testid="stRadio"] > div[role="radiogroup"] {
        display: inline-flex;
        background: rgba(255, 255, 255, 0.07);
        backdrop-filter: blur(18px);
        -webkit-backdrop-filter: blur(18px);
        border: 1px solid rgba(255, 255, 255, 0.12);
        border-radius: 999px;
        padding: 4px;
        gap: 4px;
    }
    div[data-testid="stRadio"] label[data-baseweb="radio"] {
        background: transparent;
        border-radius: 999px;
        padding: 7px 14px;
        margin: 0 !important;
        cursor: pointer;
        transition: background 0.25s ease,
                    transform 0.26s cubic-bezier(0.34, 1.56, 0.64, 1),
                    box-shadow 0.25s ease;
    }
    div[data-testid="stRadio"] label[data-baseweb="radio"] > div:first-child {
        display: none;
    }
    div[data-testid="stRadio"] label[data-baseweb="radio"]:active {
        transform: scaleX(1.08) scaleY(0.84) !important;
    }
    div[data-testid="stRadio"] label[data-baseweb="radio"]:has(input:checked) {
        background: rgba(56, 189, 248, 0.24);
        box-shadow: 0 3px 10px rgba(0, 0, 0, 0.3), inset 0 1px 0 rgba(255, 255, 255, 0.28);
        animation: pillSquash 0.32s cubic-bezier(0.34, 1.56, 0.64, 1);
    }
    div[data-testid="stRadio"] label[data-baseweb="radio"]:has(input:checked) p {
        color: #ffffff !important;
        font-weight: 700 !important;
    }
    @keyframes pillSquash {
        0%   { transform: scaleX(0.90) scaleY(1.08); }
        45%  { transform: scaleX(1.07) scaleY(0.88); }
        75%  { transform: scaleX(0.98) scaleY(1.02); }
        100% { transform: scaleX(1) scaleY(1); }
    }

    /* --- 7. iOS Health-Style Glass Metric Cards --- */
    div[data-testid="stMetric"] {
        background: rgba(255, 255, 255, 0.06);
        backdrop-filter: blur(18px) saturate(150%);
        -webkit-backdrop-filter: blur(18px) saturate(150%);
        border: 1px solid rgba(255, 255, 255, 0.13);
        border-radius: 20px;
        padding: 14px 12px;
        box-shadow: 0 8px 24px rgba(0, 0, 0, 0.28), inset 0 1px 0 rgba(255, 255, 255, 0.14);
        text-align: center;
    }
    div[data-testid="stMetricLabel"] p {
        color: #94a3b8 !important;
        font-size: 12px !important;
        font-weight: 600 !important;
        text-transform: uppercase;
        letter-spacing: 0.4px;
    }
    div[data-testid="stMetricValue"] {
        color: #ffffff !important;
        font-weight: 700 !important;
    }

    /* --- 8. Frosted Inputs, Focus Rings & Minimal Scrollbars --- */
    input, textarea, div[data-baseweb="select"] > div {
        border-radius: 16px !important;
        background: rgba(255, 255, 255, 0.06) !important;
        border: 1px solid rgba(255, 255, 255, 0.12) !important;
        color: #f8fafc !important;
    }
    input:focus, textarea:focus {
        border-color: rgba(56, 189, 248, 0.65) !important;
        box-shadow: 0 0 0 3px rgba(56, 189, 248, 0.18) !important;
        outline: none !important;
    }
    ::-webkit-scrollbar {
        width: 5px;
        height: 5px;
    }
    ::-webkit-scrollbar-thumb {
        background: rgba(255, 255, 255, 0.18);
        border-radius: 999px;
    }
    </style>
    """,
    unsafe_allow_html=True,
)

# --- SAFE SUPABASE KEY LOOKUP ---
SUPABASE_URL = st.secrets["SUPABASE_URL"]
SUPABASE_KEY = (
    st.secrets.get("SUPABASE_PUBLISHABLE_KEY")
    or st.secrets.get("SUPABASE_SECRET_KEY")
    or st.secrets.get("SUPABASE_SERVICE_ROLE_KEY")
    or st.secrets.get("SUPABASE_ANON_KEY")
)
supabase = create_client(SUPABASE_URL, SUPABASE_KEY)


@st.cache_data(ttl=180, show_spinner=False)
def fetch_jobs_by_status(status: str, limit: int = 200) -> list[dict]:
    res = (
        supabase.table("jobs")
        .select("*")
        .eq("status", status)
        .order("created_at", desc=True)
        .limit(limit)
        .execute()
    )
    return res.data or []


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
    "Hybrid": r"\bhybrid\s+(?:work(?:ing|place)?|schedule|role|position|environment|arrangement|policy|office|location)\b",
    "Part-Time": r"\bpart[-\s]?time\b",
    "No-Degree Signal": r"\b(?:equivalent\s+experience|in\s+lieu\s+of\s+(?:a\s+)?degree|degree\s+(?:is\s+)?preferred|no\s+degree\s+required|bootcamp|self[-\s]?taught|certificat(?:e|ion))\b",
}

# --- SMART JOB FILTER PATTERNS ---
US_SIGNAL_RE = re.compile(
    r"(?:\b(?:united\s+states|u\.s\.a?\.?|usa|us\s+remote|remote\s*[-–—(]?\s*us|north\s+america|worldwide|anywhere|global)\b"
    r"|,\s*(?:AL|AK|AZ|AR|CA|CO|CT|DE|FL|GA|HI|ID|IL|IN|IA|KS|KY|LA|ME|MD|MA|MI|MN|MS|MO|MT|NE|NV|NH|NJ|NM|NY|NC|ND|OH|OK|OR|PA|RI|SC|SD|TN|TX|UT|VT|VA|WA|WV|WI|WY|DC)\b"
    r"|\b(?:arizona|tucson|phoenix|maine|portland|california|texas|new\s+york|florida|illinois|washington|colorado|massachusetts|georgia|virginia|ohio|michigan|utah)\b)",
    re.IGNORECASE,
)

NON_US_LOCATION_RE = re.compile(
    r"\b(?:china|shanghai|beijing|shenzhen|hong\s+kong|singapore|taiwan|japan|tokyo|korea|seoul|"
    r"india|bengaluru|bangalore|hyderabad|mumbai|pune|chennai|delhi|noida|gurgaon|"
    r"united\s+kingdom|uk|england|london|manchester|scotland|edinburgh|ireland|dublin|"
    r"europe|eu\b|emea|apac|latam|germany|berlin|munich|frankfurt|hamburg|france|paris|"
    r"netherlands|amsterdam|spain|madrid|barcelona|italy|milan|poland|warsaw|krakow|"
    r"portugal|lisbon|sweden|stockholm|switzerland|zurich|austria|vienna|belgium|brussels|"
    r"canada|toronto|vancouver|montreal|ottawa|calgary|australia|sydney|melbourne|"
    r"new\s+zealand|auckland|mexico|mexico\s+city|brazil|sao\s+paulo|argentina|buenos\s+aires|"
    r"colombia|bogota|philippines|manila|israel|tel\s+aviv|uae|dubai|south\s+africa|nigeria|kenya|pakistan)\b",
    re.IGNORECASE,
)

NON_US_WORK_AUTH_RE = re.compile(
    r"\b(?:right\s+to\s+work\s+in\s+(?:china|hong\s+kong|singapore|the\s+uk|united\s+kingdom|canada|europe|eu|australia|india)|"
    r"must\s+(?:reside|be\s+located|be\s+based)\s+in\s+(?:the\s+uk|united\s+kingdom|canada|europe|eu|germany|india|australia|emea|apac|latam))\b",
    re.IGNORECASE,
)

HYBRID_ONSITE_RE = re.compile(
    r"(?:\bhybrid\s+(?:work(?:ing|place)?|schedule|role|position|environment|arrangement|policy|office|location|setting|opportunity|team)\b"
    r"|\b(?:work(?:ing|place)?\s+(?:model|type|style|arrangement)|location\s+type)\s*[:\-]\s*(?:hybrid|on[-\s]?site|in[-\s]?office)\b"
    r"|\b(?:is|operates\s+(?:on|in)\s+a|follows\s+a)\s+hybrid\b"
    r"|\bhybrid\s*\(\s*\d|\b#li[-\s]?(?:hybrid|onsite)\b"
    r"|\b(?:on[-\s]?site|in[-\s]?office|in[-\s]?person)\s+(?:role|position|work|requirement|required|only|attendance|presence|days?|schedule)\b"
    r"|\b(?:[1-5]|one|two|three|four|five)\s*(?:\+|[-–—to]+\s*[2-5])?\s*days?\s*(?:a|per|/)\s*week\s+(?:in(?:\s+the)?\s+(?:office|hub)|on[-\s]?site|in[-\s]?person)\b"
    r"|\b(?:in(?:\s+the)?\s+(?:office|hub)|on[-\s]?site)\s+(?:at\s+least\s+)?(?:[1-5]|one|two|three|four|five)\s*(?:\+|[-–—to]+\s*[2-5])?\s*days?\s*(?:a|per|/)\s*week\b"
    r"|\b(?:must|required\s+to|expected\s+to)\s+(?:commute|be\s+able\s+to\s+commute|work\s+on[-\s]?site|work\s+in[-\s]?office|report\s+to\s+(?:the\s+)?office)\b"
    r"|\bcommut(?:able|ing)\s+distance\b)",
    re.IGNORECASE,
)

INTERN_OR_PARTTIME_RE = re.compile(
    r"\b(?:intern(?:ship)?|co[-\s]?op|student|apprentice(?:ship)?|fellow(?:ship)?|part[-\s]?time|contract(?:or)?|1099|c2c|temporary|temp|seasonal|freelance|per\s+diem|prn)\b",
    re.IGNORECASE,
)

NON_FULLTIME_DESC_RE = re.compile(
    r"(?:\b(?:employment|job|position)\s+type\s*[:\-]\s*(?:part[-\s]?time|contract(?:or)?|temp(?:orary)?|intern(?:ship)?|freelance|seasonal)\b"
    r"|\bthis\s+is\s+a\s+(?:part[-\s]?time|temporary|seasonal|freelance|contract|1099|paid\s+internship|unpaid\s+internship)\b"
    r"|\b(?:summer|fall|spring|winter)\s+20\d{2}\s+intern(?:ship)?\b"
    r"|\bcurrently\s+enrolled\s+in\s+(?:a|an)\s+(?:undergraduate|bachelor|master|degree|college|university)\b"
    r"|\bpursuing\s+(?:a|an)\s+(?:bachelor|master|b\.?s\.?|b\.?a\.?|degree)\b)",
    re.IGNORECASE,
)

SENIOR_TITLE_RE = re.compile(
    r"\b(senior|sr\.?|lead|principal|staff|manager|director|head\s+of|vp|architect|ii|iii|iv|v|level\s+[2-9])\b",
    re.IGNORECASE,
)

PREFERRED_SECTION_RE = re.compile(
    r"\b(?:preferred\s+qualifications?|nice\s+to\s+have|bonus\s+points?|desired\s+qualifications?|"
    r"what\s+will\s+make\s+you\s+stand\s+out|additional\s+qualifications?|"
    r"while\s+it(?:'s|’s|\s+is)\s+not\s+required|added\s+plus\s+if\s+you)\b",
    re.IGNORECASE,
)

WORD_NUMBERS = {
    "two": 2, "three": 3, "four": 4, "five": 5,
    "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10,
}

EXP_DOMAIN_RE = re.compile(
    r"(?<!for\s)(?<!past\s)(?<!last\s)(?<!over\s)(?<!within\s)(?<!next\s)"
    r"(?:minimum\s+of\s+|at\s+least\s+)?"
    r"(\d{1,2})\s*(?:\+|plus|\s*[-–—to]+\s*\d{1,2})?\s*(?:years?|yrs?)(?:'|’)?\s+"
    r"(?:(?:of|in|as)\s+)?(?:[\w/,-]+\s+){0,5}"
    r"(?:experience|exp\b|analytics|analytical|analysis|data|sql|python|bi\b|business\s+intelligence|"
    r"strategy|operations|finance|financial|reporting|risk|fraud|compliance|product|insights|"
    r"working|building|leading|managing|driving|hands[-\s]?on|relevant|related|professional|industry|role)",
    re.IGNORECASE,
)

EXP_COLON_RE = re.compile(
    r"\bexperience\s*[:\-]\s*(\d{1,2})\s*(?:\+|plus|\s*[-–—to]+\s*\d{1,2})?\s*(?:years?|yrs?)",
    re.IGNORECASE,
)

EXP_WORD_NUM_RE = re.compile(
    r"\b(two|three|four|five|six|seven|eight|nine|ten)\s*(?:\+|or\s+more)?\s*(?:years?|yrs?)\s+"
    r"(?:of\s+|in\s+)(?:[\w/,-]+\s+){0,4}"
    r"(?:experience|analytics|analytical|data|strategy|operations|reporting|finance|risk|compliance|role)",
    re.IGNORECASE,
)

DEGREE_MENTION_RE = re.compile(
    r"\b(?:bachelor(?:'s|s)?(?:\s+degree)?|b\.s\.|b\.a\.|(?:bs|ba)\s+(?:degree|in\b|/\s*(?:bs|ba|ms))|"
    r"4[-\s]?year\s+degree|undergraduate\s+degree|college\s+degree|"
    r"master(?:'s|s)?(?:\s+degree)?|m\.s\.|m\.b\.a\.|ph\.?d\.?)\b",
    re.IGNORECASE,
)

DEGREE_FLEXIBLE_RE = re.compile(
    r"\b(?:preferred|plus|nice\s+to\s+have|desired|ideally|optional|not\s+required|no\s+degree|"
    r"equivalent\s+(?:work\s+|practical\s+|professional\s+)?experience|in\s+lieu\s+of|"
    r"combination\s+of\s+education|or\s+equivalent|bootcamp|certificat(?:e|ion)|self[-\s]?taught|"
    r"associate(?:'s|s)?\s+degree|high\s+school|ged|relevant\s+coursework|portfolio)\b",
    re.IGNORECASE,
)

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

THINKING_SCENARIOS = [
    {
        "category": "Metrics & Diagnosis",
        "prompt": "Your dashboard shows active users are flat this month, but revenue dropped 12%. Walk through the exact steps you would take to diagnose the cause before presenting to stakeholders.",
        "rubric": NL.join([
            "- **Check data integrity first:** Confirm no broken ETL jobs, duplicate rows, or tracking changes.",
            "- **Verify timeframe & baseline:** Is this a sudden drop, seasonality, or a holiday dip?",
            "- **Segment the metric:** Break revenue down by pricing tier, new vs. returning users, product category, and discounts/refunds.",
            "- **Look for business changes:** Recent app releases, promo expirations, or payment processor errors.",
            "- **End with an action:** State what you'd investigate next and who you'd loop in.",
        ]),
    },
    {
        "category": "Stakeholder Alignment",
        "prompt": "Marketing says Q3 revenue was $1.2M, while Finance says it was $1.05M. Both teams are asking you to fix the dashboard before an executive meeting tomorrow. How do you handle this?",
        "rubric": NL.join([
            "- **Clarify definitions immediately:** Marketing often counts gross bookings or pipeline, while Finance counts net recognized revenue (after refunds/discounts).",
            "- **Compare source tables & filters:** Check date fields (order date vs. invoice/settlement date), currency conversions, and test/internal accounts.",
            "- **Reconcile the exact gap:** Quantify the $150K difference line by line rather than picking a side.",
            "- **Document a single source of truth:** Present both numbers clearly with labels so executives understand why they differ, then agree on a standard metric definition going forward.",
        ]),
    },
    {
        "category": "Risk & Fraud Investigation",
        "prompt": "A banking client notices a sudden 40% spike in small transactions ($45–$49) coming from newly created accounts between 2 AM and 4 AM. How would you investigate this?",
        "rubric": NL.join([
            "- **Check if it's real or a system bug:** Verify timestamp/timezone logging and payment gateway retries.",
            "- **Look for velocity & clustering:** Group by IP address, device ID, shipping address, card BIN, and account creation time.",
            "- **Compare against baseline:** Is this linked to a legitimate late-night promotion or referral bonus exploit?",
            "- **Assess immediate risk:** Quantify total dollar exposure and chargeback risk.",
            "- **Recommend containment:** Flag suspicious clusters for manual review or suggest temporary velocity limits.",
        ]),
    },
    {
        "category": "Product & Experimentation",
        "prompt": "Your team launched a redesigned checkout button last Tuesday and conversion went up 6%. The product manager wants to declare victory and roll it out to everyone immediately. What do you check first?",
        "rubric": NL.join([
            "- **Check sample size & statistical significance:** One week may not be enough traffic to rule out random noise.",
            "- **Verify the split & A/B setup:** Were users randomly assigned (50/50), or was the new button only shown to returning users or a specific device type?",
            "- **Check novelty effect & day-of-week:** Compare full-week cycles and see if the lift holds after the first few days.",
            "- **Review guardrail metrics:** Did average order value (AOV), refund rates, or page load times get worse?",
        ]),
    },
    {
        "category": "Data Quality & Ambiguity",
        "prompt": "You are asked to build a customer retention report, but 28% of the `signup_date` values are NULL and another 5% are in the future. What do you do?",
        "rubric": NL.join([
            "- **Do not silently drop 33% of rows:** Dropping them biases retention numbers heavily.",
            "- **Trace the root cause:** Check if nulls came from a specific legacy system, migration, or guest checkout flow.",
            "- **Look for proxy fields:** Can you infer signup date from `first_order_date` or `created_at`?",
            "- **Communicate limitations:** Present the clean cohort report alongside a clear caveat explaining the missing/invalid records and ask engineering to fix the upstream validation.",
        ]),
    },
    {
        "category": "Operations & Inventory",
        "prompt": "A regional retail chain reports that top-selling items are frequently out of stock on weekends, yet warehouse inventory numbers look high. How would you diagnose the mismatch?",
        "rubric": NL.join([
            "- **Separate total vs. location-level stock:** High warehouse totals don't help if stock isn't distributed to the right stores.",
            "- **Check lead times & replenishment schedule:** Are weekend restocks arriving on Monday instead of Friday?",
            "- **Audit phantom inventory:** Compare system counts against physical counts (shrinkage, theft, damaged goods, or unlogged sales).",
            "- **Analyze demand spikes:** Check if weekend sales velocity is outpacing the static reorder point formula.",
        ]),
    },
    {
        "category": "Prioritization",
        "prompt": "Three managers message you at 9 AM: one needs an urgent ad-hoc pull for a 10 AM meeting, one wants a recurring weekly report fixed, and one wants a deep-dive churn analysis by Friday. How do you prioritize?",
        "rubric": NL.join([
            "- **Assess business impact & hard deadlines:** The 10 AM executive meeting pull is time-sensitive and small in scope.",
            "- **Clarify 'urgent' vs. 'important':** Ask brief scoping questions (exact columns, timeframe, and decision it supports).",
            "- **Communicate trade-offs transparently:** Give each manager a realistic delivery time instead of saying yes to everything and missing deadlines.",
            "- **Look for automation:** Fix the recurring weekly report once it stops blocking urgent work so it doesn't stay a manual fire drill.",
        ]),
    },
    {
        "category": "Risk & AML Compliance",
        "prompt": "An alert rule flags 800 potentially suspicious wire transfers per day, but your compliance team can only manually review 120. How would you use data to reduce false positives without missing real risk?",
        "rubric": NL.join([
            "- **Measure precision by rule:** Calculate which specific alert triggers produce the lowest SAR/escalation rate.",
            "- **Segment by customer risk tier:** Separate long-tenured, verified payroll/business accounts from newly opened high-risk profiles.",
            "- **Check threshold clustering:** Look for rigid dollar cutoffs creating noise vs. behavioral deviations from a customer's normal baseline.",
            "- **Propose risk-scored triage:** Rank alerts by composite risk score so analysts review highest-risk cases first, and validate changes with a lookback test.",
        ]),
    },
    {
        "category": "Retail & Pricing",
        "prompt": "Total unit sales increased 18% during a promotional campaign, but overall gross profit fell by 7%. How do you explain this and what should the business do next?",
        "rubric": NL.join([
            "- **Analyze margin vs. volume:** Quantify whether the discount depth wiped out the profit contribution per unit.",
            "- **Check cannibalization:** Did existing customers who would have paid full price just buy at a discount?",
            "- **Segment by SKU and customer type:** Identify which products drove new-customer acquisition vs. pure margin erosion.",
            "- **Recommend adjustments:** Suggest narrower SKU targeting, minimum-spend thresholds, or shorter promo windows.",
        ]),
    },
    {
        "category": "SQL & Data Modeling",
        "prompt": "Your company's `orders` table suddenly doubled in row count overnight after an ETL update, even though total orders placed didn't change. What probably happened and how do you fix it?",
        "rubric": NL.join([
            "- **Inspect join cardinality:** A recent `LEFT JOIN` or `INNER JOIN` may now be matching a one-to-many table (like order items, refunds, or status logs).",
            "- **Check pipeline idempotency:** Did a retry job append duplicate batches instead of upserting/merging on primary key?",
            "- **Verify with `COUNT(*)` vs. `COUNT(DISTINCT order_id)`:** Isolate which date or source system introduced the duplicates.",
            "- **Prevent recurrence:** Add a primary key constraint, deduplication step (`ROW_NUMBER()`), and automated row-count anomaly alert.",
        ]),
    },
]

PANDAS_DRILLS = [
    {
        "topic": "Filtering & Aggregation",
        "title": "High-Value Completed Orders",
        "question": "Filter `df` to rows where `status == 'Completed'`, then compute total `amount` per `customer_id`, sorted descending.",
        "starter": NL.join([
            "import pandas as pd",
            "# df is pre-loaded",
            "result = df[df['status'] == 'Completed'].groupby('customer_id')['amount'].sum()",
            "print(result.sort_values(ascending=False))",
        ]),
        "solution": NL.join([
            "result = (",
            "    df[df['status'] == 'Completed']",
            "    .groupby('customer_id', as_index=False)['amount'].sum()",
            "    .sort_values('amount', ascending=False)",
            ")",
            "print(result)",
        ]),
        "csv": NL.join([
            "order_id,customer_id,status,amount",
            "1,C1,Completed,150",
            "2,C1,Completed,50",
            "3,C2,Cancelled,300",
            "4,C3,Completed,200",
            "5,C4,Completed,100",
        ]),
    },
    {
        "topic": "Null Handling",
        "title": "Clean Missing Discounts",
        "question": "Fill missing values in the `discount` column with `0`, then create a new column `net_price = price - discount`.",
        "starter": NL.join([
            "df['discount'] = df['discount'].fillna(0)",
            "# Add net_price column below",
            "print(df)",
        ]),
        "solution": NL.join([
            "df['discount'] = pd.to_numeric(df['discount'], errors='coerce').fillna(0)",
            "df['net_price'] = df['price'] - df['discount']",
            "print(df)",
        ]),
        "csv": NL.join([
            "item,price,discount",
            "Shirt,40,",
            "Jacket,120,20",
            "Hat,25,",
            "Shoes,90,15",
        ]),
    },
    {
        "topic": "Deduplication",
        "title": "Keep Latest Order Status",
        "question": "Sort `df` by `updated_at` descending and drop duplicate `order_id` rows so only the latest status remains.",
        "starter": NL.join([
            "df_latest = df.sort_values('updated_at', ascending=False)",
            "# Drop duplicates on order_id",
            "print(df_latest)",
        ]),
        "solution": NL.join([
            "df_latest = (",
            "    df.sort_values('updated_at', ascending=False)",
            "    .drop_duplicates(subset=['order_id'], keep='first')",
            ")",
            "print(df_latest)",
        ]),
        "csv": NL.join([
            "order_id,status,updated_at",
            "10,Pending,2026-12-01",
            "10,Shipped,2026-12-02",
            "11,Pending,2026-12-01",
            "11,Cancelled,2026-12-03",
        ]),
    },
    {
        "topic": "AML / Fraud Velocity",
        "title": "Flag Rapid Small Transfers",
        "question": "Filter to `amount < 500`, group by `account_id` and `tx_date`, and show accounts with 3 or more small transfers on the same day.",
        "starter": NL.join([
            "small = df[df['amount'] < 500]",
            "counts = small.groupby(['account_id', 'tx_date']).size().reset_index(name='tx_count')",
            "print(counts[counts['tx_count'] >= 3])",
        ]),
        "solution": NL.join([
            "small = df[df['amount'] < 500]",
            "flagged = (",
            "    small.groupby(['account_id', 'tx_date'], as_index=False)",
            "    .agg(tx_count=('amount', 'count'), total_amt=('amount', 'sum'))",
            "    .query('tx_count >= 3')",
            ")",
            "print(flagged)",
        ]),
        "csv": NL.join([
            "tx_id,account_id,tx_date,amount",
            "1,A1,2026-12-01,450",
            "2,A1,2026-12-01,490",
            "3,A1,2026-12-01,400",
            "4,A2,2026-12-01,1200",
            "5,A2,2026-12-01,300",
        ]),
    },
    {
        "topic": "Credit Risk",
        "title": "Default Rate by Loan Grade",
        "question": "Calculate the percentage default rate (`defaulted.mean() * 100`) grouped by `grade`, rounded to 1 decimal place.",
        "starter": NL.join([
            "rates = df.groupby('grade')['defaulted'].mean() * 100",
            "print(rates.round(1))",
        ]),
        "solution": NL.join([
            "rates = (",
            "    df.groupby('grade', as_index=False)['defaulted'].mean()",
            "    .assign(default_rate_pct=lambda d: (d['defaulted'] * 100).round(1))",
            ")",
            "print(rates[['grade', 'default_rate_pct']])",
        ]),
        "csv": NL.join([
            "loan_id,grade,defaulted",
            "1,A,0",
            "2,A,0",
            "3,B,1",
            "4,B,0",
            "5,C,1",
            "6,C,1",
            "7,C,0",
        ]),
    },
]


def clean_html_text(raw_text: str) -> str:
    if not raw_text:
        return ""
    cleaned = html.unescape(raw_text)
    cleaned = re.sub(r"</?(?:p|div|br|li|h[1-6]|tr)[^>]*>", NL, cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r"<[^>]+>", " ", cleaned)
    cleaned = re.sub(r"[ \t]+", " ", cleaned)
    cleaned = re.sub(NL + r"{2,}", NL, cleaned)
    return cleaned.strip()


def is_us_or_remote_location(job: dict) -> bool:
    loc = (job.get("location") or "").strip()
    desc = clean_html_text(job.get("description") or "")
    if loc and NON_US_LOCATION_RE.search(loc) and not US_SIGNAL_RE.search(loc):
        return False
    if desc and NON_US_WORK_AUTH_RE.search(desc) and not US_SIGNAL_RE.search(loc):
        return False
    return True


def is_fully_remote_job(job: dict) -> bool:
    title = job.get("title") or ""
    loc = job.get("location") or ""
    desc = clean_html_text(job.get("description") or "")
    if re.search(r"\b(?:hybrid|on[-\s]?site|in[-\s]?office|in[-\s]?person)\b", f"{title} {loc}", re.IGNORECASE):
        return False
    if HYBRID_ONSITE_RE.search(desc):
        return False
    return bool(
        re.search(r"\b(?:remote|work\s+from\s+home|wfh|telecommute|anywhere|distributed|virtual)\b", loc, re.IGNORECASE)
        or re.search(r"\b(?:100%\s*remote|fully\s+remote|remote[-\s]?first|remote\s+(?:role|position|opportunity|work|eligible)|work\s+from\s+home)\b", desc, re.IGNORECASE)
    )


def is_fulltime_non_intern_job(job: dict) -> bool:
    title = job.get("title") or ""
    desc = clean_html_text(job.get("description") or "")
    if INTERN_OR_PARTTIME_RE.search(title):
        return False
    if NON_FULLTIME_DESC_RE.search(desc):
        return False
    return True


def parse_experience_requirement(job: dict) -> tuple[int | None, str]:
    """Returns (max_required_min_years_or_None, display_label)."""
    title = job.get("title") or ""
    if SENIOR_TITLE_RE.search(title):
        return 5, "Senior / 5+ Yrs"

    full_desc = clean_html_text(job.get("description") or "")
    required_text = PREFERRED_SECTION_RE.split(full_desc, maxsplit=1)[0]

    found_years: list[int] = []
    for m in EXP_DOMAIN_RE.findall(required_text) + EXP_COLON_RE.findall(required_text):
        val = int(m)
        if val <= 15:
            found_years.append(val)

    for w in EXP_WORD_NUM_RE.findall(required_text):
        found_years.append(WORD_NUMBERS[w.lower()])

    if found_years:
        req_yr = max(found_years)
        if req_yr == 0:
            return 0, "0-1 Yr / Entry"
        if req_yr == 1:
            return 1, "1 Yr"
        return req_yr, f"{req_yr}+ Yrs"

    if re.search(
        r"\b(no\s+experience\s+required|0\s*[-–—to]+\s*1\s*years?|entry[-\s]?level|new\s+grad|trainee)\b",
        f"{title} {required_text}",
        re.IGNORECASE,
    ):
        return 0, "0-1 Yr / Entry"

    if re.search(
        r"\b(junior|jr\.?|associate|analyst\s*i\b|level\s*1|coordinator|assistant|specialist)\b",
        title,
        re.IGNORECASE,
    ):
        return 0, "Entry / Title Match"

    return None, "Exp Unlisted"


def classify_degree_requirement(job: dict) -> tuple[bool, str]:
    """Returns (requires_degree: bool, badge_label: str)."""
    clean = clean_html_text(job.get("description") or "")
    if not clean or not DEGREE_MENTION_RE.search(clean):
        return False, "No Degree Listed"

    required_section = PREFERRED_SECTION_RE.split(clean, maxsplit=1)[0]
    matches = list(DEGREE_MENTION_RE.finditer(required_section))
    if not matches:
        return False, "Degree Preferred Only"

    for m in matches:
        start = max(0, m.start() - 100)
        end = min(len(required_section), m.end() + 150)
        window = required_section[start:end]
        if DEGREE_FLEXIBLE_RE.search(window):
            return False, "No-Degree / Equiv OK"

    return True, "Degree Required"


def extract_salary_from_text(description: str) -> tuple[int | None, int | None, str | None]:
    if not description:
        return None, None, None

    clean = re.sub(r"<[^>]+>", " ", html.unescape(description))
    clean = (
        clean.replace(chr(160), " ")
        .replace("&nbsp;", " ")
        .replace("&ndash;", "-")
        .replace("&mdash;", "-")
    )

    def _to_annual(raw: str) -> int | None:
        s = raw.strip().lower().replace(",", "")
        try:
            if s.endswith("k"):
                return int(round(float(s[:-1]) * 1000))
            return int(round(float(s)))
        except ValueError:
            return None

    annual_range = re.search(
        r"(?:\$|usd\s*\$?)\s*(\d{2,3}(?:,\d{3})+(?:\.\d{2})?|\d{2,3}\s*[kK])"
        r"\s*(?:-|–|—|to)\s*"
        r"(?:\$|usd\s*\$?)?\s*(\d{2,3}(?:,\d{3})+(?:\.\d{2})?|\d{2,3}\s*[kK])",
        clean,
        re.IGNORECASE,
    )
    if annual_range:
        lo = _to_annual(annual_range.group(1))
        hi = _to_annual(annual_range.group(2))
        if lo and hi and 25000 <= min(lo, hi) and max(lo, hi) <= 350000:
            lo, hi = min(lo, hi), max(lo, hi)
            return lo, hi, f"${lo:,.0f} – ${hi:,.0f} / yr"

    hourly_range = re.search(
        r"\$\s*(\d{2,3}(?:\.\d{1,2})?)\s*(?:-|–|—|to)\s*\$?\s*(\d{2,3}(?:\.\d{1,2})?)"
        r"\s*(?:/\s*h(?:ou)?r|per\s+h(?:ou)?r|\bhr\b|\bhourly\b)",
        clean,
        re.IGNORECASE,
    )
    if hourly_range:
        lo_h, hi_h = float(hourly_range.group(1)), float(hourly_range.group(2))
        if 15 <= min(lo_h, hi_h) and max(lo_h, hi_h) <= 150:
            lo_h, hi_h = min(lo_h, hi_h), max(lo_h, hi_h)
            return (
                int(round(lo_h * 2080)),
                int(round(hi_h * 2080)),
                f"${lo_h:g} – ${hi_h:g} / hr (~${int(lo_h * 2080):,}–${int(hi_h * 2080):,}/yr)",
            )

    single_annual = re.search(
        r"(?:salary|compensation|base\s+pay|pay\s+range|starting\s+at|annual\s+pay)[^$]{0,45}"
        r"\$\s*(\d{2,3}(?:,\d{3})+(?:\.\d{2})?|\d{2,3}\s*[kK])",
        clean,
        re.IGNORECASE,
    )
    if single_annual:
        val = _to_annual(single_annual.group(1))
        if val and 25000 <= val <= 350000:
            return val, val, f"~${val:,.0f} / yr"

    single_hourly = re.search(
        r"\$\s*(\d{2,3}(?:\.\d{1,2})?)\s*(?:/\s*h(?:ou)?r|per\s+h(?:ou)?r|\bhourly\b)",
        clean,
        re.IGNORECASE,
    )
    if single_hourly:
        val_h = float(single_hourly.group(1))
        if 15 <= val_h <= 150:
            return int(round(val_h * 2080)), int(round(val_h * 2080)), f"${val_h:g} / hr (~${int(val_h * 2080):,}/yr)"

    return None, None, None


def get_daily_thinking_scenario(drill_date_str: str | None = None) -> dict:
    if drill_date_str:
        try:
            d_obj = datetime.date.fromisoformat(str(drill_date_str)[:10])
        except Exception:
            d_obj = datetime.date.today()
    else:
        d_obj = datetime.date.today()
    return THINKING_SCENARIOS[d_obj.toordinal() % len(THINKING_SCENARIOS)]


def compute_skills_and_flags(job: dict) -> tuple[list[str], list[str]]:
    skills = job.get("matched_skills") or []
    flags = job.get("work_flags") or []
    text = f"{job.get('title', '')} {job.get('description', '')}"
    computed_skills = skills if (skills and isinstance(skills, list)) else [
        k for k, pat in SKILL_CHECKS.items() if re.search(pat, text, re.IGNORECASE)
    ]
    computed_flags = list(flags) if isinstance(flags, list) else []
    for k, pat in FLAG_CHECKS.items():
        if k not in computed_flags and re.search(pat, text, re.IGNORECASE):
            computed_flags.append(k)
    requires_deg, deg_label = classify_degree_requirement(job)
    if not requires_deg and deg_label in ("No-Degree / Equiv OK", "Degree Preferred Only"):
        if "No-Degree Signal" not in computed_flags:
            computed_flags.append("No-Degree Signal")
    if "Stretch Role (II)" not in computed_flags and re.search(r"\bii\b", job.get("title") or "", re.IGNORECASE):
        computed_flags.append("Stretch Role (II)")
    return computed_skills, computed_flags


def extract_resume_profile(uploaded_file) -> dict:
    reader = PdfReader(uploaded_file)
    full_text = NL.join(page.extract_text() or "" for page in reader.pages)
    skills = [k for k, pat in SKILL_CHECKS.items() if re.search(pat, full_text, re.IGNORECASE)]
    domain_terms = set(
        re.findall(
            r"\b(aml|fraud|risk|compliance|credit|underwriting|audit|pii|etl|pipeline|dashboard|kpi|inventory|margin|bilingual|spanish)\b",
            full_text.lower(),
        )
    )
    return {"raw_text": full_text, "skills": skills, "domain_terms": domain_terms}


def score_job_against_resume(job: dict, resume_profile: dict | None) -> tuple[int, list[str]]:
    job_skills, job_flags = compute_skills_and_flags(job)
    no_deg_bonus = 6 if "No-Degree Signal" in job_flags else 0
    if not resume_profile:
        base_pct = min(98, max(55, 50 + len(job_skills) * 8 + no_deg_bonus))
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
        score = int(round(45 + skill_ratio * 42 + min(12, domain_overlap * 4) + no_deg_bonus))
    else:
        score = int(round(58 + min(25, domain_overlap * 6) + no_deg_bonus))

    return min(99, max(45, score)), (overlap_skills or job_skills)


def compute_priority_rank(job: dict, fit_pct: int, min_yrs: int | None, requires_degree: bool) -> float:
    """Pins 0-1 yr + Fully Remote + No-Degree roles to the front without deleting stretch roles."""
    score = float(fit_pct)
    if min_yrs is not None and min_yrs <= 1:
        score += 18
    elif min_yrs == 2:
        score += 6
    if not requires_degree:
        score += 12
    if is_fully_remote_job(job):
        score += 10
    if is_fulltime_non_intern_job(job):
        score += 6
    return score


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


def generate_followup_message(job: dict, days_ago: int) -> str:
    title = job.get("title") or "Junior Data Analyst"
    company = job.get("company") or "your team"
    return f"""Hi Hiring Team,

I hope your week is going well! I applied for the {title} position at {company} about {days_ago} days ago and wanted to briefly follow up to reiterate my strong interest.

I'm particularly excited about bringing my hands-on SQL, Python (pandas), Tableau, and automated data-pipeline experience to {company}. Please let me know if there is any additional information or portfolio work I can share.

Best regards,
Christopher Tautimez Cordova
(520) 475-8221 | christophertucson@gmail.com"""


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
            "star": NL.join([
                "• Situation: During 12- to 16-hour institutional shifts at CoreCivic, accurate headcounts, movement logs, and compliance audits are critical to facility safety and regulatory standards.",
                "• Task: Ensure 100% documentation accuracy across daily inspections while spotting behavioral or procedural anomalies early.",
                "• Action: Cross-checked shift logs against physical audit checkpoints, standardized how incident details were recorded under tight deadlines, and escalated early behavioral pattern shifts.",
                "• Result: Maintained a 100% audit-accuracy record with zero compliance deficiencies—the exact investigative rigor I bring to data QA, fraud/AML triage, and anomaly reporting.",
            ]),
        },
        {
            "prompt": "Walk me through a messy dataset you cleaned and turned into an actionable business recommendation.",
            "star": NL.join([
                "• Situation: Analyzed 12 monthly Chicago Divvy bikeshare files totaling over 4.68 million rides to understand how casual riders differed from annual members.",
                "• Task: Merge inconsistent monthly schemas and isolate actionable behavioral drivers for a membership conversion strategy.",
                "• Action: Cleaned and unified all 12 tables in BigQuery SQL and Google Sheets, filtering out null coordinates, test stations, and negative/zero-second trip anomalies before segmenting ride duration and day-of-week patterns in Tableau.",
                "• Result: Discovered casual riders averaged 51% longer trips and surged 86% on weekends, backing a targeted weekend-pass-to-annual-membership campaign.",
            ]),
        },
        {
            "prompt": "How have you used automation or technical tools to solve a real workflow problem?",
            "star": NL.join([
                "• Situation: Manually searching multiple job boards for entry-level data roles without a 4-year degree requirement was repetitive and prone to duplicate listings.",
                "• Task: Build an automated daily ingestion and filtering system tailored to exact salary, location, and skill criteria.",
                "• Action: Built a Python + GitHub Actions + PostgreSQL (Supabase) pipeline pulling from 10+ REST APIs/RSS feeds with regex validation and 24-character SHA-256 deduplication, paired with a mobile Streamlit dashboard.",
                "• Result: Automated daily collection, eliminated duplicate entries, and created a live tracking and SQL practice environment.",
            ]),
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
        "•": "-", "—": "-", "–": "-",
        "’": "'", "‘": "'", "“": '"', "”": '"', "…": "...",
    }
    for k, v in replacements.items():
        text = text.replace(k, v)
    return text.encode("latin-1", "replace").decode("latin-1")


def _draw_coral_teal_header(pdf: FPDF, title: str):
    CORAL = (232, 93, 63)
    TEAL = (19, 78, 94)
    MUTED = (71, 85, 105)

    pdf.set_fill_color(*CORAL)
    pdf.rect(0, 0, pdf.w, 3.2, "F")
    pdf.set_fill_color(*TEAL)
    pdf.rect(0, 3.2, pdf.w, 1.8, "F")

    pdf.set_xy(14, 10)
    pdf.set_font("Helvetica", "B", 20)
    pdf.set_text_color(*TEAL)
    pdf.cell(pdf.w - 28, 8, "CHRISTOPHER TAUTIMEZ CORDOVA", ln=True)

    pdf.set_x(14)
    pdf.set_font("Helvetica", "B", 9.5)
    pdf.set_text_color(*CORAL)
    pdf.cell(pdf.w - 28, 5, sanitize_pdf_text(f"{title.upper()}  |  ANALYTICS & BI SPECIALIST"), ln=True)

    pdf.set_x(14)
    pdf.set_font("Helvetica", "", 8.2)
    pdf.set_text_color(*MUTED)
    pdf.cell(
        pdf.w - 28,
        4.5,
        sanitize_pdf_text(
            "Tucson, AZ  •  (520) 475-8221  •  christophertucson@gmail.com  •  linkedin.com/in/christopher-tautimez  •  kaggle.com/christophertautimez"
        ),
        ln=True,
    )

    y = pdf.get_y() + 2
    pdf.set_draw_color(*CORAL)
    pdf.set_line_width(0.45)
    pdf.line(14, y, pdf.w - 14, y)
    return y + 4


def generate_tailored_resume_pdf(title: str, company: str, kit: dict) -> bytes:
    pdf = FPDF(format="Letter")
    pdf.set_auto_page_break(auto=False)
    pdf.add_page()

    CORAL = (232, 93, 63)
    CORAL_SOFT = (254, 240, 236)
    TEAL = (19, 78, 94)
    BODY = (30, 41, 59)
    MUTED = (100, 116, 139)
    SIDEBAR_BG = (244, 246, 248)
    LINE = (226, 232, 240)

    content_top = _draw_coral_teal_header(pdf, title)
    sidebar_w = 64
    main_x = sidebar_w + 10
    main_w = pdf.w - main_x - 14

    pdf.set_fill_color(*SIDEBAR_BG)
    pdf.rect(12, content_top - 1, sidebar_w - 8, pdf.h - content_top - 8, "F")

    sx = 16
    sw = sidebar_w - 16
    pdf.set_y(content_top + 3)

    def side_header(label: str):
        pdf.set_x(sx)
        pdf.set_font("Helvetica", "B", 8.8)
        pdf.set_text_color(*TEAL)
        pdf.cell(sw, 5, label, ln=True)
        pdf.ln(0.8)

    side_header("EDUCATION")
    pdf.set_x(sx)
    pdf.set_font("Helvetica", "B", 8.2)
    pdf.set_text_color(*BODY)
    pdf.multi_cell(sw, 3.8, "Google Data Analytics" + NL + "Certificate")
    pdf.set_x(sx)
    pdf.set_font("Helvetica", "", 7.8)
    pdf.set_text_color(*MUTED)
    pdf.cell(sw, 3.8, sanitize_pdf_text("Coursera  •  2026"), ln=True)
    pdf.ln(4)

    side_header("TECHNICAL SKILLS")
    raw_skills = kit["detected_skills"][:7] if kit["detected_skills"] else [
        "SQL (BigQuery, MySQL)", "Python (pandas, NumPy)", "Tableau",
        "Excel / Sheets", "ETL Pipelines", "Data QA & Privacy", "KPI Dashboards",
    ]
    for skill in raw_skills:
        y = pdf.get_y()
        pdf.set_fill_color(*CORAL_SOFT)
        pdf.set_draw_color(*CORAL)
        pdf.set_line_width(0.25)
        pdf.rect(sx, y, sw, 5.2, "DF")
        pdf.set_xy(sx + 2, y + 0.7)
        pdf.set_font("Helvetica", "B", 7.3)
        pdf.set_text_color(*CORAL)
        pdf.cell(sw - 4, 3.8, sanitize_pdf_text(skill), ln=True)
        pdf.ln(1.3)
    pdf.ln(3.5)

    side_header("LANGUAGES")
    for lang, lvl in [("English", "Native"), ("Spanish", "Native")]:
        pdf.set_x(sx)
        pdf.set_font("Helvetica", "B", 8.0)
        pdf.set_text_color(*BODY)
        pdf.cell(18, 3.9, lang)
        pdf.set_font("Helvetica", "", 7.8)
        pdf.set_text_color(*MUTED)
        pdf.cell(sw - 18, 3.9, f"({lvl})", ln=True)
    pdf.ln(4)

    side_header("TRAINING")
    pdf.set_x(sx)
    pdf.set_font("Helvetica", "", 7.8)
    pdf.set_text_color(*BODY)
    pdf.multi_cell(sw, 3.8, "Tableau Desktop Specialist" + NL + "Coursework (2026)")

    pdf.set_y(content_top + 3)

    def main_header(label: str):
        pdf.set_x(main_x)
        pdf.set_font("Helvetica", "B", 9.4)
        pdf.set_text_color(*TEAL)
        pdf.cell(main_w, 5, label, ln=True)
        y = pdf.get_y()
        pdf.set_draw_color(*LINE)
        pdf.set_line_width(0.35)
        pdf.line(main_x, y, main_x + main_w, y)
        pdf.ln(2.2)

    main_header("SUMMARY")
    pdf.set_x(main_x)
    pdf.set_font("Helvetica", "", 8.6)
    pdf.set_text_color(*BODY)
    pdf.multi_cell(main_w, 4.1, sanitize_pdf_text(kit["summary"]))
    pdf.ln(4)

    main_header("PROJECTS")
    project_bullets: dict[str, list[str]] = {}
    for b in kit["top_bullets"]:
        if "CoreCivic" in b["project"] or "Line Cook" in b["project"]:
            continue
        project_bullets.setdefault(b["project"], []).append(b["bullet"])

    fallback_projects = {
        "Automated ETL Pipeline (Analyst Launchpad)": [
            "Engineered Python + GitHub Actions pipeline to ingest, clean, and deduplicate daily job market data into PostgreSQL."
        ],
        "Chicago Bikeshare Behavioral Analysis": [
            "Cleaned 4.68M+ ride records in BigQuery; identified 51% longer casual trip durations and 86% weekend surges."
        ],
        "Credit Risk & Default Analysis": [
            "Queried borrower cohorts in BigQuery; built Tableau risk exposure dashboards."
        ],
    }
    for proj_name, bullets in fallback_projects.items():
        if len(project_bullets) < 3 and proj_name not in project_bullets:
            project_bullets[proj_name] = bullets

    for proj_name, bullets in list(project_bullets.items())[:3]:
        pdf.set_x(main_x)
        pdf.set_font("Helvetica", "B", 8.9)
        pdf.set_text_color(*BODY)
        pdf.cell(main_w, 4.2, sanitize_pdf_text(proj_name), ln=True)
        pdf.set_font("Helvetica", "", 8.2)
        for blt in bullets[:2]:
            pdf.set_x(main_x + 1.5)
            pdf.set_text_color(*CORAL)
            pdf.cell(3, 3.8, "-")
            pdf.set_text_color(*BODY)
            pdf.multi_cell(main_w - 4.5, 3.8, sanitize_pdf_text(blt))
        pdf.ln(2.0)
    pdf.ln(1.5)

    main_header("EXPERIENCE")
    experiences = [
        (
            "Correctional Officer - CoreCivic", "08/2025 - Present",
            [
                "Conduct daily operational audits, headcounts, and compliance inspections with 100% accuracy.",
                "Analyze behavioral patterns and author objective incident logs safeguarding PII under strict deadlines.",
            ],
        ),
        (
            "Line Cook - Various Restaurants", "08/2020 - 07/2025",
            [
                "Tracked daily prep par levels, FIFO inventory, and portion standards to minimize waste and protect margins.",
                "Optimized station workflow and ticket execution times during peak high-volume shifts.",
            ],
        ),
    ]
    for role, dates, exp_bullets in experiences:
        pdf.set_x(main_x)
        pdf.set_font("Helvetica", "B", 8.9)
        pdf.set_text_color(*BODY)
        pdf.cell(main_w - 30, 4.2, sanitize_pdf_text(role))
        pdf.set_font("Helvetica", "B", 8.0)
        pdf.set_text_color(*CORAL)
        pdf.cell(30, 4.2, dates, ln=True, align="R")

        pdf.set_font("Helvetica", "", 8.2)
        for blt in exp_bullets:
            pdf.set_x(main_x + 1.5)
            pdf.set_text_color(*CORAL)
            pdf.cell(3, 3.8, "-")
            pdf.set_text_color(*BODY)
            pdf.multi_cell(main_w - 4.5, 3.8, sanitize_pdf_text(blt))
        pdf.ln(2.5)

    return bytes(pdf.output())


def generate_cover_letter_pdf(job: dict) -> bytes:
    pdf = FPDF(format="Letter")
    pdf.set_auto_page_break(auto=True, margin=15)
    pdf.add_page()

    title = job.get("title") or "Data Analyst"
    BODY = (30, 41, 59)

    content_top = _draw_coral_teal_header(pdf, title)
    pdf.set_y(content_top + 6)
    pdf.set_x(18)
    pdf.set_font("Helvetica", "", 9.5)
    pdf.set_text_color(*BODY)

    full_cl = generate_cover_letter(job)
    sep = NL + NL
    parts = full_cl.split(sep, 1)
    body_text = parts[1] if len(parts) > 1 else full_cl
    body_text = body_text.replace("Christopher Tautimez Cordova", "").strip()

    for para in body_text.split(sep):
        pdf.set_x(18)
        pdf.multi_cell(pdf.w - 36, 4.6, sanitize_pdf_text(para))
        pdf.ln(3.5)

    sig_path = "signature.png"
    if os.path.exists(sig_path):
        pdf.ln(1)
        pdf.image(sig_path, x=18, w=42)
        pdf.ln(1)
    else:
        pdf.ln(6)

    pdf.set_x(18)
    pdf.set_font("Helvetica", "B", 9.5)
    pdf.cell(pdf.w - 36, 4.5, "Christopher Tautimez Cordova", ln=True)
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
        if not (copy_j.get("salary_min") or copy_j.get("salary_max")):
            p_min, p_max, p_disp = extract_salary_from_text(copy_j.get("description") or "")
            if p_min:
                copy_j["salary_min"] = p_min
            if p_max:
                copy_j["salary_max"] = p_max
            if p_disp:
                copy_j["_salary_display"] = p_disp

        if not copy_j.get("_exp_label"):
            _, parsed_exp_label = parse_experience_requirement(copy_j)
            copy_j["_exp_label"] = parsed_exp_label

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
      .card.fit-high {{
        border-color: rgba(52, 211, 153, 0.55);
        box-shadow: 0 16px 36px rgba(0,0,0,0.48), 0 0 28px rgba(16, 185, 129, 0.22);
      }}
      .card.fit-mid {{
        border-color: rgba(56, 189, 248, 0.45);
        box-shadow: 0 16px 36px rgba(0,0,0,0.48), 0 0 24px rgba(56, 189, 248, 0.16);
      }}
      .badge-row {{ display: flex; gap: 6px; flex-wrap: wrap; margin-bottom: 10px; }}
      .badge {{
        background: rgba(56, 189, 248, 0.15); color: #38bdf8;
        border: 1px solid rgba(56, 189, 248, 0.35);
        padding: 3px 9px; border-radius: 999px; font-size: 11.5px; font-weight: 600;
      }}
      .badge.green {{ background: rgba(34, 197, 94, 0.16); color: #4ade80; border-color: rgba(34, 197, 94, 0.4); }}
      .badge.teal {{ background: rgba(20, 184, 166, 0.18); color: #5eead4; border-color: rgba(20, 184, 166, 0.45); }}
      .badge.amber {{ background: rgba(251, 191, 36, 0.16); color: #fbbf24; border-color: rgba(251, 191, 36, 0.4); }}
      .badge.red {{ background: rgba(248, 113, 113, 0.18); color: #fca5a5; border-color: rgba(248, 113, 113, 0.45); }}
      h2 {{ margin: 0 0 5px 0; font-size: 21px; line-height: 1.25; color: #ffffff; }}
      .company {{ font-size: 14.5px; color: #94a3b8; margin-bottom: 10px; font-weight: 500; }}
      .salary {{ font-size: 19px; font-weight: 700; color: #4ade80; margin-bottom: 10px; }}
      .skills-line {{ font-size: 12.5px; color: #7dd3fc; margin-bottom: 10px; font-weight: 600; }}
      .desc {{
        font-size: 13.5px;
        line-height: 1.48;
        color: #cbd5e1;
        max-height: 155px;
        overflow-y: auto;
        -webkit-overflow-scrolling: touch;
        touch-action: pan-y;
        padding-right: 4px;
      }}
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

        function flagBadgeHtml(f) {{
          if (f === "No-Degree Signal") return `<span class="badge teal">🎓 ${{f}}</span>`;
          if (f.includes("Stretch")) return `<span class="badge amber">⚡ ${{f}}</span>`;
          return `<span class="badge red">⚠️ ${{f}}</span>`;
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
          const hasMin = Number(job.salary_min || 0) > 0;
          const hasMax = Number(job.salary_max || 0) > 0;
          let salaryText = job._salary_display || "Salary Unlisted";
          if (!job._salary_display) {{
            if (hasMin && hasMax) {{
              salaryText = `$${{Number(job.salary_min).toLocaleString()}} – $${{Number(job.salary_max).toLocaleString()}} / yr`;
            }} else if (hasMax) {{
              salaryText = `Up to $${{Number(job.salary_max).toLocaleString()}} / yr`;
            }} else if (hasMin) {{
              salaryText = `From $${{Number(job.salary_min).toLocaleString()}} / yr`;
            }}
          }}

          const expLabel = job._exp_label || job.experience_required || "Exp Unlisted";
          const skills = job._skills || [];
          const flags = job._flags || [];
          const matchPct = job._match_pct || 70;
          const desc = (job.description || "Tap 'Open Job Posting' below to view full responsibilities.").replace(/<[^>]*>?/gm, "");

          const flagBadges = flags.map(flagBadgeHtml).join("");
          const skillsText = skills.length ? `Matched Stack: ${{skills.join(" • ")}}` : "Core Analyst Match";
          const fitClass = matchPct >= 85 ? "fit-high" : (matchPct >= 70 ? "fit-mid" : "");

          if (detailMode) {{
            const clSection = showCoverLetter
              ? `<textarea class="cl-box" id="cl-text">${{job._cover_letter}}</textarea>
                 <button class="action-btn secondary" id="copy-cl-btn" onclick="copyCoverLetter()">📋 Copy Cover Letter to Clipboard</button>`
              : `<button class="action-btn purple" onclick="toggleCL()">✍️ Draft Tailored Cover Letter</button>`;

            root.innerHTML = `
              <div class="card ${{fitClass}}" id="card">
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
                  <div class="salary">${{salaryText}}</div>
                  <div class="skills-line">${{skillsText}}</div>
                  <div class="desc" style="max-height: 120px;">${{desc}}</div>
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
            <div class="card ${{fitClass}}" id="card">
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
                <div class="salary">${{salaryText}}</div>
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

        function toggleCL() {{ showCoverLetter = true; render(); }}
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
          updateJob(job.id, {{ status: "applied", stage: "Applied", applied_at: new Date().toISOString() }});
          index++; detailMode = false; showCoverLetter = false; render();
        }}
        function closeDetails() {{ detailMode = false; showCoverLetter = false; render(); }}

        function attachSwipeHandlers(isDetail) {{
          const card = document.getElementById("card");
          const nopeStamp = document.getElementById("stamp-nope");
          const applyStamp = document.getElementById("stamp-apply");
          let startX = 0, startY = 0, currentX = 0;
          let dragging = false, lockedHorizontal = false, ignoreSwipe = false;

          card.addEventListener("touchstart", (e) => {{
            if (e.target.closest(".desc, .cl-box, button, a")) {{
              ignoreSwipe = true;
              return;
            }}
            ignoreSwipe = false;
            lockedHorizontal = false;
            startX = e.touches[0].clientX;
            startY = e.touches[0].clientY;
            currentX = 0;
            dragging = true;
            card.classList.add("dragging");
          }}, {{ passive: true }});

          card.addEventListener("touchmove", (e) => {{
            if (!dragging || ignoreSwipe) return;
            const dx = e.touches[0].clientX - startX;
            const dy = e.touches[0].clientY - startY;

            if (!lockedHorizontal) {{
              if (Math.abs(dy) > Math.abs(dx) && Math.abs(dy) > 8) {{
                dragging = false;
                card.classList.remove("dragging");
                card.style.transform = "";
                return;
              }}
              if (Math.abs(dx) > 10) {{
                lockedHorizontal = true;
              }}
            }}

            if (!lockedHorizontal) return;
            currentX = dx;
            card.style.transform = `translateX(${{currentX}}px) rotate(${{currentX * 0.05}}deg)`;
            if (nopeStamp) nopeStamp.style.opacity = currentX < -30 ? Math.min(1, (-currentX - 30) / 80) : 0;
            if (applyStamp) applyStamp.style.opacity = currentX > 30 ? Math.min(1, (currentX - 30) / 80) : 0;
          }}, {{ passive: true }});

          card.addEventListener("touchend", () => {{
            if (!dragging || ignoreSwipe) {{
              dragging = false;
              ignoreSwipe = false;
              return;
            }}
            dragging = false;
            card.classList.remove("dragging");
            if (lockedHorizontal && currentX < -95) swipeLeft();
            else if (!isDetail && lockedHorizontal && currentX > 95) swipeRight();
            else {{
              card.style.transform = "";
              if (nopeStamp) nopeStamp.style.opacity = 0;
              if (applyStamp) applyStamp.style.opacity = 0;
            }}
            currentX = 0;
            lockedHorizontal = false;
          }});
        }}
        render();
      </script>
    </body>
    </html>
    """
    components.html(html_code, height=850, scrolling=True)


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


def compare_sql_results(csv_text: str, user_sql: str, expected_sql: str) -> tuple[bool, str]:
    user_rows = run_sqlite_drill(csv_text, user_sql)
    exp_rows = run_sqlite_drill(csv_text, expected_sql)
    if len(user_rows) != len(exp_rows):
        return False, f"Row count mismatch: your query returned **{len(user_rows)}** rows, expected **{len(exp_rows)}**."
    if not user_rows and not exp_rows:
        return True, "Exact match (0 rows returned)."

    def normalize_rows(rows: list[dict]) -> list[tuple]:
        norm = []
        for r in rows:
            vals = []
            for v in r.values():
                if isinstance(v, float):
                    vals.append(round(v, 2))
                elif v is None:
                    vals.append("")
                else:
                    vals.append(str(v).strip())
            norm.append(tuple(vals))
        return sorted(norm)

    if normalize_rows(user_rows) == normalize_rows(exp_rows):
        return True, f"✅ Exact match! All **{len(exp_rows)}** rows match the expected output."
    return False, f"Values don't match yet. Expected {len(exp_rows)} row(s) with columns `{list(exp_rows[0].keys())}`."


# --- HEADER & TOP KPI RIBBON ---
h_col1, h_col2 = st.columns([4, 1])
with h_col1:
    st.title("📊 Analyst Launchpad")
with h_col2:
    st.write("")
    if st.button("🔄", help="Refresh cached jobs"):
        fetch_jobs_by_status.clear()
        st.toast("Cache refreshed!", icon="🔄")
        st.rerun()

new_jobs_all = fetch_jobs_by_status("new", 200)
applied_jobs_all = fetch_jobs_by_status("applied", 200)
interviews_total = sum(1 for j in applied_jobs_all if (j.get("stage") or "") in ("Screening", "Interviewing", "Offer"))
resp_pct = round((interviews_total / len(applied_jobs_all)) * 100, 1) if applied_jobs_all else 0.0
no_deg_total = sum(1 for j in new_jobs_all if not classify_degree_requirement(j)[0])

st.markdown(
    f"""
    <div class="kpi-grid">
      <div class="kpi-card"><div class="kpi-label">New</div><div class="kpi-value">{len(new_jobs_all)}</div></div>
      <div class="kpi-card"><div class="kpi-label">Applied</div><div class="kpi-value">{len(applied_jobs_all)}</div></div>
      <div class="kpi-card"><div class="kpi-label">Response</div><div class="kpi-value">{resp_pct}%</div></div>
      <div class="kpi-card"><div class="kpi-label">No-Degree</div><div class="kpi-value">{no_deg_total}</div></div>
    </div>
    """,
    unsafe_allow_html=True,
)

tab1, tab2, tab3, tab4 = st.tabs(["💼 Swipe Jobs", "🛠️ Daily Drill", "✅ Applied", "🎯 Tailor & Prep"])

# ==========================================
# TAB 1: SWIPE DECK + WIDE-NET RANKING
# ==========================================
with tab1:
    c1, c2 = st.columns([2, 1])
    with c1:
        exp_filter = st.radio(
            "Experience Cap",
            ["0–1 Yr Only", "Up to 2 Yrs", "All"],
            horizontal=True,
            index=2,  # Default to All so best 0-1 yr roles are ranked first without hiding the deck
        )
    with c2:
        fresh_only = st.toggle("Last 3 Days", value=False)

    t_row1_c1, t_row1_c2 = st.columns(2)
    with t_row1_c1:
        remote_only = st.toggle("Fully Remote Only", value=False)
    with t_row1_c2:
        ft_only = st.toggle("Full-Time / No Intern", value=False)

    t_row2_c1, t_row2_c2 = st.columns(2)
    with t_row2_c1:
        hide_bachelors = st.toggle("No Bachelor's Req", value=False)
    with t_row2_c2:
        us_only = st.toggle("US-Eligible Only", value=True)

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
            st.caption(f"Detected Resume Stack: {', '.join(resume_profile['skills']) or 'Core Analytics'}")
            strong_match_only = st.toggle("Strong Resume Match Only (70%+ Fit)", value=False)
        except Exception as pdf_err:
            st.warning(f"Could not read PDF text: {pdf_err}")

    jobs = list(new_jobs_all)
    if us_only:
        jobs = [j for j in jobs if is_us_or_remote_location(j)]
    if remote_only:
        jobs = [j for j in jobs if is_fully_remote_job(j)]
    if ft_only:
        jobs = [j for j in jobs if is_fulltime_non_intern_job(j)]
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

    scored_jobs = []
    for j in jobs:
        min_yrs, exp_label = parse_experience_requirement(j)
        if exp_filter == "0–1 Yr Only" and min_yrs is not None and min_yrs > 1:
            continue
        if exp_filter == "Up to 2 Yrs" and min_yrs is not None and min_yrs > 2:
            continue

        requires_degree, _ = classify_degree_requirement(j)
        if hide_bachelors and requires_degree:
            continue

        fit_pct, matched_list = score_job_against_resume(j, resume_profile)
        if strong_match_only and fit_pct < 70:
            continue

        priority = compute_priority_rank(j, fit_pct, min_yrs, requires_degree)
        j_copy = dict(j)
        j_copy["_exp_label"] = exp_label
        j_copy["_override_match_pct"] = fit_pct
        j_copy["_override_skills"] = matched_list
        j_copy["_priority_rank"] = priority
        scored_jobs.append(j_copy)

    scored_jobs.sort(key=lambda x: x["_priority_rank"], reverse=True)
    jobs = scored_jobs

    if not jobs:
        st.info("No matching unreviewed jobs for these filters. Try turning off a toggle or running Daily Job Sync in GitHub Actions.")
    else:
        render_swipe_deck(SUPABASE_URL, SUPABASE_KEY, jobs)

# ==========================================
# TAB 2: DAILY DRILL (SQL + THINKING + PYTHON/PANDAS)
# ==========================================
with tab2:
    today_iso = datetime.date.today().isoformat()
    all_drills_res = (
        supabase.table("daily_drills")
        .select("*")
        .lte("drill_date", today_iso)
        .order("drill_date", desc=True)
        .limit(60)
        .execute()
    )
    drills_list = all_drills_res.data or []

    sql_streak = 0
    for idx, d in enumerate(drills_list):
        if d.get("completed"):
            sql_streak += 1
        elif idx == 0:
            continue
        else:
            break

    thinking_streak = 0
    for idx, d in enumerate(drills_list):
        if d.get("thinking_completed"):
            thinking_streak += 1
        elif idx == 0:
            continue
        else:
            break

    track_mode = st.radio(
        "Practice Track",
        ["SQL + Thinking", "Python / pandas"],
        horizontal=True,
        key="drill_track_mode",
    )

    if track_mode == "Python / pandas":
        pd_idx = datetime.date.today().toordinal() % len(PANDAS_DRILLS)
        pd_pick = st.selectbox(
            "Select Python / pandas Drill",
            range(len(PANDAS_DRILLS)),
            index=pd_idx,
            format_func=lambda i: f"{'📅 Today: ' if i == pd_idx else ''}{PANDAS_DRILLS[i]['title']} ({PANDAS_DRILLS[i]['topic']})",
        )
        pd_drill = PANDAS_DRILLS[pd_pick]
        st.badge(f"Python • {pd_drill['topic']}")
        st.subheader(pd_drill["title"])
        st.write(pd_drill["question"])

        with st.expander("📋 Preview `df` DataFrame & Download CSV", expanded=True):
            pd_rows = list(csv.DictReader(io.StringIO(pd_drill["csv"].strip())))
            st.dataframe(pd_rows, use_container_width=True, hide_index=True)
            st.download_button(
                "📥 Download Practice CSV",
                data=pd_drill["csv"],
                file_name=f"pandas_{pd_drill['title'].lower().replace(' ', '_')}.csv",
                mime="text/csv",
                use_container_width=True,
            )

        st.text_area(
            "Write your pandas solution (use Google Colab or local Python to execute if needed):",
            value=pd_drill["starter"],
            height=140,
            key=f"pd_code_{pd_pick}",
        )
        with st.expander("✅ Reference pandas Solution"):
            st.code(pd_drill["solution"], language="python")
    elif drills_list:
        drill_labels = [
            f"{'📅 Today' if idx == 0 else d['drill_date']} — {d['scenario_title']} {'✅' if d.get('completed') else ''}"
            for idx, d in enumerate(drills_list)
        ]
        selected_idx = st.selectbox(
            "📚 Drill Date / Past Archive",
            range(len(drills_list)),
            index=0,
            format_func=lambda i: drill_labels[i],
            key="archive_drill_selector",
        )
        drill = drills_list[selected_idx]

        top_cols = st.columns([2, 1, 1])
        with top_cols[0]:
            st.badge(drill["tool_focus"])
        with top_cols[1]:
            st.markdown(f"**🔥 SQL: {sql_streak}d**")
        with top_cols[2]:
            st.markdown(f"**🧠 Think: {thinking_streak}d**")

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
            default_query = NL.join(["SELECT *", "FROM drill_data", "LIMIT 10;"])
            user_sql = st.text_area(
                "Write your SQL query:",
                value=default_query,
                height=130,
                key=f"sql_sandbox_{drill['id']}",
            )
            btn_c1, btn_c2 = st.columns(2)
            with btn_c1:
                run_clicked = st.button("▶️ Run Query", type="primary", use_container_width=True)
            with btn_c2:
                check_clicked = st.button(
                    "🧪 Check My Answer",
                    use_container_width=True,
                    disabled=not bool(drill.get("expected_sql")),
                )

            if run_clicked:
                try:
                    out_rows = run_sqlite_drill(drill["dataset_csv"], user_sql)
                    if out_rows:
                        st.dataframe(out_rows, use_container_width=True, hide_index=True)
                    else:
                        st.info("Query executed successfully (0 rows returned).")
                except Exception as err:
                    st.error(f"SQL Error: {err}")

            if check_clicked and drill.get("expected_sql"):
                try:
                    passed, msg = compare_sql_results(drill["dataset_csv"], user_sql, drill["expected_sql"])
                    if passed:
                        st.success(msg)
                    else:
                        st.warning(msg)
                        exp_rows = run_sqlite_drill(drill["dataset_csv"], drill["expected_sql"])
                        with st.expander("View Expected Output Table"):
                            st.dataframe(exp_rows, use_container_width=True, hide_index=True)
                except Exception as err:
                    st.error(f"SQL Error: {err}")

        with st.expander("💡 Need a hint?"):
            st.write(drill.get("hints", ""))

        if drill.get("expected_sql"):
            with st.expander("✅ Reference Solution"):
                st.code(drill["expected_sql"], language="sql")

        done = st.checkbox(
            "Mark this SQL drill complete",
            value=bool(drill.get("completed")),
            key=f"sql_done_{drill['id']}",
        )
        if done != bool(drill.get("completed")):
            supabase.table("daily_drills").update({"completed": done}).eq("id", drill["id"]).execute()
            st.rerun()

        st.divider()
        daily_scenario = get_daily_thinking_scenario(drill.get("drill_date"))
        thinking_q = drill.get("thinking_prompt") or daily_scenario["prompt"]
        rubric_text = drill.get("thinking_rubric") or daily_scenario["rubric"]

        st.markdown(f"### 🧠 Analytical Thinking Prompt ({daily_scenario['category']})")
        st.write(thinking_q)

        saved_thought = drill.get("thinking_answer") or ""
        user_thought = st.text_area(
            "How would you handle this?",
            value=saved_thought,
            height=130,
            placeholder="1. Check data quality... 2. Segment the metric... 3. Recommend an action...",
            key=f"thinking_input_{drill['id']}",
        )

        if st.button("💾 Save Answer & Complete Prompt", use_container_width=True, key=f"save_thinking_{drill['id']}"):
            supabase.table("daily_drills").update({
                "thinking_prompt": thinking_q,
                "thinking_answer": user_thought,
                "thinking_rubric": rubric_text,
                "thinking_completed": bool(user_thought.strip()),
            }).eq("id", drill["id"]).execute()
            st.rerun()

        if saved_thought.strip() or drill.get("thinking_completed"):
            st.success(f"✅ Logged! Thinking Streak: {thinking_streak} day{'s' if thinking_streak != 1 else ''}")
            with st.expander("✅ Compare Against Strong Analyst Framework", expanded=True):
                st.markdown(rubric_text)
    else:
        st.info("No drill loaded yet for today.")

# ==========================================
# TAB 3: APPLIED CRM + PLOTLY ANALYTICS + LINKEDIN POST
# ==========================================
with tab3:
    applied_jobs = list(applied_jobs_all)
    stages = ["Applied", "Screening", "Interviewing", "Offer", "Rejected"]

    with st.expander("➕ Add Job Applied From Outside Source", expanded=False):
        with st.form("add_external_job_form", clear_on_submit=True):
            fc1, fc2 = st.columns(2)
            with fc1:
                ext_title = st.text_input("Job Title *", placeholder="e.g. Reporting Analysis & Delivery Specialist")
                ext_location = st.text_input("Location", value="Remote")
                ext_source = st.selectbox(
                    "Source Platform",
                    ["Direct / Company Site", "LinkedIn", "Indeed", "Referral", "Other"],
                )
            with fc2:
                ext_company = st.text_input("Company *", placeholder="e.g. SKYGEN USA")
                ext_stage = st.selectbox("Pipeline Stage", stages, index=0)
                ext_url = st.text_input("Job Posting URL", placeholder="https://...")

            ext_desc = st.text_area(
                "Job Description (optional — powers Tailor & Prep + Skill Analytics)",
                height=100,
                placeholder="Paste responsibilities / skills here...",
            )
            ext_notes = st.text_input(
                "Recruiter / Interview Notes",
                placeholder="e.g. Interview scheduled for tomorrow at 10am...",
            )

            submitted = st.form_submit_button("💾 Add to Applied Tracker", type="primary", use_container_width=True)
            if submitted:
                if not ext_title.strip() or not ext_company.strip():
                    st.warning("Please enter both a **Job Title** and **Company**.")
                else:
                    try:
                        payload = {
                            "title": ext_title.strip(),
                            "company": ext_company.strip(),
                            "location": ext_location.strip() or "Remote",
                            "apply_url": ext_url.strip() or "https://www.google.com",
                            "source_platform": ext_source,
                            "status": "applied",
                            "stage": ext_stage,
                            "applied_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
                            "description": ext_desc.strip(),
                            "notes": ext_notes.strip(),
                        }
                        supabase.table("jobs").insert(payload).execute()
                        fetch_jobs_by_status.clear()
                        st.toast(f"Added {ext_title.strip()}!", icon="✅")
                        st.rerun()
                    except Exception as e:
                        st.error(f"Supabase error: {e}")

    if not applied_jobs:
        st.info("Jobs you swipe right on and mark as applied will appear here.")
    else:
        total_applied = len(applied_jobs)
        active_count = sum(1 for j in applied_jobs if (j.get("stage") or "Applied") != "Rejected")
        interview_count = sum(1 for j in applied_jobs if (j.get("stage") or "") in ("Screening", "Interviewing", "Offer"))
        resp_rate = round((interview_count / total_applied) * 100, 1) if total_applied else 0.0

        m1, m2, m3, m4 = st.columns(4)
        m1.metric("Applied", total_applied)
        m2.metric("Active", active_count)
        m3.metric("Interviews", interview_count)
        m4.metric("Response %", f"{resp_rate}%")

        with st.expander("📊 Plotly Analytics & Build-in-Public Post", expanded=False):
            source_stats: dict[str, dict[str, int]] = {}
            skill_counter: Counter = Counter()
            for j in applied_jobs:
                src = j.get("source_platform") or "Direct / Feed"
                source_stats.setdefault(src, {"Applied": 0, "Interviews": 0})
                source_stats[src]["Applied"] += 1
                if (j.get("stage") or "") in ("Screening", "Interviewing", "Offer"):
                    source_stats[src]["Interviews"] += 1
                j_skills, _ = compute_skills_and_flags(j)
                skill_counter.update(j_skills)

            stage_counts = {
                "New": len(new_jobs_all),
                "Applied": total_applied,
                "Screening": sum(1 for j in applied_jobs if (j.get("stage") or "") == "Screening"),
                "Interviewing": sum(1 for j in applied_jobs if (j.get("stage") or "") == "Interviewing"),
                "Offer": sum(1 for j in applied_jobs if (j.get("stage") or "") == "Offer"),
            }
            fig_funnel = go.Figure(go.Funnel(
                y=list(stage_counts.keys()),
                x=list(stage_counts.values()),
                marker={"color": ["#38bdf8", "#818cf8", "#14b8a6", "#f59e0b", "#10b981"]},
            ))
            fig_funnel.update_layout(
                margin=dict(l=8, r=8, t=10, b=8),
                paper_bgcolor="rgba(0,0,0,0)",
                plot_bgcolor="rgba(0,0,0,0)",
                font_color="#e2e8f0",
                height=240,
            )
            st.plotly_chart(fig_funnel, use_container_width=True)

            if skill_counter:
                sdf = pd.DataFrame(skill_counter.most_common(8), columns=["Skill", "Count"]).sort_values("Count", ascending=True)
                fig_skills = px.bar(sdf, x="Count", y="Skill", orientation="h", color_discrete_sequence=["#14b8a6"], title="Top Requested Skills")
                fig_skills.update_layout(
                    margin=dict(l=8, r=8, t=30, b=8),
                    paper_bgcolor="rgba(0,0,0,0)",
                    plot_bgcolor="rgba(0,0,0,0)",
                    font_color="#e2e8f0",
                    height=240,
                )
                st.plotly_chart(fig_skills, use_container_width=True)

            src_df = pd.DataFrame([{"Source": k, "Applied": v["Applied"], "Interviews": v["Interviews"]} for k, v in source_stats.items()])
            fig_src = px.bar(src_df, x="Source", y="Applied", color_discrete_sequence=["#f43f5e"], title="Applications by Source")
            fig_src.update_layout(
                margin=dict(l=8, r=8, t=30, b=8),
                paper_bgcolor="rgba(0,0,0,0)",
                plot_bgcolor="rgba(0,0,0,0)",
                font_color="#e2e8f0",
                height=220,
            )
            st.plotly_chart(fig_src, use_container_width=True)

            top_skill = skill_counter.most_common(1)[0][0] if skill_counter else "SQL"
            post_text = f"""Instead of endlessly refreshing job boards, I built my own data pipeline to hunt for junior analyst roles 🚀

Analyst Launchpad — built with Python, Supabase (PostgreSQL), GitHub Actions, Plotly & Streamlit.

• {len(new_jobs_all) + total_applied} tracked roles across automated feeds (Adzuna, Greenhouse, Lever, Ashby & more)
• Top requested skill in my pipeline: {top_skill}
• {no_deg_total} open roles flagged without a hard bachelor's degree requirement

Portfolio on Kaggle: https://www.kaggle.com/christophertautimez
#DataAnalytics #SQL #Python #Streamlit #BuildInPublic"""
            st.text_area("📣 LinkedIn 'Build in Public' Post (Copy & Paste):", value=post_text, height=190)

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
                if needs_followup:
                    st.warning(f"⏰ Follow Up Today ({days_ago}d since applying)")
                st.subheader(f"{job['title']} — {job['company']}")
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
                        try:
                            supabase.table("jobs").update(
                                {"stage": new_stage, "notes": note_val}
                            ).eq("id", job["id"]).execute()
                            fetch_jobs_by_status.clear()
                            st.toast("Saved update!", icon="✅")
                            st.rerun()
                        except Exception as e:
                            st.error(f"Supabase error: {e}")

                with st.expander("📩 One-Click Follow-Up Message (Email / LinkedIn)"):
                    st.text_area(
                        "Follow-Up Template",
                        value=generate_followup_message(job, days_ago),
                        height=175,
                        key=f"fu_{job['id']}",
                    )

                with st.expander("✍️ View / Copy Tailored Cover Letter"):
                    st.text_area(
                        "Cover Letter",
                        value=generate_cover_letter(job),
                        height=220,
                        key=f"cl_{job['id']}",
                    )

# ==========================================
# TAB 4: TAILOR & PREP
# ==========================================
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
        job_choices = (applied_jobs_all + new_jobs_all)[:80]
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

        cl_pdf_bytes = generate_cover_letter_pdf({
            "title": target_title,
            "company": target_company,
            "description": target_jd,
        })
        st.download_button(
            "✉️ Download Matching Cover Letter PDF",
            data=cl_pdf_bytes,
            file_name=f"Christopher_Tautimez_Cordova_Cover_Letter_{safe_company}.pdf",
            mime="application/pdf",
            use_container_width=True,
        )

        if kit["detected_skills"]:
            st.markdown("**🔑 Matched ATS Keywords:** " + " • ".join(f"`{s}`" for s in kit["detected_skills"]))

        st.markdown("### 1. Tailored Professional Summary")
        st.text_area("Copy Summary into Resume:", value=kit["summary"], height=120, key="tailored_summary_box")

        st.markdown("### 2. Top Ranked Resume Bullets for This Role")
        formatted_bullets = NL.join(f"• {b['bullet']}" for b in kit["top_bullets"])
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
