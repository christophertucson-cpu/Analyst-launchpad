import os
import datetime
import requests
from supabase import create_client

SUPABASE_URL = os.environ["SUPABASE_URL"]
SUPABASE_KEY = os.environ["SUPABASE_SECRET_KEY"]
ADZUNA_APP_ID = os.environ["ADZUNA_APP_ID"]
ADZUNA_APP_KEY = os.environ["ADZUNA_APP_KEY"]

supabase = create_client(SUPABASE_URL, SUPABASE_KEY)

DEGREE_BLOCKLIST = [
    "bachelor's required", "bachelors required",
    "bachelor's degree required", "4-year degree required",
    "four-year degree required", "bs/ba required"
]

def is_no_degree_friendly(description: str) -> bool:
    desc = (description or "").lower()
    if "or equivalent experience" in desc or "no degree" in desc:
        return True
    return not any(phrase in desc for phrase in DEGREE_BLOCKLIST)

def fetch_and_store_jobs():
    queries = [
        {"what": "junior data analyst", "where": "remote"},
        {"what": "entry level data analyst", "where": "remote"},
        {"what": "data analyst", "where": "Tucson, AZ"},
    ]
    for q in queries:
        url = "https://api.adzuna.com/v1/api/jobs/us/search/1"
        params = {
            "app_id": ADZUNA_APP_ID,
            "app_key": ADZUNA_APP_KEY,
            "results_per_page": 25,
            "what": q["what"],
            "where": q["where"],
            "salary_min": 47000,
            "content-type": "application/json",
        }
        resp = requests.get(url, params=params, timeout=15)
        if resp.status_code != 200:
            continue

        for item in resp.json().get("results", []):
            desc = item.get("description", "")
            if not is_no_degree_friendly(desc):
                continue

            sal_min = item.get("salary_min")
            sal_max = item.get("salary_max") or sal_min
            if sal_max and sal_max < 47000:
                continue

            record = {
                "title": item.get("title", "Data Analyst"),
                "company": item.get("company", {}).get("display_name", "Unknown"),
                "location": item.get("location", {}).get("display_name", q["where"]),
                "salary_min": int(sal_min) if sal_min else 47000,
                "salary_max": int(sal_max) if sal_max else 47000,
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
