# models/user.py
from typing import Optional

class User:
    def __init__(
        self,
        username: str,
        password: str,
        rut: str,
        role: str,
        profile_photo: Optional[str] = None,
        is_active: bool = True
    ):
        self.username = username
        self.password = password
        self.rut = rut
        self.role = role
        self.profile_photo = profile_photo
        self.is_active = is_active