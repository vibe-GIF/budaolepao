# budaolepao
步道乐跑 刷跑脚本 + 反作弊检测系统

> **学校支持说明**：`lepao_run.py` 目前**只内置了「深圳信息职业技术学院」的校区数据**
> （校道路网、校园多边形、跑区点位表、兜底坐标）。其他学校直接运行会报「打卡点不在校园内」。
> 其他学校 / 校区的适配方法见 **[docs/SCHOOL_ADAPTATION.md](docs/SCHOOL_ADAPTATION.md)**，
> 配套数据生成脚本是 `tools/build_school_data.py`。
> 如果只是临时跑，也可以改用旧版 PoC：`poc/emulator_run/main.py` 读 `config.json` 里的
> `walk_path`，不依赖内嵌校区数据。

## 环境要求

- Python 3.10+（本机为 3.12.6，已验证可用）
- Windows（MuMu 模拟器 + adb）
- 依赖：numpy / opencv-python / prettytable / fastapi / uvicorn / pydantic / rich / pyperclip / scikit-learn / scipy / pandas / matplotlib / seaborn

## 安装

项目已以可编辑模式安装到当前 Python，`lepao` 命令可直接用。若换机器或重装：

```bat
:: 一键安装（会装依赖并注册 lepao 命令）
setup.bat

:: 或手动
pip install -r detection/requirements.txt
pip install -e .
```

> Windows 下若敲 `lepao` 提示找不到命令，把 Python 的 `Scripts` 目录加入 PATH，
> 例如 `C:\Users\<你的用户名>\AppData\Local\Programs\Python\Python312\Scripts`，
> 或直接改用 `python -m budaolepao <命令>`（效果完全一样）。

## 常用命令

```bat
lepao                  :: 打开 TUI 控制中心（所有功能菜单里选，推荐）
lepao run              :: 直接启动刷跑脚本
lepao -h               :: 查看帮助
lepao detect           :: 启动检测服务 http://127.0.0.1:8000
lepao dashboard --demo :: 看板演示模式（无需刷跑也能看效果）
lepao eval             :: 跑召回/误报评估 + 回归，生成 eval_report.html
lepao config show      :: 查看当前配置
lepao config set --speed 4-5 --distance 3000   :: 设置配速/里程
lepao config route 114.405,30.4695 114.4065,30.4705 114.408,30.4708  :: 手动设路线
lepao config map       :: 打开高德坐标拾取器，从剪贴板读坐标
lepao scan             :: 全盘扫描 MuMu 安装目录并写入 emu_path.json
```

控制中心菜单里也包含以上全部功能（检测/看板/评估/配置/采集按钮等）。

## 刷跑前必做的两件事

1. **配置 MuMu 路径**：`poc/emulator_run/emu_path.json` 留空时会自动扫描全盘查找
   `MuMuManager.exe`，找不到时手动填：
   ```json
   {
     "emu_dir": "D:\\Program Files\\NetEase\\MuMu\\nx_main",
     "player_path": "D:\\Program Files\\NetEase\\MuMu\\nx_main\\MuMuPlayer.exe"
   }
   ```
   （路径必须指向含 `MuMuManager.exe` 的目录。）
2. **配置跑步路线**：用 `lepao config map`（高德拾取器）或 `lepao config route` 设置你自己的
   经纬度路线；`dist_limit_m` 是目标里程（米），`base_speed_mps` 是配速（米/秒）。
   配置文件在 `poc/emulator_run/config.json`（模板见 `config.example.json`）。

启动 MuMu 并安装「步道乐跑」App（`com.lptiyu.tanke`）后，`lepao run` 即可自动开始。
按钮识别优先用 `img/` 下的模板图，缺失或没匹配到时回退到预设坐标；
可以用 `lepao capture` 自行截取按钮模板来适配你自己的分辨率。

## 验证状态

- 依赖安装、可编辑安装完成，`lepao -h` 正常
- `lepao eval` 通过（Recall 100%、FPR 0%，报告输出到 eval_report.html）
- `lepao detect` / `lepao dashboard --demo` / `lepao config` / `lepao scan` 均正常运行
- 自动化测试：detection 43 项 + eval 22 项 + run 冒烟 1 项，全部通过
