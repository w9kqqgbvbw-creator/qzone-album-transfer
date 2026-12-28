# -*- coding: utf-8 -*-
"""建同名相册 + 游标分页拉全照片 + 快速批量转载（画质压至 800px，仅作备选）。

相册属性（权限/亲子/宝宝生日/分类）全部可定制、可逐项关闭，由 album_options.json
与环境变量共同驱动。
"""
import json, time, os

ALBUMS = json.loads(os.environ.get('ALBUMS', '[]'))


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


def baby_parts(s):
    p = str(s).replace('/', '-').split('-')
    return (p[0], str(int(p[1])), str(int(p[2]))) if len(p) >= 3 and p[1].isdigit() and p[2].isdigit() else ('', '', '')


def switch_tab_by(url_part):
    for t in list_tabs():
        if url_part in t['url']:
            switch_tab(t['targetId'])
            return True
    return False

def js_str(code):
    return js(code)

def create_album(name):
    switch_tab_by('user.qzone.qq.com')
    time.sleep(0.5)
    nm = json.dumps(name, ensure_ascii=False)
    exists = js("""(()=>{const f=document.querySelector('iframe[src*="photocanvas"]'); return f?f.contentDocument.body.innerText.includes(%s):false;})()""" % nm)
    if exists:
        return {'name': name, 'create': 'exists'}
    js("""(()=>{const d=document.querySelector('iframe[src*="photocanvas"]').contentDocument; d.getElementById('js-oper-createAlbum').click(); return 1;})()""")
    time.sleep(2)
    # 按配置组装属性设置：每项均可单独开关
    meta = []
    if OPT['set_meta']:
        if OPT['baby_type']:
            meta.append("const cb=d.getElementById('js-baby-checkbox'); if(cb&&!cb.checked) cb.click();")
        if OPT['baby_type'] and OPT['baby_date']:
            y, m, dd = baby_parts(OPT['baby_date'])
            if y:
                meta.append("const by=d.getElementById('baby_date_year'),bm=d.getElementById('baby_date_month'),bd=d.getElementById('baby_date_day');"
                            "if(by){by.value='%s';by.dispatchEvent(new Event('change',{bubbles:true}));}"
                            "if(bm){bm.value='%s';bm.dispatchEvent(new Event('change',{bubbles:true}));}"
                            "if(bd){bd.value='%s';bd.dispatchEvent(new Event('change',{bubbles:true}));}" % (y, m, dd))
        if OPT['album_class']:
            meta.append("const cl=d.getElementById('album_class'); if(cl){cl.value='%s';cl.dispatchEvent(new Event('change',{bubbles:true}));}" % OPT['album_class'])
        if OPT['permission']:
            meta.append("const lim=d.getElementById('qzlimitsOptions'); if(lim){lim.value='%s';lim.dispatchEvent(new Event('change',{bubbles:true}));}" % OPT['permission'])
    r = js("""(()=>{
      const f=[...document.querySelectorAll('iframe')].find(x=>x.src.includes('addAlbum.html'));
      if(!f) return {err:'no addAlbum iframe'};
      const d=f.contentDocument;
      const inp=d.getElementById('album_name');
      inp.value=%s;
      inp.dispatchEvent(new Event('input',{bubbles:true}));
      inp.dispatchEvent(new Event('keyup',{bubbles:true}));
      %s
      const btn=[...d.querySelectorAll('button')].find(x=>x.innerText.trim()==='确定');
      btn.click();
      const cb=d.getElementById('js-baby-checkbox'), lim=d.getElementById('qzlimitsOptions'), cl=d.getElementById('album_class');
      return {name:inp.value, baby:cb?cb.checked:null, cls:cl?cl.value:null, lim:lim?lim.value:null, metaApplied:%s};
    })()""" % (nm, "\n      ".join(meta), json.dumps(bool(OPT['set_meta']))))
    time.sleep(2.5)
    # 刷新相册列表 iframe 以确保数据更新
    js("""(()=>{const f=document.querySelector('iframe[src*="photocanvas"]'); if(f) f.contentDocument.location.reload(); return 1;})()""")
    time.sleep(3)
    return {'name': name, 'create': r}

