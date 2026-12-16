import os
import re
import datetime
import requests
from supabase import create_client

SUPABASE_URL = os.environ["SUPABASE_URL"].strip()
SUPABASE_KEY = os.environ["SUPABASE_SECRET_KEY"].strip()
ADZUNA_APP_ID = os.environ["ADZUNA_APP_ID"].strip()
ADZUNA_APP_KEY = os.environ["ADZUNA_APP_KEY"].strip()

supabase = create_client(SUPABASE_URL, SUPABASE_KEY)

BLOCKED_TITLE_RE = re.compile(
    r"\b(senior|sr\.?|lead|principal|manager|director|staff|ii|iii|iv|mid[-\s]?level)\b",
    re.IGNORECASE,
)

BLOCKED_DEGREE_RE = re.compile(
    r"(bachelor'?s?|master'?s?|4[-\s]?year degree|four[-\s]?year degree|undergraduate degree|"
    r"college degree required|degree required|b\.?s\.?\s+(in|or|degree)|b\.?a\.?\s+(in|or|degree))",
    re.IGNORECASE,
)

BLOCKED_EXPERIENCE_RE = re.compile(
    r"(\b[2-9]\+?\s*(-\s*\d+\s*)?years?\s+(of\s+)?(relevant\s+|related\s+|professional\s+|work\s+|data\s+)?experience|"
    r"\b10\+?\s*years?\s+of\s+experience|"
    r"minimum\s+(of\s+)?[2-9]\s+years|"
    r"at\s+least\s+[2-9]\s+years)",
    re.IGNORECASE,
)

EXPERIENCE_EXTRACT_RE = re.compile(
    r"\b(0\s*[-–to]+\s*1\s*years?|1\s*year|no\s+(?:prior\s+)?experience(?:\s+required)?|entry[-\s]?level|junior)\b",
    re.IGNORECASE,
)


def extract_experience(title: str, desc: str) -> str:
    combined = f"{title} {desc}"
    match = EXPERIENCE_EXTRACT_RE.search(combined)
    if not match:
        return "Not Specified (0–1 Yr Filter)"
    found = match.group(1).strip().lower()
    if "no" in found:
        return "No Experience Required"
    if "0" in found or "1" in found:
        return "0–1 Year"
    return "Entry-Level / Junior"


def is_strictly_eligible(item: dict, require_remote_keyword: bool = False) -> bool:
    title = item.get("title") or ""
    desc = item.get("description") or ""
    loc = item.get("location", {}).get("display_name") or ""
    sal_min = item.get("salary_min")

    # 1. Require salary >= $47,000 (allows Adzuna's $47K+ salary estimate when employer omits exact number)
    if not sal_min or float(sal_min) < 47000:
        return False

    # 2. For nationwide queries, confirm "remote" appears in title, description, or location
    if require_remote_keyword:
        combined = f"{title} {desc} {loc}".lower()
        if "remote" not in combined:
            return False

    # 3. Block mid-level, senior, lead, or management titles
    if BLOCKED_TITLE_RE.search(title):
        return False

    # 4. Block degree requirements (unless explicitly waived)
    desc_lower = desc.lower()
    waived = "or equivalent experience" in desc_lower or "no degree" in desc_lower
    if not waived and BLOCKED_DEGREE_RE.search(desc):
        return False

    # 5. Block 2+ years of prior experience
    if BLOCKED_EXPERIENCE_RE.search(desc):
        return False

    return True


