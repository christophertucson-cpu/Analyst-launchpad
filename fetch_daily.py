import datetime
import hashlib
import html
import os
import re
import xml.etree.ElementTree as ET
import requests
from supabase import create_client

SUPABASE_URL = os.environ["SUPABASE_URL"]
SUPABASE_KEY = os.environ["SUPABASE_SECRET_KEY"]
ADZUNA_APP_ID = os.environ.get("ADZUNA_APP_ID", "")
ADZUNA_APP_KEY = os.environ.get("ADZUNA_APP_KEY", "")
RAPIDAPI_KEY = os.environ.get("RAPIDAPI_KEY", "")
USAJOBS_API_KEY = os.environ.get("USAJOBS_API_KEY", "")
USAJOBS_EMAIL = os.environ.get("USAJOBS_EMAIL", "")

supabase = create_client(SUPABASE_URL, SUPABASE_KEY)

MIN_SALARY = 47000
MAX_YEARS_EXPERIENCE = 1  # Strictly 0–1 year roles (bump to 2 if you want stretch roles)

FILTER_STATS = {
    "kept": 0,
    "dropped_title": 0,
    "dropped_location": 0,
    "dropped_experience": 0,
    "dropped_degree": 0,
    "dropped_salary": 0,
}

# 1. Expanded Greenhouse Boards (zero-key public JSON)
GREENHOUSE_BOARDS = [
    "stripe", "databricks", "cloudflare", "gitlab", "discord",
    "robinhood", "coinbase", "chime", "plaid", "gusto",
    "brex", "ramp", "airtable", "notion", "figma",
    "dropbox", "instacart", "doordash", "lyft", "affirm",
    "sofi", "toast", "hubspot", "datadog", "snowflake",
    "mongodb", "elastic", "twilio", "okta", "samsara",
    "flexport", "opendoor", "zillow", "wayfair", "chewy",
    "peloton", "duolingo", "squarespace", "vimeo", "reddit",
    "pinterest", "wex",
]

# 2. Expanded Lever Boards (zero-key public JSON)
LEVER_BOARDS = [
    "netflix", "spotify", "netlify", "postman", "webflow",
    "palantir", "scaleai", "benchling", "ro", "hingehealth",
    "outreach", "lattice", "attentive", "klaviyo", "canva",
    "miro", "zapier",
]

# 3. Ashby Boards (zero-key public JSON — startup/portfolio-friendly)
ASHBY_BOARDS = [
    "linear", "vercel", "supabase", "retool", "ramp",
    "deel", "vanta", "posthog", "loom", "mermaid",
    "openai", "anthropic", "perplexity", "replit",
]

# 4. Workable Boards (zero-key public JSON — mid-size US companies)
WORKABLE_BOARDS = [
    "healthline", "smartsheet", "bamboohr",
]