def transfer_album(name):
    switch_tab_by('groupphoto')
    nm = json.dumps(name, ensure_ascii=False)
    # 确保在相册列表页
    js("""(()=>{const a=[...document.querySelectorAll('a')].find(x=>x.innerText.trim()==='相册'); if(a&&!document.querySelector('a.js_gotoAlbum_btn')) a.click(); return 1;})()""")
    time.sleep(1.5)
    entered = js("""(()=>{const a=[...document.querySelectorAll('a.js_gotoAlbum_btn')].find(x=>x.getAttribute('title')===%s); if(!a) return 'no album'; a.click(); return 'entered';})()""" % nm)
    if entered != 'entered':
        return {'name': name, 'err': 'album not found in list'}
    time.sleep(2.5)
    # 管理 -> 批量转载
    js("""(()=>{const t=document.querySelector('.js-photo-op-tip'); if(t)t.click(); return 1;})()""")
    time.sleep(0.8)
    js("""(()=>{const b=document.getElementById('js-toolbar-multiReprint'); if(b)b.click(); return 1;})()""")
    time.sleep(2)
    # 选目标相册
    sel = js("""(()=>{
      const li=[...document.querySelectorAll('#js-insert-album-to .js-diy-select-option')].find(x=>x.getAttribute('data-albumname')===%s);
      if(!li) return {err:'target not found'};
      li.querySelector('a').click();
      const w=jQuery('#js-insert-album-to');
      return {albumid:w.data('albumid'), albumname:w.data('albumname')};
    })()""" % nm)
    if sel.get('err') or not sel.get('albumid'):
        return {'name': name, 'err': 'select target failed: '+str(sel)}
    # 拉全照片(游标分页)
    fetched = js("""(async()=>{
      const g=GroupZone.GPHOTO;
      const fetchPage=(attach)=>new Promise((resolve)=>{
        g.logic.getPhotoList(g.currentAlbumId,null,{start:0,num:40,attach_info:attach||''},function(d){resolve(d);},function(e){resolve(null);});
      });
      let all=[], attach='', pages=0, total=0;
      while(pages<40){
        const d=await fetchPage(attach);
        if(!d || !d.photo || !d.photo.length) break;
        total=d.total||total;
        all=all.concat(d.photo);
        pages++;
        if(!d.hasmore || !d.attach_info) break;
        attach=d.attach_info;
      }
      window.__allPhotos=all;
      return {total, fetched:all.length, uniq:new Set(all.map(x=>x.rawurl||x.hdurl||x.burl)).size};
    })()""")
    # 重建列表并全选
    built = js("""(()=>{
      const list=document.getElementById('js-photo-list');
      const tpl=list.querySelector('.js-photo-item').cloneNode(true);
      const photos=(window.__allPhotos||[]).filter(x=>!x.videoflag);
      list.innerHTML='';
      for(const p of photos){
        const li=tpl.cloneNode(true);
        const url=p.rawurl||p.hdurl||p.burl.replace('/200','/800');
        li.setAttribute('data-url',url);
        li.classList.add('checked');
        const img=li.querySelector('img');
        if(img) img.src=p.url||p.burl;
        list.appendChild(li);
      }
      document.getElementById('js-insert-select-num').textContent=String(photos.length);
      return {checked:document.querySelectorAll('#js-photo-list .js-photo-item.checked').length};
    })()""")
    # 点开始复制
    js("""(()=>{document.getElementById('js-start-copy').click(); return 1;})()""")
    # 等待温馨提示完成弹窗
    msg = None
    for i in range(60):
        time.sleep(1.5)
        msg = js("""(()=>{
          const els=[...document.querySelectorAll('[class*=dialog],[class*=confirm],[class*=msgbox],[class*=pop]')].filter(x=>x.offsetParent!==null && /已成功复制/.test(x.innerText));
          if(!els.length) return null;
          const m=els[0].innerText.match(/已成功复制(\\d+)个影像/);
          return m?Number(m[1]):els[0].innerText.slice(0,120);
        })()""")
        if msg is not None:
            break
    # 点完成
    js("""(()=>{const d=[...document.querySelectorAll('a,button')].find(x=>x.innerText.trim()==='完成'&&x.offsetParent!==null); if(d)d.click(); return 1;})()""")
    time.sleep(0.5)
    return {'name': name, 'total': fetched.get('total'), 'fetched': fetched.get('fetched'), 'uniq': fetched.get('uniq'), 'checked': built.get('checked'), 'copied': msg}

results = []
for name in ALBUMS:
    try:
        c = create_album(name)
        t = transfer_album(name)
        results.append({'album': name, 'create': c.get('create'), 'copied': t.get('copied'), 'total': t.get('total'), 'err': t.get('err')})
        print('DONE:', json.dumps(results[-1], ensure_ascii=False), flush=True)
    except Exception as e:
        results.append({'album': name, 'error': str(e)})
        print('ERROR:', json.dumps(results[-1], ensure_ascii=False), flush=True)

