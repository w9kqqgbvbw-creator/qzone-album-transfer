# QQ 空间群相册批量转载 — 接口与实现要点

> 本文件列出所用接口、选择器与实现要点，所有账号、ID、相册名、张数、本机路径均已脱敏或参数化。复用时须按实际账号重新探查，不可照搬硬编码值。
> 仅限本人有权内容的个人备份，详见 `SKILL.md` 的合规与免责声明。

## 环境搭建

- 浏览器自动化：`browser-use-cli` + Python 包 `browser-use`，通过 `BU_CDP_URL=http://127.0.0.1:9222` 接管 CDP。
- 独立调试 profile：从浏览器默认 `User Data` 复制登录态到独立目录（如 `$LOCALAPPDATA/EdgeDebugProfile`），排除 Cache / Code Cache / GPUCache / Service Worker 等缓存目录。新版浏览器默认 profile 会自动回收调试端口，必须独立 `user-data-dir`。
- 常驻启动命令（后台运行，勿中途终止）：
  ```
  "<浏览器可执行文件>" \
    --user-data-dir="$LOCALAPPDATA/EdgeDebugProfile" \
    --remote-debugging-port=9222 --remote-allow-origins=* --no-first-run \
    "https://user.qzone.qq.com/<目标QQ>/photo"
  ```
- REPL 调用范式：
  ```bash
  export BU_CDP_URL="http://127.0.0.1:9222"
  browser-use --reload >/dev/null 2>&1
  browser-use <<'PY'
  print(list_tabs())          # 返回 [{targetId, url, title}]
  switch_tab('<targetId>')    # 切换标签
  print(js("""..."""))        # 在当前标签页执行 JS
  print(upload_file(selector, path_or_list))  # 给 file input 设置本地文件，支持多选列表
  PY
  ```

## 源群相册（groupphoto）

- 页面：`https://h5.qzone.qq.com/groupphoto/index?inqq=3&groupId=<GROUP_ID>`
- 相册列表：`GroupZone.GPHOTO.albumList.album` → `[{id, title, photocnt}]`
- 进相册：`a.js_gotoAlbum_btn[title="<相册名>"]`
- 批量转载入口：`.js-photo-op-tip` → `#js-toolbar-multiReprint`
- 选目标空间相册：`#js-insert-album-to .js-diy-select-option[data-albumname="<名>"]` 下 `a`；目标相册 ID 在 jQuery data 中：`jQuery('#js-insert-album-to').data('albumid')`（不在 HTML 属性里）。
- 拉全照片（游标分页，**绕开页面分页缺陷**）：
  ```js
  g.logic.getPhotoList(g.currentAlbumId, null,
    {start:0, num:40, attach_info: attach||''},
    function(d){resolve(d);}, function(e){resolve(null);});
  ```
  循环直到 `!d.hasmore || !d.attach_info`。`d.photo` 为照片数组，含 `id, rawurl, hdurl, burl, url, videoflag, videourl, videostatus, uploadtime`。
- 页面自带 `#js-load-all-photo` 有 bug：num=500 但服务端每页只返 40 且 pageStart 按 500 跳，会重复加载同一批 40 张。必须用上面的游标分页。
- 重建列表并全选：克隆 `.js-photo-item` 模板，过滤 `!x.videoflag`，设 `data-url = p.rawurl || p.hdurl || p.burl.replace('/200','/800')`，加 `.checked`，更新 `#js-insert-select-num`。
- 开始复制：`#js-start-copy`，等待「已成功复制 N 个影像」弹窗，点「完成」。

## 目标空间相册（user.qzone.qq.com）

- 页面：`https://user.qzone.qq.com/<目标QQ>/photo`，主体在 `iframe[src*="photocanvas"]`。
- 建相册：photocanvas iframe 点 `#js-oper-createAlbum` → 打开 `addAlbum.html` iframe：
  ```js
  const inp = d.getElementById('album_name');
  inp.value = '<相册名>';
  inp.dispatchEvent(new Event('input',{bubbles:true}));
  inp.dispatchEvent(new Event('keyup',{bubbles:true}));
  d.getElementById('js-baby-checkbox').click();   // 亲子类型
  const lim = d.getElementById('qzlimitsOptions');
  lim.value = '3';                                 // 3 = 仅自己可见
  lim.dispatchEvent(new Event('change',{bubbles:true}));
  // 点「确定」按钮
  ```
  创建后 `photocanvas` iframe `contentDocument.location.reload()` 刷新列表。