INCLUDE_TITLE_PATTERNS = [
    # Core analyst roles
    r"\bdata\s+analyst\b",
    r"\bjunior\s+(?:data|business|reporting|bi|sql|product|operations|risk|fraud|aml)\s+analyst\b",
    r"\bentry[-\s]?level\s+(?:data|business|reporting|bi|sql|operations|risk)\s+analyst\b",
    r"\bassociate\s+(?:data|business|reporting|bi|product|operations)?\s*analyst\b",
    r"\breporting\s+analyst\b",
    r"\bbusiness\s+intelligence\s+analyst\b",
    r"\bbi\s+(?:analyst|coordinator|assistant)\b",
    r"\bsql\s+analyst\b",
    r"\bproduct\s+analyst\b",
    r"\banalyst\s+trainee\b",
    # Adjacent & hidden entry-level titles
    r"\bdata\s+specialist\b",
    r"\bdata\s+quality\b",
    r"\bdata\s+conversion\b",
    r"\bdata\s+steward\b",
    r"\bdata\s+coordinator\b",
    r"\bdata\s+technician\b",
    r"\bdata\s+operations\b",
    r"\bproduct\s+data\s+associate\b",
    r"\banalytics\s+(?:specialist|associate|coordinator|assistant)\b",
    r"\breporting\s+(?:specialist|coordinator|assistant)\b",
    r"\bbusiness\s+systems\s+analyst\b",
    r"\bbusiness\s+operations\s+analyst\b",
    r"\bbizops\s+analyst\b",
    r"\bsales\s+operations\s+analyst\b",
    r"\brevops\s+analyst\b",
    r"\boperations\s+analyst\b",
    r"\bimplementation\s+analyst\b",
    r"\bonboarding\s+analyst\b",
    r"\bcustomer\s+insights\s+analyst\b",
    r"\binsights\s+analyst\b",
    r"\bmetrics\s+analyst\b",
    r"\bkpi\s+analyst\b",
    r"\bportfolio\s+analyst\b",
    r"\bclaims\s+analyst\b",
    r"\bcredit\s+analyst\b",
    r"\bcollections\s+analyst\b",
    r"\bbilling\s+analyst\b",
    r"\bfraud\s+analyst\b",
    r"\baml\s+analyst\b",
    r"\brisk\s+analyst\b",
    r"\bcompliance\s+analyst\b",
    r"\bresearch\s+analyst\b",
    r"\bpricing\s+analyst\b",
    r"\bworkforce\s+analyst\b",
    r"\brevenue\s+analyst\b",
    r"\bmarketing\s+analyst\b",
    r"\bfinancial\s+analyst\s+i\b",
    r"\binventory\s+analyst\b",
    r"\bsupply\s+chain\s+analyst\b",
    r"\blogistics\s+analyst\b",
    r"\bhealthcare\s+analyst\b",
    r"\bclinical\s+data\s+analyst\b",
    r"\bprogram\s+analyst\b",
    r"\bsystems\s+analyst\b",
    r"\bcompensation\s+analyst\b",
    r"\bhris\s+analyst\b",
    r"\bpeople\s+analytics\b",
    r"\bquality\s+assurance\s+analyst\b",
    r"\bqa\s+analyst\b",
]

# Strict 0-1 yr filter: excludes mid/senior/II+ titles
EXCLUDE_TITLE_PATTERNS = [
    r"\bsenior\b",
    r"\bsr\.?\b",
    r"\blead\b",
    r"\bprincipal\b",
    r"\bstaff\b",
    r"\bmanager\b",
    r"\bdirector\b",
    r"\bvp\b",
    r"\bvice\s+president\b",
    r"\bhead\s+of\b",
    r"\barchitect\b",
    r"\bii\b",
    r"\biii\b",
    r"\biv\b",
    r"\blevel\s+[2-9]\b",
]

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
    "No-Degree Signal": r"\b(?:equivalent\s+experience|in\s+lieu\s+of\s+(?:a\s+)?degree|degree\s+(?:is\s+)?preferred|no\s+degree\s+required|bootcamp|self[-\s]?taught)\b",
}

# --- US LOCATION FILTER PATTERNS ---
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

# --- DEGREE REQUIREMENT PATTERNS ---
# Avoids matching bare "BA" (Business Analyst) by requiring dots or degree context
DEGREE_MENTION_RE = re.compile(
    r"\b(?:bachelor(?:'s|s)?(?:\s+degree)?|b\.s\.|b\.a\.|(?:bs|ba)\s+(?:degree|in\b|/\s*(?:bs|ba|ms))|"
    r"4[-\s]?year\s+degree|undergraduate\s+degree|college\s+degree|"
    r"master(?:'s|s)?(?:\s+degree)?|m\.s\.|m\.b\.a\.|ph\.?d\.?)\b",
    re.IGNORECASE,
)

DEGREE_FLEXIBLE_RE = re.compile(
    r"\b(?:preferred|plus|nice\s+to\s+have|desired|ideally|optional|not\s+required|no\s+degree|"
    r"equivalent\s+(?:work\s+|practical\s+|professional\s+)?experience|in\s+lieu\s+of|"
    r"combination\s+of\s+education|or\s+equivalent|bootcamp|certificate|self[-\s]?taught|"
    r"associate(?:'s|s)?\s+degree|high\s+school|ged)\b",
    re.IGNORECASE,
)

PREFERRED_SECTION_RE = re.compile(
    r"\b(?:preferred\s+qualifications?|nice\s+to\s+have|bonus\s+points?|desired\s+qualifications?|"
    r"what\s+will\s+make\s+you\s+stand\s+out|additional\s+qualifications?)\b",
    re.IGNORECASE,
)


def strip_html_preserve_lines(text: str) -> str:
    if not text:
        return ""
    cleaned = html.unescape(text)
    cleaned = re.sub(r"</?(?:p|div|br|li|h[1-6]|tr)[^>]*>", "\n
