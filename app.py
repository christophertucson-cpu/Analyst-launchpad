import streamlit as st
import pandas as pd
from supabase import create_client

st.set_page_config(page_title="Analyst Launchpad", page_icon="📊", layout="centered")

supabase = create_client(st.secrets["SUPABASE_URL"], st.secrets["SUPABASE_PUBLISHABLE_KEY"])

st.title("📊 Analyst Launchpad")
tab1, tab2 = st.tabs(["💼 $47K+ No-Degree Jobs", "🛠️ Daily Practice Drill"])

with tab1:
    loc_filter = st.radio("Location", ["All", "Remote", "Tucson"], horizontal=True)
    res = supabase.table("jobs").select("*").order("created_at", desc=True).limit(50).execute()
    jobs = res.data or []

    if loc_filter != "All":
        jobs = [j for j in jobs if loc_filter.lower() in (j.get("location") or "").lower()]

    if not jobs:
        st.info("No matching jobs yet. Run the daily fetch script to populate listings.")
    for job in jobs:
        with st.container(border=True):
            st.subheader(job["title"])
            st.caption(f"**{job['company']}** • {job.get('location', 'Remote')}")
            st.write(f"💰 **${job.get('salary_min', 47000):,} – ${job.get('salary_max', 47000):,}** | ✅ No Degree Flagged")
            st.link_button("Apply Now →", job["apply_url"], use_container_width=True)

with tab2:
    drill_res = supabase.table("daily_drills").select("*").order("drill_date", desc=True).limit(1).execute()
    if drill_res.data:
        drill = drill_res.data[0]
        st.badge(drill["tool_focus"])
        st.subheader(drill["scenario_title"])
        st.write(drill["business_question"])
        if drill.get("dataset_csv"):
            st.download_button(
                "📥 Download Practice CSV",
                data=drill["dataset_csv"],
                file_name=f"drill_{drill['drill_date']}.csv",
                mime="text/csv",
                use_container_width=True,
            )
        with st.expander("💡 Need a hint?"):
            st.write(drill.get("hints", ""))
        done = st.checkbox("Mark today's drill complete", value=drill["completed"])
        if done != drill["completed"]:
            supabase.table("daily_drills").update({"completed": done}).eq("id", drill["id"]).execute()
            st.rerun()
    else:
        st.info("No drill loaded yet for today.")
