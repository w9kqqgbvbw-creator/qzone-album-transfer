# qzone-album-transfer — QQ 相册高清无损批量转载

## 技能

批量将 QQ 空间群相册（`h5.qzone.qq.com/groupphoto`）中的照片与视频转存到个人 QQ 空间相册：按源相册名自动新建同名相册，相册属性（权限 / 类型 / 生日 / 分类）可定制、可逐项开关或整体跳过，并可选自动生成 Excel 转载清单。一份配置驱动全流程，账号、群号、相册 ID 与路径均在运行时传入，仓库不含任何真实数据。

**画质方案**：群相册自带的「批量转载」会把图片压缩到 800px 宽；本项目的**高清无损**方案改为「下载源图原图（`rawurl → hdurl`）→ H5 上传弹窗选高清档上传」，保留原始尺寸，不缩小、不降质。

> **合规与免责声明（务必先读）**
>
> 本项目仅用于**用户本人有权操作、且仅涉及本人或已获明确授权内容的个人备份**。
> 它依赖已登录浏览器的 CDP 会话与平台未公开接口，可能随平台改版失效或触发风控；
> **不得用于批量搬运他人内容、绕过平台限制、侵犯版权或任何商业化用途**。
> 使用者须自行评估并承担全部合规风险，作者不对任何滥用或后果负责。
> 若你不认同平台相关条款，请勿使用本项目。

### 能力

- **高清无损照片（推荐）**：游标分页拉全源图 → 下载原图（`rawurl → hdurl`）→ H5 上传弹窗选高清档上传，保留原始尺寸；可选清理目标相册中的低清缩略图。
- **快速批量转载（备选）**：调用群相册批量转载，速度快但会压到 800px，仅在对画质无要求时使用。
- **相册属性可定制 / 可选**：同名相册、权限、亲子类型、宝宝出生日期、分类全部由 `album_options.json` 或环境变量控制，可逐项开启/关闭（`SET_META=0` 整体跳过属性设置，`PERMISSION=none` / `ALBUM_CLASS=none` 表示不修改该项）。
- **视频**：群相册批量转载会过滤视频，因此采用「下载原文件 → 空间相册 H5 上传弹窗逐个上传」的方式补齐，并核对数量。
- **清单可选 / 自动化**：`MAKE_LIST=1` 时自动生成带样式的 Excel 转载清单，权限/类型/生日/分类文案随配置同步；默认 `MAKE_LIST=0` 不生成。
- **参数化**：所有账号、群号、相册 ID、标签页、路径均通过环境变量与 JSON 配置传入。

## 过程

### 环境要求

- Windows / 支持 CDP 的 Chromium 系浏览器（Edge / Chrome）。
- Python 3 + `browser-use`（CLI 及其 Python 包），以及 `openpyxl`（生成清单时）。
- 已登录目标 QQ 空间的浏览器登录态。

### 1. 启动带调试端口的浏览器

新版浏览器默认 profile 会自动禁用调试端口，需复制登录态到独立 profile 并常驻启动：

```bash
"<浏览器可执行文件>" \
  --user-data-dir="$LOCALAPPDATA/EdgeDebugProfile" \
  --remote-debugging-port=9222 --remote-allow-origins=* --no-first-run \
  "https://user.qzone.qq.com/<目标QQ>/photo"
```

### 2. 配置 browser-use 连接

```bash
export BU_CDP_URL="http://127.0.0.1:9222"
browser-use --reload >/dev/null 2>&1
```

### 3. 准备相册配置

复制 `album_map.example.json` 为 `album_map.json`，填入实际的相册名与空间相册 ID（勿提交该文件，已在 `.gitignore` 中忽略）：

```json
[
  {"name": "相册A", "id": "<空间相册ID>", "count": 0, "videos": 0, "note": ""}
]
```

### 4. 定制相册属性（可定制 / 可选 / 自动化）

