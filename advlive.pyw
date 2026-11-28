import os, sys, json, gzip, struct, zipfile, re, time, threading, queue, pathlib, tkinter as tk
from tkinter import ttk, filedialog, messagebox
from pathlib import Path
APP=Path(os.environ.get('LOCALAPPDATA',str(Path.home())))/'AdvLive'; APP.mkdir(parents=True,exist_ok=True)
CONFIG=APP/'settings.json'; OUT=APP/'counter.txt'
def read_json(p): return json.loads(Path(p).read_text(encoding='utf-8-sig'))
def load_settings():
    try:return read_json(CONFIG)
    except Exception:return {}
def nbt(path):
    import io
    f=io.BytesIO(gzip.decompress(Path(path).read_bytes()))
    def read(n):
        if n<0 or n>100_000_000:raise ValueError('Invalid NBT length')
        b=f.read(n)
        if len(b)!=n:raise EOFError('Incomplete NBT')
        return b
    def num(fmt):return struct.unpack('>'+fmt,read(struct.calcsize(fmt)))[0]
    def string():return read(num('H')).decode('utf-8',errors='replace')
    def payload(t):
        if t in (1,2,3,4,5,6):return num({1:'b',2:'h',3:'i',4:'q',5:'f',6:'d'}[t])
        if t==8:return string()
        if t in (7,11,12):read(num('i')*{7:1,11:4,12:8}[t]);return None
        if t==9:
            k=num('B');n=num('i')
            if not 0<=n<=2_000_000:raise ValueError('Invalid list')
            return [payload(k) for _ in range(n)]
        if t==10:
            d={}
            while True:
                k=num('B')
                if not k:return d
                name=string();d[name]=payload(k)
        raise ValueError('Unsupported NBT tag')
    t=num('B');string();return payload(t)['Data']
def roots(extra):
    a=Path(os.environ.get('APPDATA',str(Path.home()))); l=Path(os.environ.get('LOCALAPPDATA',str(Path.home())))
    candidates=[a/'.minecraft',a/'PrismLauncher'/'instances',a/'MultiMC'/'instances',a/'PolyMC'/'instances',a/'ATLauncher'/'instances',a/'gdlauncher_next'/'instances',a/'com.modrinth.theseus'/'profiles',Path.home()/'curseforge'/'minecraft'/'Instances',l/'ModrinthApp'/'profiles']
    candidates += [Path(x) for x in extra]
    try:
        profiles=read_json(a/'.minecraft'/'launcher_profiles.json')['profiles'];candidates += [Path(p['gameDir']) for p in profiles.values() if p.get('gameDir')]
    except Exception:pass
    return list(dict.fromkeys(candidates))
def discover(extra):
    found={}
    for base in roots(extra):
        if not base.is_dir():continue
        options=[base,base/'.minecraft',base/'minecraft',base/'saves']
        try:
            for child in base.iterdir():
                if child.is_dir(): options.extend([child,child/'.minecraft',child/'minecraft'])
        except OSError:pass
        for p in options:
            for saves in (p,p/'saves'):
                if not saves.is_dir():continue
                try:
                    for w in saves.iterdir():
                        if w.is_dir() and (w/'level.dat').is_file():
                            w=w.resolve();found[str(w)]=w
                except OSError:pass
            if (p/'level.dat').is_file():found[str(p.resolve())]=p.resolve()
    def recent(w):
        try:return max((w/'level.dat').stat().st_mtime,(w/'session.lock').stat().st_mtime if (w/'session.lock').exists() else 0)
        except OSError:return 0
    return sorted(found.values(),key=recent,reverse=True)
def players(w):
    fs=[]
    for d in [w/'advancements',w/'players'/'advancements']:
        if d.exists():fs.extend(d.glob('*.json'))
    return sorted(fs,key=lambda p:p.stat().st_mtime,reverse=True)
def jar_for(w,version,override=''):
    if override and Path(override).is_file():return Path(override)
    a=Path(os.environ.get('APPDATA',str(Path.home())));game=w.parent.parent
    dirs=[game/'versions',a/'.minecraft'/'versions',a/'PrismLauncher'/'libraries'/'com'/'mojang'/'minecraft',a/'MultiMC'/'libraries'/'com'/'mojang'/'minecraft',game.parent.parent/'libraries'/'com'/'mojang'/'minecraft',game.parent.parent.parent/'libraries'/'com'/'mojang'/'minecraft']
    for d in dirs:
        for p in [d/version/(version+'.jar'),d/version/('minecraft-'+version+'-client.jar'),d/version/('minecraft-'+version+'.jar')]:
            if p.is_file():return p
        if d.exists():
            for p in d.glob('*/'+version+'/*.jar'):
                if 'client' in p.name:return p
    return None
