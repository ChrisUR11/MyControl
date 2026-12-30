# MyControl

Aplicación web y PWA instalable de control de finanzas personales (en colones `₡`), construida con **Python**, **NiceGUI** y **Firebase (Firestore + Authentication)**.

## Funcionalidades incluidas

1. **Cuentas multi-usuario seguras (`/acceso`)**: registro con cuadro interactivo de requisitos de contraseña en tiempo real, inicio de sesión, recuperación por correo y datos aislados por usuario.
2. **Resumen mensual en tiempo real (`/`)**: disponible del mes, entradas, gastos, avance de tus metas mensuales, alertas de compromisos fijos pendientes y últimos movimientos.
3. **Gastos (`/gastos`) y Entradas (`/entradas`)**: registro, edición, eliminación, búsqueda instantánea, filtro por categoría y medios de pago cotidianos (**SINPE Móvil**, **Tarjeta**, **Transferencia**, **Efectivo**).
4. **Gastos fijos mensuales (`/gastos-fijos`)**: gestión de pagos recurrentes con día de cobro, pausa temporal y botón **Registrar pago** sincronizado automáticamente con tus gastos del mes.
5. **Tendencias (`/tendencias`)**: gráficos interactivos de evolución mensual (6 o 12 meses), distribución por categoría, ritmo día a día y uso por medio de pago.
6. **Predicciones (`/predicciones`)**: pronóstico inteligente de cierre de mes (separando pagos fijos de compras diarias), tope diario sugerido, simulador interactivo de ahorro y proyección a 3 meses.
7. **Personalización (`/personalizacion`)**: nombre de perfil, modo claro/oscuro, 5 colores de acento, tope mensual de gastos, meta de ahorro y creación de categorías personalizadas con íconos.

## Estructura del proyecto

```text
MyControl/
├── main.py                              # Punto de entrada de NiceGUI + rutas PWA
├── requirements.txt                     # Dependencias del proyecto
├── .env.example                         # Plantilla de variables de entorno
├── .gitignore                           # Archivos excluidos de Git (.env, llaves, .nicegui)
├── static/
│   ├── manifest.json                    # Manifiesto PWA instalable
│   ├── sw.js                            # Service Worker
│   └── icons/
│       └── icon.svg                     # Ícono vectorial con símbolo ₡
└── app/
    ├── config.py                        # Configuración central desde .env
    ├── firebase_client.py               # Conexión segura a Firestore
    ├── services/
    │   ├── analytics_service.py         # Motor de tendencias y predicciones
    │   ├── auth_service.py              # Registro, login y reglas de contraseña
    │   ├── categories.py                # Categorías base y medios de pago
    │   ├── fixed_expense_service.py     # Gastos fijos y sincronización de pagos
    │   ├── preferences_service.py       # Tema, color, metas y categorías propias
    │   └── transaction_service.py       # CRUD y consulta multi-mes de movimientos
    ├── ui/
    │   ├── layout.py                    # Layout responsivo (compu + cel) + modo oscuro
    │   ├── loading.py                   # Pantalla y botones de carga reutilizables
    │   ├── session.py                   # Sesión cifrada y caché de preferencias
    │   └── transactions_view.py         # Vista compartida para Gastos y Entradas
    ├── pages/
    │   ├── auth.py                      # Pantalla de acceso (/acceso)
    │   ├── dashboard.py                 # Tablero principal (/)
    │   ├── expenses.py                  # Gastos (/gastos)
    │   ├── fixed_expenses.py            # Gastos fijos (/gastos-fijos)
    │   ├── income.py                    # Entradas (/entradas)
    │   ├── predictions.py               # Predicciones (/predicciones)
    │   ├── settings.py                  # Personalización (/personalizacion)
    │   └── trends.py                    # Tendencias (/tendencias)
    └── utils/
        ├── dates.py                     # Fechas y meses en español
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
