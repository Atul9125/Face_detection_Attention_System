import cv2

cap = cv2.VideoCapture(0)

print("Camera chal raha hai... 'Q' dabao band karne ke liye")

while True:
    ret, frame = cap.read()
    if not ret:
        print("Camera nahi mila!")
        break

    cv2.imshow("Webcam Test", frame)

    if cv2.waitKey(1) & 0xFF == ord('q'):
        break

cap.release()
cv2.destroyAllWindows()
print("Camera test complete!")