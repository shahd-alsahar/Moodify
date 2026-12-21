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
    """
    Threading rule: the capture thread is the ONLY code that reads or
    releases the cv2.VideoCapture. Other threads just set stop_event and
    wait. Releasing a capture while another thread is inside read()
    segfaults on macOS (AVFoundation).
    """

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

        self.latest_frame = None

        self.lock = threading.Lock()
        self.stop_event = threading.Event()
        self.capture_thread = None

    def start(self, source=None, ip_url=None):

        if self.is_running():
            return True

        # A previous capture thread may still be shutting down.
        old = self.capture_thread
        if old is not None and old.is_alive():
            old.join(timeout=3)
            if old.is_alive():
                print("[ERROR] Previous camera is still shutting down.")
                return False
        self.capture_thread = None

        if source is not None:
            self.source = source

        if ip_url is not None:
            self.ip_url = ip_url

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

        # Open camera (this local object is handed to the capture thread,
        # which becomes its only owner).
        cap = cv2.VideoCapture(camera_source)

        if not cap.isOpened():
            cap.release()
            print("[ERROR] Could not open camera source.")
            return False

        cap.set(cv2.CAP_PROP_FRAME_WIDTH, self.width)
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, self.height)

        with self.lock:
            self.latest_frame = None

        self.stop_event.clear()

        self.capture_thread = threading.Thread(
            target=self._capture_frames,
            args=(cap,),
            daemon=True
        )
        self.capture_thread.start()

        print(f"[OK] Camera started: {self.source}")
        return True

    def _capture_frames(self, cap):

        try:
            while not self.stop_event.is_set():

                ret, frame = cap.read()

                if not ret or frame is None:
                    time.sleep(0.05)
                    continue

                # Mirror the frame
                frame = cv2.flip(frame, 1)

                with self.lock:
                    self.latest_frame = frame

        finally:
            # The only place the camera is ever released.
            cap.release()

            with self.lock:
                self.latest_frame = None

    def get_frame(self):

        if not self.is_running():
            return None

        with self.lock:
            if self.latest_frame is None:
                return None

            return self.latest_frame.copy()

    def is_running(self):

        return (
            self.capture_thread is not None
            and self.capture_thread.is_alive()
            and not self.stop_event.is_set()
        )

    def stop(self):

        self.stop_event.set()

        thread = self.capture_thread

        if thread is not None and thread is not threading.current_thread():
            # Wait for the capture thread to release the camera itself.
            thread.join(timeout=5)

            if thread.is_alive():
                # Likely a blocked IP stream read. Keep the reference so
                # start() waits for it; it will release the camera when
                # read() returns. Never release the camera from here.
                print("[WARN] Camera thread is still stopping.")
                return

        self.capture_thread = None

        with self.lock:
            self.latest_frame = None

        print("[OK] Camera stopped.")