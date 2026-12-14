# Test Log - AI-14 Clinic Appointment No-Show Analyzer

Only real results are recorded here. Anything not run is marked **Not run**.

## Run 1: automated checks (`python tests/run_tests.py`)

Environment: the developer's sandbox (not a deployed server), Python 3, no Groq network access.
These tests exercise the Python logic. AI responses are **mocked**; the **live Groq API was not called**.

First run: 16 passed, 1 failed. The failure (T9) was a bug in the test script (a mock from an
earlier test leaked into T9), not in the app. The test was fixed to reload the app module and re-run.

Re-run result: **17 passed, 0 failed.**

| # | Test input | Expected | Result |
|---|---|---|---|
| T1 | Bundled sample CSV (300 rows) | Loads; rates match an independent calculation using the csv module | PASS |
| T2 | Time slot with no appointments (Saturday Evening) | Empty heatmap cell, listed as "no appointments" | PASS |
| T3 | Reminder template of 170 characters (mocked AI) | Rejected; exactly 160 also rejected, 159 accepted | PASS |
| T4 | Empty CSV | Clear error | PASS |
| T5 | Malformed CSV (random text, binary bytes) | Clear error | PASS |
| T6 | Missing `weekday` column | Error names the column | PASS |
| T7 | `no_show = "Maybe"` | Invalid-value error | PASS |
| T8 | `days_booked_ahead = -4` | Invalid-value error | PASS |
| T9 | No GROQ_API_KEY set | Clear "key not set" message | PASS |
| T10 | Empty / blank / None AI output | Rejected | PASS |
| T11 | Non-JSON template response (mocked) | Rejected after one retry | PASS |
| T12 | AI text with diagnosis / treatment / medical / medication wording (mocked) | Rejected; a clean sentence is accepted | PASS |
| T13 | Only 2 templates returned (mocked) | Rejected | PASS |
| T14 | Groq client raising an exception (simulated) | Friendly API-failure message | PASS |
| T15 | Duplicate `appointment_id` | Error | PASS |
| T16 | Three valid templates (mocked) | Accepted, each under 160 characters | PASS |
| T17 | Streamlit smoke test (AppTest): sample data, then click "Generate AI insights" with no key | No crash; shows the key-missing error | PASS |

## Not run yet (to be done by you)

| Test | Status |
|---|---|
| Live Groq call with a valid key: do summary, suggestions and templates look sensible? | Not run |
| Live Groq call with a wrong key | Not run |
| Real model output tested for over-160-character templates or medical wording | Not run |
| Manual check in a browser (upload via the file uploader, heatmap rendering) | Not run |
| Deployment on Streamlit Community Cloud with the sample CSV | Not run |

## Prompt improvement (one change only)

Status: **Not run.** It needs live Groq calls.

Plan:
1. Run the current `prompts/reminder_templates.txt` at least 5 times with the live API. Record how many runs give valid templates on the first attempt (exactly 3, each under 160 characters, no medical wording).
2. Make ONE change to the prompt.
3. Re-run the same number of times and record the same counts.
4. Write down honestly whether it helped, including if it made no difference.

Before / after results: *(fill in after running)*
