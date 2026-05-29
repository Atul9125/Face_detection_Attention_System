from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse, JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from anti_spoof import detect_blink_in_frames
import cv2
import numpy as np
import base64
import os
import json
import io
import csv
from datetime import datetime
from anti_spoof import check_blink
import mediapipe as mp
from notification import notify_absent_students

app = FastAPI()

app.mount("/static", StaticFiles(directory="static"), name="static")
templates = Jinja2Templates(directory="templates")

# ── Home Page ──────────────────────────────────────────────────────────────
@app.get("/", response_class=HTMLResponse)
def home(request: Request):
    return templates.TemplateResponse("index.html", {"request": request})

# ── Attendance Page ────────────────────────────────────────────────────────
@app.get("/attendance", response_class=HTMLResponse)
def attendance_page(request: Request):
    return templates.TemplateResponse("attendance.html", {"request": request})

# ── Check Face API — Registration ke time chehra valid hai? ────────────────
@app.post("/check-face")
async def check_face(request: Request):
    try:
        data      = await request.json()
        image_b64 = data['image']

        header, encoded = image_b64.split(',', 1)
        img_bytes = base64.b64decode(encoded)
        np_arr    = np.frombuffer(img_bytes, np.uint8)
        img       = cv2.imdecode(np_arr, cv2.IMREAD_COLOR)

        if img is None:
            return JSONResponse({"face_found": False})

        face_cascade = cv2.CascadeClassifier(
            cv2.data.haarcascades + 'haarcascade_frontalface_default.xml'
        )
        gray  = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        faces = face_cascade.detectMultiScale(
            gray, scaleFactor=1.2, minNeighbors=3
        )

        return JSONResponse({"face_found": len(faces) > 0})

    except Exception as e:
        return JSONResponse({"face_found": False})

# ── Register API ───────────────────────────────────────────────────────────
@app.post("/register")
async def register(request: Request):
    try:
        data       = await request.json()
        student    = data['student']
        photos     = data['photos']

        naam       = student['naam']
        enrollment = student['enrollment']
        branch     = student['branch']
        year       = student['year']
        section    = student['section']

        folder_name = f"{naam}_{enrollment}".replace(" ", "_")
        save_path   = os.path.join("dataset", folder_name)
        os.makedirs(save_path, exist_ok=True)

        face_cascade = cv2.CascadeClassifier(
            cv2.data.haarcascades + 'haarcascade_frontalface_default.xml'
        )

        saved_count = 0
        for i, photo_b64 in enumerate(photos):
            header, encoded = photo_b64.split(',', 1)
            img_bytes = base64.b64decode(encoded)
            np_arr    = np.frombuffer(img_bytes, np.uint8)
            img       = cv2.imdecode(np_arr, cv2.IMREAD_COLOR)

            if img is None:
                continue

            gray  = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
            faces = face_cascade.detectMultiScale(
                gray, scaleFactor=1.2, minNeighbors=3
            )

            if len(faces) > 0:
                x, y, w, h = max(faces, key=lambda f: f[2] * f[3])
                face_img   = gray[y:y+h, x:x+w]
                face_img   = cv2.resize(face_img, (200, 200))
                cv2.imwrite(f"{save_path}/{saved_count+1}.jpg", face_img)
                saved_count += 1

        if saved_count == 0:
            return JSONResponse({
                "success": False,
                "message": "Koi chehra detect nahi hua! Achhi roshni mein dobara try karein."
            })

        # Student info save
        students_file = "models/students.json"
        students = {}
        if os.path.exists(students_file):
            with open(students_file, 'r') as f:
                students = json.load(f)

        students[enrollment] = {
            "naam":         naam,
            "enrollment":   enrollment,
            "branch":       branch,
            "year":         year,
            "section":      section,
            "phone":        student.get('phone', ''),
            "email":        student.get('email', ''),
            "parent_email": student.get('parent_email', ''),
            "parent_phone": student.get('parent_phone', ''),
            "folder":       folder_name
}

        with open(students_file, 'w') as f:
            json.dump(students, f, indent=2)

        train_result = train_model()

        return JSONResponse({
            "success": True,
            "message": f"{naam} register hua! {saved_count} photos. {train_result}"
        })

    except Exception as e:
        return JSONResponse({"success": False, "message": str(e)})

