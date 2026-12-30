# MyControl

Aplicación web y PWA de control de finanzas personales (en colones `₡`), construida principalmente con **Python**, **NiceGUI** y **Firebase (Firestore + Auth)**.

## Estructura actual (Fase 4)

```text
MyControl/
├── main.py                         # Punto de entrada de NiceGUI + rutas PWA
├── requirements.txt                # Dependencias del proyecto
├── .env.example                    # Plantilla de variables de entorno
├── .gitignore                      # Archivos excluidos de Git (.env, llaves, .nicegui)
├── static/
│   ├── manifest.json               # Manifiesto PWA
│   ├── sw.js                       # Service Worker base
│   └── icons/
│       └── icon.svg                # Ícono vectorial de la app
└── app/
    ├── config.py                   # Configuración central desde .env
    ├── firebase_client.py          # Conexión segura a Firestore
    ├── services/
    │   ├── auth_service.py         # Registro, inicio de sesión y reglas de contraseña
    │   ├── categories.py           # Categorías de gastos/entradas y medios de pago (SINPE, etc.)
    │   └── transaction_service.py  # CRUD de gastos y entradas por usuario en Firestore
    ├── ui/
    │   ├── layout.py               # Layout responsivo + perfil y cierre de sesión
    │   ├── loading.py              # Pantalla y botones de carga reutilizables
    │   ├── session.py              # Sesión de usuario y protección de rutas
    │   └── transactions_view.py    # Vista interactiva compartida para Gastos y Entradas
    ├── pages/
    │   ├── auth.py                 # Pantalla pública de acceso (/acceso)
    │   ├── dashboard.py            # Resumen financiero real del mes (/)
    │   ├── expenses.py             # Gestión de gastos (/gastos)
    │   ├── income.py               # Gestión de entradas (/entradas)
    │   └── placeholders.py         # Secciones próximas (fijos, tendencias, predicciones, ajustes)
    └── utils/
        ├── dates.py                # Meses y fechas en español
        └── formatting.py           # Formato de moneda en colones (₡)
```

## Cómo ejecutarlo localmente

1. **Activar el entorno virtual** (PowerShell):
   ```powershell
   .\.venv\Scripts\Activate.ps1
   ```
2. **Iniciar la aplicación**:
   ```powershell
   python main.py
   ```
   Luego abre `http://localhost:8080`.
