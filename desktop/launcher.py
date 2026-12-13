# -*- encoding: utf-8 -*-
"""
Kundrathur MSW DSS - Windows desktop launcher
=============================================
Started by the Start-menu / desktop shortcut through the bundled pythonw.exe.

* keeps user data in %LOCALAPPDATA%\\KundrathurDSS (database, uploads, log)
* copies the bundled seed database there on first run
* serves the Flask app with Waitress on 127.0.0.1 only
* opens the default browser and shows a tray icon (Open / Quit)
* a second click on the shortcut just re-opens the browser
"""
import os
import sys
import json
import shutil
import socket
import secrets
import threading
import webbrowser
import urllib.request

APP_NAME = 'Kundrathur MSW DSS'
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(os.environ.get('LOCALAPPDATA', os.path.expanduser('~')), 'KundrathurDSS')
INSTANCE_FILE = os.path.join(DATA_DIR, 'instance.json')
PREFERRED_PORT = 5000


def message_box(text, error=True):
    try:
        import ctypes
        ctypes.windll.user32.MessageBoxW(None, text, APP_NAME, 0x10 if error else 0x40)
    except Exception:
        pass


def is_running(port):
    """True if our app answers on this port."""
    try:
        with urllib.request.urlopen(f'http://127.0.0.1:{port}/dss-health', timeout=2) as r:
            return r.read().decode() == 'kundrathur-dss'
    except Exception:
        return False


def free_port():
    for port in [PREFERRED_PORT] + list(range(5001, 5050)):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            try:
                s.bind(('127.0.0.1', port))
                return port
            except OSError:
                continue
    with socket.socket() as s:
        s.bind(('127.0.0.1', 0))
        return s.getsockname()[1]


def prepare_data_dir():
    os.makedirs(os.path.join(DATA_DIR, 'uploads'), exist_ok=True)

    db_path = os.path.join(DATA_DIR, 'db.sqlite3')
    seed = os.path.join(ROOT, 'desktop', 'seed.sqlite3')
    if not os.path.exists(db_path) and os.path.exists(seed):
        shutil.copyfile(seed, db_path)

    key_file = os.path.join(DATA_DIR, 'secret.key')
    if not os.path.exists(key_file):
        with open(key_file, 'w') as f:
            f.write(secrets.token_hex(32))
    with open(key_file) as f:
        secret = f.read().strip()

    os.environ.update({
        'DEBUG': 'False',
        'DSS_DATA_DIR': DATA_DIR,
        'DATABASE_URL': 'sqlite:///' + db_path.replace('\\', '/'),
        'SECRET_KEY': secret,
    })


def main():
    os.makedirs(DATA_DIR, exist_ok=True)

    # pythonw has no console: send output to a log file
    log = open(os.path.join(DATA_DIR, 'dss.log'), 'a', encoding='utf-8', buffering=1)
    sys.stdout = sys.stderr = log

    # Already running? Just open the browser.
    try:
        with open(INSTANCE_FILE) as f:
            port = json.load(f)['port']
        if is_running(port):
            webbrowser.open(f'http://127.0.0.1:{port}/')
            return
    except Exception:
        pass

    prepare_data_dir()
    os.chdir(ROOT)
    sys.path.insert(0, ROOT)

    try:
        from run import app
        from waitress import create_server
    except Exception:
        import traceback
        traceback.print_exc()
        message_box('The DSS could not start.\n\nDetails were written to:\n'
                    + os.path.join(DATA_DIR, 'dss.log'))
        return 1

    @app.route('/dss-health')
    def _health():
        return 'kundrathur-dss'

    port = free_port()
    server = create_server(app, host='127.0.0.1', port=port, threads=8)
    threading.Thread(target=server.run, daemon=True).start()
    with open(INSTANCE_FILE, 'w') as f:
        json.dump({'port': port, 'pid': os.getpid()}, f)

    url = f'http://127.0.0.1:{port}/'
    print(f'{APP_NAME} running at {url}')
    webbrowser.open(url)

    # Tray icon keeps the process alive and lets the user quit.
    try:
        import pystray
        from PIL import Image

        def on_open(icon, item):
            webbrowser.open(url)

        def on_quit(icon, item):
            icon.stop()

        icon = pystray.Icon(
            'KundrathurDSS',
            Image.open(os.path.join(ROOT, 'desktop', 'dss.ico')),
            f'{APP_NAME} ({url})',
            menu=pystray.Menu(
                pystray.MenuItem('Open DSS in browser', on_open, default=True),
                pystray.MenuItem('Quit', on_quit),
            ),
        )
        icon.run()
    except Exception:
        import traceback
        traceback.print_exc()
        threading.Event().wait()   # no tray available: keep serving

    server.close()
    try:
        os.remove(INSTANCE_FILE)
    except OSError:
        pass
    return 0


if __name__ == '__main__':
    sys.exit(main())
