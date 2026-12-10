
# Moodify Team Assignment
# ========================================
# Owner: Member 2
# Branch: member-2-camera-ai
# Task: Facial Emotion Detection
# Responsibility: Detect and stabilize facial expressions.
# ========================================

import os
from pathlib import Path
from collections import deque, Counter

# ========================================
# Model Configuration
# ========================================

BASE_DIR = Path(__file__).resolve().parents[1]
MODELS_DIR = BASE_DIR / "models"

MODELS_DIR.mkdir(parents=True, exist_ok=True)

os.environ["DEEPFACE_HOME"] = str(MODELS_DIR)
os.environ.setdefault("TF_CPP_MIN_LOG_LEVEL", "2")

from deepface import DeepFace


class EmotionDetector:

    def __init__(self):

        self.last_error = None

        # Store the latest five predictions
        self.history = deque(maxlen=5)

        # Minimum confidence required
        self.confidence_threshold = 40.0

        # Minimum number of consistent predictions
        self.min_consistent_results = 3

        # Load the pretrained emotion model
        DeepFace.build_model(
            model_name="Emotion",
            task="facial_attribute"
        )

    def detect_emotion(self, frame):
        """Detect and stabilize facial expressions."""

        self.last_error = None

        # Validate the input frame
        if frame is None or frame.size == 0:
            return self.empty_result("Invalid frame.")

        try:

            # Analyze facial expressions
            results = DeepFace.analyze(
                img_path=frame,
                actions=["emotion"],
                detector_backend="mediapipe",
                enforce_detection=True,
                align=True,
                expand_percentage=15,
                silent=True
            )

            # Handle missing faces
            if not results:
                return self.empty_result()

            # Select the largest detected face
            result = max(
                results,
                key=lambda face: (
                    face["region"]["w"] *
                    face["region"]["h"]
                )
            )

            # Extract emotion scores
            scores = {
                name: float(score)
                for name, score in result["emotion"].items()
            }

            # Store current prediction
            self.history.append(scores)

            # Calculate average emotion scores
            average_scores = {
                emotion: sum(
                    item[emotion]
                    for item in self.history
                ) / len(self.history)
                for emotion in scores
            }

            # Select the strongest emotion
            candidate = max(
                average_scores,
                key=lambda emotion: average_scores[emotion]
            )

            confidence = average_scores[candidate]

            # Count consistent predictions
            votes = Counter(
                max(
                    item,
                    key=lambda emotion: item[emotion]
                )
                for item in self.history
            )

            # Validate prediction stability
            if (
                len(self.history) < self.min_consistent_results
                or confidence < self.confidence_threshold
                or votes[candidate] < self.min_consistent_results
            ):
                emotion = "uncertain"

            else:
                emotion = candidate

            # Return the final result
            return {
                "face_detected": True,
                "emotion": emotion,
                "confidence": confidence,
                "scores": average_scores,
                "region": result["region"],
                "error": None
            }

        except ValueError as error:

            if "Face could not be detected" in str(error):
                return self.empty_result()

            return self.empty_result(str(error))

        except Exception as error:

            return self.empty_result(str(error))

    def empty_result(self, error=None):
        """Return an empty result when detection fails."""

        self.last_error = error

        # Clear old predictions
        self.history.clear()

        return {
            "face_detected": False,
            "emotion": None,
            "confidence": 0.0,
            "scores": {},
            "region": None,
            "error": error
        }

    def get_error(self):
        """Return the latest detection error."""

        return self.last_error
