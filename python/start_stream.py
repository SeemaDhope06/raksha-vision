import cv2
import numpy as np
import face_recognition
import pickle
import os
import smtplib
import time
import requests
import sys
import traceback
from email.message import EmailMessage
from email.utils import make_msgid
from PIL import Image, ImageTk
import tkinter as tk

# Windows console safety: avoid UnicodeEncodeError on print()
try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass
os.environ.setdefault("PYTHONIOENCODING", "utf-8")

def load_local_env_file(path=".env"):
    """Tiny .env loader so spawned python process gets project env vars."""
    try:
        if not os.path.exists(path):
            return
        with open(path, "r", encoding="utf-8") as f:
            for raw in f:
                line = raw.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                key, value = line.split("=", 1)
                key = key.strip()
                value = value.strip().strip('"').strip("'")
                if key and key not in os.environ:
                    os.environ[key] = value
    except Exception:
        # Non-fatal; process can continue with existing env
        pass

load_local_env_file(".env")

# ==== CONFIG ====
ENCODINGS_FILE = "python/encodings.pkl"
UNAUTHORIZED_FOLDER = "public/unauthorized"
LOG_FILE = "python/stream.log"
ADMIN_EMAIL = os.getenv(
    "RAKSHA_ADMIN_EMAIL",
    os.getenv("ADMIN_ORIGINAL_EMAIL", "seemadhope2004@gmail.com"),
)
SENDER_EMAIL = os.getenv(
    "RAKSHA_SENDER_EMAIL",
    os.getenv("SMTP_EMAIL", "hello.novacops@gmail.com"),
)
SENDER_PASSWORD = os.getenv(
    "RAKSHA_SENDER_PASSWORD",
    os.getenv("SMTP_PASSWORD", "vghbbajgeqoutrtg"),
)
SOLDIERS_API_URL = os.getenv("RAKSHA_SOLDIERS_API_URL", "http://localhost:3000/api/soldiers")

# ==== FUNCTIONS ====

def log_message(message):
    stamp = time.strftime("%Y-%m-%d %H:%M:%S")
    line = f"[{stamp}] {message}"
    print(line)
    try:
        with open(LOG_FILE, "a", encoding="utf-8") as file:
            file.write(line + "\n")
    except Exception:
        pass

def load_encodings(path):
    if not os.path.exists(path):
        raise FileNotFoundError(f"Encodings file '{path}' not found.")
    with open(path, "rb") as f:
        data = pickle.load(f)
    if "encodings" not in data or "names" not in data:
        raise ValueError("Encodings file structure invalid.")
    return data["encodings"], data["names"]

def fetch_authorized_labels():
    """
    Pull allowed identifiers from the backend. We only display a recognized label
    if it exists in the backend soldiers list; otherwise it is treated as Unknown.
    """
    try:
        res = requests.get(SOLDIERS_API_URL, timeout=5)
        res.raise_for_status()
        soldiers = res.json() or []
        allowed = set()
        for s in soldiers:
            if isinstance(s, dict):
                email = s.get("email")
                if isinstance(email, str) and email.strip():
                    allowed.add(email.strip())
        return allowed
    except Exception as e:
        log_message(f"[WARN] Failed to fetch soldiers list from backend: {e}")
        # Security-first fallback: if backend list is unavailable,
        # do not trust stale local labels.
        return set()

def save_unknown_face(frame):
    os.makedirs(UNAUTHORIZED_FOLDER, exist_ok=True)
    timestamp = time.strftime("%Y%m%d-%H%M%S")
    path = os.path.join(UNAUTHORIZED_FOLDER, f"unknown_{timestamp}.jpg")
    cv2.imwrite(path, frame)
    return path, timestamp

