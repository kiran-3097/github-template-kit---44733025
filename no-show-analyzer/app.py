"""AI-14 Clinic Appointment No-Show Analyzer.

Division of work:
  * Pandas/Python calculates EVERY number (counts, totals, rates, groupings, filters).
  * Groq writes text only, from the already-calculated aggregates.
  * Python checks the AI text (length, JSON shape, medical wording) before showing it.

Use synthetic data only. Never upload real patient records.
"""
import json
import os
import re
from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st
from dotenv import load_dotenv

load_dotenv()

BASE_DIR = Path(__file__).parent
PROMPT_DIR = BASE_DIR / "prompts"
SAMPLE_CSV = BASE_DIR / "data" / "appointments.csv"
GROQ_MODEL = os.getenv("GROQ_MODEL", "openai/gpt-oss-120b")  # check Groq console for current names

REQUIRED_COLUMNS = [
    "appointment_id", "department", "weekday", "time_slot",
    "days_booked_ahead", "sms_sent", "no_show",
]
WEEKDAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
TIME_SLOTS = ["Morning", "Afternoon", "Evening"]
YES_NO = ["Yes", "No"]
LEAD_LABELS = ["0-3 days", "4-7 days", "8-14 days", "15+ days"]  # ASSUMPTION: bucket edges
SMS_LIMIT = 160  # templates must be strictly UNDER this many characters
MIN_ROWS = 150


class AIError(Exception):
    """The Groq call itself failed (key missing, network, API error)."""


class AIOutputError(Exception):
    """The AI answered, but the answer is empty, malformed or unsafe."""


# ----------------------------------------------------------------------
# 1. CSV loading and validation
# ----------------------------------------------------------------------
def validate_dataframe(df):
    """Return (clean_df, errors, warnings). clean_df is None when errors exist."""
    warnings = []
    if df is None or df.empty:
        return None, ["The CSV has no data rows."], warnings

    df = df.copy()
    df.columns = [str(c).strip().lower() for c in df.columns]
    missing = [c for c in REQUIRED_COLUMNS if c not in df.columns]
    if missing:
        return None, [f"Missing required column(s): {', '.join(missing)}"], warnings
    df = df[REQUIRED_COLUMNS]

    errors = []
    null_cols = [c for c in REQUIRED_COLUMNS if df[c].isna().any()]
    if null_cols:
        return None, [f"Empty values found in column(s): {', '.join(null_cols)}"], warnings

    for col in ["department", "weekday", "time_slot", "sms_sent", "no_show"]:
        df[col] = df[col].astype(str).str.strip().str.title()
    df["appointment_id"] = df["appointment_id"].astype(str).str.strip()

    allowed = {"weekday": WEEKDAYS, "time_slot": TIME_SLOTS, "sms_sent": YES_NO, "no_show": YES_NO}
    for col, options in allowed.items():
        bad = df.loc[~df[col].isin(options), col]
        if len(bad):
            examples = ", ".join(sorted(set(bad))[:5])
            errors.append(
                f"Invalid value(s) in '{col}': {examples} ({len(bad)} row(s)). "
                f"Allowed: {', '.join(options)}."
            )

    days = pd.to_numeric(df["days_booked_ahead"], errors="coerce")
    bad_days = days.isna() | (days < 0) | (days % 1 != 0)
    if bad_days.any():
        errors.append(
            f"'days_booked_ahead' must be a whole number of 0 or more "
            f"({int(bad_days.sum())} row(s) invalid)."
        )

    dupes = df["appointment_id"].duplicated().sum()
    if dupes:
        errors.append(f"'appointment_id' must be unique ({int(dupes)} duplicate(s) found).")

    if errors:
        return None, errors, warnings

    df["days_booked_ahead"] = days.astype(int)
    if len(df) < MIN_ROWS:
        warnings.append(f"The brief asks for at least {MIN_ROWS} rows; this file has {len(df)}.")
    return df, [], warnings


def load_csv(source):
    """Read a CSV (path or uploaded file) and validate it -> (df, errors, warnings)."""
    try:
        raw = pd.read_csv(source)
    except pd.errors.EmptyDataError:
        return None, ["The file is empty."], []
    except (pd.errors.ParserError, UnicodeDecodeError):
        return None, ["The file could not be read as a CSV."], []
    return validate_dataframe(raw)


