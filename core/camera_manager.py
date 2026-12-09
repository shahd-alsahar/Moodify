# Moodify Team Assignment
# ========================================
# Owner: Member 2
# Branch: member-2-camera-ai
# Task: Emotion Detection, Gesture Recognition & Camera Management
# Responsibility: Manage webcam capture and shared video frames.
# ========================================


import cv2


class CameraManager:

    def __init__(self, camera_index=0, width=640, height=480):
        self.camera_index = camera_index
        self.width = width
        self.height = height
        self.cap = None

    def start(self):
        if self.is_running():
            return True

        self.cap = cv2.VideoCapture(self.camera_index)

        if not self.cap.isOpened():
            self.cap.release()
            self.cap = None
            print("[ERROR] Could not open camera.")
            return False

        self.cap.set(cv2.CAP_PROP_FRAME_WIDTH, self.width)
        self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, self.height)
        self.cap.set(cv2.CAP_PROP_FPS, 30)

        print("[OK] Camera started successfully.")
        return True

    def get_frame(self):
        if not self.is_running():
            return None

        ret, frame = self.cap.read()

        if not ret:
            return None

        return cv2.flip(frame, 1)

    def is_running(self):
        return self.cap is not None and self.cap.isOpened()

    def stop(self):
        if self.cap is not None:
            self.cap.release()
            self.cap = None

        print("[OK] Camera stopped.")
