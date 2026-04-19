import os
import json
import numpy as np
from flask import Flask, jsonify, send_file, request, send_from_directory
from database import get_connection, init_db

app = Flask(__name__, static_folder="frontend/static", static_url_path="/static")

THUMBNAIL_DIR = os.path.join(os.path.dirname(__file__), "database", "thumbnails")
FACES_DIR     = os.path.join(os.path.dirname(__file__), "database", "faces")


# ─────────────────────────────────────────────
#  FRONTEND
# ─────────────────────────────────────────────

@app.route("/")
def index():
    return send_from_directory("frontend", "index.html")


# ─────────────────────────────────────────────
#  FOTOS
# ─────────────────────────────────────────────

@app.route("/api/photos")
def list_photos():
    folder     = request.args.get("folder")
    date_from  = request.args.get("date_from")
    date_to    = request.args.get("date_to")
    person_ids = request.args.getlist("person_id", type=int)
    exclusive  = request.args.get("exclusive") == "1"
    page       = request.args.get("page", 1, type=int)
    per_page   = request.args.get("per_page", 50, type=int)

    conn   = get_connection()
    cursor = conn.cursor()

    query  = "SELECT DISTINCT p.* FROM photos p"
    params = []

    if person_ids:
        for i, pid in enumerate(person_ids):
            alias = f"f{i}"
            query += f" JOIN faces {alias} ON {alias}.photo_id = p.id AND {alias}.person_id = ?"
            params.append(pid)

    conditions = ["1=1"]

    if exclusive and person_ids:
        placeholders = ",".join("?" * len(person_ids))
        conditions.append(f"""
            p.id NOT IN (
                SELECT DISTINCT photo_id FROM faces
                WHERE person_id IS NOT NULL
                AND person_id NOT IN ({placeholders})
            )
        """)
        params.extend(person_ids)    
    
    if folder:
        conditions.append("p.folder = ?")
        params.append(folder)
    if date_from:
        conditions.append("p.taken_at >= ?")
        params.append(date_from)
    if date_to:
        conditions.append("p.taken_at <= ?")
        params.append(date_to)

    query += " WHERE " + " AND ".join(conditions)

    count_query = f"SELECT COUNT(*) FROM ({query}) AS sub"
    cursor.execute(count_query, params)
    total = cursor.fetchone()[0]

    query += " ORDER BY p.taken_at DESC, p.id DESC LIMIT ? OFFSET ?"
    params += [per_page, (page - 1) * per_page]

    cursor.execute(query, params)
    rows = cursor.fetchall()
    conn.close()

    photos = [{
        "id":         row["id"],
        "filename":   row["filename"],
        "folder":     row["folder"],
        "taken_at":   row["taken_at"],
        "width":      row["width"],
        "height":     row["height"],
        "size_bytes": row["size_bytes"],
        "thumbnail":  f"/api/thumbnail/{row['id']}",
        "url":        f"/api/photo/{row['id']}",
    } for row in rows]

    return jsonify({"photos": photos, "total": total, "page": page, "per_page": per_page})

@app.route("/api/photo/<int:photo_id>")
def serve_photo(photo_id):
    """Sirve la imagen original."""
    conn   = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT filepath FROM photos WHERE id = ?", (photo_id,))
    row = cursor.fetchone()
    conn.close()
    if not row:
        return jsonify({"error": "Foto no encontrada"}), 404
    return send_file(row["filepath"])


@app.route("/api/thumbnail/<int:photo_id>")
def serve_thumbnail(photo_id):
    """Sirve la miniatura de una foto."""
    thumb_path = os.path.join(THUMBNAIL_DIR, f"{photo_id}.jpg")
    if not os.path.exists(thumb_path):
        return jsonify({"error": "Miniatura no encontrada"}), 404
    return send_file(thumb_path)


# ─────────────────────────────────────────────
#  CARPETAS
# ─────────────────────────────────────────────

@app.route("/api/folders")
def list_folders():
    """Lista todas las carpetas indexadas."""
    conn   = get_connection()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT folder, COUNT(*) as count
        FROM photos
        GROUP BY folder
        ORDER BY folder
    """)
    rows = cursor.fetchall()
    conn.close()
    folders = [{"folder": row["folder"], "count": row["count"]} for row in rows]
    return jsonify(folders)


# ─────────────────────────────────────────────
#  PERSONAS Y ROSTROS
# ─────────────────────────────────────────────

@app.route("/api/people")
def list_people():
    """Lista todas las personas etiquetadas."""
    conn   = get_connection()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT pe.id, pe.name, COUNT(f.id) as face_count
        FROM people pe
        LEFT JOIN faces f ON f.person_id = pe.id
        GROUP BY pe.id
        ORDER BY pe.name
    """)
    rows = cursor.fetchall()
    conn.close()
    people = [{"id": row["id"], "name": row["name"], "face_count": row["face_count"]} for row in rows]
    return jsonify(people)


@app.route("/api/people", methods=["POST"])
def create_person():
    """Crea una persona nueva."""
    data = request.get_json()
    name = data.get("name", "").strip()
    if not name:
        return jsonify({"error": "Nombre requerido"}), 400
    conn   = get_connection()
    cursor = conn.cursor()
    try:
        cursor.execute("INSERT INTO people (name) VALUES (?)", (name,))
        conn.commit()
        person_id = cursor.lastrowid
        conn.close()
        return jsonify({"id": person_id, "name": name}), 201
    except Exception:
        conn.close()
        return jsonify({"error": "Ese nombre ya existe"}), 409