# ----------------------------------------------------------------------
# 2. Pandas analysis (all numbers are calculated here, never by the LLM)
# ----------------------------------------------------------------------
def add_derived_columns(df):
    df = df.copy()
    df["is_no_show"] = (df["no_show"] == "Yes").astype(int)
    df["lead_time_group"] = pd.cut(
        df["days_booked_ahead"], bins=[-1, 3, 7, 14, float("inf")], labels=LEAD_LABELS
    )
    return df


def rate_table(df, column, order):
    """No-show rate % = no-show appointments / total appointments in group * 100."""
    t = (
        df.groupby(column, observed=True)
        .agg(total=("appointment_id", "count"), no_shows=("is_no_show", "sum"))
        .reset_index()
    )
    t["no_show_rate_pct"] = (t["no_shows"] / t["total"] * 100).round(1)
    t[column] = pd.Categorical(t[column].astype(str), categories=order, ordered=True)
    t = t.sort_values(column).reset_index(drop=True)
    t[column] = t[column].astype(str)
    return t


def heatmap_tables(df):
    """Weekday x time_slot no-show rate (%) and appointment counts. Empty cells are NaN."""
    present = [d for d in WEEKDAYS if d in set(df["weekday"])]
    rate = df.pivot_table(index="weekday", columns="time_slot", values="is_no_show", aggfunc="mean")
    count = df.pivot_table(index="weekday", columns="time_slot", values="appointment_id", aggfunc="count")
    rate = (rate * 100).round(1).reindex(index=present, columns=TIME_SLOTS)
    count = count.reindex(index=present, columns=TIME_SLOTS)
    return rate, count


def build_aggregates(df):
    """Everything the AI is allowed to see: small aggregate tables, no rows, no IDs."""
    d = add_derived_columns(df)
    total = len(d)
    no_shows = int(d["is_no_show"].sum())
    rate, count = heatmap_tables(d)
    missed = d.pivot_table(index="weekday", columns="time_slot", values="is_no_show", aggfunc="sum")
    missed = missed.reindex(index=rate.index, columns=TIME_SLOTS)

    cells, empty = [], []
    for day in rate.index:
        for slot in TIME_SLOTS:
            n = count.loc[day, slot]
            if pd.isna(n):
                empty.append(f"{day} {slot}")
            else:
                cells.append({"label": f"{day} {slot}", "total": int(n),
                              "no_shows": int(missed.loc[day, slot]),
                              "rate": float(rate.loc[day, slot])})

    def rows(table, col):
        return [{"label": r[col], "total": int(r["total"]), "no_shows": int(r["no_shows"]),
                 "rate": float(r["no_show_rate_pct"])} for _, r in table.iterrows()]

    return {
        "overall": {"total": total, "no_shows": no_shows,
                    "rate": round(no_shows / total * 100, 1)},
        "weekday": rows(rate_table(d, "weekday", WEEKDAYS), "weekday"),
        "time_slot": rows(rate_table(d, "time_slot", TIME_SLOTS), "time_slot"),
        "lead_time": rows(rate_table(d, "lead_time_group", LEAD_LABELS), "lead_time_group"),
        "sms": rows(rate_table(d, "sms_sent", YES_NO), "sms_sent"),
        "heatmap": cells,
        "empty_cells": empty,
    }


def aggregates_to_text(agg):
    o = agg["overall"]
    lines = [f"Overall: {o['no_shows']} no-shows out of {o['total']} appointments ({o['rate']}%)."]
    sections = [("No-show rate by weekday", "weekday"), ("No-show rate by time slot", "time_slot"),
                ("No-show rate by days booked ahead", "lead_time"),
                ("No-show rate by SMS reminder sent (Yes/No)", "sms"),
                ("No-show rate by weekday and time slot", "heatmap")]
    for title, key in sections:
        lines.append(f"\n{title}:")
        for r in agg[key]:
            lines.append(f"- {r['label']}: {r['no_shows']} of {r['total']} missed ({r['rate']}%)")
    if agg["empty_cells"]:
        lines.append("\nNo appointments scheduled in: " + ", ".join(agg["empty_cells"]))
    return "\n".join(lines)


# ----------------------------------------------------------------------
# 3. Groq API
# ----------------------------------------------------------------------
def get_api_key():
    try:
        key = st.secrets.get("GROQ_API_KEY")  # Streamlit Secrets (deployed)
    except Exception:
        key = None  # no secrets file locally
    return key or os.getenv("GROQ_API_KEY")  # local .env


