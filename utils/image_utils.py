import cv2
import numpy as np
from PIL import Image
import io
import os
# Cambia el tamaño de una imagen según un factor de escala
def resize_image(image, scale_factor):
    width = int(image.shape[1] * scale_factor)  # Calcula el nuevo ancho
    height = int(image.shape[0] * scale_factor)  # Calcula el nuevo alto
    return cv2.resize(image, (width, height))  # Redimensiona la imagen

# Convierte una imagen a escala de grises
def convert_to_grayscale(image):
    return cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)  # Aplica la conversión

# Ecualiza el histograma de una imagen (mejora el contraste)
def equalize_histogram(image):
    if len(image.shape) == 3:  # Si es a color, conviértela a escala de grises
        image = convert_to_grayscale(image)
    return cv2.equalizeHist(image)  # Ecualiza la imagen en escala de grises

# Convierte una imagen de PIL a formato OpenCV
def pil_to_cv2(pil_image):
    open_cv_image = np.array(pil_image)  # Convierte PIL a array de NumPy
    return open_cv_image[:, :, ::-1].copy()  # Cambia de RGB a BGR para OpenCV

# Convierte una imagen de OpenCV a formato PIL
def cv2_to_pil(cv2_image):
    rgb_image = cv2.cvtColor(cv2_image, cv2.COLOR_BGR2RGB)  # Cambia de BGR a RGB
    return Image.fromarray(rgb_image)  # Convierte a imagen PIL

# Convierte bytes de imagen a formato OpenCV
def bytes_to_cv2(image_bytes):
    nparr = np.frombuffer(image_bytes, np.uint8)  # Convierte bytes a array NumPy
    return cv2.imdecode(nparr, cv2.IMREAD_COLOR)  # Decodifica como imagen OpenCV

# Convierte una imagen de OpenCV a bytes en el formato especificado
def cv2_to_bytes(cv2_image, format='.png'):
    _, buffer = cv2.imencode(format, cv2_image)  # Codifica la imagen a bytes
    return buffer.tobytes()  # Devuelve los bytes

def create_folder_if_not_exists(folder_path):
    """
    Crea una carpeta si no existe.

    :param folder_path: Ruta de la carpeta a crear.
    """
    if not os.path.exists(folder_path):
        os.makedirs(folder_path)


def save_image(image, folder_path, prefix="image"):
    """
    Guarda una imagen en la carpeta especificada.

    :param image: La imagen a guardar.
    :param folder_path: La ruta de la carpeta.
    :param prefix: Prefijo para el nombre del archivo.
    :return: La ruta completa de la imagen guardada.
    """
    create_folder_if_not_exists(folder_path)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    file_name = f"{folder_path}/{prefix}_{timestamp}.png"
    cv2.imwrite(file_name, image)
    return file_name

def convert_to_bw(frame):
    """
    Convierte un frame a blanco y negro.

    :param frame: El frame de video.
    :return: El frame en blanco y negro.
    """
    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
    return cv2.cvtColor(gray, cv2.COLOR_GRAY2RGB)