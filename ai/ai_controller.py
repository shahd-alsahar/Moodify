
# Moodify Team Assignment
# ========================================
# Owner: Member 2
# Branch: member-2-camera-ai
# Task: Smart AI Controller
# Responsibility:
# Camera, Mood Locking and Gesture Control
# ========================================

import os
import time

os.environ.setdefault("TF_NUM_INTRAOP_THREADS", "2")
os.environ.setdefault("TF_NUM_INTEROP_THREADS", "1")
os.environ.setdefault("OMP_NUM_THREADS", "2")

from concurrent.futures import ThreadPoolExecutor

from core.camera_manager import CameraManager
from ai.emotion_detector import EmotionDetector
from ai.gesture_detector import GestureDetector


class AIController:
    """Own the camera and AI detectors in one caller/worker thread.

    Call start, process_frame, playback notifications and stop on the
    same owner thread. Emotion inference alone uses a separate executor.
    The GUI should communicate with the owner through queued signals.
    """

    VALID_EMOTIONS = {
        "happy",
        "sad",
        "neutral",
        "angry",
        "fear",
        "surprise",
        "disgust"
    }

    def __init__(
        self,
        camera_source=0,
        emotion_interval=0.7,
        detection_timeout=15.0
    ):

        self.camera = CameraManager(
            camera_index=camera_source,
            width=640,
            height=480,
            fps=15
        )

        self.emotion_detector = None
        self.gesture_detector = None

        self.executor = None
        self.emotion_future = None

        self.running = False
        self.last_error = None
        self.camera_available = False
        self.gesture_error = None

        # Emotion detection settings
        self.emotion_interval = max(
            0.1, float(emotion_interval)
        )

        self.detection_timeout = max(
            1.0, float(detection_timeout)
        )

        self.required_confirmations = 2

        # Mood detection state
        self.mood_state = "idle"

        self.locked_mood = None
        self.mood_confidence = None

        self.candidate_mood = None
        self.confirmation_count = 0

        self.detection_started = 0.0
        self.last_emotion_time = 0.0

        self.emotion_result = None
        self.gesture_result = None

        # User gesture preference
        self.gesture_enabled = True

        # Actual gesture processing state
        self.gesture_active = False

        # Music playback state
        self.playback_ready = False
        self.playback_status = "idle"
        self.playback_error = None

        # One-time recommendation event
        self.pending_mood_event = None

        # Session management
        self.session_id = 0
        self.future_session_id = None

    # ========================================
    # Controller Initialization
    # ========================================

    def start(self):

        if self.running:
            return True

        self.last_error = None
        self.gesture_error = None

        try:

            print("Loading emotion detector...")

            self.emotion_detector = EmotionDetector()

            print("Loading gesture detector...")

            self.gesture_detector = GestureDetector()

            self.executor = ThreadPoolExecutor(
                max_workers=1
            )

            if not self.camera.start():

                self.last_error = self.camera.get_error()

                self.stop()

                return False

            self.camera_available = True
            self.running = True

            self.update_gesture_state()

            print("AI Controller ready!")

            return True

        except Exception as error:

            self.last_error = str(error)

            self.stop()

            return False

    # ========================================
    # Gesture State Management
    # ========================================

    def update_gesture_state(self):

        analysis_running = (
            self.emotion_future is not None
            and not self.emotion_future.done()
        )

        should_be_active = (
            self.running
            and self.camera_available
            and self.gesture_enabled
            and self.mood_state == "locked"
            and self.playback_ready
            and not analysis_running
        )

        if (
            self.gesture_detector is not None
            and self.gesture_detector.enabled
            != should_be_active
        ):

            self.gesture_detector.set_enabled(
                should_be_active
            )

            self.gesture_result = None

        self.gesture_active = should_be_active

    def set_gesture_enabled(self, enabled):

        self.gesture_enabled = bool(enabled)

        if self.gesture_enabled:
            self.gesture_error = None

        self.update_gesture_state()

    # ========================================
    # Start Mood Detection
    # ========================================

    def start_mood_detection(self):

        if not self.running or not self.camera_available:
            return False

        if (
            self.emotion_future is not None
            and not self.emotion_future.done()
        ):

            return False

        self.emotion_future = None

        self.session_id += 1

        # Reset emotion history
        self.emotion_detector.history.clear()
        self.last_error = None

        self.mood_state = "analyzing"

        self.locked_mood = None
        self.mood_confidence = None

        self.candidate_mood = None
        self.confirmation_count = 0

        self.emotion_result = None
        self.pending_mood_event = None

        # Disable gesture control
        self.playback_ready = False
        self.playback_status = "idle"
        self.playback_error = None

        self.detection_started = time.monotonic()
        self.last_emotion_time = 0.0

        self.update_gesture_state()

        return True

    # ========================================
    # Cancel Mood Detection
    # ========================================

    def cancel_mood_detection(self):

        if self.mood_state != "analyzing":
            return False

        self.session_id += 1

        self.mood_state = "idle"

        self.locked_mood = None
        self.mood_confidence = None

        self.emotion_result = None
        self.pending_mood_event = None

        self.candidate_mood = None
        self.confirmation_count = 0

        self.playback_ready = False
        self.playback_status = "idle"
        self.playback_error = None

        if self.emotion_future is not None:

            self.emotion_future.cancel()

        self.update_gesture_state()

        return True

    # ========================================
    # Mood Locking
    # ========================================

    def lock_mood(
        self,
        emotion,
        confidence,
        source="ai"
    ):

        self.locked_mood = emotion

        self.mood_confidence = confidence

        self.mood_state = "locked"

        # Wait until music starts successfully
        self.playback_ready = False

        self.playback_status = "waiting"
        self.playback_error = None

        # Send recommendation event once
        self.pending_mood_event = {
            "emotion": emotion,
            "confidence": confidence,
            "source": source,
            "session_id": self.session_id
        }

        self.update_gesture_state()

    # ========================================
    # Manual Mood Selection
    # ========================================

    def set_manual_mood(self, emotion):

        if not self.running:
            return False

        if not isinstance(emotion, str):
            return False

        emotion = emotion.strip().lower()

        if emotion not in self.VALID_EMOTIONS:
            return False

        # Invalidate old AI results
        self.session_id += 1

        self.emotion_result = None

        if self.emotion_future is not None:

            self.emotion_future.cancel()

        self.lock_mood(
            emotion,
            None,
            source="manual"
        )

        return True

    # ========================================
    # Music Player Integration
    # ========================================

    def notify_playback_started(self, session_id):

        """
        Called when the recommended playlist
        successfully starts playing.
        """

        if not self.running:
            return False

        if session_id != self.session_id:
            return False

        if self.mood_state != "locked":
            return False

        self.playback_ready = True

        self.playback_status = "ready"
        self.playback_error = None

        self.update_gesture_state()

        return True

    def notify_playback_failed(
        self,
        session_id,
        error="Unable to start playback."
    ):

        if not self.running:
            return False

        if session_id != self.session_id:
            return False

        if self.mood_state != "locked":
            return False

        self.playback_ready = False

        self.playback_status = "error"
        self.playback_error = str(error)

        self.update_gesture_state()

        return True

    # ========================================
    # Validate Emotion Results
    # ========================================

    def update_mood_result(self, result):

        if self.mood_state != "analyzing":
            return

        self.emotion_result = result
        self.last_error = result["error"]

        if (
            result["error"]
            or not result["face_detected"]
            or result["emotion"]
            not in self.VALID_EMOTIONS
        ):

            self.candidate_mood = None
            self.confirmation_count = 0

            return

        emotion = result["emotion"]
        confidence = result["confidence"]

        if emotion == self.candidate_mood:

            self.confirmation_count += 1

        else:

            self.candidate_mood = emotion
            self.confirmation_count = 1

        if (
            self.confirmation_count
            >= self.required_confirmations
        ):

            self.lock_mood(
                emotion,
                confidence
            )

    # ========================================
    # Main AI Processing Pipeline
    # ========================================

    def process_frame(self):

        if not self.running:
            return None

        frame = self.camera.get_frame()

        if frame is None:

            self.camera_available = False

            self.last_error = (
                self.camera.get_error()
                or "Cannot read camera frame."
            )

            if self.mood_state == "analyzing":

                self.session_id += 1

                self.mood_state = "uncertain"

                self.emotion_result = None

                self.candidate_mood = None
                self.confirmation_count = 0

                if self.emotion_future is not None:

                    self.emotion_future.cancel()

            self.update_gesture_state()

            return None

        self.camera_available = True

        now = time.monotonic()

        # Mood detection timeout
        if self.mood_state == "analyzing":

            elapsed = now - self.detection_started

            if elapsed >= self.detection_timeout:

                self.mood_state = "uncertain"

                self.playback_ready = False

                if self.emotion_future is not None:

                    self.emotion_future.cancel()

        # Collect completed emotion analysis
        if (
            self.emotion_future is not None
            and self.emotion_future.done()
        ):

            try:

                if not self.emotion_future.cancelled():

                    result = self.emotion_future.result()

                    if (
                        self.mood_state == "analyzing"
                        and self.future_session_id
                        == self.session_id
                    ):

                        self.update_mood_result(result)

            except Exception as error:

                self.last_error = str(error)

                self.candidate_mood = None
                self.confirmation_count = 0

            finally:

                self.emotion_future = None

                self.last_emotion_time = now

        # Run emotion analysis only when requested
        if (
            self.mood_state == "analyzing"
            and self.emotion_future is None
            and now - self.last_emotion_time
            >= self.emotion_interval
        ):

            self.future_session_id = self.session_id

            self.emotion_future = self.executor.submit(
                self.emotion_detector.detect_emotion,
                frame.copy()
            )

        # ====================================
        # Gesture Recognition
        # ====================================

        self.update_gesture_state()

        if self.gesture_active:

            try:

                self.gesture_result = (
                    self.gesture_detector.detect_gesture(
                        frame
                    )
                )

                self.gesture_error = None

            except Exception as error:

                self.gesture_error = str(error)

                # Suspend gestures until the user
                # explicitly re-enables them.
                # Keep music and locked mood intact.

                self.set_gesture_enabled(False)

                self.gesture_result = (
                    self.gesture_detector.empty_result()
                )

        else:

            self.gesture_result = (
                self.gesture_detector.empty_result()
            )

        # ====================================
        # Mood Detection Progress
        # ====================================

        progress = 0.0

        if self.mood_state == "analyzing":

            elapsed = now - self.detection_started

            progress = min(
                100.0,
                elapsed / self.detection_timeout * 100.0
            )

        elif self.mood_state in (
            "locked", "uncertain"
        ):

            progress = 100.0

        # Return mood event only once
        mood_event = self.pending_mood_event

        self.pending_mood_event = None

        return {
            "frame": frame,

            "session_id": self.session_id,

            "mood_state": self.mood_state,

            "locked_mood": self.locked_mood,

            "mood_confidence": self.mood_confidence,

            "mood_event": mood_event,

            "mood_progress": progress,

            "emotion": self.emotion_result,

            "gesture": self.gesture_result,

            "action": self.gesture_result["action"],

            "gesture_enabled": self.gesture_enabled,

            "gesture_active": self.gesture_active,

            "gesture_suspended": (
                self.gesture_enabled
                and not self.gesture_active
            ),

            "playback_ready": self.playback_ready,

            "playback_status": self.playback_status,

            "camera_available": self.camera_available,

            "gesture_error": self.gesture_error,

            "playback_error": self.playback_error
        }

    # ========================================
    # Camera Preview
    # ========================================

    def draw_landmarks(self, frame):

        if (
            self.gesture_active
            and self.gesture_detector is not None
            and self.gesture_result is not None
        ):

            self.gesture_detector.draw_landmarks(
                frame,
                self.gesture_result
            )

        return frame

    # ========================================
    # Camera Reconnection
    # ========================================

    def reconnect_camera(self):

        """
        Attempt one reconnect on the owner thread.
        Preserve the locked mood.

        The GUI may call this after process_frame
        returns None.

        Do not call repeatedly in a tight loop.
        Camera opening can block.
        """

        if not self.running:
            return False

        self.camera_available = False

        self.update_gesture_state()

        self.camera.stop()

        if not self.camera.start():

            self.last_error = self.camera.get_error()

            return False

        self.camera_available = True

        self.last_error = None

        self.update_gesture_state()

        return True

    # ========================================
    # Error Reporting
    # ========================================

    def get_error(self):

        return self.last_error or self.gesture_error

    # ========================================
    # Resource Cleanup
    # ========================================

    def stop(self):

        self.running = False

        self.session_id += 1

        self.gesture_active = False
        self.playback_ready = False

        self.camera_available = False

        # Cleanup each resource independently,
        # even if another fails.

        cleanup_errors = []

        try:

            self.camera.stop()

        except Exception as error:

            cleanup_errors.append(
                f"Camera: {error}"
            )

        if self.executor is not None:

            try:

                if self.emotion_future is not None:

                    self.emotion_future.cancel()

                # Running TensorFlow inference
                # cannot be forcibly cancelled.

                self.executor.shutdown(
                    wait=True,
                    cancel_futures=True
                )

            except Exception as error:

                cleanup_errors.append(
                    f"Executor: {error}"
                )

            finally:

                self.executor = None

        if self.gesture_detector is not None:

            try:

                self.gesture_detector.close()

            except Exception as error:

                cleanup_errors.append(
                    f"Gestures: {error}"
                )

            finally:

                self.gesture_detector = None

        if cleanup_errors:

            message = "; ".join(cleanup_errors)

            self.last_error = (
                f"{self.last_error}; {message}"
                if self.last_error
                else message
            )

        self.emotion_future = None
        self.emotion_detector = None

        self.emotion_result = None
        self.gesture_result = None

        self.pending_mood_event = None

        self.mood_state = "idle"

        self.locked_mood = None
        self.mood_confidence = None

        self.candidate_mood = None
        self.confirmation_count = 0

        self.playback_status = "idle"
        self.playback_error = None

        self.last_emotion_time = 0.0