def load_prompt(filename, aggregates_text=None):
    text = (PROMPT_DIR / filename).read_text(encoding="utf-8")
    if aggregates_text is not None:
        text = text.replace("{aggregates}", aggregates_text)
    return text


def call_groq(prompt):
    api_key = get_api_key()
    if not api_key or api_key.startswith("your_"):
        raise AIError("GROQ_API_KEY is not set. Add it to Streamlit Secrets or a local .env file.")
    try:
        from groq import Groq

        client = Groq(api_key=api_key)
        resp = client.chat.completions.create(
            model=GROQ_MODEL,
            messages=[{"role": "user", "content": prompt}],
            temperature=0.4,
            max_tokens=600,
        )
        return resp.choices[0].message.content or ""
    except Exception as exc:  # network, auth, model name, rate limit ...
        raise AIError(
            f"The Groq API request failed ({type(exc).__name__}). "
            "Check your API key, model name and connection, then try again."
        ) from exc


# ----------------------------------------------------------------------
# 4. AI output validation
# ----------------------------------------------------------------------
_MEDICAL_PATTERNS = [
    r"medical\w*", r"diagnos\w*", r"treat\w*", r"medicat\w*", r"medicine\w*", r"prescri\w*",
    r"symptom\w*", r"disease\w*", r"illness\w*", r"therap\w*", r"surgery", r"infection\w*",
    r"pain", r"cure[sd]?", r"dosage", r"health condition",
]
MEDICAL_RE = re.compile(r"\b(" + "|".join(_MEDICAL_PATTERNS) + r")\b", re.IGNORECASE)


def find_medical_terms(text):
    return sorted({m.group(0).lower() for m in MEDICAL_RE.finditer(text)})


def check_free_text(text, label):
    text = (text or "").strip()
    if not text:
        raise AIOutputError(f"The AI returned an empty {label}.")
    terms = find_medical_terms(text)
    if terms:
        raise AIOutputError(f"The AI {label} was rejected because it contained medical wording.")
    return text


def parse_templates(raw):
    cleaned = re.sub(r"^```(?:json)?|```$", "", (raw or "").strip(), flags=re.MULTILINE).strip()
    if not cleaned:
        raise AIOutputError("The AI returned an empty response for the reminder templates.")
    try:
        data = json.loads(cleaned)
    except json.JSONDecodeError:
        match = re.search(r"\[.*\]", cleaned, flags=re.DOTALL)
        try:
            data = json.loads(match.group(0)) if match else None
        except json.JSONDecodeError:
            data = None
    if not isinstance(data, list) or len(data) != 3 or not all(isinstance(x, str) and x.strip() for x in data):
        raise AIOutputError("The AI did not return exactly 3 non-empty reminder templates.")
    return [x.strip() for x in data]


def check_templates(templates):
    results = []
    for text in templates:
        problems = []
        if len(text) >= SMS_LIMIT:
            problems.append(f"{len(text)} characters (must be under {SMS_LIMIT})")
        if find_medical_terms(text):
            problems.append("contains medical wording")
        results.append({"text": text, "length": len(text), "problems": problems})
    return results


def generate_valid_templates(max_attempts=2):
    """Ask for 3 templates; retry once if any is invalid. Never returns invalid templates."""
    last_error = "No templates were generated."
    for _ in range(max_attempts):
        raw = call_groq(load_prompt("reminder_templates.txt"))
        try:
            results = check_templates(parse_templates(raw))
        except AIOutputError as exc:
            last_error = str(exc)
            continue
        bad = [r for r in results if r["problems"]]
        if not bad:
            return results
        last_error = "Some templates were rejected: " + "; ".join(
            "/".join(r["problems"]) for r in bad
        ) + "."
    raise AIOutputError(f"{last_error} Please try again.")


def generate_ai_insights(agg_text):
    out = {"key": agg_text, "summary": None, "suggestions": None, "templates": None, "errors": []}
    tasks = [
        ("summary", lambda: check_free_text(
            call_groq(load_prompt("pattern_summary.txt", agg_text)), "summary")),
        ("suggestions", lambda: check_free_text(
            call_groq(load_prompt("operational_suggestions.txt", agg_text)), "suggestions")),
        ("templates", generate_valid_templates),
    ]
    for name, task in tasks:
        try:
            out[name] = task()
        except AIError as exc:
            out["errors"].append(str(exc))
            break  # same API problem would hit the next calls too
        except AIOutputError as exc:
            out["errors"].append(f"{name.title()}: {exc}")
    return out


