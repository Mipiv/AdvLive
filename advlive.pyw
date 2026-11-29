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
    import tkinter.font as tkfont
    config=load_settings(); root=tk.Tk(); root.title('AdvLive | Studio'); root.geometry('1000x720'); root.minsize(880,680)
    BG='#f6dce4'; PAPER='#fffaf4'; INK='#513444'; MUTED='#8f6678'; ACC='#b94d76'; SOFT='#f3e5e8'; WHITE='#ffffff'
    root.configure(bg=BG)
    try: root.iconphoto(True,tk.PhotoImage(file=str(Path(__file__).parent/'icon.png')))
    except Exception: pass
    style=ttk.Style();style.theme_use('clam');style.configure('TCombobox',fieldbackground=WHITE,background=SOFT,foreground=INK,arrowcolor=ACC,padding=9,bordercolor=SOFT);style.map('TCombobox',fieldbackground=[('readonly',WHITE)],foreground=[('readonly',INK)]);style.configure('TCheckbutton',background=PAPER,foreground=INK,font=('Segoe UI',11));style.map('TCheckbutton',background=[('active',PAPER)]);style.configure('TEntry',padding=8,fieldbackground=WHITE,foreground=INK)
    auto=tk.BooleanVar(value=config.get('auto',True));tech=tk.BooleanVar(value=config.get('technical',False));fmt=tk.StringVar(value=config.get('format','Completed / total'));jar=tk.StringVar(value=config.get('jar',''));world=tk.StringVar();player=tk.StringVar();score=tk.StringVar(value='—');detail=tk.StringVar(value='Waiting for Minecraft');status=tk.StringVar(value='Looking for your worlds…');running=True;worlds=[];pfiles=[];q=queue.Queue();busy=False;last_scan=0;percent=0;last_text=None
    def label(parent,text='',size=11,fg=INK,bg=PAPER,bold=False,**kw):return tk.Label(parent,text=text,font=('Segoe UI',size,'bold' if bold else 'normal'),fg=fg,bg=bg,**kw)
    def rounded(c,x,y,w,h,r,fill,outline=''):
        pts=[x+r,y,x+w-r,y,x+w,y,x+w,y+r,x+w,y+h-r,x+w,y+h,x+w-r,y+h,x+r,y+h,x,y+h,x,y+h-r,x,y+r,x,y]
        return c.create_polygon(pts,smooth=True,splinesteps=24,fill=fill,outline=outline,width=1)
    def button(parent,text,cmd,primary=False,width=150):
        bg=parent.cget('bg');c=tk.Canvas(parent,width=width,height=43,bg=bg,highlightthickness=0,cursor='hand2',takefocus=True);fill=ACC if primary else SOFT;shape=rounded(c,1,1,width-2,41,14,fill);t=c.create_text(width/2,21,text=text,fill=WHITE if primary else INK,font=('Segoe UI',10,'bold'));c.bind('<Enter>',lambda e:c.itemconfigure(shape,fill='#a53d66' if primary else '#ead2dc'));c.bind('<Leave>',lambda e:c.itemconfigure(shape,fill=fill));c.bind('<Button-1>',lambda e:cmd());c.bind('<Return>',lambda e:cmd());return c,t
    def card(parent):
        border=tk.Frame(parent,bg=WHITE,padx=2,pady=2);inner=tk.Frame(border,bg=PAPER,padx=22,pady=17);inner.pack(fill='both',expand=True);return border,inner
    shell=tk.Frame(root,bg=BG,padx=24,pady=22);shell.pack(fill='both',expand=True);header=tk.Frame(shell,bg=BG);header.pack(fill='x',pady=(0,20));label(header,'AdvLive',30,INK,BG,True).pack(side='left');label(header,'STUDIO  /  1.2.1 ALPHA',10,MUTED,BG,True).pack(side='right',pady=10)
    body=tk.Frame(shell,bg=BG);body.pack(fill='both',expand=True);rail=tk.Frame(body,bg=BG,width=186);rail.pack(side='left',fill='y',padx=(0,18));rail.pack_propagate(False);label(rail,'WORKSPACE',9,MUTED,BG,True).pack(anchor='w',pady=(8,10));pages=tk.Frame(body,bg=BG);pages.pack(side='left',fill='both',expand=True);views={};nav={}
    def show(name):
        for v in views.values():v.pack_forget()
        views[name].pack(fill='both',expand=True)
        for k,(c,t) in nav.items():c.itemconfigure(t,fill=ACC if k==name else INK)
    for name in ['Overview','Settings','OBS Studio']:
        views[name]=tk.Frame(pages,bg=BG);nav[name]=button(rail,name,lambda n=name:show(n),width=180);nav[name][0].pack(pady=4)
    label(rail,'LOCAL ONLY',9,MUTED,BG,True).pack(side='bottom',anchor='w');label(rail,'Your world stays yours.',10,MUTED,BG).pack(side='bottom',anchor='w',pady=4)
    dash=views['Overview'];label(dash,'Your progress',24,INK,BG,True).pack(anchor='w');label(dash,'Every achievement is a little victory.',11,MUTED,BG).pack(anchor='w',pady=(2,12));b,f=card(dash);b.pack(fill='x',pady=(0,12));label(f,'CURRENT WORLD',9,MUTED,bold=True).pack(anchor='w');wc=ttk.Combobox(f,textvariable=world,state='readonly');wc.pack(fill='x',pady=(5,8));pc=ttk.Combobox(f,textvariable=player,state='readonly');pc.pack(fill='x');label(f,'Player save • automatically selected',9,MUTED).pack(anchor='w',pady=(4,0))
    b,f=card(dash);b.pack(fill='both',expand=True,pady=(0,12));label(f,'ADVANCEMENTS',10,MUTED,bold=True).pack(anchor='w');hero=tk.Canvas(f,bg=PAPER,height=150,highlightthickness=0);hero.pack(fill='x',expand=True)
    def draw(event=None):
        hero.delete('all');w=hero.winfo_width();h=hero.winfo_height();x=75;y=h/2;r=54;hero.create_oval(x-r,y-r,x+r,y+r,outline=SOFT,width=11);hero.create_arc(x-r,y-r,x+r,y+r,start=90,extent=-min(percent,99.99)*3.6,style='arc',outline=ACC,width=11);hero.create_text(x,y,text=f'{percent:.0f}%',font=('Segoe UI',19,'bold'),fill=INK);hero.create_text(155,y-19,text=score.get(),anchor='w',font=('Segoe UI',34,'bold'),fill=ACC);hero.create_text(157,y+25,text=detail.get(),anchor='w',font=('Segoe UI',10),fill=MUTED)
    hero.bind('<Configure>',draw);label(f,textvariable=status,size=10,fg=MUTED,wraplength=550,justify='left').pack(anchor='w',pady=(4,0));actions=tk.Frame(dash,bg=BG);actions.pack(fill='x');
    def toggle():
        nonlocal running
        running=not running;pause[0].itemconfigure(pause[1],text='Pause tracking' if running else 'Resume tracking');status.set('Tracking resumed' if running else 'Tracking paused')
    pause=button(actions,'Pause tracking',toggle,True,170);pause[0].pack(side='left');button(actions,'Refresh worlds',lambda:scan(),width=150)[0].pack(side='left',padx=8)
    def copy():root.clipboard_clear();root.clipboard_append(str(OUT));status.set('OBS path copied to clipboard')
    button(actions,'Copy OBS path',copy,width=150)[0].pack(side='right')
    def save():
        config.update(auto=auto.get(),technical=tech.get(),format=fmt.get(),jar=jar.get(),world=str(worlds[wc.current()]) if 0<=wc.current()<len(worlds) else config.get('world',''),player=str(pfiles[pc.current()]) if 0<=pc.current()<len(pfiles) else config.get('player',''));CONFIG.write_text(json.dumps(config,indent=2),encoding='utf-8')
    def select_players():
        nonlocal pfiles
        if wc.current()<0:return
        pfiles=players(worlds[wc.current()]);pc['values']=[p.stem for p in pfiles];idx=next((i for i,p in enumerate(pfiles) if str(p)==config.get('player')),0)
        if pfiles:pc.current(idx)
        else:player.set('No player save yet')
    def scan():
        nonlocal worlds,last_scan
        old=str(worlds[wc.current()]) if 0<=wc.current()<len(worlds) else config.get('world','');worlds=discover(config.get('roots',[]));wc['values']=[f'{w.name}   •   {w.parent.parent.name}' for w in worlds];last_scan=time.monotonic()
        if worlds:wc.current(0 if auto.get() else next((i for i,w in enumerate(worlds) if str(w)==old),0));select_players()
        else:world.set('No worlds found');status.set('Add a Minecraft folder in Settings')
    def manual(e=None):auto.set(False);select_players();save()
    wc.bind('<<ComboboxSelected>>',manual);pc.bind('<<ComboboxSelected>>',lambda e:save())
    settings=views['Settings'];label(settings,'Make it yours',24,INK,BG,True).pack(anchor='w',pady=(0,12));b,f=card(settings);b.pack(fill='both',expand=True);ttk.Checkbutton(f,text='Automatically select latest saved world',variable=auto,command=lambda:(save(),scan())).pack(anchor='w',pady=5);ttk.Checkbutton(f,text='Include technical advancements',variable=tech,command=save).pack(anchor='w',pady=5);label(f,'Overlay format',11,bold=True).pack(anchor='w',pady=(12,4));fc=ttk.Combobox(f,textvariable=fmt,values=['Completed / total','Completed only','Percentage'],state='readonly');fc.pack(fill='x');fc.bind('<<ComboboxSelected>>',lambda e:save());label(f,'Additional Minecraft folders',11,bold=True).pack(anchor='w',pady=(12,4));lb=tk.Listbox(f,height=3,bg=WHITE,fg=INK,highlightthickness=0,relief='flat',selectbackground=ACC);lb.pack(fill='x');
    def update_roots():lb.delete(0,'end');[lb.insert('end',x) for x in config.get('roots',[])];save();scan()
    def add_root():
        p=filedialog.askdirectory()
        if p:config.setdefault('roots',[]).append(p);update_roots()
    def remove_root():
        if lb.curselection():config['roots'].pop(lb.curselection()[0]);update_roots()
    r=tk.Frame(f,bg=PAPER);r.pack(fill='x',pady=4);button(r,'Add folder',add_root)[0].pack(side='left');button(r,'Remove',remove_root)[0].pack(side='left',padx=8);[lb.insert('end',x) for x in config.get('roots',[])];label(f,'Minecraft JAR override',11,bold=True).pack(anchor='w',pady=(10,4));ttk.Entry(f,textvariable=jar).pack(fill='x')
    def pick():
        p=filedialog.askopenfilename(filetypes=[('Minecraft JAR','*.jar')]);
        if p:jar.set(p);save()
    r=tk.Frame(f,bg=PAPER);r.pack(fill='x',pady=4);button(r,'Browse JAR',pick)[0].pack(side='left');button(r,'Clear',lambda:(jar.set(''),save()))[0].pack(side='left',padx=8)
    obs=views['OBS Studio'];label(obs,'Ready for the spotlight',24,INK,BG,True).pack(anchor='w',pady=(0,12));b,f=card(obs);b.pack(fill='x');label(f,'Connect your overlay',17,bold=True).pack(anchor='w');label(f,'1. Add a Text (GDI+) source in OBS.\n2. Enable Read from file.\n3. Select the counter.txt file below.\n4. Choose your font, size and colour.',12,justify='left').pack(anchor='w',pady=15);ttk.Entry(f,textvariable=tk.StringVar(value=str(OUT)),state='readonly').pack(fill='x');button(f,'Copy file path',copy,True)[0].pack(anchor='w',pady=10);label(f,'Keep AdvLive running while you stream. Updates follow game saves.',10,MUTED,wraplength=520,justify='left').pack(anchor='w')
    b,f=card(obs);b.pack(fill='x',pady=12);label(f,'OVERLAY PREVIEW',9,MUTED,bold=True).pack(anchor='w');label(f,textvariable=score,size=36,fg=ACC,bold=True).pack(pady=15)
    def worker(w,p,j,t):
        try:q.put((w,p,count(w,p,j,t),None))
        except Exception as e:q.put((w,p,None,str(e)))
    def tick():
        nonlocal busy,percent,last_text
        try:
            w,p,result,error=q.get_nowait();busy=False
            if running and 0<=wc.current()<len(worlds) and worlds[wc.current()]==w and (pfiles[pc.current()] if 0<=pc.current()<len(pfiles) else None)==p:
                if error:status.set('Waiting / error: '+error)
                else:
                    n,total,v,warnings=result;known=not warnings and total>0;percent=100*n/total if known else 0;text=(f'{n} / {total}' if known else f'{n} / ?') if fmt.get()=='Completed / total' else (str(n) if known else f'{n}+') if fmt.get()=='Completed only' else f'{percent:.1f}%' if known else '?%';score.set(text);detail.set(f'Minecraft {v}  •  '+(f'{total-n} remaining' if known else 'Catalog incomplete'));status.set('; '.join(warnings) if warnings else 'Tracking saved progress' if p else 'Waiting for first player save');draw()
                    if last_text!=text or not OUT.exists():tmp=OUT.with_suffix('.tmp');tmp.write_text(text,encoding='utf-8');os.replace(tmp,OUT);last_text=text
        except queue.Empty:pass
        except Exception as e:status.set(str(e))
        if running and not busy:
            if time.monotonic()-last_scan>12:scan()
            if 0<=wc.current()<len(worlds):
                if not pfiles:select_players()
                w=worlds[wc.current()];p=pfiles[pc.current()] if 0<=pc.current()<len(pfiles) else None;busy=True;threading.Thread(target=worker,args=(w,p,jar.get(),tech.get()),daemon=True).start()
        root.after(1500,tick)
    root.protocol('WM_DELETE_WINDOW',lambda:(save(),root.destroy()));show('Overview');scan();tick();root.mainloop()
if __name__=='__main__':main()