- 空间相册 ID 映射：photocanvas 内 `.js-album-item` 的 `data-id`（jQuery `.data()`），名称在 `data-name` 或 `innerText`。
- 查询相册内容：`seajs.use('photo.v7/common/api/photoApi/photoApi', api => api.photoList.getPhotoList({hostUin, uin, albumId, pageStart, pageNum}))`，返回 `totalInAlbum`、`photoList`（含 `is_video`）。

## 高清无损转载（规避 800px 压缩）

- **画质说明**：群相册「批量转载」（`batchTransfer`）会把照片压到 **800px 宽**；要保留原始尺寸，须走「下载源图原图 → H5 上传弹窗高清档上传」。
- **源图优先级**：`rawurl`（原图直链） > `hdurl`（高清） > `burl`（缩略图，兜底）；下载时带 `Referer: https://h5.qzone.qq.com/`，否则可能 403。
- **上传画质档**：H5 上传弹窗（upload.html）中的 `photo_type_1` 为高清档，保留原始尺寸；`photo_type_2` 为原图档但需黄钻权限。选择方式：定位 `[value="photo_type_1"]` 并 `click()` + `checked=true` + `change` 事件。
- **连续上传的稳定性**：多次上传后弹窗 iframe 会堆叠、编辑弹窗 `modifyAlbum.html` 失效。每个相册操作前先 `close_dialogs()` + `goto_url` 整页刷新，并始终定位最后一个有效的 `iframe#photoUploadDialog`；上传弹窗改 `&a_id=<目标相册ID>` 后**必须** `contentWindow.location.reload()`。
- **相册属性设置（modifyAlbum.html / addAlbum.html）**：以下控件由 `album_options.json` + 环境变量驱动，可逐项开关或整体跳过（`SET_META=0`），均非写死：
  ```js
  album_name.value = '<同名>';                                   // 始终设为同名
  js-baby-checkbox.click();                                      // 亲子类型（BABY_TYPE=1 时）
  baby_date_year / baby_date_month / baby_date_day = 出生日期;    // 仅 BABY_DATE 非空时填
  album_class = '101';                                           // 人物分类（ALBUM_CLASS 非空时）
  qzlimitsOptions = '3';                                         // 仅自己可见（PERMISSION 非空时）
  ```
  权限选项值参考：`3` 仅自己可见、`2` 仅好友可见、`1` 所有人可见（以页面实际枚举为准）；`PERMISSION=none` / `ALBUM_CLASS=none` 表示不修改该项。`_batchDel` 的 `album.priv` 跟随 `PERMISSION`（默认 3）。
- **清理低清缩略图（保留视频，可选）**：用 `api.photoList.getPhotoList` 分批查询（`pageNum=200` 循环 `pageStart` 直到取全，避免单次过大），筛出 `!x.is_video && (x.width || 0) <= OLD_MAX_WIDTH`，调用 `api.photoList._batchDel({ album: {id, name, bgid:0, tplid:0, priv:3}, picArr: old })`。建议先 `SKIP_DELETE=1` 验证高清图无误再删除；删除进回收站可恢复。
- **核对**：重查 `getPhotoList`，确认高清图（width > OLD_MAX_WIDTH）数量与源图一致、低清图为 0、视频数未变。

## 视频转载（关键）

- 群相册批量转载模块 `qzonestyle.gtimg.cn/qzone/photo/v7/js/module/groupPhoto/batchTransfer/index.js` 源码写死过滤 `videoflag`（约第 29、31 行），复制接口 `cgi_upptoqzone_v2` 仅取图片 URL。
- 把 mp4 直链传给 `photoApi.photoList.plzzFromOther` 会返回 code 0 但**不会实际入库**，不可用。
- 可行方案：
  1. 下载 mp4：`videourl` 带 `dis_k/dis_t` 签名，用 `urllib` + `Referer: https://h5.qzone.qq.com/` 可下原始文件。
  2. 打开 H5 上传弹窗：photocanvas 点 `.j-album-new-upload-btn a` → 顶层 `iframe#photoUploadDialog`（upload.html，`input.j-input-add` 的 accept 含 `video/mp4`）。
  3. 指定目标相册：改 `photoUploadDialog.src` 的 `&a_id=<目标相册ID>` 后**必须** `f.contentWindow.location.reload()`（只改 hash/src 不重载无效）；校验 `.ablum_info[_aid]` 与目标一致。
  4. `upload_file('input.j-input-add', [file1, file2, ...])` 一次多选同相册多个 mp4，点 `.j-btn-start` 上传；完成后跳 uploadcomplete 页，点 `#back_btn_album` 返回首页。
  5. 用 `verify_videos.py` 逐个核对 `is_video` 数量与预期。

