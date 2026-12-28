# -*- coding: utf-8 -*-
"""生成 QQ 空间群相册批量转载清单 Excel。

清单生成为可选步骤：默认 MAKE_LIST=0（不生成），设为 1 时才执行。
权限/类型文案随 album_options.json 与环境变量自动同步，避免与实际设置不一致。

参数（环境变量）：
  MAKE_LIST       是否生成清单（1/0），默认 0（可选）
  ALBUM_MAP       相册配置 JSON 路径，数组元素含 {name, count, videos, note}，默认 ./album_map.json
  SOURCE_GROUP_ID 来源群号，默认空（<群号>）
  QQ_UIN          目标 QQ 号，默认空（<目标QQ>）
  ALBUM_OPTIONS   相册属性配置 JSON 路径，默认 ./album_options.json（可选）
  PERMISSION      权限显示文案，默认跟随配置
  ALBUM_TYPE      类型显示文案，默认跟随配置
  OUTPUT_XLSX     输出路径，默认 ./QQ空间相册转载清单.xlsx
"""
import os, json
import openpyxl
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter


def load_options():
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
if not OPT['make_list']:
    print('SKIP: 清单生成为可选步骤，MAKE_LIST=0（设为 1 以生成）')
    raise SystemExit(0)

cfg = json.load(open(os.environ.get('ALBUM_MAP', 'album_map.json'), encoding='utf-8'))
source_group = os.environ.get('SOURCE_GROUP_ID', '<群号>')
qq_uin = os.environ.get('QQ_UIN', '<目标QQ>')
perm_label = {'1': '所有人可见', '2': '仅好友可见', '3': '仅自己可见'}.get(str(OPT['permission']), OPT['permission'] or '未设置')
permission = os.environ.get('PERMISSION', perm_label if OPT['set_meta'] else '未设置')
album_type = os.environ.get('ALBUM_TYPE', ('亲子' if OPT['baby_type'] else '普通') if OPT['set_meta'] else '未设置')
out = os.environ.get('OUTPUT_XLSX', OPT.get('output_xlsx') or 'QQ空间相册转载清单.xlsx')

rows = [(i + 1, item['name'], item.get('count', 0), item.get('note', '')) for i, item in enumerate(cfg)]
total = sum(r[2] for r in rows)
total_videos = sum(item.get('videos', 0) for item in cfg)

wb = openpyxl.Workbook()
ws = wb.active
ws.title = "转载清单"

# 样式
NAVY = "1F4E78"
BLUE = "2E75B6"
LIGHT = "D9E1F2"
ZEBRA = "F2F6FC"
WHITE = "FFFFFF"
GRAY = "595959"
GREEN = "E2EFDA"

thin = Side(style="thin", color="BFBFBF")
border = Border(left=thin, right=thin, top=thin, bottom=thin)

# 标题
ws.merge_cells("A1:F1")
c = ws["A1"]
c.value = "QQ 空间群相册批量转载清单"
c.font = Font(name="微软雅黑", size=16, bold=True, color=WHITE)
c.fill = PatternFill("solid", fgColor=NAVY)
c.alignment = Alignment(horizontal="center", vertical="center")
ws.row_dimensions[1].height = 36

# 副标题信息
class_label = {'101': '人物'}.get(str(OPT['album_class']), OPT['album_class'] or '未设置')
baby_label = OPT['baby_date'] or '未设置'
meta = [
    ("来源群号", source_group, "目标 QQ", qq_uin),
    ("权限", permission, "类型", album_type),
    ("宝宝生日", baby_label, "分类", class_label if OPT['set_meta'] else '未设置'),
    ("相册数量", "%d 个" % len(rows), "视频数量", "%d 个" % total_videos),
]
for i, (k1, v1, k2, v2) in enumerate(meta, start=2):
    ws.cell(i, 1, k1)
    ws.cell(i, 2, v1)
    ws.cell(i, 4, k2)
    ws.cell(i, 5, v2)
    for col in (1, 4):
        cell = ws.cell(i, col)
        cell.font = Font(name="微软雅黑", size=10, bold=True, color=NAVY)
        cell.fill = PatternFill("solid", fgColor=LIGHT)
        cell.alignment = Alignment(horizontal="center", vertical="center")
    for col in (2, 5):
        cell = ws.cell(i, col)
        cell.font = Font(name="微软雅黑", size=10, color="000000")
        cell.alignment = Alignment(horizontal="center", vertical="center")
    for col in range(1, 7):
        ws.cell(i, col).border = border
    ws.row_dimensions[i].height = 22

# 表头
hdr_row = 7
headers = ["序号", "相册名", "转载张数", "权限", "类型", "备注"]
for j, h in enumerate(headers, start=1):
    cell = ws.cell(hdr_row, j, h)
    cell.font = Font(name="微软雅黑", size=11, bold=True, color=WHITE)
    cell.fill = PatternFill("solid", fgColor=BLUE)
    cell.alignment = Alignment(horizontal="center", vertical="center")
    cell.border = border
