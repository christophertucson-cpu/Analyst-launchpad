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

def is_strictly_eligible(item: dict) -> bool:
    title = item.get("title") or ""
    desc = item.get("description") or ""
    sal_min = item.get("salary_min")
    is_predicted = str(item.get("salary_is_predicted", "0"))

    # 1. Require confirmed employer-listed salary >= $47,000
    if not sal_min or float(sal_min) < 47000 or is_predicted != "0":
        return False

    # 2. Block mid-level, senior, lead, or management titles
    if BLOCKED_TITLE_RE.search(title):
        return False

    # 3. Block degree requirements (unless explicitly waived with equivalent experience / no degree)
    desc_lower = desc.lower()
    waived = "or equivalent experience" in desc_lower or "no degree" in desc_lower
    if not waived and BLOCKED_DEGREE_RE.search(desc):
        return False

    # 4. Block 2+ years of prior experience (allows 0-1 year / entry-level)
    if BLOCKED_EXPERIENCE_RE.search(desc):
        return False

    return True

def fetch_and_store_jobs():
    queries = [
        {"what": "junior data analyst", "where": "remote"},
        {"what": "entry level data analyst", "where": "remote"},
        {"what": "junior data analyst", "where": "Tucson, AZ"},
        {"what": "entry level data analyst", "where": "Tucson, AZ"},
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
            if not is_strictly_eligible(item):
                continue

            sal_min = int(float(item["salary_min"]))
            sal_max = int(float(item.get("salary_max") or sal_min))

            record = {
                "title": item.get("title", "Junior Data Analyst"),
                "company": item.get("company", {}).get("display_name", "Unknown"),
                "location": item.get("location", {}).get("display_name", q["where"]),
                "salary_min": sal_min,
                "salary_max": sal_max,
                "no_degree_verified": True,
                "source_platform": "Adzuna",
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
