#!/usr/bin/env python3
"""
Simple Notes web app using only Python standard library (WSGI).
Run with: python app.py
"""
import os
import json
from wsgiref.simple_server import make_server
from urllib.parse import parse_qs
from html import escape
from time import time
from pathlib import Path
import datetime, random

BASE_DIR = Path(__file__).resolve().parent
DATA_FILE = BASE_DIR / "data" / "notes.json"

def ensure_data_file():
    DATA_FILE.parent.mkdir(parents=True, exist_ok=True)
    if not DATA_FILE.exists():
        DATA_FILE.write_text("[]", encoding="utf-8")

def load_notes():
    ensure_data_file()
    try:
        with open(DATA_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
            if not isinstance(data, list):
                return []
            return data
    except Exception:
        return []

def save_notes(notes):
    ensure_data_file()
    tmp = DATA_FILE.with_suffix(".tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(notes, f, indent=2, ensure_ascii=False)
        f.flush()
        try:
            os.fsync(f.fileno())
        except Exception:
            pass
    os.replace(tmp, DATA_FILE)
    return True

def render_template(title, body):
    return f"""<!doctype html>
<html lang="es">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width,initial-scale=1">
  <title>{escape(title)}</title>
  <link rel="stylesheet" href="/static/styles.css">
</head>
<body>
<div class="container">
  <h1>{escape(title)}</h1>
  {body}
  <footer class="footer"><small>Notas — Sin base de datos • Guardadas en fichero</small></footer>
</div>
</body>
</html>
"""

def redirect(location):
    return ("302 Found", [("Location", location)], b"")

def wsgi_read_post(environ):
    try:
        size = int(environ.get("CONTENT_LENGTH") or 0)
    except Exception:
        size = 0
    body = environ['wsgi.input'].read(size) if size else b""
    params = parse_qs(body.decode("utf-8"))
    return params

def application(environ, start_response):
    method = environ.get("REQUEST_METHOD", "GET").upper()
    path = environ.get("PATH_INFO", "/")
    query = parse_qs(environ.get("QUERY_STRING", ""))
    if path.startswith("/static/"):
        file_path = BASE_DIR / path.lstrip("/")
        if file_path.exists() and file_path.is_file():
            content = file_path.read_bytes()
            ctype = "text/css" if file_path.suffix==".css" else "application/octet-stream"
            headers = [("Content-Type", ctype), ("Content-Length", str(len(content)))]
            start_response("200 OK", headers)
            return [content]
        start_response("404 Not Found", [("Content-Type","text/plain; charset=utf-8")])
        return [b"Not found"]

    if path in ("/", "/index"):
        notes = load_notes()
        body = []
        body.append('<form action="/add" method="post" class="new-note">\n<textarea name="content" placeholder="Escribe una nueva nota..." required></textarea>\n<div class="row"><button type="submit">Añadir nota</button></div>\n</form>')
        if not notes:
            body.append('<p class="empty">No hay notas todavía.</p>')
        else:
            body.append('<ul class="notes">')
            for n in notes:
                nid = escape(str(n.get("id","")))
                created = escape(n.get("created_str",""))
                content = escape(n.get("content","")).replace("\n","<br>")
                body.append(f'''
<li class="note">
  <div class="meta">
    <span class="date">{created}</span>
    <div class="actions">
      <form action="/up" method="post" class="inline"><input type="hidden" name="id" value="{nid}"><button type="submit" title="Subir al inicio">&uarr;</button></form>
      <a class="edit" href="/edit?id={nid}" title="Editar">Editar</a>
      <form action="/delete" method="post" class="inline" onsubmit="return confirm('¿Eliminar esta nota?');"><input type="hidden" name="id" value="{nid}"><button type="submit" title="Papelera">Borrar</button></form>
    </div>
  </div>
  <div class="content">{content}</div>
</li>
''')
            body.append('</ul>')
        content = render_template("Notas (python)", "\n".join(body))
        start_response("200 OK", [("Content-Type", "text/html; charset=utf-8")])
        return [content.encode("utf-8")]

    if path == "/add" and method == "POST":
        params = wsgi_read_post(environ)
        content = params.get("content", [""])[0].strip()
        if content:
            notes = load_notes()
            ts = int(time())
            note = {
                "id": f"{ts}{random.randint(100,999)}",
                "content": content,
                "created_at": ts,
                "created_str": datetime.datetime.fromtimestamp(ts).strftime("%Y-%m-%d %H:%M")
            }
            notes.insert(0, note)
            save_notes(notes)
        start_response(*redirect("/"))
        return [b""]

    if path == "/edit" and method == "GET":
        nid = query.get("id", [""])[0]
        notes = load_notes()
        note = next((n for n in notes if str(n.get("id"))==nid), None)
        if not note:
            start_response(*redirect("/"))
            return [b""]
        body = f'''
<form action="/edit" method="post" class="edit-note">
<input type="hidden" name="id" value="{escape(str(note['id']))}">
<textarea name="content" required>{escape(note.get("content",""))}</textarea>
<div class="row"><button type="submit">Guardar</button> <a class="button ghost" href="/">Cancelar</a></div>
</form>
'''
        content = render_template("Editar nota", body)
        start_response("200 OK", [("Content-Type", "text/html; charset=utf-8")])
        return [content.encode("utf-8")]

    if path == "/edit" and method == "POST":
        params = wsgi_read_post(environ)
        nid = params.get("id", [""])[0]
        content_new = params.get("content", [""])[0]
        notes = load_notes()
        for n in notes:
            if str(n.get("id")) == nid:
                n["content"] = content_new
                break
        save_notes(notes)
        start_response(*redirect("/"))
        return [b""]

    if path == "/delete" and method == "POST":
        params = wsgi_read_post(environ)
        nid = params.get("id", [""])[0]
        notes = load_notes()
        notes = [n for n in notes if str(n.get("id")) != nid]
        save_notes(notes)
        start_response(*redirect("/"))
        return [b""]

    if path == "/up" and method == "POST":
        params = wsgi_read_post(environ)
        nid = params.get("id", [""])[0]
        notes = load_notes()
        found = None
        for i, n in enumerate(notes):
            if str(n.get("id")) == nid:
                found = n
                del notes[i]
                break
        if found:
            notes.insert(0, found)
            save_notes(notes)
        start_response(*redirect("/"))
        return [b""]

    start_response("404 Not Found", [("Content-Type","text/plain; charset=utf-8")])
    return [b"Not found"]

if __name__ == "__main__":
    port = int(os.environ.get("PORT", "8080"))
    print(f"Starting server on http://0.0.0.0:{port}")
    from wsgiref.simple_server import make_server
    with make_server("0.0.0.0", port, application) as httpd:
        try:
            httpd.serve_forever()
        except KeyboardInterrupt:
            print("Shutting down")
