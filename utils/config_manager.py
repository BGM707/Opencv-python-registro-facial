import json
from pathlib import Path
import os
import logging

# Configurar el logging
logging.basicConfig(level=logging.DEBUG, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

class ConfigManager:
    def __init__(self, config_path: str = 'config.json'):
        self.config_path = Path(config_path)
        self.default_config = {
            "theme_mode": "system",
            "camera_index": 0,
            "face_detection_scale": 0.5,
            "default_image_path": "./captures/"  # Añadido para manejar rutas de imágenes
        }
        self._load_config()
        self.create_folder_if_not_exists(self.get_default_image_path())

    def _load_config(self):
        """
        Carga la configuración desde el archivo config.json.
        Si el archivo no existe, se crea con la configuración predeterminada.
        """
        if not self.config_path.exists():
            logger.warning(f"Archivo de configuración '{self.config_path}' no encontrado. Creando uno por defecto.")
            self._save_config(self.default_config)
        try:
            with open(self.config_path, 'r') as f:
                self.config = json.load(f)
            # Asegura que las claves predeterminadas estén presentes
            self.config = {**self.default_config, **self.config}
            self._save_config(self.config)
        except json.JSONDecodeError as e:
            logger.error(f"Error al cargar la configuración: {e}. Usando configuración predeterminada.")
            self.config = self.default_config
            self._save_config(self.config)
        except IOError as e:
            logger.error(f"Error de E/S al cargar la configuración: {e}. Usando configuración predeterminada.")
            self.config = self.default_config
            self._save_config(self.config)

    def _save_config(self, config):
        """
        Guarda la configuración en el archivo config.json.
        """
        try:
            os.makedirs(self.config_path.parent, exist_ok=True)
            with open(self.config_path, 'w') as f:
                json.dump(config, f, indent=4)
        except IOError as e:
            logger.error(f"Error al guardar la configuración: {e}")

    def get_theme_mode(self):
        """Devuelve el modo de tema configurado."""
        return self.config.get("theme_mode", "light")

    def set_theme_mode(self, mode):
        """Establece el modo de tema en la configuración."""
        if mode in ["light", "dark", "system"]:
            self.config["theme_mode"] = mode
            self._save_config(self.config)
        else:
            logger.error(f"Modo de tema no válido: {mode}")

    def get_camera_index(self):
        """Obtiene el índice de la cámara de la configuración."""
        return self.config.get("camera_index", 0)

    def set_camera_index(self, index):
        """Establece el índice de la cámara en la configuración."""
        if isinstance(index, int) and index >= 0:
            self.config["camera_index"] = index
            self._save_config(self.config)
        else:
            logger.error(f"Índice de cámara no válido: {index}")

    def get_face_detection_scale(self):
        """Obtiene la escala de detección de rostros de la configuración."""
        return self.config.get("face_detection_scale", 0.5)

    def set_face_detection_scale(self, scale):
        """Establece la escala de detección de rostros en la configuración."""
        if isinstance(scale, (int, float)) and 0 <= scale <= 1:
            self.config["face_detection_scale"] = scale
            self._save_config(self.config)
        else:
            logger.error(f"Escala de detección de rostros no válida: {scale}")

    def get_default_image_path(self):
        """Devuelve la ruta predeterminada para imágenes."""
        return self.config.get("default_image_path", "./captures/")

    def set_default_image_path(self, path):
        """Establece la ruta predeterminada para imágenes."""
        if os.path.isabs(path) or os.path.isdir(path):
            self.config["default_image_path"] = path
            self._save_config(self.config)
        else:
            logger.error(f"Ruta de imágenes no válida: {path}")

    @staticmethod
    def create_folder_if_not_exists(folder_path):
        """
        Crea una carpeta si no existe.
        :param folder_path: Ruta de la carpeta a crear.
        """
        if not os.path.exists(folder_path):
            try:
                os.makedirs(folder_path)
                logger.info(f"Carpeta creada: {folder_path}")
            except OSError as e:
                logger.error(f"Error al crear la carpeta: {e}")