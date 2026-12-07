#!/usr/bin/env python3
"""
Agente de clases -> NotebookLM (Gemini Notebook)

Qué hace, en orden, por cada grabación nueva que encuentra en Clases/<Materia>/:
  1. Saca el audio del video con ffmpeg (mono, liviano) y lo corta en partes de 10 min.
  2. Transcribe cada parte con Whisper (Groq, whisper-large-v3-turbo) en español.
  3. Arma un .md con marcas de tiempo [hh:mm:ss] cada pocas frases.
  4. Lo sube como fuente al cuaderno "UAI · <Materia>" en NotebookLM
     (lo crea si no existe) usando la API oficial de Gemini Notebook.
  5. Anota el archivo en procesados.json para no repetirlo nunca.

Uso:
  python agente.py                 # procesa todo lo nuevo y sube a NotebookLM
  python agente.py --solo-md       # transcribe y deja los .md en Transcripciones/, sin subir
  python agente.py --probar        # chequea que las claves y el acceso funcionen
"""
import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import requests

BASE = Path(__file__).resolve().parent
CARPETA_CLASES = Path(os.environ.get("CARPETA_CLASES", BASE / "Clases"))
CARPETA_MD = BASE / "Transcripciones"
REGISTRO = BASE / "procesados.json"
CLIENT_SECRET = BASE / "client_secret.json"
TOKEN = BASE / "token.json"

EXTENSIONES = {".mp4", ".mkv", ".webm", ".mov", ".m4a", ".mp3", ".wav", ".ogg", ".flac", ".aac"}
PREFIJO_CUADERNO = os.environ.get("PREFIJO_CUADERNO", "UAI · ")
IDIOMA = "es"
MINUTOS_POR_PARTE = 10  # 10 min a 32 kbps ~ 2,4 MB: muy debajo del límite de 25 MB de Groq

GROQ_URL = "https://api.groq.com/openai/v1/audio/transcriptions"
GROQ_MODELO = os.environ.get("GROQ_MODELO", "whisper-large-v3-turbo")
NB_API = "https://notebook.googleapis.com/v1"
NB_UPLOAD = "https://notebook.googleapis.com/upload/v1"
NB_SCOPES = ["https://www.googleapis.com/auth/notebook"]


# ---------------------------------------------------------------- utilidades
def cargar_env():
    """Lee el archivo .env (CLAVE=valor) si existe, para no tener que exportar variables."""
    env = BASE / ".env"
    if env.exists():
        for linea in env.read_text(encoding="utf-8").splitlines():
            linea = linea.strip()
            if linea and not linea.startswith("#") and "=" in linea:
                k, v = linea.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


def hms(segundos):
    s = int(segundos)
    return f"{s // 3600:02d}:{s % 3600 // 60:02d}:{s % 60:02d}"


def leer_registro():
    if REGISTRO.exists():
        return json.loads(REGISTRO.read_text(encoding="utf-8"))
    return {}


def guardar_registro(reg):
    REGISTRO.write_text(json.dumps(reg, indent=2, ensure_ascii=False), encoding="utf-8")


def clave_archivo(p: Path):
    st = p.stat()
    return f"{p.relative_to(CARPETA_CLASES)}|{st.st_size}"


def buscar_grabaciones():
    if not CARPETA_CLASES.exists():
        CARPETA_CLASES.mkdir(parents=True)
        print(f"Creé la carpeta {CARPETA_CLASES}. Adentro armá una subcarpeta por materia y poné ahí las grabaciones.")
        return []
    encontrados = []
    for materia in sorted(d for d in CARPETA_CLASES.iterdir() if d.is_dir()):
        for f in sorted(materia.rglob("*")):
            if f.is_file() and f.suffix.lower() in EXTENSIONES:
                encontrados.append((materia.name, f))
    return encontrados


# ---------------------------------------------------------------- 1. audio
def preparar_audio(origen: Path, tmp: Path):
    """Convierte a mp3 mono 16 kHz 32 kbps y lo corta en partes de MINUTOS_POR_PARTE."""
    if not shutil.which("ffmpeg"):
        sys.exit("Falta ffmpeg. Instalalo (ver GUIA.md, paso 1) y volvé a correr.")
    patron = tmp / "parte_%03d.mp3"
    cmd = [
        "ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", str(origen),
        "-vn", "-ac", "1", "-ar", "16000", "-b:a", "32k",
        "-f", "segment", "-segment_time", str(MINUTOS_POR_PARTE * 60), "-reset_timestamps", "1",
        str(patron),
    ]
    subprocess.run(cmd, check=True)
    return sorted(tmp.glob("parte_*.mp3"))


