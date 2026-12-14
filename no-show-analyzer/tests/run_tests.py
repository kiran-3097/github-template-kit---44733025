"""Simple test runner: python tests/run_tests.py

Covers the Python logic and mocked AI responses. It does NOT call the live Groq API.
"""
import csv
import io
import os
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import app  # noqa: E402

SAMPLE = app.SAMPLE_CSV
HEADER = "appointment_id,department,weekday,time_slot,days_booked_ahead,sms_sent,no_show\n"
ROW = "A1,General,Monday,Morning,3,Yes,No\n"
results = []


def case(name):
    def deco(fn):
        try:
            fn()
            results.append((name, "PASS", ""))
        except Exception as exc:  # noqa: BLE001
            results.append((name, "FAIL", f"{type(exc).__name__}: {exc}"))
        return fn
    return deco


def load(text):
    return app.load_csv(io.StringIO(text))


@case("T1 valid sample CSV loads (>=150 rows) and rates match an independent calculation")
def _():
    df, errors, warnings = app.load_csv(SAMPLE)
    assert not errors and not warnings and len(df) >= 150, (errors, warnings, len(df))
    tot, miss = defaultdict(int), defaultdict(int)
    with open(SAMPLE, newline="") as f:
        for r in csv.DictReader(f):
            tot[r["weekday"]] += 1
            miss[r["weekday"]] += r["no_show"] == "Yes"
    t = app.rate_table(app.add_derived_columns(df), "weekday", app.WEEKDAYS)
    for _, row in t.iterrows():
        assert abs(row["no_show_rate_pct"] - round(miss[row["weekday"]] / tot[row["weekday"]] * 100, 1)) < 1e-9


@case("T2 time slot with no appointments (Saturday Evening) shows as empty, not 0%")
def _():
    df, _, _ = app.load_csv(SAMPLE)
    rate, count = app.heatmap_tables(app.add_derived_columns(df))
    assert str(rate.loc["Saturday", "Evening"]) == "nan"
    assert "Saturday Evening" in app.build_aggregates(df)["empty_cells"]


@case("T3 reminder template of 170 characters is rejected (mocked AI, both attempts)")
def _():
    import json
    long = "x" * 170
    app.call_groq = lambda prompt: json.dumps(["Hi {name}, see you at {time}!", "Reminder for {time}.", long])
    try:
        app.generate_valid_templates()
        raise AssertionError("expected AIOutputError")
    except app.AIOutputError as exc:
        assert "170 characters" in str(exc)
    # boundary: exactly 160 is also rejected (must be UNDER 160)
    assert app.check_templates(["y" * 160])[0]["problems"]
    assert not app.check_templates(["y" * 159])[0]["problems"]


@case("T4 empty CSV file gives a clear error")
def _():
    _, errors, _ = load("")
    assert errors and "empty" in errors[0].lower()


@case("T5 malformed CSV (random text / binary bytes) gives a clear error")
def _():
    _, e1, _ = load("this is not a csv\njust some words\n")
    assert e1
    _, e2, _ = app.load_csv(io.BytesIO(b"\x00\x01\xff\xfe\x80garbage"))
    assert e2


@case("T6 missing required column (weekday) names the column")
def _():
    _, errors, _ = load("appointment_id,department,time_slot,days_booked_ahead,sms_sent,no_show\nA1,General,Morning,3,Yes,No\n")
    assert errors and "weekday" in errors[0]


@case("T7 invalid value no_show='Maybe' is reported")
def _():
    _, errors, _ = load(HEADER + "A1,General,Monday,Morning,3,Yes,Maybe\n")
    assert errors and "no_show" in errors[0]


@case("T8 negative days_booked_ahead is reported")
def _():
    _, errors, _ = load(HEADER + "A1,General,Monday,Morning,-4,Yes,No\n")
    assert errors and "days_booked_ahead" in errors[0]


@case("T9 missing API key gives a clear message (no network)")
def _():
    import importlib
    importlib.reload(app)  # earlier tests replace app.call_groq with mocks; restore the real one
    os.environ.pop("GROQ_API_KEY", None)
    app.get_api_key = lambda: None
    try:
        app.call_groq("hello")
        raise AssertionError("expected AIError")
    except app.AIError as exc:
        assert "GROQ_API_KEY" in str(exc)


