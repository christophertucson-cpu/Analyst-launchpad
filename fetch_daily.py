import os
import re
import html
import hashlib
import datetime
import xml.etree.ElementTree as ET
import requests
from supabase import create_client, Client

SUPABASE_URL = (os.getenv("SUPABASE_URL") or "").strip()
SUPABASE_KEY = (os.getenv("SUPABASE_SECRET_KEY") or os.getenv("SUPABASE_KEY") or "").strip()
ADZUNA_APP_ID = (os.getenv("ADZUNA_APP_ID") or "").strip()
ADZUNA_APP_KEY = (os.getenv("ADZUNA_APP_KEY") or "").strip()

TARGET_KEYWORDS = [
    # Core Data & BI Roles
    "data analyst",
    "reporting analyst",
    "sql analyst",
    "business intelligence",
    "bi analyst",
    "junior analyst",
    "insights analyst",
    "analytics associate",
    "data specialist",
    "data coordinator",
    "data quality analyst",
    "data governance analyst",
    "database analyst",
    "metrics analyst",
    # Business, Operations & Systems Roles
    "business analyst",
    "business systems analyst",
    "operations analyst",
    "revenue operations analyst",
    "revops analyst",
    "product analyst",
    "marketing analyst",
    "pricing analyst",
    "supply chain analyst",
    "logistics analyst",
    "workforce analyst",
    "capacity analyst",
    # Finance, Risk, Compliance & Healthcare Roles
    "financial analyst",
    "credit analyst",
    "risk analyst",
    "fraud analyst",
    "aml analyst",
    "anti-money laundering",
    "compliance analyst",
    "claims analyst",
    "healthcare analyst",
    "clinical data analyst",
    "population health analyst",
    "research analyst",
    "quantitative analyst",
]

BLOCKED_TITLE_RE = re.compile(
    r"\b(senior|sr\.?|lead|principal|manager|director|staff|ii|iii|iv|mid[-\s]?level|intern|internship|vp|vice\s+president|head\s+of)\b",
    re.IGNORECASE,
)

BLOCKED_DEGREE_RE = re.compile(
    r"(bachelor'?s?|master'?s?|4[-\s]?year\s+degree|four[-\s]?year\s+degree|"
    r"undergraduate\s+degree|college\s+degree|university\s+degree|"
    r"\bb\.?s\.?\b|\bb\.?a\.?\b|\bm\.?s\.?\b|\bmba\b)",
    re.IGNORECASE,
)

DEGREE_WAIVED_RE = re.compile(
    r"(or\s+equivalent(\s+work|\s+practical|\s+professional)?\s+experience|"
    r"experience\s+in\s+lieu\s+of\s+(a\s+)?degree|"
    r"no\s+degree\s+required|"
    r"degree\s+(is\s+)?preferred|"
    r"degree\s+(is\s+)?a\s+plus)",
    re.IGNORECASE,
)

BLOCKED_CLEARANCE_RE = re.compile(
    r"\b(ts/sci|top\s+secret|secret\s+clearance|security\s+clearance|polygraph|geoint|socet\s*gxp)\b",
    re.IGNORECASE,
)

DASH_CHARS = r"[\-\u2010-\u2015\u2212]"

BLOCKED_EXPERIENCE_RE = re.compile(
    rf"(\b(?:[2-9]|1\d)\+?\s*(?:(?:{DASH_CHARS}|to)\s*(?:[2-9]|1\d)\+?)?\s*(?:years?|yrs?)\.?\s*"
    rf"(?:(?:of\s+)?(?:[\w/,-]+\s+){{0,4}}experience|\bin\b)|"
    rf"\b(?:minimum|at\s+least)\s+(?:of\s+)?(?:[2-9]|1\d)\+?\s*(?:years?|yrs?))",
    re.IGNORECASE,
)

