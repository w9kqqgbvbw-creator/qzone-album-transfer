---
name: qzone-album-transfer
description: 高清无损批量转载 QQ 空间群相册（h5.qzone.qq.com/groupphoto）中的照片与视频到用户自己的 QQ 空间相册，自动新建同名相册；相册属性（权限/类型/生日/分类）全部可定制、可逐项开关或整体跳过，Excel 转载清单可选自动生成。内置「下载源图原图 + H5 高清档上传」的高清无损方案，规避批量转载压到 800px 的画质损耗，并支持可选清理低清缩略图。当用户要求「把群相册转载到我的相册」「高清无损转存 QQ 空间相册」「给转载相册设置权限和类型」「整理转载清单」时使用。依赖浏览器自动化（browser-use CLI + CDP 接管已登录浏览器），涉及 QQ 空间私有接口。
agent_created: true
---

# QQ 空间群相册高清无损批量转载

## 技能

将 QQ 空间群相册（groupphoto）里的照片和视频**高清无损**转存到用户自己的 QQ 空间，按群相册名新建同名相册；**相册属性（权限 / 类型 / 生日 / 分类）全部可定制、可逐项开关或整体跳过，Excel 清单可选自动生成**，一份配置驱动全流程自动化。

> **画质方案（重要）**：群相册自带的「批量转载」（`batchTransfer`）会把图片**压到 800px 宽**，有画质损耗。要实现高清无损，走「下载源图原图（`rawurl` → `hdurl`）→ H5 上传弹窗选高清档上传」的路线，保留原始尺寸；可选清理目标相册中的低清缩略图。见「步骤 2B」。

视频因 QQ 空间批量转载模块写死过滤视频，无论哪条路线都需单独「下载原文件 → H5 上传弹窗逐个上传」。

> **合规与免责声明**：本技能仅用于用户本人有权操作、且仅涉及本人或已获授权内容的个人备份。它依赖登录态与平台未公开接口，可能随平台改版失效或触发风控；不得用于批量搬运他人内容、绕过平台限制或任何商业化用途。使用者须自行评估并承担合规风险，作者不对滥用后果负责。

## 前置条件（每次执行前必须确认）

1. **已登录的浏览器 + CDP 调试端口**：新版 Edge/Chrome 默认 profile 会自动禁用 `--remote-debugging-port`。解决办法是把登录态复制到独立 profile 并常驻启动：
   ```bash
   # 从浏览器默认 User Data 复制登录态到独立调试 profile（排除 Cache / Code Cache / GPUCache 等缓存目录）
   "<浏览器可执行文件>" \
     --user-data-dir="$LOCALAPPDATA/EdgeDebugProfile" \
     --remote-debugging-port=9222 --remote-allow-origins=* --no-first-run \
     "https://user.qzone.qq.com/<目标QQ>/photo"
   ```
   后台常驻启动，不要中途杀掉该进程，否则调试连接断开。
2. **browser-use CLI 环境**：将 `browser-use` 所在 Python 的 `Scripts` 目录加入 `PATH`，然后：
   ```bash
   export BU_CDP_URL="http://127.0.0.1:9222"
   browser-use --reload >/dev/null 2>&1
   browser-use <<'PY'
   print(list_tabs())
   PY
   ```
3. 从用户处确认：源群地址 / groupId、目标 QQ 号、相册属性配置（权限 / 类型 / 生日 / 分类，或「全部跳过」）、是否需要清单表格、以及同名相册冲突处理方式（并入 / 保留 / 删除原有）。**所有账号与 ID 均由运行时传入，不要写死在脚本里；相册属性与清单遵循 `album_options.json` + 环境变量，见「参数化配置约定」。**

## 过程（工作流）

### 步骤 1：探查源群相册
打开群相册页（`https://h5.qzone.qq.com/groupphoto/index?inqq=3&groupId=<GROUP_ID>`），在浏览器上下文中读取 `GroupZone.GPHOTO.albumList.album`，得到全部相册的 `{id, title, photocnt}`。

