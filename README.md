# Sistema de visitas con reconocimiento facial opencv- flet 0.27.0 python
## Características
## Debe registrar las visitas correspondientes a cada usuario registrando también el rostro con posibilidad de comparación de rostro y hacer la visita automática 

## Estructura del Proyecto

```
├── database/
│   └── db_manager.py
├── models/
│   └── Persona.py
│   └── user.py
│   └── visitor.py
├── services/
│   ├── __init__.py
│   ├── face_recognition_service.py
│   ├── oauth_service.py
│   └── user_service.py
│   └── visitor_service.py
├── utils/
│   ├── config_manager.py
│   ├── image_utils.py
│   └── validators.py
├── views/
│   ├── admin_view.py
│   ├── classifier_view.py
│   ├── guest_view.py
│   ├── login_view.py
│   └── user_management.py
│   └── registration_dialog.py
├── main.py
└── requirements.txt
```
