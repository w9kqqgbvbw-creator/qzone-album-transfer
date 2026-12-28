# -*- coding: utf-8 -*-
"""高清无损转载：以原图尺寸上传到目标空间相册，并可选清理低清缩略图。

依赖 browser-use REPL 环境（list_tabs / switch_tab / js / upload_file / goto_url / close_dialogs）。
画质说明：群相册「批量转载」会把图片压到 800px 宽；高清无损采用「下载源图原图 →
H5 上传弹窗高清档上传」（photo_type_1 高清档；photo_type_2 原图档需黄钻）。

相册属性（权限/亲子/宝宝生日/分类）全部可定制、可逐项关闭，由 album_options.json
与环境变量共同驱动；SET_META=0 可完全跳过相册属性设置，仅上传高清图。

参数（环境变量）：
  HD_INDEX           download_hd.py 输出的索引 JSON，默认 ./hd_index.json
  ALBUM_MAP          相册配置 JSON（含 name/id），默认 ./album_map.json
  QQ_UIN             目标空间 QQ 号（查询/删除旧图用，必填）
  ALBUM_OPTIONS      相册属性配置 JSON 路径，默认 ./album_options.json（可选）
  SET_META           是否设置相册属性（1/0），默认 1
  PERMISSION         权限选项值，默认 3（仅自己可见）；none/空 表示不改
  BABY_TYPE          是否勾选亲子类型（1/0），默认 1
  BABY_DATE          宝宝出生日期 YYYY-MM-DD，默认空（不填日期）
  ALBUM_CLASS        相册分类，默认 101（人物）；none/空 表示不改
  PHOTO_TYPE         上传画质档，默认 photo_type_1（高清档，保留全尺寸）
  OLD_MAX_WIDTH      旧缩略图判定宽度上限，默认 800（仅删除 <= 该宽度的非视频图）
  BATCH_SIZE         单次上传文件数，默认 20
  SPACE_URL_KEY      空间相册标签页 URL 匹配串，默认 user.qzone.qq.com
  SKIP_DELETE        设为 1 时只上传不删旧图（先验证再删），默认 0
  DONE_ALBUMS        已完成相册 ID 逗号分隔，用于断点续传，默认空
"""
import json, os, time


def load_options():
    """统一读取可定制相册配置：ALBUM_OPTIONS 指定 JSON > 环境变量 > 默认值。"""
    defaults = {
        'set_meta': True, 'permission': '3', 'baby_type': True,
        'baby_date': '', 'album_class': '101', 'make_list': False,
    }
    opt = dict(defaults)
    cfg = os.environ.get('ALBUM_OPTIONS', 'album_options.json')
    if cfg and os.path.exists(cfg):
        try:
            data = json.load(open(cfg, encoding='utf-8'))
            for k in defaults:
                if k in data:
                    opt[k] = data[k]
        except Exception as e:
            print('WARN album_options:', e)

    def _flag(key, default):
        return os.environ[key].strip().lower() in ('1', 'true', 'yes', 'on') if key in os.environ else default

    def _val(key, default):
        if key not in os.environ:
            return default
        v = os.environ[key].strip()
        return '' if v.lower() in ('none', 'off', '') else v

    opt['set_meta'] = _flag('SET_META', opt['set_meta'])
    opt['baby_type'] = _flag('BABY_TYPE', opt['baby_type'])
    opt['make_list'] = _flag('MAKE_LIST', opt['make_list'])
    opt['permission'] = _val('PERMISSION', opt['permission'])
    opt['album_class'] = _val('ALBUM_CLASS', opt['album_class'])
    opt['baby_date'] = _val('BABY_DATE', opt['baby_date'])
    return opt


OPT = load_options()
HD_INDEX = os.environ.get('HD_INDEX', 'hd_index.json')
ALBUM_MAP = os.environ.get('ALBUM_MAP', 'album_map.json')
QQ_UIN = os.environ.get('QQ_UIN', '')
PHOTO_TYPE = os.environ.get('PHOTO_TYPE', 'photo_type_1')
OLD_MAX_WIDTH = int(os.environ.get('OLD_MAX_WIDTH', '800'))
BATCH_SIZE = int(os.environ.get('BATCH_SIZE', '20'))
SPACE_URL_KEY = os.environ.get('SPACE_URL_KEY', 'user.qzone.qq.com')
SKIP_DELETE = os.environ.get('SKIP_DELETE', '0') == '1'
done_albums = set(x.strip() for x in os.environ.get('DONE_ALBUMS', '').split(',') if x.strip())

