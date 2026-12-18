# Moodify Team Assignment
# ========================================
# Owner: Member 2
# Branch: member-2-camera-ai
# Task: Gramophone Camera, Emotion & Gesture AI
# Responsibility: Manage webcam capture and shared video frames.
# ========================================

import cv2
import threading
import time


class CameraManager:

    def __init__(
        self,
        camera_index=0,
        width=640,
        height=480,
        source="webcam",
        ip_url=None
    ):
        self.camera_index = camera_index
        self.width = width
        self.height = height

        self.source = source
        self.ip_url = ip_url

        self.cap = None
        self.latest_frame = None

        self.lock = threading.Lock()
        self.stop_event = threading.Event()
        self.capture_thread = None

    def start(self, source=None, ip_url=None):

        if self.is_running():
            return True

        if source is not None:
            self.source = source

        if ip_url is not None:
            self.ip_url = ip_url

        self.stop_event.clear()
        self.latest_frame = None

        # Select camera source
        if self.source == "webcam":
            camera_source = self.camera_index

        elif self.source == "ip":
            if not self.ip_url:
                print("[ERROR] IP Webcam URL is missing.")
                return False

            camera_source = self.ip_url

        else:
            print("[ERROR] Unsupported camera source.")
            return False

        # Open camera
        self.cap = cv2.VideoCapture(camera_source)

        if not self.cap.isOpened():
            self.cap.release()
            self.cap = None
            print("[ERROR] Could not open camera source.")
            return False

        self.cap.set(cv2.CAP_PROP_FRAME_WIDTH, self.width)
        self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, self.height)

        # Start background capture thread
        self.capture_thread = threading.Thread(
            target=self._capture_frames,
            daemon=True
        )

        self.capture_thread.start()

        print(f"[OK] Camera started: {self.source}")
        return True

    def _capture_frames(self):

        while not self.stop_event.is_set():

            if self.cap is None:
                break

            ret, frame = self.cap.read()

            if not ret:
                time.sleep(0.05)
                continue

            # Mirror the frame
            frame = cv2.flip(frame, 1)

            with self.lock:
                self.latest_frame = frame

    def get_frame(self):

        if not self.is_running():
            return None

        with self.lock:
            if self.latest_frame is None:
                return None

            return self.latest_frame.copy()

    def is_running(self):

        return (
            self.cap is not None
            and self.cap.isOpened()
            and self.capture_thread is not None
            and self.capture_thread.is_alive()
            and not self.stop_event.is_set()
        )

    def stop(self):

        self.stop_event.set()

        if self.cap is not None:
            self.cap.release()
            self.cap = None

        if self.capture_thread is not None:
            self.capture_thread.join(timeout=2)
            self.capture_thread = None

        with self.lock:
            self.latest_frame = None

        print("[OK] Camera stopped.")
