"""
Attendance system backend -- Step 2: Integrated DeepFace recognition (Dual-Mode).
Supports both Fast Vector Embedding mode and legacy Image-to-Image comparison.
"""


# =========================================================
# ⚙️ TOGGLE SWITCH
# True  = Fast Vector Mode (~0.1s response per check-in)
# False = Original Image-to-Image Mode (~2.0s response per check-in)
# =========================================================
USE_VECTOR_EMBEDDINGS = True


import os
import csv
import io
import json
import shutil
import uuid
import numpy as np
import database, models
import base64
import cv2

from datetime import datetime, timezone
from fastapi import FastAPI, Depends, UploadFile, File, Form, HTTPException
from sqlalchemy.orm import Session
from deepface import DeepFace
from fastapi.responses import FileResponse, StreamingResponse  # <--- Added StreamingResponse
from database import engine, get_db
from pydantic import BaseModel
from datetime import datetime
from typing import Optional
from fastapi import HTTPException, Depends, FastAPI
from sqlalchemy.orm import Session
from utils import format_work_hours

# 1. Import your database dependency and models
# (Adjust the module paths if your models live in 'models.py' or 'database.py')
from database import get_db 
from models import Employee, AttendanceLog 

import sqlite3

app = FastAPI(
    title="Attendance System API",
    description="Backend services for facial recognition kiosk & HR management dashboard",
    version="1.0.0"
)

def create_master_vector(vector_list: list) -> list:
    """Averages multiple 512-d or 128-d facial vectors into a single normalized master vector."""
    matrix = np.array(vector_list)
    mean_vec = np.mean(matrix, axis=0)
    # Normalize unit length to keep cosine distance math accurate
    normalized_vec = mean_vec / np.linalg.norm(mean_vec)
    return normalized_vec.tolist()

def auto_migrate():
    """Applies missing database columns automatically on server startup."""
    conn = sqlite3.connect("attendance.db")  # Replace with your .db filename if different
    cursor = conn.cursor()
    
    columns_to_ensure = [
        ("employees", "is_present", "BOOLEAN DEFAULT 0"),
        ("attendance_logs", "notes", "TEXT")
    ]
    
    for table, column, col_type in columns_to_ensure:
        try:
            cursor.execute(f"ALTER TABLE {table} ADD COLUMN {column} {col_type};")
            conn.commit()
            print(f"[Migration] Added missing column '{column}' to '{table}' table.")
        except sqlite3.OperationalError:
            pass  # Column already exists
            
    conn.close()

# Run migration immediately before FastAPI initialises
auto_migrate()


# 3. Pydantic Request Schema
class ManualAttendanceSchema(BaseModel):
    employee_id: int
    event_type: str  # 'check_in' or 'check_out'
    timestamp: datetime
    work_hours: Optional[float] = None
    notes: Optional[str] = "Field Work / HR Override"


from fastapi.responses import HTMLResponse


class RegisterAndEnrollSchema(BaseModel):
    name: str
    department: str
    images: list[str]

# Helper function to average vectors into a single master vector
def create_master_vector(vector_list: list) -> list:
    matrix = np.array(vector_list)
    mean_vec = np.mean(matrix, axis=0)
    normalized_vec = mean_vec / np.linalg.norm(mean_vec)
    return normalized_vec.tolist()


@app.get("/dashboard")
def serve_dashboard():
    """Serve the HR Admin Dashboard HTML page."""
    return FileResponse("templates/dashboard.html")

@app.on_event("startup")
def preload_models():
    print("🚀 Pre-loading DeepFace Facenet model into memory...")
    # Warm up the model with a tiny dummy call
    try:
        DeepFace.build_model("Facenet")
        print("✅ Facenet model ready for instant verification!")
    except Exception as e:
        print(f"⚠️ Model pre-load warning: {e}")

