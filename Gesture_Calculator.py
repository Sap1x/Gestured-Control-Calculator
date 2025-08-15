"""
Hover-to-Click Gesture-Controlled Calculator
- Cursor = index fingertip (MediaPipe landmark #8)
- UI drawn on webcam feed using OpenCV
- Hover for 0.8s over a button to "click"
- Buttons: 0-9, +, -, *, /, =, C
"""

import cv2
import mediapipe as mp
import time
import math
import numpy as np

# ---------------------------
# Configuration
# ---------------------------
CAMERA_ID = 0
FRAME_W, FRAME_H = 960, 720  # use larger frame for comfortable UI
HOVER_TIME = 0.8             # seconds required to confirm a hover click
FLASH_TIME = 0.25            # seconds the button flashes after confirmed click
SMOOTHING = 0.6              # low-pass smoothing for cursor to reduce jitter (0..1, larger = smoother)

# Colors (BGR)
BG_COLOR = (30, 30, 30)
BTN_COLOR = (50, 50, 50)
BTN_HOVER = (60, 140, 240)   # when hovered
BTN_FLASH = (0, 220, 0)      # on successful click flash
TEXT_COLOR = (230, 230, 230)
DISPLAY_BG = (20, 20, 20)
PROGRESS_COLOR = (0, 255, 0)

# ---------------------------
# Calculator UI Layout
# ---------------------------
class Button:
    def __init__(self, label, x, y, w, h):
        self.label = label
        self.x, self.y, self.w, self.h = x, y, w, h
        self.was_clicked_at = 0.0  # timestamp of last confirmed click (for flashing)
    def contains(self, px, py):
        return self.x <= px <= self.x + self.w and self.y <= py <= self.y + self.h

class CalculatorUI:
    def __init__(self, width, height):
        self.w = width
        self.h = height
        # Display occupies top 18% of the frame
        self.display_h = int(self.h * 0.18)
        self.buttons = []
        self.create_buttons()

    def create_buttons(self):
        # Create a grid below the display
        margin = 20
        grid_top = self.display_h + margin
        grid_h = self.h - grid_top - margin
        cols = 4
        rows = 5  # we'll place buttons across 5 rows: 1..9, 0, ops, =, C
        btn_w = (self.w - (margin * (cols + 1))) // cols
        btn_h = (grid_h - margin * (rows + 1)) // rows

        # Define labels row by row (5 rows, 4 cols)
        labels = [
            ['7', '8', '9', '/'],
            ['4', '5', '6', '*'],
            ['1', '2', '3', '-'],
            ['0', '.', '=', '+'],
            ['C', '', '', '']  # last row reserved for Clear and empty slots for symmetry
        ]

        for r in range(rows):
            for c in range(cols):
                label = labels[r][c]
                if label == '':
                    continue
                x = margin + c * (btn_w + margin)
                y = grid_top + r * (btn_h + margin)
                btn = Button(label, x, y, btn_w, btn_h)
                self.buttons.append(btn)

    def draw(self, frame, equation, cursor_pos, hover_button, hover_progress):
        # frame is BGR image
        # Draw background overlay (optional)
        # Display area
        cv2.rectangle(frame, (0, 0), (self.w, self.display_h), DISPLAY_BG, -1)
        # Display text (equation)
        eq_text = equation if equation != "" else " "
        # Fit font scale
        font = cv2.FONT_HERSHEY_SIMPLEX
        font_scale = 1.2
        thickness = 2
        # shrink font if very long
        while cv2.getTextSize(eq_text, font, font_scale, thickness)[0][0] > self.w - 40 and font_scale > 0.3:
            font_scale -= 0.05
        text_size = cv2.getTextSize(eq_text, font, font_scale, thickness)[0]
        text_x = 20
        text_y = (self.display_h + text_size[1]) // 2 + 5
        cv2.putText(frame, eq_text, (text_x, text_y), font, font_scale, TEXT_COLOR, thickness, cv2.LINE_AA)

        # Draw buttons
        for btn in self.buttons:
            # Determine current color
            color = BTN_COLOR
            # flash if recently clicked
            if time.time() - btn.was_clicked_at < FLASH_TIME:
                color = BTN_FLASH
            elif hover_button is not None and hover_button is btn:
                color = BTN_HOVER

            # button rectangle with rounded corners (approx)
            x1, y1 = btn.x, btn.y
            x2, y2 = btn.x + btn.w, btn.y + btn.h
            cv2.rectangle(frame, (x1, y1), (x2, y2), color, -1, cv2.LINE_AA)
            # border
            cv2.rectangle(frame, (x1, y1), (x2, y2), (70,70,70), 2, cv2.LINE_AA)

            # label
            lbl = btn.label
            fscale = 1.0
            fth = 2
            # reduce scale for '.' label
            if lbl == '.':
                fscale = 1.5
            sz = cv2.getTextSize(lbl, font, fscale, fth)[0]
            lx = x1 + (btn.w - sz[0]) // 2
            ly = y1 + (btn.h + sz[1]) // 2
            cv2.putText(frame, lbl, (lx, ly), font, fscale, TEXT_COLOR, fth, cv2.LINE_AA)

        # Draw hover progress circle around cursor (if hovering)
        if cursor_pos is not None:
            cx, cy = int(cursor_pos[0]), int(cursor_pos[1])
            # small filled circle for cursor
            cv2.circle(frame, (cx, cy), 8, (255,255,255), -1)
            if hover_button is not None:
                # progress arc
                radius = max(30, int(min(hover_button.w, hover_button.h) * 0.35))
                progress = max(0.0, min(1.0, hover_progress))
                # draw arc from -90 degrees
                start = -90
                end = int(start + 360 * progress)
                cv2.ellipse(frame, (cx, cy), (radius, radius), 0, start, end, PROGRESS_COLOR, 6, cv2.LINE_AA)


