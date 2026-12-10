
# Moodify Team Assignment
# ========================================
# Owner: Member 2
# Branch: member-2-camera-ai
# Task: Optimized Emotion Detection Test
# ========================================

import os

# Limit TensorFlow CPU threads
os.environ.setdefault("TF_NUM_INTRAOP_THREADS", "2")
os.environ.setdefault("TF_NUM_INTEROP_THREADS", "1")
os.environ.setdefault("OMP_NUM_THREADS", "2")

import cv2
import time

from concurrent.futures import ThreadPoolExecutor

from core.camera_manager import CameraManager
from ai.emotion_detector import EmotionDetector


cv2.setNumThreads(2)


def main():

    print("=== Moodify Optimized Emotion Test ===")
    print("1. Laptop Camera")
    print("2. Mobile IP Camera")

    choice = input("Choose camera: ").strip()

    if choice == "1":
        source = 0

    elif choice == "2":
        source = input("Enter camera URL: ").strip()

    else:
        print("Invalid choice.")
        return

    print("Loading emotion model...")

    detector = EmotionDetector()

    print("Emotion model loaded!")

    camera = CameraManager(
        camera_index=source,
        width=640,
        height=480,
        fps=15
    )

    if not camera.start():
        print("ERROR:", camera.get_error())
        return

    print("Camera started successfully!")
    print("Press Q to exit.")

    # Only one AI worker
    executor = ThreadPoolExecutor(max_workers=1)

    future = None
    result = None

    last_analysis = 0
    analysis_interval = 1.0

    fps = 0.0
    frame_count = 0
    fps_start = time.monotonic()

    try:

        while True:

            frame = camera.get_frame()

            if frame is None:
                print("ERROR:", camera.get_error())
                break

            now = time.monotonic()

            # Retrieve completed AI result
            if future is not None and future.done():

                result = future.result()
                future = None

                last_analysis = now

                if result["error"]:
                    print("AI ERROR:", result["error"])

                elif result["face_detected"]:

                    print("\n--------------------------")
                    print("Final emotion:", result["emotion"])

                    for emotion, score in sorted(
                        result["scores"].items(),
                        key=lambda item: item[1],
                        reverse=True
                    ):
                        print(f"{emotion}: {score:.1f}%")

                else:
                    print("No face detected")

            # Submit analysis only if worker is free
            # Prevent pending frames from accumulating
            if (
                future is None
                and now - last_analysis >= analysis_interval
            ):

                future = executor.submit(
                    detector.detect_emotion,
                    frame.copy()
                )

            # Calculate average display FPS
            frame_count += 1

            elapsed = now - fps_start

            if elapsed >= 1.0:

                fps = frame_count / elapsed
                frame_count = 0
                fps_start = now

            # Display the latest completed AI result
            label = "Analyzing..."
            color = (0, 255, 255)

            if result is not None:

                if result["error"]:

                    label = "Analysis error"
                    color = (0, 0, 255)

                elif result["face_detected"]:

                    emotion = result["emotion"]
                    confidence = result["confidence"]

                    if emotion == "uncertain":

                        label = "Uncertain"
                        color = (0, 255, 255)

                    else:

                        label = (
                            f"{emotion.upper()}: "
                            f"{confidence:.1f}%"
                        )

                        color = (0, 255, 0)

                    region = result["region"]

                    if region:

                        x = region["x"]
                        y = region["y"]
                        w = region["w"]
                        h = region["h"]

                        cv2.rectangle(
                            frame,
                            (x, y),
                            (x + w, y + h),
                            color,
                            2
                        )

                else:

                    label = "No face detected"
                    color = (0, 0, 255)

            # Display emotion result
            cv2.putText(
                frame,
                label,
                (15, 35),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.7,
                color,
                2
            )

            # Display FPS
            cv2.putText(
                frame,
                f"FPS: {fps:.1f}",
                (15, 65),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.7,
                (255, 255, 0),
                2
            )

            cv2.imshow(
                "Moodify - Optimized Emotion Detection",
                frame
            )

            if cv2.waitKey(1) & 0xFF == ord("q"):
                break

    finally:

        camera.stop()
        cv2.destroyAllWindows()

        executor.shutdown(
            wait=True,
            cancel_futures=True
        )

        print("Camera closed successfully.")
        print("Emotion test finished.")


if __name__ == "__main__":
    main()
