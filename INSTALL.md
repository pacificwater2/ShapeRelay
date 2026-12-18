# 安装 ShapeRelay 和 NVIDIA Omniverse 库

[English](INSTALL.en.md) · [项目首页](README.md) · [完整工作站](examples/abb-irb1600/README.md#build)

**想先看机械臂动起来，选第二种安装。** 想试夹持摩擦或虚拟 PLC，选第三种。每条命令都会安装所需的建模工具，任选一条即可。

| 目标 | PowerShell 命令 | 安装内容 |
| --- | --- | --- |
| 只建模、导出 USD | `.\setup.ps1 -ModelOnly` | Sculta、OpenUSD、MCP，无需 RTX |
| 渲染、查看 USD、播放腕部 | `.\setup.ps1` | 建模工具、OVStage、OVRTX 和 OVUI 查看器组件 |
| 物理抓放、完整工作站、虚拟 PLC | `.\setup.ps1 -Workcell` | 上述全部、OVPhysX、PhysX 场景定义、碰撞库、Modbus TCP 和 CAD 工具 |

## 1. 准备 Windows 环境

本项目在 Windows x64、Python 3.13 上验证。渲染和交互查看需要兼容的 NVIDIA RTX 显卡和驱动。OVPhysX 的 x86-64 预编译包需要 CPU 支持 AVX。通过 Python 包直接使用这些库，无需安装 Blender 或另行启动 Omniverse Kit。

如果还没有 [uv](https://docs.astral.sh/uv/getting-started/installation/)，在 PowerShell 运行以下命令，然后重新打开终端。

```powershell
winget install --id=astral-sh.uv -e
```

用 Git 下载项目，或从 GitHub 下载 ZIP 并解压。以下命令都在包含 `setup.ps1` 的仓库根目录执行。已经下载项目的用户可跳过克隆。

```powershell
git clone https://github.com/pacificwater2/ShapeRelay.git
Set-Location ShapeRelay
uv --version
```

## 2. 安装依赖

例如，渲染和腕部演示只需运行下面这一条。首次下载较大，请等待命令结束。升级到完整工作站时，在同一目录运行 `.\setup.ps1 -Workcell` 即可。

```powershell
.\setup.ps1
```

[安装脚本](setup.ps1)会下载并校验 Sculta 0.4.7，用 uv 创建虚拟环境并从包索引安装依赖。无需手动激活环境。不要把所有清单合并到同一个解释器。

| 环境 | 内容和锁定版本 | 依赖清单 |
| --- | --- | --- |
| `.model-env` | USD 场景编写、MCP 服务，完整模式另加装配工具 | [基础](requirements/model.txt) · [装配](requirements/assembly.txt) |
| `.venv` | [OVStage](https://github.com/NVIDIA-Omniverse/ovstage) `0.4.0.1794520352`、[OVRTX](https://github.com/NVIDIA-Omniverse/ovrtx) `0.7.0.1794596436`、[OVUI](https://github.com/NVIDIA-Omniverse/ovui) 的 `ovui-widgets-app` 和 `ovui-data-adapters-ovstage` `0.3.1` | [渲染](requirements/rtx.txt) |
| `.venv` 完整模式 | [OVPhysX](https://nvidia-omniverse.github.io/PhysX/ovphysx/latest/ovphysx_overview.html) `0.8.1.45833638316`、`physx-usd-schemas` `25.11.2.72696984`、`python-fcl`、`pyModbusTCP` | [物理与控制](requirements/workcell.txt) |
| `.cad-env` | 仅完整模式，导入 STEP 文件 | [CAD](requirements/cad.txt) |

## 3. 验证安装

**所有模式**都可以生成旋钮。输出应包含 12 个零件、`asset.usd` 和 `model.usd` 的路径。

```powershell
uv pip check --python .\.model-env\Scripts\python.exe
.\shaperelay.cmd make examples\dial.sculta --name dial --usd-only
```

**渲染模式和完整模式**再运行以下命令。检查三个库的版本，生成 RTX 图片并启动独立腕部演示。首次运行可能需要等待着色器初始化。

```powershell
uv pip check --python .\.venv\Scripts\python.exe
.\.venv\Scripts\python.exe -c "from importlib.metadata import version; print({p: version(p) for p in ('ovstage', 'ovrtx', 'ovui')})"
.\shaperelay.cmd make examples\dial.sculta --name dial-rtx
.\.venv\Scripts\python.exe -X utf8 examples\abb-irb1600\wrist_demo.py
```

**完整模式**可先验证物理仿真，无需 ABB CAD。运行下方命令会生成本地接触场景并覆盖测试轨迹。工件中心应从约 200 mm 上升到 467 mm，经过 B 台再回到 A 台。

```powershell
uv pip check --python .\.cad-env\Scripts\python.exe
.\.venv\Scripts\python.exe -X utf8 examples\abb-irb1600\physics.py
```

要看整机并运行虚拟 PLC，还需[准备两份 STEP 压缩包并构建工作站](examples/abb-irb1600/README.md#build)，然后按[虚拟 PLC 手册](examples/abb-irb1600/PLC.md)操作。

## 常见问题

- **找不到 uv**。重新打开 PowerShell，确认 `uv --version` 能输出版本。
- **下载中断**。确认可以访问 GitHub、PyPI 和包下载站点，再运行原安装命令。使用本地缓存时，`UV_FIND_LINKS` 可指向一个存放可信 wheel 文件的目录。
- **缺少 PhysX 场景定义**。更新仓库后，重新运行 `.\setup.ps1 -Workcell`。只安装 `ovphysx` 会缺少本示例需要的 `physx-usd-schemas`。OVPhysX 与 OVStage 必须使用匹配版本。
- **RTX 启动失败**。用 `nvidia-smi` 检查显卡和驱动，核对 [OVRTX 系统要求](https://github.com/NVIDIA-Omniverse/ovrtx)，并查看报错指向的 `rtx.log`。只需导出模型时可使用 `--usd-only`。