def duracion(p: Path):
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(p)],
        capture_output=True, text=True, check=True,
    ).stdout.strip()
    return float(out or 0)


# ---------------------------------------------------------------- 2. transcripción
def transcribir_parte(parte: Path, contexto: str):
    """Devuelve una lista de segmentos [{'start','end','text'}] relativos a la parte."""
    if os.environ.get("TRANSCRIPCION_FALSA"):  # solo para pruebas sin gastar créditos
        d = duracion(parte)
        return [{"start": t, "end": min(t + 30, d), "text": f"(texto de prueba {parte.name} {hms(t)})"}
                for t in range(0, int(d), 30)]
    clave = os.environ.get("GROQ_API_KEY")
    if not clave:
        sys.exit("Falta GROQ_API_KEY en el archivo .env (ver GUIA.md, paso 2).")
    for intento in range(6):
        with open(parte, "rb") as fh:
            r = requests.post(
                GROQ_URL,
                headers={"Authorization": f"Bearer {clave}"},
                files={"file": (parte.name, fh, "audio/mpeg")},
                data={
                    "model": GROQ_MODELO,
                    "language": IDIOMA,
                    "response_format": "verbose_json",
                    "timestamp_granularities[]": "segment",
                    "temperature": "0",
                    # el "prompt" ayuda a Whisper con nombres y términos de la materia
                    "prompt": contexto[:800],
                },
                timeout=600,
            )
        if r.status_code == 429:  # límite del plan gratis: esperar y reintentar
            espera = int(float(r.headers.get("retry-after", 60))) + 5
            print(f"    Groq pidió esperar {espera}s (límite de uso). Espero...")
            time.sleep(espera)
            continue
        r.raise_for_status()
        return r.json().get("segments", [])
    sys.exit("Groq siguió rechazando por límite de uso. Probá más tarde.")


def armar_markdown(materia, archivo: Path, segmentos):
    """Agrupa frases en párrafos de ~1 minuto con su marca de tiempo."""
    fecha = time.strftime("%Y-%m-%d", time.localtime(archivo.stat().st_mtime))
    lineas = [
        f"# {materia} — clase {fecha} ({archivo.stem})",
        "",
        f"- Materia: {materia}",
        f"- Grabación: {archivo.name}",
        f"- Fecha del archivo: {fecha}",
        "- Las marcas [hh:mm:ss] indican el minuto de la grabación donde se dijo cada parte.",
        "",
    ]
    bloque, inicio = [], None
    for s in segmentos:
        if inicio is None:
            inicio = s["start"]
        bloque.append(s["text"].strip())
        if s["end"] - inicio >= 60:
            lineas.append(f"[{hms(inicio)}] " + " ".join(bloque))
            lineas.append("")
            bloque, inicio = [], None
    if bloque:
        lineas.append(f"[{hms(inicio)}] " + " ".join(bloque))
    return "\n".join(lineas).strip() + "\n"


def transcribir(materia, archivo: Path):
    with tempfile.TemporaryDirectory() as t:
        partes = preparar_audio(archivo, Path(t))
        print(f"    {len(partes)} partes de hasta {MINUTOS_POR_PARTE} min")
        todos, desfase, contexto = [], 0.0, f"Clase universitaria de {materia}. Universidad Abierta Interamericana."
        for i, p in enumerate(partes, 1):
            print(f"    transcribiendo parte {i}/{len(partes)}...")
            segs = transcribir_parte(p, contexto)
            for s in segs:
                todos.append({"start": s["start"] + desfase, "end": s["end"] + desfase, "text": s["text"]})
            if segs:  # le paso a Whisper el final de la parte anterior para que siga el hilo
                contexto = " ".join(s["text"] for s in segs[-5:])
            desfase += duracion(p)
    return armar_markdown(materia, archivo, todos)


