
# Moodify Team Assignment
# ========================================
# Owner: Member 2
# Branch: member-2-camera-ai
# Task: Camera Management
# Responsibility: Manage webcam and IP camera capture.
# ========================================

import cv2


class CameraManager:

    def __init__(
        self,
        camera_index=0,
        width=640,
        height=480,
        fps=30,
        mirror=True
    ):
        self.camera_index = camera_index
        self.width = width
        self.height = height
        self.fps = fps
        self.mirror = mirror

        self.cap = None
        self.last_error = None

    def start(self):
        """Start laptop webcam or mobile IP camera."""

        if self.is_running():
            return True

        self.last_error = None

        try:
            self.cap = cv2.VideoCapture(self.camera_index)

            if not self.cap.isOpened():
                self.last_error = "Cannot open camera."
                self.stop()
                return False

            # Configure local webcams
            if isinstance(self.camera_index, int):
                self.cap.set(
                    cv2.CAP_PROP_FRAME_WIDTH, self.width
                )
                self.cap.set(
                    cv2.CAP_PROP_FRAME_HEIGHT, self.height
                )
                self.cap.set(
                    cv2.CAP_PROP_FPS, self.fps
                )

            return True

        except Exception as error:
            self.last_error = str(error)
            self.stop()
            return False

    def get_frame(self):
        """Capture and process a single video frame."""

        if not self.is_running():
            self.last_error = "Camera is not running."
            return None

        try:
            ret, frame = self.cap.read()

            if not ret or frame is None:
                self.last_error = "Cannot read camera frame."
                return None

            # Resize while preserving aspect ratio
            h, w = frame.shape[:2]

            scale = min(
                self.width / w,
                self.height / h
            )

            new_width = max(1, int(w * scale))
            new_height = max(1, int(h * scale))

            if (w, h) != (new_width, new_height):
                frame = cv2.resize(
                    frame,
                    (new_width, new_height)
                )

            # Mirror front-facing camera
            if self.mirror:
                frame = cv2.flip(frame, 1)

            self.last_error = None

            return frame

        except Exception as error:
            self.last_error = str(error)
            return None

    def is_running(self):
        """Check whether the capture device is open."""

        return (
            self.cap is not None
            and self.cap.isOpened()
        )

    def stop(self):
        """Release camera resources."""

        if self.cap is not None:
            self.cap.release()
            self.cap = None

    def get_error(self):
        """Return the latest camera error."""

        return self.last_error
