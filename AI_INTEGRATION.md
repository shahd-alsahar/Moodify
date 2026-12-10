# Moodify — AI Integration Guide

Owner: Member 2 | Branch: `member-2-camera-ai`

Revision: Updated controller API and camera/error recovery guidance.

## Scope

`core/camera_manager.py`, `ai/emotion_detector.py`, `ai/gesture_detector.py`, and `ai/ai_controller.py` implement camera capture, facial expression classification, mood locking and gesture commands. The controller does not recommend or play actual songs. Member 4 supplies recommendations, Member 3 supplies playback, and Member 1 integrates the GUI.

## Setup and lifecycle

Use the project's Python 3.11 environment and agreed dependencies. The emotion model uses `models/.deepface/weights` under the project; first-time initialization may download weights. Prepare the model on the presentation laptop beforehand. Use `camera_source=0` for the built-in webcam or a user-entered URL for an IP camera. Do not commit model weights or camera credentials.

```python
from ai.ai_controller import AIController
controller = AIController(camera_source=0)
# In the dedicated AI worker, not the GUI thread:
if not controller.start():
    print(controller.get_error())
```

Create and use the controller on one dedicated worker thread (e.g. a Qt worker). Serialize all controller calls, including playback notifications, on that thread. Send GUI updates via Qt signals. `process_frame()` is synchronous for capture and gestures; emotion inference uses its own single background worker. `stop()` waits for an outstanding inference, so do not call it from the GUI thread. Call it when shutting down, including on errors. Avoid queueing unlimited preview frames or calling `process_frame()` concurrently.

## Workflow

1. `start()` opens the camera and initializes detectors. Gestures are inactive.
2. `start_mood_detection()` begins analysis on request; False means the controller is not running, the camera is unavailable, or a previous analysis is still running.
3. Repeatedly call `process_frame()` in the worker. A stable expression produces a locked mood and a one-time `mood_event`.
4. Member 4 receives the emotion label and returns a suitable playlist. Member 3 loads it and starts playback automatically. The GUI integration must handle an empty playlist and playback errors.
5. Only after actual playback starts, call `notify_playback_started(event['session_id'])` on the controller worker. On failure use `notify_playback_failed(event['session_id'], error_message)`. Keep the session ID with each asynchronous request; discard stale recommendation/player callbacks before changing the actual playlist as well.
6. Gestures now become active if enabled, the camera is available, and no emotion inference is still running. Dispatch each non-None `action` exactly once. Do not dispatch the persistent `gesture` label. Keep gestures enabled through ordinary pause/stop so Play can resume.
7. A new mood request disables gestures and invalidates the previous session. Decide with the GUI/player team whether to stop the previous playlist; the current interactive test stops it. Cancel/timeout leaves gestures inactive until a new mood and playback are confirmed.

## Controller API

| Method | Purpose |
|---|---|
| `start()` | Initialize and open camera; returns bool |
| `start_mood_detection()` | Start or repeat mood session; returns bool |
| `cancel_mood_detection()` | Cancel active analysis; returns bool |
| `set_manual_mood(emotion)` | Lock one of seven labels; returns bool; currently requires running controller |
| `set_gesture_enabled(enabled)` | Store user preference |
| `notify_playback_started(session_id)` | Confirm successful playback; returns bool |
| `notify_playback_failed(session_id, error)` | Record failure and disable gestures; returns bool |
| `process_frame()` | Return result dictionary, or None on capture failure/not running |
| `draw_landmarks(frame)` | Draw current hand landmarks on preview; mutates frame |
| `reconnect_camera()` | Attempt one camera reopen on the owner thread; returns bool; requires running controller |
| `get_error()` | Return `last_error` or, if empty, `gesture_error`; may retain an earlier error |
| `stop()` | Independently attempt capture release, executor shutdown and hand detector closure; record cleanup errors |

## Result dictionary

