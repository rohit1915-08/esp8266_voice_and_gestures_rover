#<----------- Voice Recognition ----------------->
import json
import pyaudio
from vosk import Model, KaldiRecognizer
import paho.mqtt.client as mqtt
import time
import os

# ---- MQTT SETTINGS ----
# CRITICAL: Make sure this matches the IP in your Arduino code exactly!
BROKER = "10.228.8.84"      
PORT = 1883
TOPIC = "robot/control" 

# ---- CONNECT ----
client = mqtt.Client("Voice_Controller")
client.connect(BROKER, PORT, 60)
client.loop_start()

# ===== SETTINGS =====
# Check this path exists!
MODEL_PATH = r"C:\Users\rohit\Downloads\vosk-model-small-en-us-0.15\model"
CONFIDENCE_THRESHOLD = 0.75   # 75%

# --- THE FIX: MAPPING WORDS TO WORDS ---
# The Arduino expects these exact text strings to trigger movements.
COMMAND_MAP = {
    "forward":  "forward",   
    "backward": "backward",
    "left":     "left",      
    "right":    "right",     
    "stop":     "stop",
    "change":   "mode_switch", # Optional
    "increase": "speed_up",    # Optional
    "decrease": "speed_down",  # Optional
    "spin left":"spin_left",   # Optional
    "spin right":"spin_right"  # Optional
}

# ====================

if not os.path.exists(MODEL_PATH):
    print(f"CRITICAL ERROR: Model not found at {MODEL_PATH}")
    exit()

model = Model(MODEL_PATH)
recognizer = KaldiRecognizer(model, 16000)
recognizer.SetWords(True)

mic = pyaudio.PyAudio()
stream = mic.open(format=pyaudio.paInt16,
                  channels=1,
                  rate=16000,
                  input=True,
                  frames_per_buffer=8192)

stream.start_stream()
print(f"✅ Connected to {BROKER}")
print("🎤 Listening... Say 'Forward', 'Stop', etc.")

while True:
    data = stream.read(4096, exception_on_overflow=False)

    if recognizer.AcceptWaveform(data):
        result = json.loads(recognizer.Result())

        if "text" in result:
             # Get the full sentence
            text = result["text"]
            
            # Check if any of our commands are in the sentence
            found_command = False
            for command in COMMAND_MAP:
                if command in text:
                    payload = COMMAND_MAP[command]
                    print(f"✅ HEARD: '{command}' -> SENDING: '{payload}'")
                    client.publish(TOPIC, payload)
                    found_command = True
                    time.sleep(0.5) # Don't spam commands
                    break # Only send one command at a time
            
            if not found_command and text != "":
                print(f"Ignored: {text}")