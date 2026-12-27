#!/usr/bin/env python3
"""Publica las páginas de venta de los libros en aldenquesada.org/<libro>/.

El código vive SOLO en este repositorio (metodo/). Este script lo copia, sin tocarlo, a una carpeta por libro
del repositorio `encurtador`, que es el que atiende aldenquesada.org; solo cambia título, descripción y la
vista previa del enlace, que salen de la base. Los textos de la página se leen de la base al abrir: cambiar un
texto no necesita este script; cambiar metodo/, config.js o analytics/ sí.

uso: python3 herramientas/publicar_dominio.py            genera, hace commit y push
     python3 herramientas/publicar_dominio.py --revisar  solo dice si aldenquesada.org quedó atrás (código 1)
"""
import html, json, re, shutil, subprocess, sys, tempfile, urllib.request
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
REPO = 'https://github.com/AldenQuesada/encurtador.git'
DOMINIO = 'https://aldenquesada.org'
FUERA = {'media'}   # el video se lee de su dirección completa, guardada en la base

cfg = (RAIZ / 'config.js').read_text()
URL = re.search(r"url:\s*'([^']+)'", cfg)[1]
ANON = re.search(r"anon:\s*'([^']+)'", cfg)[1]
LIBROS = {a or b: c for a, b, c in re.findall(r"(?:'([\w-]+)'|(\w+)):\s*'([\w-]+)'", re.search(r'libros:\s*\{([^}]*)\}', cfg)[1])}


def ficha(slug):
    req = urllib.request.Request(f'{URL}/rest/v1/quiz_templates?select=schema&slug=eq.{slug}&active=eq.true',
                                 headers={'apikey': ANON, 'Authorization': f'Bearer {ANON}'})
    return json.load(urllib.request.urlopen(req, timeout=30))[0]['schema']['tsl_es']


def portada(carpeta, slug):
    t, s = ficha(slug), (RAIZ / 'metodo/index.html').read_text()
    e = lambda x: html.escape(x, quote=True)
    titulo = t.get('titulo_pagina') or html.unescape(re.search(r'<title>(.*?)</title>', s)[1])
    desc = t.get('descricao_pagina') or html.unescape(re.search(r'<meta name="description" content="([^"]*)">', s)[1])
    capa, dire = (t.get('heroi') or {}).get('capa') or '', f'{DOMINIO}/{carpeta}/'
    s, n = re.subn(r'<title>.*?</title>', lambda _: f'<title>{e(titulo)}</title>', s, count=1)
    s, m = re.subn(r'<meta name="description" content="[^"]*">', lambda _: (
        f'<meta name="description" content="{e(desc)}">\n<link rel="canonical" href="{dire}">\n'
        f'<meta property="og:type" content="website">\n<meta property="og:url" content="{dire}">\n'
        f'<meta property="og:title" content="{e(titulo)}">\n<meta property="og:description" content="{e(desc)}">'
        + (f'\n<meta property="og:image" content="{e(capa)}">' if capa else '')), s, count=1)
    assert n == m == 1, 'cambió la cabecera de metodo/index.html'
    return s


def generar(destino):
    shutil.copy(RAIZ / 'config.js', destino / 'config.js')
    for origen, nombre in [(RAIZ / 'analytics', 'analytics')] + [(RAIZ / 'metodo', c) for c in LIBROS]:
        shutil.rmtree(destino / nombre, ignore_errors=True)
        shutil.copytree(origen, destino / nombre, ignore=lambda _, xs: [x for x in xs if x in FUERA or x.startswith('.')])
    for c, slug in LIBROS.items():
        (destino / c / 'index.html').write_text(portada(c, slug), encoding='utf-8')


def main():
    git = lambda *a: subprocess.run(['git', '-C', str(d), *a], check=True, capture_output=True, text=True).stdout
    with tempfile.TemporaryDirectory() as tmp:
        d = Path(tmp) / 'dominio'
        subprocess.run(['git', 'clone', '-q', '--depth', '1', REPO, str(d)], check=True)
        generar(d)
        git('add', '-A')
        cambios = git('status', '--short').strip()
        if not cambios:
            return print('aldenquesada.org está al día')
        print(cambios)
        if '--revisar' in sys.argv:
            sys.exit('aldenquesada.org quedó atrás: correr sin --revisar')
        origen = subprocess.run(['git', '-C', str(RAIZ), 'rev-parse', '--short', 'HEAD'], capture_output=True, text=True).stdout.strip()
        git('commit', '-qm', f'Páginas de los libros desde test-insomnio {origen}\n\nCo-Authored-By: Claude Opus 5.6 <noreply@anthropic.com>')
        git('push', '-q')
        print('publicado:', *(f'{DOMINIO}/{c}/' for c in LIBROS))


if __name__ == '__main__':
    main()
