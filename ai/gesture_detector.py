
# Moodify Team Assignment
# ========================================
# Owner: Member 2
# Branch: member-2-camera-ai
# Task: Advanced Hand Gesture Recognition
# Responsibility: Gesture-based music and volume control.
# ========================================

import cv2
import time
import math
import mediapipe as mp


class GestureDetector:

    def __init__(
        self,
        hold_time=0.5,
        cooldown=1.5,
        release_time=0.3
    ):

        self.mp_hands = mp.solutions.hands
        self.mp_drawing = mp.solutions.drawing_utils

        self.hands = self.mp_hands.Hands(
            static_image_mode=False,
            max_num_hands=1,
            model_complexity=0,
            min_detection_confidence=0.7,
            min_tracking_confidence=0.7
        )

        self.enabled = True

        # Gesture timing settings
        self.hold_time = max(0.1, hold_time)
        self.cooldown = max(0.0, cooldown)
        self.release_time = max(0.1, release_time)

        # Finger classification settings
        self.open_angle = 160
        self.closed_angle = 130
        self.direction_angle = 35

        # Gesture state
        self.candidate = None
        self.candidate_since = 0.0
        self.last_action_time = float("-inf")
        self.latched_gesture = None
        self.release_since = None

    @staticmethod
    def joint_angle(a, b, c):

        ab = [a[i] - b[i] for i in range(3)]
        cb = [c[i] - b[i] for i in range(3)]

        dot = sum(x * y for x, y in zip(ab, cb))

        norm_ab = math.sqrt(sum(x * x for x in ab))
        norm_cb = math.sqrt(sum(x * x for x in cb))

        denominator = norm_ab * norm_cb

        if denominator == 0:
            return 0.0

        cosine = dot / denominator
        cosine = max(-1.0, min(1.0, cosine))

        return math.degrees(math.acos(cosine))

    @staticmethod
    def get_points(landmarks, width, height):

        return [
            (
                lm.x * width,
                lm.y * height,
                lm.z * width
            )
            for lm in landmarks
        ]

    def fingers_up(self, points):

        fingers = []

        joints = [
            (5, 6, 7, 8),
            (9, 10, 11, 12),
            (13, 14, 15, 16),
            (17, 18, 19, 20)
        ]

        for base, pip, dip, tip in joints:

            pip_angle = self.joint_angle(
                points[base],
                points[pip],
                points[dip]
            )

            dip_angle = self.joint_angle(
                points[pip],
                points[dip],
                points[tip]
            )

            if (
                pip_angle >= self.open_angle
                and dip_angle >= 150
            ):

                fingers.append(1)

            elif pip_angle <= self.closed_angle:

                fingers.append(0)

            else:

                fingers.append(-1)

        return fingers

    def thumb_state(self, points):

        angle = self.joint_angle(
            points[2],
            points[3],
            points[4]
        )

        palm_size = math.dist(
            points[0],
            points[9]
        )

        thumb_distance = math.dist(
            points[4],
            points[5]
        )

        if palm_size == 0:
            return -1

        if (
            angle >= 150
            and thumb_distance >= palm_size * 0.65
        ):
            return 1

        if (
            angle <= 125
            or thumb_distance <= palm_size * 0.4
        ):
            return 0

        return -1

    def index_direction(self, points):

        dx = points[8][0] - points[5][0]
        dy = points[8][1] - points[5][1]

        length = math.hypot(dx, dy)

        palm_size = math.dist(
            points[0][:2],
            points[9][:2]
        )

        if palm_size == 0:
            return None

        if length < palm_size * 0.5:
            return None

        angle = math.degrees(
            math.atan2(abs(dy), abs(dx))
        )

        if angle > self.direction_angle:
            return None

        if dx > 0:
            return "right"

        if dx < 0:
            return "left"

        return None

    @staticmethod
    def thumb_direction(points):

        dx = points[4][0] - points[2][0]
        dy = points[4][1] - points[2][1]

        palm_size = math.dist(
            points[0][:2],
            points[9][:2]
        )

        length = math.hypot(dx, dy)

        if palm_size == 0:
            return None

        if length < palm_size * 0.4:
            return None

        # Thumb must point mostly vertically
        if abs(dy) <= abs(dx) * 1.4:
            return None

        if dy < 0:
            return "up"

        if dy > 0:
            return "down"

        return None

    @staticmethod
    def classify_gesture(
        fingers,
        thumb,
        index_direction,
        thumb_direction
    ):

        fingers = tuple(fingers)

        # Open palm
        if fingers == (1, 1, 1, 1):
            return "pause"

        # Four closed fingers
        if fingers == (0, 0, 0, 0):

            if thumb == 1:

                if thumb_direction == "up":
                    return "volume_up"

                if thumb_direction == "down":
                    return "volume_down"

                return None

            if thumb == 0:
                return "play"

        # Two extended fingers
        if fingers == (1, 1, 0, 0):
            return "stop"

        # Directional index finger
        if fingers == (1, 0, 0, 0):

            if index_direction == "right":
                return "next"

            if index_direction == "left":
                return "previous"

        return None

    def update_release(self, gesture, now):

        if self.latched_gesture is None:

            self.release_since = None
            return

        if gesture == self.latched_gesture:

            self.release_since = None
            return

        if self.release_since is None:

            self.release_since = now

        elif (
            now - self.release_since
            >= self.release_time
        ):

            self.latched_gesture = None
            self.release_since = None

    def detect_gesture(self, frame):

        if not self.enabled:
            return self.empty_result()

        if frame is None or frame.size == 0:

            self.candidate = None
            self.update_release(
                None,
                time.monotonic()
            )

            return self.empty_result()

        height, width = frame.shape[:2]

        rgb_frame = cv2.cvtColor(
            frame,
            cv2.COLOR_BGR2RGB
        )

        rgb_frame.flags.writeable = False

        results = self.hands.process(rgb_frame)

        now = time.monotonic()

        if not results.multi_hand_landmarks:

            self.candidate = None
            self.update_release(None, now)

            return self.empty_result()

        hand = results.multi_hand_landmarks[0]

        points = self.get_points(
            hand.landmark,
            width,
            height
        )

        fingers = self.fingers_up(points)

        thumb = self.thumb_state(points)

        index_direction = self.index_direction(
            points
        )

        thumb_direction = self.thumb_direction(
            points
        )

        gesture = self.classify_gesture(
            fingers,
            thumb,
            index_direction,
            thumb_direction
        )

        action = None

        if gesture != self.candidate:

            self.candidate = gesture
            self.candidate_since = now

        self.update_release(gesture, now)

        # Calculate hold progress
        progress = 0.0

        if gesture is not None:

            progress = min(
                100.0,
                (now - self.candidate_since)
                / self.hold_time * 100.0
            )

        stable = (
            gesture is not None
            and progress >= 100.0
        )

        cooldown_remaining = max(
            0.0,
            self.cooldown
            - (now - self.last_action_time)
        )

        if (
            stable
            and cooldown_remaining == 0.0
            and self.latched_gesture is None
        ):

            action = gesture

            self.last_action_time = now
            self.latched_gesture = gesture
            self.release_since = None

            cooldown_remaining = self.cooldown

        return {
            "hand_detected": True,
            "gesture": gesture,
            "action": action,
            "stable": stable,
            "progress": progress,
            "cooldown_remaining": cooldown_remaining,
            "fingers": fingers,
            "thumb": thumb,
            "direction": index_direction,
            "thumb_direction": thumb_direction,
            "landmarks": hand,
            "enabled": self.enabled
        }

    def draw_landmarks(self, frame, result):

        if result["hand_detected"]:

            self.mp_drawing.draw_landmarks(
                frame,
                result["landmarks"],
                self.mp_hands.HAND_CONNECTIONS
            )

        return frame

    def set_enabled(self, enabled):

        self.enabled = bool(enabled)

        self.candidate = None
        self.candidate_since = 0.0
        self.latched_gesture = None
        self.release_since = None

    def set_hold_time(self, seconds):

        self.hold_time = max(
            0.1,
            float(seconds)
        )

        self.candidate = None
        self.candidate_since = 0.0

    def empty_result(self):

        return {
            "hand_detected": False,
            "gesture": None,
            "action": None,
            "stable": False,
            "progress": 0.0,
            "cooldown_remaining": max(
                0.0,
                self.cooldown - (
                    time.monotonic()
                    - self.last_action_time
                )
            ),
            "fingers": [],
            "thumb": -1,
            "direction": None,
            "thumb_direction": None,
            "landmarks": None,
            "enabled": self.enabled
        }

    def close(self):

        self.hands.close()
