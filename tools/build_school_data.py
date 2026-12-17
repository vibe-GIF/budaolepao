#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""为其他学校/校区生成 lepao_run.py 需要的三段内嵌数据。

用法：
  python tools/build_school_data.py \
      --bbox 22.6800,114.2000,22.6950,114.2200 \
      --campus-name "某某大学" \
      --zones zone_points.json \
      --out school_data.py

输出：
  school_data.py 里包含 _DATA_HIGHWAYS_B64 / _DATA_CAMPUS_B64 / _DATA_ZONE_B64
  三段常量，直接替换 lepao_run.py 顶部的三段即可。

说明：
  - bbox 顺序为 南纬,西经,北纬,东经（GCJ-02/WGS-84 均可用，OSM 是 WGS-84）。
  - 校园多边形默认从 Overpass 拉取 university/college 元素；拉不到时用 --campus-json 指定。
  - zones 文件格式：{"打卡点地址": [经度, 纬度], ...}，GCJ-02（高德坐标）。
  - 如果暂时没有 zones，可以先传 --zones-from-app 空字典，让脚本运行时从 App 读取，
    但建议还是补齐，避免每次依赖 App 加载。
"""
from __future__ import annotations

import argparse
import base64
import json
import sys
import urllib.parse
import urllib.request
import zlib
from pathlib import Path

OVERPASS_ENDPOINTS = [
    "https://overpass-api.de/api/interpreter",
    "https://overpass.kumi.systems/api/interpreter",
    "https://overpass.private.coffee/api/interpreter",
]


def _overpass(query: str, timeout: int = 60) -> dict:
    """向 Overpass 发送查询，自动在多个镜像间重试。"""
    data = urllib.parse.urlencode({"data": query}).encode("utf-8")
    last_err: Exception | None = None
    for endpoint in OVERPASS_ENDPOINTS:
        try:
            req = urllib.request.Request(
                endpoint,
                data=data,
                headers={
                    "User-Agent": "budaolepao-school-data-builder/1.0",
                    "Content-Type": "application/x-www-form-urlencoded",
                },
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except Exception as exc:  # noqa: BLE001 - 逐个镜像重试
            last_err = exc
            print(f"[warn] Overpass 请求失败 {endpoint}: {exc}", file=sys.stderr)
    raise RuntimeError(f"所有 Overpass 镜像都失败: {last_err}")


def fetch_highways(bbox: str) -> dict:
    """拉取 bbox 内所有 highway 道路（带 geometry）。"""
    query = f"""
[out:json][timeout:60];
(
  way["highway"]({bbox});
);
out geom;
"""
    return _overpass(query)


def fetch_campus(bbox: str, campus_name: str) -> dict:
    """拉取 bbox 内的校园多边形（university/college）。"""
    query = f"""
[out:json][timeout:60];
(
  way["amenity"~"university|college"]({bbox});
  relation["amenity"~"university|college"]({bbox});
  way["place"~"university|college"]({bbox});
);
out geom;
"""
    data = _overpass(query)
    # 如果 bbox 内没有校园，再按名字全局搜一次
    elements = data.get("elements", [])
    if not any(e.get("tags", {}).get("name") == campus_name for e in elements):
        query2 = f"""
[out:json][timeout:60];
(
  way["name"="{campus_name}"];
  relation["name"="{campus_name}"];
);
out geom;
"""
        try:
            data2 = _overpass(query2)
            if data2.get("elements"):
                data = data2
        except Exception as exc:  # noqa: BLE001
            print(f"[warn] 按名称搜索校园失败: {exc}", file=sys.stderr)
    return data


def encode(obj) -> str:
    """按 lepao_run.py 的 _decode() 约定编码：json -> zlib(level=9) -> base64。"""
    raw = json.dumps(obj, ensure_ascii=False).encode("utf-8")
    return base64.b64encode(zlib.compress(raw, 9)).decode("ascii")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="生成其他学校的 lepao_run.py 内嵌数据")
    ap.add_argument("--bbox", required=True, help="南纬,西经,北纬,东经，例如 22.6800,114.2000,22.6950,114.2200")
    ap.add_argument("--campus-name", required=True, help="校园多边形 tags.name，需与 CAMPUS_NAME 一致")
    ap.add_argument("--zones", help="打卡点 JSON：{\"地址\": [经度, 纬度], ...}，GCJ-02")
    ap.add_argument("--campus-json", help="手工提供的校园多边形 JSON（跳过 Overpass 拉取）")
    ap.add_argument("--highways-json", help="手工提供的道路 JSON（跳过 Overpass 拉取）")
    ap.add_argument("--out", default="school_data.py", help="输出文件（默认 school_data.py）")
    ap.add_argument("--timeout", type=int, default=60, help="Overpass 请求超时秒数")
    args = ap.parse_args(argv)

    if args.highways_json:
        highways = json.loads(Path(args.highways_json).read_text(encoding="utf-8"))
    else:
        print("[1/3] 拉取校道路网 ...")
        highways = fetch_highways(args.bbox)
    hw_count = len(highways.get("elements", []))
    print(f"      道路元素: {hw_count}")
    if hw_count == 0:
        print("[error] 路网为空，检查 bbox 或改用 --highways-json", file=sys.stderr)
        return 1

    if args.campus_json:
        campus = json.loads(Path(args.campus_json).read_text(encoding="utf-8"))
    else:
        print("[2/3] 拉取校园多边形 ...")
        campus = fetch_campus(args.bbox, args.campus_name)
    elements = campus.get("elements", [])
    names = [e.get("tags", {}).get("name") for e in elements]
    print(f"      校园元素: {len(elements)} 名称: {names}")
    if args.campus_name not in names:
        print(f"[error] 校园多边形里没有 name={args.campus_name!r} 的元素；可用 --campus-json 手工提供", file=sys.stderr)
        return 1

    if args.zones:
        zones = json.loads(Path(args.zones).read_text(encoding="utf-8"))
        if not isinstance(zones, dict) or not zones:
            print("[error] zones 必须是非空 JSON 对象：{\"地址\": [经度, 纬度]}", file=sys.stderr)
            return 1
        bad = [k for k, v in zones.items() if not (isinstance(v, (list, tuple)) and len(v) == 2)]
        if bad:
            print(f"[error] zones 中这些条目格式不对: {bad}", file=sys.stderr)
            return 1
    else:
        zones = {}
        print("[warn] 未提供 --zones，生成的 _DATA_ZONE_B64 为空；运行时只能靠 App 内存读取点位")

    print("[3/3] 写入输出 ...")
    out = Path(args.out)
    out.write_text(
        "# 由 tools/build_school_data.py 生成\n"
        f"# 学校: {args.campus_name}\n"
        f"_DATA_HIGHWAYS_B64 = {encode(highways)!r}\n"
        f"_DATA_CAMPUS_B64 = {encode(campus)!r}\n"
        f"_DATA_ZONE_B64 = {encode(zones)!r}\n",
        encoding="utf-8",
    )
    print(f"完成 -> {out.resolve()}")
    print("下一步：")
    print("  1) 用输出文件里的三段替换 lepao_run.py 顶部三段 _DATA_*_B64")
    print(f"  2) 把 lepao_run.py 的 CAMPUS_NAME 改成 {args.campus_name!r}")
    print("  3) 把 FALLBACK_GCJ 改成校园内的 GCJ-02 坐标（高德拾取器取点）")
    print("  4) python lepao_run.py --preflight-only 验证「校园数据」通过")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
