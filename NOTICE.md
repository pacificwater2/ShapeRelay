# 第三方来源与许可

[English](NOTICE.en.md) · [项目首页](README.md)

ShapeRelay 是独立项目。文中引用 ABB、NVIDIA、Blender 与 Sculta 的名称，用于说明产品和示例，不代表上述厂商或项目提供背书。

- 安装脚本单独下载 [Sculta 0.4.7](https://github.com/wrong-nebula/sculta/releases/tag/v0.4.7)。仓库没有打包 Sculta 可执行文件。
- [OpenUSD](https://github.com/PixarAnimationStudios/OpenUSD)、[OVStage](https://github.com/NVIDIA-Omniverse/ovstage)、[OVRTX](https://github.com/NVIDIA-Omniverse/ovrtx)、[OVPhysX](https://nvidia-omniverse.github.io/PhysX/ovphysx/latest/ovphysx_overview.html)、[OVUI](https://github.com/NVIDIA-Omniverse/ovui) 及其他依赖各自适用原有条款。仓库不含 NVIDIA 运行库。
- [机器人参考文件](examples/abb-irb1600/source/)来自 ROS-Industrial 的 [abb_irb1600_support](https://github.com/ros-industrial/abb/tree/45f4769d826cf3ac62a65495f2db67b78b0c81df/abb_irb1600_support)，保留[原许可证](examples/abb-irb1600/source/LICENSE)和[作者信息](examples/abb-irb1600/source/package.xml)。Xacro 用于交叉验证关节坐标，未打包 ROS 网格。
- 仓库不含 ABB CAD 压缩包、拆分出的实体、由原厂 CAD 生成的整机网格或渲染缓存。请另行取得 CAD 并遵守供应商条款。独立腕部是为示例自行创建的 Sculta 示意模型。

ShapeRelay 原创代码暂未指定通用许可证。

- Watchmaker S3 示例是独立改编，来源是 NVIDIA Research Nanolize 的固定公开 Apache-2.0 `code2video-watchmaker` 源（commit `069c75e3cdf15ff0638cf0b319ef4e1b5efcc05a`）。不内置上游源码、官方图像/视频/音频、外部OCIO配置/LUT或SDK二进制。上游许可全文、来源及改动说明见 [Watchmaker NOTICE](examples/watchmaker/NOTICE.md) 与 [UPSTREAM-LICENSE](examples/watchmaker/UPSTREAM-LICENSE.txt)。此示例不改变ShapeRelay整体许可状态。
