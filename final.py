import face_recognition
import cv2
import numpy as np
from picamera2 import Picamera2
from time import sleep, time
from mfrc522 import SimpleMFRC522
import RPi.GPIO as GPIO
import pickle

# GPIO setup
GPIO.setmode(GPIO.BOARD)
GPIO.setwarnings(False)

# Servo motor setup
SERVO_PIN = 16
GPIO.setup(SERVO_PIN, GPIO.OUT)
servo_pwm = GPIO.PWM(SERVO_PIN, 50)
servo_pwm.start(0)

# Buzzer setup
BUZZER_PIN = 37
GPIO.setup(BUZZER_PIN, GPIO.OUT)
buzzer_pwm = GPIO.PWM(BUZZER_PIN, 150)
buzzer_pwm.start(0)

# Keypad setup
ROWS = [11, 12, 15, 29]
COLUMNS = [31, 33, 35]
KEYPAD = [[1, 2, 3], [4, 5, 6], [7, 8, 9], ['*', 0, '#']]
PASSCODE = [1, 2, 3, 7]
GPIO.setup(ROWS, GPIO.OUT)
GPIO.setup(COLUMNS, GPIO.IN, pull_up_down=GPIO.PUD_DOWN)

# RFID setup
reader = SimpleMFRC522()

# Load pre-trained face encodings
with open("/home/malhar/Downloads/Face Recognition/encodings.pickle", "rb") as f:
    data = pickle.load(f)
known_face_encodings = data["encodings"]
known_face_names = data["names"]

# Updated threshold for face matching
FACE_MATCH_THRESHOLD = 0.4  # Stricter than default (0.6)

# Facial recognition setup
picam2 = Picamera2()
picam2.configure(picam2.create_preview_configuration(main={"format": 'XRGB8888', "size": (1920, 1080)}))
picam2.start()


def rotate_servo(angle):
    """Rotate the servo to a specified angle."""
    try:
        duty_cycle = 2 + (angle / 18)
        GPIO.output(SERVO_PIN, True)
        servo_pwm.ChangeDutyCycle(duty_cycle)
        sleep(0.5)
    finally:
        GPIO.output(SERVO_PIN, False)
        servo_pwm.ChangeDutyCycle(0)


def activate_buzzer(duration):
    """Activate the buzzer for a specified duration."""
    buzzer_pwm.ChangeDutyCycle(50)
    sleep(duration)
    buzzer_pwm.ChangeDutyCycle(0)


def read_keypad():
    """Read input from the keypad."""
    for row_no, row_pin in enumerate(ROWS):
        GPIO.output(row_pin, GPIO.HIGH)
        for col_no, col_pin in enumerate(COLUMNS):
            if GPIO.input(col_pin) == GPIO.HIGH:
                sleep(0.3)  # Debounce
                GPIO.output(row_pin, GPIO.LOW)
                return KEYPAD[row_no][col_no]
        GPIO.output(row_pin, GPIO.LOW)
    return None


def check_rfid():
    """Check RFID for authorization."""
    try:
        print("Place your card near the reader")
        id, text = reader.read()
        print(f"ID: {id}\nText: {text}")
        # Check if the text matches the expected value
        return text.strip() == "Welcome!"
    except Exception as e:
        print(f"RFID Error: {e}")
        return False


def process_frame(frame):
    """Process a video frame for face recognition."""
    rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
    face_locations = face_recognition.face_locations(rgb_frame)
    face_encodings = face_recognition.face_encodings(rgb_frame, face_locations)
    return face_encodings, face_locations


def facial_recognition_phase():
    """Handle facial recognition phase with stricter threshold."""
    print("Starting face recognition...")
    start_time = time()
    while time() - start_time < 30:
        try:
            frame = picam2.capture_array()
            face_encodings, face_locations = process_frame(frame)

            for (top, right, bottom, left), face_encoding in zip(face_locations, face_encodings):
                # Compute face distances
                distances = face_recognition.face_distance(known_face_encodings, face_encoding)
                best_match_index = np.argmin(distances)

                # Match only if the distance is below the strict threshold
                if distances[best_match_index] < FACE_MATCH_THRESHOLD:
                    name = known_face_names[best_match_index]
                    print(f"Face recognized: {name} (distance: {distances[best_match_index]:.2f})")
                   
                    # Draw bounding box with name
                    cv2.rectangle(frame, (left, top), (right, bottom), (0, 255, 0), 2)
                    cv2.putText(frame, name, (left, top - 10), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1)
                   
                    # Trigger servo only for "Soham"
                    if name == "Soham":
                        rotate_servo(90)
                        sleep(1)
                        rotate_servo(0)
                        cv2.destroyAllWindows()
                        return True
                else:
                    # Draw bounding box with "Unknown"
                    cv2.rectangle(frame, (left, top), (right, bottom), (0, 0, 255), 2)
                    cv2.putText(frame, "Unknown", (left, top - 10), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1)

            # Display the video feed
            cv2.imshow("Facial Recognition", frame)

            # Exit if 'q' is pressed
            if cv2.waitKey(1) & 0xFF == ord('q'):
                print("Exiting face recognition.")
                break

        except Exception as e:
            print(f"Error in facial recognition: {e}")

    print("Face not recognized.")
    cv2.destroyAllWindows()
    return False


def pin_entry_phase():
    """Handle PIN entry phase."""
    print("Enter 4-digit PIN:")
    attempts = 0
    while attempts < 4:
        entered_code = []
        while len(entered_code) < len(PASSCODE):
            key = read_keypad()
            if key is not None:
                entered_code.append(key)
                print(f"Key pressed: {key}")
        if entered_code == PASSCODE:
            print("Correct PIN. Unlocking.")
            rotate_servo(90)
            sleep(1)
            rotate_servo(0)
            return True
        else:
            attempts += 1
            print(f"Incorrect PIN. Attempts left: {4 - attempts}")
    return False


def rfid_phase():
    """Handle RFID phase after PIN failures."""
    print("Too many incorrect PIN attempts. Use RFID to unlock.")
    activate_buzzer(10)
    while not check_rfid():
        print("Waiting for correct RFID...")
    print("RFID detected. Restarting face recognition.")


def unlock_system():
    """Unified function for the unlocking mechanism."""
    if not facial_recognition_phase():
        if not pin_entry_phase():
            rfid_phase()


def cleanup():
    """Clean up all GPIO and peripherals."""
    picam2.stop()
    servo_pwm.stop()
    buzzer_pwm.stop()
    GPIO.cleanup()


def main():
    """Main function to handle the unlocking system."""
    try:
        while True:
            unlock_system()
    finally:
        cleanup()


if __name__ == "__main__":
    main()