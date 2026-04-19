import numpy as np
from database import get_connection

THRESHOLD = 0.45


def load_encoding(blob):
    if blob is None:
        return None
    return np.frombuffer(blob, dtype=np.float32)


def cosine_distance(a, b):
    a = a / (np.linalg.norm(a) + 1e-6)
    b = b / (np.linalg.norm(b) + 1e-6)
    return 1.0 - np.dot(a, b)


def run_recognition(threshold=THRESHOLD, dry_run=False):
    conn   = get_connection()
    cursor = conn.cursor()

    # 1. Rostros etiquetados como referencia
    cursor.execute("""
        SELECT f.id, f.person_id, f.encoding, pe.name
        FROM faces f
        JOIN people pe ON pe.id = f.person_id
        WHERE f.person_id IS NOT NULL
          AND f.encoding IS NOT NULL
    """)
    labeled = cursor.fetchall()

    if not labeled:
        print("❌ No hay rostros etiquetados. Etiqueta al menos 3 fotos por persona primero.")
        conn.close()
        return

    print(f"📚 Rostros de referencia: {len(labeled)}")

    # Agrupa encodings por persona
    people_encodings = {}
    for row in labeled:
        pid  = row["person_id"]
        name = row["name"]
        enc  = load_encoding(row["encoding"])
        if enc is None:
            continue
        if pid not in people_encodings:
            people_encodings[pid] = {"name": name, "encodings": []}
        people_encodings[pid]["encodings"].append(enc)

    print(f"👥 Personas conocidas: {len(people_encodings)}")
    for pid, data in people_encodings.items():
        print(f"   • {data['name']}: {len(data['encodings'])} referencia(s)")

    # 2. Solo rostros SIN etiquetar y que no fueron procesados antes
    cursor.execute("""
        SELECT f.id, f.encoding, p.filename
        FROM faces f
        JOIN photos p ON p.id = f.photo_id
        WHERE f.person_id IS NULL
          AND f.encoding IS NOT NULL
    """)
    unlabeled = cursor.fetchall()

    if not unlabeled:
        print("\n✅ No hay rostros sin etiquetar.")
        conn.close()
        return

    print(f"\n🔍 Rostros a reconocer: {len(unlabeled)}")
    print(f"   Umbral: {threshold}\n")

    matched   = 0
    unmatched = 0

    for row in unlabeled:
        face_id  = row["id"]
        enc      = load_encoding(row["encoding"])
        filename = row["filename"]

        if enc is None:
            continue

        best_pid      = None
        best_name     = None
        best_distance = float("inf")

        for pid, data in people_encodings.items():
            distances = [cosine_distance(enc, ref) for ref in data["encodings"]]
            avg_dist  = np.mean(distances)
            if avg_dist < best_distance:
                best_distance = avg_dist
                best_pid      = pid
                best_name     = data["name"]

        if best_distance <= threshold:
            matched += 1
            print(f"  ✅ {filename} → {best_name} (dist: {best_distance:.3f})")
            if not dry_run:
                cursor.execute(
                    "UPDATE faces SET person_id = ? WHERE id = ?",
                    (best_pid, face_id)
                )
        else:
            unmatched += 1
            print(f"  ❓ {filename} → sin coincidencia (dist: {best_distance:.3f})")

    if not dry_run:
        conn.commit()

    conn.close()

    print(f"\n{'[SIMULACIÓN] ' if dry_run else ''}✅ Reconocimiento completado:")
    print(f"   ✅ Etiquetados automáticamente : {matched}")
    print(f"   ❓ Sin coincidencia            : {unmatched}")

    if dry_run:
        print("\n   Ejecuta sin --dry-run para aplicar los cambios.")


if __name__ == "__main__":
    import sys
    dry_run   = "--dry-run" in sys.argv
    threshold = THRESHOLD

    for arg in sys.argv:
        if arg.startswith("--threshold="):
            threshold = float(arg.split("=")[1])

    if dry_run:
        print("🔎 Modo simulación — no se guardarán cambios\n")

    run_recognition(threshold=threshold, dry_run=dry_run)