### 步骤 2A：逐相册建同名相册 + 快速批量转载（画质有损，仅作备选）
用 `scripts/qzone_transfer.py`，通过环境变量 `ALBUMS='["相册1","相册2"]'` 分批传入相册名，`browser-use < scripts/qzone_transfer.py`。
- 建相册：在 `user.qzone.qq.com/<目标QQ>/photo` 的 photocanvas iframe → `addAlbum.html` iframe 中设置 `album_name`，其余属性按 `album_options.json`（或环境变量）逐项设置：`js-baby-checkbox`（亲子类型）、`baby_date_year/month/day`（生日）、`album_class`（分类）、`qzlimitsOptions`（权限）；`SET_META=0` 时只设名称、跳过全部属性。具体字段与选择器见 `references/workflow.md`。
- 转载照片：必须直接调用 `GroupZone.GPHOTO.logic.getPhotoList` 用 `attach_info` 游标分页拉全照片（页面自带的「加载全部」有分页缺陷，会重复加载同一批 40 张），重建 `.js-photo-item`（`data-url=rawurl`）后全选复制。
- 脚本按 URL 关键字自动匹配标签页，目标相册按名称选择，无需硬编码 ID。
- **注意**：此路线会将照片压缩到 800px，追求高清无损请走步骤 2B。

### 步骤 2B：高清无损转载（推荐，保留原图尺寸）
1. **导出源照片清单**：在 groupphoto 页用 `GroupZone.GPHOTO.logic.getPhotoList` 游标分页拉全每个相册的 `rawurl / hdurl / burl / videoflag`，导出为 `HD_URLS`（结构 `[{"album":"相册名","photos":[...]}]`）。
2. **下载原图**：运行 `scripts/download_hd.py`（标准 Python），按 `rawurl → hdurl → burl` 优先级带 `Referer` 下载原图到 `HD_TEMP_DIR`，并输出上传索引 `HD_INDEX`（含 `album / qzone_id / files`）。
3. **高清上传 + 可选清理低清图**：在 browser-use REPL 运行 `scripts/rebuild_hd.py`：
   - 每相册先整页刷新（`goto_url` + `close_dialogs`），规避连续上传后 iframe 堆叠、编辑弹窗失效；
   - 打开 `modifyAlbum.html` 按配置设置同名与各项属性（可逐项关闭，`SET_META=0` 整体跳过）；
   - 打开 H5 上传弹窗，改 `&a_id=<目标相册ID>` 并 `contentWindow.location.reload()`，选高清档 `PHOTO_TYPE=photo_type_1`（`photo_type_2` 原图档需黄钻），`upload_file('input.j-input-add', batch)` 分批上传；
   - 用 `photoApi.photoList.getPhotoList` 分批（`pageNum=200`）拉全目标相册，筛出 `!is_video && width <= OLD_MAX_WIDTH`（默认 800）的低清图，调用 `_batchDel` 精确删除（保留视频与高清图）。
   - 建议先 `SKIP_DELETE=1` 验证高清图无误，再正式删除；`DONE_ALBUMS` 支持断点续传。

### 步骤 3：补转载视频
1. 遍历全部相册，用 `getPhotoList` 筛出 `videoflag` 项，记录 `id / videourl / burl / videostatus`，导出 `videos.json`。
2. 下载 mp4 原文件（`videourl` 带 `dis_k/dis_t` 签名，需带 `Referer: https://h5.qzone.qq.com/`），存本地并建 `index.json`（含相册名 → 目标空间相册 ID 映射）。
3. 用 `scripts/upload_videos.py` 按相册分组上传：点 photocanvas 的 `.j-album-new-upload-btn a` 打开 `photoUploadDialog`，改 `src` 的 `&a_id=<目标相册ID>` 后**必须 `contentWindow.location.reload()`**，再用 `upload_file('input.j-input-add', files)` 多选，点 `.j-btn-start`，完成后点 `#back_btn_album` 返回。
   - 通过 `VIDEOS_INDEX`（index.json 路径）、`DONE_ALBUMS`（已完成相册 ID 逗号分隔）传入参数。
4. 用 `scripts/verify_videos.py` 通过 `photoApi.photoList.getPhotoList` 核对每个相册视频数与预期一致。
   - 通过 `QQ_UIN`（目标 QQ 号）、`ALBUM_MAP`（相册配置 JSON 路径）传入参数。