## 删除空间照片（进回收站，可恢复）

- photCanvas 进入管理（`a.j-sort`）→ 触发 `#j-child-list` 的 `hit` 事件选中 `.child-row.j-normal-row` → 主页面 `a.j-panel-del` → 弹窗 `.pop_recycle` 点确定。
- 需先触发 `showImgInView` 加载懒加载占位 li 才能选全。

## 清单 Excel 被占用时的写入

- 预览编辑器打开 xlsx 时 openpyxl 保存会失败，改用本地 Office 编辑接口（如编辑器 SDK 的 `sheet_set_cell_value` + `save_file`）。坐标系为 0-based（Excel 的 F7 = row 6, col 5）。具体工具名与 `file_id` 依当前编辑器环境而定，不在此固定。

## 参数化配置示例

`ALBUM_MAP` 指向的 JSON 结构（内容为占位示例，不含真实数据）：
```json
[
  {"name": "示例相册A", "id": "<空间相册ID>", "count": 0, "videos": 0, "note": ""},
  {"name": "示例相册B", "id": "<空间相册ID>", "count": 0, "videos": 0, "note": ""}
]
```

`ALBUM_OPTIONS`（默认 `./album_options.json`，可选；环境变量优先级更高）驱动相册属性与清单生成：
```json
{
  "set_meta": true,
  "permission": "3",
  "baby_type": true,
  "baby_date": "",
  "album_class": "101",
  "make_list": false,
  "output_xlsx": "QQ空间相册转载清单.xlsx"
}
```
`SET_META=0` 整体跳过属性设置；`PERMISSION` / `ALBUM_CLASS` 置 `none` 表示不修改；`MAKE_LIST=1` 才生成清单（清单文案随配置同步）。
# QQ 空间群相册批量转载 — 接口与踩坑记录（脱敏版）

> 本文件记录实践中摸索出的接口、选择器与踩坑，所有账号、ID、相册名、张数、本机路径均已脱敏或参数化。复用时须按实际账号重新探查，不可照搬硬编码值。
> 仅限本人有权内容的个人备份，详见 `SKILL.md` 的合规与免责声明。

## 环境搭建

- 浏览器自动化：`browser-use-cli` + Python 包 `browser-use`，通过 `BU_CDP_URL=http://127.0.0.1:9222` 接管 CDP。
- 独立调试 profile：从浏览器默认 `User Data` 复制登录态到独立目录（如 `$LOCALAPPDATA/EdgeDebugProfile`），排除 Cache / Code Cache / GPUCache / Service Worker 等缓存目录。新版浏览器默认 profile 会自动回收调试端口，必须独立 `user-data-dir`。
- 常驻启动命令（后台运行，勿中途终止）：
  ```
  "<浏览器可执行文件>" \
    --user-data-dir="$LOCALAPPDATA/EdgeDebugProfile" \
    --remote-debugging-port=9222 --remote-allow-origins=* --no-first-run \
    "https://user.qzone.qq.com/<目标QQ>/photo"
  ```
- REPL 调用范式：
  ```bash
  export BU_CDP_URL="http://127.0.0.1:9222"
  browser-use --reload >/dev/null 2>&1
  browser-use <<'PY'
  print(list_tabs())          # 返回 [{targetId, url, title}]
  switch_tab('<targetId>')    # 切换标签
  print(js("""..."""))        # 在当前标签页执行 JS
  print(upload_file(selector, path_or_list))  # 给 file input 设置本地文件，支持多选列表
  PY
  ```

## 源群相册（groupphoto）

