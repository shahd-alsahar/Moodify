
# Moodify Team Assignment
# ========================================
# Owner: Member 2
# Branch: member-2-camera-ai
# Task: Advanced Gesture Recognition Test
# ========================================

import cv2
import time

from core.camera_manager import CameraManager
from ai.gesture_detector import GestureDetector


cv2.setNumThreads(2)


def main():

    print("=== Moodify Advanced Gesture Test ===")
    print("1. Laptop Camera")
    print("2. Mobile IP Camera")

    choice = input("Choose camera: ").strip()

    if choice == "1":

        source = 0

    elif choice == "2":

        source = input(
            "Enter camera URL: "
        ).strip()

    else:

        print("Invalid choice.")
        return

    camera = CameraManager(
        camera_index=source,
        width=640,
        height=480,
        fps=15
    )

    if not camera.start():

        print("ERROR:", camera.get_error())
        return

    detector = None

    try:

        detector = GestureDetector()

        print("Gesture detector loaded!")
        print("Q: Exit")
        print("G: Enable / Disable gestures")

        fps = 0.0
        frame_count = 0
        fps_start = time.monotonic()

        last_action = "None"

        # Simulated music player state
        volume = 50
        playback_state = "Stopped"
        track_number = 1

        feedback = ""
        feedback_until = 0.0

        while True:

            frame = camera.get_frame()

            if frame is None:

                print("ERROR:", camera.get_error())
                break

            result = detector.detect_gesture(frame)

            detector.draw_landmarks(
                frame,
                result
            )

            now = time.monotonic()

            action = result["action"]

            # Simulate music player commands
            if action is not None:

                last_action = action.upper()

                if action == "volume_up":

                    volume = min(100, volume + 10)

                elif action == "volume_down":

                    volume = max(0, volume - 10)

                elif action == "play":

                    playback_state = "Playing"

                elif action == "pause":

                    playback_state = "Paused"

                elif action == "stop":

                    playback_state = "Stopped"

                elif action == "next":

                    track_number += 1

                elif action == "previous":

                    track_number = max(
                        1,
                        track_number - 1
                    )

                feedback = (
                    action.replace("_", " ").upper()
                    + " EXECUTED"
                )

                feedback_until = now + 1.5

                print(
                    "ACTION:", last_action,
                    "| Volume:", volume,
                    "| State:", playback_state,
                    "| Track:", track_number
                )

            # Gesture label
            if not result["enabled"]:

                label = "Gestures disabled"
                color = (0, 0, 255)

            elif not result["hand_detected"]:

                label = "No hand detected"
                color = (0, 0, 255)

            elif result["gesture"] is None:

                label = "Unknown gesture"
                color = (0, 255, 255)

            elif result["stable"]:

                label = (
                    result["gesture"]
                    .replace("_", " ")
                    .upper()
                )

                color = (0, 255, 0)

            else:

                label = (
                    "Hold: "
                    + result["gesture"].upper()
                )

                color = (0, 255, 255)

            # Calculate FPS
            frame_count += 1

            elapsed = now - fps_start

            if elapsed >= 1.0:

                fps = frame_count / elapsed
                frame_count = 0
                fps_start = now

            height, width = frame.shape[:2]

            # Display information
            info = [
                (label, color),
                (f"Volume: {volume}%", (255, 255, 0)),
                (
                    f"State: {playback_state}",
                    (255, 255, 0)
                ),
                (
                    f"Track: {track_number}",
                    (255, 255, 0)
                ),
                (f"FPS: {fps:.1f}", (255, 255, 0))
            ]

            for i, (text, text_color) in enumerate(info):

                cv2.putText(
                    frame,
                    text,
                    (15, 30 + i * 25),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.6,
                    text_color,
                    2
                )

            # Gesture hold progress bar
            bar_x = 15
            bar_y = height - 45
            bar_width = max(1, width - 30)
            bar_height = 15

            progress = result["progress"]

            cv2.rectangle(
                frame,
                (bar_x, bar_y),
                (
                    bar_x + bar_width,
                    bar_y + bar_height
                ),
                (70, 70, 70),
                -1
            )

            filled_width = int(
                bar_width * progress / 100
            )

            if filled_width > 0:

                cv2.rectangle(
                    frame,
                    (bar_x, bar_y),
                    (
                        bar_x + filled_width,
                        bar_y + bar_height
                    ),
                    (0, 255, 0),
                    -1
                )

            cv2.putText(
                frame,
                f"Hold progress: {progress:.0f}%",
                (15, height - 55),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.5,
                (255, 255, 255),
                1
            )

            # Action feedback
            if now < feedback_until:

                cv2.putText(
                    frame,
                    feedback,
                    (15, height - 90),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.7,
                    (0, 255, 0),
                    2
                )

            cv2.imshow(
                "Moodify - Advanced Gesture Control",
                frame
            )

            key = cv2.waitKey(1) & 0xFF

            if key == ord("q"):
                break

            if key == ord("g"):

                detector.set_enabled(
                    not detector.enabled
                )

                print(
                    "Gestures enabled:",
                    detector.enabled
                )

    finally:

        camera.stop()

        if detector is not None:

            detector.close()

        cv2.destroyAllWindows()

        print("Gesture test finished.")


if __name__ == "__main__":
    main()