print('===SUMMARY===')
print(json.dumps(results, ensure_ascii=False))
# -*- coding: utf-8 -*-
"""建同名相册 + 游标分页拉全照片 + 快速批量转载（画质压至 800px，仅作备选）。

相册属性（权限/亲子/宝宝生日/分类）全部可定制、可逐项关闭，由 album_options.json
与环境变量共同驱动，默认保持「仅自己可见 + 亲子 + 人物」以兼容旧用法。
"""
import json, time, os

ALBUMS = json.loads(os.environ.get('ALBUMS', '[]'))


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


def baby_parts(s):
    p = str(s).replace('/', '-').split('-')
    return (p[0], str(int(p[1])), str(int(p[2]))) if len(p) >= 3 and p[1].isdigit() and p[2].isdigit() else ('', '', '')


def switch_tab_by(url_part):
    for t in list_tabs():
        if url_part in t['url']:
            switch_tab(t['targetId'])
            return True
    return False

def js_str(code):
    return js(code)

def create_album(name):
    switch_tab_by('user.qzone.qq.com')
    time.sleep(0.5)
    nm = json.dumps(name, ensure_ascii=False)
    exists = js("""(()=>{const f=document.querySelector('iframe[src*="photocanvas"]'); return f?f.contentDocument.body.innerText.includes(%s):false;})()""" % nm)
    if exists:
        return {'name': name, 'create': 'exists'}
    js("""(()=>{const d=document.querySelector('iframe[src*="photocanvas"]').contentDocument; d.getElementById('js-oper-createAlbum').click(); return 1;})()""")
    time.sleep(2)
    # 按配置组装属性设置：每项均可单独开关
    meta = []
    if OPT['set_meta']:
        if OPT['baby_type']:
            meta.append("const cb=d.getElementById('js-baby-checkbox'); if(cb&&!cb.checked) cb.click();")
        if OPT['baby_type'] and OPT['baby_date']:
            y, m, dd = baby_parts(OPT['baby_date'])
            if y:
                meta.append("const by=d.getElementById('baby_date_year'),bm=d.getElementById('baby_date_month'),bd=d.getElementById('baby_date_day');"
                            "if(by){by.value='%s';by.dispatchEvent(new Event('change',{bubbles:true}));}"
                            "if(bm){bm.value='%s';bm.dispatchEvent(new Event('change',{bubbles:true}));}"
                            "if(bd){bd.value='%s';bd.dispatchEvent(new Event('change',{bubbles:true}));}" % (y, m, dd))
        if OPT['album_class']:
            meta.append("const cl=d.getElementById('album_class'); if(cl){cl.value='%s';cl.dispatchEvent(new Event('change',{bubbles:true}));}" % OPT['album_class'])
        if OPT['permission']:
            meta.append("const lim=d.getElementById('qzlimitsOptions'); if(lim){lim.value='%s';lim.dispatchEvent(new Event('change',{bubbles:true}));}" % OPT['permission'])
    r = js("""(()=>{
      const f=[...document.querySelectorAll('iframe')].find(x=>x.src.includes('addAlbum.html'));
      if(!f) return {err:'no addAlbum iframe'};
      const d=f.contentDocument;
      const inp=d.getElementById('album_name');
      inp.value=%s;
      inp.dispatchEvent(new Event('input',{bubbles:true}));
      inp.dispatchEvent(new Event('keyup',{bubbles:true}));
      %s
      const btn=[...d.querySelectorAll('button')].find(x=>x.innerText.trim()==='确定');
      btn.click();
      const cb=d.getElementById('js-baby-checkbox'), lim=d.getElementById('qzlimitsOptions'), cl=d.getElementById('album_class');
      return {name:inp.value, baby:cb?cb.checked:null, cls:cl?cl.value:null, lim:lim?lim.value:null, metaApplied:%s};
    })()""" % (nm, "\n      ".join(meta), json.dumps(bool(OPT['set_meta']))))
    time.sleep(2.5)
    # 刷新相册列表 iframe 以确保数据更新
    js("""(()=>{const f=document.querySelector('iframe[src*="photocanvas"]'); if(f) f.contentDocument.location.reload(); return 1;})()""")
    time.sleep(3)
    return {'name': name, 'create': r}