def send_alert_email(image_path, timestamp):
    try:
        if not SENDER_PASSWORD:
            log_message("[EMAIL ERROR] Missing SMTP_PASSWORD/RAKSHA_SENDER_PASSWORD. Email not sent.")
            return

        msg = EmailMessage()
        msg["Subject"] = "🚨 Unauthorized Access Attempt - RakshaVision"
        msg["From"] = SENDER_EMAIL
        msg["To"] = ADMIN_EMAIL

        # HTML Email Body
        html_content = f"""\
        <!DOCTYPE html>
        <html>
        <head>
            <meta charset="utf-8" />
            <style>
                body {{
                    font-family: Arial, sans-serif;
                    background-color: #f8f9fa;
                    margin: 0; padding: 0;
                }}
                .container {{
                    max-width: 600px;
                    margin: auto;
                    background-color: #ffffff;
                    border-radius: 8px;
                    box-shadow: 0 2px 10px rgba(0, 0, 0, 0.1);
                    overflow: hidden;
                }}
                .header {{
                    background-color: #2c3e50;
                    color: white;
                    text-align: center;
                    padding: 20px;
                }}
                .header img {{
                    width: 100px;
                    margin-bottom: 15px;
                }}
                .content {{
                    padding: 20px;
                    color: #333;
                    line-height: 1.6;
                }}
                .alert {{
                    background-color: #f8d7da;
                    color: #721c24;
                    padding: 15px;
                    border-radius: 5px;
                    margin: 20px 0;
                    border: 1px solid #f5c6cb;
                }}
                .details {{
                    background-color: #f1f1f1;
                    padding: 15px;
                    border-radius: 5px;
                    font-size: 14px;
                }}
                .unauthorized-img {{
                    width: 100%;
                    max-width: 300px;
                    margin: 20px auto;
                    display: block;
                    border-radius: 8px;
                }}
                .footer {{
                    padding: 20px;
                    text-align: center;
                    color: #777;
                    font-size: 12px;
                }}
            </style>
        </head>
        <body>
            <div class="container">
                <div class="header">
                    <img src="https://upload.wikimedia.org/wikipedia/commons/thumb/e/ea/Flag_of_Indian_Army.svg/1280px-Flag_of_Indian_Army.svg.png" alt="RakshaVision"/>
                    <h1>RakshaVision | Real-time Surveillance</h1>
                </div>
                <div class="content">
                    <h2>⚠ Unauthorized Access Attempt Detected!</h2>
                    <p>An unauthorized individual has been detected by RakshaVision. Details below:</p>
                    <div class="alert">
                        <strong>Alert:</strong> Unauthorized access attempt detected.
                    </div>
                    <div class="details">
                        <p><strong>Timestamp:</strong> {timestamp}</p>
                    </div>
                    <img src="cid:unauth_img" alt="Unauthorized Access Attempt" class="unauthorized-img"/>
                    <p>If this alert is unexpected, please contact the security team immediately.</p>
                </div>
                <div class="footer">
                    <p>Made with ♥ by NovaCops</p>
                    <img src="https://upload.wikimedia.org/wikipedia/commons/thumb/e/ea/Flag_of_Indian_Army.svg/1280px-Flag_of_Indian_Army.svg.png" width="100"/>
                </div>
            </div>
        </body>
        </html>
        """

        image_cid = make_msgid(domain="raksha.local")
        msg.add_alternative(html_content.replace("cid:unauth_img", f"cid:{image_cid[1:-1]}"), subtype="html")

        # Attach image inline
        with open(image_path, "rb") as img:
            msg.get_payload()[0].add_related(img.read(), maintype="image", subtype="jpeg", cid=image_cid)

        # Send via Gmail SMTP
        with smtplib.SMTP_SSL("smtp.gmail.com", 465) as server:
            server.login(SENDER_EMAIL, SENDER_PASSWORD)
            server.send_message(msg)
        log_message(f"[EMAIL SENT] Alert sent to admin: {ADMIN_EMAIL}")
    except Exception as e:
        log_message(f"[EMAIL ERROR] {e}")
        log_message(traceback.format_exc())

# ==== MAIN FUNCTION WITH TKINTER ====

