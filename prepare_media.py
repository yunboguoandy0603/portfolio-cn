"""Assemble media from the portfolio owner's published files. No account data is used."""
import concurrent.futures, hashlib, json, os, re, shutil, subprocess
from pathlib import Path

catalog=json.loads(Path('films.json').read_text())
out=Path('site/media')
out.mkdir(parents=True,exist_ok=True)
assets='https://github.com/yunboguoandy0603/portfolio-cn/releases/download/films-v1/'

def fetch(url,dest):
    return subprocess.run(['curl','--proto','=https','--proto-redir','=https','-fsSL','--connect-timeout','10',
                           '--max-time','180','--output',str(dest),url],stderr=subprocess.DEVNULL).returncode==0

def verify_blob(p,expected):
    blob=hashlib.sha1(('blob '+str(p.stat().st_size)+'\0').encode()+p.read_bytes()).hexdigest()
    if blob!=expected:
        raise ValueError('file does not match its verified copy: '+p.name)

def prepare(item):
    key,meta=item
    name=meta['name']
    assert re.fullmatch(r'\w+',name) and re.fullmatch(r'[\w-]{11}',key)
    file=out/(name+'.mp4')
    existing=Path('media')/file.name
    if existing.is_file():
        verify_blob(existing,meta['blob'])
        shutil.copyfile(existing,file)
    elif fetch(assets+file.name,file):
        verify_blob(file,meta['blob'])
    else:
        file.unlink(missing_ok=True)
        return name
    info=json.loads(subprocess.check_output(['ffprobe','-v','error','-show_entries','format=duration:stream=codec_name','-of','json',str(file)]))
    assert abs(float(info['format']['duration'])-meta['duration']) < 0.65, name
    assert {'h264','aac'}.issubset({s['codec_name'] for s in info['streams']}),name
    poster=out/(name+'.jpg')
    if not fetch('https://i.ytimg.com/vi/'+key+'/hqdefault.jpg',poster) or poster.stat().st_size<1500 or poster.read_bytes()[:2]!=b'\xff\xd8':
        subprocess.run(['ffmpeg','-nostdin','-v','error','-y','-ss',str(min(10,meta['duration']*.45)),
             '-i',str(file),'-frames:v','1','-vf','scale=480:-2',str(poster)],check=True)
    print('Ready:',name,flush=True)

with concurrent.futures.ThreadPoolExecutor(3) as pool:
    missing=list(filter(None,pool.map(prepare,catalog.items())))
complete=not missing and len(list(out.glob('*.mp4')))==len(catalog)==15
notice='All 15 films verified.' if complete else 'Waiting for full videos: '+', '.join(missing)
print(notice)
if 'GITHUB_OUTPUT' in os.environ:
    with open(os.environ['GITHUB_OUTPUT'],'a') as fd:
        print('ready='+str(complete).lower(),file=fd)
    with open(os.environ['GITHUB_STEP_SUMMARY'],'a') as fd:
        print('### Portfolio videos\n'+notice,file=fd)
        if not complete:
            print('The site has not been published by this run. Add the missing MP4s in media/ or publish the films-v1 release.',file=fd)
elif not complete:
    raise SystemExit(notice)
