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
app.config.update(
    SECRET_KEY=os.environ.get('FLASK_SECRET_KEY') or secrets.token_hex(32),
    VK_APP_ID=os.environ.get('VK_APP_ID'),
    VK_REDIRECT_URI=os.environ.get('VK_REDIRECT_URI', 'http://127.0.0.1:5000/auth/vk/callback'),
    SESSION_COOKIE_SAMESITE='Lax',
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


@app.get('/auth/vk')
def login():
    if not app.config['VK_APP_ID']:
        flash('Вход ещё не настроен: в настройках сервера нужен VK_APP_ID.')
        return redirect(url_for('magic'))
    state, verifier = secrets.token_urlsafe(32), secrets.token_urlsafe(48)
    session['pending'] = [state, verifier, time.time()]
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b'=').decode()
    params = dict(client_id=app.config['VK_APP_ID'], redirect_uri=app.config['VK_REDIRECT_URI'],
                  response_type='code', state=state, code_challenge=challenge, code_challenge_method='S256')
    return redirect('https://id.vk.com/authorize?' + urlencode(params))


@app.get('/auth/vk/callback')
def callback():
    pending = session.pop('pending', None)
    args = request.args
    if (not pending or time.time() - pending[2] > 600 or
            not secrets.compare_digest(args.get('state', '').encode(), pending[0].encode())):
        flash('Сеанс входа истёк. Попробуй ещё раз.')
    elif args.get('error') or not args.get('code') or not args.get('device_id'):
        flash('Вход не завершён. Можно попробовать ещё раз.')
    else:
        data = dict(grant_type='authorization_code', client_id=app.config['VK_APP_ID'],
                    redirect_uri=app.config['VK_REDIRECT_URI'], code_verifier=pending[1],
                    state=pending[0], code=args['code'], device_id=args['device_id'])
        try:
            with urlopen('https://id.vk.com/oauth2/auth', data=urlencode(data).encode(), timeout=10) as result:
                token = json.load(result)
            if not isinstance(token, dict) or not token.get('access_token') or not token.get('user_id'):
                raise ValueError('VK ID did not confirm login')
        except (OSError, ValueError):
            flash('VK ID не подтвердил вход. Попробуй ещё раз.')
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
