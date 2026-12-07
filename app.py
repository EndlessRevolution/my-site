from pathlib import Path
import base64
import hashlib
import json
import os
import secrets
import time
from urllib.parse import urlencode
from urllib.request import urlopen

from flask import Flask, flash, get_flashed_messages, redirect, render_template, request, send_from_directory, session, url_for


ROOT = Path(__file__).resolve().parent
app = Flask(__name__, static_folder=None, template_folder=str(ROOT / 'magic'))
YANDEX_REDIRECT_URI = os.environ.get('YANDEX_REDIRECT_URI', 'http://127.0.0.1:5000/auth/yandex/callback')
app.config.update(
    SECRET_KEY=os.environ.get('FLASK_SECRET_KEY') or secrets.token_hex(32),
    YANDEX_CLIENT_ID=os.environ.get('YANDEX_CLIENT_ID'),
    YANDEX_CLIENT_SECRET=os.environ.get('YANDEX_CLIENT_SECRET'),
    YANDEX_REDIRECT_URI=YANDEX_REDIRECT_URI,
    SESSION_COOKIE_SAMESITE='Lax',
    SESSION_COOKIE_SECURE=YANDEX_REDIRECT_URI.startswith('https://'),
)


@app.after_request
def private_pages(response):
    if request.path.startswith(('/magic', '/auth/')):
        response.headers['Cache-Control'] = 'no-store'
        response.headers['Referrer-Policy'] = 'no-referrer'
    return response


@app.get('/')
def home():
    return send_from_directory(ROOT, 'index.html')


@app.get('/magic/')
def magic():
    return render_template('index.html', reveal=session.pop('reveal', False),
                           messages=get_flashed_messages())


@app.get('/auth/yandex')
def login():
    if not (app.config['YANDEX_CLIENT_ID'] and app.config['YANDEX_CLIENT_SECRET']):
        flash('Вход через Яндекс пока не настроен.')
        return redirect(url_for('magic'))
    state, verifier = secrets.token_urlsafe(32), secrets.token_urlsafe(48)
    session['pending'] = [state, verifier, time.time()]
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b'=').decode()
    params = dict(client_id=app.config['YANDEX_CLIENT_ID'], redirect_uri=app.config['YANDEX_REDIRECT_URI'],
                  response_type='code', scope='login:info', state=state,
                  code_challenge=challenge, code_challenge_method='S256')
    return redirect('https://oauth.yandex.ru/authorize?' + urlencode(params))


@app.get('/auth/yandex/callback')
def callback():
    pending = session.pop('pending', None)
    args = request.args
    if (not pending or time.time() - pending[2] > 600 or
            not secrets.compare_digest(args.get('state', '').encode(), pending[0].encode())):
        flash('Сеанс входа истёк. Попробуй ещё раз.')
    elif args.get('error') or not args.get('code'):
        flash('Вход не завершён. Можно попробовать ещё раз.')
    else:
        data = dict(grant_type='authorization_code', client_id=app.config['YANDEX_CLIENT_ID'],
                    client_secret=app.config['YANDEX_CLIENT_SECRET'], code_verifier=pending[1], code=args['code'])
        try:
            with urlopen('https://oauth.yandex.ru/token', data=urlencode(data).encode(), timeout=10) as result:
                token = json.load(result)
            if not isinstance(token, dict) or not token.get('access_token') or token.get('error'):
                raise ValueError('Yandex did not confirm login')
        except (OSError, ValueError):
            flash('Яндекс не подтвердил вход. Попробуй ещё раз.')
        else:
            session['reveal'] = True
    return redirect(url_for('magic'))


@app.get('/css/<path:name>')
def styles(name):
    return send_from_directory(ROOT / 'css', name)


@app.get('/img/<path:name>')
def images(name):
    return send_from_directory(ROOT / 'img', name)


@app.get('/magic/<path:name>')
def game_asset(name):
    if name not in {'game.js', 'game.css'}:
        return '', 404
    return send_from_directory(ROOT / 'magic', name)