idx = json.load(open(HD_INDEX, encoding='utf-8'))
cfg = {x['name']: x for x in json.load(open(ALBUM_MAP, encoding='utf-8'))}


def baby_parts(s):
    p = str(s).replace('/', '-').split('-')
    return (p[0], str(int(p[1])), str(int(p[2]))) if len(p) >= 3 and p[1].isdigit() and p[2].isdigit() else ('', '', '')


def find_space_tab():
    for t in list_tabs():
        if SPACE_URL_KEY in t['url']:
            switch_tab(t['targetId'])
            return t['targetId']
    raise RuntimeError('space album tab not found: ' + SPACE_URL_KEY)


def refresh():
    """整页刷新，避免连续上传后 iframe 堆叠、编辑弹窗失效。"""
    try:
        close_dialogs()
    except Exception:
        pass
    try:
        goto_url([t['url'] for t in list_tabs() if SPACE_URL_KEY in t['url']][0])
    except Exception:
        js('location.reload()')
    time.sleep(3)


def set_album_meta(name, aid):
    """打开 modifyAlbum.html，按配置设置同名 / 亲子 / 宝宝生日 / 分类 / 权限（可逐项关闭）。"""
    if not OPT['set_meta']:
        return {'skipped': True, 'reason': 'SET_META=0'}
    js("""(()=>{
      const f=document.querySelector('iframe[src*="photocanvas"]'); if(!f) return 'no-frame';
      const d=f.contentDocument;
      const it=[...d.querySelectorAll('.js-album-item')].find(x=>x.getAttribute('data-id')==='%s');
      if(!it) return 'no-album';
      const ed=it.querySelector('a[href*="modifyAlbum"], .js-modify-album, [title*=编辑]');
      if(ed) ed.click();
      return 'clicked';
    })()""" % aid)
    time.sleep(2)
    meta = []
    if OPT['baby_type']:
        meta.append("const cb=d.getElementById('js-baby-checkbox'); if(cb && !cb.checked) cb.click();")
        if OPT['baby_date']:
            y, m, dd = baby_parts(OPT['baby_date'])
            if y:
                meta.append("const by=d.getElementById('baby_date_year'),bm=d.getElementById('baby_date_month'),bd=d.getElementById('baby_date_day');"
                            "if(by){by.value='%s';by.dispatchEvent(new Event('change',{bubbles:true}));}"
                            "if(bm){bm.value='%s';bm.dispatchEvent(new Event('change',{bubbles:true}));}"
                            "if(bd){bd.value='%s';bd.dispatchEvent(new Event('change',{bubbles:true}));}" % (y, m, dd))
    if OPT['album_class']:
        meta.append("const cl=d.getElementById('album_class'); if(cl){ cl.value='%s'; cl.dispatchEvent(new Event('change',{bubbles:true})); }" % OPT['album_class'])
    if OPT['permission']:
        meta.append("const lim=d.getElementById('qzlimitsOptions'); if(lim){ lim.value='%s'; lim.dispatchEvent(new Event('change',{bubbles:true})); }" % OPT['permission'])
    code = """(()=>{
      const f=[...document.querySelectorAll('iframe')].reverse().find(x=>x.src.includes('modifyAlbum.html'));
      if(!f) return {err:'no modifyAlbum iframe'};
      const d=f.contentDocument;
      const inp=d.getElementById('album_name');
      if(inp){ inp.value=%s; inp.dispatchEvent(new Event('input',{bubbles:true})); inp.dispatchEvent(new Event('keyup',{bubbles:true})); }
      %s
      const btn=[...d.querySelectorAll('button,a')].find(x=>x.innerText.trim()==='确定');
      if(btn) btn.click();
      const cb=d.getElementById('js-baby-checkbox'), cl=d.getElementById('album_class'), lim=d.getElementById('qzlimitsOptions');
      return {name:inp?inp.value:null, baby:cb?cb.checked:null, cls:cl?cl.value:null, lim:lim?lim.value:null};
    })()""" % (json.dumps(name, ensure_ascii=False), "\n      ".join(meta))
    r = js(code)
    time.sleep(2)
    return r


