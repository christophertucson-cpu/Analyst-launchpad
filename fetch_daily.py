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
MAX_YEARS_EXPERIENCE = 1  # Strictly 0-1 year roles (bump to 2 if you want stretch roles)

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

# 3. Ashby Boards (zero-key public JSON)
ASHBY_BOARDS = [
    "linear", "vercel", "supabase", "retool", "ramp",
    "deel", "vanta", "posthog", "loom", "mermaid",
    "openai", "anthropic", "perplexity", "replit",
]

# 4. Workable Boards (zero-key public JSON)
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
    nl = chr(10)
    cleaned = html.unescape(text)
    cleaned = re.sub(r"</?(?:p|div|br|li|h[1-6]|tr)[^>]*>", nl, cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r"<[^>]+>", " ", cleaned)
    cleaned = re.sub(r"[ \t]+", " ", cleaned)
    cleaned = re.sub(nl + r"{2,}", nl, cleaned)
    return cleaned.strip()


def strip_html(text: str) -> str:
    if not text:
        return ""
    cleaned = html.unescape(text)
    cleaned = re.sub(r"<[^>]+>", " ", cleaned)
    return re.sub(r"\s+", " ", cleaned).strip()


def make_dedup_key(title: str, company: str, apply_url: str) -> str:
    norm_title = re.sub(r"[^a-z0-9]", "", (title or "").lower())
    norm_company = re.sub(r"[^a-z0-9]", "", (company or "").lower())
    norm_url = (apply_url or "").split("?")[0].strip().lower()
    raw = f"{norm_title}|{norm_company}|{norm_url}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:24]


def is_valid_title(title: str) -> bool:
    t = (title or "").lower()
    if any(re.search(pat, t) for pat in EXCLUDE_TITLE_PATTERNS):
        return False
    return any(re.search(pat, t) for pat in INCLUDE_TITLE_PATTERNS)


def is_us_or_remote_location(location: str, description: str) -> bool:
    loc = (location or "").strip()
    if loc and NON_US_LOCATION_RE.search(loc) and not US_SIGNAL_RE.search(loc):
        return False
    if description and NON_US_WORK_AUTH_RE.search(description) and not US_SIGNAL_RE.search(loc):
        return False
    return True


def parse_experience_requirement(title: str, description: str) -> tuple[int | None, str]:
    """Returns (min_years_or_None, display_label)."""
    combined = f"{title} {description}"

    if re.search(
        r"\b(no\s+experience\s+required|0\s*[-–—to]+\s*1\s*years?|entry[-\s]?level|new\s+grad|trainee)\b",
        combined,
        re.IGNORECASE,
    ):
        return 0, "0-1 Yr / Entry"

    matches_a = re.findall(
        r"(?<!over\s)(?:minimum\s+of\s+|at\s+least\s+)?(\d{1,2})\s*(?:\+|plus|\s*[-–—to]+\s*\d{1,2})?\s*(?:years?|yrs?)\s+(?:of\s+)?(?:[\w/,-]+\s+){0,4}(?:experience|exp\b)",
        description,
        re.IGNORECASE,
    )
    matches_b = re.findall(
        r"\bexperience\s*[:\-]\s*(\d{1,2})\s*(?:\+|plus|\s*[-–—to]+\s*\d{1,2})?\s*(?:years?|yrs?)",
        description,
        re.IGNORECASE,
    )

    mins = [int(m) for m in (matches_a + matches_b) if int(m) <= 10]
    if mins:
        min_yr = min(mins)
        if min_yr == 0:
            return 0, "0-1 Yr / Entry"
        if min_yr == 1:
            return 1, "1 Yr"
        return min_yr, f"{min_yr}+ Yrs"

    if re.search(
        r"\b(junior|jr\.?|associate|analyst\s*i\b|level\s*1|coordinator|assistant|specialist)\b",
        title,
        re.IGNORECASE,
    ):
        return 0, "Entry / Title Match"

    return None, "Exp Unlisted"


