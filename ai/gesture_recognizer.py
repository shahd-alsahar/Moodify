
# Moodify Team Assignment
# ========================================
# Owner: Member 2
# Branch: member-2-camera-ai-v2
# Task: Gramophone Camera, Emotion & Gesture AI
# Responsibility: Recognize hand gestures using MediaPipe.
# ========================================

import threading
import time

import cv2
import mediapipe as mp


class GestureRecognizer:

    def __init__(
        self,
        camera_manager,
        cooldown=1.2,
        swipe_threshold=0.18,
        swipe_time_limit=0.8
    ):
        self.camera_manager = camera_manager

        self.cooldown = cooldown
        self.swipe_threshold = swipe_threshold
        self.swipe_time_limit = swipe_time_limit

        self.stop_event = threading.Event()
        self.worker_thread = None

        self.lock = threading.Lock()

        self.latest_landmarks = None
        self.latest_gesture = None

        self.last_gesture_time = 0

        self.last_swipe_position = None
        self.last_swipe_time = 0

    def start(self):

        if (
            self.worker_thread is not None
            and self.worker_thread.is_alive()
        ):
            return

        if not self.camera_manager.is_running():
            print("[ERROR] Camera must be started first.")
            return

        self.stop_event.clear()

        self.worker_thread = threading.Thread(
            target=self._recognition_loop,
            daemon=True
        )

        self.worker_thread.start()

        print("[OK] Gesture Recognizer started.")

    def _recognition_loop(self):

        hands_module = mp.solutions.hands

        with hands_module.Hands(
            static_image_mode=False,
            max_num_hands=1,
            model_complexity=0,
            min_detection_confidence=0.6,
            min_tracking_confidence=0.6
        ) as hands:

            while not self.stop_event.is_set():

                frame = self.camera_manager.get_frame()

                if frame is None:
                    self.stop_event.wait(0.05)
                    continue

                rgb_frame = cv2.cvtColor(
                    frame,
                    cv2.COLOR_BGR2RGB
                )

                results = hands.process(rgb_frame)

                if not results.multi_hand_landmarks:

                    with self.lock:
                        self.latest_landmarks = None

                    self.last_swipe_position = None

                    self.stop_event.wait(0.03)
                    continue

                hand = results.multi_hand_landmarks[0]

                landmarks = [
                    (point.x, point.y, point.z)
                    for point in hand.landmark
                ]

                with self.lock:
                    self.latest_landmarks = landmarks

                gesture = self._detect_swipe(landmarks)

                if gesture is None:
                    gesture = self._classify_static_gesture(
                        landmarks
                    )

                if gesture is not None:
                    self._publish_gesture(gesture)

                self.stop_event.wait(0.03)

    def _classify_static_gesture(self, landmarks):

        # Detect extended fingers.
        index_extended = (
            landmarks[8][1] < landmarks[6][1]
        )

        middle_extended = (
            landmarks[12][1] < landmarks[10][1]
        )

        ring_extended = (
            landmarks[16][1] < landmarks[14][1]
        )

        pinky_extended = (
            landmarks[20][1] < landmarks[18][1]
        )

        fingers = [
            index_extended,
            middle_extended,
            ring_extended,
            pinky_extended
        ]

        # Detect thumb extension.
        thumb_extended = (
            abs(landmarks[4][0] - landmarks[3][0]) > 0.04
        )

        # Open Palm.
        if thumb_extended and all(fingers):
            return "OPEN_PALM"

        # Victory.
        if (
            index_extended
            and middle_extended
            and not ring_extended
            and not pinky_extended
        ):
            return "VICTORY"

        # Closed Fist.
        if not thumb_extended and not any(fingers):
            return "CLOSED_FIST"

        # Thumbs Up / Thumbs Down.
        if thumb_extended and not any(fingers):

            thumb_tip_y = landmarks[4][1]
            thumb_joint_y = landmarks[3][1]

            if thumb_tip_y < thumb_joint_y:
                return "THUMBS_UP"

            if thumb_tip_y > thumb_joint_y:
                return "THUMBS_DOWN"

        return None

    def _detect_swipe(self, landmarks):

        current_time = time.time()

        # Wrist landmark.
        current_x = landmarks[0][0]

        if self.last_swipe_position is None:

            self.last_swipe_position = current_x
            self.last_swipe_time = current_time

            return None

        elapsed = current_time - self.last_swipe_time

        movement = (
            current_x - self.last_swipe_position
        )

        if elapsed > self.swipe_time_limit:

            self.last_swipe_position = current_x
            self.last_swipe_time = current_time

            return None

        # Swipe Right.
        if movement > self.swipe_threshold:

            self.last_swipe_position = None

            return "SWIPE_RIGHT"

        # Swipe Left.
        if movement < -self.swipe_threshold:

            self.last_swipe_position = None

            return "SWIPE_LEFT"

        return None

    def _publish_gesture(self, gesture):

        current_time = time.time()

        if (
            current_time - self.last_gesture_time
            < self.cooldown
        ):
            return

        self.last_gesture_time = current_time

        with self.lock:
            self.latest_gesture = gesture

        print(f"[GESTURE] {gesture}")

    def get_landmarks(self):

        with self.lock:

            if self.latest_landmarks is None:
                return None

            return self.latest_landmarks.copy()

    def get_latest_gesture(self):

        with self.lock:
            return self.latest_gesture

    def stop(self):

        self.stop_event.set()

        if self.worker_thread is not None:

            self.worker_thread.join(timeout=5)

            self.worker_thread = None

        with self.lock:
            self.latest_landmarks = None

        print("[OK] Gesture Recognizer stopped.")
