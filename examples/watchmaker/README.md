# Watchmaker S3：ShapeRelay 原生 OpenUSD / OVRTX 机械表示例

[English reproduction guide](README.en.md) · [真实实测](BENCHMARKS.md) · [来源与许可](NOTICE.md)

![本项目实际4K原生渲染F60，等比例降为README预览](evidence/native-F60-preview.jpg)

这是对 NVIDIA Research Nanolize 的 Watchmaker S3 精密机芯镜头的独立程序化重建：**5 秒／24fps／120 帧**，不是原作品15秒电影。原生USD几何、程序化材质、毫米级部件与源驱动机械动画，真实 ShapeRelay/Sculta 0.4.7 建模四种车削资产、五个装配实例，另73组复杂部件用项目原生USD扩展重建。没有 Blender/Cycles 运行时、没有导入预制DCC网格、没有官方图片贴图或音频。

相同几何、材料、动画和摄影机，OVRTX **offline PathTracing**，目标64spp、每迭代8、8+4反弹。1080p与原生3840×2160仅改RenderProduct分辨率，不做1080p放大。自主GPU实测：5090 Laptop，1080p warm 3.4517秒/帧、完整GPU守门444.634秒；4K warm 13.6966秒/帧，守门实际观察合计至少1755.705秒，120真实不同解码帧、独立验证恢复断点，未从零重渲。这里不做与官方Cycles/H100的等画质速度宣传。具体原始口径与中断计时边界见[BENCHMARKS.md](BENCHMARKS.md)。

## 复现（Windows）

1. 按 ShapeRelay [安装指南](../../INSTALL.md) 安装其正常 Sculta、OVStage、OVRTX 环境；CPU作者环境准备 `requirements.txt`。原源代码另行从[Nanolize固定commit](https://github.com/NVlabs/nanolize/tree/069c75e3cdf15ff0638cf0b319ef4e1b5efcc05a) 稀疏检出 `upstream-manifest.json` 中的8个源/license文件（完整命令在[英文复现指南](README.en.md)），不需要官方封面、视频、音频。`prepare_upstream.py` 逐SHA校验，任何原始数据不符停止。
2. 在新的本地示例目录执行 `Build.ps1 -UpstreamPath <pinned checkout> -ShapeRelayRoot <your installed checkout> -Python <your CPU Python>`，实际 CPU stock Sculta、复杂原生 mesh、动画、MDL、摄影机、USD layer and dependency seal；生成新1080p及4K独立入口，无需GPU。发布候选已经重新执行完整CPU入口，79 mesh / 725594顶点 / 537492面 / 63材质 / 13依赖零缺失，两个根SHA均与历史实跑一致。
3. 进入真实GPU前用 `src/render/watchmaker_film.py --check-only` 做 stock broker 协议验证；该模式不生成实际图片。按英文指南用 `guard_watchmaker.py` 选择一张GPU先渲1–3帧，人工视觉及资源验收后再完成余帧。每帧原生HDR和LDR、收敛/源时钟、SHA均记录，并绑定解析后的全部USD/材质/资产相对路径和实际字节SHA指纹；运行中不得改依赖，只root相同不能混版。默认lease按用户，跨用户需共同指定同一个lease-dir。断点使用 `resume_checkpoint.py` 仅回收有实际耐久回执的帧，不重渲已经验证内容；如原lease失效，只有匹配旧进程不存在时 `release_stale_lease.py` 才保留后释放旧标记，不终止进程。
4. 完整帧由 `finish_watchmaker.py` 逐SHA核验，按真实源时钟编码5秒无声H.264并实解验证。原实测AgX使用单独合法获得的OpenColorIO配置，本repo不包含由其生成的LUT；`src/bake_watchmaker_agx.py --config <legitimate path>` 本地生成，或明确选择不同的raw LDR预览输出。复用grade仅在完整依赖、实际LUT SHA及其校验bake回执的OCIO config SHA完全一致时允许；历史root-only回执不得跨重建混用。母版不缩放，不合成或插帧。

请按[英文复现指南](README.en.md)完整命令执行，并保留独立本地版本；新的输出目录不得覆盖历史。所有上游源码、运行库、生成USD/GLB、原始帧、音频、官方cover、电影和LUT均不提交。README预览是本项目实际原生4K HDR分级成片的F60画面，不是原官方封面。Apache-2.0 上游来源和改动说明见[NOTICE](NOTICE.md)及[原许可全文](UPSTREAM-LICENSE.txt)；ShapeRelay原有全局许可状态未修改。