# ----------------------------------------------------------------------
# 5. Streamlit UI
# ----------------------------------------------------------------------
def show_rate_section(title, table, column):
    st.subheader(title)
    fig = px.bar(table, x=column, y="no_show_rate_pct", text="no_show_rate_pct",
                 labels={"no_show_rate_pct": "No-show rate (%)", column: ""})
    fig.update_layout(xaxis={"categoryorder": "array", "categoryarray": list(table[column])})
    st.plotly_chart(fig)
    st.dataframe(table.rename(columns={"total": "Total", "no_shows": "No-shows",
                                       "no_show_rate_pct": "No-show rate (%)"}),
                 hide_index=True)


def show_ai_results(result):
    for msg in result["errors"]:
        st.error(msg)
    if result["summary"]:
        st.subheader("AI pattern summary")
        st.write(result["summary"])
    if result["suggestions"]:
        st.subheader("AI operational suggestions")
        st.write(result["suggestions"])
        st.caption("These are options to consider. Clinic administrators make the final decisions.")
    if result["templates"]:
        st.subheader("Reminder message templates")
        for i, t in enumerate(result["templates"], start=1):
            st.info(t["text"])
            st.caption(f"Template {i}: {t['length']} / {SMS_LIMIT} characters (must be under {SMS_LIMIT})")


def main():
    st.set_page_config(page_title="Clinic No-Show Analyzer", layout="wide")
    st.title("Clinic Appointment No-Show Analyzer")
    st.caption("Use synthetic data only. Do not upload real patient records. "
               "This tool gives scheduling insights, never medical advice.")

    with st.sidebar:
        st.header("Data")
        uploaded = st.file_uploader("Upload appointments CSV", type=["csv"])
        use_sample = st.checkbox("Use bundled sample data (data/appointments.csv)")

    if uploaded is not None:
        source = uploaded
    elif use_sample:
        if not SAMPLE_CSV.exists():
            st.error("Sample file data/appointments.csv was not found.")
            return
        source = SAMPLE_CSV
    else:
        st.info("Upload an appointments CSV, or tick the sample-data box in the sidebar.")
        return

    df, errors, warnings = load_csv(source)
    for w in warnings:
        st.warning(w)
    if errors:
        for e in errors:
            st.error(e)
        return

    departments = ["All"] + sorted(df["department"].unique())
    with st.sidebar:
        dept = st.selectbox("Department filter", departments)
    if dept != "All":
        df = df[df["department"] == dept]
    if df.empty:
        st.warning("No appointments match the current filter.")
        return

    agg = build_aggregates(df)
    d = add_derived_columns(df)
    o = agg["overall"]
    c1, c2, c3 = st.columns(3)
    c1.metric("Appointments", o["total"])
    c2.metric("No-shows", o["no_shows"])
    c3.metric("Overall no-show rate", f"{o['rate']}%")

    left, right = st.columns(2)
    with left:
        show_rate_section("No-show rate by weekday", rate_table(d, "weekday", WEEKDAYS), "weekday")
        show_rate_section("No-show rate by days booked ahead",
                          rate_table(d, "lead_time_group", LEAD_LABELS), "lead_time_group")
    with right:
        show_rate_section("No-show rate by time slot", rate_table(d, "time_slot", TIME_SLOTS), "time_slot")
        show_rate_section("No-show rate by SMS status", rate_table(d, "sms_sent", YES_NO), "sms_sent")

    st.subheader("No-show heatmap: weekday x time slot")
    rate, count = heatmap_tables(d)
    fig = px.imshow(rate, text_auto=True, aspect="auto", color_continuous_scale="Reds",
                    labels={"color": "No-show rate (%)", "x": "Time slot", "y": "Weekday"})
    st.plotly_chart(fig)
    if agg["empty_cells"]:
        st.caption("Blank cells have no appointments: " + ", ".join(agg["empty_cells"]) + ".")
    with st.expander("Appointment counts behind the heatmap"):
        st.dataframe(count.fillna(0).astype(int))

    st.divider()
    st.header("AI insights")
    st.caption("Only the aggregate figures above are sent to the AI. No rows, IDs or patient details.")
    agg_text = aggregates_to_text(agg)
    if st.button("Generate AI insights"):
        with st.spinner("Asking Groq..."):
            st.session_state["ai"] = generate_ai_insights(agg_text)
    stored = st.session_state.get("ai")
    if stored and stored["key"] == agg_text:
        show_ai_results(stored)


if __name__ == "__main__":
    main()