def classify_degree_requirement(description_with_lines: str) -> tuple[bool, str]:
    """
    Returns (requires_degree: bool, signal_label: str).
    True only when a Bachelor's/Master's/PhD appears as a hard requirement.
    """
    if not description_with_lines or not DEGREE_MENTION_RE.search(description_with_lines):
        return False, "No Degree Listed"

    required_section = PREFERRED_SECTION_RE.split(description_with_lines, maxsplit=1)[0]
    matches = list(DEGREE_MENTION_RE.finditer(required_section))
    if not matches:
        return False, "Degree Preferred Only"

    for m in matches:
        start = max(0, m.start() - 100)
        end = min(len(required_section), m.end() + 150)
        window = required_section[start:end]
        if DEGREE_FLEXIBLE_RE.search(window):
            return False, "No-Degree Signal"

    return True, "Degree Required"


def parse_numeric_salary(val) -> int | None:
    if val is None or val == "":
        return None
    try:
        cleaned = str(val).replace("$", "").replace(",", "").strip()
        num = float(cleaned)
        if num <= 0:
            return None
        if 15 <= num <= 150:
            return int(round(num * 2080))
        if 20000 <= num <= 400000:
            return int(round(num))
        return None
    except (TypeError, ValueError):
        return None


def extract_salary_from_text(description: str) -> tuple[int | None, int | None]:
    if not description:
        return None, None

    def _to_annual(raw: str) -> int | None:
        s = raw.strip().lower().replace(",", "")
        try:
            if s.endswith("k"):
                return int(round(float(s[:-1]) * 1000))
            return int(round(float(s)))
        except ValueError:
            return None

    # 1. Annual range: "$65,000 - $85,000", "$70k to $90k", "USD 75,000.00 - 95,000.00"
    annual_range = re.search(
        r"(?:\$|usd\s*\$?)\s*(\d{2,3}(?:,\d{3})+(?:\.\d{2})?|\d{2,3}\s*[kK])"
        r"\s*(?:-|–|—|to)\s*"
        r"(?:\$|usd\s*\$?)?\s*(\d{2,3}(?:,\d{3})+(?:\.\d{2})?|\d{2,3}\s*[kK])",
        description,
        re.IGNORECASE,
    )
    if annual_range:
        lo = _to_annual(annual_range.group(1))
        hi = _to_annual(annual_range.group(2))
        if lo and hi and 25000 <= min(lo, hi) and max(lo, hi) <= 350000:
            return min(lo, hi), max(lo, hi)

    # 2. Hourly range: "$24 - $32 / hr", "$26.50 to $34.00 per hour"
    hourly_range = re.search(
        r"\$\s*(\d{2,3}(?:\.\d{1,2})?)\s*(?:-|–|—|to)\s*\$?\s*(\d{2,3}(?:\.\d{1,2})?)"
        r"\s*(?:/\s*h(?:ou)?r|per\s+h(?:ou)?r|\bhr\b|\bhourly\b)",
        description,
        re.IGNORECASE,
    )
    if hourly_range:
        lo_h, hi_h = float(hourly_range.group(1)), float(hourly_range.group(2))
        if 15 <= min(lo_h, hi_h) and max(lo_h, hi_h) <= 150:
            return int(round(min(lo_h, hi_h) * 2080)), int(round(max(lo_h, hi_h) * 2080))

    # 3. Single annual figure near pay keywords
    single_annual = re.search(
        r"(?:salary|compensation|base\s+pay|pay\s+range|starting\s+at|annual\s+pay)[^$]{0,45}"
        r"\$\s*(\d{2,3}(?:,\d{3})+(?:\.\d{2})?|\d{2,3}\s*[kK])",
        description,
        re.IGNORECASE,
    )
    if single_annual:
        val = _to_annual(single_annual.group(1))
        if val and 25000 <= val <= 350000:
            return val, val

    # 4. Single hourly rate: "$28.50/hr"
    single_hourly = re.search(
        r"\$\s*(\d{2,3}(?:\.\d{1,2})?)\s*(?:/\s*h(?:ou)?r|per\s+h(?:ou)?r|\bhourly\b)",
        description,
        re.IGNORECASE,
    )
    if single_hourly:
        val_h = float(single_hourly.group(1))
        if 15 <= val_h <= 150:
            annual = int(round(val_h * 2080))
            return annual, annual

    return None, None


def meets_salary_floor(sal_min: int | None, sal_max: int | None) -> bool:
    high = sal_max or 0
    low = sal_min or 0
    if high == 0 and low == 0:
        return True
    return max(high, low) >= MIN_SALARY


