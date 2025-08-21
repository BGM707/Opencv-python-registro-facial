# models/Persona.py
import base64
import os
from typing import Optional
import logging

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

class Persona:
    @staticmethod
    def encode_image(image_input: Optional[str], config=None) -> Optional[str]:
        """
        Encodes an image to base64 string.

        Args:
            image_input: Either a file path to an image or a base64-encoded string.
            config: ConfigManager instance to get default image path.

        Returns:
            Optional[str]: Base64-encoded string of the image, or None if input is None.

        Raises:
            ValueError: If the file path is invalid or the base64 string is malformed.
        """
        if not image_input:
            return None

        # Check if input is a file path
        if os.path.isfile(image_input):
            try:
                image_dir = os.path.dirname(image_input) or (config.get_default_image_path() if config else ".")
                if not os.path.exists(image_dir):
                    os.makedirs(image_dir)
                    logger.info(f"Directorio creado: {image_dir}")
                with open(image_input, 'rb') as img_file:
                    return base64.b64encode(img_file.read()).decode('utf-8')
            except Exception as e:
                logger.error(f"Failed to read image file {image_input}: {str(e)}")
                raise ValueError(f"Failed to read image file {image_input}: {str(e)}")
        
        # Assume input is a base64 string
        try:
            base64.b64decode(image_input, validate=True)
            return image_input  # Return as-is if already base64
        except Exception as e:
            logger.error(f"Invalid base64 string provided: {str(e)}")
            raise ValueError("Invalid base64 string provided")

    @staticmethod
    def decode_image(base64_string: Optional[str], config=None, save_path: str = None) -> Optional[str]:
        """
        Decodes a base64 string to an image file path.

        Args:
            base64_string: Base64-encoded string of the image.
            config: ConfigManager instance to get default image path.
            save_path: Path where the image will be saved (optional).

        Returns:
            Optional[str]: File path where the image is saved, or None if input is None.

        Raises:
            ValueError: If the base64 string is invalid or cannot be decoded.
        """
        if not base64_string:
            return None

        default_path = config.get_default_image_path() if config else "./"
        save_path = save_path or os.path.join(default_path, "temp_image.png")

        try:
            img_data = base64.b64decode(base64_string)
            save_dir = os.path.dirname(save_path) or default_path
            if not os.path.exists(save_dir):
                os.makedirs(save_dir)
                logger.info(f"Directorio creado: {save_dir}")
            with open(save_path, 'wb') as f:
                f.write(img_data)
            logger.info(f"Imagen decodificada y guardada en: {save_path}")
            return save_path
        except Exception as e:
            logger.error(f"Failed to decode base64 image: {str(e)}")
            raise ValueError(f"Failed to decode base64 image: {str(e)}")