@app.post("/employees/register-and-enroll")
def register_and_enroll_employee(data: RegisterAndEnrollSchema, db: Session = Depends(get_db)):
    if not data.images or len(data.images) < 3:
        raise HTTPException(status_code=400, detail="At least 3 pose frames are required.")

    # 1. Save frame 0 locally as the permanent profile photo
    os.makedirs("static/uploads", exist_ok=True)
    avatar_filename = f"static/uploads/{data.name.lower().replace(' ', '_')}_profile.jpg"

    try:
        b64_avatar = data.images[0].split(",")[1] if "," in data.images[0] else data.images[0]
        with open(avatar_filename, "wb") as f:
            f.write(base64.b64decode(b64_avatar))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to save profile picture: {str(e)}")

    # 2. Instantiate employee record with non-null photo_path
    new_employee = models.Employee(
        name=data.name,
        department=data.department,
        photo_path=avatar_filename,
        face_encoding=None
    )
    db.add(new_employee)
    db.commit()
    db.refresh(new_employee)

    extracted_vectors = []

    # 3. Extract facial embeddings from all 3 frames
    for idx, b64_str in enumerate(data.images):
        temp_path = f"temp_enroll_{new_employee.id}_{idx}.jpg"
        try:
            if "," in b64_str:
                b64_str = b64_str.split(",")[1]

            img_bytes = base64.b64decode(b64_str)
            with open(temp_path, "wb") as f:
                f.write(img_bytes)

            # Extract facial embeddings via DeepFace
            objs = DeepFace.represent(
                img_path=temp_path,
                model_name="Facenet",
                detector_backend="yunet",  
                enforce_detection=False
            )
            
            if objs and len(objs) > 0:
                extracted_vectors.append(objs[0]["embedding"])
            else:
                raise Exception("No face detected in frame.")

        except Exception as e:
            # Cleanup on failure
            db.delete(new_employee)
            db.commit()
            if os.path.exists(avatar_filename):
                os.remove(avatar_filename)
            if os.path.exists(temp_path):
                os.remove(temp_path)
            raise HTTPException(status_code=500, detail=f"Error processing frame {idx + 1}: {str(e)}")

        finally:
            if os.path.exists(temp_path):
                os.remove(temp_path)

    # 4. Generate master vector and finalize record
    try:
        master_vector = [sum(col) / len(col) for col in zip(*extracted_vectors)]
        new_employee.face_encoding = json.dumps(master_vector)
        
        db.add(new_employee)
        db.commit()
    except Exception as e:
        db.delete(new_employee)
        db.commit()
        if os.path.exists(avatar_filename):
            os.remove(avatar_filename)
        raise HTTPException(status_code=500, detail=f"Failed to generate master vector: {str(e)}")

    return {
        "id": new_employee.id,
        "name": new_employee.name,
        "department": new_employee.department,
        "photo_path": new_employee.photo_path,
        "message": "Employee registered successfully!"
    }


@app.get("/enroll", response_class=HTMLResponse)
def get_enroll_page():
    with open("templates/enroll.html", "r", encoding="utf-8") as f:
        return f.read()


# 4. Make sure this route is defined AFTER app = FastAPI()
@app.post("/attendance/manual")
def create_manual_attendance(data: ManualAttendanceSchema, db: Session = Depends(get_db)):
    employee = db.query(Employee).filter(Employee.id == data.employee_id).first()
    if not employee:
        raise HTTPException(status_code=404, detail="Employee not found")

    # Create log using ONLY columns defined on AttendanceLog
    new_log = AttendanceLog(
        employee_id=employee.id,
        status="manual_override",
        event_type=data.event_type,
        timestamp=data.timestamp,
        work_hours=data.work_hours,
        photo_path="manual_override"  # Required placeholder since photo_path cannot be null
    )
    db.add(new_log)

    # Clean string: converts "Check-In" / "check-in" / "CHECK_IN" / "in" -> "check_in"
    clean_event_type = data.event_type.lower().replace("-", "_").replace(" ", "_").strip()

    if clean_event_type in ["check_in", "in"]:
        employee.is_present = True
    elif clean_event_type in ["check_out", "out"]:
        employee.is_present = False

    db.add(employee)  # Explicitly mark employee model as dirty/updated
    db.commit()
    db.refresh(employee)  # Refreshes python object with saved DB state

    return {
        "message": "Manual attendance logged successfully",
        "employee_id": employee.id,
        "is_present": employee.is_present
    }