复制 `album_options.example.json` 为 `album_options.json`，按需改各项；不建此文件也能直接跑（采用默认值）。所有项也可由环境变量临时覆盖，环境变量优先级高于配置文件：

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

| 项 | 说明 | 默认 |
|---|---|---|
| `set_meta` | 相册属性总开关，`false` 则完全跳过属性设置 | `true` |
| `permission` | 权限选项值（`3` 仅自己可见 / `2` 仅好友可见 / `1` 所有人可见）；`null` 或空串表示不修改 | `3` |
| `baby_type` | 是否勾选亲子类型 | `true` |
| `baby_date` | 宝宝出生日期 `YYYY-MM-DD`，留空不填 | 空 |
| `album_class` | 分类（`101` 人物）；`null` 或空串表示不修改 | `101` |
| `make_list` | `true` 才自动生成 Excel 清单 | `false` |

对应环境变量：`SET_META`、`PERMISSION`、`BABY_TYPE`、`BABY_DATE`、`ALBUM_CLASS`、`MAKE_LIST`、`ALBUM_OPTIONS`（配置文件路径）。例如只想设「仅好友可见」、不设亲子、生成清单：

```bash
export PERMISSION=2 BABY_TYPE=0 MAKE_LIST=1
```

### 5. 高清无损转载（推荐）

先在 groupphoto 页用游标分页导出源照片清单 `hd_urls.json`（结构见 `download_hd.py` 顶部注释），再下载原图并高清上传：

```bash
# ① 下载源图原图（标准 Python）
export HD_URLS=./hd_urls.json ALBUM_MAP=./album_map.json HD_TEMP_DIR=./hd_temp HD_INDEX=./hd_index.json
python scripts/download_hd.py

# ② 高清档上传 + 按配置设置相册属性 + 可选清理低清缩略图（browser-use REPL）
export QQ_UIN='<目标QQ号>' PHOTO_TYPE=photo_type_1
export SKIP_DELETE=1   # 首次先只上传验证，确认无误后再设为 0 清理旧图
browser-use < scripts/rebuild_hd.py

# ③ 可选：需要清单时再生成（MAKE_LIST=1）
MAKE_LIST=1 ALBUM_MAP=./album_map.json python scripts/make_album_list.py
```

### 6. 快速批量转载（备选，画质压至 800px）

```bash
export ALBUMS='["相册A","相册B"]'
browser-use < scripts/qzone_transfer.py
```

视频与核对步骤见 `SKILL.md` 的「工作流」与 `references/workflow.md`。

### 环境变量

| 变量 | 用途 |
|---|---|
| `ALBUMS` | 待转载相册名 JSON 数组（快速转载） |
| `HD_URLS` | 源照片清单 JSON 路径（高清无损） |
| `HD_TEMP_DIR` | 原图临时目录（高清无损） |
| `HD_INDEX` | 原图上传索引 JSON 路径（高清无损） |
| `PHOTO_TYPE` | 上传画质档，默认 `photo_type_1` 高清档 |
| `OLD_MAX_WIDTH` | 旧缩略图判定宽度上限，默认 800 |
| `SKIP_DELETE` | 设为 1 时只上传不删旧图 |
| `ALBUM_OPTIONS` | 相册属性配置 JSON 路径，默认 `./album_options.json`（可选） |
| `SET_META` | 相册属性总开关，默认 `1`；`0` 整体跳过 |
| `PERMISSION` | 权限选项值，默认 `3`（仅自己可见）；`none`/空 不修改 |
| `BABY_TYPE` | 亲子类型开关，默认 `1`；`0` 不勾选 |
| `BABY_DATE` | 宝宝出生日期 `YYYY-MM-DD`，默认空（不填） |
| `ALBUM_CLASS` | 相册分类，默认 `101`（人物）；`none`/空 不修改 |
| `MAKE_LIST` | 是否生成 Excel 清单，默认 `0`（可选） |
| `VIDEOS_INDEX` | 视频索引 `index.json` 路径 |
| `DONE_ALBUMS` | 已完成相册 ID（逗号分隔，断点续传） |
| `QQ_UIN` | 目标空间 QQ 号 |
| `ALBUM_MAP` | 相册配置 JSON 路径 |
| `SOURCE_GROUP_ID` | 来源群号（清单副标题） |
| `OUTPUT_XLSX` | 清单输出路径 |
| `SPACE_URL_KEY` | 空间相册标签页 URL 匹配串，默认 `user.qzone.qq.com` |

