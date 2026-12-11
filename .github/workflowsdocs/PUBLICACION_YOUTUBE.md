# Publicación automática en YouTube · Nova News

Todo se hace desde el navegador. Costo: $0.

## 1. Datos de cada video (youtube.json)

Cada Versión (Release) debe tener adjuntos: el video `.mp4`, la miniatura y un archivo `youtube.json`:

```json
{
  "titulo": "Título del video (máx. 100 caracteres)",
  "descripcion": "Descripción con fuentes…",
  "etiquetas": ["noticias", "chile", "economía"],
  "miniatura": "miniatura.jpg",
  "para_ninos": false,
  "privacidad": "public",
  "fecha_publicacion": "2026-12-12T08:30",
  "categoria": "25"
}
```

- `fecha_publicacion` es opcional (hora de Chile). Si está vacía, se publica apenas el video queda aprobado.
- `privacidad`: `public`, `unlisted` o `private`. `categoria` 25 = Noticias y política.
- Si falta algo obligatorio, el video **no** se publica y el motivo aparece en la Versión y en el aviso del iPhone.

## 2. Crear el acceso a YouTube (una sola vez)

1. Entra a console.cloud.google.com → crea un proyecto llamado `nova-news`.
2. Menú **APIs y servicios → Biblioteca** → busca **YouTube Data API v3** → **Habilitar**.
3. **Pantalla de consentimiento de OAuth**: tipo *Externo*, pon tu correo, agrégate como usuario de prueba y luego pulsa **Publicar app** (pasar a *En producción*). Si queda en *Prueba*, el acceso caduca a los 7 días.
4. **Credenciales → Crear credenciales → ID de cliente de OAuth** → tipo *Aplicación web* → en URI de redireccionamiento pon `https://developers.google.com/oauthplayground` → guarda el **ID de cliente** y el **Secreto**.
5. Abre developers.google.com/oauthplayground → engranaje ⚙️ → marca *Use your own OAuth credentials* → pega ID y secreto.
6. En el cuadro de la izquierda escribe estos dos permisos y pulsa **Authorize APIs** (entra con la cuenta dueña del canal):
   `https://www.googleapis.com/auth/youtube.upload https://www.googleapis.com/auth/youtube`
7. Pulsa **Exchange authorization code for tokens** y copia el **Refresh token**.
8. Verifica tu canal en youtube.com/verify (por teléfono): sin esto YouTube no permite miniaturas personalizadas.

## 3. Guardar las claves en GitHub

Repositorio `nova-news` → **Settings → Secrets and variables → Actions**:

- Pestaña *Secrets* → **New repository secret**: `YT_CLIENT_ID`, `YT_CLIENT_SECRET`, `YT_REFRESH_TOKEN` y, si quieres avisos en el iPhone, `NTFY_TOPIC` (tu tema de ntfy).
- Pestaña *Variables* → **New repository variable**: `PUBLICACION_YOUTUBE_ACTIVA` = `no` (modo prueba).

## 4. Subir los archivos

Con **Add file → Upload files** sube:
- `.github/workflows/publicar-youtube.yml`
- `scripts/publicar_youtube.py`
- `docs/PUBLICACION_YOUTUBE.md`

## 5. Probar y activar

1. Pestaña **Actions → Publicar en YouTube → Run workflow**.
2. Abre la ejecución: el resumen muestra cada video aprobado como ✅ listo, ⏳ programado o ❌ con lo que falta. En modo prueba no se sube nada.
3. Cuando el resumen esté bien, cambia la variable `PUBLICACION_YOUTUBE_ACTIVA` a `si`.

Para apagarlo en cualquier momento, vuelve a poner `no`.

## Dónde queda el resultado

- En la descripción de cada Versión: enlace de YouTube o el error.
- En `publicaciones/registro.json`: historial completo (estado, enlace, fecha, nota).
- En el iPhone vía ntfy, si configuraste `NTFY_TOPIC`.
