# 其他学校 / 校区适配说明

> **当前状态：仅内置「深圳信息职业技术学院」的校区数据。**
> `lepao_run.py` 顶部的三段内嵌数据（`_DATA_HIGHWAYS_B64`、`_DATA_CAMPUS_B64`、`_DATA_ZONE_B64`）以及兜底坐标 `FALLBACK_GCJ` 都是按该校整理的。
> 其他学校直接运行会在「打卡点不在校园内 / 没有可用的校道路线」这一步失败。
> 本文说明如何把脚本适配到其他学校（其他校区、其他学校，甚至同一学校的不同跑区）。

---

## 1. 先看 `lepao_run.py` 里到底写死了什么

`lepao_run.py` 只依赖三份“校园数据” + 一个兜底点：

| 名称 | 位置 | 内容 | 作用 |
|---|---|---|---|
| `_DATA_HIGHWAYS_B64` | 脚本顶部常量 | Overpass 返回的 `way` 列表（含 `geometry` 点串、`tags.highway`） | 校道路网，用来在打卡点之间跑 Dijkstra |
| `_DATA_CAMPUS_B64` | 脚本顶部常量 | Overpass 返回的校园多边形（`way` + `geometry`） | 判断某个坐标是否在校园内，防止注入越界 |
| `_DATA_ZONE_B64` | 脚本顶部常量 | `{ "打卡点地址": [经度, 纬度] }` 字典 | 把 App 页面上的打卡点地址映射到坐标 |
| `FALLBACK_GCJ` | 脚本第 45 行 | 一个 GCJ-02 坐标 `(经度, 纬度)` | 启动/兜底时注入的“校内点”，必须在该校校园内 |
| `CAMPUS_NAME` | 脚本第 46 行 | `"深圳信息职业技术学院"` | 在 `_DATA_CAMPUS_B64` 中按 `tags.name` 找到校园多边形 |

**坐标体系说明（重要）**：

- `_DATA_HIGHWAYS_B64` / `_DATA_CAMPUS_B64` 来自 OpenStreetMap，几何坐标是 **WGS-84**。
- `_DATA_ZONE_B64` 是 **GCJ-02**（高德坐标）。脚本在 `read_checkpoints` / `plan_route` 里会把 GCJ-02 转成 WGS-84 再和路网/多边形比较；注入时再从 GCJ-02 转回 WGS-84。
- 所以：路网/多边形用 OSM 原始 WGS-84；点位表和 `FALLBACK_GCJ` 用高德/GCJ-02。两者不要混。

---

## 2. 适配的整体流程

```
① 在目标学校附近采集数据  →  ② 生成三段 _DATA_*_B64  →  ③ 改 CAMPUS_NAME / FALLBACK_GCJ  →  ④ 自检 + 小里程试跑
```

### ① 采集数据

需要三样东西：

1. **校园多边形**：OSM 上能查到该校 `university` / `college` 的 `way` 或 `relation`。
2. **校道路网**：校园范围内的 `highway=*` 道路（脚本用 `ALLOWED_HIGHWAY` 白名单过滤：`footway/steps/path/pedestrian/service/residential/unclassified/living_street/tertiary/secondary/primary/*_link/cycleway`）。
3. **打卡点坐标表**：该校跑区“打卡点地址 → GCJ-02 坐标”的映射。

> **最快路径**：直接让脚本从 App 里读出坐标。`read_checkpoints()` 在运行时先看 `_zone_points()`，找不到的地址会尝试 `frida.allpoints()` 从 App 内存里取 `address + jingwei` 并补进坐标表（`jingwei` 是 App 用的 GCJ-02 坐标）。只要先手动进一次跑步页让 App 加载出打卡点，就能把该校所有点位抓全，再回填到 `_DATA_ZONE_B64`。

### ② 生成三段内嵌数据

项目提供了一个小工具 `tools/build_school_data.py`（本说明随附），它做三件事：

- 从 Overpass API 拉取指定 bbox 内的 `highway` 道路和 `university/college` 校园多边形；
- 读取一个 `zone_points.json`（`{"地址": [经度, 纬度], ...}`，GCJ-02）；
- 按 `lepao_run.py` 的格式（`zlib.compress` + `base64`）生成三段字符串，并输出一段可直接粘贴的 Python 常量。

```powershell
# 1) 先准备打卡点表（GCJ-02），例如 zone_points.json：
#    { "图书馆": [114.xxxx, 22.xxxx], "田径场": [114.xxxx, 22.xxxx] }

# 2) 用工具生成三段常量（bbox 用目标学校范围，南纬/西经写负号）
python tools/build_school_data.py ^
  --bbox 22.6800,114.2000,22.6950,114.2200 ^
  --campus-name "某某大学" ^
  --zones zone_points.json ^
  --out school_data.py
```

