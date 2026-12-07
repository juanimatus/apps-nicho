# Agente de clases → NotebookLM: guía paso a paso

Ponés las grabaciones en una carpeta por materia, corrés un comando (o le decís a Claude Code "procesá las clases") y cada clase termina transcripta, con marcas de tiempo, como fuente en el cuaderno **"UAI · <Materia>"** de NotebookLM. Después en ese cuaderno preguntás "¿qué dijo el profe del parcial?" y te responde citando la parte exacta, con el minuto de la grabación.

No tenés que escribir código. Solo vas a copiar y pegar comandos en la terminal y crear dos claves.

---

## Cómo funciona (la arquitectura)

```
Clases/
  Base de Datos/clase01.mp4   ──┐
  Redes/clase03.m4a           ──┤
                                ▼
 1. ffmpeg: saca el audio y lo corta en partes de 10 min (gratis, en tu compu)
 2. Groq Whisper (whisper-large-v3-turbo): transcribe en español con tiempos
 3. Arma un .md: "[00:47:12] el parcial entra hasta normalización..."
 4. API oficial de NotebookLM: crea el cuaderno "UAI · Base de Datos" si no existe y sube el .md
 5. Anota la clase en procesados.json para no repetirla
```

Además queda una copia de cada transcripción en `Transcripciones/<Materia>/`, que podés abrir, buscar con Ctrl+F o subir a mano.

## Costos y límites (verificados en diciembre 2026)

| Pieza | Costo | Límites que importan |
|---|---|---|
| ffmpeg | Gratis | Ninguno |
| Groq Whisper turbo | US$0,04 por hora de audio. Tiene plan gratis con tope por hora y por día | 25 MB por archivo en el plan gratis (el agente corta en partes de 10 min, ~2,4 MB, así que no te afecta). Si llegás al tope, el agente espera y sigue solo |
| API de NotebookLM (Gemini Notebook API) | Gratis mientras esté en *Public Preview* | Solo cuentas Google **personales** (la de la UAI no sirve si es de Workspace). 50 fuentes por cuaderno en el plan gratis, 100 cuadernos. 1 MB de texto por fuente (una clase de 2 h son ~150 KB) |

Ejemplo realista: 4 materias, 1 clase de 2 h por semana, 16 semanas = 128 horas de audio. Pagando Groq serían unos **US$5 por cuatrimestre**; con el plan gratis, $0 si procesás pocas clases por día. Con una clase por fuente, cada cuaderno usa ~16 de las 50 fuentes.

**Ojo:** la API de NotebookLM está en *preview*. Google puede cambiarla. Si un día falla, corré `python agente.py --solo-md` y subí los .md a mano (arrastrarlos al cuaderno tarda 30 segundos).

---

## Paso 0. Conseguir las grabaciones

La UAI usa **Blackboard Collaborate** dentro de UAIOnline Ultra. En la sección de grabaciones de cada materia, si el profe habilitó "permitir descargas", aparece la opción de descargar el MP4. Si no aparece:

1. Pedile al profe (o a soportebbcollaborate@uai.edu.ar) que habilite la descarga de grabaciones. Es una casilla en la configuración de la sesión.
2. Como alternativa, grabá solo el audio mientras mirás la grabación (por ejemplo con OBS o la grabadora de Windows). Usalo solo para estudiar, sin compartirlo.

Guardá cada archivo en `Clases/<Nombre de la materia>/`. El nombre de la carpeta es el nombre del cuaderno.

## Paso 1. Instalar Python y ffmpeg (una sola vez)

**Windows:** abrí "Terminal" (o PowerShell) y pegá:

```
winget install Python.Python.3.12
winget install Gyan.FFmpeg
```

Cerrá y volvé a abrir la terminal. Después, parado en la carpeta `agente-clases`:

```
pip install -r requirements.txt
```