- `frame`: OpenCV BGR ndarray, mirrored by default, resized preserving aspect ratio within 640 × 480.
- `session_id`: current request identifier.
- `mood_state`: `idle`, `analyzing`, `locked`, `uncertain`.
- `locked_mood`: label or None; `mood_confidence`: model score or None for manual selection.
- `mood_event`: one-time dictionary with `emotion`, `confidence`, `source` (`ai`/`manual`), `session_id`, or None.
- `mood_progress`: elapsed timeout percentage during analysis, 100 on locked/uncertain; not a confidence score.
- `emotion`: latest emotion result or None; includes `face_detected`, `emotion`, `confidence`, `scores`, `region`, `error`.
- `gesture`: result including `hand_detected`, `gesture`, `action`, `stable`, `progress`, `cooldown_remaining`, `landmarks`, `enabled` and diagnostic finger/direction fields.
- `action`: one-time command or None.
- `gesture_enabled`: user preference; `gesture_active`: actual processing state; `gesture_suspended`: preference enabled but processing inactive.
- `camera_available`: whether camera opening or the most recent frame read succeeded. On a failed read, `process_frame()` returns None instead of a dictionary; inspect `controller.camera_available` directly.
- `gesture_error`: error string or None; inspect separately from camera and playback errors.
- `playback_ready`, `playback_status` (`idle`, `waiting`, `ready`, `error`), `playback_error`: playback handshake state, not a live player-state monitor.

## Emotion labels

`happy`, `sad`, `neutral`, `angry`, `fear`, `surprise`, `disgust`. All seven support manual selection. The interactive test maps these to Happy, Sad, Calm and Energetic categories only as a simulation. Member 4 owns final mapping. The classifier estimates facial expressions, not a verified internal emotional state. Confidence is a smoothed model score, not calibrated accuracy. Default analysis interval is 0.7 s after collection, timeout 15 s, history up to five predictions, threshold 40, three votes and two controller confirmations.

## Gesture commands

| Gesture | Action |
|---|---|
| Index points screen right | `next` |
| Index points screen left | `previous` |
| Four fingers extended | `pause` |
| Closed fist | `play` |
| Index and middle extended | `stop` |
| Thumb up | `volume_up` |
| Thumb down | `volume_down` |

Direction is based on the mirrored preview. Default hold 0.5 s, cooldown 1.5 s, release 0.3 s. The test uses 10 percentage point volume changes; the real player must clamp volume and track bounds.

## Camera recovery and error handling

- If `process_frame()` returns None while the controller is running, stop the preview loop temporarily and display `get_error()`. A failed read marks `camera_available=False` and disables gesture processing. If analysis was active, it becomes `uncertain` and the old session is invalidated. An already locked mood and playback readiness are preserved.
- Keep independent music playback available; the AI controller does not stop or pause music itself. Offer ordinary GUI player controls while gestures are unavailable.
- On an explicit Retry Camera action, invoke `reconnect_camera()` on the same AI worker. It closes and reopens the capture once. On success, resume the frame loop; gestures can resume if the mood is locked, playback is ready, user preference is enabled, and no inference remains active. A failed reconnect leaves the camera unavailable. Do not retry in a tight loop; opening and reading may block. Reconnection is not automatic.
- If gesture inference raises an exception, `gesture_error` stores the message and `gesture_enabled` becomes False. The locked mood and playback state remain intact. After reporting the error, allow the user to explicitly retry using `set_gesture_enabled(True)`; this clears the gesture error but does not guarantee the detector has recovered.
- `get_error()` is a diagnostic message, not a reliable current-health flag: an older error can persist. Use the specific state fields, current frame result, and `playback_error` as appropriate.
- During shutdown, stop scheduling frames, then call `stop()` on the AI worker. Cleanup attempts are independent and errors are appended to `last_error`. Running TensorFlow inference cannot be forcibly cancelled; shutdown can wait for it. Do not assume all TensorFlow memory is returned immediately.

## Testing and known limitations

Run `python -m tests.test_ai_integration` from project root. Select 1 for laptop webcam or 2 for IP camera. M starts detection, C cancels, G toggles gestures, F simulates playback failure, Q exits; 1–7 select manual emotions. Playback and recommendations are simulated, with a two-second preparation delay. Other test scripts are interactive smoke tests, not automated accuracy or unit tests.

Before final demo: test built-in webcam, model availability, actual recommendation/playback handshake, stale callbacks, empty playlists, pause/stop/resume, camera failure and clean shutdown. The current integration smoke test exits on a failed frame; it does not exercise the new reconnect method. Camera recovery and real playback integration remain to be verified on the presentation laptop. Automatic reconnection is not implemented. A blocking camera read or inference can delay shutdown. The current manual selection API requires an initialized camera/controller; camera-free manual mode needs separate GUI handling or an agreed API change. No claim of measured accuracy, memory release, or real playback verification is made.
