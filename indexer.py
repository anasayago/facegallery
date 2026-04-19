import os
import sqlite3
from datetime import datetime
from PIL import Image, ExifTags
from database import get_connection, init_db

# Extensiones de imagen soportadas
SUPPORTED_EXTENSIONS = {".jpg", ".jpeg", ".png", ".gif", ".bmp", ".webp", ".tiff"}

# Carpeta donde se guardan las miniaturas
THUMBNAIL_DIR = os.path.join(os.path.dirname(__file__), "database", "thumbnails")
THUMBNAIL_SIZE = (300, 300)


def ensure_thumbnail_dir():
    os.makedirs(THUMBNAIL_DIR, exist_ok=True)


def get_exif_date(image):
    """Extrae la fecha de captura de los metadatos EXIF."""
    try:
        exif_data = image._getexif()
        if not exif_data:
            return None
        for tag_id, value in exif_data.items():
            tag = ExifTags.TAGS.get(tag_id, tag_id)
            if tag == "DateTimeOriginal":
                dt = datetime.strptime(value, "%Y:%m:%d %H:%M:%S")
                return dt.isoformat()
    except Exception:
        return None
    return None


def create_thumbnail(image, photo_id):
    """Crea una miniatura y la guarda en disco."""
    try:
        thumb = image.copy()
        thumb.thumbnail(THUMBNAIL_SIZE, Image.LANCZOS)
        if thumb.mode in ("RGBA", "P"):
            thumb = thumb.convert("RGB")
        thumb_path = os.path.join(THUMBNAIL_DIR, f"{photo_id}.jpg")
        thumb.save(thumb_path, "JPEG", quality=85)
        return thumb_path
    except Exception as e:
        print(f"  ⚠️  No se pudo crear miniatura: {e}")
        return None


def load_existing_files(conn):
    """Carga en memoria todas las rutas ya indexadas para comparación rápida."""
    cursor = conn.cursor()
    cursor.execute("SELECT filepath, size_bytes FROM photos")
    return {row["filepath"]: row["size_bytes"] for row in cursor.fetchall()}


def index_photo(filepath, conn):
    """Indexa una sola foto en la base de datos."""
    filename   = os.path.basename(filepath)
    folder     = os.path.dirname(filepath)
    size_bytes = os.path.getsize(filepath)

    try:
        image = Image.open(filepath)
        width, height = image.size
        taken_at = get_exif_date(image) if hasattr(image, "_getexif") else None
    except Exception as e:
        print(f"  ⚠️  No se pudo abrir {filename}: {e}")
        return None

    cursor = conn.cursor()

    try:
        cursor.execute("""
            INSERT OR IGNORE INTO photos
                (filepath, filename, folder, taken_at, width, height, size_bytes)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (filepath, filename, folder, taken_at, width, height, size_bytes))
        conn.commit()

        cursor.execute("SELECT id FROM photos WHERE filepath = ?", (filepath,))
        row = cursor.fetchone()
        if not row:
            return None
        photo_id = row["id"]

        thumb_path = create_thumbnail(image, photo_id)
        if thumb_path:
            cursor.execute("UPDATE photos SET thumbnail = ? WHERE id = ?",
                           (thumb_path, photo_id))
            conn.commit()

        return photo_id

    except Exception as e:
        print(f"  ⚠️  Error indexando {filename}: {e}")
        return None


def scan_directory(root_path):
    """Escanea una carpeta recursivamente e indexa solo las fotos nuevas."""
    if not os.path.exists(root_path):
        print(f"❌ La ruta no existe: {root_path}")
        return

    print(f"\n🔍 Escaneando: {root_path}")
    ensure_thumbnail_dir()
    init_db()

    conn = get_connection()

    # Carga rutas ya indexadas en memoria — comparación O(1)
    existing = load_existing_files(conn)
    print(f"📦 Fotos ya indexadas: {len(existing)}")

    total   = 0
    new     = 0
    skipped = 0
    errors  = 0

    for dirpath, _, filenames in os.walk(root_path):
        for filename in filenames:
            ext = os.path.splitext(filename)[1].lower()
            if ext not in SUPPORTED_EXTENSIONS:
                continue

            filepath = os.path.join(dirpath, filename)
            total += 1

            # ── CLAVE: salta si ya existe con el mismo tamaño ──
            if filepath in existing:
                current_size = os.path.getsize(filepath)
                if existing[filepath] == current_size:
                    skipped += 1
                    continue
                # Si el tamaño cambió, la foto fue modificada → reindexar

            if total % 100 == 0:
                print(f"  📸 Revisadas: {total} | Nuevas: {new} | Saltadas: {skipped}")

            result = index_photo(filepath, conn)
            if result:
                new += 1
            else:
                errors += 1

    conn.close()

    print(f"\n✅ Indexación completada:")
    print(f"   📸 Total encontradas : {total}")
    print(f"   ✨ Nuevas indexadas  : {new}")
    print(f"   ⏭️  Ya existían       : {skipped}")
    print(f"   ⚠️  Errores          : {errors}")


if __name__ == "__main__":
    import sys
    if len(sys.argv) < 2:
        print("Uso: python indexer.py <ruta_al_disco>")
        print("Ejemplo: python indexer.py /Volumes/MiDisco")
        sys.exit(1)

    scan_directory(sys.argv[1])
