import logging
from datetime import datetime
from typing import List, Optional, Dict
from database.db_manager import DatabaseManager
from models.Persona import Persona
from utils.validators import validate_rut
from utils.config_manager import ConfigManager

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)

class VisitorService:
    def __init__(self):
        self.db_manager = DatabaseManager()
        self.config = ConfigManager()
        self.logger = logging.getLogger(__name__)

    def register_visitor(self, name: str, rut: str, visited_user: Optional[str] = None, reason: Optional[str] = None, visitor_photo: Optional[str] = None, face_encoding: Optional[List[float]] = None) -> str:
        try:
            if not name:
                self.logger.error("Visitor name is mandatory")
                raise ValueError("Visitor name is mandatory")
            is_valid_rut, rut_error = validate_rut(rut)
            if not is_valid_rut:
                self.logger.error(f"RUT validation failed: {rut_error}")
                raise ValueError(rut_error)
            visitor_photo_data = Persona.encode_image(visitor_photo, self.config) if visitor_photo else None
            visit_id = self.db_manager.register_visit(
                visitor_name=name,
                rut=rut,
                visited_username=visited_user,
                visit_reason=reason,
                visitor_photo=visitor_photo_data
            )
            self.logger.info(f"Visitor {name} registered successfully with ID: {visit_id}")
            return visit_id
        except ValueError as ve:
            self.logger.error(f"Error registering visitor: {ve}")
            raise
        except Exception as e:
            self.logger.error(f"Unexpected error registering visitor: {e}")
            raise ValueError(f"Unexpected error registering visitor: {str(e)}")

    def update_visitor(self, visit_id: str, name: Optional[str] = None, rut: Optional[str] = None, visited_user: Optional[str] = None, reason: Optional[str] = None, visitor_photo: Optional[str] = None, face_encoding: Optional[List[float]] = None) -> bool:
        try:
            if not self.db_manager.get_visit_by_id(visit_id):
                self.logger.error(f"Visit {visit_id} does not exist")
                raise ValueError(f"Visit {visit_id} does not exist")
            if name and not name.strip():
                self.logger.error("Visitor name cannot be empty")
                raise ValueError("Visitor name cannot be empty")
            if rut:
                is_valid_rut, rut_error = validate_rut(rut)
                if not is_valid_rut:
                    self.logger.error(f"RUT validation failed: {rut_error}")
                    raise ValueError(rut_error)
            visitor_photo_data = Persona.encode_image(visitor_photo, self.config) if visitor_photo else None
            kwargs = {k: v for k, v in {
                'visitor_name': name,
                'rut': rut,
                'visited_username': visited_user,
                'visit_reason': reason,
                'visitor_photo': visitor_photo_data,
                'face_encoding': face_encoding
            }.items() if v is not None}
            result = self.db_manager.update_visitor(visit_id, **kwargs)
            self.logger.info(f"Visit {visit_id} updated successfully")
            return result
        except ValueError as ve:
            self.logger.error(f"Error updating visitor: {ve}")
            raise
        except Exception as e:
            self.logger.error(f"Unexpected error updating visitor: {e}")
            raise ValueError(f"Unexpected error updating visitor: {str(e)}")

    def end_visit(self, visit_id: str) -> bool:
        try:
            if not self.db_manager.get_visit_by_id(visit_id):
                self.logger.error(f"Visit {visit_id} does not exist")
                raise ValueError(f"Visit {visit_id} does not exist")
            self.db_manager.end_visit(visit_id)
            self.logger.info(f"Visit {visit_id} ended successfully")
            return True
        except ValueError as ve:
            self.logger.error(f"Error ending visit: {ve}")
            raise
        except Exception as e:
            self.logger.error(f"Unexpected error ending visit: {e}")
            raise ValueError(f"Unexpected error ending visit: {str(e)}")

    def delete_visitor(self, visit_id: str) -> bool:
        try:
            if not self.db_manager.get_visit_by_id(visit_id):
                self.logger.error(f"Visit {visit_id} does not exist")
                raise ValueError(f"Visit {visit_id} does not exist")
            result = self.db_manager.delete_visitor(visit_id)
            self.logger.info(f"Visit {visit_id} deleted successfully")
            return result
        except ValueError as ve:
            self.logger.error(f"Error deleting visitor: {ve}")
            raise
        except Exception as e:
            self.logger.error(f"Unexpected error deleting visitor: {e}")
            raise ValueError(f"Unexpected error deleting visitor: {str(e)}")

    def get_all_visits(self) -> List[Dict]:
        try:
            visits = self.db_manager.get_all_visits()
            for visit in visits:
                if visit.get('visitor_photo'):
                    visit['visitor_photo'] = Persona.decode_image(base64.b64decode(visit['visitor_photo']), self.config)
            self.logger.info(f"Retrieved {len(visits)} visits")
            return visits
        except Exception as e:
            self.logger.error(f"Error retrieving visits: {e}")
            raise ValueError(f"Error retrieving visits: {str(e)}")

    def get_active_visits(self) -> List[Dict]:
        try:
            visits = [v for v in self.db_manager.get_all_visits() if not v.get('checkout_time')]
            for visit in visits:
                if visit.get('visitor_photo'):
                    visit['visitor_photo'] = Persona.decode_image(base64.b64decode(visit['visitor_photo']), self.config)
            self.logger.info(f"Retrieved {len(visits)} active visits")
            return visits
        except Exception as e:
            self.logger.error(f"Error retrieving active visits: {e}")
            raise ValueError(f"Error retrieving active visits: {str(e)}")

    def get_visitor_by_id(self, visit_id: str) -> Optional[Dict]:
        try:
            visit = self.db_manager.get_visit_by_id(visit_id)
            if visit and visit.get('visitor_photo'):
                visit['visitor_photo'] = Persona.decode_image(base64.b64decode(visit['visitor_photo']), self.config)
            self.logger.info(f"Visit {visit_id} retrieved successfully" if visit else f"Visit {visit_id} not found")
            return visit
        except Exception as e:
            self.logger.error(f"Error retrieving visit {visit_id}: {e}")
            raise ValueError(f"Error retrieving visit: {str(e)}")

    def visitor_exists(self, visit_id: str) -> bool:
        try:
            exists = bool(self.db_manager.get_visit_by_id(visit_id))
            self.logger.debug(f"Visit existence check for {visit_id}: {exists}")
            return exists
        except Exception as e:
            self.logger.error(f"Error checking visit existence for {visit_id}: {e}")
            raise ValueError(f"Error checking visit: {str(e)}")