import flet as ft
from views.admin_view import AdminView
from views.guest_view import GuestView
from views.classifier_view import ClassifierView
from views.user_management import UserManagementView
from views.login_view import LoginView
from services.user_service import UserService
from services.visitor_service import VisitorService
from utils.config_manager import ConfigManager
from services.oauth_service import OAuthService
import asyncio
import logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

class FaceRecognitionApp:
    def __init__(self):
        try:
            self.config = ConfigManager()
            self.user_service = UserService()
            self.visitor_service = VisitorService()
            self.oauth_service = OAuthService()
            logger.info("Aplicación inicializada correctamente")
        except Exception as e:
            logger.error(f"Error al inicializar la aplicación: {e}")
            raise

    def main(self, page: ft.Page):
        page.title = "DTKAPP by Crisoull"
        page.theme_mode = self.config.get_theme_mode()

        def route_change(route):
            page.views.clear()

            if page.route == "/" or page.route == "/login":
                page.views.append(LoginView(page).get_view())
            elif page.route == "/admin":
                page.views.append(AdminView(page, self.visitor_service, self.user_service).get_view())
            elif page.route == "/guest":
                page.views.append(GuestView(page, self.visitor_service, self.user_service).get_view())
            elif page.route == "/classifier":
                page.views.append(ClassifierView(page, self.config).get_view())  # Pasar config
            elif page.route == "/user-management":
                page.views.append(UserManagementView(page).get_view())
            elif page.route.startswith("/oauth/"):
                asyncio.create_task(self.handle_oauth_callback(page))

            page.update()

        def view_pop(view):
            page.views.pop()
            top_view = page.views[-1]
            page.go(top_view.route)

        page.on_route_change = route_change
        page.on_view_pop = view_pop
        page.go(page.route)

    async def handle_oauth_callback(self, page: ft.Page):
        parts = page.route.split('/')
        if len(parts) != 4:
            page.go("/login")
            return

        provider = parts[2]
        code = parts[3]

        user_info = await self.oauth_service.handle_oauth_callback(provider, code)

        if user_info:
            page.go("/guest")  # OAuth users start as guests
        else:
            page.go("/login")

if __name__ == "__main__":
    app = FaceRecognitionApp()
    ft.app(target=app.main, port=8550)
    #    ft.app(target=app.main, assets_dir="assets", view=ft.WEB_BROWSER)