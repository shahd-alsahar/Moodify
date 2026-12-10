
# Owner: Member 2
# Responsibility: Test Camera Manager.

import cv2
import time

from core.camera_manager import CameraManager


def main():

    print("=== Moodify Camera Test ===")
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

    camera = CameraManager(camera_index=source)

    if not camera.start():
        print("ERROR:", camera.get_error())
        return

    print("Camera started successfully!")
    print("Press Q to exit.")

    previous_time = time.perf_counter()

    try:
        while True:

            frame = camera.get_frame()

            if frame is None:
                print("ERROR:", camera.get_error())
                break

            current_time = time.perf_counter()
            elapsed = current_time - previous_time

            fps = 1 / elapsed if elapsed > 0 else 0

            previous_time = current_time

            cv2.putText(
                frame,
                f"FPS: {fps:.1f}",
                (20, 35),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.8,
                (0, 255, 0),
                2
            )

            cv2.imshow("Moodify Camera Test", frame)

            if cv2.waitKey(1) & 0xFF == ord("q"):
                break

    finally:
        camera.stop()
        cv2.destroyAllWindows()
        print("Camera closed successfully.")


if __name__ == "__main__":
    main()