### 步骤 4：生成清单（可选，自动化）
清单生成为可选步骤：`MAKE_LIST=1` 时运行 `scripts/make_album_list.py`（用 `openpyxl`）自动生成带样式的 Excel 清单，权限/类型/生日/分类显示随配置同步；默认 `MAKE_LIST=0` 直接跳过。通过 `ALBUM_MAP`、`SOURCE_GROUP_ID`、`QQ_UIN`、`OUTPUT_XLSX` 传入参数。若文件被预览编辑器占用导致 openpyxl 保存失败，改用本地 Office 编辑接口（`sheet_set_cell_value` + `save_file`）写入。

### 步骤 5：核对与记录
核对全部相册无重复、属性与配置一致、视频数吻合。

## 关键风险与注意

- **批量转载会压缩画质**：`batchTransfer` 会把照片压到 800px；高清无损必须走步骤 2B 的「下载原图 + H5 高清档上传」。`photo_type_1` 为高清档；`photo_type_2` 原图档需黄钻权限。
- **视频无法走批量转载**：`batchTransfer/index.js` 源码写死过滤 `videoflag`，`cgi_upptoqzone_v2` 仅支持图片；传 mp4 直链给 `plzzFromOther` 会返回成功但不入库。只能下载后走 H5 上传。
- **同名相册冲突**：若目标空间已有同名相册，照片会并入旧相册；先与用户确认是并入、改名还是删除原有照片（删除进回收站可恢复）。
- **接口易变 / 账号相关**：所有私有接口、选择器、tab id 均与具体账号和当时页面版本绑定，复用时需重新探查，不可盲目运行。
- **合规与稳定性**：本技能依赖登录态与 QQ 空间私有接口，可能随平台改版失效或触发风控；仅限本人有权内容的个人备份，不建议批量搬运他人内容或商业化用途。

## 参数化配置约定

脚本统一使用环境变量与 JSON 配置文件，不含任何真实账号、ID 或本机路径。**相册属性由 `album_options.json`（见 `album_options.example.json`）或环境变量驱动，环境变量优先级更高；所有项均可定制、可逐项关闭。**

| 变量 | 含义 |
|---|---|
| `ALBUMS` | 待转载相册名 JSON 数组（步骤 2A） |
| `HD_URLS` | 源照片清单 JSON 路径（步骤 2B，含 `rawurl/hdurl/burl`） |
| `HD_TEMP_DIR` | 下载原图临时目录（步骤 2B） |
| `HD_INDEX` | 原图上传索引 JSON 路径（步骤 2B） |
| `PHOTO_TYPE` | 上传画质档，默认 `photo_type_1` 高清档（步骤 2B） |
| `OLD_MAX_WIDTH` | 旧缩略图判定宽度上限，默认 800（步骤 2B） |
| `SKIP_DELETE` | 设为 1 时只上传不删旧图（步骤 2B） |
| `ALBUM_OPTIONS` | 相册属性配置 JSON 路径，默认 `./album_options.json`（可选） |
| `SET_META` | 相册属性总开关，默认 `1`；`0` 整体跳过属性设置 |
| `PERMISSION` | 权限选项值，默认 `3`（仅自己可见）；`none`/空 不修改 |
| `BABY_TYPE` | 亲子类型开关，默认 `1`；`0` 不勾选 |
| `BABY_DATE` | 宝宝出生日期 `YYYY-MM-DD`，默认空（不填） |
| `ALBUM_CLASS` | 相册分类，默认 `101`（人物）；`none`/空 不修改 |
| `MAKE_LIST` | 是否生成 Excel 清单，默认 `0`（可选） |
| `VIDEOS_INDEX` | 视频索引 `index.json` 路径（步骤 3） |
| `DONE_ALBUMS` | 已完成的相册 ID，逗号分隔，用于断点续传（步骤 2B/3） |
| `QQ_UIN` | 目标空间 QQ 号（步骤 2B/3/4） |
| `ALBUM_MAP` | 相册配置 JSON：`[{"name": "...", "id": "...", "count": 0, "videos": 0, "note": ""}]` |
| `SOURCE_GROUP_ID` | 来源群号，用于清单副标题（步骤 4） |
| `OUTPUT_XLSX` | 清单输出路径（步骤 4） |

