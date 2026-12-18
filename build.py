"""Rebuild only the video layer of the pinned portfolio. No writes to the source."""
import json
import re
import shutil
import subprocess
from pathlib import Path
from pypdf import PdfReader, PdfWriter

src=Path('original')
out=Path('site')
out.mkdir(exist_ok=True)
names={k:v["name"] for k,v in json.loads(Path("films.json").read_text()).items()}
assert len(names)==15 and len(set(names.values()))==15

def add(source,rel):
    target=out/rel
    assert out.resolve() in target.resolve().parents and source.is_file() and not source.is_symlink()
    target.parent.mkdir(exist_ok=True,parents=True)
    shutil.copyfile(source,target)

def replace(file,s):
    (out/file).write_text(s,encoding='utf8')

def read(file):
    return (src/file).read_text(encoding='utf8')

for f in ['index.html','shattered-jade.html','tweaks-panel.jsx','images.state.json','works-render.js','image-slot.js','rain-page.js']:
    add(src/f,f)
for f in (src/'assets').rglob('*'):
    if f.is_file() and f.suffix.lower() in ['.png','.jpg','.jpeg','.webp','.pdf','.svg','.gif']:
        add(f,f.relative_to(src))
for f in (src/'uploads').rglob('*.png'):
    if f.name in read('images.state.json'):
        add(f,f.relative_to(src))

def public_cv():
    # Keep the original two-page CV at its original URL, with email-only contact.
    cv='assets/cv/Yunbo_Guo_CV.pdf'
    reader=PdfReader(src/cv)
    writer=PdfWriter(clone_from=reader)
    page=writer.pages[0]
    stream=page['/Contents']
    data=stream.get_data()
    line=re.search(rb'[0-9.]+ (776\.[0-9]+) Td /F2 9\.5 Tf\[<[0-9A-Fa-f]+>1<0404([0-9A-Fa-f]+)>\]TJ',data)
    assert line and len(reader.pages)==2
    first_contact=reader.pages[0].extract_text().splitlines()[1]
    phone,emails=first_contact.split('  ·  ',1)
    assert phone.startswith('+86 ') and emails.count('@') in (2,3)
    font=page['/Resources']['/Font']['/F2'].get_object()
    first=int(font['/FirstChar'])
    widths=font['/Widths']
    encoded=line[2]
    width=sum(float(widths[c-first]) for c in bytes.fromhex(encoded.decode('ascii')))*.0095
    x=(float(page.mediabox.width)-width)/2
    new_line=f'{x:.3f} {line[1].decode("ascii")} Td /F2 9.5 Tf<'.encode('ascii')+encoded+b'>Tj'
    stream.set_data(data[:line.start()]+new_line+data[line.end():])
    writer.write(str(out/cv))
    check=PdfReader(out/cv)
    assert check.pages[0].extract_text()==reader.pages[0].extract_text().replace(first_contact,emails)
    assert check.pages[1].extract_text()==reader.pages[1].extract_text()
public_cv()

mapping=json.dumps(names,separators=(',',':'))
changed=0
for p in src.glob('*-page.js'):
    s=read(p.name)
    if 'https://www.youtube.com/embed/' not in s:
        assert p.name=='rain-page.js'
        continue
    s=s.replace("e.target.closest('.sj-yt')","e.target.closest('button.sj-yt[data-yt]')")
    s,count=re.subn(r'https://i\.ytimg\.com/vi/\' \+ (id|v\.id) \+ \'/hqdefault\.jpg',lambda m:"media/' + "+mapping+"["+m[1]+"] + '.jpg",s)
    assert count==1,(count,p)
    if p.name=='lightofmylife-page.js':
        s=s.replace("https://youtu.be/' + DEFAULT_YT + '","media/lightofmylife.mp4").replace('Watch on YouTube','Open film').replace(r'\u5728 YouTube \u89c2\u770b','单独播放')
    part=re.search(r"var f = document.createElement\('iframe'\);(.+?)(btn|b)\.parentNode\.replaceChild\(f, (?:btn|b)\);",s,re.S)
    assert part,p
    cls=re.search(r"f\.className = '([^']+)';",part[1])[1]
    title=re.search(r"f\.title = (.+?);",part[1])[1]
    new="""var movie = MAP[id];
      if (!movie) return;
      var f = document.createElement('video');
      f.className = 'CLASS';
      f.title = TITLE;
      f.setAttribute('aria-label', f.title);
      f.controls = true;
      f.playsInline = true;
      f.preload = 'none';
      f.poster = 'media/' + movie + '.jpg';
      f.src = 'media/' + movie + '.mp4';
      f.style.objectFit = 'contain';
      f.addEventListener('keydown',function(e){e.stopPropagation()});
      f.addEventListener('play',function(){
        document.querySelectorAll('video').forEach(function(v){if(v!==f)v.pause()});
      });
      if ('IntersectionObserver' in window) {
        var seen=false;
        var observer=new IntersectionObserver(function(entries){
          if(entries[0].isIntersecting)seen=true;
          else if(seen){f.pause();if(!f.isConnected)observer.disconnect()}
        });
        observer.observe(f);
      }
      BUTTON.parentNode.replaceChild(f, BUTTON);
      f.play().catch(function(){});""".replace('MAP',mapping).replace('CLASS',cls).replace('TITLE',title).replace('BUTTON',part[2])
    s=s[:part.start()]+new+s[part.end():]
    assert 'youtube.com/embed' not in s and 'i.ytimg.com' not in s
    replace(p.name,s)
    changed+=1
assert changed==11
slots=json.loads(read('videos.state.json'))
assert len(slots)==12
replace('videos.state.json',json.dumps({k:'media/'+names[re.search(r'youtu\.be/([\w-]{11})',v)[1]]+'.mp4' for k,v in slots.items()}))
s=read('video-slot.js').replace("node.preload = 'metadata';","node.preload = 'none'; if (/^media\\//.test(emb.src)) node.poster = emb.src.replace(/\\.mp4$/,'.jpg');")
s=s.replace("return { type: 'iframe', src: 'https://www.youtube.com/embed/' + m[1] };","return { type: 'video', src: 'media/' + "+mapping+"[m[1]] + '.mp4' };")
replace('video-slot.js',s)
s=read('works-data.js').replace('https://youtu.be/pkTJHfpc-wk','media/lightofmylife.mp4').replace("play_label_en: 'Watch on YouTube', play_label_zh: '在 YouTube 观看'","play_label_en: 'Open film', play_label_zh: '单独播放'")
replace('works-data.js',s)
for entry in ['index.html','shattered-jade.html']:
    assert (src/entry).read_bytes()==(out/entry).read_bytes()
for f in out.glob('*.js'):
    subprocess.run(['node','--check',str(f)],check=True)
print('Original HTML identical. All project players patched.')