## 结果

完成后得到：与源相册同名的目标相册、原始尺寸的高清无损照片、数量一致的视频，以及（可选）Excel 转载清单。核对全部相册无重复、属性与配置一致、视频数与预期吻合。

### 目录结构

```
SKILL.md                  技能说明、工作流、参数约定与风险
README.md                 本文件
LICENSE                   许可协议
.gitignore                忽略真实配置、凭据与临时文件
album_map.example.json    脱敏相册配置示例
album_options.example.json 相册属性与清单可定制配置示例
references/workflow.md    接口、选择器与实现要点（脱敏）
scripts/
  download_hd.py          下载源图原图并生成上传索引（高清无损）
  rebuild_hd.py           高清档上传 + 设置相册属性 + 可选清理低清缩略图（高清无损）
  qzone_transfer.py       建同名相册 + 游标分页拉全照片 + 快速批量转载（800px）
  upload_videos.py        视频按相册分组上传
  verify_videos.py        核对各相册视频数
  make_album_list.py      生成 Excel 转载清单
```

### 风险提示

- 依赖平台未公开接口与登录态，**随时可能失效**，复用时需重新探查接口与选择器。
- 同名相册可能冲突，操作前请确认并入 / 保留 / 删除策略（删除通常进入回收站，可恢复）。
- 本项目不含任何真实账号、群号、相册数据或凭据；请勿将个人配置与凭据提交到仓库。

## 许可

见 [LICENSE](LICENSE)。使用范围受上述合规与免责声明约束。
# qzone-album-transfer — QQ 相册转载高清无损

**高清无损**批量将 QQ 空间群相册（`h5.qzone.qq.com/groupphoto`）中的照片与视频转存到用户自己的 QQ 空间相册：按群相册名自动新建同名相册，**相册属性（权限 / 亲子 / 宝宝出生日期 / 分类）全部可定制、可逐项开关或整体关闭**，并**可选**自动生成 Excel 转载清单。一份配置驱动全流程，默认给出合理值（仅自己可见 + 亲子 + 人物分类），不写死、不强迫。

> **画质实测**：QQ 空间自带的「批量转载」会把照片压缩到 **800px 宽**，有画质损耗。本项目的**高清无损**方案改为「下载源图原图（`rawurl → hdurl`）→ H5 上传弹窗选高清档上传」，实测可保住 **2400×1600 等全尺寸**，并精确清除旧的 800px 缩略图，不缩小、不降质。

> **合规与免责声明（务必先读）**
>
> 本项目仅用于**用户本人有权操作、且仅涉及本人或已获明确授权内容的个人备份**。
> 它依赖已登录浏览器的 CDP 会话与平台未公开接口，可能随平台改版失效或触发风控；
> **不得用于批量搬运他人内容、绕过平台限制、侵犯版权或任何商业化用途**。
> 使用者须自行评估并承担全部合规风险，作者不对任何滥用或后果负责。
> 若你不认同平台相关条款，请勿使用本项目。

## 功能