def cosine_distance(vec1, vec2):
    """Calculates Cosine Distance between two numerical vectors."""
    a = np.array(vec1)
    b = np.array(vec2)
    return 1 - (np.dot(a, b) / (np.linalg.norm(a) * np.linalg.norm(b)))


# Create the database tables if they don't exist yet
models.Base.metadata.create_all(bind=engine)

EMPLOYEE_PHOTOS_DIR = "uploads/employees"
CHECKIN_PHOTOS_DIR = "uploads/checkins"
os.makedirs(EMPLOYEE_PHOTOS_DIR, exist_ok=True)
os.makedirs(CHECKIN_PHOTOS_DIR, exist_ok=True)


def save_upload(file: UploadFile, folder: str) -> str:
    """Save an uploaded photo to disk with a unique filename, return its path."""
    ext = os.path.splitext(file.filename)[1] or ".jpg"
    unique_name = f"{uuid.uuid4().hex}{ext}"
    path = os.path.join(folder, unique_name)
    with open(path, "wb") as buffer:
        shutil.copyfileobj(file.file, buffer)
    return path


def match_employee(photo_path: str, db: Session):
    employees = db.query(models.Employee).all()
    abs_checkin_path = os.path.abspath(photo_path)
    
    print(f"\n==========================================")
    print(f"--- STARTING FACE VERIFICATION ---")
    print(f"Check-in Photo Path: {abs_checkin_path}")
    print(f"Total Enrolled Employees in DB: {len(employees)}")
    print(f"==========================================")

    if len(employees) == 0:
        print("⚠️ WARNING: Your database has 0 employees! Please use POST /enroll first.")
        return None

    if not os.path.exists(abs_checkin_path) or os.path.getsize(abs_checkin_path) == 0:
        print("❌ ERROR: Check-in photo file missing or 0 bytes.")
        return None




    # =========================================================
    # ⚡ MODE A: VECTOR MATCHING (Fast Math Comparison)
    # =========================================================
    if USE_VECTOR_EMBEDDINGS:
        print("\n⚡ [MODE: VECTOR EMBEDDING] Starting fast math verification...")
        
        try:
            # 1. Extract vector representation from check-in photo with real face detection
            checkin_objs = DeepFace.represent(
                img_path=abs_checkin_path,
                model_name="Facenet",
                detector_backend="yunet", # 👈 Detects if a real face actually exists
                enforce_detection=True    # 👈 Raises error if no face is detected
            )
            checkin_vector = checkin_objs[0]["embedding"]
        except Exception as e:
            print(f"⚠️ Face Detection Failed (No valid face found in frame): {e}")
            return None

        BEST_MATCH = None
        LOWEST_DISTANCE = 0.40  # Facenet distance threshold

        # 2. Compare check-in vector against DB vectors using simple math
        for emp in employees:
            if not emp.face_encoding:
                print(f"⚠️ Skipped {emp.name}: No face_encoding stored. Re-enroll this employee.")
                continue

            try:
                emp_vector = json.loads(emp.face_encoding)

                print(f"\n--- Checking {emp.name} ---")
                print("Enrollment Vector Length:", len(emp_vector))
                print("Check-in Vector Length:", len(checkin_vector))
                
                dist = cosine_distance(checkin_vector, emp_vector)
                print(f"📊 Vector Distance for {emp.name}: {dist:.4f}")

                if dist < LOWEST_DISTANCE:
                    LOWEST_DISTANCE = dist
                    BEST_MATCH = emp

            except Exception as e:
                print(f"💥 Error processing vector for {emp.name}: {e}")

        if BEST_MATCH:
            print(f"✅ MATCH SUCCESS: {BEST_MATCH.name} (Distance: {LOWEST_DISTANCE:.4f})\n")
            return BEST_MATCH

        print("--- DEBUG: No valid match found (Flagged as Unrecognized) ---\n")
        return None

    # =========================================================
    # 🖼️ MODE B: IMAGE-TO-IMAGE MATCHING (Original Fallback)
    # =========================================================
    else:
        print("\n🖼️ [MODE: IMAGE-TO-IMAGE] Starting deep image comparison...")
        for emp in employees:
            print(f"\n--- Checking against DB ID {emp.id}: {emp.name} ---")
            
            if not emp.photo_path:
                print(f"⚠️ Skipped {emp.name}: No photo path in DB.")
                continue

            abs_emp_path = os.path.abspath(emp.photo_path)
            if not os.path.exists(abs_emp_path) or os.path.getsize(abs_emp_path) == 0:
                print(f"⚠️ Skipped {emp.name}: Reference photo file missing on disk.")
                continue

            try:
                print(f"Running DeepFace comparison for {emp.name}...")
                result = DeepFace.verify(
                    img1_path=abs_checkin_path,
                    img2_path=abs_emp_path,
                    model_name="Facenet",
                    detector_backend="yunet",
                    enforce_detection=False
                )
                
                distance = result.get("distance", 999.0)
                threshold = result.get("threshold", 0.40   )
                print(f"📊 DISTANCE SCORE FOR {emp.name}: {distance:.4f} (Threshold: {threshold})")

                if distance < threshold:
                    print(f"✅ MATCH SUCCESS: {emp.name} (Distance {distance:.4f} < {threshold})\n")
                    return emp
                else:
                    print(f"❌ NO MATCH: Distance {distance:.4f} is above threshold ({threshold})")

            except Exception as e:
                root_cause = getattr(e, '__cause__', e)
                print(f"💥 CRASH DURING COMPARISON for {emp.name}: {e} | Cause: {root_cause}")

        print("\n==========================================")
        print("--- DEBUG: No valid match found for any enrolled employee ---")
        print("==========================================\n")
        return None


