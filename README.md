# 🖐️ Hover-to-Click Gesture-Controlled Calculator

A **hands-free calculator** powered by **MediaPipe** and **OpenCV**.  
Control the calculator by simply hovering your **index fingertip** over on-screen buttons — no mouse, keyboard, or clicks needed.

---

## ✨ Features
- **Gesture-based control** — Cursor follows your index fingertip (MediaPipe landmark #8).
- **Hover-to-click interaction** — Hover for `0.8s` to "press" a button.
- **On-screen calculator UI** drawn directly on webcam feed.
- Supports:
  - Digits `0-9`
  - Operators `+ - * /`
  - Decimal `.`
  - Equals `=`
  - Clear `C`
- Smooth cursor tracking with jitter reduction.
- Flash feedback when a button is pressed.

---

## 🎥 Demo
*(Insert your GIF or YouTube link here)*

---

## 🛠️ Requirements
Make sure you have **Python 3.8+** installed, then install dependencies:

```bash
pip install opencv-python mediapipe numpy
