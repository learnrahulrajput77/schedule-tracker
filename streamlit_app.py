# streamlit_app.py
# -------------------------------------------------------------
# Daily schedule + adherence tracker (WEEKDAYS ONLY heatmaps)
# Single-row tracker UI, local persistence, Streamlit-ready
# -------------------------------------------------------------

import os, json
from datetime import datetime, date, timedelta
from pathlib import Path

import pandas as pd
import streamlit as st
import plotly.express as px

# ---------- Constants
DATA_DIR = Path("data")
LOGS_CSV = DATA_DIR / "logs.csv"           # date, block_id, status, actual_start, actual_end, notes
SCHEDULE_JSON = DATA_DIR / "schedule.json" # [{id,name,start,end,category}]
WEEKDAYS = [0, 1, 2, 3, 4]                 # Mon..Fri
STATUS_SCORE = {"done": 1.0, "partial": 0.5, "missed": 0.0, "": 0.0, None: 0.0}
CATEGORIES = ["Wellness", "Fitness", "Learning", "Break", "Work", "Family", "Other"]

DEFAULT_SCHEDULE = [
    {"id": "wake",    "name": "Wake-Up & Hydration", "start": "06:30", "end": "06:45", "category": "Wellness"},
    {"id": "evac",    "name": "Evacuation/ Abhangya","start": "06:45", "end": "07:00", "category": "Wellness"},
    {"id": "exercise","name": "Exercise",            "start": "07:00", "end": "08:00", "category": "Fitness"},
    {"id": "bath",    "name": "Bath & Prayer",       "start": "08:00", "end": "08:30", "category": "Wellness"},
    {"id": "learn1",  "name": "Learning",            "start": "08:30", "end": "10:00", "category": "Learning"},
    {"id": "break1",  "name": "Break/ Commute",      "start": "10:00", "end": "10:30", "category": "Break"},
    {"id": "office1", "name": "Office",              "start": "10:30", "end": "12:30", "category": "Work"},
    {"id": "lunch",   "name": "Lunch + relax",       "start": "12:30", "end": "13:00", "category": "Break"},
    {"id": "office2", "name": "Office",              "start": "13:00", "end": "19:30", "category": "Work"},
    {"id": "break2",  "name": "Break/ Commute",      "start": "19:30", "end": "20:00", "category": "Break"},
    {"id": "dinner",  "name": "Dinner",              "start": "20:00", "end": "20:30", "category": "Family"},
    {"id": "family",  "name": "Family Time",         "start": "20:30", "end": "21:00", "category": "Family"},
    {"id": "learn2",  "name": "Learning",            "start": "21:00", "end": "22:30", "category": "Learning"},
]

# ---------- Helpers
def ensure_dirs():
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    if not SCHEDULE_JSON.exists():
        SCHEDULE_JSON.write_text(json.dumps(DEFAULT_SCHEDULE, indent=2))
    if not LOGS_CSV.exists():
        pd.DataFrame(columns=["date","block_id","status","actual_start","actual_end","notes"]).to_csv(LOGS_CSV, index=False)

def load_schedule():
    try:
        return json.loads(SCHEDULE_JSON.read_text())
    except Exception:
        return DEFAULT_SCHEDULE

def save_schedule(schedule):
    SCHEDULE_JSON.write_text(json.dumps(schedule, indent=2))

def load_logs():
    if LOGS_CSV.exists():
        df = pd.read_csv(LOGS_CSV, dtype=str)
        if not df.empty:
            df["date"] = pd.to_datetime(df["date"]).dt.date
        return df
    return pd.DataFrame(columns=["date","block_id","status","actual_start","actual_end","notes"])

def append_or_update_log(df, rec):
    mask = (df["date"] == rec["date"]) & (df["block_id"] == rec["block_id"])
    if mask.any():
        idx = df[mask].index[0]
        for k, v in rec.items():
            df.at[idx, k] = v
    else:
        df.loc[len(df)] = rec
    return df

def save_logs(df):
    df.to_csv(LOGS_CSV, index=False)

