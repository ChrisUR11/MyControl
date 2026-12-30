# MyControl

Aplicación web y PWA de control de finanzas personales (en colones `₡`), construida principalmente con **Python**, **NiceGUI** y **Firebase (Firestore + Auth)**.

## Estructura actual (Fase 6)

```text
MyControl/
├── main.py                              # Punto de entrada de NiceGUI + rutas PWA
├── requirements.txt                     # Dependencias del proyecto
├── .env.example                         # Plantilla de variables de entorno
├── .gitignore                           # Archivos excluidos de Git (.env, llaves, .nicegui)
├── static/
│   ├── manifest.json                    # Manifiesto PWA
│   ├── sw.js                            # Service Worker base
│   └── icons/
│       └── icon.svg                     # Ícono vectorial de la app
└── app/
    ├── config.py                        # Configuración central desde .env
    ├── firebase_client.py               # Conexión segura a Firestore
    ├── services/
    │   ├── analytics_service.py         # Motor de tendencias y predicciones separando fijos vs diarios
    │   ├── auth_service.py              # Registro, inicio de sesión y reglas de contraseña
    │   ├── categories.py                # Categorías y medios de pago (SINPE, Tarjeta, etc.)
    │   ├── fixed_expense_service.py     # Gastos fijos mensuales, vencimientos y pago en 1 toque
    │   └── transaction_service.py       # CRUD y consulta multi-mes de gastos y entradas
    ├── ui/
    │   ├── layout.py                    # Layout responsivo + perfil y cierre de sesión
    │   ├── loading.py                   # Pantalla y botones de carga reutilizables
    │   ├── session.py                   # Sesión de usuario y protección de rutas
    │   └── transactions_view.py         # Vista compartida para Gastos y Entradas
    ├── pages/
    │   ├── auth.py                      # Pantalla pública de acceso (/acceso)
    │   ├── dashboard.py                 # Resumen mensual real + alertas de gastos fijos (/)
    │   ├── expenses.py                  # Gestión de gastos (/gastos)
    │   ├── fixed_expenses.py            # Gestión de gastos fijos (/gastos-fijos)
    │   ├── income.py                    # Gestión de entradas (/entradas)
    │   ├── predictions.py               # Pronóstico inteligente + simulador de ahorro (/predicciones)
    │   ├── trends.py                    # Gráficos interactivos de tendencias (/tendencias)
    │   └── placeholders.py              # Sección próxima (/personalizacion)
    └── utils/
        ├── dates.py                     # Meses y fechas en español
        └── formatting.py                # Formato de moneda en colones (₡)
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
