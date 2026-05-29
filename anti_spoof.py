import mediapipe as mp
import numpy as np
import cv2
import base64

LEFT_EYE  = [362, 385, 387, 263, 373, 380]
RIGHT_EYE = [33, 160, 158, 133, 153, 144]

def eye_aspect_ratio(landmarks, eye_points, img_w, img_h):
    coords = [(int(landmarks[i].x * img_w), int(landmarks[i].y * img_h)) for i in eye_points]
    A = np.linalg.norm(np.array(coords[1]) - np.array(coords[5]))
    B = np.linalg.norm(np.array(coords[2]) - np.array(coords[4]))
    C = np.linalg.norm(np.array(coords[0]) - np.array(coords[3]))
    return (A + B) / (2.0 * C)

def check_blink(landmarks, img_w, img_h):
    left  = eye_aspect_ratio(landmarks, LEFT_EYE,  img_w, img_h)
    right = eye_aspect_ratio(landmarks, RIGHT_EYE, img_w, img_h)
    avg   = (left + right) / 2.0
    return avg < 0.25  # 0.22 → 0.25 (zyada sensitive)

def detect_blink_in_frames(frames_b64_list):
    """Multiple frames mein blink detect karo"""

    if not frames_b64_list:
        return False

    try:
        face_mesh = mp.solutions.face_mesh.FaceMesh(
            static_image_mode=True,
            max_num_faces=1,
            min_detection_confidence=0.4  # 0.5 → 0.4 (aasaan detect)
        )
    except Exception:
        # MediaPipe load nahi hua — blink skip karo
        return True

    blink_found = False

    for frame_b64 in frames_b64_list[-12:]:  # Last 12 frames check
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
                lm   = result.multi_face_landmarks[0].landmark
                h, w = fi.shape[:2]
                if check_blink(lm, w, h):
                    blink_found = True
                    break
        except Exception:
            continue

    face_mesh.close()
    return blink_found