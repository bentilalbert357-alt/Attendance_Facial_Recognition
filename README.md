# Attendance Kiosk System with Facial Recognition

An automated HR kiosk terminal and backend API server built with FastAPI, DeepFace, OpenCV, and browser Web APIs. It features multi-vector facial recognition, real-time Web Audio chime feedback, voice announcements, and dynamic employee check-in/out tracking.

## Demo Preview

![Kiosk Interface Screenshot](kiosk-preview.png)
> *Facial recognition attendance terminal featuring real-time WebRTC camera feed, dynamic status tags, audio chimes, and TTS greetings.*

## Features

- **Facial Recognition Engine:** Powered by DeepFace vector embeddings and OpenCV for high-accuracy face matching.
- **Multi-Vector Enrollment:** Captures multiple facial angles per employee for reliable recognition.
- **Smart Event Handling:** Automatically toggles between check-in and check-out based on employee status.
- **Web Audio API Chimes:** Pure JavaScript sound synthesis generates two-tone success chimes and warning tones.
- **Voice Feedback (TTS):** Uses browser speech synthesis to announce personalized greetings.
- **Responsive Kiosk UI:** Includes live clocks, camera controls, status indicators, and modal navigation.

## Tech Stack

- **Backend:** Python 3.10+, FastAPI, Uvicorn, SQLite
- **Computer Vision / AI:** DeepFace, OpenCV, NumPy
- **Frontend:** HTML5 WebRTC, CSS3, JavaScript (Web Audio API, Web Speech API)

## Setup & Run

1. **Activate Virtual Environment:**
   - Windows: `venv\Scripts\activate`
   - Mac/Linux: `source venv/bin/activate`

2. **Install Dependencies:**
   ```bash
   pip install -r requirements.txt