`album_options.json` 与环境变量等效，便于一次配置、重复使用：

```json
{"set_meta": true, "permission": "3", "baby_type": true, "baby_date": "", "album_class": "101", "make_list": false, "output_xlsx": "QQ空间相册转载清单.xlsx"}
```

例：`SET_META=0` 只建同名相册上传不设任何属性；`PERMISSION=2 BABY_TYPE=0 MAKE_LIST=1` 设「仅好友可见」、不设亲子、自动生成清单。

## 结果

产出与源相册同名的目标相册、原始尺寸的高清无损照片、数量一致的视频，以及（可选）Excel 转载清单；核对无重复相册、属性与配置一致、视频数吻合。

## 资源

- `scripts/download_hd.py` — 按 `rawurl→hdurl→burl` 下载源图原图并生成上传索引（步骤 2B）
- `scripts/rebuild_hd.py` — 高清档上传 + 设置相册属性 + 可选清理低清缩略图（步骤 2B）
- `scripts/qzone_transfer.py` — 建同名相册 + 游标分页拉全照片 + 快速批量转载（画质压至 800px）
- `scripts/upload_videos.py` — 下载后的视频按相册分组上传到 H5 上传弹窗
- `scripts/verify_videos.py` — 用 photoApi 核对各相册视频数
- `scripts/make_album_list.py` — openpyxl 生成 Excel 转载清单
- `album_map.example.json` — 相册配置 JSON 模板（脱敏示例）
- `album_options.example.json` — 相册属性与清单可定制配置模板（脱敏示例）
- `references/workflow.md` — 详细接口、选择器与实现要点（已脱敏）
---
name: qzone-album-transfer
description: 高清无损批量转载 QQ 空间群相册（h5.qzone.qq.com/groupphoto）中的照片与视频到用户自己的 QQ 空间相册，自动新建同名相册；相册属性（权限/亲子/宝宝出生日期/分类）全部可定制、可逐项开关或整体跳过，Excel 转载清单可选自动生成。一份配置驱动全流程，默认「仅自己可见 + 亲子 + 人物分类」。内置「下载源图原图 + H5 高清档上传」的高清无损方案，规避批量转载压到 800px 的画质损耗，并支持精确清除旧缩略图。当用户要求「把群相册转载到我的相册」「高清无损转存 QQ 空间相册」「重做高清原图」「给转载相册设置权限和类型」「整理转载清单」时使用。依赖浏览器自动化（browser-use CLI + CDP 接管已登录浏览器），涉及 QQ 空间私有接口。
agent_created: true
---

# QQ 空间群相册高清无损批量转载

## 概述

将 QQ 空间群相册（groupphoto）里的照片和视频**高清无损**转存到用户自己的 QQ 空间，按群相册名新建同名相册；**相册属性（权限 / 亲子 / 宝宝出生日期 / 分类）全部可定制、可逐项开关或整体跳过，Excel 清单可选自动生成**，一份配置驱动全流程自动化。默认给出合理值（「仅自己可见 + 亲子 + 人物分类」），不写死、不强迫。

> **画质实测结论（重要）**：群相册自带的「批量转载」（`batchTransfer`）会把图片**压到 800px 宽**，有明显画质损耗。要实现高清无损，**不要直接批量转载**，而是走「下载源图原图（`rawurl` → `hdurl`）→ H5 上传弹窗选高清档上传」的路线，实测可保住 2400×1600 等全尺寸；再精确清除旧的 800px 缩略图。见「步骤 2B」。

视频因 QQ 空间批量转载模块写死过滤视频，无论哪条路线都需单独「下载原文件 → H5 上传弹窗逐个上传」。

> **合规与免责声明**：本技能仅用于用户本人有权操作、且仅涉及本人或已获授权内容的个人备份。它依赖登录态与平台未公开接口，可能随平台改版失效或触发风控；不得用于批量搬运他人内容、绕过平台限制或任何商业化用途。使用者须自行评估并承担合规风险，作者不对滥用后果负责。

