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
      .deck-wrapper {{ max-width: 440px; margin: 0 auto; position: relative; min-height: 460px; }}
      .card {{
        background: linear-gradient(160deg, #1e293b 0%, #0f172a 100%);
        border: 1px solid #334155;
        border-radius: 20px;
        padding: 22px;
        min-height: 370px;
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
      .
