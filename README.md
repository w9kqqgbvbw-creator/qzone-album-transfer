# qzone-album-transfer — QQ 相册转载高清无损

**高清无损**批量将 QQ 空间群相册（`h5.qzone.qq.com/groupphoto`）中的照片与视频转存到用户自己的 QQ 空间相册：按群相册名自动新建同名相册、统一设置权限与类型（「仅自己可见」+「亲子」+ 宝宝出生日期 + 分类人物），并可选生成 Excel 转载清单。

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
- **相册属性**：同名相册、亲子类型、宝宝出生日期、分类人物、仅自己可见，一次设置到位。
- **视频**：群相册批量转载会过滤视频，因此采用「下载原文件 → 空间相册 H5 上传弹窗逐个上传」的方式补齐，并核对数量。
- **清单**：根据配置生成带样式的 Excel 转载清单。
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

### 4. 高清无损转载（推荐）

先在 groupphoto 页用游标分页导出源照片清单 `hd_urls.json`（结构见 `download_hd.py` 顶部注释），再下载原图并高清上传：

```bash
# ① 下载源图原图（标准 Python）
export HD_URLS=./hd_urls.json ALBUM_MAP=./album_map.json HD_TEMP_DIR=./hd_temp HD_INDEX=./hd_index.json
python scripts/download_hd.py

# ② 高清档上传 + 设置相册属性 + 精确删旧 800px 图（browser-use REPL）
export QQ_UIN='<目标QQ号>' BABY_DATE='YYYY-MM-DD' ALBUM_CLASS=101 PHOTO_TYPE=photo_type_1
export SKIP_DELETE=1   # 首次先只上传验证，确认无误后再设为 0 删除旧图
browser-use < scripts/rebuild_hd.py
```

### 5. 快速批量转载（备选，画质压至 800px）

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
| `BABY_DATE` | 宝宝出生日期 `YYYY-MM-DD` |
| `ALBUM_CLASS` | 相册分类，默认 `101` 人物 |
| `VIDEOS_INDEX` | 视频索引 `index.json` 路径 |
| `DONE_ALBUMS` | 已完成相册 ID（逗号分隔，断点续传） |
| `QQ_UIN` | 目标空间 QQ 号 |
| `ALBUM_MAP` | 相册配置 JSON 路径 |
| `SOURCE_GROUP_ID` | 来源群号（清单副标题） |
| `OUTPUT_XLSX` | 清单输出路径 |
| `PERMISSION` / `ALBUM_TYPE` | 权限与类型，默认「仅自己可见」/「亲子」 |
| `SPACE_URL_KEY` | 空间相册标签页 URL 匹配串，默认 `user.qzone.qq.com` |

## 目录结构

```
SKILL.md                  技能说明、工作流、参数约定与风险
README.md                 本文件
LICENSE                   许可协议
.gitignore                忽略真实配置、凭据与临时文件
album_map.example.json    脱敏相册配置示例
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