## 前置条件（每次执行前必须确认）

1. **已登录的浏览器 + CDP 调试端口**：新版 Edge/Chrome 默认 profile 会自动禁用 `--remote-debugging-port`。解决办法是把登录态复制到独立 profile 并常驻启动：
   ```bash
   # 从浏览器默认 User Data 复制登录态到独立调试 profile（排除 Cache / Code Cache / GPUCache 等缓存目录）
   "<浏览器可执行文件>" \
     --user-data-dir="$LOCALAPPDATA/EdgeDebugProfile" \
     --remote-debugging-port=9222 --remote-allow-origins=* --no-first-run \
     "https://user.qzone.qq.com/<目标QQ>/photo"
   ```
   后台常驻启动，不要中途杀掉该进程，否则调试连接断开。
2. **browser-use CLI 环境**：将 `browser-use` 所在 Python 的 `Scripts` 目录加入 `PATH`，然后：
   ```bash
   export BU_CDP_URL="http://127.0.0.1:9222"
   browser-use --reload >/dev/null 2>&1
   browser-use <<'PY'
   print(list_tabs())
   PY
   ```
3. 从用户处确认：源群地址 / groupId、目标 QQ 号、相册属性配置（权限 / 亲子 / 宝宝出生日期 / 分类，或「全部跳过」）、是否需要清单表格、以及同名相册冲突处理方式（并入 / 保留 / 删除原有）。**所有账号与 ID 均由运行时传入，不要写死在脚本里；相册属性与清单遵循 `album_options.json` + 环境变量，见「参数化配置约定」。**

## 工作流

### 步骤 1：探查源群相册
打开群相册页（`https://h5.qzone.qq.com/groupphoto/index?inqq=3&groupId=<GROUP_ID>`），在浏览器上下文中读取 `GroupZone.GPHOTO.albumList.album`，得到全部相册的 `{id, title, photocnt}`。

### 步骤 2A：逐相册建同名相册 + 快速批量转载（画质有损，仅作备选）
用 `scripts/qzone_transfer.py`，通过环境变量 `ALBUMS='["相册1","相册2"]'` 分批传入相册名，`browser-use < scripts/qzone_transfer.py`。
- 建相册：在 `user.qzone.qq.com/<目标QQ>/photo` 的 photocanvas iframe → `addAlbum.html` iframe 中设置 `album_name`，其余属性按 `album_options.json`（或环境变量）逐项设置：`js-baby-checkbox`（亲子）、`baby_date_year/month/day`（宝宝出生日期）、`album_class`（分类）、`qzlimitsOptions`（权限）；`SET_META=0` 时只设名称、跳过全部属性。具体字段与选择器见 `references/workflow.md`。
- 转载照片：必须直接调用 `GroupZone.GPHOTO.logic.getPhotoList` 用 `attach_info` 游标分页拉全照片（页面自带的「加载全部」有分页 bug，会重复加载同一批 40 张），重建 `.js-photo-item`（`data-url=rawurl`）后全选复制。
- 脚本按 URL 关键字自动匹配标签页，目标相册按名称选择，无需硬编码 ID。
- **注意**：此路线会将照片压缩到 800px，追求高清无损请走步骤 2B。