@app.route("/api/faces/<int:photo_id>")
def get_faces(photo_id):
    import struct
    conn   = get_connection()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT f.id, f.bbox_x, f.bbox_y, f.bbox_w, f.bbox_h,
               f.confidence, f.person_id, pe.name as person_name
        FROM faces f
        LEFT JOIN people pe ON pe.id = f.person_id
        WHERE f.photo_id = ?
    """, (photo_id,))
    rows = cursor.fetchall()
    conn.close()

    def to_int(val):
        if val is None:
            return None
        if isinstance(val, bytes):
            import struct
            return struct.unpack('<q', val)[0]
        return int(val)

    faces = []
    for row in rows:
        bx = to_int(row["bbox_x"])
        by = to_int(row["bbox_y"])
        bw = to_int(row["bbox_w"])
        bh = to_int(row["bbox_h"])

        # bbox válido solo si todos los valores existen y son positivos
        bbox = [bx, by, bw, bh] if all(v is not None and v > 0 for v in [bx, by, bw, bh]) else None

        faces.append({
            "id":          to_int(row["id"]),
            "bbox":        bbox,
            "confidence":  float(row["confidence"]) if row["confidence"] else None,
            "person_id":   row["person_id"],
            "person_name": row["person_name"],
            "crop_url":    f"/api/face_crop/{to_int(row['id'])}",
        })

    return jsonify(faces)


@app.route("/api/face_crop/<int:face_id>")
def serve_face_crop(face_id):
    """Sirve el recorte de un rostro."""
    conn   = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT photo_id FROM faces WHERE id = ?", (face_id,))
    row = cursor.fetchone()
    conn.close()
    if not row:
        return jsonify({"error": "Rostro no encontrado"}), 404
    # El recorte se guarda como {photo_id}_{index}.jpg
    # Buscamos el archivo que corresponde a este face_id
    conn   = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT id FROM faces WHERE photo_id = ? ORDER BY id", (row["photo_id"],))
    face_ids = [r["id"] for r in cursor.fetchall()]
    conn.close()
    index     = face_ids.index(face_id)
    crop_path = os.path.join(FACES_DIR, f"{row['photo_id']}_{index}.jpg")
    if not os.path.exists(crop_path):
        return jsonify({"error": "Recorte no encontrado"}), 404
    return send_file(crop_path)


@app.route("/api/faces/<int:face_id>/label", methods=["POST"])
def label_face(face_id):
    """Asigna una persona a un rostro."""
    data      = request.get_json()
    person_id = data.get("person_id")
    conn      = get_connection()
    cursor    = conn.cursor()
    cursor.execute("UPDATE faces SET person_id = ? WHERE id = ?", (person_id, face_id))
    conn.commit()
    conn.close()
    return jsonify({"ok": True})


# ─────────────────────────────────────────────
#  BÚSQUEDA POR SIMILITUD DE ROSTRO
# ─────────────────────────────────────────────

@app.route("/api/search/face/<int:person_id>")
def search_by_face(person_id):
    """Devuelve fotos que contienen a una persona etiquetada."""
    conn   = get_connection()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT DISTINCT p.id, p.filename, p.taken_at, p.folder
        FROM photos p
        JOIN faces f ON f.photo_id = p.id
        WHERE f.person_id = ?
        ORDER BY p.taken_at DESC
    """, (person_id,))
    rows = cursor.fetchall()
    conn.close()
    photos = [{
        "id":        row["id"],
        "filename":  row["filename"],
        "taken_at":  row["taken_at"],
        "folder":    row["folder"],
        "thumbnail": f"/api/thumbnail/{row['id']}",
        "url":       f"/api/photo/{row['id']}",
    } for row in rows]
    return jsonify(photos)


# ─────────────────────────────────────────────
#  ESTADÍSTICAS
# ─────────────────────────────────────────────

@app.route("/api/stats")
def stats():
    """Estadísticas generales."""
    conn   = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT COUNT(*) as total FROM photos")
    total_photos = cursor.fetchone()["total"]
    cursor.execute("SELECT COUNT(*) as total FROM faces")
    total_faces = cursor.fetchone()["total"]
    cursor.execute("SELECT COUNT(*) as total FROM people")
    total_people = cursor.fetchone()["total"]
    cursor.execute("SELECT COUNT(*) as total FROM faces WHERE person_id IS NULL")
    unlabeled = cursor.fetchone()["total"]
    conn.close()
    return jsonify({
        "total_photos":  total_photos,
        "total_faces":   total_faces,
        "total_people":  total_people,
        "unlabeled_faces": unlabeled,
    })

@app.route("/api/photos/<int:photo_id>/people", methods=["POST"])
def add_person_to_photo(photo_id):
    """Asocia una persona a una foto manualmente (sin rostro detectado)."""
    data      = request.get_json()
    person_id = data.get("person_id")
    if not person_id:
        return jsonify({"error": "person_id requerido"}), 400
    conn   = get_connection()
    cursor = conn.cursor()
    # Inserta un rostro "manual" sin bbox ni encoding
    cursor.execute("""
        INSERT INTO faces (photo_id, person_id, confidence)
        VALUES (?, ?, 1.0)
    """, (photo_id, person_id))
    conn.commit()
    conn.close()
    return jsonify({"ok": True}), 201

# ─────────────────────────────────────────────
#  ARRANQUE
# ─────────────────────────────────────────────

if __name__ == "__main__":
    init_db()
    print("\n🚀 FaceGallery corriendo en http://localhost:5000\n")
    app.run(debug=True, port=5000)
