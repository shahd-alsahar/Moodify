
# Moodify Team Assignment
# ========================================
# Owner: Member 2
# Branch: member-2-camera-ai-v2
# Task: Emotion Detection using DeepFace
# Responsibility: Detect facial emotions and publish mood readings.
# ========================================

import os
import threading

# Store DeepFace models on D: instead of C:
os.environ["DEEPFACE_HOME"] = r"D:\FlutterProjects\Moodify_Models"

from shared.event_bus import event_bus
from shared.models import MoodState, MoodReading


class EmotionDetector:

    def __init__(self, camera_manager, interval=0.7, scan_samples=3):

        self.camera_manager = camera_manager
        self.interval = interval
        self.scan_samples = scan_samples

        self.stop_event = threading.Event()
        self.worker_thread = None

        self.deepface = None
        self.model_ready = threading.Event()
        self.model_error = None

        # Load the emotion model in the background.
        self.model_thread = threading.Thread(
            target=self._load_model,
            daemon=True
        )
        self.model_thread.start()

    # -----------------------------------------------------
    # LOAD MODEL IN BACKGROUND
    # -----------------------------------------------------

    def _load_model(self):

        try:
            from deepface import DeepFace

            self.deepface = DeepFace

            DeepFace.build_model(
                task="facial_attribute",
                model_name="Emotion"
            )

            print("[OK] Emotion model is ready.")

        except Exception as error:
            self.model_error = error
            print(f"[ERROR] Could not load emotion model: {error}")

        finally:
            self.model_ready.set()

    # -----------------------------------------------------
    # START EMOTION DETECTION
    # -----------------------------------------------------

    def start(self):

        if (
            self.worker_thread is not None
            and self.worker_thread.is_alive()
        ):
            print("[INFO] Emotion Detector is already running.")
            return

        if not self.camera_manager.is_running():
            print("[ERROR] Camera must be started before EmotionDetector.")
            return

        self.stop_event.clear()

        self.worker_thread = threading.Thread(
            target=self._detection_loop,
            daemon=True
        )

        self.worker_thread.start()

        print("[OK] Emotion Detector started.")

    # -----------------------------------------------------
    # DETECTION LOOP
    # -----------------------------------------------------

    def _detection_loop(self):

        print("[INFO] Waiting for emotion model...")

        while not self.model_ready.wait(timeout=0.1):

            if self.stop_event.is_set():
                return

        if self.stop_event.is_set():
            return

        if self.model_error is not None:
            print(f"[ERROR] Emotion model unavailable: {self.model_error}")
            return

        emotion_samples = []

        print("[INFO] Collecting emotion samples...")

        while (
            len(emotion_samples) < self.scan_samples
            and not self.stop_event.is_set()
        ):

            frame = self.camera_manager.get_frame()

            if frame is None:
                self.stop_event.wait(0.1)
                continue

            try:

                result = self.deepface.analyze(
                    img_path=frame,
                    actions=["emotion"],
                    enforce_detection=False,
                    detector_backend="opencv",
                    silent=True
                )

                if isinstance(result, dict):
                    result = [result]

                if not result:
                    print("[INFO] No face detected. Retrying...")
                    self.stop_event.wait(self.interval)
                    continue

                # Select the largest detected face.
                face_result = max(
                    result,
                    key=lambda face: (
                        face.get("region", {}).get("w", 0)
                        * face.get("region", {}).get("h", 0)
                    )
                )

                if face_result.get("face_confidence", 1.0) <= 0:
                    print("[INFO] No valid face. Retrying...")
                    self.stop_event.wait(self.interval)
                    continue

                emotion_scores = face_result.get("emotion", {})

                if not emotion_scores:
                    print("[INFO] No emotion scores. Retrying...")
                    self.stop_event.wait(self.interval)
                    continue

                emotion_samples.append(emotion_scores)

                print(
                    f"[INFO] Sample "
                    f"{len(emotion_samples)}/{self.scan_samples} collected."
                )

                if len(emotion_samples) < self.scan_samples:
                    self.stop_event.wait(self.interval)

            except Exception as error:

                print(f"[ERROR] Emotion detection failed: {error}")
                self.stop_event.wait(self.interval)

        if self.stop_event.is_set() or not emotion_samples:
            return

        # Average the collected emotion scores.
        emotion_names = emotion_samples[0].keys()

        average_scores = {
            emotion: sum(
                sample.get(emotion, 0.0)
                for sample in emotion_samples
            ) / len(emotion_samples)
            for emotion in emotion_names
        }

        self._publish_mood(average_scores)

        print("[OK] Mood scan completed.")
        print("[OK] Emotion Detection worker finished.")

    # -----------------------------------------------------
    # PUBLISH MOOD
    # -----------------------------------------------------

    def _publish_mood(self, emotion_scores):

        raw_scores = {

            MoodState.HAPPY:
                emotion_scores.get("happy", 0.0),

            MoodState.SAD:
                emotion_scores.get("sad", 0.0),

            MoodState.CALM:
                emotion_scores.get("neutral", 0.0),

            MoodState.ENERGETIC: (
                emotion_scores.get("angry", 0.0)
                + emotion_scores.get("surprise", 0.0)
                + emotion_scores.get("fear", 0.0)
                + emotion_scores.get("disgust", 0.0)
            )
        }

        total = sum(raw_scores.values())

        if total <= 0:
            print("[WARNING] Invalid emotion scores.")
            return False

        normalized_scores = {
            mood: score / total
            for mood, score in raw_scores.items()
        }

        detected_mood = max(
            normalized_scores,
            key=normalized_scores.get
        )

        confidence = normalized_scores[detected_mood]

        reading = MoodReading(
            mood=detected_mood,
            confidence=confidence,
            scores=normalized_scores,
            source="camera"
        )

        event_bus.mood_detected.emit(reading)

        print(
            f"[MOOD] {detected_mood.value} "
            f"({confidence * 100:.1f}%)"
        )

        return True

    # -----------------------------------------------------
    # STOP EMOTION DETECTION
    # -----------------------------------------------------

    def stop(self):

        self.stop_event.set()

        if (
            self.worker_thread is not None
            and self.worker_thread is not threading.current_thread()
        ):

            self.worker_thread.join(timeout=5)

            if not self.worker_thread.is_alive():
                self.worker_thread = None

        print("[OK] Emotion Detector stopped.")