@app.get("/")
def root():
    return {"status": "ok", "message": "Attendance API is running"}

@app.get("/kiosk")
def serve_kiosk():
    """Serve the live webcam check-in page."""
    return FileResponse("templates/kiosk.html")
@app.get("/api/attendance")
def get_attendance_logs(db: Session = Depends(database.get_db)):
    logs = db.query(models.AttendanceLog).all()
    
    results = []
    for log in logs:
        raw_hours = log.work_hours
        formatted_hours = "0m"

        if raw_hours:
            try:
                # Converts old float decimals (e.g., 2.90) into "2h 54m"
                val = float(raw_hours)
                total_mins = int(val * 60)
                hrs = total_mins // 60
                mins = total_mins % 60
                formatted_hours = f"{hrs}h {mins}m" if hrs > 0 else f"{mins}m"
            except ValueError:
                # Already formatted as "2h 54m"
                formatted_hours = str(raw_hours)

        results.append({
            "id": log.id,
            "employee_id": log.employee_id,
            "status": log.status,
            "timestamp": log.timestamp,
            "work_hours": formatted_hours
        })

    return results

@app.get("/attendance/export")
def export_attendance_csv(
    start_date: str = None,
    end_date: str = None,
    db: Session = Depends(get_db)
):
    """
    Export attendance records as a downloadable CSV file.
    Supports optional filtering by start_date and end_date (YYYY-MM-DD format).
    """
    query = db.query(models.AttendanceLog)

    # Apply optional Start Date filter
    if start_date:
        try:
            start_dt = datetime.strptime(start_date, "%Y-%m-%d")
            query = query.filter(models.AttendanceLog.timestamp >= start_dt)
        except ValueError:
            pass

    # Apply optional End Date filter (includes full end day up to 23:59:59)
    if end_date:
        try:
            end_dt = datetime.strptime(end_date, "%Y-%m-%d").replace(hour=23, minute=59, second=59)
            query = query.filter(models.AttendanceLog.timestamp <= end_dt)
        except ValueError:
            pass

    logs = query.order_by(models.AttendanceLog.timestamp.desc()).all()

    # Build CSV in memory
    output = io.StringIO()
    writer = csv.writer(output)

    # Write CSV Header
    writer.writerow(["Log ID", "Timestamp", "Employee Name", "Department", "Status"])

    # Write Data Rows
    for log in logs:
        emp_name = log.employee.name if log.employee else "Unrecognized"
        dept = log.employee.department if (log.employee and log.employee.department) else "N/A"
        time_str = log.timestamp.strftime("%Y-%m-%d %H:%M:%S") if log.timestamp else ""
        writer.writerow([log.id, time_str, emp_name, dept, log.status])

    # Convert to downloadable byte stream
    output.seek(0)
    filename = f"attendance_report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"

    return StreamingResponse(
        io.BytesIO(output.getvalue().encode("utf-8")),
        media_type="text/csv",
        headers={"Content-Disposition": f"attachment; filename={filename}"}
    )


