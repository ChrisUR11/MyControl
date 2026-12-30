# MyControl

Aplicación web y **PWA instalable** de control de finanzas personales (en colones `₡`), construida con **Python**, **NiceGUI** y **Firebase (Firestore + Authentication)**.

## Funcionalidades incluidas

1. **Cuentas multi-usuario seguras (`/acceso`)**: registro con cuadro interactivo de requisitos de contraseña en tiempo real, inicio de sesión, recuperación por correo y datos aislados por usuario.
2. **Resumen mensual en tiempo real (`/`)**: disponible del mes, entradas, gastos, avance de metas mensuales, alertas de compromisos fijos pendientes, últimos movimientos y exportación a Excel.
3. **Gastos (`/gastos`) y Entradas (`/entradas`)**: registro, edición, eliminación, búsqueda instantánea, filtro por categoría con subtotal filtrado, exportación a Excel (`.csv`) y medios de pago cotidianos (**SINPE Móvil**, **Tarjeta**, **Transferencia**, **Efectivo**).
4. **Gastos fijos mensuales (`/gastos-fijos`)**: pagos recurrentes con día de cobro, pausa temporal y botón **Registrar pago** sincronizado automáticamente con tus gastos del mes.
5. **Tendencias (`/tendencias`)**: gráficos interactivos de evolución mensual (6 o 12 meses), distribución por categoría, ritmo día a día y uso por medio de pago.
6. **Predicciones (`/predicciones`)**: pronóstico inteligente de cierre de mes (separando pagos fijos de compras diarias), tope diario sugerido, simulador interactivo de ahorro y proyección a 3 meses.
7. **Personalización (`/personalizacion`)**: nombre de perfil, modo claro/oscuro (con interruptor rápido Sol/Luna en la barra superior), 5 colores de acento, tope mensual de gastos, meta de ahorro y creación de categorías personalizadas con íconos.

## Cómo ejecutarlo localmente

1. **Activar el entorno virtual** (PowerShell):
   ```powershell
   .\.venv\Scripts\Activate.ps1
   ```
2. **Iniciar la aplicación**:
   ```powershell
   python main.py
   ```
   Abre `http://localhost:8080`.

## Despliegue en la nube (Render) e instalación como PWA en tu celular

1. **Asegurar las reglas de Firestore**:
   - En [Firebase Console](https://console.firebase.google.com/) → **Firestore Database → Reglas**, pega el contenido de `firestore.rules` y pulsa **Publicar**. (Nuestro servidor Python usa `firebase-admin`, así que seguirá funcionando normal mientras bloquea accesos directos externos).
2. **Crear el servicio gratuito en Render**:
   - Entra a [render.com](https://render.com/) con tu cuenta de **GitHub**.
   - Haz clic en **New + → Web Service** (o **Blueprint** para que detecte `render.yaml`) y selecciona el repositorio **`ChrisUR11/MyControl`**.
   - En **Environment Variables**, configura:
     - `FIREBASE_WEB_API_KEY`: el mismo valor que tienes en tu `.env`.
     - `FIREBASE_CREDENTIALS_JSON`: el contenido completo de tu archivo `secrets/serviceAccountKey.json`.
     - `APP_STORAGE_SECRET`: una frase larga y aleatoria (Render la genera sola si usas Blueprint).
     - `APP_RELOAD`: `false`.
3. **Instalar la PWA en tu celular**:
   - Abre la dirección `https://...onrender.com` desde tu teléfono:
     - **Android (Chrome):** toca el menú `⋮` (o el aviso inferior) → **Instalar aplicación / Agregar a la pantalla principal**.
     - **iPhone (Safari):** toca el botón **Compartir** (`↑`) → **Agregar a inicio**.
