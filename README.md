# MyControl

Aplicación web y PWA de control de finanzas personales (en colones `₡`), construida principalmente con **Python**, **NiceGUI** y **Firebase (Firestore + Auth)**.

## Estructura actual (Fase 3)

```text
MyControl/
├── main.py                     # Punto de entrada de NiceGUI + rutas PWA
├── requirements.txt            # Dependencias del proyecto
├── .env.example                # Plantilla de variables de entorno
├── .gitignore                  # Archivos excluidos de Git (incluye .env y llaves)
├── static/
│   ├── manifest.json           # Manifiesto PWA
│   ├── sw.js                   # Service Worker base
│   └── icons/
│       └── icon.svg            # Ícono vectorial de la app
└── app/
    ├── config.py               # Configuración central desde .env
    ├── firebase_client.py      # Conexión segura a Firestore
    ├── services/
    │   └── auth_service.py     # Registro, inicio de sesión y recuperación con mensajes amigables
    ├── ui/
    │   ├── layout.py           # Layout responsivo + perfil y cierre de sesión
    │   └── session.py          # Sesión de usuario y protección de rutas
    ├── pages/
    │   ├── auth.py             # Pantalla pública de acceso (/acceso)
    │   ├── dashboard.py        # Panel principal personalizado por usuario
    │   └── placeholders.py     # Secciones protegidas por sesión
    └── utils/
        └── formatting.py       # Formato de moneda en colones (₡)
```

## Cómo ejecutarlo localmente

1. **Crear y activar el entorno virtual** (PowerShell):
   ```powershell
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   ```
2. **Instalar dependencias**:
   ```powershell
   pip install -r requirements.txt
   ```
3. **Configurar Firebase**:
   - Copia `.env.example` como `.env`.
   - En [Firebase Console](https://console.firebase.google.com/), crea/elige el proyecto `MyControl`.
   - Habilita **Firestore Database** y **Authentication → Correo electrónico/contraseña**.
   - Guarda la clave privada de cuenta de servicio en `secrets/serviceAccountKey.json`.
   - Copia la **Clave de API web** en `FIREBASE_WEB_API_KEY` dentro de `.env`.
4. **Iniciar la aplicación**:
   ```powershell
   python main.py
   ```
   Luego abre `http://localhost:8080`.
