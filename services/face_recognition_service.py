import cv2
import face_recognition
import numpy as np
from PIL import Image
from io import BytesIO
import base64
import pickle
import logging
from typing import Optional, Dict, List
from mtcnn.mtcnn import MTCNN

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')

class FaceRecognitionService:
    def __init__(self, db_manager):
        self.db_manager = db_manager
        self.face_detector = MTCNN()
        self.logger = logging.getLogger(__name__)

    def process_image(self, image_data: bytes) -> Optional[np.ndarray]:
        try:
            nparr = np.frombuffer(image_data, np.uint8)
            image = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
            if image is None:
                raise ValueError("No se pudo decodificar la imagen")
            return image
        except Exception as e:
            self.logger.error(f"Error procesando imagen: {e}")
            raise ValueError(f"Error procesando imagen: {e}")

    def process_base64_image(self, base64_string: str) -> Optional[np.ndarray]:
        try:
            image_data = base64.b64decode(base64_string)
            return self.process_image(image_data)
        except Exception as e:
            self.logger.error(f"Error procesando imagen base64: {e}")
            raise ValueError(f"Error procesando imagen base64: {e}")

    def detect_faces(self, image_array: np.ndarray) -> List[tuple]:
        try:
            rgb_image = cv2.cvtColor(image_array, cv2.COLOR_BGR2RGB)
            faces = self.face_detector.detect_faces(rgb_image)
            face_locations = [(face['box'][1], face['box'][0] + face['box'][2], 
                             face['box'][1] + face['box'][3], face['box'][0]) 
                             for face in faces]
            return face_locations
        except Exception as e:
            self.logger.error(f"Error detectando rostros: {e}")
            raise ValueError(f"Error detectando rostros: {e}")

    def get_face_encoding(self, image_array: np.ndarray) -> Optional[np.ndarray]:
        try:
            rgb_image = cv2.cvtColor(image_array, cv2.COLOR_BGR2RGB)
            face_locations = self.detect_faces(image_array)
            if not face_locations:
                self.logger.warning("No se detectaron rostros en la imagen")
                return None
            face_encodings = face_recognition.face_encodings(rgb_image, face_locations)
            return face_encodings[0] if face_encodings else None
        except Exception as e:
            self.logger.error(f"Error obteniendo encoding facial: {e}")
            raise ValueError(f"Error obteniendo encoding facial: {e}")

    def generate_and_store_face_encoding(self, user_id: str, image_data: bytes) -> bool:
        try:
            image_array = self.process_image(image_data)
            encoding = self.get_face_encoding(image_array)
            if encoding is None:
                self.logger.warning(f"No se pudo generar encoding facial para usuario {user_id}")
                return False
            serialized_encoding = pickle.dumps(encoding)
            self.db_manager.update_user(user_id, face_encoding=serialized_encoding)
            self.logger.info(f"Encoding facial almacenado para usuario {user_id}")
            return True
        except Exception as e:
            self.logger.error(f"Error generando y almacenando encoding facial: {e}")
            raise ValueError(f"Error generando encoding facial: {e}")

    def identify_face(self, image_data: bytes, tolerance: float = 0.6) -> Optional[Dict]:
        try:
            image_array = self.process_image(image_data)
            unknown_encoding = self.get_face_encoding(image_array)
            if unknown_encoding is None:
                self.logger.warning("No se detectó un rostro en la imagen proporcionada")
                return None

            users = self.db_manager.get_all_users()
            for user in users:
                if user.get('face_encoding'):
                    known_encoding = pickle.loads(user['face_encoding'])
                    if self.compare_faces(known_encoding, unknown_encoding, tolerance):
                        self.logger.info(f"Rostro identificado: {user['username']}")
                        return user
            self.logger.info("No se encontró coincidencia de rostro")
            return None
        except Exception as e:
            self.logger.error(f"Error identificando rostro: {e}")
            raise ValueError(f"Error identificando rostro: {e}")

    def identify_face_from_base64(self, base64_string: str, tolerance: float = 0.6) -> Optional[Dict]:
        try:
            image_data = base64.b64decode(base64_string)
            return self.identify_face(image_data, tolerance)
        except Exception as e:
            self.logger.error(f"Error identificando rostro desde base64: {e}")
            raise ValueError(f"Error identificando rostro desde base64: {e}")

    def compare_faces(self, known_encoding: np.ndarray, unknown_encoding: np.ndarray, tolerance: float = 0.6) -> bool:
        try:
            if known_encoding is None or unknown_encoding is None:
                return False
            return face_recognition.compare_faces([known_encoding], unknown_encoding, tolerance)[0]
        except Exception as e:
            self.logger.error(f"Error comparando rostros: {e}")
            raise ValueError(f"Error comparando rostros: {e}")

    def update_all_face_encodings(self) -> int:
        try:
            users = self.db_manager.get_all_users()
            updated_count = 0
            for user in users:
                if not user.get('face_encoding') and user.get('profile_photo'):
                    try:
                        image_data = base64.b64decode(user['profile_photo'])
                        if self.generate_and_store_face_encoding(user['username'], image_data):
                            updated_count += 1
                    except Exception as e:
                        self.logger.error(f"Error generando encoding para {user['username']}: {e}")
                        continue
            self.logger.info(f"Actualizados {updated_count} encodings faciales")
            return updated_count
        except Exception as e:
            self.logger.error(f"Error actualizando encodings faciales: {e}")
            raise ValueError(f"Error actualizando encodings faciales: {e}")