def fetch_and_store_jobs():
    queries = [
        {"what": "remote junior data analyst", "where": "United States", "remote_only": True},
        {"what": "remote entry level data analyst", "where": "United States", "remote_only": True},
        {"what": "remote data analyst", "where": "United States", "remote_only": True},
        {"what": "junior data analyst", "where": "Tucson, AZ", "remote_only": False},
        {"what": "entry level data analyst", "where": "Tucson, AZ", "remote_only": False},
    ]
    for q in queries:
        url = "https://api.adzuna.com/v1/api/jobs/us/search/1"
        params = {
            "app_id": ADZUNA_APP_ID,
            "app_key": ADZUNA_APP_KEY,
            "results_per_page": 50,
            "what": q["what"],
            "where": q["where"],
            "what_exclude": "senior lead principal manager director",
            "salary_min": 47000,
            "content-type": "application/json",
        }
        resp = requests.get(url, params=params, timeout=15)
        if resp.status_code != 200:
            continue

        for item in resp.json().get("results", []):
            if not is_strictly_eligible(item, require_remote_keyword=q["remote_only"]):
                continue

            sal_min = int(float(item["salary_min"]))
            sal_max = int(float(item.get("salary_max") or sal_min))
            title = item.get("title", "Junior Data Analyst")
            desc = item.get("description", "")

            record = {
                "title": title,
                "company": item.get("company", {}).get("display_name", "Unknown"),
                "location": "Remote" if q["remote_only"] else item.get("location", {}).get("display_name", q["where"]),
                "salary_min": sal_min,
                "salary_max": sal_max,
                "no_degree_verified": True,
                "experience_required": extract_experience(title, desc),
                "source_platform": "Adzuna",
                "description": desc,
                "apply_url": item.get("redirect_url"),
            }
            if record["apply_url"]:
                supabase.table("jobs").upsert(record, on_conflict="apply_url").execute()


def generate_daily_drill():
    today = datetime.date.today()
    drills = [
        {
            "tool_focus": "SQL (BigQuery)",
            "scenario_title": "Fleet Maintenance Cost Anomaly",
            "business_question": "Write a SQL query using a window function (LAG or AVG OVER) to flag vehicles whose monthly repair cost jumped >40% over their 3-month rolling average.",
            "dataset_csv": "vehicle_id,service_date,part_category,cost\nV101,2026-09-01,Brakes,210\nV101,2026-10-01,Transmission,185\nV101,2026-11-01,Cooling,540\nV102,2026-09-05,Oil,75\nV102,2026-10-05,Tires,420\nV102,2026-11-05,Brakes,190",
            "hints": "Partition by vehicle_id, order by service_date, and use ROWS BETWEEN 3 PRECEDING AND 1 PRECEDING."
        },
        {
            "tool_focus": "Python (pandas)",
            "scenario_title": "Hospitality Labor-to-Sales Ratio",
            "business_question": "Load the shift log CSV in pandas, clean duplicate shift_ids, and calculate labor cost as a percentage of net food sales per daypart.",
            "dataset_csv": "shift_id,daypart,hours_worked,hourly_rate,net_sales\nS1,Lunch,18,17.50,1420\nS1,Lunch,18,17.50,1420\nS2,Dinner,26,18.00,2650\nS3,Breakfast,12,16.50,610",
            "hints": "Use df.drop_duplicates(subset=['shift_id']) before computing labor_cost = hours_worked * hourly_rate."
        },
        {
            "tool_focus": "Tableau / KPI Design",
            "scenario_title": "Regional Logistics On-Time Delivery",
            "business_question": "Design a 3-KPI executive card layout and state-level variance chart showing late shipment bottlenecks by carrier.",
            "dataset_csv": "shipment_id,carrier,origin_state,days_late,freight_cost\nSH01,FastFreight,AZ,0,320\nSH02,FastFreight,CA,3,410\nSH03,WestHaul,ME,1,290\nSH04,WestHaul,AZ,4,515",
            "hints": "Create a calculated field for On-Time %: SUM(IIF([days_late]=0, 1, 0)) / COUNT([shipment_id])."
        }
    ]
    chosen = drills[today.toordinal() % len(drills)]
    chosen["drill_date"] = today.isoformat()
    supabase.table("daily_drills").upsert(chosen, on_conflict="drill_date").execute()


if __name__ == "__main__":
    fetch_and_store_jobs()
    generate_daily_drill()