# main.py
from config import DEPARTMENTS

@app.get("/api/departments")
def get_departments():
    return DEPARTMENTS


@app.post("/enroll")
def enroll_employee(
    name: str = Form(...),
    department: str = Form(None),
    photo: UploadFile = File(...),
    db: Session = Depends(get_db),
):
    """Register a new employee with a reference photo and vector encoding."""
    # 1. Always save physical photo to disk (keeps photo_path valid)
    photo_path = save_upload(photo, EMPLOYEE_PHOTOS_DIR)

    # 2. Extract vector numbers if Vector Mode is active
    encoding_json = None
    if USE_VECTOR_EMBEDDINGS:
        try:
            print(f"Generating vector embedding for {name}...")
            objs = DeepFace.represent(
                img_path=photo_path,
                model_name="Facenet",
                detector_backend="yunet",  # 👈 Prevents opencv.dnn dependency crashes
                enforce_detection=False
            )
            vector = objs[0]["embedding"]
            encoding_json = json.dumps(vector)  # Store array as JSON string
        except Exception as e:
            print(f"⚠️ Could not generate vector during enrollment for {name}: {e}")

    # 3. Save both photo path AND face_encoding to SQLite
    employee = models.Employee(
        name=name,
        department=department,
        photo_path=photo_path,
        face_encoding=encoding_json,
    )
    db.add(employee)
    db.commit()
    db.refresh(employee)

    return {
        "id": employee.id,
        "name": employee.name,
        "department": employee.department,
        "photo_path": employee.photo_path,
        "vector_enrolled": encoding_json is not None
    }


# Set Start Time to 8:00 AM
SHIFT_START_HOUR = 8
SHIFT_START_MINUTE = 0

