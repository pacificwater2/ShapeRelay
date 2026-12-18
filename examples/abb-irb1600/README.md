# ABB IRB 1600 engineering study

[ShapeRelay](../../README.md) · [中文首页](../../README.zh-CN.md) · [Transmission notes](TRANSMISSION.html)

![Standalone Sculta wrist](../../docs/wrist.png)

## 1. Standalone wrist

Open [Wrist.usd](service/Wrist.usd) in an animation-capable OpenUSD viewer or use the interactive player. Run these commands from the **repository root** on Windows with uv installed.

```powershell
.\setup.ps1
.\.venv\Scripts\python.exe -X utf8 examples\abb-irb1600\wrist_demo.py
```

The 10-second loop starts immediately. Drag to orbit, scroll to zoom, press Space to pause or R to restore the camera. This path needs no vendor CAD or PLC.

The [Sculta source](service/Wrist.sculta) defines 85 parts in local group frames. To change the shapes and rebuild the animation, edit `wrist_model.py`, then run the following with the modeling environment.

```powershell
.\.model-env\Scripts\python.exe -X utf8 examples\abb-irb1600\build.py
```

The generator writes the local geometry, part map and USD with 1,201 samples over 10 seconds. The illustrative J5/J6 shafts use model assumptions. Total ratios are drawn from the research arm described by [Paes et al., Table 1](https://lirias.kuleuven.be/retrieve/aeab1c07-6c27-4cd9-a20e-58fb4754f53e#page=2). The model does not establish OEM internal dimensions, tooth counts or production calibration.

## 2. Optional full workcell

Obtain the X-145 IRC5 archives from the [ABB IRB 1600 CAD catalog](https://new.abb.com/products/robotics/nl/onze-robots/articulated-robots/irb-1600). Place the original ZIP files in `examples/abb-irb1600/cad/`. The importer checks the archive digests because the split depends on these exact STEP revisions.

| ABB identifier | Local filename | Purpose |
| --- | --- | --- |
| 9AKK107045A3820 | `3820.zip` | Complete STEP reference |
| 9AKK107045A3821 | `3821.zip` | Seven STEP groups |

```powershell
.\setup.ps1 -Workcell
.\.model-env\Scripts\python.exe -X utf8 examples\abb-irb1600\build.py --full
.\examples\abb-irb1600\Start-Demo.cmd
```

The full build regenerates the fixture, gripper, [six illustrative drives](service/BOM.csv), collision geometry, local PhysX scene and playback data. It replaces generated outputs. For optional 30 Hz camera caches, close the viewer and run `.\.venv\Scripts\python.exe -X utf8 examples\abb-irb1600\demo_cache.py`.

The full viewer has Chinese controls. **整机** selects the whole arm, **外壳透视** controls X-ray blending, **高级控制** returns to the manual station and **自动演示** starts replay. The replay is separate from the workcell controller. The optional Modbus TCP simulator binds to loopback only. No physical robot, industrial safety function or hardware PLC is required or supported.

## 中文说明

只看腕部演示时，运行第一节的两条命令即可。也可以直接打开 [10 秒 USD 动画](service/Wrist.usd)。零件为独立建模的教学示意，内部尺寸、分级和耦合方式未经原厂验证。

要使用整机、透视和虚拟 PLC，请按第二节的编号自行获取 ABB 的两份原始压缩包，按表格重命名后放入本目录的 `cad` 文件夹。在仓库根目录执行第二节的三条命令。完整构建会重新生成仿真文件。演示启动后自动循环，空格暂停，X 切换透视。「高级控制」进入独立手动工作站，虚拟 PLC 只使用本机回环地址。请勿将模型参数用于实机调试。
