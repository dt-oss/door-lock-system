import RPi.GPIO as GPIO
from mfrc522 import SimpleMFRC522

reader = SimpleMFRC522()

try:
    data_to_write = "Welcome!"
    print("Place your card near the reader to write data")
    reader.write(data_to_write)
    print("RFID Sensed!")
finally:
    GPIO.cleanup()