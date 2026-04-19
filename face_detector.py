import os
import numpy as np
from insightface.app import FaceAnalysis
from database import get_connection

FACES_DIR = os.path.join(os.path.dirname(__file__), "database", "faces")


def ensure_faces_dir():
    os.makedirs(FACES_DIR, exist_ok=True)


def load_model():
    print("🤖 Cargando modelo de detección de rostros...")
    app = FaceAnalysis(providers=["CPUExecutionProvider"])
    app.prepare(ctx_id=0, det_size=(640, 640))
    print("✅ Modelo cargado.")
    return app


def load_processed_photos(conn):
    """Carga en memoria los IDs de fotos que ya tienen detección de rostros."""
    cursor = conn.cursor()
    cursor.execute("SELECT DISTINCT photo_id FROM faces")
    return {row["photo_id"] for row in cursor.fetchall()}


def detect_faces_in_photo(app, photo_id, filepath):
    import cv2
    try:
        img = cv2.imread(filepath)
        if img is None:
            return 0

        faces = app.get(img)
        if not faces:
            return 0

        conn   = get_connection()
        cursor = conn.cursor()
        count  = 0

        for i, face in enumerate(faces):
            bbox = face.bbox.astype(int)
            x, y, x2, y2 = bbox
            w = x2 - x
            h = y2 - y

            encoding   = face.embedding.astype(np.float32).tobytes()
            confidence = float(face.det_score)

            face_img  = img[max(0, y):y2, max(0, x):x2]
            face_path = os.path.join(FACES_DIR, f"{photo_id}_{i}.jpg")
            if face_img.size > 0:
                cv2.imwrite(face_path, face_img)

            cursor.execute("""
                INSERT INTO faces
                    (photo_id, bbox_x, bbox_y, bbox_w, bbox_h, encoding, confidence)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            """, (photo_id, int(x), int(y), int(w), int(h), encoding, confidence))
            count += 1

        conn.commit()
        conn.close()
        return count

    except Exception as e:
        print(f"  ⚠️  Error en {filepath}: {e}")
        return 0


def run_face_detection():
    ensure_faces_dir()

    conn = get_connection()

    # Carga IDs ya procesados en memoria
    processed = load_processed_photos(conn)
    print(f"📦 Fotos ya procesadas: {len(processed)}")

    cursor = conn.cursor()
    cursor.execute("SELECT id, filepath, filename FROM photos ORDER BY id")
    all_photos = cursor.fetchall()
    conn.close()

    # Filtra solo las no procesadas
    pending = [r for r in all_photos if r["id"] not in processed]

    if not pending:
        print("✅ Todas las fotos ya tienen detección de rostros.")
        return

    print(f"👤 Fotos pendientes: {len(pending)}")
    print("   (Puedes interrumpir con Ctrl+C y continuar después)\n")

    app         = load_model()
    total_faces = 0

    for i, row in enumerate(pending, 1):
        faces_found  = detect_faces_in_photo(app, row["id"], row["filepath"])
        total_faces += faces_found

        if i % 50 == 0 or i == len(pending):
            print(f"  [{i}/{len(pending)}] {row['filename']} — {faces_found} rostro(s) | Total: {total_faces}")

    print(f"\n✅ Detección completada:")
    print(f"   📸 Fotos procesadas  : {len(pending)}")
    print(f"   ⏭️  Ya existían       : {len(processed)}")
    print(f"   👤 Rostros detectados: {total_faces}")


if __name__ == "__main__":
    run_face_detection()
