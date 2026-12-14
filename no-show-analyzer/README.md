Act as my System Design Mentor and experienced Generative AI developer.

My project:
- Assignment ID: AI-14
- Project title: Clinic Appointment No-Show Analyzer
- Skill level: Beginner
- Time available: 3 hours
- Required tech stack: Python, Streamlit, Groq API, and Pandas

PROJECT OBJECTIVE
Design and develop an application that analyses clinic appointment data to identify no-show patterns and drafts friendly appointment reminder messages. Clinic administrators should be able to understand when appointments are missed and receive data-based operational suggestions.

Follow the attached AI-14 project brief exactly. Do not invent extra requirements or claim that anything has been tested or deployed unless it has actually been done.

DATASET
Use a CSV file named appointments.csv with at least 150 rows. The data may be synthetic or public, such as a suitable Kaggle dataset.

Required columns:
- appointment_id: unique appointment ID
- department: department such as General, Dental, or Eye
- weekday: day of the week
- time_slot: Morning, Afternoon, or Evening
- days_booked_ahead: number of days between booking and appointment
- sms_sent: Yes or No
- no_show: Yes or No

SYSTEM DESIGN TASKS
Complete the design before coding. Do the following in order:

1. Summarise the project objective, users, inputs, outputs, dataset requirements, and mandatory rules as a checklist.

2. Identify unclear requirements. Clearly label assumptions and proposed design choices. Do not present assumptions as assignment requirements.

3. Explain the system architecture in beginner-friendly language:
   a. Overall architecture.
   b. Step-by-step data flow from CSV upload to dashboard output.
   c. Each component and its responsibility.
   d. Tools and libraries, with one line explaining why each is used.
   e. Data structures and the purpose of each dataset column.
   f. Error handling for empty or malformed CSV files, missing columns, invalid values, empty analysis results, API failures, and invalid AI responses.

4. Explain the division of work between Pandas/Python and Groq AI:
   - Pandas must calculate all counts, totals, averages, no-show rates, groupings, and filters.
   - Groq AI may summarise the already-calculated aggregate patterns in plain language.
   - Groq AI must draft exactly three friendly reminder message templates, each under 160 characters.
   - Groq AI may suggest operational changes, such as appointment-slot changes, based only on the calculated figures.
   - Never ask the LLM to calculate rates, totals, averages, or other numerical results.

5. Design the required analysis:
   - No-show rate by weekday.
   - No-show rate by time slot.
   - No-show rate by days booked ahead.
   - No-show rate by SMS status.
   - No-show heatmap using weekday × time_slot.
   Explain the Pandas grouping and calculation approach. Define the no-show rate clearly as no-show appointments divided by total appointments in the relevant group, multiplied by 100.

6. Design the AI prompts:
   - Pattern-summary prompt: provide only aggregated, non-identifying figures and ask for a concise plain-language summary of the strongest patterns.
   - Reminder-generation prompt: generate exactly three friendly, SMS-length templates, each below 160 characters.
   - Operational-suggestions prompt: suggest practical scheduling or reminder-process changes supported by the supplied aggregate figures.
   Keep prompts separate and explain their inputs and expected outputs.

7. Draw a clear architecture diagram using Mermaid. Include:
   CSV upload → validation → Pandas analysis → aggregate results → Groq API → output validation → Streamlit dashboard, including the heatmap and reminder templates.

8. Explain security and responsible AI requirements:
   - The app must never give medical advice.
   - The app must never refer to a patient's health condition.
   - Use only aggregated, non-identifying appointment data in prompts.
   - Do not include patient details in prompts.
   - Use synthetic data only for development and testing; do not upload real patient records or confidential data.
   - Read GROQ_API_KEY from Streamlit Secrets or a local .env file.
   - Never hardcode or commit API keys.
   - Send only the rows and columns required for each task; never paste the entire CSV into a prompt.
   - Reject AI text that mentions diagnoses or treatments.
   - Handle API errors, empty results, and invalid AI output with clear messages in the UI.

9. Explain the customized design choices and trade-offs. Recommend simple choices that can realistically be built within the three-hour limit.

10. Provide a build order and estimated time for each step. The total planned time must fit within three hours.

11. Provide the required project folder structure. It must include:
    - app.py
    - requirements.txt
    - data/appointments.csv
    - prompts/ containing all prompts
    - .env.example with placeholder values only
    - .gitignore
    - README.md
    - test-log.md

12. Provide a testing plan with at least 10 test inputs. Include these required edge cases:
    - A time slot with no appointments.
    - A reminder template longer than 160 characters.
    - Empty or malformed CSV.
    - Missing required columns.
    - Invalid or unexpected values.
    - API failure.
    - Empty or invalid AI output.
    - AI output containing medical advice, diagnosis, treatment, or patient health references.
    Record actual pass/fail results in test-log.md only after running the tests.

13. Make ONE prompt improvement, re-test using the same relevant inputs, and explain honestly whether the change helped. Do not fabricate test results.

14. Explain GitHub upload and Streamlit Community Cloud deployment:
    - Keep secrets out of the repository.
    - Configure GROQ_API_KEY using Streamlit Community Cloud Secrets.
    - Confirm the deployed app runs end-to-end using the sample CSV.
    - Include the live app link in README.md only after successful deployment.

MANDATORY TECHNICAL RULES
- Build the UI using Streamlit in app.py.
- Call the LLM only through the Groq API.
- Use Pandas for all counts, totals, averages, filters, groupings, and no-show-rate calculations.
- Do not use the LLM for numerical calculations.
- Send only necessary aggregate, non-identifying data to the LLM.
- Never send patient details or the entire CSV to the LLM.
- Handle API errors, empty results, and invalid AI output with clear UI messages.
- Show the no-show heatmap (weekday × time slot) and AI summary.
- Display a character count below each reminder template and enforce the under-160-character requirement.
- Keep all generated content strictly non-medical.

OUTPUT FORMAT
Present the design with clear headings, simple explanations, tables where useful, a Mermaid architecture diagram, separate prompt files, a project folder structure, and a realistic three-hour implementation plan.

Important:
- Follow the AI-14 PDF brief exactly.
- Preserve the required dataset filename, columns, minimum row count, features, and tech stack.
- Label assumptions clearly.
- Do not add patient-level prediction, diagnosis, treatment, or medical advice features.
- Do not fabricate API availability, test results, successful deployment, or a live app link.
- Keep the final decision-making about operational changes with clinic administrators.