EXPERIENCE_EXTRACT_RE = re.compile(
    rf"\b(0\s*(?:{DASH_CHARS}|to)\s*1\s*(?:years?|yrs?)|"
    rf"1\+?\s*(?:year|yr)|"
    rf"no\s+(?:prior\s+)?experience(?:\s+required)?|"
    rf"entry[-\s]?level|junior)\b",
    re.IGNORECASE,
)

USER_SKILL_PATTERNS = {
    "SQL": re.compile(r"\bsql\b", re.IGNORECASE),
    "BigQuery": re.compile(r"\bbigquery\b", re.IGNORECASE),
    "MySQL": re.compile(r"\bmysql\b", re.IGNORECASE),
    "PostgreSQL": re.compile(r"\bpostgres(?:ql)?\b", re.IGNORECASE),
    "Python": re.compile(r"\bpython\b", re.IGNORECASE),
    "pandas": re.compile(r"\bpandas\b", re.IGNORECASE),
    "Tableau": re.compile(r"\btableau\b", re.IGNORECASE),
    "Power BI": re.compile(r"\bpower\s*bi\b", re.IGNORECASE),
    "Excel": re.compile(r"\b(?:excel|spreadsheets?|google\s*sheets)\b", re.IGNORECASE),
    "ETL / Pipelines": re.compile(r"\b(?:etl|data\s*pipelines?|ingestion|data\s*warehouse)\b", re.IGNORECASE),
    "APIs": re.compile(r"\b(?:apis?|rest\s*api|json)\b", re.IGNORECASE),
    "Data QA / Privacy": re.compile(r"\b(?:data\s*quality|qa|reconcil|pii|privacy|compliance)\b", re.IGNORECASE),
    "KPI / Reporting": re.compile(r"\b(?:kpis?|dashboards?|reporting|variance)\b", re.IGNORECASE),
}

WORK_FLAG_PATTERNS = {
    "Contractor / 1099": re.compile(r"\b(?:contractor|1099|independent\s+contractor|c2c|corp[-\s]to[-\s]corp)\b", re.IGNORECASE),
    "Travel Required": re.compile(r"\b(?:travel\s+(?:is\s+)?required|traveling\s+in|onsite\s+projects|up\s+to\s+\d+%\s+travel)\b", re.IGNORECASE),
    "Hybrid": re.compile(r"\bhybrid\b", re.IGNORECASE),
    "Part-Time": re.compile(r"\bpart[-\s]?time\b", re.IGNORECASE),
}

MIN_SALARY = 47000


