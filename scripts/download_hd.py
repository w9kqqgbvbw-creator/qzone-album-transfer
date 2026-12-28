# -*- coding: utf-8 -*-
"""下载群相册源照片的原图（高清无损转载的第一步）。

标准 Python 脚本（非 browser-use REPL）。源照片清单 HD_URLS 由浏览器上下文导出，
通常来自 groupphoto 页 GroupZone.GPHOTO.logic.getPhotoList 的游标分页结果：
[
  {"album": "相册名", "photos": [{"id": "...", "rawurl": "...", "hdurl": "...", "burl": "..."}]}
]

画质优先级：rawurl（原图直链） > hdurl（高清） > burl（缩略图，兜底）。
下载带 Referer 头，避免防盗链返回 403。

参数（环境变量）：
  HD_URLS      源照片清单 JSON 路径，默认 ./hd_urls.json
  ALBUM_MAP    相册配置 JSON（按 name 关联目标空间相册 ID），可选
  HD_TEMP_DIR  原图临时目录，默认 ./hd_temp
  HD_INDEX     输出上传索引 JSON 路径，默认 ./hd_index.json
  REFERER      下载请求 Referer，默认 https://h5.qzone.qq.com/
  TIMEOUT      单张下载超时秒数，默认 30
"""
import json, os, re, time, urllib.request

HD_URLS = os.environ.get('HD_URLS', 'hd_urls.json')
ALBUM_MAP = os.environ.get('ALBUM_MAP', '')
HD_TEMP_DIR = os.environ.get('HD_TEMP_DIR', 'hd_temp')
HD_INDEX = os.environ.get('HD_INDEX', 'hd_index.json')
REFERER = os.environ.get('REFERER', 'https://h5.qzone.qq.com/')
TIMEOUT = int(os.environ.get('TIMEOUT', '30'))
UA = ('Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 '
      '(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36')


def safe_name(s):
    return re.sub(r'[\\/:*?"<>|\s]+', '_', str(s)).strip('_')[:60] or 'album'


def pick_url(p):
    for k in ('rawurl', 'hdurl', 'burl'):
        u = p.get(k)
        if u and str(u).startswith('http'):
            return u, k
    return None, None


def download(url, path):
    req = urllib.request.Request(url, headers={'Referer': REFERER, 'User-Agent': UA})
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
                data = r.read()
            if len(data) < 1024:
                raise ValueError('too small: %d bytes' % len(data))
            with open(path, 'wb') as f:
                f.write(data)
            return len(data)
        except Exception as e:
            if attempt == 2:
                return -1
            time.sleep(1 + attempt)


album_ids = {}
if ALBUM_MAP and os.path.exists(ALBUM_MAP):
    for item in json.load(open(ALBUM_MAP, encoding='utf-8')):
        album_ids[item['name']] = item.get('id', '')

src = json.load(open(HD_URLS, encoding='utf-8'))
index = []
total_ok = total_fail = 0
for album in src:
    name = album['album']
    adir = os.path.join(HD_TEMP_DIR, safe_name(name))
    os.makedirs(adir, exist_ok=True)
    files = []
    for i, p in enumerate(album.get('photos', [])):
        if p.get('videoflag'):
            continue
        url, kind = pick_url(p)
        if not url:
            total_fail += 1
            continue
        pid = re.sub(r'[^A-Za-z0-9_-]', '', str(p.get('id', '')))[:24] or str(i)
        ext = '.jpg'
        m = re.search(r'\.(jpe?g|png|gif|webp)(\?|$)', url, re.I)
        if m:
            ext = '.' + m.group(1).lower()
        path = os.path.join(adir, '%04d_%s%s' % (i, pid, ext))
        size = download(url, path)
        if size > 0:
            files.append(os.path.abspath(path))
            total_ok += 1
        else:
            total_fail += 1
    index.append({
        'album': name,
        'qzone_id': album_ids.get(name, ''),
        'files': files,
    })
    print('ALBUM:', name, 'downloaded', len(files), flush=True)

with open(HD_INDEX, 'w', encoding='utf-8') as f:
    json.dump(index, f, ensure_ascii=False, indent=2)

print('===SUMMARY===', json.dumps({'ok': total_ok, 'fail': total_fail}, ensure_ascii=False))