# ── Recognize API — Attendance scan ───────────────────────────────────────
# ── Recognize API — Attendance scan ───────────────────────────────────────
@app.post("/recognize")
async def recognize(request: Request):
    try:
        data      = await request.json()
        image_b64 = data['image']
        frames    = data.get('frames', [])

        header, encoded = image_b64.split(',', 1)
        img_bytes = base64.b64decode(encoded)
        np_arr    = np.frombuffer(img_bytes, np.uint8)
        img       = cv2.imdecode(np_arr, cv2.IMREAD_COLOR)

        if img is None:
            return JSONResponse({"found": False})

        # ── Blink Detection (Anti-Spoofing) ──────────────────────────────
        if frames and not detect_blink_in_frames(frames):
            return JSONResponse({
                "found":    False,
                "spoof":    True,
                "message":  "⚠️ Blink detect nahi hua — Real face nahi lag raha!"
            })

        # ── Face Recognition ─────────────────────────────────────────────
        trainer_file  = "models/trainer.yml"
        labelmap_file = "models/label_map.json"
        students_file = "models/students.json"

        if not all(os.path.exists(f) for f in
                   [trainer_file, labelmap_file, students_file]):
            return JSONResponse({"found": False, "error": "Model nahi mila"})

        recognizer = cv2.face.LBPHFaceRecognizer_create()
        recognizer.read(trainer_file)

        with open(labelmap_file, 'r') as f:
            label_map = json.load(f)
        with open(students_file, 'r') as f:
            students = json.load(f)

        face_cascade = cv2.CascadeClassifier(
            cv2.data.haarcascades + 'haarcascade_frontalface_default.xml'
        )
        gray  = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        faces = face_cascade.detectMultiScale(
            gray, scaleFactor=1.2, minNeighbors=3
        )

        if len(faces) == 0:
            return JSONResponse({"found": False})

        x, y, w, h = max(faces, key=lambda f: f[2] * f[3])
        face_roi   = cv2.resize(gray[y:y+h, x:x+w], (200, 200))

        label_id, confidence = recognizer.predict(face_roi)
        match_pct = round(100 - confidence, 1)

        if match_pct < 45:
            return JSONResponse({"found": False})

        enrollment = label_map.get(str(label_id))
        if not enrollment or enrollment not in students:
            return JSONResponse({"found": False})

        student  = students[enrollment]
        time_str = datetime.now().strftime("%H:%M:%S")

        newly_marked = mark_attendance(student, time_str)

        return JSONResponse({
            "found":        True,
            "naam":         student['naam'],
            "enrollment":   enrollment,
            "branch":       student['branch'],
            "year":         student['year'],
            "section":      student['section'],
            "confidence":   match_pct,
            "time":         time_str,
            "newly_marked": newly_marked
        })

    except Exception as e:
        return JSONResponse({"found": False, "error": str(e)})

# ── Mark Attendance ────────────────────────────────────────────────────────
def mark_attendance(student, time_str):
    today    = datetime.now().strftime("%Y-%m-%d")
    att_file = f"attendance/attendance_{today}.json"

    records = {}
    if os.path.exists(att_file):
        with open(att_file, 'r') as f:
            records = json.load(f)

    enrollment = student['enrollment']
    if enrollment in records:
        return False

    records[enrollment] = {
        "naam":       student['naam'],
        "enrollment": enrollment,
        "branch":     student['branch'],
        "year":       student['year'],
        "section":    student['section'],
        "time":       time_str,
        "date":       today
    }

    with open(att_file, 'w') as f:
        json.dump(records, f, indent=2)

    return True

# ── Today Attendance ───────────────────────────────────────────────────────
@app.get("/today-attendance")
def today_attendance():
    today    = datetime.now().strftime("%Y-%m-%d")
    att_file = f"attendance/attendance_{today}.json"

    if not os.path.exists(att_file):
        return JSONResponse({"records": []})

    with open(att_file, 'r') as f:
        records = json.load(f)

    return JSONResponse({"records": list(records.values())})

# ── Export CSV ─────────────────────────────────────────────────────────────
@app.get("/export-csv")
def export_csv():
    today    = datetime.now().strftime("%Y-%m-%d")
    att_file = f"attendance/attendance_{today}.json"

    if not os.path.exists(att_file):
        return JSONResponse({"error": "Aaj ki attendance nahi mili"})

    with open(att_file, 'r') as f:
        records = json.load(f)

    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(['Naam', 'Enrollment', 'Branch', 'Year', 'Section', 'Time', 'Date'])

    for r in records.values():
        writer.writerow([
            r['naam'], r['enrollment'], r['branch'],
            r['year'], r['section'], r['time'], r['date']
        ])

    output.seek(0)
    return StreamingResponse(
        io.BytesIO(output.getvalue().encode()),
        media_type="text/csv",
        headers={"Content-Disposition": f"attachment; filename=attendance_{today}.csv"}
    )