- **高清无损照片（推荐）**：游标分页拉全源图 → 下载原图（`rawurl → hdurl`）→ H5 上传弹窗选高清档上传，保住全尺寸 → 精确删除旧的 800px 缩略图（保留视频）。
- **快速批量转载（备选）**：调用群相册批量转载，速度快但会压到 800px，仅在对画质无要求时使用。
- **相册属性可定制 / 可选**：同名相册、权限、亲子类型、宝宝出生日期、分类全部由 `album_options.json` 或环境变量控制，可逐项开启/关闭（`SET_META=0` 可整体跳过属性设置，`PERMISSION=none` / `ALBUM_CLASS=none` 表示不修改该项），默认「仅自己可见 + 亲子 + 人物分类」以兼容旧用法。
- **视频**：群相册批量转载会过滤视频，因此采用「下载原文件 → 空间相册 H5 上传弹窗逐个上传」的方式补齐，并核对数量。
- **清单可选 / 自动化**：`MAKE_LIST=1` 时自动生成带样式的 Excel 转载清单，权限/类型/生日/分类文案随配置同步；默认 `MAKE_LIST=0` 不生成。
- **参数化**：所有账号、群号、相册 ID、标签页、路径均通过环境变量与 JSON 配置传入，仓库不含任何真实数据。

## 环境要求

- Windows / 支持 CDP 的 Chromium 系浏览器（Edge / Chrome）。
- Python 3 + `browser-use`（CLI 及其 Python 包），以及 `openpyxl`（生成清单时）。
- 已登录目标 QQ 空间的浏览器登录态。

## 快速开始

### 1. 启动带调试端口的浏览器

新版浏览器默认 profile 会自动禁用调试端口，需复制登录态到独立 profile 并常驻启动：

```bash
"<浏览器可执行文件>" \
  --user-data-dir="$LOCALAPPDATA/EdgeDebugProfile" \
  --remote-debugging-port=9222 --remote-allow-origins=* --no-first-run \
  "https://user.qzone.qq.com/<目标QQ>/photo"
```

### 2. 配置 browser-use 连接

```bash
export BU_CDP_URL="http://127.0.0.1:9222"
browser-use --reload >/dev/null 2>&1
```

### 3. 准备相册配置

复制 `album_map.example.json` 为 `album_map.json`，填入实际的相册名与空间相册 ID（勿提交该文件，已在 `.gitignore` 中忽略）：

```json
[
  {"name": "相册A", "id": "<空间相册ID>", "count": 0, "videos": 0, "note": ""}
]
```

### 4. 定制相册属性（可定制 / 可选 / 自动化）

复制 `album_options.example.json` 为 `album_options.json`，按需改各项；不建此文件也能直接跑（采用默认值）。所有项也可由环境变量临时覆盖，环境变量优先级高于配置文件：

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

| 项 | 说明 | 默认 |
|---|---|---|
| `set_meta` | 相册属性总开关，`false` 则完全跳过属性设置 | `true` |
| `permission` | 权限选项值（`3` 仅自己可见 / `2` 仅好友可见 / `1` 所有人可见）；`null` 或空串表示不修改 | `3` |
| `baby_type` | 是否勾选亲子类型 | `true` |
| `baby_date` | 宝宝出生日期 `YYYY-MM-DD`，留空不填 | 空 |
| `album_class` | 分类（`101` 人物）；`null` 或空串表示不修改 | `101` |
| `make_list` | `true` 才自动生成 Excel 清单 | `false` |

对应环境变量：`SET_META`、`PERMISSION`、`BABY_TYPE`、`BABY_DATE`、`ALBUM_CLASS`、`MAKE_LIST`、`ALBUM_OPTIONS`（配置文件路径）。例如只想设「仅好友可见」、不设亲子、生成清单：

```bash
export PERMISSION=2 BABY_TYPE=0 MAKE_LIST=1
```

### 5. 高清无损转载（推荐）

先在 groupphoto 页用游标分页导出源照片清单 `hd_urls.json`（结构见 `download_hd.py` 顶部注释），再下载原图并高清上传：