- 页面：`https://h5.qzone.qq.com/groupphoto/index?inqq=3&groupId=<GROUP_ID>`
- 相册列表：`GroupZone.GPHOTO.albumList.album` → `[{id, title, photocnt}]`
- 进相册：`a.js_gotoAlbum_btn[title="<相册名>"]`
- 批量转载入口：`.js-photo-op-tip` → `#js-toolbar-multiReprint`
- 选目标空间相册：`#js-insert-album-to .js-diy-select-option[data-albumname="<名>"]` 下 `a`；目标相册 ID 在 jQuery data 中：`jQuery('#js-insert-album-to').data('albumid')`（不在 HTML 属性里）。
- 拉全照片（游标分页，**绕开页面分页 bug**）：
  ```js
  g.logic.getPhotoList(g.currentAlbumId, null,
    {start:0, num:40, attach_info: attach||''},
    function(d){resolve(d);}, function(e){resolve(null);});
  ```
  循环直到 `!d.hasmore || !d.attach_info`。`d.photo` 为照片数组，含 `id, rawurl, hdurl, burl, url, videoflag, videourl, videostatus, uploadtime`。
- 页面自带 `#js-load-all-photo` 有 bug：num=500 但服务端每页只返 40 且 pageStart 按 500 跳，会重复加载同一批 40 张。必须用上面的游标分页。
- 重建列表并全选：克隆 `.js-photo-item` 模板，过滤 `!x.videoflag`，设 `data-url = p.rawurl || p.hdurl || p.burl.replace('/200','/800')`，加 `.checked`，更新 `#js-insert-select-num`。
- 开始复制：`#js-start-copy`，等待「已成功复制 N 个影像」弹窗，点「完成」。

## 目标空间相册（user.qzone.qq.com）

- 页面：`https://user.qzone.qq.com/<目标QQ>/photo`，主体在 `iframe[src*="photocanvas"]`。
- 建相册：photocanvas iframe 点 `#js-oper-createAlbum` → 打开 `addAlbum.html` iframe：
  ```js
  const inp = d.getElementById('album_name');
  inp.value = '<相册名>';
  inp.dispatchEvent(new Event('input',{bubbles:true}));
  inp.dispatchEvent(new Event('keyup',{bubbles:true}));
  d.getElementById('js-baby-checkbox').click();   // 亲子类型
  const lim = d.getElementById('qzlimitsOptions');
  lim.value = '3';                                 // 3 = 仅自己可见
  lim.dispatchEvent(new Event('change',{bubbles:true}));
  // 点「确定」按钮
  ```
  创建后 `photocanvas` iframe `contentDocument.location.reload()` 刷新列表。
- 空间相册 ID 映射：photocanvas 内 `.js-album-item` 的 `data-id`（jQuery `.data()`），名称在 `data-name` 或 `innerText`。
- 查询相册内容：`seajs.use('photo.v7/common/api/photoApi/photoApi', api => api.photoList.getPhotoList({hostUin, uin, albumId, pageStart, pageNum}))`，返回 `totalInAlbum`、`photoList`（含 `is_video`）。

## 高清无损转载（规避 800px 压缩，关键）

- **实测画质结论**：直接走群相册「批量转载」（`batchTransfer`）会把照片压到 **800px 宽**，`rawurl` 原图也救不回来；要保住 2400×1600 等全尺寸，必须「下载源图原图 → H5 上传弹窗高清档上传」。
- **源图优先级**：`rawurl`（原图直链） > `hdurl`（高清） > `burl`（缩略图，兜底）；下载时带 `Referer: https://h5.qzone.qq.com/`，否则可能 403。
- **上传画质档**：H5 上传弹窗（upload.html）中的 `photo_type_1` 为高清档，实测保住全尺寸；`photo_type_2` 为原图档但需黄钻权限。选择方式：定位 `[value="photo_type_1"]` 并 `click()` + `checked=true` + `change` 事件。
- **连续上传的稳定性**：多次上传后弹窗 iframe 会堆叠、编辑弹窗 `modifyAlbum.html` 失效。每个相册操作前先 `close_dialogs()` + `goto_url` 整页刷新，并始终定位最后一个有效的 `iframe#photoUploadDialog`；上传弹窗改 `&a_id=<目标相册ID>` 后**必须** `contentWindow.location.reload()`。
- **相册属性设置（modifyAlbum.html / addAlbum.html）**：以下控件由 `album_options.json` + 环境变量驱动，可逐项开关或整体跳过（`SET_META=0`），均非写死：
  ```js
  album_name.value = '<同名>';                                   // 始终设为同名
  js-baby-checkbox.click();                                      // 亲子类型（BABY_TYPE=1 时）
  baby_date_year / baby_date_month / baby_date_day = 出生日期;    // 仅 BABY_DATE 非空时填
  album_class = '101';                                           // 人物分类（ALBUM_CLASS 非空时）
  qzlimitsOptions = '3';                                         // 仅自己可见（PERMISSION 非空时）
  ```
  权限选项值参考：`3` 仅自己可见、`2` 仅好友可见、`1` 所有人可见（以页面实际枚举为准）；`PERMISSION=none` / `ALBUM_CLASS=none` 表示不修改该项。`_batchDel` 的 `album.priv` 跟随 `PERMISSION`（默认 3）。