def open_dialog(aid):
    js("""(()=>{const f=document.querySelector('iframe[src*="photocanvas"]'); f.contentDocument.querySelector('.j-album-new-upload-btn a').click(); return 1;})()""")
    time.sleep(2)
    # 定位最后一个有效上传弹窗 iframe
    js("""(()=>{
      const fs=[...document.querySelectorAll('iframe#photoUploadDialog')];
      const f=fs[fs.length-1];
      const u=f.src.replace(/&a_id=[^&]*/,'')+'&a_id=%s';
      f.src=u; f.contentWindow.location.reload(); return 1;
    })()""" % aid)
    time.sleep(3)
    return js("""(()=>{
      const fs=[...document.querySelectorAll('iframe#photoUploadDialog')];
      const d=fs[fs.length-1].contentDocument;
      const a=d.querySelector('.ablum_info');
      return {aid:a?a.getAttribute('_aid'):null};
    })()""")


def upload_files(aid, files):
    info = open_dialog(aid)
    if info.get('aid') != aid:
        return {'aid': aid, 'err': 'album mismatch: ' + str(info)}
    # 选择高清档（保住全尺寸），photo_type_2 原图档通常需黄钻
    js("""(()=>{
      const fs=[...document.querySelectorAll('iframe#photoUploadDialog')];
      const d=fs[fs.length-1].contentDocument;
      const el=d.querySelector('[value="%s"]')||d.getElementById('%s');
      if(el){ el.click(); el.checked=true; el.dispatchEvent(new Event('change',{bubbles:true})); }
      return 1;
    })()""" % (PHOTO_TYPE, PHOTO_TYPE))
    n = upload_file('input.j-input-add', files)
    time.sleep(1)
    js("""(()=>{
      const fs=[...document.querySelectorAll('iframe#photoUploadDialog')];
      fs[fs.length-1].contentDocument.querySelector('.j-btn-start').click(); return 1;
    })()""")
    done = None
    for _ in range(90):
        time.sleep(2)
        st = js("""(()=>{
          const fs=[...document.querySelectorAll('iframe#photoUploadDialog')];
          if(!fs.length) return 'no-dialog';
          const d=fs[fs.length-1].contentDocument;
          return d?d.body.innerText.slice(0,200):'loading';
        })()""")
        if '成功上传' in str(st):
            done = 'ok'
            break
        if '上传失败' in str(st) or '失败' in str(st):
            done = 'FAIL:' + str(st)
            break
    return {'aid': aid, 'selected': n, 'result': done}


def query_photos(aid, page_num=200):
    return js("""(async()=>{
      const f=document.querySelector('iframe[src*="photocanvas"]'); const w=f.contentWindow;
      return await new Promise((resolve)=>{
        w.seajs.use('photo.v7/common/api/photoApi/photoApi',function(api){
          let all=[], start=0, guard=0;
          const step=()=>api.photoList.getPhotoList({hostUin:%s,uin:%s,albumId:'%s',pageStart:start,pageNum:%d})
            .done(function(d){
              const pl=d.photoList||[]; all=all.concat(pl);
              if(pl.length<%d || ++guard>30) resolve({total:d.totalInAlbum, photos:all});
              else { start+=pl.length; step(); }
            })
            .fail(function(d){resolve({err:d});});
          step();
        });
      });
    })()""" % (QQ_UIN, QQ_UIN, aid, page_num, page_num))


def delete_old(aid, name, old):
    return js("""(async()=>{
      const f=document.querySelector('iframe[src*="photocanvas"]'); const w=f.contentWindow;
      return await new Promise((resolve)=>{
        w.seajs.use('photo.v7/common/api/photoApi/photoApi',function(api){
          api.photoList._batchDel({
            album:{id:'%s',name:%s,bgid:0,tplid:0,priv:%s},
            picArr:%s
          }).done(function(d){resolve({ok:true,d:d});}).fail(function(d){resolve({err:d});});
        });
      });
    })()""" % (aid, json.dumps(name, ensure_ascii=False), OPT['permission'] or '3', json.dumps(old, ensure_ascii=False)))


