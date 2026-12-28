# -*- coding: utf-8 -*-
"""按相册分组把已下载的群视频上传到目标空间相册。

依赖 browser-use REPL 环境（list_tabs / switch_tab / js / upload_file）。
参数（环境变量）：
  VIDEOS_INDEX  视频索引 JSON 路径，条目含 {album, qzone_id, file}，默认 ./qzone_videos/index.json
  DONE_ALBUMS   已完成的相册 ID，逗号分隔，用于断点续传，默认空
  SPACE_URL_KEY 空间相册标签页 URL 匹配串，默认 user.qzone.qq.com
"""
import time, json, os

INDEX = os.environ.get('VIDEOS_INDEX', 'qzone_videos/index.json')
SPACE_URL_KEY = os.environ.get('SPACE_URL_KEY', 'user.qzone.qq.com')
done_albums = set(x.strip() for x in os.environ.get('DONE_ALBUMS', '').split(',') if x.strip())

idx = json.load(open(INDEX, encoding='utf-8'))


def find_space_tab():
    for t in list_tabs():
        if SPACE_URL_KEY in t['url']:
            switch_tab(t['targetId'])
            return t['targetId']
    raise RuntimeError('space album tab not found: ' + SPACE_URL_KEY)


def home():
    js("""(()=>{
      const d=document.querySelector('iframe[src*="photocanvas"]').contentDocument;
      const a=d.getElementById('back_btn_album');
      if(a){a.click(); return 'back';}
      return 'home';
    })()""")
    time.sleep(2.5)


def open_dialog(dst):
    js("""(()=>{const d=document.querySelector('iframe[src*="photocanvas"]').contentDocument; d.querySelector('.j-album-new-upload-btn a').click(); return 1;})()""")
    time.sleep(2)
    js("""(()=>{
      const f=document.getElementById('photoUploadDialog');
      const u=f.src.replace(/&a_id=[^&]*/,'')+'&a_id=%s';
      f.src=u; f.contentWindow.location.reload(); return 1;
    })()""" % dst)
    time.sleep(3)
    return js("""(()=>{const d=document.getElementById('photoUploadDialog').contentDocument; const a=d.querySelector('.ablum_info'); return {name:d.querySelector('.js_album_name')?d.querySelector('.js_album_name').innerText:null, aid:a?a.getAttribute('_aid'):null};})()""" % dst)


def upload_group(dst, files):
    info = open_dialog(dst)
    if info.get('aid') != dst:
        return {'dst': dst, 'err': 'album mismatch: ' + str(info)}
    n = upload_file('input.j-input-add', files)
    time.sleep(1)
    js("""(()=>{const d=document.getElementById('photoUploadDialog').contentDocument; d.querySelector('.j-btn-start').click(); return 1;})()""")
    done = None
    for i in range(60):
        time.sleep(2)
        st = js("""(()=>{
          const f=document.getElementById('photoUploadDialog');
          if(!f) return 'no-dialog';
          const d=f.contentDocument;
          return d?d.body.innerText.slice(0,200):'loading';
        })()""")
        if '成功上传' in str(st):
            done = st
            break
        if '上传失败' in str(st) or '失败' in str(st):
            done = 'FAIL:' + str(st)
            break
    return {'dst': dst, 'info': info, 'selected': n, 'result': done}


find_space_tab()
home()
results = []
groups = {}
for x in idx:
    if x.get('qzone_id') in done_albums:
        continue
    groups.setdefault(x['qzone_id'], []).append(x['file'])

for dst, files in groups.items():
    try:
        r = upload_group(dst, files)
        results.append(r)
        print('DONE:', json.dumps(r, ensure_ascii=False), flush=True)
        home()
    except Exception as e:
        results.append({'dst': dst, 'err': str(e)})
        print('ERROR:', json.dumps(results[-1], ensure_ascii=False), flush=True)
        try: home()
        except Exception: pass

print('===SUMMARY===')
print(json.dumps(results, ensure_ascii=False))
