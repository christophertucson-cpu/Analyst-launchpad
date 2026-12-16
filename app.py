import json
import streamlit as st
import streamlit.components.v1 as components
from supabase import create_client

st.set_page_config(page_title="Analyst Launchpad", page_icon="📊", layout="centered")

supabase = create_client(st.secrets["SUPABASE_URL"], st.secrets["SUPABASE_PUBLISHABLE_KEY"])


def render_swipe_deck(supabase_url: str, supabase_key: str, jobs: list):
    if not jobs:
        st.success("You've reviewed every matching job in your queue! Check back tomorrow morning for fresh listings.")
        return

    jobs_json = json.dumps(jobs)
    html_code = f"""
    <!DOCTYPE html>
    <html>
    <head>
    <meta name="viewport" content="width=device-width, initial-scale=1.0, user-scalable=no">
    <style>
      * {{ box-sizing: border-box; font-family: -apple-system, BlinkMacSystemFont, sans-serif; }}
      body {{ margin: 0; padding: 8px; background: transparent; color: #f8fafc; overflow-x: hidden; }}
      .deck-wrapper {{ max-width: 440px; margin: 0 auto; position: relative; min-height: 490px; }}
      .card {{
        background: linear-gradient(160deg, #1e293b 0%, #0f172a 100%);
        border: 1px solid #334155;
        border-radius: 20px;
        padding: 22px;
        min-height: 380px;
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
      .badge-row {{ display: flex; gap: 8px; flex-wrap: wrap; margin-bottom: 12px; }}
      .badge {{
        background: rgba(56, 189, 248, 0.15);
        color: #38bdf8;
        border: 1px solid rgba(56, 189, 248, 0.35);
        padding: 4px 10px;
        border-radius: 999px;
        font-size: 12px;
        font-weight: 600;
      }}
      .badge.green {{
        background: rgba(34, 197, 94, 0.15);
        color: #4ade80;
        border-color: rgba(34, 197, 94, 0.35);
      }}
      .badge.amber {{
        background: rgba(251, 191, 36, 0.15);
        color: #fbbf24;
        border-color: rgba(251, 191, 36, 0.35);
      }}
      h2 {{ margin: 0 0 6px 0; font-size: 22px; line-height: 1.25; color: #ffffff; }}
      .company {{ font-size: 15px; color: #94a3b8; margin-bottom: 14px; font-weight: 500; }}
      .salary {{ font-size: 20px; font-weight: 700; color: #4ade80; margin-bottom: 14px; }}
      .desc {{ font-size: 14px; line-height: 1.5; color: #cbd5e1; max-height: 140px; overflow-y: auto; }}
      .stamp {{
        position: absolute; top: 22px; padding: 6px 14px; border-radius: 10px;
        font-size: 22px; font-weight: 800; letter-spacing: 1px; opacity: 0; pointer-events: none;
      }}
      .stamp.nope {{ right: 20px; color: #f87171; border: 3px solid #f87171; transform: rotate(12deg); }}
      .stamp.apply {{ left: 20px; color: #4ade80; border: 3px solid #4ade80; transform: rotate(-12deg); }}
      .controls {{ display: flex; justify-content: center; gap: 22px; margin-top: 18px; }}
      .btn-circle {{
        width: 62px; height: 62px; border-radius: 50%; border: none; font-size: 26px;
        cursor: pointer; display: flex; align-items: center; justify-content: center;
        box-shadow: 0 6px 16px rgba(0,0,0,0.35);
      }}
      .btn-nope {{ background: #1e293b; color: #f87171; border: 2px solid #f87171; }}
      .btn-info {{ background: #1e293b; color: #4ade80; border: 2px solid #4ade80; }}
      .counter {{ text-align: center; color: #64748b; font-size: 13px; margin-top: 10px; }}
      .detail-actions {{ display: flex; flex-direction: column; gap: 10px; margin-top: 16px; }}
      .action-btn {{
        display: block; width: 100%; text-align: center; padding: 13px; border-radius: 12px;
        font-weight: 700; font-size: 15px; text-decoration: none; border: none; cursor: pointer;
      }}
      .primary {{ background: #22c55e; color: #052e16; }}
      .secondary {{ background: #38bdf8; color: #082f49; }}
      .danger {{ background: rgba(248, 113, 113, 0.18); color: #f87171; border: 1px solid #f87171; }}
      .ghost {{ background: #334155; color: #e2e8f0; }}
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

        async function updateJobStatus(jobId, status) {{
          try {{
            await fetch(`${{SUPABASE_URL}}/rest/v1/jobs?id=eq.${{jobId}}`, {{
              method: "PATCH",
              headers: {{
                "apikey": SUPABASE_KEY,
                "Authorization": `Bearer ${{SUPABASE_KEY}}`,
                "Content-Type": "application/json",
                "Prefer": "return=minimal"
              }},
              body: JSON.stringify({{ status }})
            }});
          }} catch (e) {{
            console.error("Status update failed:", e);
          }}
        }}

        function render() {{
          const root = document.getElementById("app");
          if (index >= jobs.length) {{
            root.innerHTML = `
              <div class="card" style="justify-content:center; text-align:center;">
                <h2>All Caught Up!</h2>
                <p class="company">You've swiped through all available matches. New jobs sync every morning.</p>
              </div>`;
            return;
          }}

          const job = jobs[index];
          const salMin = Number(job.salary_min || 47000).toLocaleString();
          const salMax = Number(job.salary_max || job.salary_min || 47000).toLocaleString();
          const expLabel = job.experience_required || "0–1 Yrs / Not Specified";
          const desc = (job.description || "Tap 'Open Job Posting' below to view full responsibilities and apply directly on the employer's site.").replace(/<[^>]*>?/gm, "");

          if (detailMode) {{
            root.innerHTML = `
              <div class="card" id="card">
                <div class="stamp nope" id="stamp-nope">PASS</div>
                <div>
                  <div class="badge-row">
                    <span class="badge amber">Exp: ${{expLabel}}</span>
                    <span class="badge green">No Degree</span>
                    <span class="badge">${{job.location || "Remote"}}</span>
                  </div>
                  <h2>${{job.title}}</h2>
                  <div class="company">${{job.company}}</div>
                  <div class="salary">$${{salMin}} – $${{salMax}} / yr</div>
                  <div class="desc" style="max-height: 155px;">${{desc}}</div>
                </div>
                <div class="detail-actions">
                  <a class="action-btn primary" href="${{job.apply_url}}" target="_blank" rel="noopener">Open Job Posting & Apply ↗</a>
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
                  <span class="badge amber">Exp: ${{expLabel}}</span>
                  <span class="badge green">No Degree</span>
                  <span class="badge">${{job.location || "Remote"}}</span>
                  <span class="badge">${{job.source_platform || "Adzuna"}}</span>
                </div>
                <h2>${{job.title}}</h2>
                <div class="company">${{job.company}}</div>
                <div class="salary">$${{salMin}} – $${{salMax}} / yr</div>
                <div class="desc">${{desc}}</div>
              </div>
              <div class="counter">Swipe left to discard • Swipe right to view & apply (${{index + 1}} of ${{jobs.length}})</div>
            </div>
            <div class="controls">
              <button class="btn-circle btn-nope" onclick="swipeLeft()" aria-label="Discard">✕</button>
              <button class="btn-circle btn-info" onclick="swipeRight()" aria-label="Details and Apply">★</button>
            </div>`;

          attachSwipeHandlers(false);
        }}

        function swipeLeft() {{
          const card = document.getElementById("card");
          if (card) card.style.transform = "translateX(-140%) rotate(-18deg)";
          const job = jobs[index];
          updateJobStatus(job.id, "dismissed");
          setTimeout(() => {{ index++; detailMode = false; render(); }}, 200);
        }}

        function swipeRight() {{
          const card = document.getElementById("card");
          if (card) card.style.transform = "translateX(140%) rotate(18deg)";
          setTimeout(() => {{ detailMode = true; render(); }}, 200);
        }}

        function markApplied() {{
          const job = jobs[index];
          updateJobStatus(job.id, "applied");
          index++;
          detailMode = false;
          render();
        }}

        function closeDetails() {{
          detailMode = false;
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
    components.html(html_code, height=560)


st.title("📊 Analyst Launchpad")
tab1, tab2, tab3 = st.tabs(["💼 Swipe Jobs", "🛠️ Daily Drill", "✅ Applied"])

with tab1:
    loc_filter = st.radio("Location", ["All", "Remote", "Tucson"], horizontal=True)
    res = (
        supabase.table("jobs")
        .select("*")
        .eq("status", "new")
        .order("created_at", desc=True)
        .limit(50)
        .execute()
    )
    jobs = res.data or []

    if loc_filter != "All":
        jobs = [j for j in jobs if loc_filter.lower() in (j.get("location") or "").lower()]

    if not jobs:
        st.info("No matching unreviewed jobs right now. Switch location filter or check back after the next sync.")
    else:
        render_swipe_deck(
            st.secrets["SUPABASE_URL"],
            st.secrets["SUPABASE_PUBLISHABLE_KEY"],
            jobs,
        )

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

with tab3:
    applied_res = (
        supabase.table("jobs")
        .select("*")
        .eq("status", "applied")
        .order("created_at", desc=True)
        .execute()
    )
    applied_jobs = applied_res.data or []
    if not applied_jobs:
        st.info("Jobs you swipe right on and mark as applied will appear here.")
    for job in applied_jobs:
        with st.container(border=True):
            st.subheader(job["title"])
            st.caption(f"**{job['company']}** • {job.get('location', 'Remote')}")
            st.link_button("View Posting ↗", job["apply_url"], use_container_width=True)
