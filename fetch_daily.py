import os
import re
import hashlib
import requests
from datetime import datetime, timezone

# Keywords tuned to your target roles
TARGET_KEYWORDS = [
    "data analyst",
    "reporting analyst",
    "sql analyst",
    "business intelligence",
    "bi analyst",
    "operations analyst",
    "junior analyst",
]

EXCLUDE_TITLE_TERMS = ["senior", "sr.", "lead", "principal", "manager", "director", "staff"]
MIN_SALARY = 47000


def make_dedup_key(company: str, title: str) -> str:
    """Deterministic key so identical jobs across Adzuna, JSearch, etc. merge cleanly."""
    clean_c = re.sub(r"[^a-z0-9]", "", (company or "").lower())
    clean_t = re.sub(r"[^a-z0-9]", "", (title or "").lower())
    raw = f"{clean_c}_{clean_t}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:24]


def matches_criteria(title: str, description: str, salary_min: float | None) -> bool:
    t_lower = (title or "").lower()
    d_lower = (description or "").lower()

    if any(bad in t_lower for bad in EXCLUDE_TITLE_TERMS):
        return False

    if not any(kw in t_lower for kw in TARGET_KEYWORDS):
        return False

    # Keep if salary is unlisted (None/0) OR meets your $47k floor
    if salary_min and salary_min > 0 and salary_min < MIN_SALARY:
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
    return {
        "dedup_key": make_dedup_key(company, title),
        "title": (title or "").strip(),
        "company": (company or "Unknown").strip(),
        "location": (location or "Remote").strip(),
        "salary_min": int(salary_min) if salary_min else None,
        "salary_max": int(salary_max) if salary_max else None,
        "url": (url or "").strip(),
        "description": (description or "")[:4000],  # prevent oversized payloads
        "source": source,
        "posted_at": posted_at or datetime.now(timezone.utc).isoformat(),
    }


def fetch_remoteok() -> list[dict]:
    """Zero-auth full JSON feed from Remote OK."""
    jobs = []
    try:
        resp = requests.get(
            "https://remoteok.com/api",
            headers={"User-Agent": "JobTrackerBot/1.0"},
            timeout=20,
        )
        resp.raise_for_status()
        data = resp.json()
        # Element 0 is legal metadata; job objects start at index 1
        for item in data[1:]:
            title = item.get("position", "")
            desc = item.get("description", "")
            sal_min = item.get("salary_min") or None
            sal_max = item.get("salary_max") or None
            if matches_criteria(title, desc, sal_min):
                jobs.append(
                    normalize_job(
                        title=title,
                        company=item.get("company", ""),
                        location=item.get("location") or "Remote",
                        url=item.get("url") or item.get("apply_url", ""),
                        description=desc,
                        source="remoteok",
                        salary_min=sal_min,
                        salary_max=sal_max,
                        posted_at=item.get("date"),
                    )
                )
    except Exception as e:
        print(f"[RemoteOK] Error: {e}")
    return jobs


def fetch_jobicy() -> list[dict]:
    """Zero-auth JSON feed from Jobicy."""
    jobs = []
    try:
        resp = requests.get(
            "https://jobicy.com/api/v2/remote-jobs?count=50&tag=data",
            headers={"User-Agent": "JobTrackerBot/1.0"},
            timeout=20,
        )
        resp.raise_for_status()
        for item in resp.json().get("jobs", []):
            title = item.get("jobTitle", "")
            desc = item.get("jobDescription", "")
            sal_min = item.get("annualSalaryMin") or None
            sal_max = item.get("annualSalaryMax") or None
            if matches_criteria(title, desc, sal_min):
                jobs.append(
                    normalize_job(
                        title=title,
                        company=item.get("companyName", ""),
                        location=item.get("jobGeo") or "Remote",
                        url=item.get("url", ""),
                        description=desc,
                        source="jobicy",
                        salary_min=sal_min,
                        salary_max=sal_max,
                        posted_at=item.get("pubDate"),
                    )
                )
    except Exception as e:
        print(f"[Jobicy] Error: {e}")
    return jobs


def fetch_remotive() -> list[dict]:
    """Zero-auth JSON feed from Remotive (keep to <= 4 calls/day)."""
    jobs = []
    try:
        resp = requests.get(
            "https://remotive.com/api/remote-jobs?category=data&limit=50",
            headers={"User-Agent": "JobTrackerBot/1.0"},
            timeout=20,
        )
        resp.raise_for_status()
        for item in resp.json().get("jobs", []):
            title = item.get("title", "")
            desc = item.get("description", "")
            if matches_criteria(title, desc, None):
                jobs.append(
                    normalize_job(
                        title=title,
                        company=item.get("company_name", ""),
                        location=item.get("candidate_required_location") or "Remote",
                        url=item.get("url", ""),
                        description=desc,
                        source="remotive",
                        posted_at=item.get("publication_date"),
                    )
                )
    except Exception as e:
        print(f"[Remotive] Error: {e}")
    return jobs


def fetch_jsearch() -> list[dict]:
    """Pulls LinkedIn, Indeed, Glassdoor & ZipRecruiter via RapidAPI JSearch (200 req/mo free)."""
    api_key = os.getenv("RAPIDAPI_KEY")
    if not api_key:
        print("[JSearch] Skipped (RAPIDAPI_KEY not set)")
        return []

    queries = [
        "junior data analyst remote",
        "entry level data analyst remote",
        "reporting analyst remote",
        "sql analyst remote",
        "data analyst Tucson AZ",
    ]  # 5 queries/day = ~150/month (safely under 200 free cap)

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
                params={"query": q, "page": "1", "num_pages": "1", "date_posted": "3days"},
                timeout=20,
            )
            resp.raise_for_status()
            for item in resp.json().get("data", []):
                title = item.get("job_title", "")
                desc = item.get("job_description", "")
                sal_min = item.get("job_min_salary")
                sal_max = item.get("job_max_salary")
                # Normalize hourly rates if returned
                if sal_min and item.get("job_salary_period") == "HOUR":
                    sal_min = sal_min * 2080
                    sal_max = (sal_max * 2080) if sal_max else None

                if matches_criteria(title, desc, sal_min):
                    loc = (
                        "Remote"
                        if item.get("job_is_remote")
                        else f"{item.get('job_city', '')}, {item.get('job_state', '')}".strip(", ")
                    )
                    jobs.append(
                        normalize_job(
                            title=title,
                            company=item.get("employer_name", ""),
                            location=loc,
                            url=item.get("job_apply_link", ""),
                            description=desc,
                            source=f"jsearch:{item.get('job_publisher', 'web').lower()}",
                            salary_min=sal_min,
                            salary_max=sal_max,
                            posted_at=item.get("job_posted_at_