# ── All Students ───────────────────────────────────────────────────────────
@app.get("/all-students")
def all_students():
    students_file = "models/students.json"
    if not os.path.exists(students_file):
        return JSONResponse({"students": {}})
    with open(students_file, 'r') as f:
        students = json.load(f)
    return JSONResponse({"students": students})

# ── Manual Attendance ──────────────────────────────────────────────────────
@app.post("/manual-attendance")
async def manual_attendance(request: Request):
    try:
        data       = await request.json()
        enrollment = data['enrollment']

        students_file = "models/students.json"
        if not os.path.exists(students_file):
            return JSONResponse({"success": False, "message": "Students nahi mile"})

        with open(students_file, 'r') as f:
            students = json.load(f)

        if enrollment not in students:
            return JSONResponse({
                "success": False,
                "message": "Student registered nahi hai!"
            })

        student  = students[enrollment]
        time_str = datetime.now().strftime("%H:%M:%S")
        mark_attendance(student, time_str)

        return JSONResponse({"success": True, "time": time_str})

    except Exception as e:
        return JSONResponse({"success": False, "message": str(e)})

# ── Dashboard Page ─────────────────────────────────────────────────────────
@app.get("/dashboard", response_class=HTMLResponse)
def dashboard_page(request: Request):
    return templates.TemplateResponse("dashboard.html", {"request": request})

@app.get("/test-notification")
def test_notification():
    count = notify_absent_students()
    return JSONResponse({
        "message": f"{count} notifications send ki gayi!"
    })
 
@app.post("/recognize")
async def recognize(request: Request):
    try:
        data      = await request.json()
        image_b64 = data['image']
        frames    = data.get('frames', [])  # Multiple frames for blink detection

        header, encoded = image_b64.split(',', 1)
        img_bytes = base64.b64decode(encoded)
        np_arr    = np.frombuffer(img_bytes, np.uint8)
        img       = cv2.imdecode(np_arr, cv2.IMREAD_COLOR)

        if img is None:
            return JSONResponse({"found": False})

        # ── Blink Detection (Anti-Spoofing) ──────────────────────────────
        blink_detected = False
        if frames:
            mp_face_mesh = mp.solutions.face_mesh
            with mp_face_mesh.FaceMesh(
                static_image_mode=True,
                max_num_faces=1,
                min_detection_confidence=0.5
            ) as face_mesh:
                for frame_b64 in frames[-10:]:  # Last 10 frames check karo
                    try:
                        _, enc = frame_b64.split(',', 1)
                        fb     = base64.b64decode(enc)
                        fa     = np.frombuffer(fb, np.uint8)
                        fi     = cv2.imdecode(fa, cv2.IMREAD_COLOR)
                        if fi is None:
                            continue
                        rgb    = cv2.cvtColor(fi, cv2.COLOR_BGR2RGB)
                        result = face_mesh.process(rgb)
                        if result.multi_face_landmarks:
                            lm = result.multi_face_landmarks[0].landmark
                            h, w = fi.shape[:2]
                            if check_blink(lm, w, h):
                                blink_detected = True
                                break
                    except:
                        continue

        if frames and not blink_detected:
            return JSONResponse({
                "found": False,
                "spoof": True,
                "message": "⚠️ Blink detect nahi hua — Real face nahi lag raha!"
            })

        # ── Face Recognition ─────────────────────────────────────────────
        trainer_file  = "models/trainer.yml"
        labelmap_file = "models/label_map.json"
        students_file = "models/students.json"

        if not all(os.path.exists(f) for f in
                   [trainer_file, labelmap_file, students_file]):
            return JSONResponse({"found": False, "error": "Model nahi mila"})

        recognizer = cv2.face.LBPHFaceRecognizer_create()
        recognizer.read(trainer_file)

        with open(labelmap_file, 'r') as f:
            label_map = json.load(f)
        with open(students_file, 'r') as f:
            students = json.load(f)

        face_cascade = cv2.CascadeClassifier(
            cv2.data.haarcascades + 'haarcascade_frontalface_default.xml'
        )
        gray  = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        faces = face_cascade.detectMultiScale(
            gray, scaleFactor=1.2, minNeighbors=3
        )

        if len(faces) == 0:
            return JSONResponse({"found": False})

        x, y, w, h = max(faces, key=lambda f: f[2] * f[3])
        face_roi   = cv2.resize(gray[y:y+h, x:x+w], (200, 200))

        label_id, confidence = recognizer.predict(face_roi)
        match_pct = round(100 - confidence, 1)

        if match_pct < 45:
            return JSONResponse({"found": False})

        enrollment = label_map.get(str(label_id))
        if not enrollment or enrollment not in students:
            return JSONResponse({"found": False})

        student  = students[enrollment]
        time_str = datetime.now().strftime("%H:%M:%S")

        newly_marked = mark_attendance(student, time_str)

        return JSONResponse({
            "found":        True,
            "naam":         student['naam'],
            "enrollment":   enrollment,
            "branch":       student['branch'],
            "year":         student['year'],
            "section":      student['section'],
            "confidence":   match_pct,
            "time":         time_str,
            "newly_marked": newly_marked
        })

    except Exception as e:
        return JSONResponse({"found": False, "error": str(e)})
    