@case("T10 empty AI output is rejected")
def _():
    for bad in ["", "   ", None]:
        try:
            app.check_free_text(bad, "summary")
            raise AssertionError("expected AIOutputError")
        except app.AIOutputError:
            pass


@case("T11 non-JSON template response is rejected after retry (mocked AI)")
def _():
    calls = []
    app.call_groq = lambda prompt: (calls.append(1), "Sure! Here are some reminders: 1) Hi 2) Hello")[1]
    try:
        app.generate_valid_templates()
        raise AssertionError("expected AIOutputError")
    except app.AIOutputError:
        assert len(calls) == 2


@case("T12 AI text with diagnosis/treatment/medical wording is rejected")
def _():
    for text in ["Patients with a diagnosis miss more visits.", "Offer treatment reminders.",
                 "This is not medical advice.", "Your medication appointment is tomorrow."]:
        try:
            app.check_free_text(text, "summary")
            raise AssertionError(f"not rejected: {text}")
        except app.AIOutputError:
            pass
    assert app.check_free_text("Mondays have the highest no-show rate (21.0%).", "summary")
    import json
    app.call_groq = lambda prompt: json.dumps(["Hi {name}, your treatment visit is at {time}.", "Hello!", "See you soon!"])
    try:
        app.generate_valid_templates()
        raise AssertionError("expected AIOutputError")
    except app.AIOutputError:
        pass


@case("T13 only 2 templates returned is rejected (exactly 3 required)")
def _():
    import json
    app.call_groq = lambda prompt: json.dumps(["Hi {name}!", "See you at {time}!"])
    try:
        app.generate_valid_templates()
        raise AssertionError("expected AIOutputError")
    except app.AIOutputError:
        pass


@case("T14 Groq client raising an error is converted to a friendly AIError (simulated failure)")
def _():
    import importlib
    import groq
    importlib.reload(app)  # restore the real call_groq/get_api_key patched in earlier tests
    app.get_api_key = lambda: "test-key-not-real"

    class Boom:
        def __init__(self, **kw):
            pass

        class chat:
            class completions:
                @staticmethod
                def create(**kw):
                    raise RuntimeError("simulated network failure")

    groq.Groq = Boom
    try:
        app.call_groq("hello")
        raise AssertionError("expected AIError")
    except app.AIError as exc:
        assert "failed" in str(exc) and "simulated" not in str(exc)


@case("T15 duplicate appointment_id is reported")
def _():
    _, errors, _ = load(HEADER + ROW + ROW)
    assert errors and "unique" in errors[0]


@case("T16 valid templates (3, each under 160, non-medical) are accepted (mocked AI)")
def _():
    import json
    import importlib
    importlib.reload(app)
    app.call_groq = lambda prompt: json.dumps(
        ["Hi {name}! Friendly reminder of your visit at {time}. Reply if you need to reschedule.",
         "Hello {name}, we look forward to seeing you at {time}. Call us if plans change.",
         "Reminder: appointment at {time}. Can't make it? Please let us know. Thank you!"])
    res = app.generate_valid_templates()
    assert len(res) == 3 and all(r["length"] < 160 and not r["problems"] for r in res)


@case("T17 Streamlit smoke test: app runs with sample data and shows an error (not a crash) without an API key")
def _():
    import importlib
    from streamlit.testing.v1 import AppTest
    importlib.reload(app)
    os.environ.pop("GROQ_API_KEY", None)
    at = AppTest.from_file(str(Path(__file__).resolve().parent.parent / "app.py"), default_timeout=60)
    at.run()
    assert not at.exception, at.exception
    at.sidebar.checkbox[0].check().run()
    assert not at.exception, at.exception
    assert len(at.metric) == 3
    at.button[0].click().run()
    assert not at.exception, at.exception
    assert any("GROQ_API_KEY" in e.value for e in at.error), [e.value for e in at.error]


width = max(len(r[0]) for r in results)
for name, status, detail in results:
    print(f"{status}  {name}" + (f"  -> {detail}" if detail else ""))
print(f"\n{sum(r[1]=='PASS' for r in results)} passed, {sum(r[1]=='FAIL' for r in results)} failed")
sys.exit(1 if any(r[1] == "FAIL" for r in results) else 0)