**Mac:** instalá [Homebrew](https://brew.sh) y corré `brew install python ffmpeg`, después `pip3 install -r requirements.txt`.

## Paso 2. Clave de Groq (transcripción)

1. Entrá a https://console.groq.com, creá cuenta (sirve con Google).
2. Menú **API Keys** → **Create API Key** → copiala.
3. En la carpeta `agente-clases`, copiá el archivo `.env.ejemplo`, renombralo a `.env`, abrilo con el Bloc de notas y reemplazá `pegá_acá_tu_clave` por tu clave.

## Paso 3. Acceso a NotebookLM (la parte más larga, 10 minutos, una sola vez)

Usá tu **cuenta personal de Gmail** en todo este paso.

1. Entrá una vez a https://notebook.google.com (o notebooklm.google.com) con esa cuenta, para que exista tu perfil.
2. Entrá a https://console.cloud.google.com → arriba, selector de proyectos → **Proyecto nuevo** → nombre `agente-clases` → **Crear**.
3. Buscá **"Gemini Notebook API"** (o `notebook.googleapis.com`) en la barra de búsqueda → **Habilitar**.
4. Menú **APIs y servicios → Pantalla de consentimiento de OAuth** (o "Google Auth Platform"):
   - **Branding:** nombre de la app `Agente clases`, tu mail como soporte y contacto.
   - **Público:** Externo. En **Usuarios de prueba**, agregá tu propio Gmail.
   - **Acceso a datos:** **Agregar o quitar permisos** → pegá `https://www.googleapis.com/auth/notebook` → Agregar → Guardar.
5. **Clientes** → **Crear cliente** → tipo **App de escritorio** → Crear → **Descargar JSON**.
6. Renombrá ese archivo a `client_secret.json` y ponelo dentro de `agente-clases`.

## Paso 4. Probar

```
python agente.py --probar
```

La primera vez se abre el navegador: entrá con tu Gmail y aceptá. Google te va a avisar que la app "no está verificada": es tu propia app, tocá **Continuar**. Tiene que decir `ffmpeg: OK`, `GROQ_API_KEY: OK` y `NotebookLM: OK`.

## Paso 5. Usarlo

```
python agente.py
```

Procesa solo lo nuevo. Podés correrlo cada vez que bajás clases. Otras opciones:

- `python agente.py --solo-md`: transcribe pero no sube (para subir a mano).

Con **Claude Code**: abrí la carpeta `agente-clases` y decile "procesá las clases nuevas". El archivo `CLAUDE.md` le explica qué hacer y cómo buscar "qué dijo el profe de X" en las transcripciones.

## Paso 6. Preguntar

En NotebookLM, abrí "UAI · Base de Datos" y preguntá, por ejemplo:

- "¿Qué dijo el profe sobre qué entra en el parcial? Citá la clase y el minuto."
- "Armame un resumen de los temas que el profe marcó como importantes para el final."
- "Haceme 10 preguntas tipo examen con lo que se dio en las clases 3 a 6."

La cita te lleva al párrafo, y la marca `[hh:mm:ss]` te dice en qué minuto del video buscarlo.

---

## ¿Y si lo hago más simple?

- **Sin transcribir:** NotebookLM acepta audios (mp3, m4a, wav) directamente y los transcribe solo. Es la opción "cero instalación": bajás la clase, sacás el audio y lo arrastrás al cuaderno. Lo que perdés: las marcas de minuto, la copia de texto en tu compu y la automatización. Para probar si te sirve el método, arrancá así esta semana.
- **Con Make:** se puede (Google Drive "Watch Files" → HTTP a Groq → HTTP con OAuth a la API de NotebookLM), pero no lo recomiendo para esto. Los videos de clase pesan cientos de MB y superan el tamaño de archivo que Make maneja en planes chicos, cortar audio en Make no se puede, y una clase de 2 h consume varias operaciones. El script local hace todo gratis.

## Problemas comunes

| Mensaje | Qué hacer |
|---|---|
| `Falta ffmpeg` | Repetí el paso 1 y reabrí la terminal |
| `NotebookLM respondió 403 ... WORKSPACE_ACCOUNT_NOT_SUPPORTED` | Usaste la cuenta de la facu. Repetí el paso 3 con tu Gmail personal y borrá `token.json` |
| `NotebookLM respondió 404` al crear cuaderno | No entraste nunca a NotebookLM con esa cuenta (paso 3.1) |
| `access_denied` en el navegador | No te agregaste como usuario de prueba (paso 3.4) |
| Groq pide esperar | Es el límite del plan gratis; el agente espera solo |
