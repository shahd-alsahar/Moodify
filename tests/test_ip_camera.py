# Owner: Member 2
# Responsibility: Test mobile IP camera with OpenCV.

import cv2


def main():
    url = input("Enter camera URL: ").strip()

    cap = cv2.VideoCapture(url)

    if not cap.isOpened():
        print("ERROR: Cannot connect to camera")
        cap.release()
        raise SystemExit

    print("Camera connected successfully!")
    print("Press Q to close the camera.")

    try:
        while True:
            ret, frame = cap.read()

            if not ret:
                print("ERROR: Cannot read frame")
                break

            frame = cv2.flip(frame, 1)

            cv2.imshow("Moodify - IP Camera Test", frame)

            if cv2.waitKey(1) & 0xFF == ord("q"):
                break

    finally:
        cap.release()
        cv2.destroyAllWindows()


if __name__ == "__main__":
    main()