find_space_tab()
results = []
for entry in idx:
    name, aid, files = entry['album'], entry.get('qzone_id') or cfg.get(entry['album'], {}).get('id', ''), entry.get('files', [])
    if not aid:
        results.append({'album': name, 'err': 'no target album id'})
        continue
    if aid in done_albums:
        continue
    refresh()
    try:
        meta = set_album_meta(name, aid)
        up = []
        for i in range(0, len(files), BATCH_SIZE):
            up.append(upload_files(aid, files[i:i + BATCH_SIZE]))
            refresh()
        q = query_photos(aid)
        photos = q.get('photos', [])
        hd = [x for x in photos if not x.get('is_video') and (x.get('width') or 0) > OLD_MAX_WIDTH]
        old = [x for x in photos if not x.get('is_video') and (x.get('width') or 0) <= OLD_MAX_WIDTH]
        videos = [x for x in photos if x.get('is_video')]
        dele = {'skipped': True}
        if old and not SKIP_DELETE:
            dele = delete_old(aid, name, old)
            time.sleep(2)
            q2 = query_photos(aid)
            photos2 = q2.get('photos', [])
            hd = [x for x in photos2 if not x.get('is_video') and (x.get('width') or 0) > OLD_MAX_WIDTH]
            old = [x for x in photos2 if not x.get('is_video') and (x.get('width') or 0) <= OLD_MAX_WIDTH]
        r = {'album': name, 'aid': aid, 'meta': meta, 'upload': up,
             'hd': len(hd), 'old': len(old), 'videos': len(videos), 'delete': dele}
        results.append(r)
        print('DONE:', json.dumps(r, ensure_ascii=False), flush=True)
    except Exception as e:
        results.append({'album': name, 'err': str(e)})
        print('ERROR:', json.dumps(results[-1], ensure_ascii=False), flush=True)

print('===SUMMARY===')
print(json.dumps(results, ensure_ascii=False))
# -*- coding: utf-8 -*-
"""高清无损重做：以原图尺寸重新上传到目标空间相册，并精确删除旧的 800px 缩略图。

依赖 browser-use REPL 环境（list_tabs / switch_tab / js / upload_file / goto_url / close_dialogs）。
实测结论：群相册「批量转载」会把图片压到 800px 宽；改用「下载源图原图 → H5 上传弹窗
高清档上传」可保住 2400×1600 等全尺寸（photo_type_1 高清档；photo_type_2 原图档需黄钻）。

相册属性（权限/亲子/宝宝生日/分类）全部可定制、可逐项关闭，由 album_options.json
与环境变量共同驱动；SET_META=0 可完全跳过相册属性设置，仅上传高清图。

参数（环境变量）：
  HD_INDEX           download_hd.py 输出的索引 JSON，默认 ./hd_index.json
  ALBUM_MAP          相册配置 JSON（含 name/id），默认 ./album_map.json
  QQ_UIN             目标空间 QQ 号（查询/删除旧图用，必填）
  ALBUM_OPTIONS      相册属性配置 JSON 路径，默认 ./album_options.json（可选）
  SET_META           是否设置相册属性（1/0），默认 1
  PERMISSION         权限选项值，默认 3（仅自己可见）；none/空 表示不改
  BABY_TYPE          是否勾选亲子类型（1/0），默认 1
  BABY_DATE          宝宝出生日期 YYYY-MM-DD，默认空（不填日期）
  ALBUM_CLASS        相册分类，默认 101（人物）；none/空 表示不改
  PHOTO_TYPE         上传画质档，默认 photo_type_1（高清档，保留全尺寸）
  OLD_MAX_WIDTH      旧缩略图判定宽度上限，默认 800（仅删除 <= 该宽度的非视频图）
  BATCH_SIZE         单次上传文件数，默认 20
  SPACE_URL_KEY      空间相册标签页 URL 匹配串，默认 user.qzone.qq.com
  SKIP_DELETE        设为 1 时只上传不删旧图（先验证再删），默认 0
  DONE_ALBUMS        已完成相册 ID 逗号分隔，用于断点续传，默认空
"""
import json, os, time