def extract_skills_and_flags(title: str, description: str, degree_signal: str) -> tuple[list[str], list[str]]:
    text = f"{title} {description}"
    skills = [k for k, pat in SKILL_CHECKS.items() if re.search(pat, text, re.IGNORECASE)]
    flags = [k for k, pat in FLAG_CHECKS.items() if re.search(pat, text, re.IGNORECASE)]
    if degree_signal in ("No-Degree Signal", "Degree Preferred Only") and "No-Degree Signal" not in flags:
        flags.append("No-Degree Signal")
    return skills, flags


def normalize_job(
    title: str,
    company: str,
    location: str,
    apply_url: str,
    description: str,
    source_platform: str,
    salary_min=None,
    salary_max=None,
    experience_required: str | None = None,
) -> dict | None:
    if not title or not company or not apply_url:
        return None
    if not is_valid_title(title):
        FILTER_STATS["dropped_title"] += 1
        return None

    desc_with_lines = strip_html_preserve_lines(description)
    clean_desc = strip_html(description)[:4000]

    # 1. US / Remote location check
    if not is_us_or_remote_location(location or "", clean_desc):
        FILTER_STATS["dropped_location"] += 1
        return None

    # 2. Strict 0-1 year experience check
    min_yrs, parsed_exp_label = parse_experience_requirement(title, clean_desc)
    if min_yrs is not None and min_yrs > MAX_YEARS_EXPERIENCE:
        FILTER_STATS["dropped_experience"] += 1
        return None

    # 3. No hard Bachelor's/Master's/PhD requirement check
    requires_degree, degree_signal = classify_degree_requirement(desc_with_lines)
    if requires_degree:
        FILTER_STATS["dropped_degree"] += 1
        return None

    # 4. Resolve salary from API first, then fall back to description text parser
    sal_lo = parse_numeric_salary(salary_min)
    sal_hi = parse_numeric_salary(salary_max)
    if not sal_lo and not sal_hi:
        sal_lo, sal_hi = extract_salary_from_text(clean_desc)

    if not meets_salary_floor(sal_lo, sal_hi):
        FILTER_STATS["dropped_salary"] += 1
        return None

    skills, flags = extract_skills_and_flags(title, clean_desc, degree_signal)
    FILTER_STATS["kept"] += 1

    return {
        "dedup_key": make_dedup_key(title, company, apply_url),
        "title": title.strip(),
        "company": company.strip(),
        "location": (location or "Remote").strip(),
        "apply_url": apply_url.strip(),
        "description": clean_desc,
        "source_platform": source_platform,
        "salary_min": sal_lo,
        "salary_max": sal_hi,
        "experience_required": experience_required or parsed_exp_label,
        "matched_skills": skills,
        "work_flags": flags,
        "status": "new",
        "created_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
    }


def fetch_remoteok() -> list[dict]:
    jobs = []
    try:
        r = requests.get(
            "https://remoteok.com/api",
            headers={"User-Agent": "AnalystLaunchpad/1.0"},
            timeout=20,
        )
        r.raise_for_status()
        for item in r.json()[1:]:
            job = normalize_job(
                title=item.get("position", ""),
                company=item.get("company", ""),
                location=item.get("location") or "Remote",
                apply_url=item.get("url") or item.get("apply_url", ""),
                description=item.get("description", ""),
                source_platform="Remote OK",
                salary_min=item.get("salary_min"),
                salary_max=item.get("salary_max"),
            )
            if job:
                jobs.append(job)
    except Exception as e:
        print(f"[Remote OK] error: {e}")
    return jobs


def fetch_jobicy() -> list[dict]:
    jobs = []
    for tag in ("data", "analytics", "business"):
        try:
            r = requests.get(
                f"https://jobicy.com/api/v2/remote-jobs?count=50&tag={tag}",
                timeout=20,
            )
            r.raise_for_status()
            for item in r.json().get("jobs", []):
                job = normalize_job(
                    title=item.get("jobTitle", ""),
                    company=item.get("companyName", ""),
                    location=item.get("jobGeo") or "Remote",
                    apply_url=item.get("url", ""),
                    description=item.get("jobDescription", ""),
                    source_platform="Jobicy",
                    salary_min=item.get("annualSalaryMin"),
                    salary_max=item.get("annualSalaryMax"),
                )
                if job:
                    jobs.append(job)
        except Exception as e:
            print(f"[Jobicy:{tag}] error: {e}")
    return jobs


