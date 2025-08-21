import flet as ft
import cv2
import base64
import threading
import logging
import datetime
import os
import time
import matplotlib.pyplot as plt
import csv
import json
import re
from services.face_recognition_service import FaceRecognitionService
from database.db_manager import DatabaseManager
from views.registration_dialog import RegistrationDialog
from services.visitor_service import VisitorService
from services.user_service import UserService

class AdminView:
    DISTANCE_CONSTANT = 100  # Constante para ajustar la estimación de edad según la distancia
    FRAME_RATE = 30  # FPS reducido para un rendimiento más realista
    CONFIG_FILE = "responsive_config.json"

    def __init__(self, page: ft.Page, visitor_service: VisitorService, user_service: UserService):
        # Initialize logger first to avoid AttributeError
        logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s: %(message)s")
        self.logger = logging.getLogger(__name__)

        self.page = page
        self.visitor_service = visitor_service
        self.user_service = user_service
        self.db_manager = DatabaseManager()
        try:
            self.face_service = FaceRecognitionService(self.db_manager)
        except Exception as ex:
            self.logger.error(f"Error inicializando FaceRecognitionService: {ex}", exc_info=True)
            raise RuntimeError("No se pudo inicializar el servicio de reconocimiento facial")
        
        self.visits_statistics_container = ft.Container()
        
        # Configuración responsive inicial
        self.current_breakpoint = self._get_breakpoint()
        
        self.folder_path = "./captures"
        os.makedirs(self.folder_path, exist_ok=True)

        # Gestión de cámara
        self.camera = None
        self.is_capturing = False
        self.capture_folder = os.path.expanduser("~")
        self.ui_lock = threading.Lock()
        self.frame_count = 0  # Para controlar la detección de rostros

        # Componentes UI
        self._init_ui_components()

        # Hilo para actualizar la fecha y hora
        self.update_datetime_thread = threading.Thread(target=self.update_datetime, daemon=True)
        self.update_datetime_thread.start()
    
        # Manejar cambios de tamaño de ventana
        self.page.on_resize = self.on_resize

    def _load_responsive_config(self):
        """Carga la configuración responsive desde un archivo JSON."""
        default_configs = {
            'tv': {
                'camera_width': 800, 'camera_height': 600, 'font_title': 28, 'font_large': 22,
                'font_medium': 18, 'font_small': 14, 'padding': 40, 'spacing': 30,
                'button_height': 60, 'button_width': 200, 'columns_per_row': 4,
                'show_full_text': True, 'icon_size': 24
            },
            'desktop': {
                'camera_width': 600, 'camera_height': 450, 'font_title': 24, 'font_large': 20,
                'font_medium': 16, 'font_small': 12, 'padding': 30, 'spacing': 20,
                'button_height': 50, 'button_width': 150, 'columns_per_row': 3,
                'show_full_text': True, 'icon_size': 20
            },
            'tablet': {
                'camera_width': 500, 'camera_height': 375, 'font_title': 20, 'font_large': 18,
                'font_medium': 14, 'font_small': 11, 'padding': 20, 'spacing': 15,
                'button_height': 45, 'button_width': 120, 'columns_per_row': 2,
                'show_full_text': True, 'icon_size': 18
            },
            'mobile': {
                'camera_width': 320, 'camera_height': 240, 'font_title': 18, 'font_large': 16,
                'font_medium': 12, 'font_small': 10, 'padding': 15, 'spacing': 10,
                'button_height': 40, 'button_width': 80, 'columns_per_row': 1,
                'show_full_text': False, 'icon_size': 16
            }
        }
        try:
            with open(self.CONFIG_FILE, 'r') as f:
                configs = json.load(f)
                for breakpoint in configs:
                    for key in default_configs[breakpoint]:
                        if key not in configs[breakpoint]:
                            configs[breakpoint][key] = default_configs[breakpoint][key]
                return configs
        except (FileNotFoundError, json.JSONDecodeError) as ex:
            self.logger.warning(f"Error cargando configuración JSON: {ex}, usando valores por defecto")
            return default_configs

    def _get_breakpoint(self):
        """Determina el breakpoint actual basado en el ancho de la página."""
        width = getattr(self.page, 'width', 800) or 800
        if width >= 1920:
            return 'tv'
        elif width >= 1200:
            return 'desktop'
        elif width >= 768:
            return 'tablet'
        return 'mobile'

    def _get_responsive_config(self):
        """Retorna configuración responsive basada en el breakpoint actual."""
        configs = self._load_responsive_config()
        return configs.get(self.current_breakpoint, configs['desktop'])

    def on_resize(self, e):
        """Maneja los cambios de tamaño de la ventana."""
        old_breakpoint = self.current_breakpoint
        self.current_breakpoint = self._get_breakpoint()
        
        if old_breakpoint != self.current_breakpoint:
            self._update_responsive_layout()
        
        config = self._get_responsive_config()
        page_width = getattr(self.page, 'width', 800) or 800
        camera_width = min(config['camera_width'], page_width - (config['padding'] * 2))
        
        if hasattr(self, 'camera_image'):
            self.camera_image.width = camera_width
            self.camera_image.height = config['camera_height']
        
        if hasattr(self, 'camera_container'):
            self.camera_container.width = camera_width
            
        self.page.update()

    def _update_responsive_layout(self):
        """Actualiza el layout completo para el nuevo breakpoint."""
        self._init_ui_components()
        self.page.update()

    def _create_responsive_button(self, text, icon, on_click, bgcolor, tooltip=None):
        """Crea un botón responsive."""
        config = self._get_responsive_config()
        if self.current_breakpoint == 'mobile':
            return ft.ElevatedButton(
                content=ft.Icon(icon, size=config['icon_size']),
                on_click=on_click,
                bgcolor=bgcolor,
                color=ft.colors.WHITE,
                width=config['button_width'],
                height=config['button_height'],
                tooltip=tooltip or text,
                elevation=3
            )
        return ft.ElevatedButton(
            text=text,
            icon=icon,
            on_click=on_click,
            bgcolor=bgcolor,
            color=ft.colors.WHITE,
            height=config['button_height'],
            expand=True if self.current_breakpoint in ['tablet', 'mobile'] else False,
            elevation=3
        )

    def _create_button_grid(self, buttons):
        """Crea una grilla de botones responsive."""
        config = self._get_responsive_config()
        rows = []
        for i in range(0, len(buttons), config['columns_per_row']):
            row_buttons = buttons[i:i + config['columns_per_row']]
            if self.current_breakpoint == 'mobile':
                for btn in row_buttons:
                    rows.append(
                        ft.Container(
                            content=btn,
                            margin=ft.margin.symmetric(vertical=5),
                            alignment=ft.alignment.center
                        )
                    )
            else:
                rows.append(
                    ft.Row(
                        controls=row_buttons,
                        alignment=ft.MainAxisAlignment.CENTER,
                        spacing=config['spacing']
                    )
                )
        return ft.Column(
            controls=rows,
            spacing=config['spacing'],
            horizontal_alignment=ft.CrossAxisAlignment.CENTER
        )

    def _create_camera_container(self, config, camera_width):
        """Crea el contenedor de la cámara."""
        info_layout = ft.Column([
            self.face_count_label,
            self.age_label
        ], spacing=5, horizontal_alignment=ft.CrossAxisAlignment.CENTER) if self.current_breakpoint == 'mobile' else ft.Row([
            self.face_count_label,
            ft.Container(width=20),
            self.age_label
        ], alignment=ft.MainAxisAlignment.CENTER)

        return ft.Container(
            content=ft.Column([
                self.camera_image,
                ft.Container(
                    content=info_layout,
                    padding=config['padding'] // 2,
                    bgcolor=ft.colors.WHITE,
                    border_radius=ft.border_radius.only(bottom_left=15, bottom_right=15),
                )
            ], spacing=0),
            width=camera_width,
            padding=0,
            border_radius=15,
            alignment=ft.alignment.center,
            bgcolor=ft.colors.GREY_100,
            shadow=ft.BoxShadow(
                spread_radius=1,
                blur_radius=8,
                color=ft.colors.with_opacity(0.3, ft.colors.BLACK),
                offset=ft.Offset(0, 3)
            ),
        )

    def _create_notification_container(self, config, camera_width):
        """Crea el contenedor de notificaciones."""
        return ft.Container(
            content=ft.Text(
                "",
                size=config['font_small'],
                color=ft.colors.GREEN_700,
                weight=ft.FontWeight.W_500
            ),
            padding=config['padding'] // 2,
            bgcolor=ft.colors.GREEN_50,
            border=ft.border.all(1, ft.colors.GREEN_200),
            border_radius=12,
            alignment=ft.alignment.center,
            width=camera_width
        )

    def _init_ui_components(self):
        """Inicializa los componentes de la interfaz de usuario de forma responsive."""
        config = self._get_responsive_config()
        page_width = getattr(self.page, 'width', 800) or 800
        camera_width = min(config['camera_width'], page_width - (config['padding'] * 2))
        
        self.camera_image = ft.Image(
            width=camera_width,
            height=config['camera_height'],
            fit=ft.ImageFit.CONTAIN,
            border_radius=ft.border_radius.all(15),
            src_base64=None,
        )
        
        folder_text = self.folder_path
        if not config['show_full_text'] and len(folder_text) > 25:
            folder_text = "..." + folder_text[-22:]
            
        self.directory_label = ft.Text(
            f"📁 {folder_text}",
            size=config['font_small'],
            color=ft.colors.BLUE_700,
            weight=ft.FontWeight.W_500
        )
        
        self.face_count_label = ft.Text(
            "👤 Rostros: 0",
            size=config['font_medium'],
            color=ft.colors.GREY_900,
            weight=ft.FontWeight.W_600
        )
        
        self.age_label = ft.Text(
            "🎂 Edad: Desconocida",
            size=config['font_medium'],
            color=ft.colors.GREY_900,
            weight=ft.FontWeight.W_600
        )
        
        self.date_time_label = ft.Text(
            self.get_current_datetime(),
            size=config['font_medium'],
            color=ft.colors.WHITE,
            weight=ft.FontWeight.W_500
        )
        
        self.camera_status = ft.Text(
            "📷 Cámara: Detenida",
            size=config['font_small'],
            color=ft.colors.GREY_600,
            weight=ft.FontWeight.W_500
        )

        self.notification_container = self._create_notification_container(config, camera_width)
        self.camera_container = self._create_camera_container(config, camera_width)

        self.date_time_container = ft.Container(
            content=ft.Row([
                ft.Icon(
                    ft.icons.ACCESS_TIME,
                    color=ft.colors.WHITE,
                    size=config['icon_size']
                ),
                self.date_time_label
            ], alignment=ft.MainAxisAlignment.CENTER, spacing=8),
            alignment=ft.alignment.center,
            padding=ft.padding.symmetric(vertical=config['padding'] // 2),
        )

        # Definir botones
        button_configs = [
            ("Detener", ft.icons.STOP_CIRCLE_OUTLINED, self.stop_camera, ft.colors.RED_500, "Detener Cámara", True),
            ("Capturar", ft.icons.CAMERA, self.capture_image, ft.colors.BLUE_600, "Capturar Imagen", False),
            ("Carpeta", ft.icons.FOLDER, self.change_directory, ft.colors.ORANGE_600, "Cambiar Carpeta", False),
            ("Registrar", ft.icons.PERSON_ADD, self.show_register_popup, ft.colors.PURPLE_600, "Registrar Visita", False),
            ("Reconocer", ft.icons.FACE, self.show_face_recognition_dialog, ft.colors.TEAL_600, "Reconocer Rostro", False),
            ("Salir", ft.icons.LOGOUT, self.go_to_login_view, ft.colors.GREY_600, "Volver al Login", False),
        ]

        self.buttons = {}
        for text, icon, on_click, bgcolor, tooltip, disabled in button_configs:
            btn = self._create_responsive_button(text, icon, on_click, bgcolor, tooltip)
            btn.disabled = disabled
            self.buttons[text.lower()] = btn

        self.stop_camera_btn = self.buttons['detener']
        self.capture_image_btn = self.buttons['capturar']
        self.change_directory_btn = self.buttons['carpeta']
        self.register_visit_btn = self.buttons['registrar']
        self.recognize_face_btn = self.buttons['reconocer']
        self.back_to_login_btn = self.buttons['salir']

        # Iniciar la cámara automáticamente
        self.start_camera()

    def get_view(self):
        """Devuelve la vista completa del panel administrativo responsive."""
        config = self._get_responsive_config()
        title_text = "🛡️ Panel de Administración" if config['show_full_text'] else "🛡️ Admin"

        app_bar = ft.Container(
            content=ft.Column([
                ft.Row([
                    ft.Text(
                        title_text,
                        size=config['font_title'],
                        color=ft.colors.WHITE,
                        weight=ft.FontWeight.BOLD
                    ),
                    ft.Row([
                        ft.IconButton(
                            icon=ft.icons.PEOPLE,
                            tooltip="Gestionar Usuarios",
                            on_click=lambda _: self.page.go("/user-management"),
                            icon_color=ft.colors.WHITE,
                            bgcolor=ft.colors.with_opacity(0.2, ft.colors.WHITE),
                            icon_size=config['icon_size']
                        ),
                        self._create_responsive_button(
                            "Exportar" if config['show_full_text'] else "📊",
                            ft.icons.DOWNLOAD,
                            self.export_visits,
                            ft.colors.INDIGO_600,
                            "Exportar Visitas"
                        )
                    ], spacing=10)
                ], alignment=ft.MainAxisAlignment.SPACE_BETWEEN),
                self.date_time_container
            ], spacing=config['spacing'], alignment=ft.MainAxisAlignment.CENTER),
            padding=ft.padding.symmetric(horizontal=config['padding'], vertical=config['padding'] // 2),
            gradient=ft.LinearGradient(
                colors=[ft.colors.INDIGO_700, ft.colors.PURPLE_700],
                begin=ft.alignment.top_left,
                end=ft.alignment.bottom_right,
            ),
        )

        button_grid = self._create_button_grid(list(self.buttons.values()))

        controls_container = ft.Container(
            content=ft.Column([
                ft.Text(
                    "⚙️ Controles de Cámara",
                    size=config['font_large'],
                    weight=ft.FontWeight.W_600,
                    color=ft.colors.GREY_800
                ),
                button_grid,
            ], spacing=config['spacing']),
            padding=config['padding'],
            bgcolor=ft.colors.WHITE,
            border_radius=15,
            shadow=ft.BoxShadow(
                spread_radius=1,
                blur_radius=8,
                color=ft.colors.with_opacity(0.12, ft.colors.BLACK),
                offset=ft.Offset(0, 2)
            ),
        )

        status_container = ft.Container(
            content=ft.Column([
                self.camera_status,
                self.directory_label
            ], spacing=8),
            padding=config['padding'],
            bgcolor=ft.colors.GREY_50,
            border_radius=12,
            border=ft.border.all(1, ft.colors.GREY_200),
        )

        main_content = ft.Container(
            content=ft.Column(
                controls=[
                    self.camera_container,
                    controls_container,
                    status_container,
                    self.notification_container,
                    self.visits_statistics_container
                ],
                spacing=config['spacing'],
                horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                scroll=ft.ScrollMode.AUTO,
            ),
            padding=config['padding'],
            bgcolor=ft.colors.GREY_50,
            expand=True,
        )

        return ft.View(
            "/admin",
            [app_bar, main_content],
            bgcolor=ft.colors.GREY_50,
            scroll=ft.ScrollMode.AUTO,
            spacing=0,
        )

    def show_face_recognition_dialog(self, e=None):
        """Muestra un diálogo para reconocimiento facial."""
        config = self._get_responsive_config()
        dialog_width = min(400, (getattr(self.page, 'width', 800) or 800) - 40)
        self.selected_photo = None
        photo_preview = ft.Container(
            content=ft.Image(src="/default_profile.png", width=100, height=100, fit=ft.ImageFit.COVER, border_radius=50),
            alignment=ft.alignment.center,
            width=100,
            height=100,
            border=ft.border.all(1, ft.colors.OUTLINE),
            border_radius=50
        )
        result_text = ft.Text("", size=config['font_small'])
        progress_ring = ft.ProgressRing(visible=False)

        def update_photo_preview(e):
            if e.files and e.files[0]:
                self.selected_photo = e.files[0].path
                with open(self.selected_photo, 'rb') as f:
                    base64_image = base64.b64encode(f.read()).decode('utf-8')
                photo_preview.content.src_base64 = base64_image
                self.page.update()

        def capture_from_camera(e):
            if not self.camera or not self.camera.isOpened():
                self.show_error_message("❌ Cámara no disponible")
                return
            ret, frame = self.camera.read()
            if not ret:
                self.show_error_message("❌ No se pudo capturar la imagen")
                return
            timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = os.path.join(self.folder_path, f"face_recognition_{timestamp}.jpg")
            cv2.imwrite(filename, frame)
            self.selected_photo = filename
            with open(filename, 'rb') as f:
                base64_image = base64.b64encode(f.read()).decode('utf-8')
            photo_preview.content.src_base64 = base64_image
            self.page.update()

        def recognize_face(e):
            try:
                progress_ring.visible = True
                self.page.update()
                if not self.selected_photo:
                    raise ValueError("Seleccione o capture una imagen para reconocer")
                with open(self.selected_photo, 'rb') as img_file:
                    base64_string = base64.b64encode(img_file.read()).decode('utf-8')
                user = self.face_service.identify_face_from_base64(base64_string)
                if user:
                    result_text.value = f"Usuario identificado: {user['username']} (RUT: {user.get('rut', 'N/A')})"
                    self.show_success_message(result_text.value)
                else:
                    result_text.value = "No se encontró coincidencia de rostro"
                    self.show_error_message(result_text.value)
            except ValueError as ve:
                self.logger.error(f"Error en reconocimiento facial: {ve}")
                self.show_error_message(f"Error: {str(ve)}")
            except Exception as ex:
                self.logger.error(f"Error inesperado en reconocimiento facial: {ex}")
                self.show_error_message(f"Error inesperado: {str(ex)}")
            finally:
                progress_ring.visible = False
                self.page.update()

        photo_picker = ft.FilePicker(on_result=update_photo_preview)
        self.page.overlay.append(photo_picker)
        dialog_content = ft.Container(
            content=ft.Column([
                ft.Text("Subir o capturar imagen para reconocimiento facial", size=config['font_small'], color=ft.colors.GREY_700),
                photo_preview,
                ft.Row([
                    ft.ElevatedButton("Subir Imagen", on_click=lambda e: photo_picker.pick_files(allowed_extensions=['png', 'jpg', 'jpeg']), bgcolor=ft.colors.BLUE_600, color=ft.colors.WHITE),
                    ft.ElevatedButton("Capturar", on_click=capture_from_camera, bgcolor=ft.colors.GREEN_600, color=ft.colors.WHITE)
                ], alignment=ft.MainAxisAlignment.CENTER, spacing=10),
                result_text,
                progress_ring
            ], spacing=15, horizontal_alignment=ft.CrossAxisAlignment.CENTER),
            width=dialog_width
        )
        self.page.dialog = ft.AlertDialog(
            title=ft.Text("📸 Reconocimiento Facial", weight=ft.FontWeight.BOLD),
            content=dialog_content,
            actions=[
                ft.TextButton("Cancelar", on_click=lambda e: setattr(self.page.dialog, 'open', False)),
                ft.ElevatedButton("Reconocer", on_click=recognize_face)
            ],
            shape=ft.RoundedRectangleBorder(radius=12),
            modal=True
        )
        self.page.dialog.open = True
        self.page.update()

    def update_visits_statistics(self):
        """Fetch and display visit statistics."""
        try:
            config = self._get_responsive_config()
            stats = self.db_manager.get_visit_statistics()
            column_width = (getattr(self.page, 'width', 800) or 800) // (3 * config['columns_per_row'])
            stats_rows = [
                ft.DataRow(
                    cells=[
                        ft.DataCell(ft.Text(stat['visited_username'], size=config['font_small'], width=column_width)),
                        ft.DataCell(ft.Text(str(stat['total_visits']), size=config['font_small'], width=column_width)),
                        ft.DataCell(ft.Text(f"{stat['avg_duration']:.2f} segundos", size=config['font_small'], width=column_width))
                    ]
                ) for stat in stats
            ]
            stats_table = ft.DataTable(
                columns=[
                    ft.DataColumn(ft.Text("Usuario", size=config['font_medium'])),
                    ft.DataColumn(ft.Text("Total Visitas", size=config['font_medium'])),
                    ft.DataColumn(ft.Text("Duración Promedio", size=config['font_medium']))
                ],
                rows=stats_rows,
                column_spacing=config['spacing'],
                data_row_max_height=40,
            )
            self.visits_statistics_container.content = stats_table
            self.page.update()
        except Exception as ex:
            self.logger.error(f"Error actualizando estadísticas: {ex}", exc_info=True)
            self.show_error_message(f"❌ Error al actualizar estadísticas: {ex}")

    def estimate_age(self, face_height):
        """Calcula la edad estimada según la altura de la cara."""
        if face_height <= 0:
            return "Desconocida"
        distance = self.DISTANCE_CONSTANT / face_height
        age = max(0, min(120, 30 - (distance * 10)))
        return int(age)

    def _validate_folder_path(self, path):
        """Valida la ruta de la carpeta."""
        if not path or not re.match(r'^[\w\s\-\\/:]+$', path):
            return False
        return os.path.isabs(path) or os.path.isdir(os.path.dirname(path))

    def change_directory(self, e=None):
        """Muestra un diálogo para cambiar la carpeta de guardado."""
        config = self._get_responsive_config()
        
        folder_field = ft.TextField(
            label="Ruta de carpeta",
            value=self.folder_path,
            prefix_icon=ft.icons.FOLDER,
            bgcolor=ft.colors.GREY_50,
            border_radius=10,
            text_size=config['font_small']
        )
        
        def on_folder_change(e):
            new_path = folder_field.value.strip()
            if not self._validate_folder_path(new_path):
                self.show_error_message("❌ Ruta de carpeta inválida")
                return
            self.new_folder_path = new_path
            self._handle_folder_change(e)
            
        dialog_content = ft.Container(
            content=ft.Column(
                controls=[
                    ft.Text(
                        "Ingresa la nueva ruta de carpeta:",
                        size=config['font_small'],
                        color=ft.colors.GREY_700
                    ),
                    folder_field,
                    ft.Row(
                        controls=[
                            ft.ElevatedButton(
                                "✅ Confirmar",
                                on_click=on_folder_change,
                                bgcolor=ft.colors.GREEN_600,
                                color=ft.colors.WHITE,
                            ),
                            ft.ElevatedButton(
                                "❌ Cancelar",
                                on_click=lambda e: self.close_dialog(),
                                bgcolor=ft.colors.RED_500,
                                color=ft.colors.WHITE,
                            )
                        ],
                        alignment=ft.MainAxisAlignment.END,
                        spacing=10
                    )
                ],
                tight=True,
                spacing=15
            ),
            padding=config['padding'],
            width=min(400, (getattr(self.page, 'width', 800) or 800) - 40)
        )
            
        dialog = ft.AlertDialog(
            modal=True,
            title=ft.Text("📂 Cambiar Carpeta", weight=ft.FontWeight.BOLD),
            content=dialog_content,
        )
        self.page.dialog = dialog
        self.page.dialog.open = True
        self.page.update()

    def _handle_folder_change(self, e):
        """Maneja la creación o cambio de carpeta."""
        try:
            os.makedirs(self.new_folder_path, exist_ok=True)
            self.folder_path = self.new_folder_path
            config = self._get_responsive_config()
            folder_text = self.folder_path
            if not config['show_full_text'] and len(folder_text) > 25:
                folder_text = "..." + folder_text[-22:]
            self.directory_label.value = f"📁 {folder_text}"
            self.show_success_message(f"✅ Carpeta cambiada a: {self.folder_path}")
        except PermissionError as ex:
            self.logger.error(f"Error de permisos en carpeta: {ex}", exc_info=True)
            self.show_error_message("❌ Sin permisos para esta carpeta")
        except OSError as ex:
            self.logger.error(f"Error al crear carpeta: {ex}", exc_info=True)
            self.show_error_message(f"❌ Error al crear carpeta: {ex}")
        finally:
            self.close_dialog()

    def start_camera(self, e=None):
        """Inicia la captura de la cámara."""
        if self.is_capturing:
            return
        try:
            self.notification_container.content = ft.ProgressRing(width=16, height=16)
            self.page.update()
            self.camera = cv2.VideoCapture(0)
            if not self.camera.isOpened():
                raise RuntimeError("No se pudo abrir la cámara")
            self.camera.set(cv2.CAP_PROP_FRAME_WIDTH, 640)  # Resolución optimizada
            self.camera.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
            self.camera.set(cv2.CAP_PROP_FPS, self.FRAME_RATE)
            self.is_capturing = True
            threading.Thread(target=self.update_camera_feed, daemon=True).start()
            self.stop_camera_btn.disabled = False
            self.camera_status.value = "✅ Cámara: Funcionando"
            self.camera_status.color = ft.colors.GREEN_600
            self.show_success_message("✅ Cámara iniciada")
        except RuntimeError as ex:
            self.logger.error(f"Error al iniciar la cámara: {ex}", exc_info=True)
            self.show_error_message("❌ No se pudo abrir la cámara")
        except Exception as ex:
            self.logger.error(f"Error inesperado al iniciar la cámara: {ex}", exc_info=True)
            self.show_error_message(f"❌ Error: {ex}")

    def stop_camera(self, e=None):
        """Detiene la captura de la cámara."""
        if not self.is_capturing:
            return
        self.is_capturing = False
        if self.camera:
            self.camera.release()
            self.camera = None
        with self.ui_lock:
            self.camera_image.src_base64 = None
            self.age_label.value = "🎂 Edad: Desconocida"
            self.camera_status.value = "⏹ Cámara: Detenida"
            self.camera_status.color = ft.colors.GREY_600
            self.stop_camera_btn.disabled = True
        self.show_success_message("⏹ Cámara detenida")

    def update_camera_feed(self):
        """Actualiza la imagen de la cámara y detecta rostros de forma optimizada."""
        frame_time = 1.0 / self.FRAME_RATE
        last_update_time = time.time()
        while self.is_capturing and self.camera and self.camera.isOpened():
            start_time = time.time()
            try:
                ret, frame = self.camera.read()
                if not ret:
                    break
                with self.ui_lock:
                    # Reducir resolución para codificación
                    small_frame = cv2.resize(frame, (320, 240))
                    _, buffer = cv2.imencode(".jpg", small_frame, [int(cv2.IMWRITE_JPEG_QUALITY), 70])
                    base64_image = base64.b64encode(buffer).decode("utf-8")
                    self.camera_image.src_base64 = base64_image

                    # Detección de rostros cada 5 frames
                    self.frame_count += 1
                    if self.frame_count % 5 == 0:
                        faces = self.face_service.detect_faces(frame)
                        self.face_count_label.value = f"👤 Rostros: {len(faces)}"
                        for (x, y, w, h) in faces:
                            cv2.rectangle(frame, (x, y), (x + w, y + h), (0, 255, 0), 2)
                            estimated_age = self.estimate_age(h)
                            cv2.putText(frame, f"Edad: {estimated_age}", (x, y - 10), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 255, 0), 2)
                            self.age_label.value = f"🎂 Edad: {estimated_age}"
                    elif self.frame_count >= 5:
                        self.frame_count = 0  # Reiniciar contador

                    # Actualizar UI solo si ha pasado suficiente tiempo
                    current_time = time.time()
                    if current_time - last_update_time >= 1.0 / self.FRAME_RATE:
                        self.page.update()
                        last_update_time = current_time
            except Exception as e:
                self.logger.error(f"Error en el feed de la cámara: {e}", exc_info=True)
                self.show_error_message(f"❌ Error en el feed de la cámara: {e}")
                break
            elapsed_time = time.time() - start_time
            sleep_time = max(0, frame_time - elapsed_time)
            time.sleep(sleep_time)

    def capture_image(self, e=None):
        """Captura una imagen, realiza reconocimiento facial y abre el diálogo de registro."""
        if not self.camera or not self.camera.isOpened():
            self.show_error_message("❌ Cámara no disponible")
            return
        ret, frame = self.camera.read()
        if not ret:
            self.show_error_message("❌ No se pudo capturar la imagen")
            return
        
        try:
            os.makedirs(self.folder_path, exist_ok=True)
            timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = os.path.join(self.folder_path, f"captura_{timestamp}.jpg")
            cv2.imwrite(filename, frame)
            self.logger.info(f"Imagen capturada y guardada en {filename}")
            self.show_success_message(f"✅ Imagen guardada: {filename}")
            
            # Perform facial recognition on captured image
            with open(filename, 'rb') as img_file:
                base64_string = base64.b64encode(img_file.read()).decode('utf-8')
            user = self.face_service.identify_face_from_base64(base64_string)
            if user:
                self.show_success_message(f"Usuario identificado: {user['username']} (RUT: {user.get('rut', 'N/A')})")
            else:
                self.show_error_message("No se encontró coincidencia de rostro")
                
            dialog = RegistrationDialog(
                on_register=self.handle_registration_success,
                on_cancel=self.close_dialog,
                on_update=self.update_interface,
                visitor_service=self.visitor_service,
                user_service=self.user_service,
                page=self.page,
                captured_image=filename
            )
            self.page.dialog = ft.AlertDialog(
                content=dialog,
                modal=True,
                actions=[ft.TextButton("Cerrar", on_click=lambda e: setattr(self.page.dialog, 'open', False))]
            )
            self.page.dialog.open = True
            self.page.update()
        except PermissionError as ex:
            self.logger.error(f"Error de permisos: {ex}", exc_info=True)
            self.show_error_message("❌ Sin permisos para guardar. Cambia la carpeta")
            self.change_directory()
            return
        except OSError as ex:
            self.logger.error(f"Error de carpeta: {ex}", exc_info=True)
            self.show_error_message(f"❌ Error de carpeta: {ex}")
            self.change_directory()
            return

    def show_registration_dialog(self, e=None):
        """Muestra el diálogo de registro."""
        dialog = RegistrationDialog(
            on_register=self.handle_registration_success,
            on_cancel=self.close_dialog,
            on_update=self.update_interface,
            visitor_service=self.visitor_service,
            user_service=self.user_service,
            page=self.page
        )
        self.page.dialog = ft.AlertDialog(
            content=dialog,
            modal=True,
            actions=[ft.TextButton("Cerrar", on_click=lambda e: setattr(self.page.dialog, 'open', False))]
        )
        self.page.dialog.open = True
        self.page.update()

    def show_register_popup(self, e=None):
        """Muestra un popup para registrar al visitante."""
        self.show_registration_dialog()

    def handle_registration_success(self):
        """Maneja el éxito del registro."""
        self.close_dialog()
        self.show_success_message("✅ Registro exitoso")
        self.update_visits_statistics()

    def update_interface(self):
        """Actualiza la interfaz tras un cambio en RegistrationDialog."""
        self.update_visits_statistics()
        self.page.update()

    def close_dialog(self):
        """Cierra el diálogo de registro."""
        if hasattr(self.page, 'dialog') and self.page.dialog:
            self.page.dialog.open = False
            self.page.update()

    def update_datetime(self):
        """Actualiza la fecha y hora en la pantalla."""
        while True:
            try:
                now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                with self.ui_lock:
                    if hasattr(self, 'date_time_label'):
                        self.date_time_label.value = now
                time.sleep(1)
                self.page.update()
            except Exception as ex:
                self.logger.error(f"Error actualizando fecha y hora: {ex}", exc_info=True)

    def get_current_datetime(self):
        """Retorna la fecha y hora actual formateada."""
        return datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    def go_to_login_view(self, e=None):
        """Redirige a la vista de login."""
        try:
            self.stop_camera()
            self.page.go("/login")
        except Exception as ex:
            self.logger.error(f"Error al volver al login: {ex}", exc_info=True)
            self.show_error_message(f"❌ Error: {ex}")

    def export_visits(self, e=None):
        """Exporta datos de visitas a CSV y Excel, y genera gráficos estadísticos."""
        config = self._get_responsive_config()
        self.notification_container.content = ft.ProgressRing(width=16, height=16)
        self.page.update()

        try:
            visits = self.visitor_service.get_all_visits()
            if not visits:
                self.show_error_message("⚠️ No hay datos de visitas para exportar")
                return

            export_folder = os.path.join(self.folder_path, "exports")
            os.makedirs(export_folder, exist_ok=True)
            timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
            
            # CSV Export
            csv_filename = os.path.join(export_folder, f"visits_export_{timestamp}.csv")
            with open(csv_filename, 'w', newline='', encoding='utf-8') as csvfile:
                fieldnames = ['id', 'visitor_name', 'rut', 'visited_username', 'visit_reason', 'visit_date', 'checkin_time', 'checkout_time']
                writer = csv.DictWriter(csvfile, fieldnames=fieldnames)
                writer.writeheader()
                for visit in visits:
                    writer.writerow({
                        'id': visit.get('id', ''),
                        'visitor_name': visit.get('visitor_name', ''),
                        'rut': visit.get('rut', ''),
                        'visited_username': visit.get('visited_username', ''),
                        'visit_reason': visit.get('visit_reason', ''),
                        'visit_date': visit.get('visit_date', ''),
                        'checkin_time': visit.get('checkin_time', ''),
                        'checkout_time': visit.get('checkout_time', '')
                    })

            # Excel Export
            try:
                import pandas as pd
                df = pd.DataFrame(visits)
                excel_filename = os.path.join(export_folder, f"visits_export_{timestamp}.xlsx")
                df.to_excel(excel_filename, index=False)
                export_message = f"✅ Exportado a: {csv_filename} y {excel_filename}"
            except ImportError:
                export_message = f"✅ Exportado a: {csv_filename} (Excel no disponible, requiere pandas/openpyxl)"

            self._generate_statistics_plot(visits, export_folder, timestamp)
            self.show_success_message(export_message)
        except PermissionError as ex:
            self.logger.error(f"Error de permisos: {ex}", exc_info=True)
            self.show_error_message("❌ Sin permisos para guardar archivo")
        except Exception as ex:
            self.logger.error(f"Error al exportar visitas: {ex}", exc_info=True)
            self.show_error_message(f"❌ Error: {ex}")

    def _generate_statistics_plot(self, visits, export_folder, timestamp):
        """Genera gráficos estadísticos de las visitas."""
        config = self._get_responsive_config()
        try:
            hours = [datetime.datetime.strptime(visit.get('visit_date', ''), '%Y-%m-%d %H:%M:%S').hour 
                     for visit in visits if visit.get('visit_date')]
            if hours:
                plt.figure(figsize=(8 if config['columns_per_row'] > 1 else 6, 4))
                plt.hist(hours, bins=24, range=(0, 24), edgecolor='black')
                plt.title('Visitas por Hora', fontsize=config['font_large'])
                plt.xlabel('Hora del Día', fontsize=config['font_medium'])
                plt.ylabel('Número de Visitas', fontsize=config['font_medium'])
                plt.xticks(range(24))
                hour_plot_filename = os.path.join(export_folder, f"hour_distribution_{timestamp}.png")
                plt.savefig(hour_plot_filename)
                plt.close()
        except Exception as ex:
            self.logger.error(f"Error al generar gráfico: {ex}", exc_info=True)

    def show_success_message(self, message):
        """Muestra un mensaje de éxito con animación."""
        config = self._get_responsive_config()
        with self.ui_lock:
            self.notification_container.content = ft.Text(
                message,
                size=config['font_small'],
                color=ft.colors.GREEN_700,
                weight=ft.FontWeight.W_500,
                opacity=0.0,
                animate_opacity=ft.Animation(500, ft.AnimationCurve.EASE_IN_OUT)
            )
            self.notification_container.bgcolor = ft.colors.GREEN_50
            self.notification_container.border = ft.border.all(1, ft.colors.GREEN_200)
            self.camera_status.value = message
            self.camera_status.color = ft.colors.GREEN_600
            self.page.update()
            self.notification_container.content.opacity = 1.0
            self.page.update()
            time.sleep(2)
            self.notification_container.content.opacity = 0.0
            self.page.update()
            self.notification_container.content = ft.Text(
                "",
                size=config['font_small'],
                color=ft.colors.GREEN_700,
                weight=ft.FontWeight.W_500
            )
            self.camera_status.value = "✅ Cámara: Funcionando" if self.is_capturing else "⏹ Cámara: Detenida"
            self.camera_status.color = ft.colors.GREEN_600 if self.is_capturing else ft.colors.GREY_600
            self.page.update()

    def show_error_message(self, message):
        """Muestra un mensaje de error con animación."""
        config = self._get_responsive_config()
        with self.ui_lock:
            self.notification_container.content = ft.Text(
                message,
                size=config['font_small'],
                color=ft.colors.RED_700,
                weight=ft.FontWeight.W_500,
                opacity=0.0,
                animate_opacity=ft.Animation(500, ft.AnimationCurve.EASE_IN_OUT)
            )
            self.notification_container.bgcolor = ft.colors.RED_50
            self.notification_container.border = ft.border.all(1, ft.colors.RED_200)
            self.camera_status.value = message
            self.camera_status.color = ft.colors.RED_600
            self.page.update()
            self.notification_container.content.opacity = 1.0
            self.page.update()
            time.sleep(2)
            self.notification_container.content.opacity = 0.0
            self.page.update()
            self.notification_container.content = ft.Text(
                "",
                size=config['font_small'],
                color=ft.colors.GREEN_700,
                weight=ft.FontWeight.W_500
            )
            self.camera_status.value = "✅ Cámara: Funcionando" if self.is_capturing else "⏹ Cámara: Detenida"
            self.camera_status.color = ft.colors.GREEN_600 if self.is_capturing else ft.colors.GREY_600
            self.page.update()

    def cleanup(self):
        """Limpia recursos al cerrar la vista."""
        self.stop_camera()
        self.is_capturing = False
        if hasattr(self, 'update_datetime_thread') and self.update_datetime_thread.is_alive():
            self.update_datetime_thread.join(timeout=1)
        if hasattr(self, 'camera') and self.camera and self.camera.isOpened():
            self.camera.release()
        self.page.views.clear()
        self.page.update()
        self.logger.info("Recursos limpiados y vista cerrada correctamente.")