@app.post("/checkin")
def check_in(
    photo: UploadFile = File(...),
    db: Session = Depends(get_db),
):
    photo_path = save_upload(photo, CHECKIN_PHOTOS_DIR)
    matched_employee = match_employee(photo_path, db)

    # 🛑 STOP EARLY: Do NOT process check-in or write log if face is unrecognized/missing
    if not matched_employee:
        return {
            "status": "unrecognized",
            "employee_name": None,
            "department": "N/A",
            "event_type": None,
            "work_hours": None,
            "encouragement": "❌ Face not recognized. Please align properly with the camera.",
            "timestamp": datetime.now(),
        }

    now = datetime.now()
    today_start = now.replace(hour=0, minute=0, second=0, microsecond=0)

    # Query all successful check-ins for THIS specific employee today
    today_logs = (
        db.query(models.AttendanceLog)
        .filter(
            models.AttendanceLog.employee_id == matched_employee.id,
            models.AttendanceLog.status == "matched",
            models.AttendanceLog.timestamp >= today_start,
        )
        .order_by(models.AttendanceLog.timestamp.asc())
        .all()
    )

    if len(today_logs) == 0:
        # 1st Scan of the Day -> CHECK-IN
        event_type = "check_in"
        message = "🌟 Checked IN! Have a fantastic working day!"
        work_hours = "0m"
    else:
        # 2nd (or subsequent) Scan of the Day -> CHECK-OUT
        event_type = "check_out"
        first_scan_time = today_logs[0].timestamp
        
        # Calculate total time worked so far today
        duration = now - first_scan_time
        seconds = int(duration.total_seconds())

        hrs = seconds // 3600
        mins = (seconds % 3600) // 60
        
        work_hours = f"{hrs}h {mins}m" if hrs > 0 else f"{mins}m"
        message = f"👋 Checked OUT! Total working time today: {work_hours}"

    # Record log entry ONLY for valid, matched employees
    log = models.AttendanceLog(
        employee_id=matched_employee.id,
        photo_path=photo_path,
        status="matched",
        event_type=event_type,
        work_hours=work_hours,
        timestamp=now,
    )
    db.add(log)
    db.commit()
    db.refresh(log)

    return {
        "status": log.status,
        "employee_name": matched_employee.name,
        "department": matched_employee.department if matched_employee.department else "N/A",
        "event_type": event_type,
        "work_hours": work_hours,
        "encouragement": message,
        "timestamp": log.timestamp,
    }

@app.post("/checkout")
def checkout_employee(employee_id: int, db: Session = Depends(database.get_db)):
    # 1. Fetch employee's latest check-in record from database
    last_checkin = db.query(models.AttendanceLog).filter(
        models.AttendanceLog.employee_id == employee_id,
        models.AttendanceLog.event_type == "check_in"
    ).order_by(models.AttendanceLog.timestamp.desc()).first()

    now = datetime.datetime.utcnow()
    
    # 2. Calculate readable work duration string (e.g., "2h 26m")
    readable_hours = "0m"
    if last_checkin and last_checkin.timestamp:
        readable_hours = format_work_hours(last_checkin.timestamp, now)

    # 3. Save check-out event log to database
    checkout_log = models.AttendanceLog(
        employee_id=employee_id,
        event_type="check_out",
        status="matched",
        timestamp=now,
        work_hours=readable_hours  # Saves string like "2h 26m"
    )
    
    db.add(checkout_log)
    db.commit()

    return {
        "status": "success",
        "message": "Checked out successfully",
        "work_hours": readable_hours
    }

@app.get("/employees")
def list_employees(db: Session = Depends(get_db)):
    """
    List all enrolled employees with their current day's attendance status (Present / Absent).
    """
    employees = db.query(models.Employee).all()
    
    # Get midnight today to check today's check-ins
    today_start = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
    
    # Query IDs of employees who checked in today (matching facial scan or manual override)
    today_logs = (
        db.query(models.AttendanceLog.employee_id)
        .filter(models.AttendanceLog.timestamp >= today_start)
        .filter(models.AttendanceLog.status.in_(["matched", "manual_override"]))
        .all()
    )
    present_employee_ids = {log[0] for log in today_logs if log[0] is not None}

    result = []
    for emp in employees:
        # Determine status from today's dynamic logs OR model column flag
        is_present_today = (emp.id in present_employee_ids) or bool(getattr(emp, "is_present", False))
        
        # Safely resolve employee name across column model variations
        emp_name = (
            getattr(emp, "name", None) 
            or getattr(emp, "full_name", None) 
            or getattr(emp, "employee_name", None) 
            or f"Employee #{emp.id}"
        )
        
        # Safely resolve department string
        raw_dept = getattr(emp, "department", None)
        emp_dept = raw_dept.strip() if (raw_dept and isinstance(raw_dept, str) and raw_dept.strip()) else "General"

        result.append({
            "id": emp.id,
            "name": emp_name,
            "department": emp_dept,
            "is_present": is_present_today
        })

    return result