def fetch_remotive() -> list[dict]:
    jobs = []
    try:
        r = requests.get(
            "https://remotive.com/api/remote-jobs?category=data&limit=100",
            timeout=20,
        )
        r.raise_for_status()
        for item in r.json().get("jobs", []):
            job = normalize_job(
                title=item.get("title", ""),
                company=item.get("company_name", ""),
                location=item.get("candidate_required_location") or "Remote",
                apply_url=item.get("url", ""),
                description=item.get("description", ""),
                source_platform="Remotive",
            )
            if job:
                jobs.append(job)
    except Exception as e:
        print(f"[Remotive] error: {e}")
    return jobs


def fetch_arbeitnow() -> list[dict]:
    jobs = []
    try:
        r = requests.get("https://www.arbeitnow.com/api/job-board-api", timeout=20)
        r.raise_for_status()
        for item in r.json().get("data", []):
            loc = item.get("location") or ("Remote" if item.get("remote") else "")
            job = normalize_job(
                title=item.get("title", ""),
                company=item.get("company_name", ""),
                location=loc,
                apply_url=item.get("url", ""),
                description=item.get("description", ""),
                source_platform="Arbeitnow",
            )
            if job:
                jobs.append(job)
    except Exception as e:
        print(f"[Arbeitnow] error: {e}")
    return jobs


def fetch_himalayas() -> list[dict]:
    jobs = []
    for offset in (0, 50):
        try:
            r = requests.get(
                f"https://himalayas.app/jobs/api?limit=50&offset={offset}",
                timeout=20,
            )
            r.raise_for_status()
            for item in r.json().get("jobs", []):
                loc_list = item.get("locationRestrictions") or []
                loc = ", ".join(loc_list) if loc_list else "Remote"
                job = normalize_job(
                    title=item.get("title", ""),
                    company=item.get("companyName", ""),
                    location=loc,
                    apply_url=item.get("applicationLink") or item.get("guid", ""),
                    description=item.get("description", ""),
                    source_platform="Himalayas",
                    salary_min=item.get("minSalary"),
                    salary_max=item.get("maxSalary"),
                )
                if job:
                    jobs.append(job)
        except Exception as e:
            print(f"[Himalayas:offset={offset}] error: {e}")
    return jobs


def fetch_weworkremotely() -> list[dict]:
    jobs = []
    try:
        r = requests.get("https://weworkremotely.com/remote-jobs.rss", timeout=20)
        r.raise_for_status()
        root = ET.fromstring(r.content)
        for item in root.findall("./channel/item"):
            raw_title = item.findtext("title") or ""
            link = item.findtext("link") or ""
            desc = item.findtext("description") or ""
            region = item.findtext("region") or "Remote"

            if ":" in raw_title:
                company, title = raw_title.split(":", 1)
            else:
                company, title = "We Work Remotely", raw_title

            job = normalize_job(
                title=title.strip(),
                company=company.strip(),
                location=region.strip(),
                apply_url=link.strip(),
                description=desc,
                source_platform="We Work Remotely",
            )
            if job:
                jobs.append(job)
    except Exception as e:
        print(f"[We Work Remotely] error: {e}")
    return jobs


def fetch_greenhouse() -> list[dict]:
    jobs = []
    for slug in GREENHOUSE_BOARDS:
        try:
            r = requests.get(
                f"https://boards-api.greenhouse.io/v1/boards/{slug}/jobs?content=true",
                timeout=15,
            )
            if r.status_code != 200:
                continue
            for item in r.json().get("jobs", []):
                loc = (item.get("location") or {}).get("name") or "Remote"
                job = normalize_job(
                    title=item.get("title", ""),
                    company=slug.title(),
                    location=loc,
                    apply_url=item.get("absolute_url", ""),
                    description=item.get("content", ""),
                    source_platform="Greenhouse",
                )
                if job:
                    jobs.append(job)
        except Exception as e:
            print(f"[Greenhouse:{slug}] error: {e}")
    return jobs


