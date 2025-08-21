import flet as ft
import cv2
import base64
import json
import os
import threading
import logging
import asyncio
import re
import time
from datetime import datetime
from services.face_recognition_service import FaceRecognitionService
from database.db_manager import DatabaseManager
from services.visitor_service import VisitorService

class GuestView:
    DISTANCE_CONSTANT = 100
    FRAME_RATE = 30
    CONFIG_FILE = "responsive_config.json"

    def __init__(self, page: ft.Page, visitor_service: VisitorService, user_service=None):
        logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s: %(message)s")
        self.logger = logging.getLogger(__name__)

        self.page = page
        self.visitor_service = visitor_service
        self.user_service = user_service
        self.db_manager = DatabaseManager()
        self.face_service = FaceRecognitionService(self.db_manager)
        self.camera = None
        self.is_capturing = False
        self.detected_name = "Desconocido"
        self.current_visitor_data = {}
        self.ui_lock = threading.Lock()
        self.current_breakpoint = self._get_breakpoint()
        self.folder_path = "./captures"
        os.makedirs(self.folder_path, exist_ok=True)

        self._init_ui_components()
        self.page.on_resize = self.on_resize
        self.start_camera()

    def _load_responsive_config(self):
        default_configs = {
            'tv': {'camera_width': 800, 'camera_height': 600, 'font_title': 28, 'font_large': 22, 'font_medium': 18, 'font_small': 14, 'padding': 40, 'spacing': 30, 'button_height': 60, 'button_width': 200, 'columns_per_row': 4, 'show_full_text': True, 'icon_size': 24},
            'desktop': {'camera_width': 600, 'camera_height': 450, 'font_title': 24, 'font_large': 20, 'font_medium': 16, 'font_small': 12, 'padding': 30, 'spacing': 20, 'button_height': 50, 'button_width': 150, 'columns_per_row': 3, 'show_full_text': True, 'icon_size': 20},
            'tablet': {'camera_width': 500, 'camera_height': 375, 'font_title': 20, 'font_large': 18, 'font_medium': 14, 'font_small': 11, 'padding': 20, 'spacing': 15, 'button_height': 45, 'button_width': 120, 'columns_per_row': 2, 'show_full_text': True, 'icon_size': 18},
            'mobile': {'camera_width': 320, 'camera_height': 240, 'font_title': 18, 'font_large': 16, 'font_medium': 12, 'font_small': 10, 'padding': 15, 'spacing': 10, 'button_height': 40, 'button_width': 80, 'columns_per_row': 1, 'show_full_text': False, 'icon_size': 16}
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
            self.logger.warning(f"Error loading config: {ex}, using defaults")
            return default_configs

    def _get_breakpoint(self):
        width = getattr(self.page, 'window_width', getattr(self.page, 'width', 800)) or 800
        if width >= 1920: return 'tv'
        elif width >= 1200: return 'desktop'
        elif width >= 768: return 'tablet'
        return 'mobile'

    def _get_responsive_config(self):
        configs = self._load_responsive_config()
        return configs.get(self.current_breakpoint, configs['desktop'])

    def on_resize(self, e):
        old_breakpoint = self.current_breakpoint
        self.current_breakpoint = self._get_breakpoint()
        if old_breakpoint != self.current_breakpoint:
            self._init_ui_components()
        config = self._get_responsive_config()
        page_width = getattr(self.page, 'window_width', getattr(self.page, 'width', 800)) or 800
        camera_width = min(config['camera_width'], page_width - (config['padding'] * 2))
        if hasattr(self, 'camera_image'):
            self.camera_image.width = camera_width
            self.camera_image.height = config['camera_height']
        if hasattr(self, 'camera_container'):
            self.camera_container.width = camera_width
        self.page.update()

    def _init_ui_components(self):
        config = self._get_responsive_config()
        page_width = getattr(self.page, 'window_width', getattr(self.page, 'width', 800)) or 800
        camera_width = min(config['camera_width'], page_width - (config['padding'] * 2))

        self.camera_image = ft.Image(
            width=camera_width,
            height=config['camera_height'],
            fit=ft.ImageFit.CONTAIN,
            border_radius=ft.border_radius.all(15),
            src_base64=None,
        )

        self.detected_name_label = ft.Text(
            value=self.detected_name,
            size=config['font_large'],
            weight=ft.FontWeight.BOLD,
            color=ft.colors.GREY_900,
        )

        self.proceed_message_label = ft.Text(
            value="Colóquese frente a la cámara para registrar su visita",
            size=config['font_medium'],
            color=ft.colors.BLUE_700,
            weight=ft.FontWeight.W_500,
        )

        self.camera_status = ft.Text(
            value=" Cámara: Detenida",
            size=config['font_small'],
            color=ft.colors.GREY_600,
            weight=ft.FontWeight.W_500,
        )

        self.camera_container = ft.Container(
            content=ft.Column([
                self.camera_image,
                ft.Container(
                    content=ft.Row([
                        self.detected_name_label,
                        ft.Container(width=20),
                        self.camera_status,
                    ], alignment=ft.MainAxisAlignment.CENTER),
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

        self.notification_container = ft.Container(
            content=ft.Text(
                "",
                size=config['font_small'],
                color=ft.colors.GREEN_700,
                weight=ft.FontWeight.W_500,
            ),
            padding=config['padding'] // 2,
            bgcolor=ft.colors.GREEN_50,
            border=ft.border.all(1, ft.colors.GREEN_200),
            border_radius=12,
            alignment=ft.alignment.center,
            width=camera_width,
        )

        self.capture_button = ft.ElevatedButton(
            content=ft.Row([
                ft.Icon(ft.icons.CAMERA_ALT, size=config['icon_size']),
                ft.Text("Capturar Foto", size=config['font_medium']) if config['show_full_text'] else None,
            ], spacing=8, alignment=ft.MainAxisAlignment.CENTER),
            on_click=lambda _: self.capture_image(),
            bgcolor=ft.colors.GREEN_600,
            color=ft.colors.WHITE,
            disabled=True,
            width=config['button_width'],
            height=config['button_height'],
            tooltip="Capturar Foto",
            elevation=3,
        )

    def change_language(self, e):
        # Función mantenida para compatibilidad pero sin funcionalidad
        pass

    def start_camera(self, e=None):
        if self.is_capturing:
            return
        try:
            self.notification_container.content = ft.ProgressRing(width=16, height=16)
            self.page.update()
            self.camera = cv2.VideoCapture(0)
            if not self.camera.isOpened():
                raise RuntimeError("No se pudo abrir la cámara")
            self.camera.set(cv2.CAP_PROP_FRAME_WIDTH, 1280)
            self.camera.set(cv2.CAP_PROP_FRAME_HEIGHT, 720)
            self.camera.set(cv2.CAP_PROP_FPS, self.FRAME_RATE)
            self.is_capturing = True
            threading.Thread(target=self.update_camera_feed, daemon=True).start()
            self.camera_status.value = " Cámara: Funcionando"
            self.camera_status.color = ft.colors.GREEN_600
            self.show_success_message("Cámara iniciada")
        except RuntimeError as ex:
            self.logger.error(f"Error starting camera: {ex}", exc_info=True)
            self.show_error_message("No se pudo abrir la cámara")
        except Exception as ex:
            self.logger.error(f"Unexpected error starting camera: {ex}", exc_info=True)
            self.show_error_message(f"Error: {ex}")

    def stop_camera(self, e=None):
        if not self.is_capturing:
            return
        self.is_capturing = False
        if self.camera:
            self.camera.release()
            self.camera = None
        with self.ui_lock:
            self.camera_image.src_base64 = None
            self.detected_name_label.value = self.detected_name = "Desconocido"
            self.camera_status.value = " Cámara: Detenida"
            self.camera_status.color = ft.colors.GREY_600
            self.capture_button.disabled = True
        self.show_success_message("Cámara detenida")

    def update_camera_feed(self):
        frame_time = 1.0 / self.FRAME_RATE
        while self.is_capturing and self.camera and self.camera.isOpened():
            start_time = time.time()
            try:
                ret, frame = self.camera.read()
                if not ret:
                    break
                
                # Detectar rostros de forma más simple
                faces = self.face_service.detect_faces(frame)
                
                with self.ui_lock:
                    if not faces:
                        self.detected_name_label.value = "No se detectó rostro"
                        self.detected_name_label.color = ft.colors.RED_600
                        self.capture_button.disabled = True
                    else:
                        # Dibujar rectángulos en los rostros detectados
                        for (x, y, w, h) in faces:
                            cv2.rectangle(frame, (x, y), (x + w, y + h), (0, 255, 0), 2)
                        
                        self.detected_name_label.value = "Rostro detectado - Listo para capturar"
                        self.detected_name_label.color = ft.colors.GREEN_600
                        self.capture_button.disabled = False
                        
                        # Intentar reconocer el rostro
                        _, buffer = cv2.imencode(".png", frame)
                        base64_image = base64.b64encode(buffer).decode("utf-8")
                        user = self.face_service.identify_face_from_base64(base64_image)
                        
                        if user:
                            self.detected_name = user['username']
                            self.current_visitor_data = {
                                'name': user['username'],
                                'rut': user.get('rut', ''),
                                'image_path': '',
                            }
                            self.detected_name_label.value = f"¡Bienvenido de nuevo, {user['username']}!"
                    
                    # Mostrar frame en la interfaz
                    _, buffer = cv2.imencode(".png", frame)
                    self.camera_image.src_base64 = base64.b64encode(buffer).decode("utf-8")
                    self.page.update()
                    
            except Exception as e:
                self.logger.error(f"Error in camera feed: {e}", exc_info=True)
                break
                
            elapsed_time = time.time() - start_time
            time.sleep(max(0, frame_time - elapsed_time))

    def capture_image(self):
        if not self.camera or not self.is_capturing:
            self.show_error_message("Cámara no disponible")
            return
        
        ret, frame = self.camera.read()
        if not ret:
            self.show_error_message("No se pudo capturar la imagen")
            return
        
        try:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            image_filename = f"visitor_{timestamp}.jpg"
            image_path = os.path.join(self.folder_path, image_filename)
            cv2.imwrite(image_path, frame)
            self.current_visitor_data['image_path'] = image_path
            self.logger.info(f"Image captured: {image_path}")
            self.stop_camera()
            self.show_registration_form()
        except Exception as ex:
            self.logger.error(f"Error capturing image: {ex}", exc_info=True)
            self.show_error_message("Error al capturar imagen")

    def show_registration_form(self):
        config = self._get_responsive_config()
        self.main_column.controls.clear()

        name_field = ft.TextField(
            label="Nombre Completo *",
            hint_text="Ejemplo: Juan Pérez",
            value=self.current_visitor_data.get('name', ''),
            width=400,
            autofocus=True,
            text_size=config['font_medium'],
            bgcolor=ft.colors.GREY_50,
            border_radius=10,
        )

        rut_field = ft.TextField(
            label="RUT *",
            hint_text="Ejemplo: 12.345.678-9",
            value=self.current_visitor_data.get('rut', ''),
            width=400,
            text_size=config['font_medium'],
            bgcolor=ft.colors.GREY_50,
            border_radius=10,
        )

        company_field = ft.TextField(
            label="Empresa (Opcional)",
            hint_text="Nombre de la empresa",
            width=400,
            text_size=config['font_medium'],
            bgcolor=ft.colors.GREY_50,
            border_radius=10,
        )

        purpose_field = ft.TextField(
            label="Motivo de la Visita *",
            hint_text="Ejemplo: Reunión con Gerente",
            width=400,
            multiline=True,
            max_lines=3,
            text_size=config['font_medium'],
            bgcolor=ft.colors.GREY_50,
            border_radius=10,
        )

        visited_user_field = ft.Dropdown(
            label="Persona a Visitar *",
            hint_text="Seleccione a quién visita",
            options=[ft.dropdown.Option(user['username']) for user in self.user_service.get_all_users()] if self.user_service else [],
            width=400,
            text_size=config['font_medium'],
            bgcolor=ft.colors.GREY_50,
            border_radius=10,
        )

        def register_visitor():
            if not name_field.value.strip():
                self.show_error_message("Por favor, ingrese su nombre completo")
                return
            if not rut_field.value.strip() or not self._validate_rut(rut_field.value.strip()):
                self.show_error_message("Por favor, ingrese un RUT válido")
                return
            if not purpose_field.value.strip():
                self.show_error_message("Por favor, indique el motivo de su visita")
                return
            if self.user_service and not visited_user_field.value:
                self.show_error_message("Por favor, seleccione a quién visita")
                return

            visitor_data = {
                'visitor_name': name_field.value.strip(),
                'rut': rut_field.value.strip(),
                'visited_username': visited_user_field.value if self.user_service else 'N/A',
                'visit_reason': purpose_field.value.strip(),
                'visit_date': datetime.now().strftime("%Y-%m-%d"),
                'checkin_time': datetime.now().strftime("%H:%M:%S"),
                'image_path': self.current_visitor_data.get('image_path', ''),
                'company': company_field.value.strip() if company_field.value else '',
            }

            try:
                self.visitor_service.register_visit(
                    visitor_data['visitor_name'],
                    visitor_data['rut'],
                    visitor_data['visited_username'],
                    visitor_data['visit_reason'],
                    visitor_data['image_path']
                )
                self.show_success_screen(visitor_data)
            except Exception as ex:
                self.logger.error(f"Error saving visitor: {ex}", exc_info=True)
                self.show_error_message("Error al guardar los datos")

        def cancel_registration():
            self.reset_to_camera_view()

        form_container = ft.Container(
            content=ft.Column([
                ft.Text("Complete su Registro", size=config['font_title'], weight=ft.FontWeight.BOLD, color=ft.colors.WHITE),
                ft.Text("Por favor, ingrese sus datos para continuar", size=config['font_medium'], color=ft.colors.WHITE),
                name_field,
                rut_field,
                company_field,
                purpose_field,
                visited_user_field if self.user_service else ft.Container(),
                ft.Row([
                    ft.ElevatedButton(
                        content=ft.Row([
                            ft.Icon(ft.icons.SAVE, size=config['icon_size']),
                            ft.Text("Registrar", size=config['font_medium']) if config['show_full_text'] else None,
                        ], spacing=8),
                        on_click=lambda _: register_visitor(),
                        bgcolor=ft.colors.GREEN_600,
                        color=ft.colors.WHITE,
                        width=config['button_width'],
                        height=config['button_height'],
                        elevation=3,
                    ),
                    ft.ElevatedButton(
                        content=ft.Row([
                            ft.Icon(ft.icons.CANCEL, size=config['icon_size']),
                            ft.Text("Cancelar", size=config['font_medium']) if config['show_full_text'] else None,
                        ], spacing=8),
                        on_click=lambda _: cancel_registration(),
                        bgcolor=ft.colors.RED_600,
                        color=ft.colors.WHITE,
                        width=config['button_width'],
                        height=config['button_height'],
                        elevation=3,
                    ),
                ], alignment=ft.MainAxisAlignment.CENTER, spacing=config['spacing']),
            ], horizontal_alignment=ft.CrossAxisAlignment.CENTER, spacing=config['spacing']),
            padding=config['padding'],
            bgcolor=ft.colors.BLUE_700,
            border_radius=15,
            shadow=ft.BoxShadow(spread_radius=1, blur_radius=8, color=ft.colors.with_opacity(0.3, ft.colors.BLACK)),
        )

        self.main_column.controls.extend([form_container, self.notification_container])
        self.page.update()

    def show_success_screen(self, visitor_data):
        config = self._get_responsive_config()
        self.main_column.controls.clear()

        success_container = ft.Container(
            content=ft.Column([
                ft.Icon(ft.icons.CHECK_CIRCLE, color=ft.colors.GREEN_600, size=100),
                ft.Text("¡Registro Completado!", size=config['font_title'], weight=ft.FontWeight.BOLD, color=ft.colors.WHITE),
                ft.Text("Su visita ha sido registrada con éxito", size=config['font_large'], color=ft.colors.WHITE),
                ft.Divider(color=ft.colors.WHITE),
                ft.Container(
                    content=ft.Column([
                        ft.Text("Detalles de su Visita:", size=config['font_large'], weight=ft.FontWeight.BOLD),
                        ft.Text(f"Nombre: {visitor_data['visitor_name']}", size=config['font_medium']),
                        ft.Text(f"RUT: {visitor_data['rut']}", size=config['font_medium']),
                        ft.Text(f"Empresa: {visitor_data['company'] or 'No especificada'}", size=config['font_medium']),
                        ft.Text(f"Motivo: {visitor_data['visit_reason']}", size=config['font_medium']),
                        ft.Text(f"Persona Visitada: {visitor_data['visited_username']}", size=config['font_medium']),
                        ft.Text(f"Hora de Entrada: {visitor_data['checkin_time']}", size=config['font_medium']),
                    ], spacing=10),
                    bgcolor=ft.colors.GREY_100,
                    padding=20,
                    border_radius=10,
                ),
                ft.ElevatedButton(
                    content=ft.Row([
                        ft.Icon(ft.icons.REFRESH, size=config['icon_size']),
                        ft.Text("Registrar Nueva Visita", size=config['font_medium']) if config['show_full_text'] else None,
                    ], spacing=8),
                    on_click=lambda _: self.reset_to_camera_view(),
                    bgcolor=ft.colors.BLUE_600,
                    color=ft.colors.WHITE,
                    width=config['button_width'],
                    height=config['button_height'],
                    elevation=3,
                ),
            ], horizontal_alignment=ft.CrossAxisAlignment.CENTER, spacing=config['spacing']),
            padding=config['padding'],
            bgcolor=ft.colors.GREEN_700,
            border_radius=15,
            shadow=ft.BoxShadow(spread_radius=1, blur_radius=8, color=ft.colors.with_opacity(0.3, ft.colors.BLACK)),
        )

        self.main_column.controls.extend([success_container, self.notification_container])
        self.page.update()

        def auto_reset():
            time.sleep(15)
            if self.page.views:
                self.reset_to_camera_view()

        threading.Thread(target=auto_reset, daemon=True).start()

    def _validate_rut(self, rut):
        # Validación básica de formato RUT chileno
        if not re.match(r'^\d{1,2}\.\d{3}\.\d{3}-[\dkK]$', rut):
            return False
        return True

    def show_success_message(self, message):
        config = self._get_responsive_config()
        with self.ui_lock:
            self.notification_container.content = ft.Text(
                message,
                size=config['font_small'],
                color=ft.colors.GREEN_700,
                weight=ft.FontWeight.W_500,
            )
            self.notification_container.bgcolor = ft.colors.GREEN_50
            self.notification_container.border = ft.border.all(1, ft.colors.GREEN_200)
            self.camera_status.value = message
            self.camera_status.color = ft.colors.GREEN_600
            self.page.update()

    def show_error_message(self, message):
        config = self._get_responsive_config()
        with self.ui_lock:
            self.notification_container.content = ft.Text(
                message,
                size=config['font_small'],
                color=ft.colors.RED_700,
                weight=ft.FontWeight.W_500,
            )
            self.notification_container.bgcolor = ft.colors.RED_50
            self.notification_container.border = ft.border.all(1, ft.colors.RED_200)
            self.camera_status.value = message
            self.camera_status.color = ft.colors.RED_600
            self.page.update()

    def reset_to_camera_view(self):
        self.current_visitor_data = {}
        self.detected_name = "Desconocido"
        self.main_column.controls.clear()
        self.main_column.controls.extend(self.original_controls)
        self.start_camera()
        self.page.update()

    def get_view(self):
        config = self._get_responsive_config()

        app_bar = ft.Container(
            content=ft.Text(
                "Bienvenido al Registro de Visitantes",
                size=config['font_title'],
                color=ft.colors.WHITE,
                weight=ft.FontWeight.BOLD,
            ),
            padding=ft.padding.symmetric(horizontal=config['padding'], vertical=config['padding'] // 2),
            gradient=ft.LinearGradient(
                colors=[ft.colors.INDIGO_700, ft.colors.PURPLE_700],
                begin=ft.alignment.top_left,
                end=ft.alignment.bottom_right,
            ),
            alignment=ft.alignment.center,
        )

        self.original_controls = [
            ft.Container(
                content=ft.Text("Colóquese frente a la cámara para registrar su visita", size=config['font_large'], weight=ft.FontWeight.BOLD),
                padding=config['padding'],
                alignment=ft.alignment.center,
            ),
            self.camera_container,
            self.proceed_message_label,
            ft.Row(
                controls=[
                    ft.ElevatedButton(
                        content=ft.Row([
                            ft.Icon(ft.icons.VIDEOCAM, size=config['icon_size']),
                            ft.Text("Iniciar Cámara", size=config['font_medium']) if config['show_full_text'] else None,
                        ], spacing=8),
                        on_click=lambda _: self.start_camera(),
                        bgcolor=ft.colors.BLUE_600,
                        color=ft.colors.WHITE,
                        width=config['button_width'],
                        height=config['button_height'],
                        elevation=3,
                    ),
                    ft.ElevatedButton(
                        content=ft.Row([
                            ft.Icon(ft.icons.VIDEOCAM_OFF, size=config['icon_size']),
                            ft.Text("Detener Cámara", size=config['font_medium']) if config['show_full_text'] else None,
                        ], spacing=8),
                        on_click=lambda _: self.stop_camera(),
                        bgcolor=ft.colors.RED_600,
                        color=ft.colors.WHITE,
                        width=config['button_width'],
                        height=config['button_height'],
                        elevation=3,
                    ),
                    self.capture_button,
                ],
                alignment=ft.MainAxisAlignment.CENTER,
                spacing=config['spacing'],
            ),
            self.notification_container,
        ]

        self.main_column = ft.Column(
            controls=self.original_controls,
            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
            spacing=config['spacing'],
            scroll=ft.ScrollMode.AUTO,
        )

        return ft.View(
            "/visitor_registration",
            [
                app_bar,
                self.main_column,
                ft.Container(
                    content=ft.ElevatedButton(
                        content=ft.Row([
                            ft.Icon(ft.icons.HOME, size=config['icon_size']),
                            ft.Text("Volver al Menú Principal", size=config['font_medium']) if config['show_full_text'] else None,
                        ], spacing=8),
                        on_click=lambda _: self.page.go("/"),
                        bgcolor=ft.colors.ORANGE_600,
                        color=ft.colors.WHITE,
                        width=config['button_width'],
                        height=config['button_height'],
                        elevation=3,
                    ),
                    alignment=ft.alignment.center,
                    padding=config['padding'],
                ),
            ],
            bgcolor=ft.colors.GREY_50,
            scroll=ft.ScrollMode.AUTO,
            spacing=0,
        )

    def __del__(self):
        if hasattr(self, 'is_capturing') and self.is_capturing:
            self.stop_camera()
        if hasattr(self, 'logger'):
            self.logger.info("GuestView resources cleaned up.")