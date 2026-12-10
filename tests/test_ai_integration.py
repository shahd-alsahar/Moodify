
# Moodify Team Assignment
# ========================================
# Owner: Member 2
# Branch: member-2-camera-ai
# Task: Complete Smart AI Workflow Test
# ========================================

import time

from ai.ai_controller import AIController

import cv2


cv2.setNumThreads(2)


def draw_progress_bar(
    frame,
    label,
    progress,
    y,
    color
):

    height, width = frame.shape[:2]

    progress = max(
        0.0, min(100.0, progress)
    )

    bar_width = max(1, width - 30)

    filled = int(
        bar_width * progress / 100
    )

    cv2.putText(
        frame,
        f"{label}: {progress:.0f}%",
        (15, y - 8),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.5,
        color,
        1
    )

    cv2.rectangle(
        frame,
        (15, y),
        (15 + bar_width, y + 15),
        (70, 70, 70),
        -1
    )

    if filled > 0:

        cv2.rectangle(
            frame,
            (15, y),
            (15 + filled, y + 15),
            color,
            -1
        )


def main():

    print("=== Moodify Smart AI Test ===")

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

    controller = AIController(
        camera_source=source,
        emotion_interval=0.7,
        detection_timeout=15.0
    )

    if not controller.start():

        print("ERROR:", controller.get_error())

        return

    print("\nAI Controller started!")

    print("\n========== CONTROLS ==========")
    print("M: Start / Repeat mood detection")
    print("C: Cancel mood detection")
    print("G: Enable / Disable gestures")
    print("F: Simulate playback failure")
    print("Q: Exit")

    print("\n======= MANUAL EMOTIONS =======")
    print("1: Happy")
    print("2: Sad")
    print("3: Neutral")
    print("4: Angry")
    print("5: Fear")
    print("6: Surprise")
    print("7: Disgust")
    print("==============================\n")

    manual_moods = {
        ord("1"): "happy",
        ord("2"): "sad",
        ord("3"): "neutral",
        ord("4"): "angry",
        ord("5"): "fear",
        ord("6"): "surprise",
        ord("7"): "disgust"
    }

    # Temporary recommendation mapping
    mood_mapping = {
        "happy": "Happy",
        "sad": "Sad",
        "neutral": "Calm",
        "angry": "Energetic",
        "fear": "Calm",
        "surprise": "Energetic",
        "disgust": "Calm"
    }

    # Simulated music player
    volume = 50
    track = 1

    playback_state = "Stopped"
    recommended_category = "None"

    last_action = "None"

    # Simulated playlist preparation
    pending_playback = None

    # Feedback
    feedback = ""
    feedback_until = 0.0

    # FPS calculation
    fps = 0.0
    frame_count = 0
    fps_start = time.monotonic()

    try:

        while True:

            data = controller.process_frame()

            if data is None:

                print("ERROR:", controller.get_error())

                break

            frame = data["frame"]

            now = time.monotonic()

            mood_state = data["mood_state"]

            mood = data["locked_mood"]

            emotion = data["emotion"]

            gesture = data["gesture"]

            action = data["action"]

            mood_event = data["mood_event"]

            # ====================================
            # Recommendation System Simulation
            # ====================================

            if mood_event is not None:

                detected_mood = mood_event["emotion"]

                recommended_category = (
                    mood_mapping[detected_mood]
                )

                print("\n==========================")
                print("MOOD LOCKED:", detected_mood.upper())
                print("Source:", mood_event["source"])
                print("Score:", mood_event["confidence"])
                print("Playlist:", recommended_category)
                print("Preparing recommended songs...")
                print("==========================\n")

                playback_state = "Preparing"

                track = 1

                last_action = "None"

                # Simulate recommendation/loading delay
                pending_playback = {
                    "session_id": mood_event["session_id"],
                    "ready_at": now + 2.0
                }

                feedback = "PREPARING PLAYLIST"

                feedback_until = now + 2.0

            # ====================================
            # Automatic Music Playback Simulation
            # ====================================

            if pending_playback is not None:

                if (
                    pending_playback["session_id"]
                    != controller.session_id
                ):

                    pending_playback = None

                elif now >= pending_playback["ready_at"]:

                    started = (
                        controller.notify_playback_started(
                            pending_playback["session_id"]
                        )
                    )

                    if started:

                        playback_state = "Playing"

                        print("\nMUSIC STARTED (SIMULATED)")
                        print("Playlist:", recommended_category)
                        print("Gesture control available.\n")

                        feedback = "MUSIC STARTED"

                        feedback_until = now + 2.0

                    pending_playback = None

            # ====================================
            # Gesture Recognition
            # ====================================

            if data["gesture_active"]:

                controller.draw_landmarks(frame)

            # ====================================
            # Simulated Gesture Commands
            # ====================================

            if (
                data["gesture_active"]
                and action is not None
            ):

                last_action = (
                    action.replace("_", " ").upper()
                )

                if action == "play":

                    playback_state = "Playing"

                elif action == "pause":

                    playback_state = "Paused"

                elif action == "stop":

                    playback_state = "Stopped"

                elif action == "next":

                    track += 1

                elif action == "previous":

                    track = max(1, track - 1)

                elif action == "volume_up":

                    volume = min(100, volume + 10)

                elif action == "volume_down":

                    volume = max(0, volume - 10)

                feedback = last_action + " EXECUTED"

                feedback_until = now + 1.5

                print(
                    "ACTION:", last_action,
                    "| Track:", track,
                    "| Volume:", volume,
                    "| State:", playback_state
                )

            # ====================================
            # Mood Status
            # ====================================

            mood_color = (0, 255, 255)

            if mood_state == "idle":

                mood_label = "Press M to detect mood"

            elif mood_state == "analyzing":

                mood_label = "Analyzing mood..."

                if emotion is not None:

                    if emotion["error"]:

                        mood_label = "Analysis error"

                        mood_color = (0, 0, 255)

                    elif not emotion["face_detected"]:

                        mood_label = "No face detected"

                    elif emotion["emotion"] != "uncertain":

                        mood_label = (
                            "Analyzing: "
                            + emotion["emotion"].upper()
                        )

            elif mood_state == "locked":

                confidence = data["mood_confidence"]

                if confidence is None:

                    mood_label = (
                        f"LOCKED: {mood.upper()} (Manual)"
                    )

                else:

                    mood_label = (
                        f"LOCKED: {mood.upper()} "
                        f"{confidence:.1f}%"
                    )

                mood_color = (0, 255, 0)

            else:

                mood_label = (
                    "Uncertain - Press M or 1-7"
                )

                mood_color = (0, 165, 255)

            # ====================================
            # Gesture Status
            # ====================================

            gesture_color = (0, 255, 255)

            if not controller.gesture_enabled:

                gesture_label = "Disabled by user"

                gesture_color = (0, 0, 255)

            elif mood_state == "analyzing":

                gesture_label = "OFF - Mood analysis"

            elif controller.playback_status == "error":

                gesture_label = "OFF - Playback failed"

                gesture_color = (0, 0, 255)

            elif not controller.playback_ready:

                gesture_label = "OFF - Waiting for music"

            elif not data["gesture_active"]:

                gesture_label = "Waiting for AI"

            elif not gesture["hand_detected"]:

                gesture_label = "ON - No hand detected"

                gesture_color = (0, 255, 0)

            elif gesture["gesture"] is None:

                gesture_label = "Unknown gesture"

            elif gesture["stable"]:

                gesture_label = (
                    gesture["gesture"]
                    .replace("_", " ")
                    .upper()
                )

                gesture_color = (0, 255, 0)

            else:

                gesture_label = (
                    "Hold: "
                    + gesture["gesture"].upper()
                )

            # ====================================
            # FPS Calculation
            # ====================================

            frame_count += 1

            elapsed = now - fps_start

            if elapsed >= 1.0:

                fps = frame_count / elapsed

                frame_count = 0

                fps_start = now

            # ====================================
            # Display Information
            # ====================================

            info = [
                (
                    mood_label,
                    mood_color
                ),

                (
                    f"Playlist: {recommended_category}",
                    (0, 255, 0)
                ),

                (
                    f"Music: {playback_state} (Simulated)",
                    (255, 255, 0)
                ),

                (
                    f"Gesture: {gesture_label}",
                    gesture_color
                ),

                (
                    f"Last action: {last_action}",
                    (255, 255, 0)
                ),

                (
                    f"Track: {track} | Volume: {volume}%",
                    (255, 255, 0)
                ),

                (
                    f"FPS: {fps:.1f}",
                    (255, 255, 0)
                )
            ]

            for i, (text, color) in enumerate(info):

                cv2.putText(
                    frame,
                    text,
                    (10, 25 + i * 22),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.48,
                    color,
                    2
                )

            height, width = frame.shape[:2]

            # ====================================
            # Mood Detection Progress Bar
            # ====================================

            if mood_state == "analyzing":

                draw_progress_bar(
                    frame,
                    "Mood analysis",
                    data["mood_progress"],
                    height - 80,
                    (0, 255, 255)
                )

            # ====================================
            # Gesture Hold Progress Bar
            # ====================================

            if data["gesture_active"]:

                draw_progress_bar(
                    frame,
                    "Gesture hold",
                    gesture["progress"],
                    height - 35,
                    (0, 255, 0)
                )

            # ====================================
            # Action Feedback
            # ====================================

            if now < feedback_until:

                cv2.putText(
                    frame,
                    feedback,
                    (15, height - 115),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.6,
                    (0, 255, 0),
                    2
                )

            # ====================================
            # Camera Window
            # ====================================

            cv2.imshow(
                "Moodify - Smart AI Workflow",
                frame
            )

            key = cv2.waitKey(1) & 0xFF

            # ====================================
            # Keyboard Controls
            # ====================================

            if key == ord("q"):

                break

            elif key == ord("m"):

                if controller.start_mood_detection():

                    pending_playback = None

                    playback_state = "Stopped"

                    recommended_category = "None"

                    last_action = "None"

                    feedback = ""

                    print("\nMood detection started!")
                    print("Gesture control is OFF.")

                else:

                    print("Previous analysis still running.")

            elif key == ord("c"):

                if controller.cancel_mood_detection():

                    pending_playback = None

                    playback_state = "Stopped"

                    recommended_category = "None"

                    print("Mood detection cancelled.")

            elif key == ord("g"):

                controller.set_gesture_enabled(
                    not controller.gesture_enabled
                )

                print(
                    "Gesture preference:",
                    controller.gesture_enabled
                )

            elif key == ord("f"):

                failed = controller.notify_playback_failed(
                    controller.session_id,
                    "Simulated playback error"
                )

                if failed:

                    pending_playback = None

                    playback_state = "Error"

                    feedback = "PLAYBACK FAILED"

                    feedback_until = now + 2.0

                    print("Playback failed.")
                    print("Gesture control is OFF.")

            elif key in manual_moods:

                selected_mood = manual_moods[key]

                if controller.set_manual_mood(
                    selected_mood
                ):

                    pending_playback = None

                    playback_state = "Stopped"

                    print(
                        "Manual mood:",
                        selected_mood.upper()
                    )

    finally:

        controller.stop()

        cv2.destroyAllWindows()

        print("\nCamera closed successfully.")
        print("AI Workflow test finished.")


if __name__ == "__main__":
    main()
