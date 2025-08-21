# models/visitor.py
from typing import Optional, List

class Visitor:
    def __init__(
        self,
        id: Optional[str] = None,
        nombre: str = "",
        rut: str = "",
        visited_username: Optional[str] = None,
        visit_reason: Optional[str] = None,
        face_encoding: Optional[List[float]] = None,
        profile_photo: Optional[str] = None,
        created_at: Optional[str] = None,
        duration: float = 0.0
    ):
        self.id = id
        self.nombre = nombre
        self.rut = rut
        self.visited_username = visited_username
        self.visit_reason = visit_reason
        self.face_encoding = face_encoding
        self.profile_photo = profile_photo
        self.created_at = created_at
        self.duration = duration