- **精确删除旧缩略图（保留视频）**：用 `api.photoList.getPhotoList` 分批查询（`pageNum=200` 循环 `pageStart` 直到取全，避免单次过大），筛出 `!x.is_video && (x.width || 0) <= 800`，调用 `api.photoList._batchDel({ album: {id, name, bgid:0, tplid:0, priv:3}, picArr: old })`。建议先 `SKIP_DELETE=1` 验证高清图无误再删除；删除进回收站可恢复。
- **核对**：重查 `getPhotoList`，确认高清图（width > 800）数量与源图一致、旧 800px 图为 0、视频数未变。

## 视频转载（关键）

- 群相册批量转载模块 `qzonestyle.gtimg.cn/qzone/photo/v7/js/module/groupPhoto/batchTransfer/index.js` 源码写死过滤 `videoflag`（约第 29、31 行），复制接口 `cgi_upptoqzone_v2` 仅取图片 URL。
- 把 mp4 直链传给 `photoApi.photoList.plzzFromOther` 会返回 code 0 但**不会实际入库**，不可用。
- 可行方案：
  1. 下载 mp4：`videourl` 带 `dis_k/dis_t` 签名，用 `urllib` + `Referer: https://h5.qzone.qq.com/` 可下原始文件。
  2. 打开 H5 上传弹窗：photocanvas 点 `.j-album-new-upload-btn a` → 顶层 `iframe#photoUploadDialog`（upload.html，`input.j-input-add` 的 accept 含 `video/mp4`）。
  3. 指定目标相册：改 `photoUploadDialog.src` 的 `&a_id=<目标相册ID>` 后**必须** `f.contentWindow.location.reload()`（只改 hash/src 不重载无效）；校验 `.ablum_info[_aid]` 与目标一致。
  4. `upload_file('input.j-input-add', [file1, file2, ...])` 一次多选同相册多个 mp4，点 `.j-btn-start` 上传；完成后跳 uploadcomplete 页，点 `#back_btn_album` 返回首页。
  5. 用 `verify_videos.py` 逐个核对 `is_video` 数量与预期。

## 删除空间照片（进回收站，可恢复）

- photCanvas 进入管理（`a.j-sort`）→ 触发 `#j-child-list` 的 `hit` 事件选中 `.child-row.j-normal-row` → 主页面 `a.j-panel-del` → 弹窗 `.pop_recycle` 点确定。
- 需先触发 `showImgInView` 加载懒加载占位 li 才能选全。

## 清单 Excel 被占用时的写入

- 预览编辑器打开 xlsx 时 openpyxl 保存会失败，改用本地 Office 编辑接口（如编辑器 SDK 的 `sheet_set_cell_value` + `save_file`）。坐标系为 0-based（Excel 的 F7 = row 6, col 5）。具体工具名与 `file_id` 依当前编辑器环境而定，不在此固定。

## 参数化配置示例

`ALBUM_MAP` 指向的 JSON 结构（内容为占位示例，不含真实数据）：
```json
[
  {"name": "示例相册A", "id": "<空间相册ID>", "count": 0, "videos": 0, "note": ""},
  {"name": "示例相册B", "id": "<空间相册ID>", "count": 0, "videos": 0, "note": ""}
]
```

`ALBUM_OPTIONS`（默认 `./album_options.json`，可选；环境变量优先级更高）驱动相册属性与清单生成：
```json
{
  "set_meta": true,
  "permission": "3",
  "baby_type": true,
  "baby_date": "",
  "album_class": "101",
  "make_list": false,
  "output_xlsx": "QQ空间相册转载清单.xlsx"
}
```
`SET_META=0` 整体跳过属性设置；`PERMISSION` / `ALBUM_CLASS` 置 `none` 表示不修改；`MAKE_LIST=1` 才生成清单（清单文案随配置同步）。