# ---------------------------
# Calculator Logic
# ---------------------------
class Calculator:
    def __init__(self):
        self.eq = ""

    def input(self, token):
        # token is a string label from button (digits, operators, '=', 'C', '.')
        if token == 'C':
            self.eq = ""
            return
        if token == '=':
            # evaluate safely by filtering allowed chars
            allowed = "0123456789+-*/(). "
            expr = "".join(ch for ch in self.eq if ch in allowed)
            if expr.strip() == "":
                self.eq = ""
                return
            try:
                # evaluate
                val = eval(expr)
                # For clean display: if integer-like, show int
                if isinstance(val, float) and val.is_integer():
                    val = int(val)
                self.eq = str(val)
            except Exception:
                self.eq = "Error"
            return
        # for other tokens append with small safeguards
        if token in '+-*/':
            if len(self.eq) == 0:
                # no-op if starts with operator
                return
            if self.eq[-1] in '+-*/':
                # replace operator
                self.eq = self.eq[:-1] + token
                return
            else:
                self.eq += token
                return
        # digits or dot
        self.eq += token

# ---------------------------
# Main app: capture, detect index tip, hover logic
# ---------------------------
def main():
    # Initialize camera
    cap = cv2.VideoCapture(CAMERA_ID)
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, FRAME_W)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, FRAME_H)

    mp_hands = mp.solutions.hands
    hands = mp_hands.Hands(static_image_mode=False, max_num_hands=1,
                           min_detection_confidence=0.6, min_tracking_confidence=0.6)

    ui = CalculatorUI(FRAME_W, FRAME_H)
    calc = Calculator()

    # Hover tracking state
    current_hover_btn = None
    hover_start_time = None
    last_cursor = None  # smoothed cursor position (x, y) in pixels
    last_detection_time = 0

    print("[INFO] Starting Hover-to-Click Gesture Calculator. Press 'q' to quit.")

    while True:
        ret, frame = cap.read()
        if not ret:
            print("Failed to read frame from camera")
            break

        frame = cv2.flip(frame, 1)  # mirror
        frame_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        h, w, _ = frame.shape

        results = hands.process(frame_rgb)
        index_pos = None

        if results.multi_hand_landmarks and len(results.multi_hand_landmarks) > 0:
            lm = results.multi_hand_landmarks[0].landmark
            # Landmark #8 is index fingertip
            ix = int(lm[8].x * w)
            iy = int(lm[8].y * h)
            index_pos = (ix, iy)
            last_detection_time = time.time()
        else:
            index_pos = None

        # Smooth cursor to reduce jitter
        if index_pos is not None:
            if last_cursor is None:
                last_cursor = index_pos
            else:
                sx = SMOOTHING * last_cursor[0] + (1 - SMOOTHING) * index_pos[0]
                sy = SMOOTHING * last_cursor[1] + (1 - SMOOTHING) * index_pos[1]
                last_cursor = (sx, sy)
        else:
            # if no detection for a short while, set cursor to None and reset hover
            if last_detection_time and time.time() - last_detection_time > 0.3:
                last_cursor = None
                current_hover_btn = None
                hover_start_time = None

        # Determine which button (if any) the cursor is over
        hovered_button = None
        if last_cursor is not None:
            cx, cy = int(last_cursor[0]), int(last_cursor[1])
            for btn in ui.buttons:
                if btn.contains(cx, cy):
                    hovered_button = btn
                    break

        # Hover logic: start/stop timers, confirm clicks
        hover_progress = 0.0
        if hovered_button is not None:
            if current_hover_btn is None or hovered_button is not current_hover_btn:
                # new hover started
                current_hover_btn = hovered_button
                hover_start_time = time.time()
            else:
                # continuing hover
                elapsed = time.time() - (hover_start_time or time.time())
                hover_progress = elapsed / HOVER_TIME
                if elapsed >= HOVER_TIME:
                    # Confirm click: mark button flash time and apply action
                    current_hover_btn.was_clicked_at = time.time()
                    token = current_hover_btn.label
                    # Process token in calculator logic
                    calc.input(token)
                    # After click, reset hover to avoid duplicates
                    current_hover_btn = None
                    hover_start_time = None
                    hover_progress = 0.0
        else:
            # no hovered button
            current_hover_btn = None
            hover_start_time = None

        # Draw UI onto frame
        ui.draw(frame, calc.eq, last_cursor, hovered_button, hover_progress)

        # Small instructions
        cv2.putText(frame, "Hover the index fingertip over a button for 0.8s to click. Press 'q' to quit.",
                    (10, FRAME_H - 10), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (180,180,180), 1, cv2.LINE_AA)

        # Show frame
        cv2.imshow("Hover-to-Click Calculator", frame)

        key = cv2.waitKey(1) & 0xFF
        if key == ord('q'):
            break

    # cleanup
    hands.close()
    cap.release()
    cv2.destroyAllWindows()

if __name__ == "__main__":
    main()