def fetch_lever() -> list[dict]:
    jobs = []
    for slug in LEVER_BOARDS:
        try:
            r = requests.get(
                f"https://api.lever.co/v0/postings/{slug}?mode=json",
                timeout=15,
            )
            if r.status_code != 200:
                continue
            for item in r.json():
                loc = (item.get("categories") or {}).get("location") or "Remote"
                job = normalize_job(
                    title=item.get("text", ""),
                    company=slug.title(),
                    location=loc,
                    apply_url=item.get("hostedUrl", ""),
                    description=item.get("descriptionPlain", "") or item.get("description", ""),
                    source_platform="Lever",
                )
                if job:
                    jobs.append(job)
        except Exception as e:
            print(f"[Lever:{slug}] error: {e}")
    return jobs


def fetch_ashby() -> list[dict]:
    jobs = []
    for slug in ASHBY_BOARDS:
        try:
            r = requests.get(
                f"https://api.ashbyhq.com/posting-api/job-board/{slug}",
                timeout=15,
            )
            if r.status_code != 200:
                continue
            for item in r.json().get("jobs", []):
                loc = item.get("location") or "Remote"
                if item.get("isRemote") and not NON_US_LOCATION_RE.search(loc):
                    loc = f"Remote ({loc})" if loc and loc.lower() != "remote" else "Remote"
                job = normalize_job(
                    title=item.get("title", ""),
                    company=slug.title(),
                    location=loc,
                    apply_url=item.get("jobUrl", ""),
                    description=item.get("descriptionHtml", "") or item.get("descriptionPlain", ""),
                    source_platform="Ashby",
                )
                if job:
                    jobs.append(job)
        except Exception as e:
            print(f"[Ashby:{slug}] error: {e}")
    return jobs


def fetch_workable() -> list[dict]:
    jobs = []
    for slug in WORKABLE_BOARDS:
        try:
            r = requests.get(
                f"https://apply.workable.com/api/v1/widget/accounts/{slug}",
                timeout=15,
            )
            if r.status_code != 200:
                continue
            for item in r.json().get("jobs", []):
                country = item.get("country") or ""
                city = item.get("city") or ""
                loc = "Remote" if item.get("telecommuting") else f"{city}, {country}".strip(", ") or "Remote"
                job = normalize_job(
                    title=item.get("title", ""),
                    company=slug.title(),
                    location=loc,
                    apply_url=item.get("url", ""),
                    description=item.get("description", ""),
                    source_platform="Workable",
                )
                if job:
                    jobs.append(job)
        except Exception as e:
            print(f"[Workable:{slug}] error: {e}")
    return jobs


def fetch_adzuna() -> list[dict]:
    if not (ADZUNA_APP_ID and ADZUNA_APP_KEY):
        return []
    jobs = []
    queries = [
        ("entry level data analyst", "remote"),
        ("junior data analyst", "remote"),
        ("associate data analyst", "remote"),
        ("reporting analyst", "remote"),
        ("data specialist", "remote"),
        ("operations analyst", "remote"),
        ("fraud compliance analyst", "remote"),
        ("data analyst", "Tucson, AZ"),
        ("data analyst", "Portland, ME"),
    ]
    for what, where in queries:
        for page in (1, 2):
            try:
                r = requests.get(
                    f"https://api.adzuna.com/v1/api/jobs/us/search/{page}",
                    params={
                        "app_id": ADZUNA_APP_ID,
                        "app_key": ADZUNA_APP_KEY,
                        "what": what,
                        "where": where,
                        "results_per_page": 30,
                    },
                    timeout=20,
                )
                r.raise_for_status()
                results = r.json().get("results", [])
                if not results:
                    break
                for item in results:
                    job = normalize_job(
                        title=item.get("title", ""),
                        company=(item.get("company") or {}).get("display_name", ""),
                        location=(item.get("location") or {}).get("display_name", where),
                        apply_url=item.get("redirect_url", ""),
                        description=item.get("description", ""),
                        source_platform="Adzuna",
                        salary_min=item.get("salary_min"),
                        salary_max=item.get("salary_max"),
                    )
                    if job:
                        jobs.append(job)
            except Exception as e:
                print(f"[Adzuna '{what}' p{page}] error: {e}")
    return jobs