PAT=re.compile(r'^data/([^/]+)/advancements?/(.+)\.json$')
def format_num(x,default_minor=0):
    if isinstance(x,list):return tuple((x+[default_minor])[:2])
    if isinstance(x,int):return (x,default_minor)
    return None
def overlay_matches(e,fmt):
    if 'min_format' in e and 'max_format' in e:return format_num(e['min_format'])<=fmt<=format_num(e['max_format'],999999)
    x=e.get('formats')
    if isinstance(x,int):return fmt[0]==x
    if isinstance(x,list) and len(x)==2:return x[0]<=fmt[0]<=x[1]
    if isinstance(x,dict):return x.get('min_inclusive',0)<=fmt[0]<=x.get('max_inclusive',999999)
    return False
def apply_pack(path,defs,fmt=(94,1)):
    z=None
    try:
        if path.is_dir():
            names=[p.relative_to(path).as_posix() for p in path.rglob('*.json')];read=lambda n:(path/n).read_bytes()
        else:
            z=zipfile.ZipFile(path);names=z.namelist();read=z.read
        try:meta=json.loads(read('pack.mcmeta'))
        except (KeyError,FileNotFoundError):meta={}
        for rule in meta.get('filter',{}).get('block',[]):
            ns=re.compile(rule.get('namespace','.*')); rp=re.compile(rule.get('path','.*'))
            for key in list(defs):
                n,p=key.split(':',1)
                if ns.fullmatch(n) and (rp.fullmatch('advancement/'+p+'.json') or rp.fullmatch('advancements/'+p+'.json')):del defs[key]
        prefixes=['']+[e['directory'].rstrip('/')+'/' for e in meta.get('overlays',{}).get('entries',[]) if overlay_matches(e,fmt)]
        for prefix in prefixes:
            for name in names:
                if not name.startswith(prefix):continue
                m=PAT.fullmatch(name[len(prefix):])
                if not m:continue
                ns,rel=m.groups(); obj=json.loads(read(name));defs[ns+':'+rel]=obj
    finally:
        if z:z.close()
def catalog(w,override='',include_technical=False):
    info=nbt(w/'level.dat');v=info.get('Version',{}).get('Name',''); enabled=info.get('DataPacks',{}).get('Enabled',['vanilla']);defs={};warnings=[]
    fmt=(94,1) if v=='1.21.11' else None
    if fmt is None:warnings.append('Game version not verified: '+v);fmt=(94,1)
    for name in enabled:
        if name=='vanilla':
            p=jar_for(w,v,override)
            if not p:warnings.append('Minecraft JAR not found. Select it in Settings.');continue
        elif name.startswith('file/'):
            p=w/'datapacks'/name[5:]
            if not p.exists():warnings.append('Missing pack: '+name);continue
        else:
            warnings.append('Unresolved built-in/mod pack: '+name);continue
        try:apply_pack(p,defs,fmt)
        except Exception as e:warnings.append(f'Cannot scan {p.name}: {e}')
    ids={k for k,o in defs.items() if isinstance(o,dict) and not k.split(':',1)[1].startswith('recipes/') and (include_technical or isinstance(o.get('display'),dict))}
    return ids,v,warnings

_cache={}
def count(w,player,override='',technical=False):
    key=(str(w),override,technical); now=time.monotonic(); cached=_cache.get(key)
    if cached is None or now-cached[0]>15:
        cached=(now,catalog(w,override,technical));_cache.clear();_cache[key]=cached
    ids,v,warnings=cached[1];progress=read_json(player) if player else {};done={k for k,o in progress.items() if isinstance(o,dict) and o.get('done') is True and ':' in k and not k.split(':',1)[1].startswith('recipes/')};return len(ids&done),len(ids),v,warnings

