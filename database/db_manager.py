import sqlite3
from typing import Optional, List, Dict
import base64
from io import BytesIO
from PIL import Image
import datetime
import pandas as pd
import logging
import uuid
import re

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')

class DatabaseManager:
    def __init__(self, db_path: str = "local_db.db"):
        self.connection = sqlite3.connect(db_path, check_same_thread=False)
        self.connection.row_factory = sqlite3.Row
        self.logger = logging.getLogger(__name__)
        self.logger.info("Conexión a la base de datos establecida")
        self.create_users_table()
        self.add_face_encoding_column()
        self.add_rut_column()  # Para la tabla users
        self.create_visits_table()
        self.add_rut_column_to_visits()  # Nueva función para verificar/add rut en visits
        self.add_visitor_photo_column()  # Nueva función para verificar/add visitor_photo en visits
        self.create_images_table()
        self.create_user_images_table()
        self.create_visit_images_table()

    def create_users_table(self):
        query = """
        CREATE TABLE IF NOT EXISTS users (
            id TEXT PRIMARY KEY,
            username TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL,
            rut TEXT UNIQUE,
            role TEXT NOT NULL,
            oauth_provider TEXT,
            oauth_id TEXT,
            face_encoding BLOB,
            profile_photo BLOB,
            is_active BOOLEAN DEFAULT 1,
            last_login DATETIME,
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
            is_deleted BOOLEAN DEFAULT 0
        );
        """
        self.execute_query(query)

    def add_face_encoding_column(self):
        query = "PRAGMA table_info(users)"
        result = self.execute_query(query)
        column_names = [column['name'] for column in result]
        if 'face_encoding' not in column_names:
            alter_query = "ALTER TABLE users ADD COLUMN face_encoding BLOB"
            self.execute_query(alter_query)
            self.logger.info("Columna face_encoding agregada a la tabla users")
        else:
            self.logger.info("La columna face_encoding ya existe en la tabla users")

    def add_rut_column(self):
        query = "PRAGMA table_info(users)"
        result = self.execute_query(query)
        column_names = [column['name'] for column in result]
        if 'rut' not in column_names:
            # Add the column without UNIQUE constraint initially
            alter_query = "ALTER TABLE users ADD COLUMN rut TEXT"
            self.execute_query(alter_query)
            self.logger.info("Columna rut agregada a la tabla users")
            # Verify if there are duplicate ruts before adding UNIQUE constraint
            self._ensure_rut_unique()
        else:
            self.logger.info("La columna rut ya existe en la tabla users")

    def _ensure_rut_unique(self):
        """
        Ensures that the rut column has unique values by checking existing data
        and creating a new table with UNIQUE constraint if necessary.
        """
        try:
            # Check for duplicate ruts
            check_query = """
            SELECT rut, COUNT(*) as count 
            FROM users 
            WHERE rut IS NOT NULL 
            GROUP BY rut 
            HAVING count > 1
            """
            duplicates = self.execute_query(check_query)
            if duplicates:
                self.logger.error(f"Se encontraron RUTs duplicados: {duplicates}")
                raise ValueError("No se puede aplicar la restricción UNIQUE debido a RUTs duplicados")

            # If no duplicates, create a new table with UNIQUE constraint
            self._migrate_users_table_with_unique_rut()
        except sqlite3.Error as e:
            self.logger.error(f"Error al asegurar unicidad de RUT: {e}")
            raise ValueError(f"Error al asegurar unicidad de RUT: {e}")

    def _migrate_users_table_with_unique_rut(self):
        """
        Migrates the users table to a new table with UNIQUE constraint on rut.
        """
        try:
            # Create a temporary table with the desired schema
            temp_query = """
            CREATE TABLE users_temp (
                id TEXT PRIMARY KEY,
                username TEXT UNIQUE NOT NULL,
                password TEXT NOT NULL,
                rut TEXT UNIQUE,
                role TEXT NOT NULL,
                oauth_provider TEXT,
                oauth_id TEXT,
                face_encoding BLOB,
                profile_photo BLOB,
                is_active BOOLEAN DEFAULT 1,
                last_login DATETIME,
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                is_deleted BOOLEAN DEFAULT 0
            );
            """
            self.execute_query(temp_query)

            # Copy data from the old table to the new table
            copy_query = """
            INSERT INTO users_temp (
                id, username, password, rut, role, oauth_provider, 
                oauth_id, face_encoding, profile_photo, is_active, 
                last_login, created_at, is_deleted
            )
            SELECT 
                id, username, password, rut, role, oauth_provider, 
                oauth_id, face_encoding, profile_photo, is_active, 
                last_login, created_at, is_deleted 
            FROM users
            """
            self.execute_query(copy_query)

            # Drop the old table
            self.execute_query("DROP TABLE users")

            # Rename the temporary table to users
            self.execute_query("ALTER TABLE users_temp RENAME TO users")
            self.logger.info("Tabla users migrada con éxito para incluir restricción UNIQUE en rut")
        except sqlite3.Error as e:
            self.logger.error(f"Error al migrar tabla users: {e}")
            self.connection.rollback()
            raise ValueError(f"Error al migrar tabla users: {e}")

    def create_visits_table(self):
        query = """
        CREATE TABLE IF NOT EXISTS visits (
            id TEXT PRIMARY KEY,
            visitor_name TEXT NOT NULL,
            visited_username TEXT,
            visit_reason TEXT,
            visit_date DATETIME NOT NULL,
            duration INTEGER DEFAULT 0,
            checkin_time DATETIME,
            checkout_time DATETIME,
            visitor_photo BLOB,
            is_deleted BOOLEAN DEFAULT 0
        );
        """
        self.execute_query(query)

    def add_rut_column_to_visits(self):
        """Añade la columna 'rut' a la tabla visits si no existe."""
        query = "PRAGMA table_info(visits)"
        result = self.execute_query(query)
        column_names = [column['name'] for column in result]
        if 'rut' not in column_names:
            alter_query = "ALTER TABLE visits ADD COLUMN rut TEXT"
            self.execute_query(alter_query)
            self.logger.info("Columna rut agregada a la tabla visits")
        else:
            self.logger.info("La columna rut ya existe en la tabla visits")

    def add_visitor_photo_column(self):
        """Añade la columna 'visitor_photo' a la tabla visits si no existe."""
        query = "PRAGMA table_info(visits)"
        result = self.execute_query(query)
        column_names = [column['name'] for column in result]
        if 'visitor_photo' not in column_names:
            alter_query = "ALTER TABLE visits ADD COLUMN visitor_photo BLOB"
            self.execute_query(alter_query)
            self.logger.info("Columna visitor_photo agregada a la tabla visits")
        else:
            self.logger.info("La columna visitor_photo ya existe en la tabla visits")

    def create_images_table(self):
        query = """
        CREATE TABLE IF NOT EXISTS images (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            image BLOB NOT NULL,
            upload_date DATETIME DEFAULT CURRENT_TIMESTAMP
        );
        """
        self.execute_query(query)

    def create_user_images_table(self):
        query = """
        CREATE TABLE IF NOT EXISTS user_images (
            user_id TEXT NOT NULL,
            image_id INTEGER NOT NULL,
            FOREIGN KEY (user_id) REFERENCES users (id),
            FOREIGN KEY (image_id) REFERENCES images (id),
            PRIMARY KEY (user_id, image_id)
        );
        """
        self.execute_query(query)

    def create_visit_images_table(self):
        query = """
        CREATE TABLE IF NOT EXISTS visit_images (
            visit_id TEXT NOT NULL,
            image_id INTEGER NOT NULL,
            FOREIGN KEY (visit_id) REFERENCES visits (id),
            FOREIGN KEY (image_id) REFERENCES images (id),
            PRIMARY KEY (visit_id, image_id)
        );
        """
        self.execute_query(query)

    def _validate_password(self, password: str):
        if not any(c.isupper() for c in password):
            self.logger.error("La contraseña debe contener al menos una letra mayúscula.")
            raise ValueError("La contraseña debe contener al menos una letra mayúscula.")

    def _validate_rut(self, rut: Optional[str]):
        if not rut:
            return True
        pattern = r'^\d{1,2}\.\d{3}\.\d{3}-[\dkK]$'
        if not re.match(pattern, rut):
            self.logger.error("RUT inválido. Formato esperado: 12.345.678-9")
            raise ValueError("RUT inválido. Formato esperado: 12.345.678-9")
        return True

    def create_user(
        self,
        username: str,
        password: str,
        role: str,
        rut: Optional[str] = None,
        oauth_provider: Optional[str] = None,
        oauth_id: Optional[str] = None,
        face_encoding: Optional[bytes] = None,
        profile_photo: Optional[str] = None
    ) -> str:
        self._validate_password(password)
        self._validate_rut(rut)
        user_id = str(uuid.uuid4())
        profile_photo_data = None
        if profile_photo:
            try:
                profile_photo_data = base64.b64decode(profile_photo)
                Image.open(BytesIO(profile_photo_data))
            except Exception as e:
                self.logger.error(f"Error procesando la imagen de perfil: {e}")
                raise ValueError("Imagen de perfil inválida")
        query = """
        INSERT INTO users (id, username, password, rut, role, oauth_provider, oauth_id, face_encoding, profile_photo)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """
        params = (user_id, username, password, rut, role, oauth_provider, oauth_id, face_encoding, profile_photo_data)
        try:
            self.execute_query(query, params)
            if profile_photo_data:
                image_id = self.add_image(Image.open(BytesIO(profile_photo_data)))
                self.link_image_to_user(user_id, image_id)
            self.logger.info(f"Usuario creado: {username}, ID: {user_id}")
            return user_id
        except sqlite3.Error as e:
            self.logger.error(f"Error al crear usuario: {e}")
            raise ValueError(f"Error al crear usuario: {e}")

    def register_visit(
        self,
        visitor_name: str,
        visit_reason: str,
        visited_username: Optional[str] = None,
        visitor_photo: Optional[str] = None,
        rut: Optional[str] = None
    ) -> str:
        if not visitor_name or not visit_reason:
            raise ValueError("El nombre del visitante y la razón de la visita son obligatorios.")
        self._validate_rut(rut)
        visit_id = str(uuid.uuid4())
        visit_date = datetime.datetime.now()
        visitor_photo_data = None
        if visitor_photo:
            try:
                visitor_photo_data = base64.b64decode(visitor_photo)
                Image.open(BytesIO(visitor_photo_data))
            except Exception as e:
                self.logger.error(f"Error procesando la imagen del visitante: {e}")
                raise ValueError("Imagen del visitante inválida")
        query = """
        INSERT INTO visits
        (id, visitor_name, rut, visited_username, visit_reason, visit_date, checkin_time, visitor_photo)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """
        params = (visit_id, visitor_name, rut, visited_username, visit_reason, visit_date, visit_date, visitor_photo_data)
        try:
            self.execute_query(query, params)
            if visitor_photo_data:
                image_id = self.add_image(Image.open(BytesIO(visitor_photo_data)))
                self.link_image_to_visit(visit_id, image_id)
            self.logger.info(f"Visita registrada: {visit_id}")
            return visit_id
        except sqlite3.Error as e:
            self.logger.error(f"Error al registrar visita: {e}")
            raise ValueError(f"Error al registrar visita: {e}")

    def end_visit(self, visit_id: str):
        query = """
        UPDATE visits
        SET checkout_time = ?, duration = CAST(JULIANDAY(?) - JULIANDAY(checkin_time) AS INTEGER) * 86400
        WHERE id = ?
        """
        checkout_time = datetime.datetime.now()
        self.logger.info(f"Finalizando visita con ID: {visit_id}")
        try:
            self.execute_query(query, (checkout_time, checkout_time, visit_id))
        except sqlite3.Error as e:
            self.logger.error(f"Error al finalizar visita: {e}")
            raise ValueError(f"Error al finalizar visita: {e}")

    def get_visits_by_user(self, username: Optional[str] = None, start_date=None, end_date=None) -> List[dict]:
        base_query = "SELECT * FROM visits WHERE is_deleted = 0"
        params = []
        if username:
            base_query += " AND visited_username = ?"
            params.append(username)
        if start_date:
            base_query += " AND visit_date >= ?"
            params.append(start_date)
        if end_date:
            base_query += " AND visit_date <= ?"
            params.append(end_date)
        self.logger.info(f"Obteniendo visitas con parámetros: {params}")
        try:
            visits = self.execute_query(base_query, tuple(params))
            visits_list = [dict(row) for row in visits]
            for visit in visits_list:
                if visit['visit_date']:
                    visit['visit_date'] = datetime.datetime.strptime(visit['visit_date'], '%Y-%m-%d %H:%M:%S')
                if visit['checkin_time']:
                    visit['checkin_time'] = datetime.datetime.strptime(visit['checkin_time'], '%Y-%m-%d %H:%M:%S')
                if visit['checkout_time']:
                    visit['checkout_time'] = datetime.datetime.strptime(visit['checkout_time'], '%Y-%m-%d %H:%M:%S')
                if visit['visitor_photo']:
                    visit['visitor_photo'] = base64.b64encode(visit['visitor_photo']).decode('utf-8')
            return visits_list
        except sqlite3.Error as e:
            self.logger.error(f"Error al obtener visitas: {e}")
            raise ValueError(f"Error al obtener visitas: {e}")

    def export_visits_to_excel(self, filename: str = "visits_report.xlsx", start_date=None, end_date=None):
        query = "SELECT * FROM visits WHERE is_deleted = 0"
        params = []
        if start_date:
            query += " AND visit_date >= ?"
            params.append(start_date)
        if end_date:
            query += " AND visit_date <= ?"
            params.append(end_date)
        try:
            visits = self.execute_query(query, tuple(params))
            df = pd.DataFrame(visits)
            if 'visit_date' in df.columns:
                df['visit_date'] = pd.to_datetime(df['visit_date'])
            df.to_excel(filename, index=False)
            self.logger.info(f"Visitas exportadas a: {filename}")
            return filename
        except Exception as e:
            self.logger.error(f"Error al exportar visitas a Excel: {e}")
            raise ValueError(f"Error al exportar visitas: {e}")

    def get_visit_statistics(self):
        query = """
        SELECT
            COUNT(*) as total_visits,
            visited_username,
            AVG(duration) as avg_duration,
            MAX(duration) as max_duration
        FROM visits
        WHERE is_deleted = 0
        GROUP BY visited_username
        ORDER BY total_visits DESC
        """
        self.logger.info("Obteniendo estadísticas de visitas")
        try:
            return self.execute_query(query)
        except sqlite3.Error as e:
            self.logger.error(f"Error al obtener estadísticas de visitas: {e}")
            raise ValueError(f"Error al obtener estadísticas: {e}")

    def get_user(self, username: str) -> Optional[dict]:
        query = """SELECT * FROM users WHERE username = ? AND is_deleted = 0"""
        try:
            result = self.execute_query(query, (username,))
            if result:
                user = dict(result[0])
                if user['profile_photo']:
                    user['profile_photo'] = base64.b64encode(user['profile_photo']).decode('utf-8')
                if user['created_at']:
                    user['created_at'] = datetime.datetime.strptime(user['created_at'], '%Y-%m-%d %H:%M:%S')
                return user
            return None
        except sqlite3.Error as e:
            self.logger.error(f"Error al obtener usuario: {e}")
            raise ValueError(f"Error al obtener usuario: {e}")

    def get_all_users(self) -> List[dict]:
        query = """SELECT * FROM users WHERE is_deleted = 0"""
        try:
            result = self.execute_query(query)
            users = [dict(row) for row in result]
            for user in users:
                if user['profile_photo']:
                    user['profile_photo'] = base64.b64encode(user['profile_photo']).decode('utf-8')
                if user['created_at']:
                    user['created_at'] = datetime.datetime.strptime(user['created_at'], '%Y-%m-%d %H:%M:%S')
            return users
        except sqlite3.Error as e:
            self.logger.error(f"Error al obtener usuarios: {e}")
            raise ValueError(f"Error al obtener usuarios: {e}")

    def update_user(self, username: str, **kwargs) -> bool:
        if 'password' in kwargs:
            self._validate_password(kwargs['password'])
        if 'rut' in kwargs:
            self._validate_rut(kwargs['rut'])
        if 'profile_photo' in kwargs and kwargs['profile_photo']:
            try:
                profile_photo_data = base64.b64decode(kwargs['profile_photo'])
                Image.open(BytesIO(profile_photo_data))
                kwargs['profile_photo'] = profile_photo_data
            except Exception as e:
                self.logger.error(f"Error procesando la imagen de perfil: {e}")
                raise ValueError("Imagen de perfil inválida")
        set_clause = ', '.join([f"{key} = ?" for key in kwargs.keys()])
        query = f"""UPDATE users SET {set_clause} WHERE username = ?"""
        params = tuple(kwargs.values()) + (username,)
        try:
            result = self.execute_query(query, params)
            if 'profile_photo' in kwargs and kwargs['profile_photo']:
                user = self.get_user(username)
                image_id = self.add_image(Image.open(BytesIO(kwargs['profile_photo'])))
                self.link_image_to_user(user['id'], image_id)
            self.logger.info(f"Usuario actualizado: {username} con parámetros: {kwargs}")
            return result
        except sqlite3.Error as e:
            self.logger.error(f"Error al actualizar usuario: {e}")
            raise ValueError(f"Error al actualizar usuario: {e}")

    def delete_user(self, username: str) -> bool:
        query = """UPDATE users SET is_deleted = 1 WHERE username = ?"""
        try:
            self.logger.info(f"Eliminando usuario: {username}")
            return self.execute_query(query, (username,))
        except sqlite3.Error as e:
            self.logger.error(f"Error al eliminar usuario: {e}")
            raise ValueError(f"Error al eliminar usuario: {e}")

    def execute_query(self, query: str, params: tuple = (), return_id: bool = False) -> List[dict]:
        try:
            cursor = self.connection.cursor()
            cursor.execute(query, params)
            self.connection.commit()
            if return_id:
                return cursor.lastrowid
            if query.strip().startswith("SELECT") or query.strip().startswith("PRAGMA"):
                return [dict(row) for row in cursor.fetchall()]
            return True
        except sqlite3.Error as e:
            self.logger.error(f"Error executing query: {e}")
            self.connection.rollback()
            raise ValueError(f"Error executing query: {e}")
        finally:
            cursor.close()

    def get_users_by_role(self, role: str) -> List[dict]:
        query = """SELECT * FROM users WHERE role = ? AND is_deleted = 0"""
        try:
            result = self.execute_query(query, (role,))
            users = [dict(row) for row in result]
            for user in users:
                if user['profile_photo']:
                    user['profile_photo'] = base64.b64encode(user['profile_photo']).decode('utf-8')
                if user['created_at']:
                    user['created_at'] = datetime.datetime.strptime(user['created_at'], '%Y-%m-%d %H:%M:%S')
            return users
        except sqlite3.Error as e:
            self.logger.error(f"Error al obtener usuarios por rol: {e}")
            raise ValueError(f"Error al obtener usuarios por rol: {e}")

    def update_user_status(self, username: str, is_active: bool) -> bool:
        query = """UPDATE users SET is_active = ? WHERE username = ?"""
        try:
            self.logger.info(f"Actualizando estado de usuario: {username} a {is_active}")
            return self.execute_query(query, (is_active, username))
        except sqlite3.Error as e:
            self.logger.error(f"Error al actualizar estado de usuario: {e}")
            raise ValueError(f"Error al actualizar estado de usuario: {e}")

    def user_exists(self, username: str) -> bool:
        query = """SELECT 1 FROM users WHERE username = ? AND is_deleted = 0"""
        try:
            result = self.execute_query(query, (username,))
            return bool(result)
        except sqlite3.Error as e:
            self.logger.error(f"Error al verificar existencia de usuario: {e}")
            raise ValueError(f"Error al verificar existencia de usuario: {e}")

    def get_inactive_users(self, days: int) -> List[dict]:
        query = """SELECT * FROM users WHERE last_login < DATE('now', ? || ' days') AND is_deleted = 0"""
        try:
            result = self.execute_query(query, (f"-{days}",))
            users = [dict(row) for row in result]
            for user in users:
                if user['profile_photo']:
                    user['profile_photo'] = base64.b64encode(user['profile_photo']).decode('utf-8')
                if user['created_at']:
                    user['created_at'] = datetime.datetime.strptime(user['created_at'], '%Y-%m-%d %H:%M:%S')
            return users
        except sqlite3.Error as e:
            self.logger.error(f"Error al obtener usuarios inactivos: {e}")
            raise ValueError(f"Error al obtener usuarios inactivos: {e}")

    def count_users(self) -> int:
        query = """SELECT COUNT(*) FROM users WHERE is_deleted = 0"""
        try:
            result = self.execute_query(query)
            return result[0]['COUNT(*)'] if result else 0
        except sqlite3.Error as e:
            self.logger.error(f"Error al contar usuarios: {e}")
            raise ValueError(f"Error al contar usuarios: {e}")

    def begin_transaction(self):
        self.connection.isolation_level = None
        self.connection.execute('BEGIN')

    def commit_transaction(self):
        self.connection.commit()

    def rollback_transaction(self):
        self.connection.rollback()

    def encode_image(self, image: Image.Image) -> bytes:
        with BytesIO() as buffer:
            image.save(buffer, format="PNG")
            return buffer.getvalue()

    def decode_image(self, image_data: bytes) -> Image.Image:
        return Image.open(BytesIO(image_data))

    def get_all_visits(self) -> List[dict]:
        query = "SELECT * FROM visits WHERE is_deleted = 0"
        try:
            self.logger.info("Obteniendo todas las visitas")
            visits = self.execute_query(query)
            visits_list = [dict(row) for row in visits]
            for visit in visits_list:
                if visit['visit_date']:
                    visit['visit_date'] = datetime.datetime.strptime(visit['visit_date'], '%Y-%m-%d %H:%M:%S')
                if visit['checkin_time']:
                    visit['checkin_time'] = datetime.datetime.strptime(visit['checkin_time'], '%Y-%m-%d %H:%M:%S')
                if visit['checkout_time']:
                    visit['checkout_time'] = datetime.datetime.strptime(visit['checkout_time'], '%Y-%m-%d %H:%M:%S')
                if visit['visitor_photo']:
                    visit['visitor_photo'] = base64.b64encode(visit['visitor_photo']).decode('utf-8')
            return visits_list
        except sqlite3.Error as e:
            self.logger.error(f"Error al obtener todas las visitas: {e}")
            raise ValueError(f"Error al obtener todas las visitas: {e}")

    def add_image(self, image: Image.Image) -> int:
        query = """INSERT INTO images (image) VALUES (?)"""
        image_data = self.encode_image(image)
        self.logger.info("Agregando imagen a la base de datos")
        try:
            return self.execute_query(query, (image_data,), return_id=True)
        except sqlite3.Error as e:
            self.logger.error(f"Error al agregar imagen: {e}")
            raise ValueError(f"Error al agregar imagen: {e}")

    def link_image_to_user(self, user_id: str, image_id: int):
        query = """INSERT INTO user_images (user_id, image_id) VALUES (?, ?)"""
        self.logger.info(f"Relacionando imagen {image_id} con usuario {user_id}")
        try:
            self.execute_query(query, (user_id, image_id))
        except sqlite3.Error as e:
            self.logger.error(f"Error al relacionar imagen con usuario: {e}")
            raise ValueError(f"Error al relacionar imagen con usuario: {e}")

    def link_image_to_visit(self, visit_id: str, image_id: int):
        query = """INSERT INTO visit_images (visit_id, image_id) VALUES (?, ?)"""
        self.logger.info(f"Relacionando imagen {image_id} con visita {visit_id}")
        try:
            self.execute_query(query, (visit_id, image_id))
        except sqlite3.Error as e:
            self.logger.error(f"Error al relacionar imagen con visita: {e}")
            raise ValueError(f"Error al relacionar imagen con visita: {e}")

    def get_images_for_user(self, user_id: str) -> List[Image.Image]:
        query = """
        SELECT i.image
        FROM images i
        JOIN user_images ui ON i.id = ui.image_id
        WHERE ui.user_id = ?
        """
        self.logger.info(f"Obteniendo imágenes para el usuario {user_id}")
        try:
            result = self.execute_query(query, (user_id,))
            return [self.decode_image(row['image']) for row in result]
        except sqlite3.Error as e:
            self.logger.error(f"Error al obtener imágenes para el usuario: {e}")
            raise ValueError(f"Error al obtener imágenes para el usuario: {e}")

    def get_images_for_visit(self, visit_id: str) -> List[Image.Image]:
        query = """
        SELECT i.image
        FROM images i
        JOIN visit_images vi ON i.id = vi.image_id
        WHERE vi.visit_id = ?
        """
        self.logger.info(f"Obteniendo imágenes para la visita {visit_id}")
        try:
            result = self.execute_query(query, (visit_id,))
            return [self.decode_image(row['image']) for row in result]
        except sqlite3.Error as e:
            self.logger.error(f"Error al obtener imágenes para la visita: {e}")
            raise ValueError(f"Error al obtener imágenes para la visita: {e}")