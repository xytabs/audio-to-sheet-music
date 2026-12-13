#!/usr/bin/env python3
"""Local server for the note corrector.
  python3 serve.py [port]                  serve the folder this file is in at http://127.0.0.1:8767/
  python3 serve.py [port] [label=]DIR [[label=]DIR ...]   serve several app folders; / lists them, each opens at /<label or folder name>/; / shows them as tabs inside one page
HTTP Range is supported (needed for audio/video seeking). Edits are saved to notes.json (earlier saves kept in backups/)."""
import http.server, json, os, re, shutil, time, sys, subprocess, threading, urllib.parse
HERE=os.path.dirname(os.path.realpath(__file__)); args=sys.argv[1:]
PORT=int(args.pop(0)) if args and args[0].isdigit() else 8767
PROJECTS={}                                   # url name -> absolute folder
for d in args:
    lab,eq,dd=d.partition('=')                  # optional  label=DIR  to choose the name shown in the URL / list
    if not eq or not os.path.isdir(dd): lab,dd='',d
    p=os.path.realpath(dd); n=re.sub(r'[^A-Za-z0-9._-]+','_',lab or os.path.basename(p.rstrip('/'))) or 'app'
    while n in PROJECTS: n+='_'
    PROJECTS[n]=p
MULTI=bool(PROJECTS)
NOTES_API={'/api/notes':('notes.json','notes',{'notes':[]})}
JOBS={}; JLOCK=threading.Lock(); LAST={}
KEYNAMES=['C','C#','D','D#','E','F','F#','G','G#','A','A#','B']
def run_demo(root,opt):
    try:
        cfg=json.load(open(os.path.join(root,'demo_cfg.json'))); script=os.path.join(cfg['scripts'],'make_demo.py')
        if not os.path.isfile(script): raise RuntimeError('make_demo.py not found at '+script+' (rebuild the app with build_app.py)')
        nf=os.path.join(root,'notes.json'); cmd=[cfg['python'],script,nf,os.path.join(root,'demo_tmp.mp4')]
        if opt.get('section') and float(opt['section'][1])>float(opt['section'][0]): cmd+=['--section',str(float(opt['section'][0])),str(float(opt['section'][1]))]
        if opt.get('capo'): cmd+=['--capo',str(int(opt['capo']))]
        if opt.get('stem') and os.path.isfile(os.path.join(root,'stem.mp3')): cmd+=['--stem',os.path.join(root,'stem.mp3')]
        if opt.get('format') in ('shorts','landscape'): cmd+=['--format',opt['format']]
        if opt.get('endcard') is False: cmd+=['--no-endcard']
        if opt.get('title'): cmd+=['--title',str(opt['title'])[:80]]
        ko=json.load(open(nf)).get('key_override')                 # key chosen on the page, if any
        if isinstance(ko,int) and 0<=ko<24: cmd+=['--key',KEYNAMES[ko%12]+('m' if ko>=12 else '')]
        if shutil.which('systemd-run'): cmd=['systemd-run','--user','--scope','-q','-p','MemoryMax=4G','-p','MemorySwapMax=0']+cmd
        r=subprocess.run(cmd,capture_output=True,text=True,timeout=1800,cwd=root); log=(r.stdout+r.stderr).strip()
        if r.returncode!=0: raise RuntimeError(log[-800:] or 'make_demo.py failed (exit %d)'%r.returncode)
        os.replace(os.path.join(root,'demo_tmp.mp4'),os.path.join(root,'demo.mp4'))
        with JLOCK: JOBS[root].update(state='done',log=log,file='demo.mp4?v=%d'%time.time())
    except Exception as e:
        with JLOCK: JOBS[root].update(state='error',log=str(e)[-800:],file=None)