@app.get("/attendance")
def list_attendance(
    limit: int = 15,
    db: Session = Depends(get_db)
):
    logs = db.query(models.AttendanceLog).order_by(
        models.AttendanceLog.timestamp.desc()
    ).all()

    result = []
    for log in logs:
        emp = log.employee
        emp_name = emp.name if emp else "Unrecognized"
        dept = emp.department if (emp and emp.department) else "N/A"

        formatted_hours = log.work_hours
        if log.work_hours is not None:
            if isinstance(log.work_hours, (float, int)):
                # Convert numeric float to string format "Xh Ym"
                total_mins = int(log.work_hours * 60)
                hrs = total_mins // 60
                mins = total_mins % 60
                formatted_hours = f"{hrs}h {mins}m" if hrs > 0 else f"{mins}m"
            elif isinstance(log.work_hours, str):
                # If it's a string float like "2.90", convert safely
                try:
                    val = float(log.work_hours)
                    total_mins = int(val * 60)
                    hrs = total_mins // 60
                    mins = total_mins % 60
                    formatted_hours = f"{hrs}h {mins}m" if hrs > 0 else f"{mins}m"
                except ValueError:
                    # Already formatted string (e.g., "2h 54m")
                    formatted_hours = log.work_hours

        result.append({
            "id": log.id,
            "employee_name": emp_name,
            "department": dept,
            "status": log.status,
            "event_type": log.event_type or "N/A",
            "work_hours": formatted_hours,
            "timestamp": log.timestamp,
        })

    return result


@app.get("/employees/available-ids")
def get_available_enrollment_ids(db: Session = Depends(get_db)):
    """
    Returns employees who do not have a registered face encoding yet.
    """
    unenrolled = db.query(models.Employee).filter(
        (models.Employee.face_encoding == None) | (models.Employee.face_encoding == "")
    ).all()

    return [
        {"id": emp.id, "name": emp.name, "department": emp.department}
        for emp in unenrolled
    ]


@app.get("/employees/next-available")
def get_next_available_employee(db: Session = Depends(get_db)):
    """
    Finds the first employee without a face encoding in the database.
    """
    employee = db.query(models.Employee).filter(
        (models.Employee.face_encoding == None) | (models.Employee.face_encoding == "")
    ).first()

    if not employee:
        raise HTTPException(status_code=404, detail="All employees are already enrolled!")

    return {
        "id": employee.id,
        "name": employee.name,
        "department": employee.department
    }

# Temporary debug snippet: Print all routes on startup
for route in app.routes:
    if hasattr(route, "methods"):
        print(f"Registered Route: {route.methods} -> {route.path}")

@app.delete("/employees/{employee_id}")
def delete_employee(employee_id: int, db: Session = Depends(get_db)):
    # 1. Fetch employee record from DB
    emp = db.query(models.Employee).filter(models.Employee.id == employee_id).first()
    if not emp:
        raise HTTPException(status_code=404, detail="Employee not found")

    # 2. Delete the profile photo file from disk if it exists
    if emp.photo_path and os.path.exists(emp.photo_path):
        try:
            os.remove(emp.photo_path)
        except Exception as e:
            print(f"⚠️ Warning: Could not delete photo file {emp.photo_path}: {e}")

    # 3. Delete employee from SQLite database
    db.delete(emp)
    db.commit()

    return {"message": f"Successfully deleted employee '{emp.name}' (ID: {employee_id})"}
