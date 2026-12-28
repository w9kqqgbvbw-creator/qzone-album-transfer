# -*- coding: utf-8 -*-
"""用 photoApi 核对每个目标相册的视频数与预期是否一致。

依赖 browser-use REPL 环境（list_tabs / switch_tab / js）。
参数（环境变量）：
  QQ_UIN        目标空间 QQ 号（必填）
  ALBUM_MAP     相册配置 JSON 路径，数组元素含 {name, id, videos}，默认 ./album_map.json
  SPACE_URL_KEY 空间相册标签页 URL 匹配串，默认 user.qzone.qq.com
"""
import json, os

QQ_UIN = os.environ['QQ_UIN']
ALBUM_MAP = os.environ.get('ALBUM_MAP', 'album_map.json')
SPACE_URL_KEY = os.environ.get('SPACE_URL_KEY', 'user.qzone.qq.com')

cfg = json.load(open(ALBUM_MAP, encoding='utf-8'))


def find_space_tab():
    for t in list_tabs():
        if SPACE_URL_KEY in t['url']:
            switch_tab(t['targetId'])
            return t['targetId']
    raise RuntimeError('space album tab not found: ' + SPACE_URL_KEY)


find_space_tab()
out = {}
for item in cfg:
    name, aid = item['name'], item['id']
    code = """(async()=>{
      const f=document.querySelector('iframe[src*="photocanvas"]'); const w=f.contentWindow;
      return await new Promise((resolve)=>{
        w.seajs.use('photo.v7/common/api/photoApi/photoApi',function(api){
          api.photoList.getPhotoList({hostUin:%s, uin:%s, albumId:'%s', pageStart:0, pageNum:500})
          .done(function(d){const pl=d.photoList||[]; resolve({total:d.totalInAlbum, videos:pl.filter(x=>x.is_video).length});})
          .fail(function(d){resolve({err:d});});
        });
      });
    })()""" % (QQ_UIN, QQ_UIN, aid)
    r = js(code)
    r['expected'] = item.get('videos', 0)
    out[name] = r
    print(name, json.dumps(r, ensure_ascii=False), flush=True)
print('===TOTAL===', sum(x.get('videos', 0) for x in out.values()))
