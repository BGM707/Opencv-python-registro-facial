import flet as ft
import os
import logging
from services.user_service import UserService
from services.visitor_service import VisitorService
from utils.validators import validate_username, validate_password, validate_role, validate_rut
from datetime import datetime
import base64
from models.Persona import Persona
from views.registration_dialog import RegistrationDialog

# Configuración de logging
logging.basicConfig(level=logging.DEBUG, format="%(asctime)s - %(levelname)s - %(message)s")

class UserManagementView:
    def __init__(self, page: ft.Page, user_service: UserService, visitor_service: VisitorService):
        self.page = page
        self.user_service = user_service
        self.visitor_service = visitor_service
        self.logger = logging.getLogger(__name__)
        self.page.on_resize = self.on_window_resize
        self.setup_ui()
        self.users_table = None
        self.visits_table = None

    def setup_ui(self):
        """Configura la interfaz de usuario con tamaños responsivos."""
        window_width = self.page.window.width if self.page.window.width else 600
        self.table_width = window_width * 0.9

        self.users_table = ft.DataTable(
            columns=[
                ft.DataColumn(ft.Text("Foto", weight=ft.FontWeight.BOLD, color=ft.colors.PRIMARY)),
                ft.DataColumn(ft.Text("Nombre", weight=ft.FontWeight.BOLD, color=ft.colors.PRIMARY)),
                ft.DataColumn(ft.Text("RUT", weight=ft.FontWeight.BOLD, color=ft.colors.PRIMARY)),
                ft.DataColumn(ft.Text("Rol", weight=ft.FontWeight.BOLD, color=ft.colors.PRIMARY)),
                ft.DataColumn(ft.Text("Estado", weight=ft.FontWeight.BOLD, color=ft.colors.PRIMARY)),
                ft.DataColumn(ft.Text("Acciones", weight=ft.FontWeight.BOLD, color=ft.colors.PRIMARY)),
            ],
            rows=[],
            border=ft.border.all(1, ft.colors.OUTLINE),
            border_radius=12,
            data_row_max_height=60,
            heading_row_color=ft.colors.SURFACE_VARIANT,
            heading_row_height=50,
            show_bottom_border=True,
            width=self.table_width
        )

        self.visits_table = ft.DataTable(
            columns=[
                ft.DataColumn(ft.Text("Foto", weight=ft.FontWeight.BOLD, color=ft.colors.PRIMARY)),
                ft.DataColumn(ft.Text("Visitante", weight=ft.FontWeight.BOLD, color=ft.colors.PRIMARY)),
                ft.DataColumn(ft.Text("RUT", weight=ft.FontWeight.BOLD, color=ft.colors.PRIMARY)),
                ft.DataColumn(ft.Text("Usuario Visitado", weight=ft.FontWeight.BOLD, color=ft.colors.PRIMARY)),
                ft.DataColumn(ft.Text("Razón", weight=ft.FontWeight.BOLD, color=ft.colors.PRIMARY)),
                ft.DataColumn(ft.Text("Fecha", weight=ft.FontWeight.BOLD, color=ft.colors.PRIMARY)),
                ft.DataColumn(ft.Text("Duración", weight=ft.FontWeight.BOLD, color=ft.colors.PRIMARY)),
                ft.DataColumn(ft.Text("Acciones", weight=ft.FontWeight.BOLD, color=ft.colors.PRIMARY)),
            ],
            rows=[],
            border=ft.border.all(1, ft.colors.OUTLINE),
            border_radius=12,
            data_row_max_height=60,
            heading_row_color=ft.colors.SURFACE_VARIANT,
            heading_row_height=50,
            show_bottom_border=True,
            width=self.table_width
        )

    def create_icon_button(self, icon, tooltip, on_click, color=None):
        return ft.IconButton(
            icon=icon,
            tooltip=tooltip,
            on_click=on_click,
            icon_color=color or ft.colors.PRIMARY,
            style=ft.ButtonStyle(shape=ft.CircleBorder()),
        )

    def create_status_chip(self, status, is_active):
        color = ft.colors.GREEN_600 if is_active else ft.colors.RED_600
        bgcolor = ft.colors.GREEN_50 if is_active else ft.colors.RED_50
        return ft.Container(
            content=ft.Text(status, color=color, weight=ft.FontWeight.BOLD, size=12),
            bgcolor=bgcolor,
            padding=ft.padding.symmetric(horizontal=12, vertical=6),
            border_radius=16,
            border=ft.border.all(1, color),
        )

    def validate_photo(self, file_path):
        if not file_path:
            return False, "No se seleccionó ninguna foto."
        valid_extensions = ['.png', '.jpg', '.jpeg']
        file_size = os.path.getsize(file_path) / (1024 * 1024)  # Size in MB
        file_ext = os.path.splitext(file_path)[1].lower()
        if file_ext not in valid_extensions:
            self.logger.error("Solo se permiten imágenes PNG, JPG o JPEG.")
            return False, "Solo se permiten imágenes PNG, JPG o JPEG."
        if file_size > 5:
            self.logger.error("La imagen no debe exceder los 5MB.")
            return False, "La imagen no debe exceder los 5MB."
        return True, ""

    def update_photo_preview(self, e: ft.FilePickerResultEvent, preview_container: ft.Container):
        if e.files and e.files[0]:
            is_valid, error = self.validate_photo(e.files[0].path)
            if not is_valid:
                self.page.snack_bar = ft.SnackBar(content=ft.Text(error), bgcolor=ft.colors.RED_400)
                self.page.snack_bar.open = True
                self.page.update()
                return
            self.selected_photo = e.files[0].path
            with open(self.selected_photo, 'rb') as img_file:
                img_data = base64.b64encode(img_file.read()).decode('utf-8')
                preview_container.content.src = f"data:image/{os.path.splitext(self.selected_photo)[1].lstrip('.').lower()};base64,{img_data}"
                preview_container.update()

    def refresh_users_table(self):
        if not self.users_table:
            return
        self.users_table.rows.clear()
        try:
            users = self.user_service.get_all_users()
            for user in users:
                user_photo = ft.Container(
                    content=ft.Image(
                        src=user.get('profile_photo', '/default_profile.png'),
                        width=40,
                        height=40,
                        fit=ft.ImageFit.COVER,
                        border_radius=20,
                    ),
                    border=ft.border.all(1, ft.colors.OUTLINE),
                    border_radius=20,
                    alignment=ft.alignment.center
                )
                status = "Activo" if user.get('is_active', True) else "Inactivo"
                self.users_table.rows.append(
                    ft.DataRow(
                        cells=[
                            ft.DataCell(user_photo),
                            ft.DataCell(ft.Text(user['username'], weight=ft.FontWeight.BOLD)),
                            ft.DataCell(ft.Text(user.get('rut', ''), color=ft.colors.SECONDARY)),
                            ft.DataCell(ft.Text(user.get('role', '').upper(), color=ft.colors.PRIMARY)),
                            ft.DataCell(self.create_status_chip(status, user.get('is_active', True))),
                            ft.DataCell(
                                ft.Row(
                                    controls=[
                                        self.create_icon_button(
                                            ft.icons.EDIT_OUTLINED,
                                            "Editar",
                                            lambda e, u=user: self.show_edit_user_dialog(u),
                                            color=ft.colors.BLUE_600,
                                        ),
                                        self.create_icon_button(
                                            ft.icons.DELETE_OUTLINE,
                                            "Eliminar",
                                            lambda e, u=user: self.show_delete_user_dialog(u),
                                            color=ft.colors.RED_600,
                                        ),
                                    ],
                                    spacing=8,
                                )
                            ),
                        ]
                    )
                )
            self.logger.info(f"Tabla de usuarios actualizada con {len(users)} registros")
            if self.page.views:
                self.users_table.update()
        except ValueError as ve:
            self.logger.error(f"Error al actualizar tabla de usuarios: {ve}")
            self.page.snack_bar = ft.SnackBar(content=ft.Text(f"Error al cargar usuarios: {str(ve)}"), bgcolor=ft.colors.RED_400)
            self.page.snack_bar.open = True
            self.page.update()
        except Exception as e:
            self.logger.error(f"Error inesperado al actualizar tabla de usuarios: {e}")
            self.page.snack_bar = ft.SnackBar(content=ft.Text(f"Error inesperado: {str(e)}"), bgcolor=ft.colors.RED_400)
            self.page.snack_bar.open = True
            self.page.update()

    def refresh_visits_table(self):
        if not self.visits_table:
            return
        self.visits_table.rows.clear()
        try:
            visits = self.visitor_service.get_all_visits()
            for visit in visits:
                visit_photo = ft.Container(
                    content=ft.Image(
                        src=visit.get('visitor_photo', '/default_profile.png'),
                        width=40,
                        height=40,
                        fit=ft.ImageFit.COVER,
                        border_radius=20,
                    ),
                    border=ft.border.all(1, ft.colors.OUTLINE),
                    border_radius=20,
                    alignment=ft.alignment.center
                )
                visited_user = visit.get('visited_username', 'Visita General')
                duration = visit.get('duration', 0) or 0
                self.visits_table.rows.append(
                    ft.DataRow(
                        cells=[
                            ft.DataCell(visit_photo),
                            ft.DataCell(ft.Text(visit.get('visitor_name', ''), weight=ft.FontWeight.BOLD)),
                            ft.DataCell(ft.Text(visit.get('rut', ''), color=ft.colors.SECONDARY)),
                            ft.DataCell(ft.Text(visited_user, color=ft.colors.PRIMARY)),
                            ft.DataCell(ft.Text(visit.get('visit_reason', 'Sin motivo'), color=ft.colors.SECONDARY)),
                            ft.DataCell(ft.Text(datetime.fromisoformat(visit.get('created_at', datetime.now().isoformat())).strftime("%Y-%m-%d %H:%M"))),
                            ft.DataCell(ft.Text(f"{duration}s", color=ft.colors.ORANGE_600)),
                            ft.DataCell(
                                ft.Row(
                                    controls=[
                                        self.create_icon_button(
                                            ft.icons.EDIT_OUTLINED,
                                            "Editar",
                                            lambda e, v=visit: self.show_edit_visit_dialog(v),
                                            color=ft.colors.BLUE_600,
                                        ),
                                        self.create_icon_button(
                                            ft.icons.DELETE_OUTLINE,
                                            "Eliminar",
                                            lambda e, v=visit: self.show_delete_visit_dialog(v),
                                            color=ft.colors.RED_600,
                                        ),
                                    ],
                                    spacing=8,
                                )
                            ),
                        ]
                    )
                )
            self.logger.info(f"Tabla de visitas actualizada con {len(visits)} registros")
            if self.page.views:
                self.visits_table.update()
        except ValueError as ve:
            self.logger.error(f"Error al actualizar tabla de visitas: {ve}")
            self.page.snack_bar = ft.SnackBar(content=ft.Text(f"Error al cargar visitas: {str(ve)}"), bgcolor=ft.colors.RED_400)
            self.page.snack_bar.open = True
            self.page.update()
        except Exception as e:
            self.logger.error(f"Error inesperado al actualizar tabla de visitas: {e}")
            self.page.snack_bar = ft.SnackBar(content=ft.Text(f"Error inesperado: {str(e)}"), bgcolor=ft.colors.RED_400)
            self.page.snack_bar.open = True
            self.page.update()

    def on_window_resize(self, e):
        self.setup_ui()
        self.page.views.clear()
        self.page.views.append(self.get_view())
        self.page.update()

    def show_create_user_dialog(self, e):
        window_width = self.page.window.width if self.page.window.width else 600
        dialog_width = min(window_width * 0.8, 400)
        username = ft.TextField(label="Nombre de usuario", border_radius=12)
        password = ft.TextField(label="Contraseña", password=True, can_reveal_password=True, border_radius=12)
        rut = ft.TextField(label="RUT", border_radius=12)
        role = ft.Dropdown(
            label="Rol",
            options=[
                ft.dropdown.Option("admin", "Administrador"),
                ft.dropdown.Option("guest", "Invitado"),
                ft.dropdown.Option("classifier", "Clasificador"),
            ],
            border_radius=12,
        )
        is_active = ft.Checkbox(label="Cuenta Activa", value=True)
        self.selected_photo = None
        photo_preview = ft.Container(
            content=ft.Image(src="/default_profile.png", width=100, height=100, fit=ft.ImageFit.COVER, border_radius=50),
            alignment=ft.alignment.center,
            width=100,
            height=100,
            border=ft.border.all(1, ft.colors.OUTLINE),
            border_radius=50
        )
        photo_picker = ft.FilePicker(on_result=lambda e: self.update_photo_preview(e, photo_preview))
        progress_ring = ft.ProgressRing(visible=False)

        def save_user(e):
            try:
                progress_ring.visible = True
                self.page.update()

                is_valid_username, username_error = validate_username(username.value)
                if not is_valid_username:
                    self.page.snack_bar = ft.SnackBar(content=ft.Text(username_error), bgcolor=ft.colors.RED_400)
                    self.page.snack_bar.open = True
                    self.page.update()
                    return

                is_valid_password, password_error = validate_password(password.value)
                if not is_valid_password:
                    self.page.snack_bar = ft.SnackBar(content=ft.Text(password_error), bgcolor=ft.colors.RED_400)
                    self.page.snack_bar.open = True
                    self.page.update()
                    return

                is_valid_rut, rut_error = validate_rut(rut.value)
                if not is_valid_rut:
                    self.page.snack_bar = ft.SnackBar(content=ft.Text(rut_error), bgcolor=ft.colors.RED_400)
                    self.page.snack_bar.open = True
                    self.page.update()
                    return

                if not role.value:
                    self.page.snack_bar = ft.SnackBar(content=ft.Text("El rol es obligatorio"), bgcolor=ft.colors.RED_400)
                    self.page.snack_bar.open = True
                    self.page.update()
                    return

                kwargs = {
                    'username': username.value,
                    'password': password.value,
                    'rut': rut.value,
                    'role': role.value,
                    'is_active': is_active.value
                }
                if self.selected_photo:
                    is_valid, error = self.validate_photo(self.selected_photo)
                    if not is_valid:
                        self.page.snack_bar = ft.SnackBar(content=ft.Text(error), bgcolor=ft.colors.RED_400)
                        self.page.snack_bar.open = True
                        self.page.update()
                        return
                    with open(self.selected_photo, 'rb') as img_file:
                        kwargs['profile_photo'] = base64.b64encode(img_file.read()).decode('utf-8')

                persona = Persona(rut=kwargs['rut'], name=kwargs['username'], photo=kwargs.get('profile_photo'))
                self.user_service.create_user(**kwargs)
                self.page.dialog.open = False
                self.refresh_users_table()
                self.page.snack_bar = ft.SnackBar(content=ft.Text("Usuario creado"), bgcolor=ft.colors.GREEN_400)
                self.page.snack_bar.open = True
            except ValueError as ve:
                self.logger.error(f"Error al crear usuario: {ve}")
                self.page.snack_bar = ft.SnackBar(content=ft.Text(f"Error: {str(ve)}"), bgcolor=ft.colors.RED_400)
                self.page.snack_bar.open = True
            except Exception as ex:
                self.logger.error(f"Error inesperado al crear usuario: {ex}")
                self.page.snack_bar = ft.SnackBar(content=ft.Text(f"Error inesperado: {str(ex)}"), bgcolor=ft.colors.RED_400)
                self.page.snack_bar.open = True
            finally:
                progress_ring.visible = False
                self.page.update()

        self.page.overlay.append(photo_picker)
        self.page.dialog = ft.AlertDialog(
            title=ft.Text("Crear Usuario"),
            content=ft.Column([
                username,
                password,
                rut,
                role,
                is_active,
                ft.ElevatedButton("Seleccionar Foto", on_click=lambda e: photo_picker.pick_files(allowed_extensions=['png', 'jpg', 'jpeg'])),
                photo_preview,
                progress_ring
            ], spacing=10, width=dialog_width),
            actions=[
                ft.TextButton("Cancelar", on_click=lambda e: setattr(self.page.dialog, 'open', False)),
                ft.ElevatedButton("Guardar", on_click=save_user),
            ],
            shape=ft.RoundedRectangleBorder(radius=12),
        )
        self.page.dialog.open = True
        self.page.update()

    def show_edit_user_dialog(self, user):
        window_width = self.page.window.width if self.page.window.width else 600
        dialog_width = min(window_width * 0.8, 400)
        username = ft.TextField(label="Nombre de usuario", value=user['username'], disabled=True, border_radius=12)
        password = ft.TextField(label="Nueva Contraseña (opcional)", password=True, can_reveal_password=True, border_radius=12)
        rut = ft.TextField(label="RUT", value=user.get('rut', ''), border_radius=12)
        role = ft.Dropdown(
            label="Rol",
            value=user.get('role'),
            options=[
                ft.dropdown.Option("admin", "Administrador"),
                ft.dropdown.Option("guest", "Invitado"),
                ft.dropdown.Option("classifier", "Clasificador"),
            ],
            border_radius=12,
        )
        is_active = ft.Checkbox(label="Cuenta Activa", value=user.get('is_active', True))
        self.selected_photo = None
        photo_preview = ft.Container(
            content=ft.Image(
                src=user.get('profile_photo', '/default_profile.png'),
                width=100,
                height=100,
                fit=ft.ImageFit.COVER,
                border_radius=50
            ),
            alignment=ft.alignment.center,
            width=100,
            height=100,
            border=ft.border.all(1, ft.colors.OUTLINE),
            border_radius=50
        )
        photo_picker = ft.FilePicker(on_result=lambda e: self.update_photo_preview(e, photo_preview))
        progress_ring = ft.ProgressRing(visible=False)

        def update_user(e):
            try:
                progress_ring.visible = True
                self.page.update()

                is_valid_rut, rut_error = validate_rut(rut.value)
                if not is_valid_rut:
                    self.page.snack_bar = ft.SnackBar(content=ft.Text(rut_error), bgcolor=ft.colors.RED_400)
                    self.page.snack_bar.open = True
                    self.page.update()
                    return

                if password.value and not validate_password(password.value)[0]:
                    self.page.snack_bar = ft.SnackBar(content=ft.Text(validate_password(password.value)[1]), bgcolor=ft.colors.RED_400)
                    self.page.snack_bar.open = True
                    self.page.update()
                    return

                if role.value and not validate_role(role.value)[0]:
                    self.page.snack_bar = ft.SnackBar(content=ft.Text(validate_role(role.value)[1]), bgcolor=ft.colors.RED_400)
                    self.page.snack_bar.open = True
                    self.page.update()
                    return

                kwargs = {'username': user['username'], 'rut': rut.value}
                if password.value:
                    kwargs['password'] = password.value
                if role.value:
                    kwargs['role'] = role.value
                if is_active.value is not None:
                    kwargs['is_active'] = is_active.value
                if self.selected_photo:
                    is_valid, error = self.validate_photo(self.selected_photo)
                    if not is_valid:
                        self.page.snack_bar = ft.SnackBar(content=ft.Text(error), bgcolor=ft.colors.RED_400)
                        self.page.snack_bar.open = True
                        self.page.update()
                        return
                    with open(self.selected_photo, 'rb') as img_file:
                        kwargs['profile_photo'] = base64.b64encode(img_file.read()).decode('utf-8')
                elif user.get('profile_photo'):
                    kwargs['profile_photo'] = user['profile_photo']

                persona = Persona(rut=kwargs['rut'], name=user['username'], photo=kwargs.get('profile_photo'))
                self.user_service.update_user(**kwargs)
                self.page.dialog.open = False
                self.refresh_users_table()
                self.page.snack_bar = ft.SnackBar(content=ft.Text("Usuario actualizado"), bgcolor=ft.colors.GREEN_400)
                self.page.snack_bar.open = True
            except ValueError as ve:
                self.logger.error(f"Error al actualizar usuario: {ve}")
                self.page.snack_bar = ft.SnackBar(content=ft.Text(f"Error: {str(ve)}"), bgcolor=ft.colors.RED_400)
                self.page.snack_bar.open = True
            except Exception as ex:
                self.logger.error(f"Error inesperado al actualizar usuario: {ex}")
                self.page.snack_bar = ft.SnackBar(content=ft.Text(f"Error inesperado: {str(ex)}"), bgcolor=ft.colors.RED_400)
                self.page.snack_bar.open = True
            finally:
                progress_ring.visible = False
                self.page.update()

        self.page.overlay.append(photo_picker)
        self.page.dialog = ft.AlertDialog(
            title=ft.Text("Editar Usuario"),
            content=ft.Column([
                username,
                password,
                rut,
                role,
                is_active,
                ft.ElevatedButton("Seleccionar Foto", on_click=lambda e: photo_picker.pick_files(allowed_extensions=['png', 'jpg', 'jpeg'])),
                photo_preview,
                progress_ring
            ], spacing=10, width=dialog_width),
            actions=[
                ft.TextButton("Cancelar", on_click=lambda e: setattr(self.page.dialog, 'open', False)),
                ft.ElevatedButton("Guardar", on_click=update_user),
            ],
            shape=ft.RoundedRectangleBorder(radius=12),
        )
        self.page.dialog.open = True
        self.page.update()

    def show_delete_user_dialog(self, user):
        def confirm_delete(e):
            try:
                self.user_service.delete_user(user['username'])
                self.page.dialog.open = False
                self.refresh_users_table()
                self.page.snack_bar = ft.SnackBar(content=ft.Text("Usuario eliminado"), bgcolor=ft.colors.GREEN_400)
                self.page.snack_bar.open = True
            except ValueError as ve:
                self.logger.error(f"Error al eliminar usuario: {ve}")
                self.page.snack_bar = ft.SnackBar(content=ft.Text(f"Error: {str(ve)}"), bgcolor=ft.colors.RED_400)
                self.page.snack_bar.open = True
            except Exception as ex:
                self.logger.error(f"Error inesperado al eliminar usuario: {ex}")
                self.page.snack_bar = ft.SnackBar(content=ft.Text(f"Error inesperado: {str(ex)}"), bgcolor=ft.colors.RED_400)
                self.page.snack_bar.open = True
            self.page.update()

        self.page.dialog = ft.AlertDialog(
            title=ft.Text("Eliminar Usuario"),
            content=ft.Text(f"¿Confirmar eliminación de {user['username']}?"),
            actions=[
                ft.TextButton("Cancelar", on_click=lambda e: setattr(self.page.dialog, 'open', False)),
                ft.ElevatedButton("Eliminar", on_click=confirm_delete, style=ft.ButtonStyle(bgcolor=ft.colors.RED_600, color=ft.colors.WHITE)),
            ],
            shape=ft.RoundedRectangleBorder(radius=12),
        )
        self.page.dialog.open = True
        self.page.update()

    def show_create_visit_dialog(self, e):
        window_width = self.page.window.width if self.page.window.width else 600
        dialog_width = min(window_width * 0.8, 400)
        name = ft.TextField(label="Nombre del Visitante", border_radius=12)
        rut = ft.TextField(label="RUT", border_radius=12)
        visited_user = ft.Dropdown(
            label="Usuario Visitado (opcional)",
            options=[ft.dropdown.Option(u['username'], u['username']) for u in self.user_service.get_all_users()],
            border_radius=12
        )
        reason = ft.TextField(label="Razón de la Visita", border_radius=12, multiline=True)
        self.selected_photo = None
        photo_preview = ft.Container(
            content=ft.Image(src="/default_profile.png", width=100, height=100, fit=ft.ImageFit.COVER, border_radius=50),
            alignment=ft.alignment.center,
            width=100,
            height=100,
            border=ft.border.all(1, ft.colors.OUTLINE),
            border_radius=50
        )
        photo_picker = ft.FilePicker(on_result=lambda e: self.update_photo_preview(e, photo_preview))
        progress_ring = ft.ProgressRing(visible=False)

        def save_visit(e):
            try:
                progress_ring.visible = True
                self.page.update()

                if not name.value:
                    self.page.snack_bar = ft.SnackBar(content=ft.Text("El nombre del visitante es obligatorio"), bgcolor=ft.colors.RED_400)
                    self.page.snack_bar.open = True
                    self.page.update()
                    return

                is_valid_rut, rut_error = validate_rut(rut.value)
                if not is_valid_rut:
                    self.page.snack_bar = ft.SnackBar(content=ft.Text(rut_error), bgcolor=ft.colors.RED_400)
                    self.page.snack_bar.open = True
                    self.page.update()
                    return

                if not reason.value:
                    self.page.snack_bar = ft.SnackBar(content=ft.Text("La razón de la visita es obligatoria"), bgcolor=ft.colors.RED_400)
                    self.page.snack_bar.open = True
                    self.page.update()
                    return

                kwargs = {
                    'name': name.value,
                    'rut': rut.value,
                    'visited_user': visited_user.value if visited_user.value else None,
                    'reason': reason.value
                }
                if self.selected_photo:
                    is_valid, error = self.validate_photo(self.selected_photo)
                    if not is_valid:
                        self.page.snack_bar = ft.SnackBar(content=ft.Text(error), bgcolor=ft.colors.RED_400)
                        self.page.snack_bar.open = True
                        self.page.update()
                        return
                    with open(self.selected_photo, 'rb') as img_file:
                        kwargs['visitor_photo'] = base64.b64encode(img_file.read()).decode('utf-8')

                persona = Persona(rut=kwargs['rut'], name=kwargs['name'], photo=kwargs.get('visitor_photo'))
                self.visitor_service.register_visitor(**kwargs)
                self.page.dialog.open = False
                self.refresh_visits_table()
                self.page.snack_bar = ft.SnackBar(content=ft.Text("Visita creada"), bgcolor=ft.colors.GREEN_400)
                self.page.snack_bar.open = True
            except ValueError as ve:
                self.logger.error(f"Error al crear visita: {ve}")
                self.page.snack_bar = ft.SnackBar(content=ft.Text(f"Error: {str(ve)}"), bgcolor=ft.colors.RED_400)
                self.page.snack_bar.open = True
            except Exception as ex:
                self.logger.error(f"Error inesperado al crear visita: {ex}")
                self.page.snack_bar = ft.SnackBar(content=ft.Text(f"Error inesperado: {str(ex)}"), bgcolor=ft.colors.RED_400)
                self.page.snack_bar.open = True
            finally:
                progress_ring.visible = False
                self.page.update()

        self.page.overlay.append(photo_picker)
        self.page.dialog = ft.AlertDialog(
            title=ft.Text("Crear Visita"),
            content=ft.Column([
                name,
                rut,
                visited_user,
                reason,
                ft.ElevatedButton("Seleccionar Foto", on_click=lambda e: photo_picker.pick_files(allowed_extensions=['png', 'jpg', 'jpeg'])),
                photo_preview,
                progress_ring
            ], spacing=10, width=dialog_width),
            actions=[
                ft.TextButton("Cancelar", on_click=lambda e: setattr(self.page.dialog, 'open', False)),
                ft.ElevatedButton("Guardar", on_click=save_visit),
            ],
            shape=ft.RoundedRectangleBorder(radius=12),
        )
        self.page.dialog.open = True
        self.page.update()

    def show_edit_visit_dialog(self, visit):
        window_width = self.page.window.width if self.page.window.width else 600
        dialog_width = min(window_width * 0.8, 400)
        name = ft.TextField(label="Nombre del Visitante", value=visit.get('visitor_name', ''), border_radius=12)
        rut = ft.TextField(label="RUT", value=visit.get('rut', ''), border_radius=12)
        visited_user = ft.Dropdown(
            label="Usuario Visitado (opcional)",
            value=visit.get('visited_username'),
            options=[ft.dropdown.Option(u['username'], u['username']) for u in self.user_service.get_all_users()],
            border_radius=12
        )
        reason = ft.TextField(label="Razón de la Visita", value=visit.get('visit_reason', ''), border_radius=12, multiline=True)
        self.selected_photo = None
        photo_preview = ft.Container(
            content=ft.Image(
                src=visit.get('visitor_photo', '/default_profile.png'),
                width=100,
                height=100,
                fit=ft.ImageFit.COVER,
                border_radius=50
            ),
            alignment=ft.alignment.center,
            width=100,
            height=100,
            border=ft.border.all(1, ft.colors.OUTLINE),
            border_radius=50
        )
        photo_picker = ft.FilePicker(on_result=lambda e: self.update_photo_preview(e, photo_preview))
        progress_ring = ft.ProgressRing(visible=False)

        def update_visit(e):
            try:
                progress_ring.visible = True
                self.page.update()

                if not name.value:
                    self.page.snack_bar = ft.SnackBar(content=ft.Text("El nombre del visitante es obligatorio"), bgcolor=ft.colors.RED_400)
                    self.page.snack_bar.open = True
                    self.page.update()
                    return

                is_valid_rut, rut_error = validate_rut(rut.value)
                if not is_valid_rut:
                    self.page.snack_bar = ft.SnackBar(content=ft.Text(rut_error), bgcolor=ft.colors.RED_400)
                    self.page.snack_bar.open = True
                    self.page.update()
                    return

                if not reason.value:
                    self.page.snack_bar = ft.SnackBar(content=ft.Text("La razón de la visita es obligatoria"), bgcolor=ft.colors.RED_400)
                    self.page.snack_bar.open = True
                    self.page.update()
                    return

                kwargs = {
                    'visit_id': visit.get('id', ''),
                    'name': name.value,
                    'rut': rut.value,
                    'visited_user': visited_user.value if visited_user.value else None,
                    'reason': reason.value
                }
                if self.selected_photo:
                    is_valid, error = self.validate_photo(self.selected_photo)
                    if not is_valid:
                        self.page.snack_bar = ft.SnackBar(content=ft.Text(error), bgcolor=ft.colors.RED_400)
                        self.page.snack_bar.open = True
                        self.page.update()
                        return
                    with open(self.selected_photo, 'rb') as img_file:
                        kwargs['visitor_photo'] = base64.b64encode(img_file.read()).decode('utf-8')
                elif visit.get('visitor_photo'):
                    kwargs['visitor_photo'] = visit['visitor_photo']

                persona = Persona(rut=kwargs['rut'], name=kwargs['name'], photo=kwargs.get('visitor_photo'))
                self.visitor_service.update_visitor(**kwargs)
                self.page.dialog.open = False
                self.refresh_visits_table()
                self.page.snack_bar = ft.SnackBar(content=ft.Text("Visita actualizada"), bgcolor=ft.colors.GREEN_400)
                self.page.snack_bar.open = True
            except ValueError as ve:
                self.logger.error(f"Error al actualizar visita: {ve}")
                self.page.snack_bar = ft.SnackBar(content=ft.Text(f"Error: {str(ve)}"), bgcolor=ft.colors.RED_400)
                self.page.snack_bar.open = True
            except Exception as ex:
                self.logger.error(f"Error inesperado al actualizar visita: {ex}")
                self.page.snack_bar = ft.SnackBar(content=ft.Text(f"Error inesperado: {str(ex)}"), bgcolor=ft.colors.RED_400)
                self.page.snack_bar.open = True
            finally:
                progress_ring.visible = False
                self.page.update()

        self.page.overlay.append(photo_picker)
        self.page.dialog = ft.AlertDialog(
            title=ft.Text("Editar Visita"),
            content=ft.Column([
                name,
                rut,
                visited_user,
                reason,
                ft.ElevatedButton("Seleccionar Foto", on_click=lambda e: photo_picker.pick_files(allowed_extensions=['png', 'jpg', 'jpeg'])),
                photo_preview,
                progress_ring
            ], spacing=10, width=dialog_width),
            actions=[
                ft.TextButton("Cancelar", on_click=lambda e: setattr(self.page.dialog, 'open', False)),
                ft.ElevatedButton("Guardar", on_click=update_visit),
            ],
            shape=ft.RoundedRectangleBorder(radius=12),
        )
        self.page.dialog.open = True
        self.page.update()

    def show_delete_visit_dialog(self, visit):
        def confirm_delete(e):
            try:
                self.visitor_service.delete_visitor(visit.get('id', ''))
                self.page.dialog.open = False
                self.refresh_visits_table()
                self.page.snack_bar = ft.SnackBar(content=ft.Text("Visita eliminada"), bgcolor=ft.colors.GREEN_400)
                self.page.snack_bar.open = True
            except ValueError as ve:
                self.logger.error(f"Error al eliminar visita: {ve}")
                self.page.snack_bar = ft.SnackBar(content=ft.Text(f"Error: {str(ve)}"), bgcolor=ft.colors.RED_400)
                self.page.snack_bar.open = True
            except Exception as ex:
                self.logger.error(f"Error inesperado al eliminar visita: {ex}")
                self.page.snack_bar = ft.SnackBar(content=ft.Text(f"Error inesperado: {str(ex)}"), bgcolor=ft.colors.RED_400)
                self.page.snack_bar.open = True
            self.page.update()

        self.page.dialog = ft.AlertDialog(
            title=ft.Text("Eliminar Visita"),
            content=ft.Text(f"¿Confirmar eliminación de la visita de {visit.get('visitor_name', '')}?"),
            actions=[
                ft.TextButton("Cancelar", on_click=lambda e: setattr(self.page.dialog, 'open', False)),
                ft.ElevatedButton("Eliminar", on_click=confirm_delete, style=ft.ButtonStyle(bgcolor=ft.colors.RED_600, color=ft.colors.WHITE)),
            ],
            shape=ft.RoundedRectangleBorder(radius=12),
        )
        self.page.dialog.open = True
        self.page.update()

    def show_registration_dialog(self, e):
        dialog = RegistrationDialog(
            on_register=lambda: (self.refresh_users_table(), self.refresh_visits_table(), setattr(self.page.dialog, 'open', False)),
            on_cancel=lambda: setattr(self.page.dialog, 'open', False),
            on_update=lambda: (self.refresh_users_table(), self.refresh_visits_table()),
            visitor_service=self.visitor_service,
            user_service=self.user_service,
            page=self.page
        ).build()
        self.page.dialog = dialog
        dialog.open = True
        self.page.update()

    def get_view(self):
        window_width = self.page.window.width if self.page.window.width else 600
        button_width = min(window_width * 0.3, 150)
        if not self.users_table or not self.visits_table:
            self.setup_ui()
        self.refresh_users_table()
        self.refresh_visits_table()
        return ft.View(
            "/user_management",
            controls=[
                ft.AppBar(
                    title=ft.Text("Gestión de Usuarios y Visitas"),
                    bgcolor=ft.colors.SURFACE_VARIANT,
                    center_title=True,
                ),
                ft.ListView(
                    controls=[
                        ft.Row([
                            ft.Text("Gestión de Usuarios y Visitas", size=24, weight=ft.FontWeight.BOLD, color=ft.colors.PRIMARY),
                            ft.Row([
                                ft.ElevatedButton(
                                    content=ft.Row([ft.Icon(ft.icons.BACKSPACE_OUTLINED), ft.Text("Volver a Admin")]),
                                    on_click=self.back_to_admin,
                                    style=ft.ButtonStyle(
                                        bgcolor=ft.colors.BLUE_600,
                                        color=ft.colors.WHITE,
                                        shape=ft.RoundedRectangleBorder(radius=8),
                                        padding=ft.padding.symmetric(horizontal=16, vertical=8)
                                    ),
                                    width=button_width
                                ),
                                ft.ElevatedButton(
                                    content=ft.Row([ft.Icon(ft.icons.ADD), ft.Text("Crear Registro")]),
                                    on_click=self.show_registration_dialog,
                                    style=ft.ButtonStyle(
                                        bgcolor=ft.colors.BLUE_600,
                                        color=ft.colors.WHITE,
                                        shape=ft.RoundedRectangleBorder(radius=8)
                                    ),
                                    width=button_width
                                ),
                            ], spacing=10, wrap=True),
                        ], alignment=ft.MainAxisAlignment.SPACE_BETWEEN, wrap=True),
                        ft.Tabs(
                            selected_index=0,
                            tabs=[
                                ft.Tab(
                                    text="Usuarios",
                                    content=ft.Container(
                                        content=ft.ListView(
                                            controls=[self.users_table],
                                            padding=16
                                        ),
                                        border_radius=12
                                    ),
                                ),
                                ft.Tab(
                                    text="Visitas",
                                    content=ft.Container(
                                        content=ft.ListView(
                                            controls=[self.visits_table],
                                            padding=16
                                        ),
                                        border_radius=12
                                    ),
                                ),
                            ],
                            expand=True,
                        ),
                    ],
                    spacing=16,
                    expand=True
                )
            ],
            vertical_alignment="center",
            horizontal_alignment="center"
        )

    def back_to_admin(self, e):
        self.page.go("/admin")
        self.page.update()