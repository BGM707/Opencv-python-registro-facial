import flet as ft
import webbrowser
import qrcode
from io import BytesIO
import base64

class LoginView:
    def __init__(self, page: ft.Page):
        self.page = page
        self.page.on_resize = self.on_window_resize  # Detectar cambios de tamaño de ventana
        self.setup_ui()  # Configurar la interfaz de usuario

    def setup_ui(self):
        """Configura la interfaz de usuario para el login."""
        # Obtener dimensiones de la ventana
        window_width = self.page.window.width if self.page.window.width else 600
        window_height = self.page.window.height if self.page.window.height else 800

        # Dimensiones relativas
        container_width = window_width * 0.9  # 90% del ancho de la ventana
        input_width = window_width * 0.7  # 70% del ancho para los campos
        button_width = window_width * 0.5  # 50% del ancho para los botones
        qr_size = min(window_width * 0.2, window_height * 0.2, 50)  # Tamaño del QR responsivo
        font_size_title = min(window_width * 0.05, 30)  # Tamaño de fuente ajustable
        padding = min(window_width * 0.05, 20)  # Padding proporcional

        # Campos de entrada
        self.username_input = ft.TextField(
            label="Usuario",
            autofocus=True,
            width=input_width,
            text_size=14
        )
        self.password_input = ft.TextField(
            label="Contraseña",
            password=True,
            can_reveal_password=True,
            width=input_width,
            text_size=14
        )

        # Botones
        self.login_button = ft.ElevatedButton(
            "Iniciar Sesión",
            on_click=lambda e: self.login(e),
            width=button_width
        )
        self.whatsapp_button = ft.ElevatedButton(
            "WhatsApp",
            icon=ft.icons.MESSAGE_OUTLINED,
            on_click=lambda e: self.contact_whatsapp(e),
            width=button_width / 2
        )
        self.email_button = ft.ElevatedButton(
            "Email",
            icon=ft.icons.EMAIL_OUTLINED,
            on_click=lambda e: self.contact_email(e),
            width=button_width / 2
        )
        self.guest_button = ft.OutlinedButton(
            "Entrar como Invitado",
            on_click=self.guest_login,
            width=button_width / 2
        )
        self.toggle_theme_button = ft.IconButton(
            icon=ft.icons.BRIGHTNESS_6,
            on_click=lambda e: self.toggle_theme(e)
        )

        # Generar el código QR
        self.qr_image = self.generate_qr_code(qr_size)

        # Contenedor principal
        self.container = ft.Container(
            content=ft.Column(
                controls=[
                    ft.Text(
                        "Iniciar Sesión",
                        size=font_size_title,
                        weight=ft.FontWeight.BOLD,
                        text_align=ft.TextAlign.CENTER
                    ),
                    self.username_input,
                    self.password_input,
                    self.login_button,
                    ft.Divider(height=10),
                    ft.Text("Contacta con soporte", size=16, text_align=ft.TextAlign.CENTER),
                    ft.Text("Mediante", size=14, text_align=ft.TextAlign.CENTER),
                    ft.Row(
                        controls=[
                            self.whatsapp_button,
                            self.email_button,
                        ],
                        alignment=ft.MainAxisAlignment.CENTER,
                        spacing=10
                    ),
                    ft.Text(
                        "O escanea el código QR para enviar un mensaje por WhatsApp",
                        size=14,
                        text_align=ft.TextAlign.CENTER
                    ),
                    ft.Container(
                        content=self.qr_image,
                        alignment=ft.alignment.center
                    ),
                    ft.Divider(height=10),
                    ft.Row(
                        controls=[
                            self.guest_button,
                            self.toggle_theme_button,
                        ],
                        alignment=ft.MainAxisAlignment.CENTER,
                        spacing=10
                    )
                ],
                horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                spacing=min(window_height * 0.02, 15),  # Espaciado proporcional
                alignment=ft.MainAxisAlignment.CENTER
            ),
            padding=ft.padding.all(padding),
            border_radius=10,
            bgcolor=ft.colors.SURFACE_VARIANT,
            width=container_width,
            alignment=ft.alignment.center
        )

    def generate_qr_code(self, qr_size):
        """Genera un código QR con el enlace de WhatsApp y el mensaje predefinido."""
        try:
            phone_number = "+56941228089"
            message = "Crisoull tengo un problema con DEtekk app"
            whatsapp_url = f"https://wa.me/{phone_number}?text={message.replace(' ', '%20')}"
            
            qr = qrcode.QRCode(version=1, box_size=10, border=4)
            qr.add_data(whatsapp_url)
            qr.make(fit=True)
            qr_image = qr.make_image(fill='black', back_color='white')

            buffered = BytesIO()
            qr_image.save(buffered, format="PNG")
            img_data = base64.b64encode(buffered.getvalue()).decode()
            return ft.Image(src_base64=img_data, width=qr_size, height=qr_size)
        except Exception as ex:
            self.show_error_message(f"Error al generar el código QR: {str(ex)}")
            return ft.Text("Error al generar el código QR")

    def on_window_resize(self, e):
        """Actualiza la UI cuando cambia el tamaño de la ventana."""
        self.setup_ui()  # Reconstruir la UI con nuevos tamaños
        self.page.views.clear()
        self.page.views.append(self.get_view())
        self.page.update()

    def login(self, e):
        """Valida las credenciales y realiza el inicio de sesión."""
        username = self.username_input.value
        password = self.password_input.value

        if username == "benja" and password == "benja":
            self.on_login("admin")
        else:
            self.show_error_message("Nombre de usuario o contraseña incorrectos.")

    def contact_whatsapp(self, e):
        """Abre WhatsApp para contacto."""
        try:
            whatsapp_url = "https://wa.me/+56941228089?text=Crisoull%20tengo%20un%20problema%20con%20DEtekk%20app"
            webbrowser.open(whatsapp_url)
        except Exception as ex:
            self.show_error_message(f"Error al abrir WhatsApp: {str(ex)}")

    def contact_email(self, e):
        """Abre el cliente de correo para contacto."""
        try:
            email_url = "mailto:benjamin.gonzalez93@inacapmail.cl"
            webbrowser.open(email_url)
        except Exception as ex:
            self.show_error_message(f"Error al abrir el correo: {str(ex)}")

    def on_login(self, user_type):
        """Redirige según el tipo de usuario."""
        if user_type == "admin":
            self.page.go("/admin")
        elif user_type == "guest":
            self.page.go("/guest")

    def guest_login(self, e):
        """Manejar el inicio de sesión como invitado."""
        self.show_error_message("Has iniciado sesión como Invitado (DEMO).")
        self.on_login("guest")

    def toggle_theme(self, e):
        """Cambia entre tema oscuro y claro."""
        self.is_dark_mode = not getattr(self, 'is_dark_mode', False)
        self.page.theme_mode = ft.ThemeMode.DARK if self.is_dark_mode else ft.ThemeMode.LIGHT
        self.toggle_theme_button.icon = ft.icons.BRIGHTNESS_4 if self.is_dark_mode else ft.icons.BRIGHTNESS_6
        self.page.update()

    def show_error_message(self, message):
        """Muestra un mensaje de error."""
        snack_bar = ft.SnackBar(content=ft.Text(message), bgcolor=ft.colors.GREEN_200)
        self.page.snack_bar = snack_bar
        self.page.snack_bar.open = True
        self.page.update()

    def get_view(self):
        """Genera la vista de inicio de sesión."""
        return ft.View(
            "/login",
            [
                ft.AppBar(
                    title=ft.Text("Bienvenido a DTKAPP"),
                    bgcolor=ft.colors.SURFACE_VARIANT,
                    center_title=True,
                ),
                ft.Column(
                    controls=[
                        self.container
                    ],
                    alignment=ft.MainAxisAlignment.CENTER,
                    horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                    expand=True,  # Expandir para usar todo el espacio disponible
                )
            ],
            vertical_alignment=ft.MainAxisAlignment.CENTER,
            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
            scroll=ft.ScrollMode.AUTO  # Habilitar scroll si es necesario
        )

def main(page: ft.Page):
    page.title = "DTKAPP Login"
    page.theme_mode = ft.ThemeMode.LIGHT
    page.window.width = 600  # Tamaño inicial para pruebas
    page.window.height = 800
    page.views.append(LoginView(page).get_view())
    page.update()

if __name__ == "__main__":
    ft.app(target=main)