from flask import Flask, render_template, request, redirect, url_for, flash, session, g
import mysql.connector
import os
from dotenv import load_dotenv
from werkzeug.security import generate_password_hash
from werkzeug.security import check_password_hash
from collections import namedtuple
from functools import wraps
# Cargar variables .env
load_dotenv()
DB_HOST = os.getenv("DB_HOST")
DB_NAME = os.getenv("DB_NAME")
DB_USER = os.getenv("DB_USER")
DB_PASSWORD = os.getenv("DB_PASSWORD")

app = Flask(__name__) #creacion de la aplicacion web
# Clave para flashes de mensajes (puedes cambiarla)
app.secret_key = os.getenv("SECRET_KEY", "dev-secret-change-me")

def get_db_connection(): #funcion para conectar con mysql
    return mysql.connector.connect(
        host=DB_HOST,
        database=DB_NAME,
        user=DB_USER,
        password=DB_PASSWORD
    )
@app.route("/health")
def health():
    return "OK", 200
def get_user_by_email(email):
    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute("SELECT id_user, nombre, email, contrasena FROM usuario WHERE email=%s", (email,))
    row = cur.fetchone()
    conn.close()
    return row  # (id_user, nombre, email, contrasena_hash) o None

def get_user_by_id(uid):
    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute("SELECT id_user, nombre, email FROM usuario WHERE id_user=%s", (uid,))
    row = cur.fetchone()
    conn.close()
    return row  # (id_user, nombre, email) o None

def cargar_autores_tipos():
    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute("SELECT id_user, nombre FROM usuario ORDER BY nombre;")
    autores = [namedtuple("A","id_user nombre")(*r) for r in cur.fetchall()]
    cur.execute("SELECT id_tipo, nombre_tipo FROM tipo_post ORDER BY nombre_tipo;")
    tipos = [namedtuple("T","id_tipo nombre_tipo")(*r) for r in cur.fetchall()]
    conn.close()
    return autores, tipos

def login_required(view):
    @wraps(view)
    def wrapped_view(**kwargs):
        if g.user is None:
            flash("Debes iniciar sesión.", "error")
            return redirect(url_for("login", next=request.path))
        return view(**kwargs)
    return wrapped_view

@app.before_request
def load_logged_in_user():
    uid = session.get("user_id")
    if uid is None:
        g.user = None
    else:
        row = get_user_by_id(uid)
        if row:
            g.user = {"id_user": row[0], "nombre": row[1], "email": row[2]}
        else:
            g.user = None

@app.route("/login", methods=["GET","POST"])
def login():
    if request.method == "POST":
        email = request.form.get("email","").strip().lower()
        password = request.form.get("password","")
        row = get_user_by_email(email)
        if not row:
            flash("Email no registrado.", "error")
            return redirect(url_for("login"))
        uid, nombre, e, password_hash = row
        if not check_password_hash(password_hash, password):
            flash("Contraseña incorrecta.", "error")
            return redirect(url_for("login"))
        session.clear()
        session["user_id"] = uid
        flash(f"Bienvenido, {nombre}.", "ok")
        return redirect(request.args.get("next") or url_for("index"))
    return render_template("login.html")

@app.route("/logout")
def logout():
    session.clear()
    flash("Sesión cerrada.", "ok")
    return redirect(url_for("index"))

@app.route("/")
def index():
    # Ping rápido a la BD (como teníamos)
    try:
        conn = get_db_connection()
        cur = conn.cursor()
        cur.execute("SELECT COUNT(*) FROM usuario;")
        total = cur.fetchone()[0]
        conn.close()
        #return render_template("base.html", title="Inicio", content=f"Conexión OK. Usuarios: {total}")
        return render_template("index.html", total=total)
    except mysql.connector.Error as e:
        return f"❌ Error de conexión: {e}"

# --------- USUARIOS ---------

@app.route("/usuarios")
def usuarios_list():
    """Lista usuarios (id, nombre, email)."""
    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute("SELECT id_user, nombre, email FROM usuario ORDER BY id_user DESC;")
    filas = cur.fetchall()
    conn.close()
    return render_template("usuarios_list.html", usuarios=filas)