ws.row_dimensions[hdr_row].height = 26

# 数据行
start = hdr_row + 1
for idx, (num, name, count, note) in enumerate(rows):
    r = start + idx
    vals = [num, name, count, permission, album_type, note]
    fill = PatternFill("solid", fgColor=ZEBRA if idx % 2 == 1 else WHITE)
    for j, v in enumerate(vals, start=1):
        cell = ws.cell(r, j, v)
        cell.font = Font(name="微软雅黑", size=10, color="000000")
        cell.fill = fill
        cell.border = border
        if j == 2 or j == 6:
            cell.alignment = Alignment(horizontal="left", vertical="center", indent=1)
        else:
            cell.alignment = Alignment(horizontal="center", vertical="center")
    ws.row_dimensions[r].height = 23

# 合计行
tr = start + len(rows)
ws.cell(tr, 1, "合计")
ws.cell(tr, 2, "共 %d 个相册" % len(rows))
ws.cell(tr, 3, total)
ws.cell(tr, 4, "")
ws.cell(tr, 5, "")
ws.cell(tr, 6, "转载图片总数")
for j in range(1, 7):
    cell = ws.cell(tr, j)
    cell.font = Font(name="微软雅黑", size=11, bold=True, color=NAVY)
    cell.fill = PatternFill("solid", fgColor=GREEN)
    cell.border = border
    cell.alignment = Alignment(horizontal="left" if j in (2, 6) else "center", vertical="center", indent=1 if j in (2, 6) else 0)
ws.row_dimensions[tr].height = 27

# 说明
notes = [
    "说明：",
    "1. 数据来源于 ALBUM_MAP 配置；图片通过批量转载，视频单独上传至对应同名相册，均已完成。",
    "2. 所有相册按原相册名命名，权限/亲子/宝宝生日/分类等属性由 album_options.json 可定制配置，无重复相册。",
    "3. 若目标空间存在同名相册，需事先确认并入或保留策略，详见备注列。",
]
nr = tr + 2
for i, line in enumerate(notes):
    ws.merge_cells(start_row=nr + i, start_column=1, end_row=nr + i, end_column=6)
    cell = ws.cell(nr + i, 1, line)
    cell.font = Font(name="微软雅黑", size=9, bold=(i == 0), color=GRAY)
    cell.alignment = Alignment(horizontal="left", vertical="center", wrap_text=True, indent=1)
    ws.row_dimensions[nr + i].height = 20 if i == 0 else 30

# 列宽
widths = {1: 8, 2: 30, 3: 12, 4: 14, 5: 10, 6: 34}
for col, w in widths.items():
    ws.column_dimensions[get_column_letter(col)].width = w

ws.freeze_panes = "A8"
ws.sheet_view.showGridLines = False

wb.save(out)
print("saved:", out)
print("total:", total, "videos:", total_videos)
# -*- coding: utf-8 -*-
"""生成 QQ 空间群相册批量转载清单 Excel。

参数（环境变量）：
  ALBUM_MAP       相册配置 JSON 路径，数组元素含 {name, count, videos, note}，默认 ./album_map.json
  SOURCE_GROUP_ID 来源群号，默认空（<群号>）
  QQ_UIN          目标 QQ 号，默认空（<目标QQ>）
  PERMISSION      权限，默认「仅自己可见」
  ALBUM_TYPE      类型，默认「亲子」
  OUTPUT_XLSX     输出路径，默认 ./QQ空间相册转载清单.xlsx
"""
import os, json
import openpyxl
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter

cfg = json.load(open(os.environ.get('ALBUM_MAP', 'album_map.json'), encoding='utf-8'))
source_group = os.environ.get('SOURCE_GROUP_ID', '<群号>')
qq_uin = os.environ.get('QQ_UIN', '<目标QQ>')
permission = os.environ.get('PERMISSION', '仅自己可见')
album_type = os.environ.get('ALBUM_TYPE', '亲子')
out = os.environ.get('OUTPUT_XLSX', 'QQ空间相册转载清单.xlsx')

rows = [(i + 1, item['name'], item.get('count', 0), item.get('note', '')) for i, item in enumerate(cfg)]
total = sum(r[2] for r in rows)
total_videos = sum(item.get('videos', 0) for item in cfg)

wb = openpyxl.Workbook()
ws = wb.active
ws.title = "转载清单"

# 样式
NAVY = "1F4E78"
BLUE = "2E75B6"
LIGHT = "D9E1F2"
ZEBRA = "F2F6FC"
WHITE = "FFFFFF"
GRAY = "595959"
GREEN = "E2EFDA"