def fetch_usajobs() -> list[dict]:
    if not (USAJOBS_API_KEY and USAJOBS_EMAIL):
        return []
    jobs = []
    headers = {
        "User-Agent": USAJOBS_EMAIL,
        "Authorization-Key": USAJOBS_API_KEY,
    }
    for kw in ("data analyst", "management and program analyst", "compliance analyst"):
        try:
            r = requests.get(
                "https://data.usajobs.gov/api/search",
                headers=headers,
                params={"Keyword": kw, "ResultsPerPage": 25},
                timeout=20,
            )
            r.raise_for_status()
            items = r.json().get("SearchResult", {}).get("SearchResultItems", [])
            for entry in items:
                d = entry.get("MatchedObjectDescriptor", {})
                rem = (d.get("PositionRemuneration") or [{}])[0]
                loc = d.get("PositionLocationDisplay") or "Remote"
                job = normalize_job(
                    title=d.get("PositionTitle", ""),
                    company=d.get("OrganizationName", "US Federal Government"),
                    location=loc,
                    apply_url=d.get("PositionURI", ""),
                    description=d.get("QualificationSummary", ""),
                    source_platform="USAJOBS",
                    salary_min=rem.get("MinimumRange"),
                    salary_max=rem.get("MaximumRange"),
                )
                if job:
                    jobs.append(job)
        except Exception as e:
            print(f"[USAJOBS '{kw}'] error: {e}")
    return jobs


def fetch_jsearch() -> list[dict]:
    if not RAPIDAPI_KEY:
        return []
    jobs = []
    hour_utc = datetime.datetime.now(datetime.timezone.utc).hour
    date_posted = "today" if hour_utc < 6 else "week"
    queries = [
        "entry level data analyst remote",
        "junior data analyst remote",
        "associate data analyst remote",
        "SQL reporting analyst remote",
        "fraud compliance analyst remote",
        "data specialist remote",
        "data analyst Tucson AZ",
    ]
    headers = {
        "X-RapidAPI-Key": RAPIDAPI_KEY,
        "X-RapidAPI-Host": "jsearch.p.rapidapi.com",
    }
    for q in queries:
        try:
            r = requests.get(
                "https://jsearch.p.rapidapi.com/search",
                headers=headers,
                params={"query": q, "page": "1", "num_pages": "2", "date_posted": date_posted},
                timeout=20,
            )
            r.raise_for_status()
            for item in r.json().get("data", []):
                city = item.get("job_city") or ""
                state = item.get("job_state") or ""
                country = item.get("job_country") or ""
                is_remote = item.get("job_is_remote")
                loc = "Remote" if is_remote else f"{city}, {state} {country}".strip(", ") or "Remote"
                job = normalize_job(
                    title=item.get("job_title", ""),
                    company=item.get("employer_name", ""),
                    location=loc,
                    apply_url=item.get("job_apply_link", ""),
                    description=item.get("job_description", ""),
                    source_platform="JSearch",
                    salary_min=item.get("job_min_salary"),
                    salary_max=item.get("job_max_salary"),
                )
                if job:
                    jobs.append(job)
        except Exception as e:
            print(f"[JSearch '{q}'] error: {e}")
    return jobs


def expire_stale_jobs():
    """Marks unswiped ('new') jobs older than 21 days as 'expired'."""
    cutoff = (datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(days=21)).isoformat()
    try:
        supabase.table("jobs").update({"status": "expired"}).eq("status", "new").lt("created_at", cutoff).execute()
        print("Stale job cleanup complete.")
    except Exception as e:
        print(f"[Cleanup] error: {e}")


def main():
    expire_stale_jobs()

    all_jobs: list[dict] = []
    for fetcher in (
        fetch_remoteok,
        fetch_jobicy,
        fetch_remotive,
        fetch_arbeitnow,
        fetch_himalayas,
        fetch_weworkremotely,
        fetch_greenhouse,
        fetch_lever,
        fetch_ashby,
        fetch_workable,
        fetch_adzuna,
        fetch_usajobs,
        fetch_jsearch,
    ):
        found = fetcher()
        print(f"{fetcher.__name__}: {len(found)} matched")
        all_jobs.extend(found)

    print(f"Filter summary: {FILTER_STATS}")

    unique_by_key = {}
    for job in all_jobs:
        unique_by_key[job["dedup_key"]] = job

    payload = list(unique_by_key.values())
    print(f"Total unique jobs to upsert: {len(payload)}")

    if not payload:
        return

    try:
        supabase.table("jobs").upsert(payload, on_conflict="dedup_key", ignore_duplicates=True).execute()
        print("Supabase upsert complete.")
    except Exception as e:
        print(f"Supabase upsert error: {e}")


if __name__ == "__main__":
    main()
