import smtplib
import os
import json
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from datetime import datetime
from dotenv import load_dotenv

load_dotenv()

EMAIL_ADDRESS  = os.getenv('EMAIL_ADDRESS')
EMAIL_PASSWORD = os.getenv('EMAIL_PASSWORD')

# ── Email bhejo ──────────────────────────────────────────────────────────
def send_email(to_email, student_naam, branch, year, section, date):
    try:
        msg = MIMEMultipart('alternative')
        msg['Subject'] = f"⚠️ Attendance Alert — {student_naam} Aaj Absent Hai"
        msg['From']    = EMAIL_ADDRESS
        msg['To']      = to_email

        html = f"""
        <html>
        <body style="font-family: Arial, sans-serif; max-width: 500px; margin: 0 auto;">
            <div style="background: #1D9E75; padding: 20px; border-radius: 8px 8px 0 0;">
                <h2 style="color: white; margin: 0;">⚠️ Attendance Alert</h2>
            </div>
            <div style="background: #f9f9f9; padding: 24px; border-radius: 0 0 8px 8px;">
                <p style="font-size: 15px; color: #333;">
                    Aapke ward <strong>{student_naam}</strong>
                    aaj <strong>{date}</strong> ko college nahi aaye.
                </p>
                <div style="background: white; padding: 16px; border-radius: 8px;
                            border-left: 4px solid #E24B4A; margin: 16px 0;">
                    <table style="width: 100%; font-size: 14px;">
                        <tr><td style="color:#666;">Naam</td><td><b>{student_naam}</b></td></tr>
                        <tr><td style="color:#666;">Branch</td><td><b>{branch}</b></td></tr>
                        <tr><td style="color:#666;">Year</td><td><b>{year} Year</b></td></tr>
                        <tr><td style="color:#666;">Section</td><td><b>{section}</b></td></tr>
                        <tr><td style="color:#666;">Date</td><td><b>{date}</b></td></tr>
                    </table>
                </div>
                <p style="font-size: 13px; color: #888;">
                    Yeh message Face Attendance System dwara automatically bheja gaya hai.
                </p>
            </div>
        </body>
        </html>
        """

        msg.attach(MIMEText(html, 'html'))

        with smtplib.SMTP_SSL('smtp.gmail.com', 465) as smtp:
            smtp.login(EMAIL_ADDRESS, EMAIL_PASSWORD)
            smtp.sendmail(EMAIL_ADDRESS, to_email, msg.as_string())

        print(f"✅ Email sent: {student_naam} → {to_email}")
        return True

    except Exception as e:
        print(f"❌ Email error: {e}")
        return False

# ── Absent students dhundho aur notify karo ──────────────────────────────
def notify_absent_students():
    today         = datetime.now().strftime("%Y-%m-%d")
    students_file = "models/students.json"
    att_file      = f"attendance/attendance_{today}.json"

    if not os.path.exists(students_file):
        print("Koi student registered nahi hai.")
        return 0

    with open(students_file, 'r') as f:
        students = json.load(f)

    present_enrollments = set()
    if os.path.exists(att_file):
        with open(att_file, 'r') as f:
            records = json.load(f)
            present_enrollments = set(records.keys())

    absent_students = [
        s for s in students.values()
        if s['enrollment'] not in present_enrollments
    ]

    print(f"\n📋 Aaj {len(absent_students)} students absent hain:")

    sent_count = 0
    for student in absent_students:
        naam    = student['naam']
        email   = student.get('parent_email', '') or student.get('email', '')
        branch  = student['branch']
        year    = student['year']
        section = student['section']

        print(f"  → {naam} ({student['enrollment']})")

        if email:
            if send_email(email, naam, branch, year, section, today):
                sent_count += 1
        else:
            print(f"     ⚠️ Email nahi hai — skip")

    save_notification_log(today, absent_students, sent_count)
    print(f"\n✅ {sent_count} email notifications send ki gayi!")
    return sent_count

# ── Log save karo ────────────────────────────────────────────────────────
def save_notification_log(date, absent_students, sent_count):
    log_file = f"attendance/notification_log_{date}.json"
    log = {
        "date":            date,
        "time":            datetime.now().strftime("%H:%M:%S"),
        "absent_count":    len(absent_students),
        "sent_count":      sent_count,
        "absent_students": [s['naam'] for s in absent_students]
    }
    with open(log_file, 'w') as f:
        json.dump(log, f, indent=2)
    print(f"📝 Log saved: {log_file}")