### 步骤 2B：高清无损转载（推荐，保留原图尺寸）
1. **导出源照片清单**：在 groupphoto 页用 `GroupZone.GPHOTO.logic.getPhotoList` 游标分页拉全每个相册的 `rawurl / hdurl / burl / videoflag`，导出为 `HD_URLS`（结构 `[{"album":"相册名","photos":[...]}]`）。
2. **下载原图**：运行 `scripts/download_hd.py`（标准 Python），按 `rawurl → hdurl → burl` 优先级带 `Referer` 下载原图到 `HD_TEMP_DIR`，并输出上传索引 `HD_INDEX`（含 `album / qzone_id / files`）。
3. **高清上传 + 精确删旧图**：在 browser-use REPL 运行 `scripts/rebuild_hd.py`：
   - 每相册先整页刷新（`goto_url` + `close_dialogs`），规避连续上传后 iframe 堆叠、编辑弹窗失效；
   - 打开 `modifyAlbum.html` 按配置设置同名 / 亲子 / 宝宝生日 / 分类 / 权限（可逐项关闭，`SET_META=0` 整体跳过）；
   - 打开 H5 上传弹窗，改 `&a_id=<目标相册ID>` 并 `contentWindow.location.reload()`，选高清档 `PHOTO_TYPE=photo_type_1`（保住全尺寸；`photo_type_2` 原图档需黄钻），`upload_file('input.j-input-add', batch)` 分批上传；
   - 用 `photoApi.photoList.getPhotoList` 分批（`pageNum=200`）拉全目标相册，筛出 `!is_video && width <= OLD_MAX_WIDTH`（默认 800）的旧缩略图，调用 `_batchDel` 精确删除（保留视频与高清图）。
   - 建议先 `SKIP_DELETE=1` 验证高清图无误，再正式删除旧图；`DONE_ALBUMS` 支持断点续传。

### 步骤 3：补转载视频
1. 遍历全部相册，用 `getPhotoList` 筛出 `videoflag` 项，记录 `id / videourl / burl / videostatus`，导出 `videos.json`。
2. 下载 mp4 原文件（`videourl` 带 `dis_k/dis_t` 签名，需带 `Referer: https://h5.qzone.qq.com/`），存本地并建 `index.json`（含相册名 → 目标空间相册 ID 映射）。
3. 用 `scripts/upload_videos.py` 按相册分组上传：点 photocanvas 的 `.j-album-new-upload-btn a` 打开 `photoUploadDialog`，改 `src` 的 `&a_id=<目标相册ID>` 后**必须 `contentWindow.location.reload()`**，再用 `upload_file('input.j-input-add', files)` 多选，点 `.j-btn-start`，完成后点 `#back_btn_album` 返回。
   - 通过 `VIDEOS_INDEX`（index.json 路径）、`DONE_ALBUMS`（已完成相册 ID 逗号分隔）传入参数。
4. 用 `scripts/verify_videos.py` 通过 `photoApi.photoList.getPhotoList` 核对每个相册视频数与预期一致。
   - 通过 `QQ_UIN`（目标 QQ 号）、`ALBUM_MAP`（相册配置 JSON 路径）传入参数。

### 步骤 4：生成清单（可选，自动化）
清单生成为可选步骤：`MAKE_LIST=1` 时运行 `scripts/make_album_list.py`（用 `openpyxl`）自动生成带样式的 Excel 清单，权限/类型/宝宝生日/分类显示随配置同步；默认 `MAKE_LIST=0` 直接跳过。通过 `ALBUM_MAP`、`SOURCE_GROUP_ID`、`QQ_UIN`、`OUTPUT_XLSX` 传入参数。若文件被预览编辑器占用导致 openpyxl 保存失败，改用本地 Office 编辑接口（`sheet_set_cell_value` + `save_file`）写入。

### 步骤 5：核对与记录
核对全部相册无重复、权限/类型正确、视频数吻合。

## 关键风险与注意

- **批量转载会压缩画质**：`batchTransfer` 会把照片压到 800px；高清无损必须走步骤 2B 的「下载原图 + H5 高清档上传」。实测 `photo_type_1` 可保住 2400×1600 等全尺寸；`photo_type_2` 原图档需黄钻权限。
- **视频无法走批量转载**：`batchTransfer/index.js` 源码写死过滤 `videoflag`，`cgi_upptoqzone_v2` 仅支持图片；传 mp4 直链给 `plzzFromOther` 会返回成功但不入库。只能下载后走 H5 上传。
- **同名相册冲突**：若目标空间已有同名相册，照片会并入旧相册；先与用户确认是并入、改名还是删除原有照片（删除进回收站可恢复）。
- **接口易变 / 账号相关**：所有私有接口、选择器、tab id 均与具体账号和当时页面版本绑定，复用时需重新探查，不可盲目运行。
- **合规与稳定性**：本技能依赖登录态与 QQ 空间私有接口，属于绕过官方限制的自动化，可能随平台改版失效或触发风控；仅限本人有权内容的个人备份，不建议批量搬运他人内容或商业化分发/开源。