def transfer_album(name):
    switch_tab_by('groupphoto')
    nm = json.dumps(name, ensure_ascii=False)
    # 确保在相册列表页
    js("""(()=>{const a=[...document.querySelectorAll('a')].find(x=>x.innerText.trim()==='相册'); if(a&&!document.querySelector('a.js_gotoAlbum_btn')) a.click(); return 1;})()""")
    time.sleep(1.5)
    entered = js("""(()=>{const a=[...document.querySelectorAll('a.js_gotoAlbum_btn')].find(x=>x.getAttribute('title')===%s); if(!a) return 'no album'; a.click(); return 'entered';})()""" % nm)
    if entered != 'entered':
        return {'name': name, 'err': 'album not found in list'}
    time.sleep(2.5)
    # 管理 -> 批量转载
    js("""(()=>{const t=document.querySelector('.js-photo-op-tip'); if(t)t.click(); return 1;})()""")
    time.sleep(0.8)
    js("""(()=>{const b=document.getElementById('js-toolbar-multiReprint'); if(b)b.click(); return 1;})()""")
    time.sleep(2)
    # 选目标相册
    sel = js("""(()=>{
      const li=[...document.querySelectorAll('#js-insert-album-to .js-diy-select-option')].find(x=>x.getAttribute('data-albumname')===%s);
      if(!li) return {err:'target not found'};
      li.querySelector('a').click();
      const w=jQuery('#js-insert-album-to');
      return {albumid:w.data('albumid'), albumname:w.data('albumname')};
    })()""" % nm)
    if sel.get('err') or not sel.get('albumid'):
        return {'name': name, 'err': 'select target failed: '+str(sel)}
    # 拉全照片(游标分页)
    fetched = js("""(async()=>{
      const g=GroupZone.GPHOTO;
      const fetchPage=(attach)=>new Promise((resolve)=>{
        g.logic.getPhotoList(g.currentAlbumId,null,{start:0,num:40,attach_info:attach||''},function(d){resolve(d);},function(e){resolve(null);});
      });
      let all=[], attach='', pages=0, total=0;
      while(pages<40){
        const d=await fetchPage(attach);
        if(!d || !d.photo || !d.photo.length) break;
        total=d.total||total;
        all=all.concat(d.photo);
        pages++;
        if(!d.hasmore || !d.attach_info) break;
        attach=d.attach_info;
      }
      window.__allPhotos=all;
      return {total, fetched:all.length, uniq:new Set(all.map(x=>x.rawurl||x.hdurl||x.burl)).size};
    })()""")
    # 重建列表并全选
    built = js("""(()=>{
      const list=document.getElementById('js-photo-list');
      const tpl=list.querySelector('.js-photo-item').cloneNode(true);
      const photos=(window.__allPhotos||[]).filter(x=>!x.videoflag);
      list.innerHTML='';
      for(const p of photos){
        const li=tpl.cloneNode(true);
        const url=p.rawurl||p.hdurl||p.burl.replace('/200','/800');
        li.setAttribute('data-url',url);
        li.classList.add('checked');
        const img=li.querySelector('img');
        if(img) img.src=p.url||p.burl;
        list.appendChild(li);
      }
      document.getElementById('js-insert-select-num').textContent=String(photos.length);
      return {checked:document.querySelectorAll('#js-photo-list .js-photo-item.checked').length};
    })()""")
    # 点开始复制
    js("""(()=>{document.getElementById('js-start-copy').click(); return 1;})()""")
    # 等待温馨提示完成弹窗
    msg = None
    for i in range(60):
        time.sleep(1.5)
        msg = js("""(()=>{
          const els=[...document.querySelectorAll('[class*=dialog],[class*=confirm],[class*=msgbox],[class*=pop]')].filter(x=>x.offsetParent!==null && /已成功复制/.test(x.innerText));
          if(!els.length) return null;
          const m=els[0].innerText.match(/已成功复制(\\d+)个影像/);
          return m?Number(m[1]):els[0].innerText.slice(0,120);
        })()""")
        if msg is not None:
            break
    # 点完成
    js("""(()=>{const d=[...document.querySelectorAll('a,button')].find(x=>x.innerText.trim()==='完成'&&x.offsetParent!==null); if(d)d.click(); return 1;})()""")
    time.sleep(0.5)
    return {'name': name, 'total': fetched.get('total'), 'fetched': fetched.get('fetched'), 'uniq': fetched.get('uniq'), 'checked': built.get('checked'), 'copied': msg}

results = []
for name in ALBUMS:
    try:
        c = create_album(name)
        t = transfer_album(name)
        results.append({'album': name, 'create': c.get('create'), 'copied': t.get('copied'), 'total': t.get('total'), 'err': t.get('err')})
        print('DONE:', json.dumps(results[-1], ensure_ascii=False), flush=True)
    except Exception as e:
        results.append({'album': name, 'error': str(e)})
        print('ERROR:', json.dumps(results[-1], ensure_ascii=False), flush=True)

print('===SUMMARY===')
print(json.dumps(results, ensure_ascii=False))
