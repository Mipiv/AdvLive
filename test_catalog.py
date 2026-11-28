import runpy,tempfile,zipfile,json,struct,gzip
from pathlib import Path
m=runpy.run_path(str(Path(__file__).with_name('advlive.pyw')))
with tempfile.TemporaryDirectory() as d:
 w=Path(d); (w/'datapacks').mkdir();
 def st(s):b=s.encode();return struct.pack('>H',len(b))+b
 def tag(t,n,p):return bytes([t])+st(n)+p
 packs=['vanilla','file/custom.zip']; data=tag(10,'Version',tag(8,'Name',st('1.21.11'))+b'\0')+tag(10,'DataPacks',tag(9,'Enabled',b'\x08'+struct.pack('>i',len(packs))+b''.join(map(st,packs)))+b'\0')+b'\0'
 (w/'level.dat').write_bytes(gzip.compress(tag(10,'',tag(10,'Data',data)+b'\0')))
 jar=w/'game.jar'; display={'display':{'title':'A'},'criteria':{}}
 with zipfile.ZipFile(jar,'w') as z:
  for k,o in [('minecraft:story/a',display),('minecraft:recipes/a',display),('minecraft:internal/a',{})]:
   n,p=k.split(':');z.writestr(f'data/{n}/advancement/{p}.json',json.dumps(o))
 with zipfile.ZipFile(w/'datapacks/custom.zip','w') as z:
  z.writestr('data/minecraft/advancement/story/a.json',json.dumps(display));z.writestr('data/custom/advancement/b.json',json.dumps(display))
 p=w/'player.json';p.write_text(json.dumps({'minecraft:story/a':{'done':True},'custom:b':{'done':False},'minecraft:recipes/a':{'done':True},'old:a':{'done':True}}))
 assert m['count'](w,p,str(jar))[:2]==(1,2)
 assert m['count'](w,p,str(jar),True)[:2]==(1,3)
 print('PASS: enabled packs, override deduplication, recipe/technical filters, completed-only count')