def load_options():
    """统一读取可定制相册配置：ALBUM_OPTIONS 指定 JSON > 环境变量 > 默认值。"""
    defaults = {
        'set_meta': True, 'permission': '3', 'baby_type': True,
        'baby_date': '', 'album_class': '101', 'make_list': False,
    }
    opt = dict(defaults)
    cfg = os.environ.get('ALBUM_OPTIONS', 'album_options.json')
    if cfg and os.path.exists(cfg):
        try:
            data = json.load(open(cfg, encoding='utf-8'))
            for k in defaults:
                if k in data:
                    opt[k] = data[k]
        except Exception as e:
            print('WARN album_options:', e)

    def _flag(key, default):
        return os.environ[key].strip().lower() in ('1', 'true', 'yes', 'on') if key in os.environ else default

    def _val(key, default):
        if key not in os.environ:
            return default
        v = os.environ[key].strip()
        return '' if v.lower() in ('none', 'off', '') else v

    opt['set_meta'] = _flag('SET_META', opt['set_meta'])
    opt['baby_type'] = _flag('BABY_TYPE', opt['baby_type'])
    opt['make_list'] = _flag('MAKE_LIST', opt['make_list'])
    opt['permission'] = _val('PERMISSION', opt['permission'])
    opt['album_class'] = _val('ALBUM_CLASS', opt['album_class'])
    opt['baby_date'] = _val('BABY_DATE', opt['baby_date'])
    return opt


OPT = load_options()
HD_INDEX = os.environ.get('HD_INDEX', 'hd_index.json')
ALBUM_MAP = os.environ.get('ALBUM_MAP', 'album_map.json')
QQ_UIN = os.environ.get('QQ_UIN', '')
PHOTO_TYPE = os.environ.get('PHOTO_TYPE', 'photo_type_1')
OLD_MAX_WIDTH = int(os.environ.get('OLD_MAX_WIDTH', '800'))
BATCH_SIZE = int(os.environ.get('BATCH_SIZE', '20'))
SPACE_URL_KEY = os.environ.get('SPACE_URL_KEY', 'user.qzone.qq.com')
SKIP_DELETE = os.environ.get('SKIP_DELETE', '0') == '1'
done_albums = set(x.strip() for x in os.environ.get('DONE_ALBUMS', '').split(',') if x.strip())

idx = json.load(open(HD_INDEX, encoding='utf-8'))
cfg = {x['name']: x for x in json.load(open(ALBUM_MAP, encoding='utf-8'))}


def baby_parts(s):
    p = str(s).replace('/', '-').split('-')
    return (p[0], str(int(p[1])), str(int(p[2]))) if len(p) >= 3 and p[1].isdigit() and p[2].isdigit() else ('', '', '')


def find_space_tab():
    for t in list_tabs():
        if SPACE_URL_KEY in t['url']:
            switch_tab(t['targetId'])
            return t['targetId']
    raise RuntimeError('space album tab not found: ' + SPACE_URL_KEY)


def refresh():
    """整页刷新，避免连续上传后 iframe 堆叠、编辑弹窗失效。"""
    try:
        close_dialogs()
    except Exception:
        pass
    try:
        goto_url([t['url'] for t in list_tabs() if SPACE_URL_KEY in t['url']][0])
    except Exception:
        js('location.reload()')
    time.sleep(3)


