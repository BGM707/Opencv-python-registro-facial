import logging
from database.db_manager import DatabaseManager
from models.user import User
from models.Persona import Persona
from utils.validators import validate_username, validate_password, validate_role, validate_rut
from utils.config_manager import ConfigManager
from typing import List, Optional

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)

class UserService:
    def __init__(self):
        self.db_manager = DatabaseManager()
        self.config = ConfigManager()
        self.logger = logging.getLogger(__name__)

    def create_user(self, *, username: str, password: str = "default_password", rut: str, role: str, profile_photo: Optional[str] = None, is_active: bool = True) -> bool:
        try:
            is_valid_username, username_error = validate_username(username)
            if not is_valid_username:
                self.logger.error(f"Username validation failed: {username_error}")
                raise ValueError(username_error)
            is_valid_password, password_error = validate_password(password)
            if not is_valid_password:
                self.logger.error(f"Password validation failed: {password_error}")
                raise ValueError(password_error)
            is_valid_rut, rut_error = validate_rut(rut)
            if not is_valid_rut:
                self.logger.error(f"RUT validation failed: {rut_error}")
                raise ValueError(rut_error)
            is_valid_role, role_error = validate_role(role)
            if not is_valid_role:
                self.logger.error(f"Role validation failed: {role_error}")
                raise ValueError(role_error)
            if self.user_exists(username):
                self.logger.error(f"User {username} already exists")
                raise ValueError(f"User {username} already exists")
            image_data = Persona.encode_image(profile_photo, self.config) if profile_photo else None
            result = self.db_manager.create_user(
                username=username,
                password=password,
                rut=rut,
                role=role,
                profile_photo=image_data,
                is_active=is_active
            )
            self.logger.info(f"User {username} created successfully")
            return result
        except ValueError as ve:
            self.logger.error(f"Error creating user: {ve}")
            raise
        except Exception as e:
            self.logger.error(f"Unexpected error creating user: {e}")
            raise ValueError(f"Unexpected error creating user: {str(e)}")

    def update_user(self, username: str, **kwargs) -> bool:
        try:
            if not self.user_exists(username):
                self.logger.error(f"User {username} does not exist")
                raise ValueError(f"User {username} does not exist")
            if 'password' in kwargs and kwargs['password']:
                is_valid_password, password_error = validate_password(kwargs['password'])
                if not is_valid_password:
                    self.logger.error(f"Password validation failed: {password_error}")
                    raise ValueError(password_error)
            if 'rut' in kwargs and kwargs['rut']:
                is_valid_rut, rut_error = validate_rut(kwargs['rut'])
                if not is_valid_rut:
                    self.logger.error(f"RUT validation failed: {rut_error}")
                    raise ValueError(rut_error)
            if 'role' in kwargs and kwargs['role']:
                is_valid_role, role_error = validate_role(kwargs['role'])
                if not is_valid_role:
                    self.logger.error(f"Role validation failed: {role_error}")
                    raise ValueError(role_error)
            if 'profile_photo' in kwargs and kwargs['profile_photo']:
                kwargs['profile_photo'] = Persona.encode_image(kwargs['profile_photo'], self.config)
            result = self.db_manager.update_user(username, **kwargs)
            self.logger.info(f"User {username} updated successfully")
            return result
        except ValueError as ve:
            self.logger.error(f"Error updating user: {ve}")
            raise
        except Exception as e:
            self.logger.error(f"Unexpected error updating user: {e}")
            raise ValueError(f"Unexpected error updating user: {str(e)}")

    def delete_user(self, username: str) -> bool:
        try:
            if not self.user_exists(username):
                self.logger.error(f"User {username} does not exist")
                raise ValueError(f"User {username} does not exist")
            result = self.db_manager.delete_user(username)
            self.logger.info(f"User {username} deleted successfully")
            return result
        except ValueError as ve:
            self.logger.error(f"Error deleting user: {ve}")
            raise
        except Exception as e:
            self.logger.error(f"Unexpected error deleting user: {e}")
            raise ValueError(f"Unexpected error deleting user: {str(e)}")

    def get_all_users(self) -> List[dict]:
        try:
            users = self.db_manager.get_all_users()
            for user in users:
                if user.get('profile_photo'):
                    user['profile_photo'] = Persona.decode_image(user['profile_photo'], self.config)
            self.logger.info(f"Retrieved {len(users)} users")
            return users
        except Exception as e:
            self.logger.error(f"Error retrieving users: {e}")
            raise ValueError(f"Error retrieving users: {str(e)}")

    def get_user(self, username: str) -> Optional[dict]:
        try:
            user = self.db_manager.get_user(username)
            if user and user.get('profile_photo'):
                user['profile_photo'] = Persona.decode_image(user['profile_photo'], self.config)
            self.logger.info(f"User {username} retrieved successfully")
            return user
        except Exception as e:
            self.logger.error(f"Error retrieving user {username}: {e}")
            raise ValueError(f"Error retrieving user: {str(e)}")

    def user_exists(self, username: str) -> bool:
        try:
            exists = self.db_manager.user_exists(username)
            self.logger.debug(f"User existence check for {username}: {exists}")
            return exists
        except Exception as e:
            self.logger.error(f"Error checking user existence for {username}: {e}")
            raise ValueError(f"Error checking user: {str(e)}")

    def get_users_by_role(self, role: str) -> List[dict]:
        try:
            is_valid_role, role_error = validate_role(role)
            if not is_valid_role:
                self.logger.error(f"Role validation failed: {role_error}")
                raise ValueError(role_error)
            users = self.db_manager.get_users_by_role(role)
            for user in users:
                if user.get('profile_photo'):
                    user['profile_photo'] = Persona.decode_image(user['profile_photo'], self.config)
            self.logger.info(f"Retrieved {len(users)} users with role {role}")
            return users
        except ValueError as ve:
            self.logger.error(f"Error retrieving users by role: {ve}")
            raise
        except Exception as e:
            self.logger.error(f"Unexpected error retrieving users by role: {e}")
            raise ValueError(f"Error retrieving users by role: {str(e)}")

    def update_user_status(self, username: str, is_active: bool) -> bool:
        try:
            if not self.user_exists(username):
                self.logger.error(f"User {username} does not exist")
                raise ValueError(f"User {username} does not exist")
            result = self.db_manager.update_user_status(username, is_active)
            self.logger.info(f"User {username} status updated to {is_active}")
            return result
        except ValueError as ve:
            self.logger.error(f"Error updating user status: {ve}")
            raise
        except Exception as e:
            self.logger.error(f"Unexpected error updating user status: {e}")
            raise ValueError(f"Unexpected error updating user status: {str(e)}")

    def get_inactive_users(self, days: int) -> List[dict]:
        try:
            users = self.db_manager.get_inactive_users(days)
            for user in users:
                if user.get('profile_photo'):
                    user['profile_photo'] = Persona.decode_image(user['profile_photo'], self.config)
            self.logger.info(f"Retrieved {len(users)} inactive users")
            return users
        except Exception as e:
            self.logger.error(f"Error retrieving inactive users: {e}")
            raise ValueError(f"Error retrieving inactive users: {str(e)}")

    def count_users(self) -> int:
        try:
            count = self.db_manager.count_users()
            self.logger.info(f"Counted {count} users")
            return count
        except Exception as e:
            self.logger.error(f"Error counting users: {e}")
            raise ValueError(f"Error counting users: {str(e)}")