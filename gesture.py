import cv2
import mediapipe as mp
import math
import time
import paho.mqtt.client as mqtt

# --- MQTT SETUP ---
# CRITICAL: Check your IP again!
MQTT_BROKER = "10.228.8.84" 
MQTT_PORT = 1883
MQTT_TOPIC = "robot/control" 

mqtt_client = mqtt.Client("Gesture_Controller")
mqtt_client.connect(MQTT_BROKER, MQTT_PORT, 60)
mqtt_client.loop_start()

# --- MEDIAPIPE SETUP ---
mp_hands = mp.solutions.hands
hands = mp_hands.Hands(
    static_image_mode=False,
    max_num_hands=1,
    min_detection_confidence=0.8,
    min_tracking_confidence=0.8
)
mp_draw = mp.solutions.drawing_utils

cap = cv2.VideoCapture(0)

# --- STATE VARIABLES ---
ready_for_new_gesture = True
candidate_gesture = None
gesture_start_time = None
CONFIRM_TIME = 0.3 # Seconds to hold gesture before sending

# --- HELPER ---
def get_distance(hand_landmarks, p1, p2):
    x1, y1 = hand_landmarks.landmark[p1].x, hand_landmarks.landmark[p1].y
    x2, y2 = hand_landmarks.landmark[p2].x, hand_landmarks.landmark[p2].y
    return math.hypot(x2 - x1, y2 - y1)

print("✅ Gesture System Started. Press 'q' to quit.")

while cap.isOpened():
    success, img = cap.read()
    if not success:
        break

    img = cv2.flip(img, 1)
    img_rgb = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
    results = hands.process(img_rgb)

    # Default gesture is NONE (do nothing)
    gesture_command = "NONE" 
    gesture_name = "NONE"

    if results.multi_hand_landmarks:
        hand = results.multi_hand_landmarks[0]
        mp_draw.draw_landmarks(img, hand, mp_hands.HAND_CONNECTIONS)

        # --- FINGER STATES ---
        # Note: (y < y) means finger is UP (coordinates start at top-left)
        index_up  = hand.landmark[8].y  < hand.landmark[6].y
        middle_up = hand.landmark[12].y < hand.landmark[10].y
        ring_up   = hand.landmark[16].y < hand.landmark[14].y
        pinky_up  = hand.landmark[20].y < hand.landmark[18].y

        fingers = [index_up, middle_up, ring_up, pinky_up]
        finger_count = fingers.count(True)

        # --- POSITION LOGIC ---
        thumb_tip_x = hand.landmark[4].x
        palm_x = hand.landmark[0].x
        
        # Simple Thumb Logic
        thumb_open = abs(thumb_tip_x - palm_x) > 0.12
        d_thumb_index = get_distance(hand, 4, 8)

        # --- GESTURE MAPPING (THE FIX) ---
        
        # 1. STOP (Open Hand - 5 Fingers)
        if finger_count == 4 and thumb_open:
            gesture_command = "stop"      # <--- SEND WORD "stop"
            gesture_name = "STOP"

        # 2. FORWARD (Index Only)
        elif index_up and finger_count == 1:
            gesture_command = "forward"   # <--- SEND WORD "forward"
            gesture_name = "FORWARD"

        # 3. BACKWARD (Index + Middle)
        elif index_up and middle_up and finger_count == 2:
            gesture_command = "backward"  # <--- SEND WORD "backward"
            gesture_name = "BACKWARD"

        # 4. LEFT (3 Fingers)
        elif finger_count == 3:
            gesture_command = "left"      # <--- SEND WORD "left"
            gesture_name = "LEFT"

        # 5. RIGHT (4 Fingers, Thumb Closed)
        elif finger_count == 4 and not thumb_open:
            gesture_command = "right"     # <--- SEND WORD "right"
            gesture_name = "RIGHT"

        # 6. RESET (Fist)
        elif finger_count == 0:
            gesture_command = "RESET"
            gesture_name = "RESET"

        # --- SEND LOGIC ---
        current_time = time.time()

        # If we make a Fist (Reset), unlock the system
        if gesture_command == "RESET":
            ready_for_new_gesture = True
            candidate_gesture = None
            gesture_start_time = None
        
        # If we are ready to send a new command
        elif ready_for_new_gesture and gesture_command != "NONE":
            # If this is a new gesture, start timer
            if gesture_command != candidate_gesture:
                candidate_gesture = gesture_command
                gesture_start_time = current_time
            # If we held it long enough
            elif (current_time - gesture_start_time) >= CONFIRM_TIME:
                print(f"🚀 SENDING: {gesture_command}")
                mqtt_client.publish(MQTT_TOPIC, gesture_command)
                ready_for_new_gesture = False # Lock until Fist/Reset
                candidate_gesture = None

        # --- DISPLAY ---
        cv2.rectangle(img, (20, 20), (400, 100), (0, 0, 0), -1)
        cv2.putText(img, f"CMD: {gesture_name}", (30, 70),
                    cv2.FONT_HERSHEY_SIMPLEX, 1.5, (0, 255, 0), 3)

        if not ready_for_new_gesture:
            cv2.putText(img, "LOCKED - SHOW FIST TO RESET", (30, 130),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 0, 255), 2)

    cv2.imshow("Robot Gesture Control", img)
    if cv2.waitKey(1) & 0xFF == ord('q'):
        break

cap.release()
mqtt_client.loop_stop()
cv2.destroyAllWindows()