def set_album_meta(name, aid):
    """打开 modifyAlbum.html，按配置设置同名 / 亲子 / 宝宝生日 / 分类 / 权限（可逐项关闭）。"""
    if not OPT['set_meta']:
        return {'skipped': True, 'reason': 'SET_META=0'}
    js("""(()=>{
      const f=document.querySelector('iframe[src*="photocanvas"]'); if(!f) return 'no-frame';
      const d=f.contentDocument;
      const it=[...d.querySelectorAll('.js-album-item')].find(x=>x.getAttribute('data-id')==='%s');
      if(!it) return 'no-album';
      const ed=it.querySelector('a[href*="modifyAlbum"], .js-modify-album, [title*=编辑]');
      if(ed) ed.click();
      return 'clicked';
    })()""" % aid)
    time.sleep(2)
    meta = []
    if OPT['baby_type']:
        meta.append("const cb=d.getElementById('js-baby-checkbox'); if(cb && !cb.checked) cb.click();")
        if OPT['baby_date']:
            y, m, dd = baby_parts(OPT['baby_date'])
            if y:
                meta.append("const by=d.getElementById('baby_date_year'),bm=d.getElementById('baby_date_month'),bd=d.getElementById('baby_date_day');"
                            "if(by){by.value='%s';by.dispatchEvent(new Event('change',{bubbles:true}));}"
                            "if(bm){bm.value='%s';bm.dispatchEvent(new Event('change',{bubbles:true}));}"
                            "if(bd){bd.value='%s';bd.dispatchEvent(new Event('change',{bubbles:true}));}" % (y, m, dd))
    if OPT['album_class']:
        meta.append("const cl=d.getElementById('album_class'); if(cl){ cl.value='%s'; cl.dispatchEvent(new Event('change',{bubbles:true})); }" % OPT['album_class'])
    if OPT['permission']:
        meta.append("const lim=d.getElementById('qzlimitsOptions'); if(lim){ lim.value='%s'; lim.dispatchEvent(new Event('change',{bubbles:true})); }" % OPT['permission'])
    code = """(()=>{
      const f=[...document.querySelectorAll('iframe')].reverse().find(x=>x.src.includes('modifyAlbum.html'));
      if(!f) return {err:'no modifyAlbum iframe'};
      const d=f.contentDocument;
      const inp=d.getElementById('album_name');
      if(inp){ inp.value=%s; inp.dispatchEvent(new Event('input',{bubbles:true})); inp.dispatchEvent(new Event('keyup',{bubbles:true})); }
      %s
      const btn=[...d.querySelectorAll('button,a')].find(x=>x.innerText.trim()==='确定');
      if(btn) btn.click();
      const cb=d.getElementById('js-baby-checkbox'), cl=d.getElementById('album_class'), lim=d.getElementById('qzlimitsOptions');
      return {name:inp?inp.value:null, baby:cb?cb.checked:null, cls:cl?cl.value:null, lim:lim?lim.value:null};
    })()""" % (json.dumps(name, ensure_ascii=False), "\n      ".join(meta))
    r = js(code)
    time.sleep(2)
    return r


def open_dialog(aid):
    js("""(()=>{const f=document.querySelector('iframe[src*="photocanvas"]'); f.contentDocument.querySelector('.j-album-new-upload-btn a').click(); return 1;})()""")
    time.sleep(2)
    # 定位最后一个有效上传弹窗 iframe
    js("""(()=>{
      const fs=[...document.querySelectorAll('iframe#photoUploadDialog')];
      const f=fs[fs.length-1];
      const u=f.src.replace(/&a_id=[^&]*/,'')+'&a_id=%s';
      f.src=u; f.contentWindow.location.reload(); return 1;
    })()""" % aid)
    time.sleep(3)
    return js("""(()=>{
      const fs=[...document.querySelectorAll('iframe#photoUploadDialog')];
      const d=fs[fs.length-1].contentDocument;
      const a=d.querySelector('.ablum_info');
      return {aid:a?a.getAttribute('_aid'):null};
    })()""")


def upload_files(aid, files):
    info = open_dialog(aid)
    if info.get('aid') != aid:
        return {'aid': aid, 'err': 'album mismatch: ' + str(info)}
    # 选择高清档（保住全尺寸），photo_type_2 原图档通常需黄钻
    js("""(()=>{
      const fs=[...document.querySelectorAll('iframe#photoUploadDialog')];
      const d=fs[fs.length-1].contentDocument;
      const el=d.querySelector('[value="%s"]')||d.getElementById('%s');
      if(el){ el.click(); el.checked=true; el.dispatchEvent(new Event('change',{bubbles:true})); }
      return 1;
    })()""" % (PHOTO_TYPE, PHOTO_TYPE))
    n = upload_file('input.j-input-add', files)
    time.sleep(1)
    js("""(()=>{
      const fs=[...document.querySelectorAll('iframe#photoUploadDialog')];
      fs[fs.length-1].contentDocument.querySelector('.j-btn-start').click(); return 1;
    })()""")
    done = None
    for _ in range(90):
        time.sleep(2)
        st = js("""(()=>{
          const fs=[...document.querySelectorAll('iframe#photoUploadDialog')];
          if(!fs.length) return 'no-dialog';
          const d=fs[fs.length-1].contentDocument;
          return d?d.body.innerText.slice(0,200):'loading';
        })()""")
        if '成功上传' in str(st):
            done = 'ok'
            break
        if '上传失败' in str(st) or '失败' in str(st):
            done = 'FAIL:' + str(st)
            break
    return {'aid': aid, 'selected': n, 'result': done}