`--out` 生成的 `school_data.py` 里就是三段 `_DATA_*_B64`，直接替换 `lepao_run.py` 顶部的三段即可。

> 如果 Overpass 拉不到校园多边形（OSM 没收录），可以手动画一个覆盖校区的多边形：把 `{"elements":[{"type":"way","tags":{"name":"某某大学"},"geometry":[{"lat":..,"lon":..}, ...]}]}` 写成 `campus.json`，再用 `--campus-json campus.json` 跳过在线拉取。多边形只要覆盖实际跑步范围即可（通常就是校园边界）。

### ③ 改两个常量

```python
CAMPUS_NAME = "某某大学"          # 必须和 _DATA_CAMPUS_B64 里某条元素的 tags.name 完全一致
FALLBACK_GCJ = (114.xxxx, 22.xxxx) # 改成一个位于校园多边形内的 GCJ-02 坐标（可用高德拾取器取）
```

`FALLBACK_GCJ` 用于启动时和兜底注入，如果不在校园内，自检会失败或路线被判越界。

### ④ 自检 + 小里程试跑

```powershell
python lepao_run.py --preflight-only   # 看「校园数据」这一项是否通过
python lepao_run.py --target 300 --speed 4.0 --attempts 1   # 小里程试跑
```

自检输出里应看到类似：

```
[OK] 校园数据  某某大学 路网 123 条，点位 15 个
```

跑通 300 米后再把 `--target` 调回正常值。

---

## 3. 常见失败与对应处理

| 现象 | 原因 | 处理 |
|---|---|---|
| `未找到校园多边形：XXX` | `CAMPUS_NAME` 和 `_DATA_CAMPUS_B64` 里的 `tags.name` 不一致 | 打开生成的 campus JSON 看 `name` 字段，或改用 `--campus-json` 手写一个 name 一致的多边形 |
| `校园内没有可用道路节点` | bbox 拉错、或校园多边形与路网没交集 | 检查 bbox 是否覆盖校园；确认 `highway` 数据非空 |
| `打卡点离最近道路过远（…限制 150m）` | 打卡点坐标不对，或点位不在路网附近 | 检查 `_DATA_ZONE_B64` 的 GCJ-02 坐标；必要时加 `--snap-max 250` |
| `打卡点不在校园内: XXX` | 该点 GCJ-02 转 WGS-84 后落在多边形外 | 确认多边形覆盖该点；或该点地址对应的坐标表项写错了 |
| `未能读取本次打卡点` | App 没进入跑步页 / 打卡点还没加载出来 | 先手动进入「开始乐跑」页面确认能显示两个打卡点，再运行 |
| `打卡点之间没有可用的校道路线` | 两个点之间路网不连通（OSM 缺失） | 补数据：用 `--bbox` 扩大范围重拉，或在 OSM 上补全校园道路 |

---

## 4. 不想动内嵌数据的替代方案

如果只是临时在别的学校跑，不想改 `lepao_run.py`，可以用项目里的旧版 PoC：

- `poc/emulator_run/main.py` 读取 `poc/emulator_run/config.json` 的 `walk_path`（GCJ-02 坐标列表），按你给的路线直接跑，不依赖 OSM 路网/校园多边形。
- 用 `lepao config route <经度,纬度> ...` 或 `lepao config map` 设置路线，再 `lepao run`。
- 该方式不校验“是否在校园内”，也不会自动读取打卡点，适合已知固定路线的情况。

两种方式的选择：

| | `lepao_run.py`（推荐） | `poc/emulator_run/main.py`（旧版 PoC） |
|---|---|---|
| 路线来源 | 自动：读打卡点 + OSM 校道规划 | 手动：`config.json` 的 `walk_path` |
| 学校数据 | 内嵌 `_DATA_*_B64` | 不需要，只要 `walk_path` |
| 越界校验 | 有（校园多边形） | 无 |
| 适配成本 | 一次性生成三段数据 | 直接改 `walk_path` |

---

## 5. 附：数据格式参考

`_DATA_HIGHWAYS_B64` / `_DATA_CAMPUS_B64` 解压后是 Overpass `out geom` 的 JSON：

```json
{
  "version": 0.6,
  "generator": "Overpass API ...",
  "elements": [
    {
      "type": "way",
      "id": 123456,
      "geometry": [{"lat": 22.68, "lon": 114.21}, ...],
      "tags": {"highway": "footway"}
    }
  ]
}
```

`_DATA_ZONE_B64` 解压后是：

```json
{
  "图书馆": [114.213104, 22.684702],
  "田径场": [114.207111, 22.684244]
}
```

编码方式与 `lepao_run.py` 里的 `_decode()` 对应：`json.dumps(..., ensure_ascii=False).encode("utf-8")` → `zlib.compress` → `base64.b64encode().decode()`。
