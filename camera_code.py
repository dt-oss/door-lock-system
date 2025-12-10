# File path: /mnt/data/facial_recognition_with_timer.py

import face_recognition
import cv2
import numpy as np
from picamera2 import Picamera2
import time
import pickle
import RPi.GPIO as GPIO  # For servo control

# Setup GPIO for servo motor using BOARD numbering
SERVO_PIN = 16  # Physical pin 11 corresponds to GPIO 17 in BCM mode
GPIO.setmode(GPIO.BOARD)
GPIO.setup(SERVO_PIN, GPIO.OUT)

# Initialize PWM for servo motor (50Hz frequency)
servo_pwm = GPIO.PWM(SERVO_PIN, 50)
servo_pwm.start(0)  # Start with servo at rest

def rotate_servo(angle):
    """Rotate servo to a specific angle."""
    duty_cycle = 2 + (angle / 18)  # Convert angle to duty cycle
    GPIO.output(SERVO_PIN, True)
    servo_pwm.ChangeDutyCycle(duty_cycle)
    time.sleep(0.5)  # Allow servo to reach position
    GPIO.output(SERVO_PIN, False)
    servo_pwm.ChangeDutyCycle(0)

# Load pre-trained face encodings
print("[INFO] Loading encodings...")
with open("encodings.pickle", "rb") as f:
    data = pickle.loads(f.read())
known_face_encodings = data["encodings"]
known_face_names = data["names"]

# Initialize the camera
picam2 = Picamera2()
picam2.configure(picam2.create_preview_configuration(main={"format": 'XRGB8888', "size": (1920, 1080)}))
picam2.start()

# Initialize variables
cv_scaler = 4
face_locations = []
face_encodings = []
face_names = []
frame_count = 0
start_time = time.time()
fps = 0

# Timer variables for continuous detection
continuous_detection_start = None  # Tracks when detection starts
DETECTION_THRESHOLD = 5  # Seconds

def process_frame(frame):
    """Process the video frame to detect faces and match names."""
    global face_locations, face_encodings, face_names, continuous_detection_start
    
    resized_frame = cv2.resize(frame, (0, 0), fx=(1/cv_scaler), fy=(1/cv_scaler))
    rgb_resized_frame = cv2.cvtColor(resized_frame, cv2.COLOR_BGR2RGB)
    face_locations = face_recognition.face_locations(rgb_resized_frame)
    face_encodings = face_recognition.face_encodings(rgb_resized_frame, face_locations, model='large')
    
    face_names = []
    for face_encoding in face_encodings:
        matches = face_recognition.compare_faces(known_face_encodings, face_encoding)
        name = "Unknown"
        face_distances = face_recognition.face_distance(known_face_encodings, face_encoding)
        best_match_index = np.argmin(face_distances)
        if matches[best_match_index]:
            name = known_face_names[best_match_index]
        face_names.append(name)

    # Check if Soham or Achyut are detected
    if "Soham" in face_names or "Achyut" in face_names:
        if continuous_detection_start is None:
            # Start the timer if detection just started
            continuous_detection_start = time.time()
        elif time.time() - continuous_detection_start >= DETECTION_THRESHOLD:
            # If 5 seconds have passed, activate the servo motor
            print("[INFO] Authorized face detected continuously for 5 seconds!")
            rotate_servo(90)  # Rotate servo to 90 degrees
            time.sleep(1)  # Pause for 1 second
            rotate_servo(0)  # Return servo to 0 degrees
            # Reset the timer to avoid repeated activation
            continuous_detection_start = None
    else:
        # Reset the timer if no authorized face is detected
        continuous_detection_start = None
    
    return frame

def draw_results(frame):
    """Draw bounding boxes and labels around detected faces."""
    for (top, right, bottom, left), name in zip(face_locations, face_names):
        top *= cv_scaler
        right *= cv_scaler
        bottom *= cv_scaler
        left *= cv_scaler
        cv2.rectangle(frame, (left, top), (right, bottom), (244, 42, 3), 3)
        cv2.rectangle(frame, (left - 3, top - 35), (right + 3, top), (244, 42, 3), cv2.FILLED)
        font = cv2.FONT_HERSHEY_DUPLEX
        cv2.putText(frame, name, (left + 6, top - 6), font, 1.0, (255, 255, 255), 1)
    return frame

def calculate_fps():
    """Calculate the frames per second."""
    global frame_count, start_time, fps
    frame_count += 1
    elapsed_time = time.time() - start_time
    if elapsed_time > 1:
        fps = frame_count / elapsed_time
        frame_count = 0
        start_time = time.time()
    return fps

try:
    while True:
        frame = picam2.capture_array()
        processed_frame = process_frame(frame)
        display_frame = draw_results(processed_frame)
        current_fps = calculate_fps()
        cv2.putText(display_frame, f"FPS: {current_fps:.1f}", (display_frame.shape[1] - 150, 30), 
                    cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 255, 0), 2)
        cv2.imshow('Video', display_frame)
        if cv2.waitKey(1) == ord("q"):
            break
finally:
    # Cleanup resources
    cv2.destroyAllWindows()
    picam2.stop()
    servo_pwm.stop()
    GPIO.cleanup()
