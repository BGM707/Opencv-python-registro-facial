import json
import aiohttp
from typing import Optional, Dict
from urllib.parse import urlencode
from models.user import User
from services.user_service import UserService

class OAuthService:
    def __init__(self):
        self.user_service = UserService()

        # Configuraciones OAuth para Google
        self.google_client_id = "YOUR_GOOGLE_CLIENT_ID"
        self.google_client_secret = "YOUR_GOOGLE_CLIENT_SECRET"
        self.google_redirect_uri = "http://localhost:8550/oauth/google/callback"

        # Configuraciones OAuth para GitHub
        self.github_client_id = "YOUR_GITHUB_CLIENT_ID"
        self.github_client_secret = "YOUR_GITHUB_CLIENT_SECRET"
        self.github_redirect_uri = "http://localhost:8550/oauth/github/callback"

    def get_auth_url(self, provider: str) -> str:
        """Genera la URL de autenticación según el proveedor (Google o GitHub)."""
        if provider == 'google':
            params = {
                'client_id': self.google_client_id,
                'redirect_uri': self.google_redirect_uri,
                'scope': 'openid email profile',
                'response_type': 'code',
                'access_type': 'offline',
                'prompt': 'consent'
            }
            return f"https://accounts.google.com/o/oauth2/v2/auth?{urlencode(params)}"

        elif provider == 'github':
            params = {
                'client_id': self.github_client_id,
                'redirect_uri': self.github_redirect_uri,
                'scope': 'user:email',
            }
            return f"https://github.com/login/oauth/authorize?{urlencode(params)}"

    async def _get_oauth_token(self, provider: str, code: str) -> Optional[Dict]:
        """Obtiene el token de acceso de OAuth para el proveedor especificado."""
        if provider == 'google':
            token_url = "https://oauth2.googleapis.com/token"
            data = {
                'client_id': self.google_client_id,
                'client_secret': self.google_client_secret,
                'code': code,
                'redirect_uri': self.google_redirect_uri,
                'grant_type': 'authorization_code'
            }
        elif provider == 'github':
            token_url = "https://github.com/login/oauth/access_token"
            data = {
                'client_id': self.github_client_id,
                'client_secret': self.github_client_secret,
                'code': code,
                'redirect_uri': self.github_redirect_uri
            }

        async with aiohttp.ClientSession() as session:
            async with session.post(token_url, data=data, headers={'Accept': 'application/json'}) as response:
                if response.status != 200:
                    return None
                return await response.json()

    async def _get_user_info(self, provider: str, access_token: str) -> Optional[Dict]:
        """Obtiene la información del usuario desde el proveedor de OAuth."""
        if provider == 'google':
            url = 'https://www.googleapis.com/oauth2/v2/userinfo'
        elif provider == 'github':
            url = 'https://api.github.com/user'

        headers = {'Authorization': f'Bearer {access_token}'}

        async with aiohttp.ClientSession() as session:
            async with session.get(url, headers=headers) as response:
                if response.status != 200:
                    return None
                return await response.json()

    async def handle_oauth_callback(self, provider: str, code: str) -> Optional[Dict]:
        """Procesa el callback de cualquier proveedor OAuth y crea o actualiza el usuario."""
        token_data = await self._get_oauth_token(provider, code)
        if not token_data:
            return None

        access_token = token_data.get("access_token")
        if not access_token:
            return None

        user_info = await self._get_user_info(provider, access_token)
        if not user_info:
            return None

        username = user_info.get('email') if provider == 'google' else user_info.get('login')
        user = self.user_service.get_user(username)

        if not user:
            # Si no existe el usuario, se crea uno nuevo
            user = self.user_service.create_user(
                username=username,
                password=None,  # Los usuarios OAuth no necesitan contraseña
                role='guest',
                oauth_provider=provider,
                oauth_id=user_info.get('id')
            )
        else:
            # Si el usuario existe, actualizar la información OAuth
            self.user_service.update_user_oauth_info(user.username, provider, user_info.get('id'))

        return user_info
