import flet as ft
from typing import Callable, Optional
from services.visitor_service import VisitorService
from services.user_service import UserService
import os
import base64
import logging
import re
from PIL import Image
from io import BytesIO
from utils.config_manager import ConfigManager

# Configure logging
logging.basicConfig(level=logging.DEBUG, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

# Validation functions (unchanged)
def validate_username(username: str) -> tuple[bool, str]:
    if not username:
        return False, "El nombre de usuario es requerido"
    if len(username) < 3:
        return False, "El nombre de usuario debe tener al menos 3 caracteres"
    if not re.match("^[a-zA-Z0-9_]+$", username):
        return False, "El nombre de usuario solo puede contener letras, números y guiones bajos"
    return True, ""

def validate_password(password: str) -> tuple[bool, str]:
    if not password:
        return False, "La contraseña es requerida"
    if len(password) < 6:
        return False, "La contraseña debe tener al menos 6 caracteres"
    if not any(c.isupper() for c in password):
        return False, "La contraseña debe contener al menos una letra mayúscula"
    return True, ""

def validador_rut(rut: str) -> bool:
    rut = rut.replace(".", "").replace("-", "").upper()
    if len(rut) < 2:
        return False
    dv = rut[-1]
    cuerpo = rut[:-1][::-1]
    factores = [2, 3, 4, 5, 6, 7]
    productos = [int(cuerpo[i]) * factores[i % 6] for i in range(len(cuerpo))]
    suma = sum(productos)
    resto = suma % 11
    verificador = 11 - resto
    if verificador == 11:
        dv_calculado = "0"
    elif verificador == 10:
        dv_calculado = "K"
    else:
        dv_calculado = str(verificador)
    return dv == dv_calculado

def validar_rut_para_app(rut: str) -> tuple[bool, str]:
    if not rut:
        return False, "El RUT es requerido."
    if not validador_rut(rut):
        return False, "RUT inválido: dígito verificador incorrecto."
    return True, ""

class RegistrationDialog:
    def __init__(
        self,
        on_register: Callable,
        on_cancel: Callable,
        on_update: Callable,
        visitor_service: VisitorService,
        user_service: UserService,
        page: ft.Page,
        captured_image: Optional[str] = None
    ):
        self.on_register = on_register
        self.on_cancel = on_cancel
        self.on_update = on_update
        self.visitor_service = visitor_service
        self.user_service = user_service
        self.page = page
        self.captured_image = captured_image
        self.selected_record = None

        # Campos de entrada con estilos mejorados
        self.type_dropdown = ft.Dropdown(
            label="Tipo de registro",
            options=[
                ft.dropdown.Option("visitor", "Visitante"),
                ft.dropdown.Option("user", "Usuario")
            ],
            on_change=self.handle_type_change,
            width=300,
            bgcolor=ft.colors.WHITE,
            border_color=ft.colors.BLUE_600,
            focused_border_color=ft.colors.BLUE_800
        )
        self.name_field = ft.TextField(
            label="Nombre",
            autofocus=True,
            width=300,
            bgcolor=ft.colors.WHITE,
            border_color=ft.colors.BLUE_600,
            focused_border_color=ft.colors.BLUE_800,
            on_change=self.clear_error
        )
        self.password_field = ft.TextField(
            label="Contraseña",
            password=True,
            visible=False,
            width=300,
            bgcolor=ft.colors.WHITE,
            border_color=ft.colors.BLUE_600,
            focused_border_color=ft.colors.BLUE_800,
            on_change=self.clear_error
        )
        self.rut_field = ft.TextField(
            label="RUT",
            width=300,
            bgcolor=ft.colors.WHITE,
            border_color=ft.colors.BLUE_600,
            focused_border_color=ft.colors.BLUE_800,
            on_change=self.clear_error
        )
        self.visited_user_dropdown = ft.Dropdown(
            label="Usuario a visitar (opcional)",
            visible=False,
            width=300,
            bgcolor=ft.colors.WHITE,
            border_color=ft.colors.BLUE_600,
            focused_border_color=ft.colors.BLUE_800
        )
        self.reason_field = ft.TextField(
            label="Motivo de la visita",
            multiline=True,
            visible=False,
            width=300,
            height=100,
            bgcolor=ft.colors.WHITE,
            border_color=ft.colors.BLUE_600,
            focused_border_color=ft.colors.BLUE_800,
            on_change=self.clear_error
        )
        self.profile_photo_display = ft.Image(
            src="/default_profile.png",
            width=200,
            height=200,
            visible=False,
            fit=ft.ImageFit.COVER,
            border_radius=8
        )
        self.message_label = ft.Text(value="", visible=False, color=ft.colors.RED_600, size=14)

        # Lista para visualizar registros
        self.record_list = ft.ListView(expand=True, spacing=10, padding=10)

        if self.captured_image:
            self.profile_photo_display.src = self.captured_image
            self.profile_photo_display.visible = True

        self.load_users()
        self.refresh_records()

    def load_users(self):
        users = self.user_service.get_all_users()
        self.visited_user_dropdown.options = [
            ft.dropdown.Option(user['username'], user['username']) for user in users
        ]
        self.page.update()

    def refresh_records(self):
        self.record_list.controls.clear()
        users = self.user_service.get_all_users()
        visitors = self.visitor_service.get_all_visits()
        for user in users:
            self.record_list.controls.append(
                ft.ListTile(
                    title=ft.Text(f"Usuario: {user['username']} - RUT: {user['rut']}"),
                    subtitle=ft.Text(f"Rol: {user['role']}, Estado: {'Activo' if user.get('is_active', True) else 'Inactivo'}"),
                    on_click=lambda e, u=user: self.select_record(u, "user"),
                    leading=ft.Icon(ft.icons.PERSON),
                    bgcolor=ft.colors.BLUE_50,
                    border_radius=8
                )
            )
        for visitor in visitors:
            self.record_list.controls.append(
                ft.ListTile(
                    title=ft.Text(f"Visitante: {visitor['visitor_name']} - RUT: {visitor['rut']}"),
                    subtitle=ft.Text(f"Visitado: {visitor.get('visited_username', 'N/A')}, Razón: {visitor.get('visit_reason', 'N/A')}"),
                    on_click=lambda e, v=visitor: self.select_record(v, "visitor"),
                    leading=ft.Icon(ft.icons.PERSON_OUTLINE),
                    bgcolor=ft.colors.BLUE_50,
                    border_radius=8
                )
            )
        self.page.update()

    def handle_type_change(self, e):
        is_visitor = self.type_dropdown.value == "visitor"
        self.visited_user_dropdown.visible = is_visitor
        self.reason_field.visible = is_visitor
        self.password_field.visible = not is_visitor
        self.profile_photo_display.visible = not is_visitor
        self.clear_error(None)
        self.page.update()

    def clear_error(self, e):
        self.message_label.visible = False
        self.name_field.border_color = ft.colors.BLUE_600
        self.password_field.border_color = ft.colors.BLUE_600
        self.rut_field.border_color = ft.colors.BLUE_600
        self.page.update()

    def validate(self) -> bool:
        if not self.name_field.value or not self.rut_field.value:
            self.show_message("Por favor, complete todos los campos requeridos.")
            return False
        if self.type_dropdown.value == "visitor" and not self.reason_field.value:
            self.show_message("El motivo de la visita es requerido.")
            return False
        if self.type_dropdown.value == "user" and not self.password_field.value:
            self.show_message("La contraseña es requerida para usuarios.")
            return False
        return True

    def process_captured_image(self) -> Optional[str]:
        if not self.captured_image:
            return None
        try:
            if os.path.exists(self.captured_image):
                with Image.open(self.captured_image) as img:
                    img = img.resize((200, 200))  # Optimización de tamaño
                    buffer = BytesIO()
                    img.save(buffer, format="PNG")
                    return base64.b64encode(buffer.getvalue()).decode('utf-8')
            else:
                base64.b64decode(self.captured_image)
                return self.captured_image
        except Exception as e:
            logger.error(f"Error procesando imagen capturada: {e}")
            self.show_message("Error procesando la imagen capturada.")
            return None

    def select_record(self, record, record_type):
        self.type_dropdown.value = record_type
        self.handle_type_change(None)
        self.name_field.value = record['username'] if record_type == "user" else record['visitor_name']
        self.rut_field.value = record['rut']
        if record_type == "user":
            self.password_field.value = ""  # Resetear al editar
            self.profile_photo_display.src = record.get('profile_photo', '/default_profile.png')
            self.profile_photo_display.visible = True
        elif record_type == "visitor":
            self.visited_user_dropdown.value = record.get('visited_username')
            self.reason_field.value = record.get('visit_reason', '')
        self.selected_record = record
        self.page.update()

    def handle_submit(self, e):
        if not self.validate():
            return

        is_valid_username, username_error = validate_username(self.name_field.value)
        if not is_valid_username:
            self.show_message(username_error)
            self.name_field.border_color = ft.colors.RED_600
            self.page.update()
            return

        is_valid_rut, rut_error = validar_rut_para_app(self.rut_field.value)
        if not is_valid_rut:
            self.rut_field.border_color = ft.colors.RED_600
            self.show_message(rut_error)
            self.page.update()
            return

        is_valid_password, password_error = validate_password(self.password_field.value) if self.type_dropdown.value == "user" else (True, "")
        if not is_valid_password:
            self.show_message(password_error)
            self.password_field.border_color = ft.colors.RED_600
            self.page.update()
            return

        img_base64 = self.process_captured_image()
        if self.type_dropdown.value == "user" and not img_base64:
            self.show_message("Se requiere una foto para registrar un usuario.")
            self.page.update()
            return

        try:
            if self.type_dropdown.value == "visitor":
                success = self.visitor_service.register_visitor(
                    name=self.name_field.value,
                    rut=self.rut_field.value,
                    visited_user=self.visited_user_dropdown.value if self.visited_user_dropdown.value else None,
                    reason=self.reason_field.value,
                    visitor_photo=img_base64
                )
            else:  # user
                success = self.user_service.create_user(
                    username=self.name_field.value,
                    password=self.password_field.value,
                    rut=self.rut_field.value,
                    role="regular",
                    profile_photo=img_base64
                )

            if success:
                self.on_register()
                self.show_message("Registro exitoso", color=ft.colors.GREEN_600)
                self.refresh_records()
                self.on_update()
                self.reset_fields()
            else:
                self.show_message("Error al crear registro")
            self.page.update()
        except Exception as e:
            self.show_error_dialog(f"Error al crear registro: {e}")

    def handle_update(self, e):
        if not self.validate() or not self.selected_record:
            self.show_message("Seleccione un registro y complete los campos requeridos.")
            self.page.update()
            return

        is_valid_username, username_error = validate_username(self.name_field.value)
        if not is_valid_username:
            self.show_message(username_error)
            self.name_field.border_color = ft.colors.RED_600
            self.page.update()
            return

        is_valid_rut, rut_error = validar_rut_para_app(self.rut_field.value)
        if not is_valid_rut:
            self.rut_field.border_color = ft.colors.RED_600
            self.show_message(rut_error)
            self.page.update()
            return

        is_valid_password, password_error = validate_password(self.password_field.value) if self.type_dropdown.value == "user" and self.password_field.value else (True, "")
        if not is_valid_password:
            self.show_message(password_error)
            self.password_field.border_color = ft.colors.RED_600
            self.page.update()
            return

        img_base64 = self.process_captured_image() if self.captured_image else None
        try:
            if self.type_dropdown.value == "visitor":
                success = self.visitor_service.update_visitor(
                    visit_id=self.selected_record.get('id'),
                    name=self.name_field.value,
                    rut=self.rut_field.value,
                    visited_user=self.visited_user_dropdown.value if self.visited_user_dropdown.value else None,
                    reason=self.reason_field.value,
                    visitor_photo=img_base64
                )
            else:  # user
                success = self.user_service.update_user(
                    username=self.name_field.value,
                    password=self.password_field.value if self.password_field.value else None,
                    rut=self.rut_field.value,
                    role="regular",
                    profile_photo=img_base64 if img_base64 else None
                )

            if success:
                self.show_message("Actualización exitosa", color=ft.colors.GREEN_600)
                self.refresh_records()
                self.on_update()
                self.reset_fields()
            else:
                self.show_message("Error al actualizar registro")
            self.page.update()
        except Exception as e:
            self.show_error_dialog(f"Error al actualizar registro: {e}")

    def handle_delete(self, e):
        if not self.selected_record:
            self.show_message("Seleccione un registro para eliminar.")
            self.page.update()
            return
        try:
            if self.type_dropdown.value == "visitor":
                self.visitor_service.delete_visitor(self.selected_record.get('id'))
            else:  # user
                self.user_service.delete_user(self.name_field.value)
            self.show_message("Eliminación exitosa", color=ft.colors.GREEN_600)
            self.refresh_records()
            self.on_update()
            self.reset_fields()
            self.page.update()
        except Exception as e:
            self.show_error_dialog(f"Error al eliminar registro: {e}")

    def reset_fields(self):
        self.name_field.value = ""
        self.password_field.value = ""
        self.rut_field.value = ""
        self.visited_user_dropdown.value = None
        self.reason_field.value = ""
        self.profile_photo_display.src = "/default_profile.png"
        self.profile_photo_display.visible = False
        self.selected_record = None
        self.clear_error(None)
        self.page.update()

    def show_message(self, message: str, color: str = ft.colors.RED_600):
        self.message_label.value = message
        self.message_label.color = color
        self.message_label.visible = True
        self.page.update()

    def show_error_dialog(self, error_message: str):
        dialog = ft.AlertDialog(
            title=ft.Text("Error"),
            content=ft.Text(error_message),
            actions=[
                ft.TextButton("Cerrar", on_click=lambda e: self.close_dialog())
            ]
        )
        self.page.dialog = dialog
        dialog.open = True
        self.page.update()

    def close_dialog(self):
        self.page.dialog.open = False
        self.page.update()

    def build(self):
        return ft.AlertDialog(
            title=ft.Text("Registro", size=20, weight=ft.FontWeight.BOLD, color=ft.colors.BLUE_800),
            content=ft.Container(
                content=ft.Column(
                    [
                        self.type_dropdown,
                        self.name_field,
                        self.password_field,
                        self.rut_field,
                        self.visited_user_dropdown,
                        self.reason_field,
                        ft.Container(self.profile_photo_display, alignment=ft.alignment.center),
                        self.message_label,
                        ft.Row(
                            [
                                ft.ElevatedButton(
                                    "Registrar",
                                    on_click=self.handle_submit,
                                    bgcolor=ft.colors.BLUE_600,
                                    color=ft.colors.WHITE
                                ),
                                ft.ElevatedButton(
                                    "Actualizar",
                                    on_click=self.handle_update,
                                    bgcolor=ft.colors.GREEN_600,
                                    color=ft.colors.WHITE
                                ),
                                ft.ElevatedButton(
                                    "Eliminar",
                                    on_click=self.handle_delete,
                                    bgcolor=ft.colors.RED_600,
                                    color=ft.colors.WHITE
                                ),
                                ft.OutlinedButton(
                                    "Cancelar",
                                    on_click=lambda _: self.on_cancel(),
                                    border_color=ft.colors.BLUE_600
                                )
                            ],
                            alignment=ft.MainAxisAlignment.CENTER,
                            spacing=10
                        ),
                        ft.Text("Registros", size=18, weight=ft.FontWeight.BOLD, color=ft.colors.BLUE_800),
                        ft.Container(
                            self.record_list,
                            height=200,
                            border=ft.border.all(1, ft.colors.BLUE_200),
                            border_radius=8,
                            bgcolor=ft.colors.WHITE
                        )
                    ],
                    scroll="auto",  # Compatible with Flet 0.27.0
                    spacing=15,
                    width=350
                ),
                padding=20,
                bgcolor=ft.colors.GREY_100
            ),
            actions_alignment="end"
        )