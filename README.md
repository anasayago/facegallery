# FaceGallery

Visor de imágenes local con detección y búsqueda por rostros. Corre completamente en tu PC — sin nube, sin suscripciones, sin compartir tus fotos con nadie.

![Python](https://img.shields.io/badge/python-3.10+-blue)
![License](https://img.shields.io/badge/license-MIT-green)
![Platform](https://img.shields.io/badge/platform-macOS%20%7C%20Windows%20%7C%20Linux-lightgrey)

## ✨ Funcionalidades

- 🖼️ **Galería** con miniaturas y visor de fotos
- 👤 **Detección automática de rostros** con InsightFace
- 🏷️ **Etiquetado de personas** — manual o automático
- 🔍 **Búsqueda por persona** — filtra fotos por una o varias personas
- 👥 **Modo exclusivo** — fotos donde aparecen solo las personas seleccionadas
- 📅 **Filtro por fecha** — usando metadatos EXIF
- 📁 **Filtro por carpeta**
- ⚡ **Indexación incremental** — solo procesa fotos nuevas en cada ejecución
- 🔒 **100% local** — tus fotos nunca salen de tu PC

## 🖥️ Requisitos

- Python 3.10 o superior
- ~500MB de espacio para los modelos de IA (se descargan automáticamente)

## 🚀 Instalación

```bash
# 1. Clona el repositorio
git clone https://github.com/tu-usuario/facegallery.git
cd facegallery

# 2. Crea un entorno virtual
python -m venv venv

# 3. Actívalo
# macOS/Linux:
source venv/bin/activate
# Windows:
venv\Scripts\activate

# 4. Instala las dependencias
pip install -r requirements.txt
```

## 📖 Uso

### 1. Indexar tus fotos

```bash
python indexer.py /ruta/a/tus/fotos
```

Escanea la carpeta, crea miniaturas y lee metadatos EXIF. Es incremental — puedes ejecutarlo varias veces y solo procesará las fotos nuevas.

### 2. Detectar rostros

```bash
python face_detector.py
```

Detecta automáticamente todos los rostros en las fotos indexadas. La primera vez puede tardar dependiendo del número de fotos. También es incremental.

### 3. Arrancar el servidor

```bash
python server.py
```

Abre tu navegador en `http://127.0.0.1:5000`

### 4. Etiquetar personas

1. Ve a **Por persona** en el panel lateral
2. Añade nombres con el botón **+**
3. Abre una foto y haz clic en los chips de rostros para asignar nombres
4. Etiqueta ~3 fotos por persona

### 5. Reconocimiento automático

Una vez etiquetadas algunas fotos por persona:

```bash
# Simula sin guardar cambios
python recognizer.py --dry-run

# Aplica el reconocimiento
python recognizer.py

# Ajusta el umbral si hay falsos positivos (default: 0.45)
python recognizer.py --threshold=0.35
```

## 📁 Estructura del proyecto

```
facegallery/
├── database.py        # Esquema SQLite
├── indexer.py         # Escaneo de fotos e indexación incremental
├── face_detector.py   # Detección de rostros con InsightFace
├── recognizer.py      # Reconocimiento automático por similitud
├── server.py          # API REST con Flask
├── requirements.txt
├── frontend/
│   ├── index.html
│   └── static/
│       ├── app.js
│       └── style.css
└── database/          # Generado automáticamente
    ├── facegallery.db
    ├── thumbnails/
    └── faces/
```

## ⚙️ Configuración

El umbral de reconocimiento controla qué tan estricto es el sistema:

| Umbral | Comportamiento |
|--------|---------------|
| 0.35   | Muy estricto — pocos falsos positivos |
| 0.45   | Equilibrado (recomendado) |
| 0.55   | Permisivo — reconoce más pero puede equivocarse |

## 🛠️ Solución de problemas

**El navegador no carga la app**
Asegúrate de usar `http://` (no `https://`) y la IP `127.0.0.1:5000` en lugar de `localhost`.

**La detección de rostros es lenta**
Normal en CPU. Para 10.000 fotos puede tardar 1-3 horas la primera vez. Después es incremental.

**Errores `Invalid SOS parameters for sequential JPEG`**
Son avisos normales — algunas fotos tienen JPEG no estándar. El sistema las salta automáticamente.

## 📄 Licencia

MIT — libre para usar, modificar y distribuir.
