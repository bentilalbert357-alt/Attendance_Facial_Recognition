**# Project: Facial Recognition Attendance System (Android Tablet)**



\## Context

I'm an intern, and this project was assigned to me by the company I'm

interning at. I'm a beginner with backend development, face recognition,

and databases — I've never built something like this before, so I need

things explained step by step, briefly, one step at a time, not all at

once.



\## The goal

Build an attendance system for the office:

1\. An Android tablet sits at the office entrance.

2\. It captures an employee's face and sends the photo to a backend server.

3\. The backend recognizes which employee it is and logs a check-in

&#x20;  timestamp to a database.

4\. HR can view/filter attendance records (who checked in, when) through

&#x20;  a simple dashboard.



\## Architecture (3 parts)

1\. \*\*Tablet app (Android, Kotlin + CameraX)\*\* — captures a photo, sends

&#x20;  it to the backend. No recognition logic lives here.

2\. \*\*Backend (Python + FastAPI)\*\* — receives photos, does face

&#x20;  recognition, logs attendance to a database. This is where the actual

&#x20;  "brains" of the system live.

3\. \*\*HR dashboard (simple web page)\*\* — queries the database and shows

&#x20;  records to HR, with filtering and CSV export.



Recognition deliberately lives on the backend, not the tablet — much

easier to build/debug in Python than in Android, and can be updated

without touching the tablet app.



\## Tech stack chosen

\- \*\*Backend framework:\*\* FastAPI (Python)

\- \*\*Server:\*\* Uvicorn

\- \*\*Database:\*\* SQLite for now (zero setup), designed to swap to

&#x20; PostgreSQL later just by changing one connection string

\- \*\*ORM:\*\* SQLAlchemy

\- \*\*Face recognition (not yet implemented):\*\* planned to use the

&#x20; `face\\\\\\\_recognition` Python library (or DeepFace) — compare a check-in

&#x20; photo's "face encoding" against each enrolled employee's stored encoding

\- \*\*Tablet:\*\* Android tablet, Kotlin + CameraX (not started yet)



\## Full build roadmap

1\. ✅ \*\*Backend skeleton\*\* — FastAPI project with `/enroll` (register an

&#x20;  employee + reference photo) and `/checkin` (accept a photo, log an

&#x20;  attendance record) endpoints, working end to end with a real SQLite

&#x20;  database. Recognition is stubbed out (`match\\\\\\\_employee()` always

&#x20;  returns None, so every check-in currently logs as "unrecognized" —

&#x20;  this is expected and intentional at this stage).

2\. ⬜ \*\*Add face recognition\*\* — install `face\\\\\\\_recognition`, generate

&#x20;  encodings for enrolled employees, compare check-in photos against

&#x20;  them, fill in `match\\\\\\\_employee()`.

3\. ⬜ \*\*Database refinement\*\* — add duplicate check-in prevention

&#x20;  (don't log twice within a few minutes), consider moving to PostgreSQL.

4\. ⬜ \*\*Android tablet app\*\* — Kotlin + CameraX app that captures a

&#x20;  photo and POSTs it to `/checkin`, shows a confirmation on screen.

5\. ⬜ \*\*HR dashboard\*\* — web page querying `/attendance`, filterable

&#x20;  table, CSV export.

6\. ⬜ \*\*Edge cases + pilot\*\* — test poor lighting, multiple faces,

&#x20;  unenrolled people; run a small real pilot before office-wide rollout.



Also flagged: since this handles employee biometric data, worth

checking with my supervisor about employee consent and a data

retention policy before going live.



\## Current status

---

## ✅ Completed Features & Milestones

### 1. Core Facial Recognition & Backend (FastAPI)
- [x] **Facial Recognition Pipeline**: Configured DeepFace model for high-accuracy identity verification and local database photo matching.
- [x] **Database Schema**: Configured SQLAlchemy with SQLite for storing employee profiles, enrollment face data, timestamped attendance logs, and event types (`check_in` / `check_out`).
- [x] **API Endpoints**:
  - `GET /attendance`: Fetches recent scan logs with timestamp, status, scan type, and calculated work hours.
  - `GET /employees`: Retrieves enrolled employees with present/absent status and department info.
  - `GET /attendance/export`: Filters logs by date range (`start_date`, `end_date`) and exports to CSV.

### 2. Frontend Dashboard Integration
- [x] **Real-Time Polling**: Built unified JavaScript polling mechanism updating dashboard logs and department lists every 5 seconds.
- [x] **Dynamic Scan Type Badges**: Implemented visual indicators differentiating **Check-In** (green) and **Check-Out** (blue) events.
- [x] **Work Hours Tracking**: Added safe calculation and rendering of daily work hours (`X.XX hrs`) per check-out event.
- [x] **Department Presence View**: Implemented active grouping of staff by department, displaying real-time present counts (e.g., `3/5 Present Today`).
- [x] **Script Refactoring**: Cleaned up duplicate functions and timer loops to optimize browser network calls and prevent state overwrite bugs.




\## Instructions for the AI reading this

Pick up from "Current status" above. Keep explanations brief and

strictly step-by-step (one step at a time, confirm it worked before

moving to the next) — I will tell you what I've done and what error

messages or output I'm seeing, and you should diagnose/continue from

there rather than restarting the whole plan.