## 参数化配置约定

脚本统一使用环境变量与 JSON 配置文件，不含任何真实账号、ID 或本机路径。**相册属性由 `album_options.json`（见 `album_options.example.json`）或环境变量驱动，环境变量优先级更高；所有项均可定制、可逐项关闭，默认「仅自己可见 + 亲子 + 人物分类」。**

| 变量 | 含义 |
|---|---|
| `ALBUMS` | 待转载相册名 JSON 数组（步骤 2A） |
| `HD_URLS` | 源照片清单 JSON 路径（步骤 2B，含 `rawurl/hdurl/burl`） |
| `HD_TEMP_DIR` | 下载原图临时目录（步骤 2B） |
| `HD_INDEX` | 原图上传索引 JSON 路径（步骤 2B） |
| `PHOTO_TYPE` | 上传画质档，默认 `photo_type_1` 高清档（步骤 2B） |
| `OLD_MAX_WIDTH` | 旧缩略图判定宽度上限，默认 800（步骤 2B） |
| `SKIP_DELETE` | 设为 1 时只上传不删旧图（步骤 2B） |
| `ALBUM_OPTIONS` | 相册属性配置 JSON 路径，默认 `./album_options.json`（可选） |
| `SET_META` | 相册属性总开关，默认 `1`；`0` 整体跳过属性设置 |
| `PERMISSION` | 权限选项值，默认 `3`（仅自己可见）；`none`/空 不修改 |
| `BABY_TYPE` | 亲子类型开关，默认 `1`；`0` 不勾选 |
| `BABY_DATE` | 宝宝出生日期 `YYYY-MM-DD`，默认空（不填） |
| `ALBUM_CLASS` | 相册分类，默认 `101`（人物）；`none`/空 不修改 |
| `MAKE_LIST` | 是否生成 Excel 清单，默认 `0`（可选） |
| `VIDEOS_INDEX` | 视频索引 `index.json` 路径（步骤 3） |
| `DONE_ALBUMS` | 已完成的相册 ID，逗号分隔，用于断点续传（步骤 2B/3） |
| `QQ_UIN` | 目标空间 QQ 号（步骤 2B/3/4） |
| `ALBUM_MAP` | 相册配置 JSON：`[{"name": "...", "id": "...", "count": 0, "videos": 0, "note": ""}]` |
| `SOURCE_GROUP_ID` | 来源群号，用于清单副标题（步骤 4） |
| `OUTPUT_XLSX` | 清单输出路径（步骤 4） |

`album_options.json` 与环境变量等效，便于一次配置、重复使用：

```json
{"set_meta": true, "permission": "3", "baby_type": true, "baby_date": "", "album_class": "101", "make_list": false, "output_xlsx": "QQ空间相册转载清单.xlsx"}
```

例：`SET_META=0` 只建同名相册上传不设任何属性；`PERMISSION=2 BABY_TYPE=0 MAKE_LIST=1` 设「仅好友可见」、不设亲子、自动生成清单。

## 资源

- `scripts/download_hd.py` — 按 `rawurl→hdurl→burl` 下载源图原图并生成上传索引（高清无损步骤 2B）
- `scripts/rebuild_hd.py` — 高清档上传 + 设置相册属性 + 精确删除旧 800px 图（高清无损步骤 2B）
- `scripts/qzone_transfer.py` — 建同名相册 + 游标分页拉全照片 + 快速批量转载（画质压至 800px）
- `scripts/upload_videos.py` — 下载后的视频按相册分组上传到 H5 上传弹窗
- `scripts/verify_videos.py` — 用 photoApi 核对各相册视频数
- `scripts/make_album_list.py` — openpyxl 生成 Excel 转载清单
- `album_map.example.json` — 相册配置 JSON 模板（脱敏示例）
- `album_options.example.json` — 相册属性与清单可定制配置模板（脱敏示例）
- `references/workflow.md` — 详细接口、选择器与踩坑记录（已脱敏）
