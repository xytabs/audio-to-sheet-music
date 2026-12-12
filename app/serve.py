#!/usr/bin/env python3
"""Local server for the lead-stem note corrector. Run:  python3 serve.py   then open http://127.0.0.1:8767
Serves this folder with HTTP Range support (needed for video seeking) and saves edits to notes.json (previous saves kept in backups/)."""
import http.server, json, os, re, shutil, time, sys
ROOT=os.path.dirname(os.path.abspath(__file__)); PORT=int(sys.argv[1]) if len(sys.argv)>1 else 8767
# API endpoint -> (file, key that must hold a list, default content when the file doesn't exist yet)
API={'/api/notes':('notes.json','notes',{'notes':[]})}
class H(http.server.SimpleHTTPRequestHandler):
    def __init__(s,*a,**k): super().__init__(*a,directory=ROOT,**k)
    def end_headers(s):
        if s.path.split('?')[0].endswith(('.json','.html','/')): s.send_header('Cache-Control','no-store')
        super().end_headers()
    def do_GET(s):
        ep=API.get(s.path.split('?')[0])
        if ep:
            fp=os.path.join(ROOT,ep[0]); b=open(fp,'rb').read() if os.path.exists(fp) else json.dumps(ep[2]).encode(); s.send_response(200); s.send_header('Content-Type','application/json'); s.send_header('Content-Length',str(len(b))); s.end_headers(); s.wfile.write(b); return
        rng=s.headers.get('Range'); path=s.translate_path(s.path)
        if rng and os.path.isfile(path):
            m=re.match(r'bytes=(\d*)-(\d*)',rng); size=os.path.getsize(path)
            a=int(m.group(1)) if m.group(1) else 0; b=int(m.group(2)) if m.group(2) else size-1; b=min(b,size-1)
            s.send_response(206); s.send_header('Content-Type',s.guess_type(path)); s.send_header('Accept-Ranges','bytes')
            s.send_header('Content-Range',f'bytes {a}-{b}/{size}'); s.send_header('Content-Length',str(b-a+1)); s.end_headers()
            with open(path,'rb') as f:
                f.seek(a); left=b-a+1
                while left>0:
                    d=f.read(min(65536,left))
                    if not d: break
                    try: s.wfile.write(d)
                    except (BrokenPipeError,ConnectionResetError): return
                    left-=len(d)
            return
        return super().do_GET()
    def do_POST(s):
        ep=API.get(s.path)
        if not ep: s.send_error(404); return
        body=s.rfile.read(int(s.headers.get('Content-Length',0)))
        try: d=json.loads(body); assert isinstance(d.get(ep[1]),list)
        except Exception: s.send_error(400,'bad json'); return
        p=os.path.join(ROOT,ep[0]); os.makedirs(os.path.join(ROOT,'backups'),exist_ok=True); stem=ep[0][:-5]
        last=getattr(H,'_last',{})
        if os.path.exists(p) and time.time()-last.get(stem,0)>60: shutil.copy(p,os.path.join(ROOT,'backups',time.strftime(stem+'_%Y%m%d_%H%M%S.json'))); last[stem]=time.time(); H._last=last
        json.dump(d,open(p,'w'),indent=1); s.send_response(200); s.send_header('Content-Type','application/json'); s.end_headers(); s.wfile.write(b'{"ok":true}')
    def log_message(s,*a): pass
if __name__=='__main__':
    print(f'Open http://127.0.0.1:{PORT}  (Ctrl+C to stop)'); http.server.ThreadingHTTPServer(('127.0.0.1',PORT),H).serve_forever()