def duration_minutes(start, end):
    s = datetime.strptime(start, "%H:%M")
    e = datetime.strptime(end, "%H:%M")
    return int((e - s).total_seconds() // 60)

def planned_minutes(schedule):
    return sum(duration_minutes(b["start"], b["end"]) for b in schedule)

def compute_daily_adherence(schedule, logs_df, d: date):
    # weighted by planned minutes
    day_logs = logs_df[logs_df["date"] == d]
    total = 0
    score = 0
    for b in schedule:
        mins = duration_minutes(b["start"], b["end"])
        total += mins
        stt = day_logs.loc[day_logs["block_id"] == b["id"], "status"].fillna("")
        status = stt.iloc[0] if len(stt) else ""
        score += STATUS_SCORE.get(status, 0.0) * mins
    return int(round(100 * score / total)) if total > 0 else 0

def daterange(d0: date, d1: date):
    d = d0
    while d <= d1:
        yield d
        d += timedelta(days=1)

def slots(start="06:00", end="22:30", step=30):
    times, t, e = [], datetime.strptime(start, "%H:%M"), datetime.strptime(end, "%H:%M")
    cur = t
    while cur <= e:
        times.append(cur.strftime("%H:%M"))
        cur += timedelta(minutes=step)
    return times

# ---------- UI
st.set_page_config(page_title="Schedule Tracker", layout="wide", initial_sidebar_state="collapsed")
st.markdown("""
<style>
  [data-testid="stSidebar"] { display: none; }       /* hide sidebar */
  div.block-container { padding-top: 1rem; max-width: 1200px; }
  .muted { opacity:.7; font-size:12px; }
</style>
""", unsafe_allow_html=True)

ensure_dirs()
schedule = load_schedule()
logs_df = load_logs()

st.markdown("## 🗓️ Daily Schedule & Adherence Tracker")

tabs = st.tabs(["📘 Daily Tracker", "🧱 Edit Schedule", "📊 Reports (Weekly & Monthly Heatmaps)"])

# ====== DAILY TRACKER =========================================================
with tabs[0]:
    colL, colR = st.columns([1,1])
    with colL:
        sel_date = st.date_input("Select Date", value=date.today(), format="DD/MM/YYYY")
    with colR:
        st.markdown(f"**Planned minutes today:** {planned_minutes(schedule)}")
        adh = compute_daily_adherence(schedule, logs_df, sel_date)
        st.metric("Today Adherence", f"{adh}%")

    st.markdown("---")
    # Header
    hdr = st.columns([2.2, 1.1, 1, 1, 3, 0.8])
    for c, label in zip(hdr, ["Activity", "Status", "Start", "End", "Notes", ""]):
        c.markdown(f"**{label}**")

    # Rows
    for b in schedule:
        cols = st.columns([2.2, 1.1, 1, 1, 3, 0.8])

        # Activity + time
        cols[0].markdown(
            f"**{b['name']}**<br/><span class='muted'>{b['start']} – {b['end']}</span>",
            unsafe_allow_html=True,
        )

        status = cols[1].selectbox("", ["", "done", "partial", "missed"], key=f"status_{b['id']}")
        astart = cols[2].text_input("", key=f"astart_{b['id']}", placeholder="HH:MM")
        aend   = cols[3].text_input("", key=f"aend_{b['id']}",   placeholder="HH:MM")
        notes  = cols[4].text_input("", key=f"notes_{b['id']}",  placeholder="Notes")

        if cols[5].button("Save", key=f"save_{b['id']}"):
            rec = {"date": sel_date, "block_id": b["id"], "status": status,
                   "actual_start": astart, "actual_end": aend, "notes": notes}
            logs_df = append_or_update_log(logs_df, rec)
            save_logs(logs_df)
            st.success(f"Saved: {b['name']}")

# ====== SCHEDULE EDITOR =======================================================
with tabs[1]:
    st.subheader("Edit Daily Schedule")
    st.caption("24h HH:MM format. Order matters. Add/remove rows as needed.")
    df = pd.DataFrame(schedule)
    df = st.data_editor(
        df,
        num_rows="dynamic",
        column_config={
            "id": st.column_config.TextColumn("ID"),
            "name": st.column_config.TextColumn("Activity"),
            "start": st.column_config.TextColumn("Start (HH:MM)"),
            "end": st.column_config.TextColumn("End (HH:MM)"),
            "category": st.column_config.SelectboxColumn("Category", options=CATEGORIES),
        },
        use_container_width=True,
    )
    cA, cB = st.columns([1,1])
    if cA.button("💾 Save Schedule"):
        schedule = df.to_dict(orient="records")
        save_schedule(schedule)
        st.success("Schedule saved.")
    if cB.button("↩️ Restore Default"):
        save_schedule(DEFAULT_SCHEDULE)
        st.experimental_rerun()

# ====== REPORTS / HEATMAPS ====================================================
with tabs[2]:
    st.subheader("Reports & Heatmaps (Weekdays Only)")

    c1, c2 = st.columns(2)
    with c1:
        from_date = st.date_input("From", value=date.today() - timedelta(days=14), format="DD/MM/YYYY")
    with c2:
        to_date   = st.date_input("To", value=date.today(), format="DD/MM/YYYY")

    # Daily adherence (weekdays only)
    days = [d for d in daterange(from_date, to_date) if d.weekday() in WEEKDAYS]
    series = [{"date": d, "adherence": compute_daily_adherence(schedule, logs_df, d)} for d in days]
    if series:
        st.plotly_chart(
            px.bar(pd.DataFrame(series), x="date", y="adherence", range_y=[0,100],
                   title="Daily Adherence (Weekdays)"),
            use_container_width=True
        )
    else:
        st.info("No weekdays in selected range.")

    st.markdown("---")
    st.subheader("📅 Weekly Heatmap (Mon–Fri)")

    # Choose week (Monday)
    today = date.today()
    default_monday = today - timedelta(days=today.weekday())
    week_start = st.date_input("Week starting (Mon)", value=default_monday, format="DD/MM/YYYY")
    if week_start.weekday() != 0:
        st.warning("Select a Monday for clean layout.")

    slot_labels = slots()
    heat_df = pd.DataFrame(0.0, index=slot_labels, columns=[(week_start + timedelta(days=i)) for i in range(5)])

    def fill_day(d):
        day_logs = logs_df[logs_df["date"] == d]
        for b in schedule:
            if d.weekday() not in WEEKDAYS:
                continue
            stt = day_logs.loc[day_logs["block_id"] == b["id"], "status"].fillna("")
            score = STATUS_SCORE.get(stt.iloc[0] if len(stt) else "", 0.0)
            s = datetime.strptime(b["start"], "%H:%M")
            e = datetime.strptime(b["end"], "%H:%M")
            cur = s
            while cur <= e:
                k = cur.strftime("%H:%M")
                if k in heat_df.index and d in heat_df.columns:
                    heat_df.loc[k, d] = max(heat_df.loc[k, d], score)
                cur += timedelta(minutes=30)

    for i in range(5):
        fill_day(week_start + timedelta(days=i))

    fig_week = px.imshow(
        heat_df.T, aspect="auto", origin="lower",
        color_continuous_scale=["#eeeeee", "#fbbc04", "#34a853"], zmin=0, zmax=1
    )
    fig_week.update_layout(coloraxis_colorbar=dict(title="Score"))
    st.plotly_chart(fig_week, use_container_width=True)

    st.markdown("---")
    st.subheader("🗓️ Monthly Heatmap (Mon–Fri)")
    month_ref = st.date_input("Pick any date in the month", value=today, format="DD/MM/YYYY")
    month_start = date(month_ref.year, month_ref.month, 1)
    next_month  = (month_start.replace(day=28) + timedelta(days=4)).replace(day=1)
    month_end   = next_month - timedelta(days=1)

    # Build 6x5 grid (weeks x Mon–Fri)
    first_monday = month_start - timedelta(days=month_start.weekday())
    weeks = [[first_monday + timedelta(days=w*7 + i) for i in range(5)] for w in range(6)]

    z, x_labels, y_labels = [], ["Mon","Tue","Wed","Thu","Fri"], []
    for wrow in weeks:
        row_vals = []
        y_labels.append(f"Week {wrow[0].isocalendar().week}")
        for d in wrow:
            if d.month == month_start.month and d.weekday() in WEEKDAYS:
                val = compute_daily_adherence(schedule, logs_df, d)
            else:
                val = None  # weekend / out of month
            row_vals.append(val)
        z.append(row_vals)

    fig_month = px.imshow(
        z, x=x_labels, y=y_labels, aspect="auto", origin="upper",
        color_continuous_scale=["#eeeeee", "#90caf9", "#1e88e5"], zmin=0, zmax=100
    )
    fig_month.update_traces(colorbar_title="Adherence %")
    st.plotly_chart(fig_month, use_container_width=True)