@app.route("/usuarios/nuevo", methods=["GET", "POST"])
def usuarios_new():
    """Formulario y creación de usuario."""
    if request.method == "POST":
        nombre = request.form.get("nombre", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        # Validaciones mínimas
        if not nombre or not email or not password:
            flash("Todos los campos son obligatorios.", "error")
            return redirect(url_for("usuarios_new"))

        # Hash de contraseña (NUNCA guardes texto plano)
        password_hash = generate_password_hash(password)

        try:
            conn = get_db_connection()
            cur = conn.cursor()
            # Usamos parámetros %s: evita inyección SQL
            cur.execute("""
                INSERT INTO usuario (nombre, email, contrasena)
                VALUES (%s, %s, %s)
            """, (nombre, email, password_hash))
            conn.commit()
            conn.close()
            flash("Usuario creado correctamente.", "ok")
            return redirect(url_for("usuarios_list"))
        except mysql.connector.Error as e:
            # por ejemplo email duplicado (unique)
            flash(f"Error al crear usuario: {e}", "error")
            return redirect(url_for("usuarios_new"))
    # GET: mostrar formulario
    return render_template("usuarios_new.html")

@app.route("/usuarios/editar/<int:id_user>", methods=["GET", "POST"])
def usuarios_edit(id_user):
    conn = get_db_connection()
    cur = conn.cursor()
    if request.method == "POST":
        nombre = request.form.get("nombre", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        if not nombre or not email:
            flash("Nombre y email son obligatorios.", "error")
            return redirect(url_for("usuarios_edit", id_user=id_user))

        # Si el usuario envía password nuevo, la re-hash
        if password:
            password_hash = generate_password_hash(password)
            cur.execute("""
                UPDATE usuario SET nombre=%s, email=%s, contrasena=%s WHERE id_user=%s
            """, (nombre, email, password_hash, id_user))
        else:
            cur.execute("""
                UPDATE usuario SET nombre=%s, email=%s WHERE id_user=%s
            """, (nombre, email, id_user))

        conn.commit()
        conn.close()
        flash("Usuario actualizado.", "ok")
        return redirect(url_for("usuarios_list"))

    # GET: cargar datos existentes
    cur.execute("SELECT id_user, nombre, email FROM usuario WHERE id_user=%s", (id_user,))
    user = cur.fetchone()
    conn.close()
    if not user:
        flash("Usuario no encontrado.", "error")
        return redirect(url_for("usuarios_list"))
    return render_template("usuarios_new.html", editar=True, user=user)


@app.route("/usuarios/eliminar/<int:id_user>", methods=["POST"])
def usuarios_delete(id_user):
    try:
        conn = get_db_connection()
        cur = conn.cursor()
        cur.execute("DELETE FROM usuario WHERE id_user=%s", (id_user,))
        conn.commit()
        conn.close()
        flash("Usuario eliminado.", "ok")
    except mysql.connector.Error as e:
        flash(f"No se pudo eliminar: {e}", "error")
    return redirect(url_for("usuarios_list"))

# --------- TIPOS DE POST ---------

@app.route("/tipos")
def tipos_list():
    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute("SELECT id_tipo, nombre_tipo FROM tipo_post ORDER BY id_tipo DESC;")
    tipos = cur.fetchall()
    conn.close()
    return render_template("tipos_list.html", tipos=tipos)

@app.route("/tipos/nuevo", methods=["GET", "POST"])
def tipos_new():
    if request.method == "POST":
        nombre = request.form.get("nombre_tipo","").strip()
        if not nombre:
            flash("El nombre es obligatorio.", "error")
            return redirect(url_for("tipos_new"))
        try:
            conn = get_db_connection()
            cur = conn.cursor()
            cur.execute("INSERT INTO tipo_post (nombre_tipo) VALUES (%s)", (nombre,))
            conn.commit()
            conn.close()
            flash("Tipo creado.", "ok")
            return redirect(url_for("tipos_list"))
        except mysql.connector.Error as e:
            flash(f"No se pudo crear: {e}", "error")
            return redirect(url_for("tipos_new"))
    return render_template("tipos_new.html")

@app.route("/tipos/editar/<int:id_tipo>", methods=["GET", "POST"])
def tipos_edit(id_tipo):
    conn = get_db_connection()
    cur = conn.cursor()
    if request.method == "POST":
        nombre = request.form.get("nombre_tipo","").strip()
        if not nombre:
            flash("El nombre es obligatorio.", "error")
            return redirect(url_for("tipos_edit", id_tipo=id_tipo))
        cur.execute("UPDATE tipo_post SET nombre_tipo=%s WHERE id_tipo=%s", (nombre, id_tipo))
        conn.commit()
        conn.close()
        flash("Tipo actualizado.", "ok")
        return redirect(url_for("tipos_list"))

    cur.execute("SELECT id_tipo, nombre_tipo FROM tipo_post WHERE id_tipo=%s", (id_tipo,))
    tipo = cur.fetchone()
    conn.close()
    if not tipo:
        flash("Tipo no encontrado.", "error")
        return redirect(url_for("tipos_list"))
    return render_template("tipos_new.html", editar=True, tipo=tipo)

@app.route("/tipos/eliminar/<int:id_tipo>", methods=["POST"])
def tipos_delete(id_tipo):
    try:
        conn = get_db_connection()
        cur = conn.cursor()
        cur.execute("DELETE FROM tipo_post WHERE id_tipo=%s", (id_tipo,))
        conn.commit()
        conn.close()
        flash("Tipo eliminado.", "ok")
    except mysql.connector.Error as e:
        # Si tiene posts asociados, la FK RESTRICT no permitirá borrar
        flash(f"No se pudo eliminar: {e}", "error")
    return redirect(url_for("tipos_list"))


# --------- POSTS ---------

@app.route("/posts")
def posts_list():
    autor = request.args.get("autor")
    tipo = request.args.get("tipo")
    tema = request.args.get("tema", "").strip()
    q = request.args.get("q", "").strip()

    where = []
    params = []

    if autor:
        where.append("p.id_user = %s")
        params.append(autor)
    if tipo:
        where.append("p.id_tipo = %s")
        params.append(tipo)
    if tema:
        where.append("p.tema LIKE %s")
        params.append(f"%{tema}%")
    if q:
        # palabras clave: buscamos en título y contenido
        where.append("(p.titulo LIKE %s OR p.contenido LIKE %s)")
        params.extend([f"%{q}%", f"%{q}%"])

    sql = """
      SELECT p.id_post, p.titulo, p.tema,
             tp.nombre_tipo AS tipo,
             u.nombre AS autor
      FROM post p
      JOIN tipo_post tp ON tp.id_tipo = p.id_tipo
      JOIN usuario u ON u.id_user = p.id_user
    """
    if where:
        sql += " WHERE " + " AND ".join(where)
    sql += " ORDER BY p.id_post DESC;"

    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute(sql, params)
    rows = cur.fetchall()
    conn.close()

    PostRow = namedtuple("PostRow", "id_post titulo tema tipo autor")
    posts = [PostRow(*r) for r in rows]

    autores, tipos = cargar_autores_tipos()
    return render_template("posts_list.html", posts=posts, autores=autores, tipos=tipos)


def cargar_usuarios_tipos():
    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute("SELECT id_user, nombre, email FROM usuario ORDER BY nombre;")
    urows = cur.fetchall()
    cur.execute("SELECT id_tipo, nombre_tipo FROM tipo_post ORDER BY nombre_tipo;")
    trows = cur.fetchall()
    conn.close()
    U = namedtuple("U","id_user nombre email")
    T = namedtuple("T","id_tipo nombre_tipo")
    return [U(*r) for r in urows], [T(*r) for r in trows]

@app.route("/posts/nuevo", methods=["GET","POST"])
@login_required
def posts_new():
    if request.method == "POST":
        titulo = request.form.get("titulo","").strip()
        tema = request.form.get("tema","").strip()
        contenido = request.form.get("contenido","").strip()
        id_tipo = request.form.get("id_tipo")
        if not (titulo and tema and contenido and id_tipo):
            flash("Todos los campos son obligatorios.", "error")
            return redirect(url_for("posts_new"))
        conn = get_db_connection()
        cur = conn.cursor()
        cur.execute("""
            INSERT INTO post (id_user, id_tipo, titulo, tema, contenido)
            VALUES (%s,%s,%s,%s,%s)
        """, (g.user["id_user"], id_tipo, titulo, tema, contenido))
        conn.commit()
        conn.close()
        flash("Post creado.", "ok")
        return redirect(url_for("posts_list"))
    # combos
    _, tipos = cargar_usuarios_tipos()
    return render_template("posts_new.html", usuarios=None, tipos=tipos)  # usuarios=None oculta el select





@app.route("/posts/editar/<int:id_post>", methods=["GET","POST"])
@login_required
def posts_edit(id_post):
    # Cargar post para chequear autor
    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute("SELECT id_post, id_user, id_tipo, titulo, tema, contenido FROM post WHERE id_post=%s", (id_post,))
    row = cur.fetchone()
    if not row:
        conn.close()
        flash("Post no encontrado.", "error")
        return redirect(url_for("posts_list"))
    P = namedtuple("P","id_post id_user id_tipo titulo tema contenido")
    post = P(*row)

    if post.id_user != g.user["id_user"]:
        conn.close()
        flash("No puedes editar este post (no eres el autor).", "error")
        return redirect(url_for("posts_list"))

    if request.method == "POST":
        titulo = request.form.get("titulo","").strip()
        tema = request.form.get("tema","").strip()
        contenido = request.form.get("contenido","").strip()
        id_tipo = request.form.get("id_tipo")
        if not (titulo and tema and contenido and id_tipo):
            flash("Todos los campos son obligatorios.", "error")
            return redirect(url_for("posts_edit", id_post=id_post))
        cur.execute("""
            UPDATE post
               SET id_tipo=%s, titulo=%s, tema=%s, contenido=%s
             WHERE id_post=%s
        """, (id_tipo, titulo, tema, contenido, id_post))
        conn.commit()
        conn.close()
        flash("Post actualizado.", "ok")
        return redirect(url_for("posts_list"))

    conn.close()
    # combos
    _, tipos = cargar_usuarios_tipos()
    return render_template("posts_new.html", editar=True, post=post, usuarios=None, tipos=tipos)

@app.route("/posts/eliminar/<int:id_post>", methods=["POST"])
@login_required
def posts_delete(id_post):
    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute("SELECT id_user FROM post WHERE id_post=%s", (id_post,))
    row = cur.fetchone()
    if not row:
        conn.close()
        flash("Post no encontrado.", "error")
        return redirect(url_for("posts_list"))
    autor_id = row[0]
    if autor_id != g.user["id_user"]:
        conn.close()
        flash("No puedes eliminar este post (no eres el autor).", "error")
        return redirect(url_for("posts_list"))

    cur.execute("DELETE FROM post WHERE id_post=%s", (id_post,))
    conn.commit()
    conn.close()
    flash("Post eliminado (y comentarios en cascada).", "ok")
    return redirect(url_for("posts_list"))


@app.route("/posts/<int:id_post>")
def posts_view(id_post):
    # Datos del post (con nombres legibles)
    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute("""
      SELECT p.id_post, p.titulo, p.tema, p.contenido,
             tp.nombre_tipo AS tipo,
             u.nombre AS autor
      FROM post p
      JOIN tipo_post tp ON tp.id_tipo = p.id_tipo
      JOIN usuario u ON u.id_user = p.id_user
      WHERE p.id_post=%s
    """, (id_post,))
    r = cur.fetchone()
    if not r:
        conn.close()
        flash("Post no encontrado.", "error")
        return redirect(url_for("posts_list"))
    PostView = namedtuple("PostView","id_post titulo tema contenido tipo autor")
    post = PostView(*r)

    # Comentarios
    cur.execute("""
    SELECT c.id_com, u.nombre AS autor, c.contenido, c.id_user
    FROM comentario c
    JOIN usuario u ON u.id_user = c.id_user
    WHERE c.id_post=%s
    ORDER BY c.id_com ASC
    """, (id_post,))
    rows = cur.fetchall()
    Comment = namedtuple("Comment","id_com autor contenido id_user")
    comentarios = [Comment(*x) for x in rows]

    # Usuarios para el combo de "agregar comentario"
    cur.execute("SELECT id_user, nombre, email FROM usuario ORDER BY nombre;")
    urows = cur.fetchall()
    conn.close()
    U = namedtuple("U","id_user nombre email")
    usuarios = [U(*u) for u in urows]

    return render_template("post_view.html", post=post, comentarios=comentarios, usuarios=usuarios)


# --------- COMENTARIOS (añadir) ---------

@app.route("/posts/<int:id_post>/comentarios", methods=["POST"])
@login_required
def comments_add(id_post):
    contenido = request.form.get("contenido","").strip()
    if not contenido:
        flash("Comentario vacío.", "error")
        return redirect(url_for("posts_view", id_post=id_post))
    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute("""
      INSERT INTO comentario (id_post, id_user, contenido)
      VALUES (%s,%s,%s)
    """, (id_post, g.user["id_user"], contenido))
    conn.commit()
    conn.close()
    flash("Comentario agregado.", "ok")
    return redirect(url_for("posts_view", id_post=id_post))

@app.route("/comentarios/editar/<int:id_com>", methods=["GET","POST"])
@login_required
def comments_edit(id_com):
    conn = get_db_connection()
    cur = conn.cursor()
    # Traer comentario y post al que pertenece
    cur.execute("SELECT id_com, id_post, id_user, contenido FROM comentario WHERE id_com=%s", (id_com,))
    row = cur.fetchone()
    if not row:
        conn.close()
        flash("Comentario no encontrado.", "error")
        return redirect(url_for("posts_list"))

    id_com_db, post_id, autor_id, contenido_actual = row

    # Verificar propiedad
    if autor_id != g.user["id_user"]:
        conn.close()
        flash("No puedes editar este comentario (no eres el autor).", "error")
        return redirect(url_for("posts_view", id_post=post_id))

    if request.method == "POST":
        nuevo = request.form.get("contenido","").strip()
        if not nuevo:
            conn.close()
            flash("Contenido vacío.", "error")
            return redirect(url_for("comments_edit", id_com=id_com))
        cur.execute("UPDATE comentario SET contenido=%s WHERE id_com=%s", (nuevo, id_com))
        conn.commit()
        conn.close()
        flash("Comentario actualizado.", "ok")
        return redirect(url_for("posts_view", id_post=post_id))

    conn.close()
    # GET: mostrar formulario con el contenido actual
    return render_template("comment_edit.html", id_com=id_com, post_id=post_id, contenido=contenido_actual)

# --------- ELIMINAR COMENTARIO (solo autor) ---------
@app.route("/comentarios/eliminar/<int:id_com>", methods=["POST"])
@login_required
def comments_delete(id_com):
    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute("SELECT id_post, id_user FROM comentario WHERE id_com=%s", (id_com,))
    row = cur.fetchone()
    if not row:
        conn.close()
        flash("Comentario no encontrado.", "error")
        return redirect(url_for("posts_list"))
    post_id, autor_id = row

    if autor_id != g.user["id_user"]:
        conn.close()
        flash("No puedes eliminar este comentario (no eres el autor).", "error")
        return redirect(url_for("posts_view", id_post=post_id))

    cur.execute("DELETE FROM comentario WHERE id_com=%s", (id_com,))
    conn.commit()
    conn.close()
    flash("Comentario eliminado.", "ok")
    return redirect(url_for("posts_view", id_post=post_id))

# --------- REPORTE: Usuarios y cantidad de posts ---------

@app.route("/reportes/usuarios-posts")
def reporte_usuarios_posts():
    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute("""
        SELECT u.id_user, u.nombre, u.email, COUNT(p.id_post) AS total_posts
        FROM usuario u
        LEFT JOIN post p ON p.id_user = u.id_user
        GROUP BY u.id_user, u.nombre, u.email
        ORDER BY total_posts DESC, u.nombre ASC;
    """)
    filas = cur.fetchall()
    conn.close()
    # filas: [(id_user, nombre, email, total_posts), ...]
    return render_template("reporte_usuarios_posts.html", filas=filas)



if __name__ == "__main__":
    app.run(debug=True)