# ── Monthly Report ─────────────────────────────────────────────────────────
from report import generate_excel, generate_pdf
from fastapi.responses import FileResponse

@app.get("/report/excel")
def download_excel(year: int = None, month: int = None):
    now   = datetime.now()
    year  = year  or now.year
    month = month or now.month
    path  = generate_excel(year, month)
    if not path:
        return JSONResponse({"error": "Data nahi mila!"})
    return FileResponse(
        path,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        filename=f"attendance_{year}_{month:02d}.xlsx"
    )

@app.get("/report/pdf")
def download_pdf(year: int = None, month: int = None):
    now   = datetime.now()
    year  = year  or now.year
    month = month or now.month
    path  = generate_pdf(year, month)
    if not path:
        return JSONResponse({"error": "Data nahi mila!"})
    return FileResponse(
        path,
        media_type="application/pdf",
        filename=f"attendance_{year}_{month:02d}.pdf"
    )

# ── Monthly Report ─────────────────────────────────────────────────────────
@app.get("/monthly-report")
def monthly_report(month: str = None, year: str = None):
    from datetime import datetime
    import calendar

    now = datetime.now()
    target_month = int(month) if month else now.month
    target_year  = int(year)  if year  else now.year

    students_file = "models/students.json"
    if not os.path.exists(students_file):
        return JSONResponse({"students": [], "days": []})

    with open(students_file, 'r') as f:
        students = json.load(f)

    # Us month ke sab days dhundho
    _, days_in_month = calendar.monthrange(target_year, target_month)
    all_days = []
    attendance_by_day = {}

    for day in range(1, days_in_month + 1):
        date_str = f"{target_year}-{target_month:02d}-{day:02d}"
        att_file = f"attendance/attendance_{date_str}.json"

        if os.path.exists(att_file):
            all_days.append(date_str)
            with open(att_file, 'r') as f:
                records = json.load(f)
            attendance_by_day[date_str] = set(records.keys())

    # Har student ki attendance calculate karo
    report = []
    for enrollment, info in students.items():
        present_days = sum(
            1 for day, present_set in attendance_by_day.items()
            if enrollment in present_set
        )
        total_days = len(all_days)
        percentage = round((present_days / total_days * 100), 1) if total_days > 0 else 0

        report.append({
            "naam":         info['naam'],
            "enrollment":   enrollment,
            "branch":       info['branch'],
            "year":         info['year'],
            "section":      info['section'],
            "present_days": present_days,
            "total_days":   total_days,
            "percentage":   percentage,
            "status":       "good" if percentage >= 75 else "warning" if percentage >= 50 else "danger"
        })

    # Percentage se sort karo
    report.sort(key=lambda x: x['percentage'], reverse=True)

    month_name = calendar.month_name[target_month]

    return JSONResponse({
        "month":      month_name,
        "year":       target_year,
        "total_days": len(all_days),
        "students":   report
    })
# ── Train Model ────────────────────────────────────────────────────────────
def train_model():
    students_file = "models/students.json"
    if not os.path.exists(students_file):
        return "Koi student nahi mila."

    with open(students_file, 'r') as f:
        students = json.load(f)

    recognizer = cv2.face.LBPHFaceRecognizer_create()
    faces, labels, label_map = [], [], {}

    for label_id, (enrollment, info) in enumerate(students.items()):
        folder = os.path.join("dataset", info['folder'])
        label_map[label_id] = enrollment

        if not os.path.exists(folder):
            continue

        for img_file in os.listdir(folder):
            img_path = os.path.join(folder, img_file)
            img      = cv2.imread(img_path, cv2.IMREAD_GRAYSCALE)
            if img is not None:
                faces.append(cv2.resize(img, (200, 200)))
                labels.append(label_id)

    if not faces:
        return "Photos nahi mili."

    recognizer.train(faces, np.array(labels))
    recognizer.save("models/trainer.yml")

    with open("models/label_map.json", 'w') as f:
        json.dump(label_map, f)

    return f"Model train hua — {len(students)} students."