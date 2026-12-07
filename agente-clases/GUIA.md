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

## Paso 0. Conseguir las grabaciones (Windows, sin opción de descarga)

En la UAI las clases se graban en **Blackboard Collaborate** (dentro de UAIOnline Ultra). Si no te aparece "Descargar", grabás el audio vos mientras reproducís la grabación (o mientras estás en la clase en vivo, que no te cuesta tiempo extra). Usalo solo para estudiar y no lo compartas.

**Con la Barra de juegos de Windows (ya viene instalada):**

1. Configuración (Win + I) → **Juegos** → **Capturas**:
   - **Duración máxima de grabación**: 4 horas (viene en 2 h y cortaría clases largas).
   - **Capturar audio al grabar**: activado, con la opción de grabar **todo el audio del sistema** (no solo el del juego).
   - Ahí mismo ves la carpeta donde se guardan: `Vídeos\Capturas`.
2. Abrí la grabación de la clase en el navegador y hacé clic adentro del video.
3. Apretá **Win + Alt + R** para empezar a grabar. Dale play. Al terminar, **Win + Alt + R** otra vez.
4. Mové el archivo de `Vídeos\Capturas` a `Clases\<Materia>\` y renombralo, por ejemplo `2026-11-12 Unidad 4.mp4`.

Tips:
- Dejá el volumen de Windows prendido (podés bajarlo, pero no en silencio, o se graba mudo). Cerrá Spotify, WhatsApp Web, etc., para que no se metan sonidos.
- El reproductor de Collaborate permite subir la velocidad. A **1,25x** Whisper transcribe bien y ahorrás 25% del tiempo; las marcas `[hh:mm:ss]` quedan en tiempo acelerado (multiplicalas por 1,25 para ubicarte en el video). A 2x la transcripción empeora: no lo recomiendo.
- Vale la pena pedir que habiliten la descarga: es una casilla que el profe activa en la configuración de la sesión (o escribile a soportebbcollaborate@uai.edu.ar). Si la habilitan, te ahorrás todo este paso.

### Tus materias (nombres de carpeta)

Creá estas carpetas dentro de `Clases\`. Cada una se vuelve el cuaderno "UAI · <nombre>":

| Carpeta | Prioridad | Qué más subir al mismo cuaderno |
|---|---|---|
| `Programación 2` | Alta (recuperatorio) | Consignas y parciales viejos, código de ejemplo |
| `Metodologías de Desarrollo de Sistemas 2` | Alta (recuperatorio) | Diapositivas y apuntes de la cátedra |
| `Programación Orientada a Objetos` | Media | Diapositivas, ejercicios |
| `Sistemas de Computación 1` | Media | Diapositivas, apuntes |
| `Laboratorio de Cálculo` | Media | PDF de guías de ejercicios resueltos |
| `Cálculo Infinitesimal` | Media | PDF de teoría y prácticos (muy importante, ver abajo) |

**Ojo con Cálculo:** la transcripción solo tiene lo que el profe *dice*. Lo que escribe en el pizarrón o en la pantalla (fórmulas, desarrollos) no queda. Para Cálculo Infinitesimal y Laboratorio de Cálculo, el audio sirve para "¿qué dijo que entra?" y "¿qué tipo de ejercicio va a tomar?", pero subí también los PDF de teoría y práctica al cuaderno. Para Programación y Metodologías, el audio solo ya rinde mucho.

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
