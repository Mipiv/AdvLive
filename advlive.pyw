import http.server
import os, sys, json, gzip, struct, zipfile, re, time, threading, queue, pathlib, tkinter as tk
from tkinter import ttk, filedialog, messagebox
from pathlib import Path
APP=Path(os.environ.get('LOCALAPPDATA',str(Path.home())))/'AdvLive'; APP.mkdir(parents=True,exist_ok=True)
CONFIG=APP/'settings.json'; OUT=APP/'counter.txt'
OBS_URL='http://127.0.0.1:18765/'
def publish(text):
    # Keep the same file identity for OBS watchers.
    with OUT.open('w',encoding='utf-8') as f:
        f.write(text); f.flush(); os.fsync(f.fileno())
def browser_server():
    class Handler(http.server.BaseHTTPRequestHandler):
        def log_message(self,*args): pass
        def do_GET(self):
            if self.path=='/counter':
                try: body=OUT.read_bytes()
                except OSError: body=b''
                mime='text/plain; charset=utf-8'
            elif self.path=='/':
                body=b'''<!doctype html><meta charset=utf-8><style>body{margin:0;background:transparent;color:white;font:bold 56px Arial;text-shadow:0 2px 4px black,2px 0 black,-2px 0 black} </style><div id=c></div><script>async function tick(){try{let r=await fetch('/counter',{cache:'no-store'});if(r.ok){let t=await r.text();if(t)document.getElementById('c').textContent=t}}catch(e){}setTimeout(tick,500)}tick()</script>''';mime='text/html; charset=utf-8'
            else: self.send_error(404);return
            self.send_response(200);self.send_header('Content-Type',mime);self.send_header('Cache-Control','no-store');self.end_headers();self.wfile.write(body)
    server=http.server.ThreadingHTTPServer(('127.0.0.1',18765),Handler)
    threading.Thread(target=server.serve_forever,daemon=True).start();return server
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
    dirs=[game/'versions',a/'.minecraft'/'versions',a/'PrismLauncher'/'libraries'/'com'/'mojang'/'minecraft',a/'PrismLauncher'/'libraries'/'com'/'mojang'/'minecraft-client',game.parent.parent.parent/'libraries'/'com'/'mojang'/'minecraft-client',game.parent.parent/'libraries'/'com'/'mojang'/'minecraft-client',game.parent.parent.parent/'libraries'/'com'/'mojang'/'minecraft',a/'MultiMC'/'libraries'/'com'/'mojang'/'minecraft',game.parent.parent/'libraries'/'com'/'mojang'/'minecraft',game.parent.parent.parent/'libraries'/'com'/'mojang'/'minecraft']
    for d in dirs:
        for p in [d/version/(version+'.jar'),d/version/('minecraft-'+version+'-client.jar'),d/version/('minecraft-'+version+'.jar'),d/version/('minecraft-client-'+version+'.jar')]:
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
        if fmt==(0,0) and meta.get('overlays',{}).get('entries'):raise ValueError('Unknown data pack format for overlays')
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
    basejar=jar_for(w,v,override)
    fmt=None
    if basejar:
        try:
            with zipfile.ZipFile(basejar) as z:
                meta=json.loads(z.read('version.json')); f=meta.get('pack_version',{}); f=([f['data_major'],f.get('data_minor',0)] if 'data_major' in f else f.get('data')) if isinstance(f,dict) else f; fmt=format_num(f)
        except Exception:pass
    if fmt is None:
        # Older vanilla versions have no overlay feature; only report uncertainty if overlays are present.
        fmt=(94,1) if v=='1.21.11' else (0,0)
    for name in enabled:
        if name=='vanilla':
            p=basejar
            if not p:warnings.append('Minecraft JAR not found. Select it in Settings.');continue
        elif name.startswith('file/'):
            p=w/'datapacks'/name[5:]
            if not p.exists():warnings.append('Missing pack: '+name);continue
        else:
            # Fabric's aggregate resource pack may contain mod-defined advancements.
            if name in ('fabric','fabric-resource-loader-v0') or name.startswith('mod/'):
                mods=w.parent.parent/'mods'; candidates=list(mods.glob('*.jar'))
                if name.startswith('mod/'):
                    mid=name[4:]; selected=[]
                    for candidate in candidates:
                        try:
                            with zipfile.ZipFile(candidate) as z:
                                if json.loads(z.read('fabric.mod.json')).get('id')==mid:selected.append(candidate)
                        except Exception:pass
                    candidates=selected
                for candidate in candidates:
                    try:apply_pack(candidate,defs,fmt)
                    except Exception as e:warnings.append(f'Cannot scan {candidate.name}: {e}')
                warnings.append('Mod resources: estimated catalog; runtime additions may differ');continue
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
    config=load_settings(); root=tk.Tk(); root.title('AdvLive | Studio'); root.geometry('1120x800'); root.minsize(960,760)
    BG='#101116'; PAPER='#1b1d27'; INK='#f4f3fb'; MUTED='#a9aabe'; ACC='#b5a1ff'; SOFT='#303345'; WHITE='#252838'
    root.configure(bg=BG)
    try: server=browser_server()
    except OSError: server=None
    if not OUT.exists():publish('—')
    try:
        if os.name=='nt':
            import ctypes
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID('Zelveex.AdvLive.Studio')
        root.iconphoto(True,tk.PhotoImage(file=str(Path(__file__).parent/'icon.png')))
    except Exception: pass
    style=ttk.Style();style.theme_use('clam');style.configure('TCombobox',fieldbackground=WHITE,background=SOFT,foreground=INK,arrowcolor=ACC,padding=9,bordercolor=SOFT);style.map('TCombobox',fieldbackground=[('readonly',WHITE)],foreground=[('readonly',INK)]);style.configure('TCheckbutton',background=PAPER,foreground=INK,font=('Segoe UI',11));style.map('TCheckbutton',background=[('active',PAPER)]);style.configure('TEntry',padding=8,fieldbackground=WHITE,foreground=INK)
    auto=tk.BooleanVar(value=config.get('auto',True));tech=tk.BooleanVar(value=config.get('technical',False));fmt=tk.StringVar(value=config.get('format','Completed / total'));jar=tk.StringVar(value=config.get('jar',''));world=tk.StringVar();player=tk.StringVar();score=tk.StringVar(value='—');detail=tk.StringVar(value='Waiting for Minecraft');status=tk.StringVar(value='Looking for your worlds…');running=True;worlds=[];pfiles=[];q=queue.Queue();busy=False;last_scan=0;percent=0;last_text=None
    translations={'Overview': ('Обзор', 'Огляд'), 'Settings': ('Настройки', 'Налаштування'), 'OBS Studio': ('OBS Studio', 'OBS Studio'), 'WORKSPACE': ('РАБОЧАЯ ОБЛАСТЬ', 'РОБОЧА ОБЛАСТЬ'), 'LOCAL ONLY': ('ТОЛЬКО ЛОКАЛЬНО', 'ЛИШЕ ЛОКАЛЬНО'), 'Your world stays yours.': ('Твой мир остаётся твоим.', 'Твій світ залишається твоїм.'), 'Your progress': ('Твой прогресс', 'Твій прогрес'), 'Every achievement is a little victory.': ('Каждое достижение имеет значение.', 'Кожне досягнення має значення.'), 'CURRENT WORLD': ('ТЕКУЩИЙ МИР', 'ПОТОЧНИЙ СВІТ'), 'Player save • automatically selected': ('Сохранение игрока', 'Збереження гравця'), 'ADVANCEMENTS': ('ДОСТИЖЕНИЯ', 'ДОСЯГНЕННЯ'), 'Pause tracking': ('Пауза', 'Пауза'), 'Resume tracking': ('Продолжить', 'Продовжити'), 'Refresh worlds': ('Обновить миры', 'Оновити світи'), 'Copy OBS path': ('Путь для OBS', 'Шлях для OBS'), 'Make it yours': ('Настройки приложения', 'Налаштування застосунку'), 'Automatically select latest saved world': ('Автоматически выбирать последний мир', 'Автоматично вибирати останній світ'), 'Include technical advancements': ('Учитывать технические достижения', 'Враховувати технічні досягнення'), 'Overlay format': ('Формат счётчика', 'Формат лічильника'), 'Additional Minecraft folders': ('Дополнительные папки Minecraft', 'Додаткові папки Minecraft'), 'Add folder': ('Добавить папку', 'Додати папку'), 'Remove': ('Удалить', 'Видалити'), 'Minecraft JAR override': ('Файл версии Minecraft (необязательно)', 'Файл версії Minecraft (необов’язково)'), 'Browse JAR': ('Выбрать JAR', 'Вибрати JAR'), 'Clear': ('Очистить', 'Очистити'), 'Ready for the spotlight': ('Подключение OBS', 'Підключення OBS'), 'Connect your overlay': ('Настройка оверлея', 'Налаштування оверлею'), 'Copy file path': ('Копировать путь', 'Копіювати шлях'), 'OVERLAY PREVIEW': ('ПРЕДПРОСМОТР', 'ПОПЕРЕДНІЙ ПЕРЕГЛЯД'), 'Keep AdvLive running while you stream. Updates follow game saves.': ('Не закрывай AdvLive на стриме. Обновления после сохранения игры.', 'Не закривай AdvLive під час стриму. Оновлення після збереження гри.'), '1. Add a Text (GDI+) source in OBS.\n2. Enable Read from file.\n3. Select the counter.txt file below.\n4. Choose your font, size and colour.': ('1. Добавь источник Текст (GDI+) в OBS.\n2. Включи чтение из файла.\n3. Выбери counter.txt по пути ниже.\n4. Настрой шрифт, размер и цвет.', '1. Додай джерело Текст (GDI+) в OBS.\n2. Увімкни читання з файлу.\n3. Вибери counter.txt за шляхом нижче.\n4. Налаштуй шрифт, розмір та колір.'), 'Setup guide': ('Инструкция', 'Інструкція'), 'Language': ('Язык', 'Мова'), 'Close': ('Закрыть', 'Закрити'), 'Completed / total': ('Выполнено / всего', 'Виконано / всього'), 'Completed only': ('Только выполненные', 'Лише виконані'), 'Percentage': ('Проценты', 'Відсотки'), 'No worlds found': ('Миры не найдены', 'Світи не знайдено'), 'No player save yet': ('Нет сохранения игрока', 'Немає збереження гравця'), 'Tracking saved progress': ('Отслеживание сохранений', 'Відстеження збережень'), 'Waiting for first player save': ('Ожидание сохранения игрока', 'Очікування збереження гравця'), 'Catalog incomplete': ('Каталог неполный', 'Каталог неповний'), 'Waiting for Minecraft': ('Ожидание Minecraft', 'Очікування Minecraft'), 'Looking for your worlds…': ('Поиск миров…', 'Пошук світів…'), 'Add a Minecraft folder in Settings': ('Добавь папку Minecraft в настройках', 'Додай папку Minecraft у налаштуваннях'), 'Tracking paused': ('Отслеживание приостановлено', 'Відстеження призупинено'), 'Tracking resumed': ('Отслеживание продолжено', 'Відстеження відновлено'), 'OBS path copied to clipboard': ('Путь OBS скопирован', 'Шлях OBS скопійовано')}
    translations.update({'Copy folder':('Копировать папку','Копіювати папку'),'Open folder':('Открыть папку','Відкрити папку'),'Copy browser URL':('Копировать URL','Копіювати URL'),'Browser Source (live polling)':('Источник Браузер (автообновление)','Джерело Браузер (автооновлення)')})
    lang=tk.StringVar(value=config.get('language','English')); localized=[]
    def tr(text):
        return translations.get(text,(text,text))[0 if lang.get()=='Русский' else 1] if lang.get()!='English' else text
    def refresh_language():
        config['language']=lang.get();save()
        for fn,key in localized:
            try:fn(tr(key))
            except tk.TclError:pass
        format_display.set(tr(fmt.get()));fc['values']=[tr(x) for x in formats]
        pause[0].itemconfigure(pause[1],text=tr('Pause tracking' if running else 'Resume tracking'))
    def label(parent,text='',size=11,fg=INK,bg=PAPER,bold=False,**kw):
        obj=tk.Label(parent,text=tr(text),font=('Segoe UI',size,'bold' if bold else 'normal'),fg=fg,bg=bg,**kw)
        if text:localized.append((lambda v,o=obj:o.configure(text=v),text))
        return obj
    def rounded(c,x,y,w,h,r,fill,outline=''):
        pts=[x+r,y,x+w-r,y,x+w,y,x+w,y+r,x+w,y+h-r,x+w,y+h,x+w-r,y+h,x+r,y+h,x,y+h,x,y+h-r,x,y+r,x,y]
        return c.create_polygon(pts,smooth=True,splinesteps=24,fill=fill,outline=outline,width=1)
    def button(parent,text,cmd,primary=False,width=150):
        bg=parent.cget('bg');c=tk.Canvas(parent,width=width,height=43,bg=bg,highlightthickness=0,cursor='hand2',takefocus=True);fill=ACC if primary else SOFT;shape=rounded(c,1,1,width-2,41,14,fill);t=c.create_text(width/2,21,text=tr(text),fill=BG if primary else INK,font=('Segoe UI',10,'bold'));c.bind('<Enter>',lambda e:c.itemconfigure(shape,fill='#d0c2ff' if primary else '#41465e'));c.bind('<Leave>',lambda e:c.itemconfigure(shape,fill=fill));c.bind('<Button-1>',lambda e:cmd());c.bind('<Return>',lambda e:cmd());localized.append((lambda v,c=c,t=t:c.itemconfigure(t,text=v),text));return c,t
    def card(parent):
        border=tk.Frame(parent,bg=SOFT,padx=1,pady=1);inner=tk.Frame(border,bg=PAPER,padx=22,pady=17);inner.pack(fill='both',expand=True);return border,inner
    shell=tk.Frame(root,bg=BG,padx=24,pady=22);shell.pack(fill='both',expand=True);header=tk.Frame(shell,bg=BG);header.pack(fill='x',pady=(0,20));label(header,'AdvLive',30,INK,BG,True).pack(side='left');label(header,'STUDIO  /  1.4.0 ALPHA',10,MUTED,BG,True).pack(side='right',pady=10)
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
        hero.delete('all');w=hero.winfo_width();h=hero.winfo_height();y=max(12,h/2-52)
        hero.create_text(8,y,text=score.get(),anchor='nw',font=('Segoe UI',44,'bold'),fill=INK)
        hero.create_text(10,y+70,text=detail.get(),anchor='nw',font=('Segoe UI',11),fill=MUTED)
        if '/' in score.get() and percent>=0:
            rounded(hero,10,y+100,max(20,w-20),10,5,SOFT)
            if percent>0:rounded(hero,10,y+100,max(3,(w-20)*percent/100),10,5,ACC)

    hero.bind('<Configure>',draw);label(f,textvariable=status,size=10,fg=MUTED,wraplength=550,justify='left').pack(anchor='w',pady=(4,0));actions=tk.Frame(dash,bg=BG);actions.pack(fill='x');
    def toggle():
        nonlocal running
        running=not running;pause[0].itemconfigure(pause[1],text=tr('Pause tracking' if running else 'Resume tracking'));status.set(tr('Tracking resumed') if running else tr('Tracking paused'))
    pause=button(actions,'Pause tracking',toggle,True,170);pause[0].pack(side='left');button(actions,'Refresh worlds',lambda:scan(),width=150)[0].pack(side='left',padx=8)
    def copy():root.clipboard_clear();root.clipboard_append(str(APP));status.set(tr('OBS path copied to clipboard'))
    button(actions,'Copy OBS path',copy,width=150)[0].pack(side='right')
    def save():
        config.update(auto=auto.get(),technical=tech.get(),format=fmt.get(),jar=jar.get(),world=str(worlds[wc.current()]) if 0<=wc.current()<len(worlds) else config.get('world',''),player=str(pfiles[pc.current()]) if 0<=pc.current()<len(pfiles) else config.get('player',''));CONFIG.write_text(json.dumps(config,indent=2),encoding='utf-8')
    def select_players():
        nonlocal pfiles
        if wc.current()<0:return
        pfiles=players(worlds[wc.current()]);pc['values']=[p.stem for p in pfiles];idx=next((i for i,p in enumerate(pfiles) if str(p)==config.get('player')),0) if not auto.get() else 0
        if pfiles:pc.current(idx)
        else:player.set(tr('No player save yet'))
    def scan():
        nonlocal worlds,last_scan
        old=str(worlds[wc.current()]) if 0<=wc.current()<len(worlds) else config.get('world','');worlds=discover(config.get('roots',[]));wc['values']=[f'{w.name}   •   {w.parent.parent.name}' for w in worlds];last_scan=time.monotonic()
        if worlds:wc.current(0 if auto.get() else next((i for i,w in enumerate(worlds) if str(w)==old),0));select_players()
        else:world.set(tr('No worlds found'));status.set(tr('Add a Minecraft folder in Settings'))
    def manual(e=None):auto.set(False);select_players();save()
    wc.bind('<<ComboboxSelected>>',manual);pc.bind('<<ComboboxSelected>>',lambda e:save())
    settings=views['Settings'];label(settings,'Make it yours',24,INK,BG,True).pack(anchor='w',pady=(0,12));b,f=card(settings);b.pack(fill='both',expand=True);
    for key,var,cmd in [('Automatically select latest saved world',auto,lambda:(save(),scan())),('Include technical advancements',tech,save)]:
        cb=ttk.Checkbutton(f,text=tr(key),variable=var,command=cmd);cb.pack(anchor='w',pady=5);localized.append((lambda v,c=cb:c.configure(text=v),key))
    label(f,'Overlay format',11,bold=True).pack(anchor='w',pady=(12,4));formats=['Completed / total','Completed only','Percentage'];format_display=tk.StringVar(value=tr(fmt.get()));fc=ttk.Combobox(f,textvariable=format_display,values=[tr(x) for x in formats],state='readonly');fc.pack(fill='x');fc.bind('<<ComboboxSelected>>',lambda e:(fmt.set(formats[fc.current()]),save()));label(f,'Additional Minecraft folders',11,bold=True).pack(anchor='w',pady=(12,4));lb=tk.Listbox(f,height=3,bg=WHITE,fg=INK,highlightthickness=0,relief='flat',selectbackground=ACC);lb.pack(fill='x');
    def update_roots():lb.delete(0,'end');[lb.insert('end',x) for x in config.get('roots',[])];save();scan()
    def add_root():
        p=filedialog.askdirectory()
        if p:config.setdefault('roots',[]).append(p);update_roots()
    def remove_root():
        if lb.curselection():config['roots'].pop(lb.curselection()[0]);update_roots()
    r=tk.Frame(f,bg=PAPER);r.pack(fill='x',pady=4);add_button=button(r,'Add folder',add_root)[0];add_button.pack(side='left');button(r,'Remove',remove_root)[0].pack(side='left',padx=8);[lb.insert('end',x) for x in config.get('roots',[])];label(f,'Minecraft JAR override',11,bold=True).pack(anchor='w',pady=(10,4));ttk.Entry(f,textvariable=jar).pack(fill='x')
    def pick():
        p=filedialog.askopenfilename(filetypes=[('Minecraft JAR','*.jar')]);
        if p:jar.set(p);save()
    r=tk.Frame(f,bg=PAPER);r.pack(fill='x',pady=4);button(r,'Browse JAR',pick)[0].pack(side='left');button(r,'Clear',lambda:(jar.set(''),save()))[0].pack(side='left',padx=8)
    obs=views['OBS Studio'];label(obs,'Ready for the spotlight',24,INK,BG,True).pack(anchor='w',pady=(0,12));b,f=card(obs);b.pack(fill='x');label(f,'Connect your overlay',17,bold=True).pack(anchor='w');label(f,'1. Add a Text (GDI+) source in OBS.\n2. Enable Read from file.\n3. Select the counter.txt file below.\n4. Choose your font, size and colour.',12,justify='left').pack(anchor='w',pady=15);ttk.Entry(f,textvariable=tk.StringVar(value=str(APP)),state='readonly').pack(fill='x');copy_button=button(f,'Copy folder',copy,True)[0];copy_button.pack(anchor='w',pady=8);button(f,'Open folder',lambda:os.startfile(str(APP)) if os.name=='nt' else None)[0].pack(anchor='w');label(f,'Browser Source (live polling)',11,bold=True).pack(anchor='w',pady=(8,2));ttk.Entry(f,textvariable=tk.StringVar(value=OBS_URL if server else 'Unavailable'),state='readonly').pack(fill='x');button(f,'Copy browser URL',lambda:(root.clipboard_clear(),root.clipboard_append(OBS_URL)),width=180)[0].pack(anchor='w',pady=4);label(f,'Keep AdvLive running while you stream. Updates follow game saves.',10,MUTED,wraplength=520,justify='left').pack(anchor='w')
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
                    n,total,v,warnings=result;known=not warnings and total>0;percent=100*n/total if known else 0;text=(f'{n} / {total}' if known else str(n)) if fmt.get()=='Completed / total' else str(n) if fmt.get()=='Completed only' else f'{percent:.1f}%' if known else '?%';score.set(text);detail.set(f'Minecraft {v}  •  '+((f'{total-n} '+({'English':'remaining','Русский':'осталось','Українська':'залишилось'}[lang.get()])) if known else tr('Catalog incomplete')));status.set('; '.join(warnings) if warnings else tr('Tracking saved progress') if p else tr('Waiting for first player save'));draw()
                    if last_text!=text or not OUT.exists():publish(text);last_text=text
        except queue.Empty:pass
        except Exception as e:status.set(str(e))
        if running and not busy:
            if time.monotonic()-last_scan>12:scan()
            if 0<=wc.current()<len(worlds):
                if not pfiles:select_players()
                w=worlds[wc.current()];p=pfiles[pc.current()] if 0<=pc.current()<len(pfiles) else None;busy=True;threading.Thread(target=worker,args=(w,p,jar.get(),tech.get()),daemon=True).start()
        root.after(750,tick)
    def guide():
        steps=[('Overview',wc,('Choose the world here.','Выбери мир здесь.','Обери світ тут.')),('Settings',add_button,('If no world was found, add the Minecraft folder here.','Если мир не найден, добавь папку Minecraft здесь.','Якщо світ не знайдено, додай папку Minecraft тут.')),('Overview',hero,('Check the progress here. The total appears only when the catalog is resolved.','Проверь прогресс здесь. Итог показывается только при полном каталоге.','Перевір прогрес тут. Підсумок показується лише за повного каталогу.')),('OBS Studio',copy_button,('Copy the folder, then select counter.txt in OBS. Or use the Browser Source URL.','Скопируй папку и выбери counter.txt в OBS. Или используй адрес источника Браузер.','Скопіюй папку та обери counter.txt в OBS. Або використай адресу джерела Браузер.'))]
        state={'i':0,'tip':None}
        def advance(delta=0):
            if state['tip'] and state['tip'].winfo_exists():state['tip'].destroy()
            state['tip']=None
            state['i']=max(0,state['i']+delta)
            if state['i']>=len(steps):return
            page,target,msg=steps[state['i']];show(page);root.update_idletasks()
            tip=tk.Toplevel(root);state['tip']=tip;tip.overrideredirect(True);tip.transient(root);tip.configure(bg=ACC)
            x=target.winfo_rootx();y=target.winfo_rooty()+target.winfo_height();width=340
            tip.geometry(f'{width}x154+{max(0,min(x,root.winfo_screenwidth()-width))}+{max(0,min(y,root.winfo_screenheight()-154))}')
            panel=tk.Frame(tip,bg=PAPER,padx=14,pady=8);panel.pack(fill='both',expand=True,padx=2,pady=2)
            tk.Label(panel,text=f'↑   {state["i"]+1} / {len(steps)}',bg=PAPER,fg=ACC,font=('Segoe UI',18,'bold')).pack(anchor='w')
            loc=0 if lang.get()=='English' else 1 if lang.get()=='Русский' else 2
            tk.Label(panel,text=msg[loc],bg=PAPER,fg=INK,wraplength=305,justify='left').pack(anchor='w',fill='x')
            bar=tk.Frame(panel,bg=PAPER);bar.pack(side='bottom',fill='x');button(bar,'←',lambda:advance(-1),width=60)[0].pack(side='left');button(bar,'→',lambda:advance(1),True,60)[0].pack(side='left',padx=4);button(bar,'Close',tip.destroy,width=95)[0].pack(side='right')
        advance()
    label(settings,'Language',11,INK,BG,True).pack(anchor='w',pady=(8,3));lc=ttk.Combobox(settings,textvariable=lang,values=['English','Русский','Українська'],state='readonly',width=15);lc.pack(anchor='w');lc.bind('<<ComboboxSelected>>',lambda e:refresh_language());button(settings,'Setup guide',guide,width=180)[0].pack(anchor='w',pady=7)
    if not config.get('guide_seen'):
        config['guide_seen']=True;root.after(650,guide)
    root.protocol('WM_DELETE_WINDOW',lambda:(save(),root.destroy()));show('Overview');scan();tick();root.mainloop()
if __name__=='__main__':main()
