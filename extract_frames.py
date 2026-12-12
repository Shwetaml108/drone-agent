
import cv2
import os

os.makedirs("frames", exist_ok=True)

cap = cv2.VideoCapture("clip.mp4")

if not cap.isOpened():
    raise FileNotFoundError("Could not open clip.mp4")

fps = cap.get(cv2.CAP_PROP_FPS) or 25
step = int(fps * 3)

i = 0
saved = 0

while True:
    ok, img = cap.read()

    if not ok:
        break

    if i % step == 0:
        h, w = img.shape[:2]
        img = cv2.resize(img, (640, int(640 * h / w)))

        cv2.imwrite(f"frames/frame_{saved:02d}.jpg", img)
        saved += 1

    i += 1

cap.release()

print(saved, "frames saved successfully.")
