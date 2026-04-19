import sqlite3
import os

DATABASE_PATH = os.path.join(os.path.dirname(__file__), "database", "facegallery.db")


def get_connection():
    conn = sqlite3.connect(DATABASE_PATH)
    conn.row_factory = sqlite3.Row  # permite acceder a columnas por nombre
    return conn


def init_db():
    conn = get_connection()
    cursor = conn.cursor()

    # Tabla principal de fotos
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS photos (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            filepath    TEXT UNIQUE NOT NULL,   -- ruta absoluta al archivo
            filename    TEXT NOT NULL,           -- nombre del archivo
            folder      TEXT,                    -- carpeta contenedora
            taken_at    TEXT,                    -- fecha EXIF (ISO 8601)
            width       INTEGER,
            height      INTEGER,
            size_bytes  INTEGER,
            thumbnail   TEXT,                    -- ruta a la miniatura
            description TEXT,                    -- descripción generada por IA
            indexed_at  TEXT DEFAULT (datetime('now'))
        )
    """)

    # Tabla de personas (nombres que tú asignas)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS people (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            name        TEXT UNIQUE NOT NULL,
            created_at  TEXT DEFAULT (datetime('now'))
        )
    """)

    # Tabla de rostros detectados en cada foto
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS faces (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            photo_id    INTEGER NOT NULL REFERENCES photos(id),
            person_id   INTEGER REFERENCES people(id),  -- NULL hasta que etiquetes
            bbox_x      INTEGER,   -- posición del rostro en la foto (x)
            bbox_y      INTEGER,   -- posición del rostro en la foto (y)
            bbox_w      INTEGER,   -- ancho del recorte
            bbox_h      INTEGER,   -- alto del recorte
            encoding    BLOB,      -- vector numérico del rostro (para comparar)
            confidence  REAL,      -- confianza de la detección (0-1)
            detected_at TEXT DEFAULT (datetime('now'))
        )
    """)

    # Índices para búsquedas rápidas
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_photos_folder   ON photos(folder)")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_photos_taken_at ON photos(taken_at)")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_faces_person    ON faces(person_id)")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_faces_photo     ON faces(photo_id)")

    conn.commit()
    conn.close()
    print("✅ Base de datos inicializada correctamente.")


if __name__ == "__main__":
    init_db()