def query_photos(aid, page_num=200):
    return js("""(async()=>{
      const f=document.querySelector('iframe[src*="photocanvas"]'); const w=f.contentWindow;
      return await new Promise((resolve)=>{
        w.seajs.use('photo.v7/common/api/photoApi/photoApi',function(api){
          let all=[], start=0, guard=0;
          const step=()=>api.photoList.getPhotoList({hostUin:%s,uin:%s,albumId:'%s',pageStart:start,pageNum:%d})
            .done(function(d){
              const pl=d.photoList||[]; all=all.concat(pl);
              if(pl.length<%d || ++guard>30) resolve({total:d.totalInAlbum, photos:all});
              else { start+=pl.length; step(); }
            })
            .fail(function(d){resolve({err:d});});
          step();
        });
      });
    })()""" % (QQ_UIN, QQ_UIN, aid, page_num, page_num))


def delete_old(aid, name, old):
    return js("""(async()=>{
      const f=document.querySelector('iframe[src*="photocanvas"]'); const w=f.contentWindow;
      return await new Promise((resolve)=>{
        w.seajs.use('photo.v7/common/api/photoApi/photoApi',function(api){
          api.photoList._batchDel({
            album:{id:'%s',name:%s,bgid:0,tplid:0,priv:%s},
            picArr:%s
          }).done(function(d){resolve({ok:true,d:d});}).fail(function(d){resolve({err:d});});
        });
      });
    })()""" % (aid, json.dumps(name, ensure_ascii=False), OPT['permission'] or '3', json.dumps(old, ensure_ascii=False)))


find_space_tab()
results = []
for entry in idx:
    name, aid, files = entry['album'], entry.get('qzone_id') or cfg.get(entry['album'], {}).get('id', ''), entry.get('files', [])
    if not aid:
        results.append({'album': name, 'err': 'no target album id'})
        continue
    if aid in done_albums:
        continue
    refresh()
    try:
        meta = set_album_meta(name, aid)
        up = []
        for i in range(0, len(files), BATCH_SIZE):
            up.append(upload_files(aid, files[i:i + BATCH_SIZE]))
            refresh()
        q = query_photos(aid)
        photos = q.get('photos', [])
        hd = [x for x in photos if not x.get('is_video') and (x.get('width') or 0) > OLD_MAX_WIDTH]
        old = [x for x in photos if not x.get('is_video') and (x.get('width') or 0) <= OLD_MAX_WIDTH]
        videos = [x for x in photos if x.get('is_video')]
        dele = {'skipped': True}
        if old and not SKIP_DELETE:
            dele = delete_old(aid, name, old)
            time.sleep(2)
            q2 = query_photos(aid)
            photos2 = q2.get('photos', [])
            hd = [x for x in photos2 if not x.get('is_video') and (x.get('width') or 0) > OLD_MAX_WIDTH]
            old = [x for x in photos2 if not x.get('is_video') and (x.get('width') or 0) <= OLD_MAX_WIDTH]
        r = {'album': name, 'aid': aid, 'meta': meta, 'upload': up,
             'hd': len(hd), 'old': len(old), 'videos': len(videos), 'delete': dele}
        results.append(r)
        print('DONE:', json.dumps(r, ensure_ascii=False), flush=True)
    except Exception as e:
        results.append({'album': name, 'err': str(e)})
        print('ERROR:', json.dumps(results[-1], ensure_ascii=False), flush=True)

print('===SUMMARY===')
print(json.dumps(results, ensure_ascii=False))