def clean_html_text(raw: str) -> str:
    text = html.unescape(raw or "")
    text = re.sub(r"<[^>]+>", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def make_dedup_key(company: str, title: str) -> str:
    clean_c = re.sub(r"[^a-z0-9]", "", (company or "").lower())
    clean_t = re.sub(r"[^a-z0-9]", "", (title or "").lower())
    return hashlib.sha256(f"{clean_c}_{clean_t}".encode("utf-8")).hexdigest()[:24]


def extract_experience(title: str, clean_desc: str) -> str:
    combined = f"{title} {clean_desc}"
    match = EXPERIENCE_EXTRACT_RE.search(combined)
    if not match:
        return "Not Specified (0–1 Yr Filter)"
    found = match.group(1).strip().lower()
    if "no" in found:
        return "No Experience Required"
    if "0" in found or "1" in found:
        return "0–1 Year"
    return "Entry-Level / Junior"


def extract_matched_skills(title: str, clean_desc: str) -> list[str]:
    combined = f"{title} {clean_desc}"
    return [label for label, pat in USER_SKILL_PATTERNS.items() if pat.search(combined)]


def extract_work_flags(title: str, clean_desc: str) -> list[str]:
    combined = f"{title} {clean_desc}"
    return [label for label, pat in WORK_FLAG_PATTERNS.items() if pat.search(combined)]


def matches_criteria(
    title: str,
    description: str,
    salary_min: float | None,
    location: str = "",
    require_remote: bool = False,
) -> bool:
    t_lower = (title or "").lower()
    desc = clean_html_text(description)

    if BLOCKED_TITLE_RE.search(title or ""):
        return False

    if not any(kw in t_lower for kw in TARGET_KEYWORDS):
        return False

    if BLOCKED_CLEARANCE_RE.search(f"{title} {desc}"):
        return False

    loc_check = f"{title} {location} {desc[:600]}".lower()
    if require_remote and "remote" not in loc_check:
        return False
    if "remote" not in loc_check and "tucson" not in loc_check:
        return False

    if salary_min and float(salary_min) > 0 and float(salary_min) < MIN_SALARY:
        return False

    if BLOCKED_DEGREE_RE.search(desc) and not DEGREE_WAIVED_RE.search(desc):
        return False

    if BLOCKED_EXPERIENCE_RE.search(desc):
        return False

    return True


def normalize_job(
    title: str,
    company: str,
    location: str,
    url: str,
    description: str,
    source: str,
    salary_min: float | None = None,
    salary_max: float | None = None,
    posted_at: str | None = None,
) -> dict:
    clean_title = (title or "Junior Data Analyst").strip()
    clean_desc = clean_html_text(description)[:4000]
    sal_min_int = int(float(salary_min)) if salary_min else MIN_SALARY
    sal_max_int = int(float(salary_max)) if salary_max else sal_min_int

    no_deg = bool(DEGREE_WAIVED_RE.search(clean_desc)) or not bool(BLOCKED_DEGREE_RE.search(clean_desc))

    return {
        "dedup_key": make_dedup_key(company, clean_title),
        "title": clean_title,
        "company": (company or "Unknown").strip(),
        "location": (location or "Remote").strip(),
        "salary_min": sal_min_int,
        "salary_max": sal_max_int,
        "no_degree_verified": no_deg,
        "experience_required": extract_experience(clean_title, clean_desc),
        "matched_skills": extract_matched_skills(clean_title, clean_desc),
        "work_flags": extract_work_flags(clean_title, clean_desc),
        "apply_url": (url or "").strip(),
        "description": clean_desc,
        "source_platform": source,
        "created_at": posted_at or datetime.datetime.now(datetime.timezone.utc).isoformat(),
    }
    def fetch_adzuna() -> list[dict]:
    if not ADZUNA_APP_ID or not ADZUNA_APP_KEY:
        print("[Adzuna] Skipped (ADZUNA_APP_ID or ADZUNA_APP_KEY not set)")
        return []

    searches = [
        {"what": "remote junior data analyst", "where": "United States", "remote_only": True, "pages": [1, 2]},
        {"what": "remote entry level data analyst", "where": "United States", "remote_only": True, "pages": [1, 2]},
        {"what": "remote reporting analyst", "where": "United States", "remote_only": True, "pages": [1, 2]},
        {"what": "remote business intelligence analyst", "where": "United States", "remote_only": True, "pages": [1]},
        {"what": "remote operations analyst", "where": "United States", "remote_only": True, "pages": [1]},
        {"what": "remote compliance analyst", "where": "United States", "remote_only": True, "pages": [1]},
        {"what": "remote fraud analyst", "where": "United States", "remote_only": True, "pages": [1]},
        {"what": "remote data specialist", "where": "United States", "remote_only": True, "pages": [1]},
        {"what": "data analyst", "where": "Tucson, AZ", "remote_only": False, "pages": [1, 2]},
        {"what": "business analyst", "where": "Tucson, AZ", "remote_only": False, "pages": [1]},
        {"what": "operations analyst", "where": "Tucson, AZ", "remote_only": False, "pages": [1]},
    ]

    jobs = []
    for s in searches:
        for page in s["pages"]:
            try:
                resp = requests.get(
                    f"https://api.adzuna.com/v1/api/jobs/us/search/{page}",
                    params={
                        "app_id": ADZUNA_APP_ID,
                        "app_key": ADZUNA_APP_KEY,
                        "results_per_page": 50,
                        "what": s["what"],
                        "where": s["where"],
                        "what_exclude": "senior lead principal manager director intern",
                        "max_days_old": 30,
                        "content-type": "application/json",
                    },
                    timeout=20,
                )
                resp.raise_for_status()
                for item in resp.json().get("results", []):
                    title = item.get("title", "")
                    desc = item.get("description", "")
                    sal_min = item.get("salary_min")
                    sal_max = item.get("salary_max")
                    raw_loc = item.get("location", {}).get("display_name", s["where"])
                    if matches_criteria(title, desc, sal_min, raw_loc, require_remote=s["remote_only"]):
                        jobs.append(
                            normalize_job(
                                title=title,
                                company=item.get("company", {}).get("display_name", ""),
                                location="Remote" if s["remote_only"] else raw_loc,
                                url=item.get("redirect_url", ""),
                                description=desc,
                                source="Adzuna",
                                salary_min=sal_min,
                                salary_max=sal_max,
                                posted_at=item.get("created"),
                            )
                        )
            except Exception as e:
                print(f"[Adzuna:{s['what']}:p{page}] Error: {e}")
    return jobs


def fetch_himalayas() -> list[dict]:
    jobs = []
    queries = [
        "data analyst",
        "reporting analyst",
        "business intelligence",
        "operations analyst",
        "business analyst",
        "fraud analyst",
        "compliance analyst",
        "data specialist",
    ]
    for query in queries:
        try:
            resp = requests.get(
                "https://himalayas.app/jobs/api/search",
                params={
                    "q": query,
                    "country": "US",
                    "seniority": "Entry-level",
                    "sort": "recent",
                },
                headers={"User-Agent": "JobTrackerBot/1.0"},
                timeout=20,
            )
            resp.raise_for_status()
            for item in resp.json().get("jobs", []):
                title = item.get("title", "")
                desc = item.get("description") or item.get("excerpt") or ""
                sal_min = item.get("minSalary") or None
                sal_max = item.get("maxSalary") or None
                if matches_criteria(title, desc, sal_min, "Remote"):
                    jobs.append(
                        normalize_job(
                            title=title,
                            company=item.get("companyName", ""),
                            location="Remote",
                            url=item.get("applicationLink") or item.get("guid") or "",
                            description=desc,
                            source="Himalayas",
                            salary_min=sal_min,
                            salary_max=sal_max,
                        )
                    )
        except Exception as e:
            print(f"[Himalayas:{query}] Error: {e}")
    return jobs


def fetch_themuse() -> list[dict]:
    jobs = []
    categories = ["Data and Analytics", "Business Operations", "Finance"]
    for cat in categories:
        for page in [1, 2, 3]:
            try:
                resp = requests.get(
                    "https://www.themuse.com/api/public/jobs",
                    params={
                        "category": cat,
                        "level": "Entry Level",
                        "page": page,
                    },
                    headers={"User-Agent": "JobTrackerBot/1.0"},
                    timeout=20,
                )
                resp.raise_for_status()
                for item in resp.json().get("results", []):
                    title = item.get("name", "")
                    desc = item.get("contents", "")
                    locs = [l.get("name", "") for l in item.get("locations", [])]
                    loc_str = ", ".join(locs) if locs else "Remote"
                    if "remote" not in loc_str.lower() and "tucson" not in loc_str.lower():
                        continue
                    if matches_criteria(title, desc, None, loc_str):
                        jobs.append(
                            normalize_job(
                                title=title,
                                company=item.get("company", {}).get("name", ""),
                                location="Remote" if "remote" in loc_str.lower() else loc_str,
                                url=item.get("refs", {}).get("landing_page", ""),
                                description=desc,
                                source="The Muse",
                                posted_at=item.get("publication_date"),
                            )
                        )
            except Exception as e:
                print(f"[TheMuse:{cat}:p{page}] Error: {e}")
    return jobs


def fetch_arbeitnow() -> list[dict]:
    jobs = []
    for page in [1, 2, 3, 4]:
        try:
            resp = requests.get(
                f"https://www.arbeitnow.com/api/job-board-api?page={page}",
                headers={"User-Agent": "JobTrackerBot/1.0"},
                timeout=20,
            )
            resp.raise_for_status()
            for item in resp.json().get("data", []):
                if not item.get("remote"):
                    continue
                title = item.get("title", "")
                desc = item.get("description", "")
                if matches_criteria(title, desc, None, "Remote"):
                    jobs.append(
                        normalize_job(
                            title=title,
                            company=item.get("company_name", ""),
                            location="Remote",
                            url=item.get("url", ""),
                            description=desc,
                            source="Arbeitnow",
                        )
                    )
        except Exception as e:
            print(f"[Arbeitnow:p{page}] Error: {e}")
    return jobs


def fetch_workingnomads() -> list[dict]:
    jobs = []
    try:
        resp = requests.get(
            "https://www.workingnomads.com/api/exposed_jobs/",
            headers={"User-Agent": "JobTrackerBot/1.0"},
            timeout=20,
        )
        resp.raise_for_status()
        for item in resp.json():
            title = item.get("title", "")
            desc = item.get("description", "")
            loc = item.get("location") or "Remote"
            if matches_criteria(title, desc, None, loc):
                jobs.append(
                    normalize_job(
                        title=title,
                        company=item.get("company_name", ""),
                        location=loc,
                        url=item.get("url", ""),
                        description=desc,
                        source="WorkingNomads",
                        posted_at=item.get("pub_date"),
                    )
                )
    except Exception as e:
        print(f"[WorkingNomads] Error: {e}")
    return jobs


def fetch_weworkremotely() -> list[dict]:
    feeds = [
        "https://weworkremotely.com/categories/remote-programming-jobs.rss",
        "https://weworkremotely.com/categories/all-other-remote-jobs.rss",
        "https://weworkremotely.com/categories/remote-business-exec-management-jobs.rss",
    ]
    jobs = []
    for feed_url in feeds:
        try:
            resp = requests.get(
                feed_url,
                headers={"User-Agent": "JobTrackerBot/1.0"},
                timeout=20,
            )
            resp.raise_for_status()
            root = ET.fromstring(resp.content)
            for item in root.findall("./channel/item"):
                raw_title = item.findtext("title") or ""
                if ":" in raw_title:
                    company, title = [part.strip() for part in raw_title.split(":", 1)]
                else:
                    company, title = "Unknown", raw_title.strip()
                desc = item.findtext("description") or ""
                link = item.findtext("link") or ""
                if matches_criteria(title, desc, None, "Remote"):
                    jobs.append(
                        normalize_job(
                            title=title,
                            company=company,
                            location="Remote",
                            url=link,
                            description=desc,
                            source="WeWorkRemotely",
                        )
                    )
        except Exception as e:
            print(f"[WeWorkRemotely] Error: {e}")
    return jobs


def fetch_remoteok() -> list[dict]:
    jobs = []
    try:
        resp = requests.get(
            "https://remoteok.com/api",
            headers={"User-Agent": "JobTrackerBot/1.0"},
            timeout=20,
        )
        resp.raise_for_status()
        for item in resp.json()[1:]:
            title = item.get("position", "")
            desc = item.get("description", "")
            sal_min = item.get("salary_min") or None
            sal_max = item.get("salary_max") or None
            loc = item.get("location") or "Remote"
            if matches_criteria(title, desc, sal_min, loc):
                jobs.append(
                    normalize_job(
                        title=title,
                        company=item.get("company", ""),
                        location=loc,
                        url=item.get("url") or item.get("apply_url", ""),
                        description=desc,
                        source="RemoteOK",
                        salary_min=sal_min,
                        salary_max=sal_max,
                        posted_at=item.get("date"),
                    )
                )
    except Exception as e:
        print(f"[RemoteOK] Error: {e}")
    return jobs


def fetch_jobicy() -> list[dict]:
    jobs = []
    for tag in ["data", "analytics", "finance"]:
        try:
            resp = requests.get(
                f"https://jobicy.com/api/v2/remote-jobs?count=50&tag={tag}",
                headers={"User-Agent": "JobTrackerBot/1.0"},
                timeout=20,
            )
            resp.raise_for_status()
            for item in resp.json().get("jobs", []):
                title = item.get("jobTitle", "")
                desc = item.get("jobDescription", "")
                sal_min = item.get("annualSalaryMin") or None
                sal_max = item.get("annualSalaryMax") or None
                loc = item.get("jobGeo") or "Remote"
                if matches_criteria(title, desc, sal_min, loc):
                    jobs.append(
                        normalize_job(
                            title=title,
                            company=item.get("companyName", ""),
                            location=loc,
                            url=item.get("url", ""),
                            description=desc,
                            source="Jobicy",
                            salary_min=sal_min,
                            salary_max=sal_max,
                            posted_at=item.get("pubDate"),
                        )
                    )
        except Exception as e:
            print(f"[Jobicy:{tag}] Error: {e}")
    return jobs


def fetch_remotive() -> list[dict]:
    jobs = []
    for cat in ["data", "business", "finance-legal"]:
        try:
            resp = requests.get(
                f"https://remotive.com/api/remote-jobs?category={cat}&limit=50",
                headers={"User-Agent": "JobTrackerBot/1.0"},
                timeout=20,
            )
            resp.raise_for_status()
            for item in resp.json().get("jobs", []):
                title = item.get("title", "")
                desc = item.get("description", "")
                loc = item.get("candidate_required_location") or "Remote"
                if matches_criteria(title, desc, None, loc):
                    jobs.append(
                        normalize_job(
                            title=title,
                            company=item.get("company_name", ""),
                            location=loc,
                            url=item.get("url", ""),
                            description=desc,
                            source="Remotive",
                            posted_at=item.get("publication_date"),
                        )
                    )
        except Exception as e:
            print(f"[Remotive:{cat}] Error: {e}")
    return jobs


def fetch_jsearch() -> list[dict]:
    api_key = os.getenv("RAPIDAPI_KEY")
    if not api_key:
        print("[JSearch] Skipped (RAPIDAPI_KEY not set)")
        return []

    queries = [
        "junior data analyst remote",
        "entry level data analyst remote",
        "reporting analyst remote",
        "sql analyst remote",
        "junior business analyst remote",
        "aml analyst remote",
        "fraud analyst remote",
        "operations analyst remote",
        "data analyst Tucson AZ",
    ]

    headers = {
        "X-RapidAPI-Key": api_key,
        "X-RapidAPI-Host": "jsearch.p.rapidapi.com",
    }
    jobs = []
    for q in queries:
        try:
            resp = requests.get(
                "https://jsearch.p.rapidapi.com/search",
                headers=headers,
                params={
                    "query": q,
                    "page": "1",
                    "num_pages": "1",
                    "date_posted": "week",
                    "job_requirements": "no_degree,under_3_years_experience",
                },
                timeout=20,
            )
            resp.raise_for_status()
            for item in resp.json().get("data", []):
                title = item.get("job_title", "")
                desc = item.get("job_description", "")
                sal_min = item.get("job_min_salary")
                sal_max = item.get("job_max_salary")
                if sal_min and item.get("job_salary_period") == "HOUR":
                    sal_min = sal_min * 2080
                    sal_max = (sal_max * 2080) if sal_max else None

                loc = (
                    "Remote"
                    if item.get("job_is_remote")
                    else f"{item.get('job_city', '')}, {item.get('job_state', '')}".strip(", ")
                )
                if matches_criteria(title, desc, sal_min, loc):
                    jobs.append(
                        normalize_job(
                            title=title,
                            company=item.get("employer_name", ""),
                            location=loc,
                            url=item.get("job_apply_link", ""),
                            description=desc,
                            source=item.get("job_publisher", "JSearch"),
                            salary_min=sal_min,
                            salary_max=sal_max,
                            posted_at=item.get("job_posted_at_datetime_utc"),
                        )
                    )
        except Exception as e:
            print(f"[JSearch:{q}] Error: {e}")
    return jobs


def generate_daily_drill(supabase: Client):
    today = datetime.date.today()
    drills = [
        {
            "tool_focus": "SQL (SQLite / BigQuery)",
            "scenario_title": "Fleet Maintenance Cost Anomaly",
            "business_question": "Query table `drill_data` to calculate each vehicle's total repair spend, service count, and flag vehicles whose total spend exceeds $500.",
            "dataset_csv": "vehicle_id,service_date,part_category,cost\nV101,2026-09-01,Brakes,210\nV101,2026-10-01,Transmission,185\nV101,2026-11-01,Cooling,540\nV102,2026-09-05,Oil,75\nV102,2026-10-05,Tires,420\nV102,2026-11-05,Brakes,190",
            "hints": "Use GROUP BY vehicle_id with SUM(cost) and HAVING SUM(cost) > 500.",
            "expected_sql": "SELECT vehicle_id, COUNT(*) AS visits, SUM(cost) AS total_cost\nFROM drill_data\nGROUP BY vehicle_id\nHAVING SUM(cost) > 500\nORDER BY total_cost DESC;",
        },
        {
            "tool_focus": "SQL (SQLite / BigQuery)",
            "scenario_title": "Hospitality Labor-to-Sales Ratio",
            "business_question": "Query `drill_data` (deduplicating identical `shift_id` rows first) to compute total labor cost and labor % of net sales by `daypart`.",
            "dataset_csv": "shift_id,daypart,hours_worked,hourly_rate,net_sales\nS1,Lunch,18,17.50,1420\nS1,Lunch,18,17.50,1420\nS2,Dinner,26,18.00,2650\nS3,Breakfast,12,16.50,610\nS4,Dinner,24,18.50,2480",
            "hints": "Use a CTE with SELECT DISTINCT shift_id, daypart, hours_worked, hourly_rate, net_sales before aggregating.",
            "expected_sql": "WITH clean_shifts AS (\n  SELECT DISTINCT shift_id, daypart, hours_worked, hourly_rate, net_sales\n  FROM drill_data\n)\nSELECT daypart,\n       ROUND(SUM(hours_worked * hourly_rate), 2) AS labor_cost,\n       SUM(net_sales) AS total_sales,\n       ROUND(100.0 * SUM(hours_worked * hourly_rate) / SUM(net_sales), 1) AS labor_pct\nFROM clean_shifts\nGROUP BY daypart\nORDER BY labor_pct DESC;",
        },
        {
            "tool_focus": "SQL (SQLite / BigQuery)",
            "scenario_title": "Regional Logistics On-Time Delivery",
            "business_question": "Query `drill_data` to calculate total shipments, average days late, and On-Time % (where `days_late = 0`) for each `carrier`.",
            "dataset_csv": "shipment_id,carrier,origin_state,days_late,freight_cost\nSH01,FastFreight,AZ,0,320\nSH02,FastFreight,CA,3,410\nSH03,WestHaul,ME,1,290\nSH04,WestHaul,AZ,4,515\nSH05,FastFreight,TX,0,280",
            "hints": "Use SUM(CASE WHEN days_late = 0 THEN 1 ELSE 0 END) * 100.0 / COUNT(*) for On-Time %.",
            "expected_sql": "SELECT carrier,\n       COUNT(*) AS shipments,\n       ROUND(AVG(days_late), 2) AS avg_days_late,\n       ROUND(100.0 * SUM(CASE WHEN days_late = 0 THEN 1 ELSE 0 END) / COUNT(*), 1) AS on_time_pct\nFROM drill_data\nGROUP BY carrier\nORDER BY on_time_pct DESC;",
        },
        {
            "tool_focus": "SQL (SQLite / BigQuery)",
            "scenario_title": "AML Alert Triage & False Positive Rate",
            "business_question": "Query `drill_data` by `rule_name` to find total alerts, confirmed suspicious cases (`escalated = 1`), and the false-positive rate %.",
            "dataset_csv": "alert_id,rule_name,amount,escalated\nA1,Rapid_Structuring,9800,1\nA2,Rapid_Structuring,9500,0\nA3,Rapid_Structuring,9200,0\nA4,High_Risk_Geo,14200,1\nA5,High_Risk_Geo,11000,1\nA6,Dormant_Spike,4500,0",
            "hints": "Group by rule_name and compute 100.0 * SUM(CASE WHEN escalated = 0 THEN 1 ELSE 0 END) / COUNT(*).",
            "expected_sql": "SELECT rule_name,\n       COUNT(*) AS total_alerts,\n       SUM(escalated) AS confirmed_cases,\n       ROUND(100.0 * SUM(CASE WHEN escalated = 0 THEN 1 ELSE 0 END) / COUNT(*), 1) AS false_positive_pct\nFROM drill_data\nGROUP BY rule_name\nORDER BY false_positive_pct DESC;",
        },
    ]
    chosen = drills[today.toordinal() % len(drills)]
    chosen["drill_date"] = today.isoformat()
    supabase.table("daily_drills").upsert(chosen, on_conflict="drill_date").execute()


def main():
    if not SUPABASE_URL or not SUPABASE_KEY:
        raise ValueError("Missing SUPABASE_URL or SUPABASE_SECRET_KEY environment variables.")

    supabase: Client = create_client(SUPABASE_URL, SUPABASE_KEY)

    adzuna_jobs = fetch_adzuna()
    himalayas_jobs = fetch_himalayas()
    themuse_jobs = fetch_themuse()
    arbeitnow_jobs = fetch_arbeitnow()
    workingnomads_jobs = fetch_workingnomads()
    wwr_jobs = fetch_weworkremotely()
    remoteok_jobs = fetch_remoteok()
    jobicy_jobs = fetch_jobicy()
    remotive_jobs = fetch_remotive()
    jsearch_jobs = fetch_jsearch()

    print(
        f"Counts -> Adzuna: {len(adzuna_jobs)} | Himalayas: {len(himalayas_jobs)} | "
        f"TheMuse: {len(themuse_jobs)} | Arbeitnow: {len(arbeitnow_jobs)} | "
        f"WorkingNomads: {len(workingnomads_jobs)} | WWR: {len(wwr_jobs)} | "
        f"RemoteOK: {len(remoteok_jobs)} | Jobicy: {len(jobicy_jobs)} | "
        f"Remotive: {len(remotive_jobs)} | JSearch: {len(jsearch_jobs)}"
    )

    all_jobs = (
        adzuna_jobs
        + himalayas_jobs
        + themuse_jobs
        + arbeitnow_jobs
        + workingnomads_jobs
        + wwr_jobs
        + remoteok_jobs
        + jobicy_jobs
        + remotive_jobs
        + jsearch_jobs
    )
    unique_jobs = {job["dedup_key"]: job for job in all_jobs if job.get("apply_url")}
    batch = list(unique_jobs.values())

    print(f"Total fetched: {len(all_jobs)} | Unique jobs to upsert: {len(batch)}")

    if batch:
        supabase.table("jobs").upsert(
            batch,
            on_conflict="dedup_key",
            ignore_duplicates=True,
        ).execute()
        print("Supabase upsert complete.")
    else:
        print("No new matching jobs found today.")

    generate_daily_drill(supabase)
    print("Daily drill sync complete.")


if __name__ == "__main__":
    main()