def main():
    config=load_settings();root=tk.Tk();root.title('AdvLive • Minecraft advancement tracker');root.geometry('820x610');root.minsize(720,550);root.configure(bg='#131722')
    try:root.iconphoto(True,tk.PhotoImage(file=str(Path(getattr(sys,'_MEIPASS',Path(__file__).parent))/'icon.png')))
    except Exception:pass
    style=ttk.Style();style.theme_use('clam');style.configure('TFrame',background='#131722');style.configure('TLabel',background='#131722',foreground='#e7eaf1',font=('Segoe UI',11));style.configure('TButton',padding=8,font=('Segoe UI',10));style.configure('TCheckbutton',background='#131722',foreground='#e7eaf1');style.configure('TNotebook',background='#131722');style.configure('TNotebook.Tab',padding=(18,9));style.configure('Horizontal.TProgressbar',background='#dfad40',troughcolor='#303746')
    outer=ttk.Frame(root,padding=22);outer.pack(fill='both',expand=True);ttk.Label(outer,text='AdvLive',font=('Segoe UI',27,'bold'),foreground='#efbb48').pack(anchor='w');ttk.Label(outer,text='Your advancements. Live on stream.').pack(anchor='w',pady=(0,12));tabs=ttk.Notebook(outer);tabs.pack(fill='both',expand=True);dash=ttk.Frame(tabs,padding=16);settings=ttk.Frame(tabs,padding=16);helpf=ttk.Frame(tabs,padding=16);tabs.add(dash,text='Dashboard');tabs.add(settings,text='Settings');tabs.add(helpf,text='OBS setup')
    auto=tk.BooleanVar(value=config.get('auto',True));tech=tk.BooleanVar(value=config.get('technical',False));fmt=tk.StringVar(value=config.get('format','Completed / total'));jar=tk.StringVar(value=config.get('jar','')); world=tk.StringVar(); player=tk.StringVar();status=tk.StringVar(value='Searching for worlds...');score=tk.StringVar(value='—');detail=tk.StringVar(value='Waiting for Minecraft');running=tk.BooleanVar(value=True); worlds=[];pfiles=[];q=queue.Queue();busy=False;last_scan=0
    def save():
        config.update(auto=auto.get(),technical=tech.get(),format=fmt.get(),jar=jar.get(),world=str(worlds[wc.current()]) if wc.current()>=0 and wc.current()<len(worlds) else config.get('world',''),player=str(pfiles[pc.current()]) if pc.current()>=0 and pc.current()<len(pfiles) else config.get('player',''));CONFIG.write_text(json.dumps(config,indent=2),encoding='utf-8')
    ttk.Label(dash,text='Minecraft world').pack(anchor='w');wc=ttk.Combobox(dash,textvariable=world,state='readonly');wc.pack(fill='x',pady=(4,8));ttk.Label(dash,text='Player save (UUID)').pack(anchor='w');pc=ttk.Combobox(dash,textvariable=player,state='readonly');pc.pack(fill='x',pady=(4,8));ttk.Label(dash,textvariable=score,font=('Segoe UI',48,'bold'),foreground='#efbb48').pack(pady=(12,0));bar=ttk.Progressbar(dash,maximum=100);bar.pack(fill='x',pady=10);ttk.Label(dash,textvariable=detail).pack();ttk.Label(dash,textvariable=status,wraplength=660).pack(pady=10)
    buttons=ttk.Frame(dash);buttons.pack(fill='x');
    def toggle():running.set(not running.get());start.configure(text='Pause' if running.get() else 'Resume');status.set('Paused' if not running.get() else 'Tracking...')
    start=ttk.Button(buttons,text='Pause',command=toggle);start.pack(side='left');ttk.Button(buttons,text='Refresh worlds',command=lambda:scan()).pack(side='left',padx=8)
    def clipboard():root.clipboard_clear();root.clipboard_append(str(OUT));status.set('OBS file path copied')
    ttk.Button(buttons,text='Copy OBS file path',command=clipboard).pack(side='left');
    def select_players():
        nonlocal pfiles
        if wc.current()<0:return
        previous=player.get();pfiles=players(worlds[wc.current()]);pc['values']=[p.stem for p in pfiles]; chosen=next((i for i,p in enumerate(pfiles) if str(p)==config.get('player') or p.stem==previous),0)
        if pfiles:pc.current(chosen)
        else:player.set('No player save yet')
    def scan():
        nonlocal worlds,last_scan
        old=str(worlds[wc.current()]) if 0<=wc.current()<len(worlds) else config.get('world','');worlds=discover(config.get('roots',[]));wc['values']=[f'{w.name}  |  {w.parent.parent}' for w in worlds];last_scan=time.monotonic()
        if worlds:
            i=0 if auto.get() else next((i for i,w in enumerate(worlds) if str(w)==old),0);wc.current(i);select_players();status.set('World found')
        else:world.set('No worlds found');status.set('Add your saves or instance folder in Settings')
    def manual(event=None):auto.set(False);select_players();save()
    wc.bind('<<ComboboxSelected>>',manual);pc.bind('<<ComboboxSelected>>',lambda e:save())
    ttk.Checkbutton(settings,text='Automatically select most recently used world',variable=auto,command=lambda:(save(),scan())).pack(anchor='w',pady=5);ttk.Checkbutton(settings,text='Include technical advancements without a display',variable=tech,command=save).pack(anchor='w',pady=5);ttk.Label(settings,text='Overlay format').pack(anchor='w',pady=(12,0));fc=ttk.Combobox(settings,textvariable=fmt,values=['Completed / total','Completed only','Percentage'],state='readonly');fc.pack(fill='x');fc.bind('<<ComboboxSelected>>',lambda e:save());ttk.Label(settings,text='Additional Minecraft / saves / instances folders').pack(anchor='w',pady=(12,4));lb=tk.Listbox(settings,height=4,bg='#252b39',fg='white',selectbackground='#45516a');lb.pack(fill='x');
    def update_roots():lb.delete(0,'end');[lb.insert('end',x) for x in config.get('roots',[])];save();scan()
    def add_root():
        p=filedialog.askdirectory()
        if p:config.setdefault('roots',[]).append(p);update_roots()
    def remove_root():
        if lb.curselection():config['roots'].pop(lb.curselection()[0]);update_roots()
    rb=ttk.Frame(settings);rb.pack(fill='x');ttk.Button(rb,text='Add folder',command=add_root).pack(side='left');ttk.Button(rb,text='Remove',command=remove_root).pack(side='left',padx=8);[lb.insert('end',x) for x in config.get('roots',[])];ttk.Label(settings,text='Minecraft JAR override (optional)').pack(anchor='w',pady=(12,0));ttk.Entry(settings,textvariable=jar).pack(fill='x');
    def pick_jar():
        p=filedialog.askopenfilename(filetypes=[('Minecraft JAR','*.jar')]);
        if p:jar.set(p);save()
    jb=ttk.Frame(settings);jb.pack(fill='x');ttk.Button(jb,text='Browse JAR',command=pick_jar).pack(side='left');ttk.Button(jb,text='Clear override',command=lambda:(jar.set(''),save())).pack(side='left',padx=8)
    ttk.Label(helpf,text='Connect to OBS Studio',font=('Segoe UI',19,'bold')).pack(anchor='w');ttk.Label(helpf,text='1. Open OBS and add a Text (GDI+) source.\n2. Enable Read from file.\n3. Paste the path below and select counter.txt.\n4. Choose your font and size. Keep AdvLive open.\n\nUpdates follow Minecraft saves. An incomplete catalog is marked\nunknown rather than showing a misleading total.',justify='left').pack(anchor='w',pady=14);ttk.Entry(helpf,textvariable=tk.StringVar(value=str(OUT)),state='readonly').pack(fill='x');ttk.Button(helpf,text='Copy path',command=clipboard).pack(anchor='w',pady=8)
    def worker(w,p,j,t):
        try:q.put((w,p,count(w,p,j,t),None))
        except Exception as e:q.put((w,p,None,str(e)))
    def tick():
        nonlocal busy
        try:
            w,p,result,error=q.get_nowait();busy=False
            if running.get() and wc.current()>=0 and worlds[wc.current()]==w and (pfiles[pc.current()] if pc.current()>=0 else None)==p:
                if error:status.set('Waiting / error: '+error)
                else:
                    n,total,v,warnings=result;known=not warnings and total>0; percent=100*n/total if known else 0; text=(f'{n} / {total}' if known else f'{n} / ?') if fmt.get()=='Completed / total' else (str(n) if known else f'{n}+') if fmt.get()=='Completed only' else f'{percent:.1f}%' if known else '?%';score.set(text);bar['value']=percent;detail.set(f'Minecraft {v} • {total} indexed • '+(f'{percent:.1f}% complete' if known else 'catalog incomplete'));status.set('; '.join(warnings) if warnings else 'Tracking saved progress' if p else 'Waiting for first player save');
                    if not OUT.exists() or OUT.read_text(encoding='utf-8')!=text:
                        tmp=OUT.with_suffix('.tmp');tmp.write_text(text,encoding='utf-8');os.replace(tmp,OUT)
        except queue.Empty:pass
        except Exception as e:status.set(str(e))
        if running.get() and not busy:
            if time.monotonic()-last_scan>12:scan()
            if wc.current()>=0:
                if not pfiles:select_players()
                w=worlds[wc.current()];p=pfiles[pc.current()] if pc.current()>=0 else None;busy=True;threading.Thread(target=worker,args=(w,p,jar.get(),tech.get()),daemon=True).start()
        root.after(1500,tick)
    root.protocol('WM_DELETE_WINDOW',lambda:(save(),root.destroy()));scan();tick();root.mainloop()
if __name__=='__main__':main()
