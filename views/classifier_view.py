import flet as ft
import cv2
import numpy as np
import base64
from services.face_recognition_service import FaceRecognitionService

# Constantes globales

DISTANCE_CONSTANT = 100  # Constante de distancia ajustable
class ClassifierView:
    def __init__(self, page: ft.Page):
        self.page = page
        self.face_service = FaceRecognitionService()
        self.camera = None
        self.is_capturing = False

    def get_view(self):
        def start_camera():
            self.camera = cv2.VideoCapture(0)
            self.is_capturing = True
            update_camera_feed()

        def stop_camera():
            self.is_capturing = False
            if self.camera:
                self.camera.release()

        def update_camera_feed():
            if not self.is_capturing:
                return

            ret, frame = self.camera.read()
            if ret:
                faces = self.face_service.detect_faces(frame)
                for (x, y, w, h) in faces:
                    cv2.rectangle(frame, (x, y), (x + w, y + h), (0, 255, 0), 2)
                    # Aquí se agregan las funciones de clasificación
                    age = estimate_age(h)
                    gender = estimate_gender(h)
                    cv2.putText(frame, f"Edad: {age}", (x, y - 10), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 255, 0), 2)
                    cv2.putText(frame, f"Género: {gender}", (x, y + h + 10), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (12, 255, 0), 2)
                    
                    self.you_age.value = str(age)
                    self.you_gender.value = gender
                    self.update()

            else:
                cv2.putText(frame, "No encontré caras", (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 0, 255), 2)
            
            # Convertir el frame a base64 para mostrar en Flet
            _, im_arr = cv2.imencode(".png", frame)
            im_b64 = base64.b64encode(im_arr).decode("utf-8")
            self.img.src_base64 = im_b64
            
            self.update()

        camera_image = ft.Image(width=640, height=480, fit=ft.ImageFit.CONTAIN)

        return ft.View(
            "/classifier",
            [
                ft.AppBar(
                    title=ft.Text("Clasificador Facial"),
                    bgcolor=ft.colors.SURFACE_VARIANT
                ),
                ft.Column(
                    controls=[
                        ft.Text("Clasificación de Rostros", size=20, weight=ft.FontWeight.BOLD),
                        ft.Row(
                            controls=[
                                ft.ElevatedButton("Iniciar Cámara", on_click=lambda _: start_camera()),
                                ft.ElevatedButton("Detener Cámara", on_click=lambda _: stop_camera()),
                            ]
                        ),
                        camera_image,
                    ],
                    spacing=20,
                    horizontal_alignment=ft.CrossAxisAlignment.CENTER
                )
            ]
        )

    def __del__(self):
        if self.camera:
            self.camera.release()

class YouFace:
    def __init__(self):
        super().__init__()
        self.you_gender = ft.Text("", size=30, weight="bold", color="white", bgcolor="black")
        self.you_age = ft.Text("", size=30, weight="bold", color="white", bgcolor="black")
        self.img = ft.Image(border_radius=ft.border_radius.all(20))
        self.is_running = True  # Control para el hilo

    def update_timer(self):
        while self.is_running:
            _, frame = self.cap.read()
            gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
            faces = self.face_cascade.detectMultiScale(gray, scaleFactor=1.1, minNeighbors=5, minSize=(30, 30))

            if len(faces) > 0:
                for (x, y, w, h) in faces:
                    cv2.rectangle(frame, (x, y), (x + w, y + h), (0, 255, 0), 2)
                    
                    # Estimar edad y género
                    age = estimate_age(h)
                    gender = estimate_gender(h)
                    
                    cv2.putText(frame, f"Edad: {age}", (x, y - 10), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 255, 0), 2)
                    cv2.putText(frame, f"Género: {gender}", (x, y + h + 10), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (12, 255, 0), 2)
                    
                    self.you_age.value = str(age)
                    self.you_gender.value = gender
                    self.update()
            else:
                cv2.putText(frame, "No encontré caras", (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 0, 255), 2)
            
            # Convertir el frame a base64 para mostrar en Flet
            _, im_arr = cv2.imencode(".png", frame)
            im_b64 = base64.b64encode(im_arr).decode("utf-8")
            self.img.src_base64 = im_b64

            self.update()

    def build(self):
        return ft.Column([
            self.img,
            ft.Row([ft.Text("Género: ", size=30, weight="bold", color="white", bgcolor="black"), self.you_gender]),
            ft.Row([ft.Text("Edad: ", size=30, weight="bold", color="white", bgcolor="black"), self.you_age])
        ])

# Funciones mejoradas para estimar edad y género
def estimate_age(face_height):
    """ Estima la edad basándose en la altura de la cara """
    distance = DISTANCE_CONSTANT / face_height if face_height > 0 else 1
    age = max(0, min(120, 30 - (distance * 10)))  # Rango de edad entre 0 y 120
    return int(age)

def estimate_gender(face_height):
    """ Estima el género basándose en la altura de la cara """
    if face_height > 80:  # Valor de umbral ajustable
        return "Hombre"
    else:
        return "Mujer"