def hub_page():
    names=list(PROJECTS); tabs=''.join(f'<button class="tab" data-n="{n}">{n}</button>' for n in names)
    frames=''.join(f'<iframe id="f_{n}" data-src="/{n}/" title="{n}"></iframe>' for n in names)
    return ("""<!doctype html><meta charset="utf-8"><title>Note correctors</title><style>
html,body{height:100%;margin:0;background:#10131a;color:#e6e9ef;font:14px system-ui,sans-serif}body{display:flex;flex-direction:column}
#bar{display:flex;gap:2px;padding:6px 10px 0;background:#171c26;border-bottom:1px solid #2a3140;align-items:flex-end}
.tab{background:#10131a;color:#8d97a8;border:1px solid #2a3140;border-bottom:none;border-radius:8px 8px 0 0;padding:7px 16px;font:inherit;cursor:pointer}
.tab.on{background:#1d2740;color:#e6e9ef;border-color:#60a5fa}#bar a{margin-left:auto;color:#60a5fa;padding:6px;font-size:12px}
iframe{flex:1;border:0;width:100%;display:none;background:#10131a}iframe.on{display:block}</style>
<div id="bar">"""+tabs+"""<a id="pop" target="_blank" rel="noopener">open this tab on its own page</a></div>"""+frames+"""
<script>
const tabs=[...document.querySelectorAll('.tab')];
function show(n){tabs.forEach(b=>b.classList.toggle('on',b.dataset.n===n));
 document.querySelectorAll('iframe').forEach(f=>{const on=f.id==='f_'+n;f.classList.toggle('on',on);if(on){if(!f.src)f.src=f.dataset.src;setTimeout(()=>f.focus(),50)}});
 document.getElementById('pop').href='/'+n+'/';history.replaceState(null,'','#'+n)}
tabs.forEach(b=>b.onclick=()=>show(b.dataset.n));
show(tabs.some(b=>b.dataset.n===location.hash.slice(1))?location.hash.slice(1):tabs[0].dataset.n);
</script>""").encode()
class H(http.server.SimpleHTTPRequestHandler):
    root=HERE; rel='/'
    def route(s):
        """Work out which project folder and which path inside it this request is for. Returns False if it already answered."""
        path=urllib.parse.urlsplit(s.path).path
        if not MULTI: s.root,s.rel=HERE,path; return True
        if path=='/':
            b=hub_page(); s.send_response(200); s.send_header('Content-Type','text/html; charset=utf-8'); s.send_header('Content-Length',str(len(b))); s.end_headers(); s.wfile.write(b); return False
        n,_,rest=path[1:].partition('/')
        if n not in PROJECTS: s.send_error(404); return False
        if not _: s.send_response(301); s.send_header('Location','/'+n+'/'); s.end_headers(); return False
        s.root,s.rel=PROJECTS[n],'/'+rest; return True
    def translate_path(s,path):
        rel=os.path.normpath(urllib.parse.unquote(urllib.parse.urlsplit(s.rel).path)).lstrip('/')
        if rel in ('','.'): rel='index.html'
        full=os.path.realpath(os.path.join(s.root,rel))
        return full if full==s.root or full.startswith(os.path.realpath(s.root)+os.sep) else os.path.join(s.root,'no-such-file')
    def end_headers(s):
        if s.rel.split('?')[0].endswith(('.json','.html','/')): s.send_header('Cache-Control','no-store')
        super().end_headers()
    def jout(s,obj,code=200):
        b=json.dumps(obj).encode(); s.send_response(code); s.send_header('Content-Type','application/json'); s.send_header('Cache-Control','no-store'); s.send_header('Content-Length',str(len(b))); s.end_headers(); s.wfile.write(b)
    def do_GET(s):
        if not s.route(): return
        rel=s.rel.split('?')[0]
        if rel=='/api/demo':
            with JLOCK: s.jout(JOBS.get(s.root,{'state':'idle','log':'','file':None,'started':0})); return
        ep=NOTES_API.get(rel)
        if ep:
            fp=os.path.join(s.root,ep[0]); b=open(fp,'rb').read() if os.path.exists(fp) else json.dumps(ep[2]).encode(); s.send_response(200); s.send_header('Content-Type','application/json'); s.send_header('Content-Length',str(len(b))); s.end_headers(); s.wfile.write(b); return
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
    def do_HEAD(s):
        if s.route(): super().do_HEAD()
    def do_POST(s):
        if not s.route(): return
        rel=s.rel.split('?')[0]; body=s.rfile.read(int(s.headers.get('Content-Length',0)))
        if rel=='/api/demo':
            try: opt=json.loads(body or b'{}')
            except Exception: s.send_error(400,'bad json'); return
            with JLOCK:
                busy=JOBS.get(s.root,{}).get('state')=='running'
                if not busy: JOBS[s.root]={'state':'running','log':'','file':None,'started':time.time()}
            if not busy: threading.Thread(target=run_demo,args=(s.root,opt),daemon=True).start()
            s.jout({'ok':not busy},409 if busy else 200); return
        ep=NOTES_API.get(rel)
        if not ep: s.send_error(404); return
        try: d=json.loads(body); assert isinstance(d.get(ep[1]),list)
        except Exception: s.send_error(400,'bad json'); return
        p=os.path.join(s.root,ep[0]); os.makedirs(os.path.join(s.root,'backups'),exist_ok=True); stem=ep[0][:-5]; k=(s.root,stem)
        if os.path.exists(p) and time.time()-LAST.get(k,0)>60: shutil.copy(p,os.path.join(s.root,'backups',time.strftime(stem+'_%Y%m%d_%H%M%S.json'))); LAST[k]=time.time()
        json.dump(d,open(p,'w'),indent=1); s.send_response(200); s.send_header('Content-Type','application/json'); s.end_headers(); s.wfile.write(b'{"ok":true}')
    def log_message(s,*a): pass
if __name__=='__main__':
    print(f'Open http://127.0.0.1:{PORT}  (Ctrl+C to stop)'); http.server.ThreadingHTTPServer(('127.0.0.1',PORT),H).serve_forever()