# ---------------------------------------------------------------- 3. NotebookLM
class Notebook:
    def __init__(self):
        try:
            from google.auth.transport.requests import Request
            from google.oauth2.credentials import Credentials
            from google_auth_oauthlib.flow import InstalledAppFlow
        except ImportError:
            sys.exit("Faltan librerías. Corré:  pip install -r requirements.txt")
        if not CLIENT_SECRET.exists():
            sys.exit("Falta client_secret.json al lado de agente.py (ver GUIA.md, paso 3).")
        self.proyecto = os.environ.get("GOOGLE_PROJECT_ID") or json.loads(
            CLIENT_SECRET.read_text())["installed"]["project_id"]
        creds = Credentials.from_authorized_user_file(str(TOKEN), NB_SCOPES) if TOKEN.exists() else None
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        if not creds or not creds.valid:
            # la primera vez se abre el navegador para que entres con tu cuenta de Google
            creds = InstalledAppFlow.from_client_secrets_file(str(CLIENT_SECRET), NB_SCOPES).run_local_server(port=0)
        TOKEN.write_text(creds.to_json())
        self.creds, self._Request = creds, Request
        self._cache = None

    def _h(self):
        if self.creds.expired:
            self.creds.refresh(self._Request())
            TOKEN.write_text(self.creds.to_json())
        return {"Authorization": f"Bearer {self.creds.token}", "x-goog-user-project": self.proyecto}

    def _pedir(self, metodo, url, **kw):
        for _ in range(5):
            r = requests.request(metodo, url, headers={**self._h(), **kw.pop("headers", {})}, timeout=120, **kw)
            if r.status_code == 429:
                time.sleep(30)
                continue
            if r.status_code >= 400:
                raise RuntimeError(f"NotebookLM respondió {r.status_code}: {r.text[:500]}")
            return r.json() if r.text else {}
        raise RuntimeError("NotebookLM siguió respondiendo 429 (demasiados pedidos).")

    def cuadernos(self):
        if self._cache is None:
            self._cache, token = {}, None
            while True:
                params = {"pageSize": 100, **({"pageToken": token} if token else {})}
                data = self._pedir("GET", f"{NB_API}/notebooks", params=params)
                for nb in data.get("notebooks", []):
                    self._cache[nb.get("displayName") or nb.get("display_name")] = nb["name"]
                token = data.get("nextPageToken")
                if not token:
                    break
        return self._cache

    def cuaderno_de(self, materia):
        nombre = f"{PREFIJO_CUADERNO}{materia}"
        if nombre not in self.cuadernos():
            print(f"    creando cuaderno «{nombre}»")
            nb = self._pedir("POST", f"{NB_API}/notebooks", json={"display_name": nombre})
            self._cache[nombre] = nb["name"]
        return self._cache[nombre]

    def subir_md(self, materia, titulo, contenido):
        nb = self.cuaderno_de(materia)
        datos = contenido.encode("utf-8")
        if len(datos) > 950_000:  # límite de 1 MB por fuente de texto
            contenido = datos[:950_000].decode("utf-8", "ignore")
        return self._pedir("POST", f"{NB_API}/{nb}/sources", json={
            "display_name": titulo[:500],
            "mime_type": "text/markdown",
            "text_content": {"content": contenido},
        })


# ---------------------------------------------------------------- principal
def main():
    if hasattr(sys.stdout, "reconfigure"):  # que Windows muestre bien tildes y símbolos
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    cargar_env()
    ap = argparse.ArgumentParser(description="Transcribe grabaciones de clases y las sube a NotebookLM.")
    ap.add_argument("--solo-md", action="store_true", help="no subir: dejar los .md en Transcripciones/")
    ap.add_argument("--probar", action="store_true", help="chequear claves y acceso, sin procesar nada")
    args = ap.parse_args()

    if args.probar:
        print("ffmpeg:", "OK" if shutil.which("ffmpeg") else "FALTA")
        print("GROQ_API_KEY:", "OK" if os.environ.get("GROQ_API_KEY") else "FALTA")
        if not args.solo_md:
            nb = Notebook()
            print("NotebookLM: OK, cuadernos actuales:", ", ".join(nb.cuadernos()) or "(ninguno)")
        return

    reg = leer_registro()
    pendientes = [(m, f) for m, f in buscar_grabaciones() if clave_archivo(f) not in reg]
    if not pendientes:
        print("No hay grabaciones nuevas. Poné archivos en Clases/<Materia>/ y volvé a correr.")
        return
    print(f"{len(pendientes)} grabación(es) nueva(s).")
    nb = None if args.solo_md else Notebook()

    for materia, archivo in pendientes:
        print(f"\n▶ {materia} / {archivo.name}")
        md = transcribir(materia, archivo)
        destino = CARPETA_MD / materia / f"{archivo.stem}.md"
        destino.parent.mkdir(parents=True, exist_ok=True)
        destino.write_text(md, encoding="utf-8")
        print(f"    transcripción guardada en {destino.relative_to(BASE)}")
        entrada = {"materia": materia, "md": str(destino.relative_to(BASE)), "subido": False}
        if nb:
            titulo = md.splitlines()[0].lstrip("# ").strip()
            fuente = nb.subir_md(materia, titulo, md)
            entrada.update(subido=True, fuente=fuente.get("name"))
            print(f"    ✔ subida a NotebookLM, cuaderno «{PREFIJO_CUADERNO}{materia}»")
        reg[clave_archivo(archivo)] = entrada
        guardar_registro(reg)  # se guarda tras cada clase: si se corta, retoma donde quedó

    print("\nListo.")


if __name__ == "__main__":
    main()