def start_raksha_vision():
    log_message("[INFO] Loading encodings...")
    known_encodings, known_names = load_encodings(ENCODINGS_FILE)
    log_message(f"[INFO] Loaded {len(known_names)} known faces.")
    allowed_labels = fetch_authorized_labels()
    log_message(f"[INFO] Loaded {len(allowed_labels)} authorized labels from backend.")
    log_message("[INFO] Starting video stream...")
    cam = cv2.VideoCapture(0)
    if not cam.isOpened():
        log_message("[ERROR] Cannot access the camera.")
        return

    root = tk.Tk()
    root.title("Raksha-Vision | Live Stream")

    lbl_video = tk.Label(root)
    lbl_video.pack()

    lbl_info = tk.Label(root, text="Press 'Q' to close", font=("Arial", 14))
    lbl_info.pack(pady=10)

    unknown_logged = set()
    last_unknown_alert_time = 0.0
    UNKNOWN_ALERT_COOLDOWN_SEC = 60
    def update_frame():
        nonlocal last_unknown_alert_time
        ret, frame = cam.read()
        if not ret:
            lbl_info.config(text="Camera not available", fg="red")
            return

        rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        face_locations = face_recognition.face_locations(rgb_frame)
        face_encodings = face_recognition.face_encodings(rgb_frame, face_locations)

        for (top, right, bottom, left), face_encoding in zip(face_locations, face_encodings):
            matches = face_recognition.compare_faces(known_encodings, face_encoding, tolerance=0.5)
            name = "Unknown"

            face_distances = face_recognition.face_distance(known_encodings, face_encoding)
            if len(face_distances) > 0:
                best_match_index = np.argmin(face_distances)
                if matches[best_match_index]:
                    candidate = known_names[best_match_index]
                    if candidate in allowed_labels:
                        name = candidate

            # OpenCV uses BGR color order
            color = (0, 255, 0) if name != "Unknown" else (255, 0, 0)
            cv2.rectangle(frame, (left, top), (right, bottom), color, 2)
            (text_width, text_height), baseline = cv2.getTextSize(
                name, cv2.FONT_HERSHEY_SIMPLEX, 0.6, 1
            )
            label_right = left + text_width + 12
            label_top = max(bottom - text_height - baseline - 10, 0)
            cv2.rectangle(frame, (left, label_top), (label_right, bottom), color, cv2.FILLED)
            cv2.putText(
                frame,
                name,
                (left + 6, bottom - baseline - 5),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.6,
                (255, 255, 255),
                1,
            )

            if name == "Unknown":
                now = time.time()
                if (now - last_unknown_alert_time) >= UNKNOWN_ALERT_COOLDOWN_SEC:
                    last_unknown_alert_time = now
                    timestamp = time.strftime("%Y-%m-%d %H:%M:%S")
                    unknown_logged.add(timestamp)
                    saved_path, saved_ts = save_unknown_face(frame)
                    log_message(f"[ALERT] Unknown detected -> {saved_path}")
                    send_alert_email(saved_path, saved_ts)
                    notify_backend()

        img = Image.fromarray(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))
        imgtk = ImageTk.PhotoImage(image=img)
        lbl_video.imgtk = imgtk
        lbl_video.configure(image=imgtk)
        lbl_video.after(10, update_frame)

    def close_window(event=None):
        log_message("[INFO] Exiting RakshaVision...")
        cam.release()
        root.destroy()

    root.bind("<q>", close_window)
    root.bind("<Q>", close_window)

    update_frame()
    root.mainloop()

def notify_backend():
    try:
        url = "http://localhost:3000/api/security/email-alert"

        response = requests.post(url)

        if response.status_code == 200:
            log_message("[BACKEND] Email count updated")
        else:
            log_message(f"[BACKEND ERROR] {response.text}")

    except Exception as e:
        log_message(f"[BACKEND CONNECTION ERROR] {e}")

# ==== RUN ====
if __name__ == "__main__":
    start_raksha_vision()
