# Moodify Team Assignment
# ========================================
# Owner: Member 2
# Branch: member-2-camera-ai
# Task: Emotion Detection, Gesture Recognition & Camera Management
# Responsibility: Test live camera capture.
# ========================================


import cv2
import time

from core.camera_manager import CameraManager


def main():

    camera = CameraManager()

    if not camera.start():
        return

    previous_time = None
    fps = 0

    try:

        while True:

            frame = camera.get_frame()

            if frame is None:
                print("[ERROR] Failed to read frame.")
                break

            # Calculate FPS
            current_time = time.perf_counter()

            if previous_time is not None:
                elapsed = current_time - previous_time

                if elapsed > 0:
                    fps = 1 / elapsed

            previous_time = current_time

            # Display project name
            cv2.putText(
                frame,
                "MOODIFY - Camera Test",
                (15, 30),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.7,
                (200, 120, 255),
                2
            )

            # Display FPS
            cv2.putText(
                frame,
                f"FPS: {fps:.1f}",
                (15, 65),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.7,
                (0, 255, 0),
                2
            )

            # Exit instructions
            cv2.putText(
                frame,
                "Press Q to exit",
                (15, frame.shape[0] - 20),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.6,
                (255, 255, 255),
                1
            )

            cv2.imshow("Moodify Camera Test", frame)

            if cv2.waitKey(1) & 0xFF == ord("q"):
                break

    finally:

        camera.stop()
        cv2.destroyAllWindows()


if __name__ == "__main__":
    main()
