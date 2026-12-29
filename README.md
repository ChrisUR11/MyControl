# MyControl

Aplicación web y PWA de control de finanzas personales (en colones `₡`), construida principalmente con **Python**, **NiceGUI** y **Firebase (Firestore + Auth)**.

## Estructura actual (Fase 2)

```text
MyControl/
├── main.py                  # Punto de entrada de NiceGUI + rutas PWA (/sw.js, /static)
├── requirements.txt         # Dependencias del proyecto
├── .env.example             # Plantilla de variables de entorno
├── .gitignore               # Archivos excluidos de Git (incluye .env y llaves)
├── static/
│   ├── manifest.json        # Manifiesto PWA (nombre, colores, íconos, standalone)
│   ├── sw.js                # Service Worker base (cache de estáticos)
│   └── icons/
│       └── icon.svg         # Ícono vectorial de la app
└── app/
    ├── config.py            # Carga de configuración desde .env
    ├── firebase_client.py   # Conexión segura a Firestore
    ├── ui/
    │   └── layout.py        # Layout responsivo (drawer en compu + barra inferior en cel)
    ├── pages/
    │   ├── dashboard.py     # Página de Inicio (KPIs y estado de Firebase)
    │   └── placeholders.py  # Rutas base para Gastos, Entradas, Fijos, etc.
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
   - En [Firebase Console](https://console.firebase.google.com/), crea/elige el proyecto `MyControl`.
   - Habilita **Firestore Database** y **Authentication → Correo electrónico/contraseña**.
   - Descarga la clave privada (**Configuración → Cuentas de servicio → Generar nueva clave privada**) y guárdala en `secrets/serviceAccountKey.json`.
   - Copia la **Clave de API web** (**Configuración → General**) en `FIREBASE_WEB_API_KEY` dentro de `.env`.
4. **Iniciar la aplicación**:
   ```powershell
   python main.py
   ```
   Luego abre `http://localhost:8080`.
