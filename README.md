# MyControl

Aplicación web y PWA de control de finanzas personales (en colones `₡`), construida principalmente con **Python**, **NiceGUI** y **Firebase (Firestore + Auth)**.

## Estructura inicial (Fase 1)

```text
MyControl/
├── main.py                  # Punto de entrada de NiceGUI
├── requirements.txt         # Dependencias del proyecto
├── .env.example             # Plantilla de variables de entorno
├── .gitignore               # Archivos excluidos de Git (incluye .env y llaves)
└── app/
    ├── config.py            # Carga de configuración desde .env
    ├── firebase_client.py   # Conexión segura a Firestore
    └── utils/
        └── formatting.py    # Formato de moneda en colones (₡)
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
   - En [Firebase Console](https://console.firebase.google.com/), elige el proyecto que quieras usar para MyControl.
   - Asegúrate de tener activado **Cloud Firestore** (en modo prueba mientras desarrollamos, o con reglas por usuario).
   - Ve a **Configuración del proyecto → Cuentas de servicio → Generar nueva clave privada**.
   - Guarda el archivo descargado en `secrets/serviceAccountKey.json` (esa carpeta está ignorada por Git).
   - En **Configuración del proyecto → General**, copia la **Clave de API web** y pégala en `FIREBASE_WEB_API_KEY` dentro de `.env`.
4. **Iniciar la aplicación**:
   ```powershell
   python main.py
   ```
   Luego abre `http://localhost:8080`.
