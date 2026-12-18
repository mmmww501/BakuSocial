"""Local login launcher. Run with --check for a non-booking smoke test."""
import json, os, socket, subprocess, sys, time
from pathlib import Path
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parent
BASE = 'http://127.0.0.1:8001'
docker = str(Path.home()/'.docker/bin/docker')

def get(path, body=None):
    data = json.dumps(body).encode() if body else None
    req = Request(BASE+path, data=data, headers={'Content-Type':'application/json'})
    with urlopen(req, timeout=8) as response:
        return response.read()

def check():
    assert b'Baku Social' in get('/site/')
    venues = json.loads(get('/venues'))
    assert venues
    print(len(venues), 'venues')
    reply = json.loads(get('/bot/reply', {'text':"I'm into techno tonight."}))
    print(reply['text'][:180])
    assert 'techno' in reply['text'].lower() or 'Pulse Club' in reply['text']
    with urlopen('http://127.0.0.1:5678/healthz/readiness', timeout=5) as r:
        assert r.status == 200
    print('Site, database, music recommendation and n8n passed.')

def run(*args):
    return subprocess.run([docker,*args],stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,text=True,timeout=90)

def start():
    with socket.socket() as s:
        if s.connect_ex(('127.0.0.1',8001)) == 0:
            return
    if run('info','--format','{{.ServerVersion}}').returncode:
        run('desktop','start','--detach')
        for _ in range(60):
            time.sleep(2)
            if not run('info','--format','{{.ServerVersion}}').returncode:
                break
        else:
            raise SystemExit('Docker unavailable')
    for name in ['self-hosted-ai-starter-kit-postgres-1','n8n']:
        if run('inspect','-f','{{.State.Status}}',name).stdout.strip() == 'exited':
            run('start',name)
    with socket.socket() as s:
        if s.connect_ex(('127.0.0.1',8001)) == 0:
            return
    os.chdir(ROOT)
    server = subprocess.Popen([sys.executable,'-B','-m','uvicorn','api:app','--host','127.0.0.1','--port','8001','--no-access-log'])

    for _ in range(45):
        if server.poll() is not None:
            raise SystemExit(server.returncode)
        time.sleep(2)
        try:
            if b'Baku Social' in get('/'):
                break
        except OSError:
            continue
    try:
        check()
    except Exception as exc:
        print('Startup check failed:', type(exc).__name__,file=sys.stderr)
    raise SystemExit(server.wait())

if __name__ == '__main__':
    check() if '--check' in sys.argv else start()