thin = Side(style="thin", color="BFBFBF")
border = Border(left=thin, right=thin, top=thin, bottom=thin)

# 标题
ws.merge_cells("A1:F1")
c = ws["A1"]
c.value = "QQ 空间群相册批量转载清单"
c.font = Font(name="微软雅黑", size=16, bold=True, color=WHITE)
c.fill = PatternFill("solid", fgColor=NAVY)
c.alignment = Alignment(horizontal="center", vertical="center")
ws.row_dimensions[1].height = 36

# 副标题信息
meta = [
    ("来源群号", source_group, "目标 QQ", qq_uin),
    ("权限", permission, "类型", album_type),
    ("相册数量", "%d 个" % len(rows), "视频数量", "%d 个" % total_videos),
]
for i, (k1, v1, k2, v2) in enumerate(meta, start=2):
    ws.cell(i, 1, k1)
    ws.cell(i, 2, v1)
    ws.cell(i, 4, k2)
    ws.cell(i, 5, v2)
    for col in (1, 4):
        cell = ws.cell(i, col)
        cell.font = Font(name="微软雅黑", size=10, bold=True, color=NAVY)
        cell.fill = PatternFill("solid", fgColor=LIGHT)
        cell.alignment = Alignment(horizontal="center", vertical="center")
    for col in (2, 5):
        cell = ws.cell(i, col)
        cell.font = Font(name="微软雅黑", size=10, color="000000")
        cell.alignment = Alignment(horizontal="center", vertical="center")
    for col in range(1, 7):
        ws.cell(i, col).border = border
    ws.row_dimensions[i].height = 22

# 表头
hdr_row = 6
headers = ["序号", "相册名", "转载张数", "权限", "类型", "备注"]
for j, h in enumerate(headers, start=1):
    cell = ws.cell(hdr_row, j, h)
    cell.font = Font(name="微软雅黑", size=11, bold=True, color=WHITE)
    cell.fill = PatternFill("solid", fgColor=BLUE)
    cell.alignment = Alignment(horizontal="center", vertical="center")
    cell.border = border
ws.row_dimensions[hdr_row].height = 26

# 数据行
start = hdr_row + 1
for idx, (num, name, count, note) in enumerate(rows):
    r = start + idx
    vals = [num, name, count, permission, album_type, note]
    fill = PatternFill("solid", fgColor=ZEBRA if idx % 2 == 1 else WHITE)
    for j, v in enumerate(vals, start=1):
        cell = ws.cell(r, j, v)
        cell.font = Font(name="微软雅黑", size=10, color="000000")
        cell.fill = fill
        cell.border = border
        if j == 2 or j == 6:
            cell.alignment = Alignment(horizontal="left", vertical="center", indent=1)
        else:
            cell.alignment = Alignment(horizontal="center", vertical="center")
    ws.row_dimensions[r].height = 23

# 合计行
tr = start + len(rows)
ws.cell(tr, 1, "合计")
ws.cell(tr, 2, "共 %d 个相册" % len(rows))
ws.cell(tr, 3, total)
ws.cell(tr, 4, "")
ws.cell(tr, 5, "")
ws.cell(tr, 6, "转载图片总数")
for j in range(1, 7):
    cell = ws.cell(tr, j)
    cell.font = Font(name="微软雅黑", size=11, bold=True, color=NAVY)
    cell.fill = PatternFill("solid", fgColor=GREEN)
    cell.border = border
    cell.alignment = Alignment(horizontal="left" if j in (2, 6) else "center", vertical="center", indent=1 if j in (2, 6) else 0)
ws.row_dimensions[tr].height = 27

# 说明
notes = [
    "说明：",
    "1. 数据来源于 ALBUM_MAP 配置；图片通过批量转载，视频单独上传至对应同名相册，均已完成。",
    "2. 所有相册按原相册名命名，权限与类型统一配置，无重复相册。",
    "3. 若目标空间存在同名相册，需事先确认并入或保留策略，详见备注列。",
]
nr = tr + 2
for i, line in enumerate(notes):
    ws.merge_cells(start_row=nr + i, start_column=1, end_row=nr + i, end_column=6)
    cell = ws.cell(nr + i, 1, line)
    cell.font = Font(name="微软雅黑", size=9, bold=(i == 0), color=GRAY)
    cell.alignment = Alignment(horizontal="left", vertical="center", wrap_text=True, indent=1)
    ws.row_dimensions[nr + i].height = 20 if i == 0 else 30

# 列宽
widths = {1: 8, 2: 30, 3: 12, 4: 14, 5: 10, 6: 34}
for col, w in widths.items():
    ws.column_dimensions[get_column_letter(col)].width = w

ws.freeze_panes = "A7"
ws.sheet_view.showGridLines = False

wb.save(out)
print("saved:", out)
print("total:", total, "videos:", total_videos)
