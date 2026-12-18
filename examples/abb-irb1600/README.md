# ABB IRB 1600 · 腕部传动与整机仿真

[English](README.en.md) · [项目首页](../../README.md) · [虚拟 PLC 手册](PLC.md) · [传动依据](TRANSMISSION.html) · [Omniverse 安装指南](../../INSTALL.md)

**先选你想观察的现象。** 看电机和齿轮怎样联动，直接运行独立腕部。要看夹爪能否夹住工件、PLC 如何判断搬运完成或断线后会发生什么，请构建完整工作站。

[![ABB IRB 1600 从 A 台搬运到 B 台，右侧同步显示半透明外壳下的传动轴和齿轮](../../docs/irb1600-cover.jpg)](https://raw.githubusercontent.com/pacificwater2/ShapeRelay/main/docs/irb1600-transfer.mp4)

**[观看或下载 9 秒视频](https://raw.githubusercontent.com/pacificwater2/ShapeRelay/main/docs/irb1600-transfer.mp4)** · 1080p · 30 fps · 8.8 MB

左侧是机械臂从 A 台抓起 1.25 kg 工件、送到 B 台并松爪的全过程。右侧透过半透明外壳，同步观察电机、传动轴和腕端齿轮。

视频取自 [physics.py](physics.py) 生成的 OVPhysX 往返轨迹前半程。特写中的齿轮按运动学模型联动。下方独立腕部的 10 秒循环是另一段演示。

## 独立腕部 · 无需原厂 CAD

可用支持动画的 OpenUSD 查看器打开 [Wrist.usd](service/Wrist.usd)，或在安装了 [uv](https://docs.astral.sh/uv/) 的 Windows 电脑上，从**仓库根目录**运行下列命令。所有命令均使用 PowerShell。

```powershell
.\setup.ps1
.\.venv\Scripts\python.exe -X utf8 examples\abb-irb1600\wrist_demo.py
```

OVStage 读取动画，OVRTX 按当前机位渲染。10 秒自动循环。拖动旋转，滚轮缩放，空格暂停或继续，R 恢复初始机位。[Sculta 脚本](service/Wrist.sculta)定义 85 个局部零件。要修改几何形状，请编辑 [wrist_model.py](wrist_model.py)，再重建零件、分组和含 1,201 个采样时刻的 USD 动画。

```powershell
.\.model-env\Scripts\python.exe -X utf8 examples\abb-irb1600\build.py
```

<a id="build"></a>
## 完整工作站 · 准备和启动

从 [ABB CAD 目录](https://new.abb.com/products/robotics/nl/onze-robots/articulated-robots/irb-1600)取得 X-145 IRC5 原始压缩包，按下表重命名，放入 `examples/abb-irb1600/cad/`。导入器依赖指定 STEP 版本，会校验压缩包的 SHA-256。构建会覆盖先前生成的场景与回放数据。

| ABB 编号 | 文件名 | 用途 |
| --- | --- | --- |
| 9AKK107045A3820 | `3820.zip` | 整机 STEP，用于核对实体 |
| 9AKK107045A3821 | `3821.zip` | 底座与六组运动件 |

```powershell
.\setup.ps1 -Workcell
.\.model-env\Scripts\python.exe -X utf8 examples\abb-irb1600\build.py --full
.\examples\abb-irb1600\Start-Demo.cmd
```

| 入口 | 启动后可以做什么 |
| --- | --- |
| [Start-Demo.cmd](Start-Demo.cmd) | 从腕部开始回放，空格暂停，X 切换透视，拖动时间轴查看瞬间姿态 |
| [Start-IRB1600.cmd](Start-IRB1600.cmd) | 从整机开始回放。点「高级控制」进入手动工作站 |
| [Start-PLC.cmd](Start-PLC.cmd) | 内置虚拟 PLC。等心跳变化后点「使能」→「往返一次」 |
| [Start-PLC-External.cmd](Start-PLC-External.cmd) | 内置面板只读，由同一电脑上的其他 Modbus 客户端发送指令 |
| [Start-Parts.cmd](Start-Parts.cmd) / [Start-Drives.cmd](Start-Drives.cmd) | 在 PLC 工作站中打开 CAD 浏览器或传动零件目录 |

同一时刻只运行一个主窗口。换启动模式前关闭旧窗口。若已在演示中，可从「高级控制」点「连接虚拟 PLC」。自动回放使用预录的 1,200 个姿态，独立于手动和 PLC 控制。关闭查看器后，可选运行以下命令为四个固定机位生成 30 帧/秒的透视缓存。

```powershell
.\.venv\Scripts\python.exe -X utf8 examples\abb-irb1600\demo_cache.py
```

## 一次往返怎样完成

![PLC 指令与反馈](../../docs/cycle-zh.png)

虚拟 PLC 通过 Modbus TCP 发送六条命令。夹爪从 A 抓起工件，移至 B，确认落座，随后反向重复。每次放下都要检查夹持解除、工件落座和目标工位，成功才累计一次。一次往返计两次搬运。[查看寄存器、指令握手与断线试验](PLC.md)。

<a id="physics"></a>
## 接触、重力与摩擦

[physics.py](physics.py) 在独立进程里用 OVStage 写入左右指爪、两处托唇和掌部共五个运动学碰撞体的姿态。OVPhysX 每步计算工件的自由运动、接触与摩擦，再把位置和朝向返回工作站。工件没有固定在夹爪上，托唇也能承重，不能把抬升成功全部归因于摩擦。

| 仿真参数 | 当前设定 |
| --- | --- |
| 工件 | 边长 128 mm 的立方体，1.25 kg |
| 积分步长与重力 | 1/120 s，沿负 Z 方向 9.81 m/s² |
| 接触材质 | 静摩擦系数 0.85，动摩擦系数 0.75，恢复系数 0 |
| 夹爪与工位 | 开度 132–228 mm，A、B 相距 1,040 mm |
| 本次仿真工件中心高度 | 落座约 200 mm，抬升后约 467 mm |

[夹持反馈](control.py)是派生信号。开度小于 148 mm 且工件中心距工具中心小于 16 mm 时为真。松开后，工件中心距工位参考点小于 6 mm 才判为落座。没有使用实体传感器。

<a id="explore"></a>
## 零件、透视与操控

- 「零件浏览」按底座和六轴查看 24 个原厂 STEP 实体。另有 [724 件示意零件目录](service/BOM.csv)。85 件腕部模型提供另一种传动视图，不能把三组数量相加当作原厂物料清单。
- 在整机上点关节，依次看电机、转子、齿轮和前轴承。拖动拆开比例或调节整机透明度。OVRTX 从同一机位渲染外壳和内部两层，改变透明度不会改变碰撞几何。
- 手动模式使能后，拖动 J1–J6 滑杆或工具中心标记，控制夹爪和工位动作。保存姿态会在 `saved/` 写入 JSON 和 USD。

<a id="drives"></a>
## 力矩、轴系与齿隙

[驱动模型](drives.py)考虑重力、惯量、速度耦合、折算转子惯量和关节黏性摩擦。夹持时将工件近似为刚性附载。展开监控，选关节并点「− τ」或「+ τ」观察扰动和回位。关节黏性摩擦和夹爪接触摩擦分别计算。[lab.json](lab.json) 中的质量、质心、惯量和跳闸阈值为试验估算。

[传动模型](transmission.py)把关节量换算为电机角度、转速、力矩、等效电流与机械功率。J1–J6 总减速比依次为 130、130、104、60.1、66.8、64.1，来自 [Paes 等人的样机，表 1](https://lirias.kuleuven.be/retrieve/aeab1c07-6c27-4cd9-a20e-58fb4754f53e#page=2)。J5 外管、J6 内轴、2∶1 带传动、锥齿轮换向和耦合方向为示意假设。未验证原厂齿数、内部尺寸或逐齿接触。

「齿隙试验」冻结其他轴，比较零齿隙与可调间隙下的双惯量响应，可调刚度并导出 CSV。本次默认空载 J5 算例的传递力矩峰值从零间隙的约 0.71 N·m 变为 4 角分时的约 2.67 N·m。试验独立于主工作站，不回写关节。

<a id="checks"></a>
## 碰撞与仿真联锁

[网格检查](collision.py)先筛选包围盒，再用 FCL 检查 58 对几何体的离散三角面相交。部分关节接缝、固定连接及预期接触已排除。它能发现折臂时的自碰撞及工具与工作台干涉，仍可能漏过采样点之间的接触。

[监控器](supervisor.py)检查关节限位、关节与工具中心速度、作业区、过载和无效反馈。可试 25% 限速、碰撞自检、模拟过载、防护门和 F12 急停。故障锁存后清除原因，再安全复位、使能并重新下达指令。软件没有模拟真实制动距离，也不具备工业安全功能。

<a id="tests"></a>
## 验证结果与复测

完整构建后关闭工作站，从仓库根目录依次运行。以下结果来自本机仿真，不能当作实机精度或性能数据。

```powershell
$cell = 'examples\abb-irb1600'
.\.venv\Scripts\python.exe -X utf8 "$cell\plc_test.py"
.\.venv\Scripts\python.exe -X utf8 "$cell\plc_gui_test.py"
.\.venv\Scripts\python.exe -X utf8 "$cell\lab_test.py"
.\.venv\Scripts\python.exe -X utf8 "$cell\transmission_test.py"
.\.model-env\Scripts\python.exe -X utf8 "$cell\verify.py"
```

| 测试 | 本次通过的检查 |
| --- | --- |
| [plc_test.py](plc_test.py) | 真实回环 TCP、六条指令往返、单步、停止、拒绝重复执行、断线锁存、复位后等待新请求 |
| [plc_gui_test.py](plc_gui_test.py) | RTX 界面往返、断线、复位、使能、切回手动 |
| [lab_test.py](lab_test.py) | 40 组动力学交叉核验、58 对碰撞几何、1,842 步往返、六轴力矩点动、故障注入及 25% 限速搬运 |
| [transmission_test.py](transmission_test.py) | 齿隙模型步频对照、256 组腕部姿态的跨组干涉检查 |
| [verify.py](verify.py) | 抓放轨迹与 ROS-Industrial 关节坐标交叉核验，三个生成场景的依赖检查 |

每次运行在 `logs/` 写入事件与逐步数据。复现图表时，把下方路径换成 `plc_test.py` 产生的那份日志。图中的 PLC 运行含指令之间的等待，和连续执行的 1,842 步基准轨迹略有不同。

```powershell
.\.venv\Scripts\python.exe -X utf8 "$cell\plot_cycle.py" "$cell\logs\<timestamp>.csv"
```