```bash
# ① 下载源图原图（标准 Python）
export HD_URLS=./hd_urls.json ALBUM_MAP=./album_map.json HD_TEMP_DIR=./hd_temp HD_INDEX=./hd_index.json
python scripts/download_hd.py

# ② 高清档上传 + 按配置设置相册属性 + 精确删旧 800px 图（browser-use REPL）
export QQ_UIN='<目标QQ号>' PHOTO_TYPE=photo_type_1
export SKIP_DELETE=1   # 首次先只上传验证，确认无误后再设为 0 删除旧图
browser-use < scripts/rebuild_hd.py

# ③ 可选：需要清单时再生成（MAKE_LIST=1）
MAKE_LIST=1 ALBUM_MAP=./album_map.json python scripts/make_album_list.py
```

### 6. 快速批量转载（备选，画质压至 800px）

```bash
export ALBUMS='["相册A","相册B"]'
browser-use < scripts/qzone_transfer.py
```

视频与核对步骤见 `SKILL.md` 的「工作流」与 `references/workflow.md`。

## 环境变量

| 变量 | 用途 |
|---|---|
| `ALBUMS` | 待转载相册名 JSON 数组（快速转载） |
| `HD_URLS` | 源照片清单 JSON 路径（高清无损） |
| `HD_TEMP_DIR` | 原图临时目录（高清无损） |
| `HD_INDEX` | 原图上传索引 JSON 路径（高清无损） |
| `PHOTO_TYPE` | 上传画质档，默认 `photo_type_1` 高清档 |
| `OLD_MAX_WIDTH` | 旧缩略图判定宽度上限，默认 800 |
| `SKIP_DELETE` | 设为 1 时只上传不删旧图 |
| `ALBUM_OPTIONS` | 相册属性配置 JSON 路径，默认 `./album_options.json`（可选） |
| `SET_META` | 相册属性总开关，默认 `1`；`0` 整体跳过 |
| `PERMISSION` | 权限选项值，默认 `3`（仅自己可见）；`none`/空 不修改 |
| `BABY_TYPE` | 亲子类型开关，默认 `1`；`0` 不勾选 |
| `BABY_DATE` | 宝宝出生日期 `YYYY-MM-DD`，默认空（不填） |
| `ALBUM_CLASS` | 相册分类，默认 `101`（人物）；`none`/空 不修改 |
| `MAKE_LIST` | 是否生成 Excel 清单，默认 `0`（可选） |
| `VIDEOS_INDEX` | 视频索引 `index.json` 路径 |
| `DONE_ALBUMS` | 已完成相册 ID（逗号分隔，断点续传） |
| `QQ_UIN` | 目标空间 QQ 号 |
| `ALBUM_MAP` | 相册配置 JSON 路径 |
| `SOURCE_GROUP_ID` | 来源群号（清单副标题） |
| `OUTPUT_XLSX` | 清单输出路径 |
| `SPACE_URL_KEY` | 空间相册标签页 URL 匹配串，默认 `user.qzone.qq.com` |

## 目录结构

```
SKILL.md                  技能说明、工作流、参数约定与风险
README.md                 本文件
LICENSE                   许可协议
.gitignore                忽略真实配置、凭据与临时文件
album_map.example.json    脱敏相册配置示例
album_options.example.json 相册属性与清单可定制配置示例
references/workflow.md    接口、选择器与踩坑记录（脱敏）
scripts/
  download_hd.py          下载源图原图并生成上传索引（高清无损）
  rebuild_hd.py           高清档上传 + 设置相册属性 + 精确删旧 800px 图（高清无损）
  qzone_transfer.py       建同名相册 + 游标分页拉全照片 + 快速批量转载（800px）
  upload_videos.py        视频按相册分组上传
  verify_videos.py        核对各相册视频数
  make_album_list.py      生成 Excel 转载清单
```

## 风险提示

- 依赖平台未公开接口与登录态，**随时可能失效**，复用时需重新探查接口与选择器。
- 同名相册可能冲突，操作前请确认并入 / 保留 / 删除策略（删除通常进入回收站，可恢复）。
- 本项目不含任何真实账号、群号、相册数据或凭据；请勿将个人配置与凭据提交到仓库。

## 许可

见 [LICENSE](LICENSE)。使用范围受上述合规与免责声明约束。
