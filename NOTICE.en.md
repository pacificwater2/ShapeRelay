# Third-party notices

[简体中文](NOTICE.md) · [Project home](README.en.md)

ShapeRelay is an independent project. References to ABB, NVIDIA, Blender and Sculta identify products and examples. No endorsement is implied.

- [Sculta](https://github.com/wrong-nebula/sculta/releases/tag/v0.4.7) is installed separately by the setup script. The repository contains no Sculta executables.
- [OpenUSD](https://github.com/PixarAnimationStudios/OpenUSD), [OVStage](https://github.com/NVIDIA-Omniverse/ovstage), [OVRTX](https://github.com/NVIDIA-Omniverse/ovrtx), [OVPhysX](https://nvidia-omniverse.github.io/PhysX/ovphysx/latest/ovphysx_overview.html), [OVUI](https://github.com/NVIDIA-Omniverse/ovui) and other installed packages retain their own terms. NVIDIA runtime binaries are not included.
- The [robot support files](examples/abb-irb1600/source/) are from ROS-Industrial's [abb_irb1600_support](https://github.com/ros-industrial/abb/tree/45f4769d826cf3ac62a65495f2db67b78b0c81df/abb_irb1600_support). See the included [Apache 2.0 license](examples/abb-irb1600/source/LICENSE) and [author credits](examples/abb-irb1600/source/package.xml). The Xacro file is used as a reference for validation. The ROS mesh files are not bundled.
- The ABB CAD archives, extracted solids, derived full workcell meshes and frame caches are excluded. Obtain source CAD separately and observe the supplier's terms. The standalone wrist is an illustrative Sculta model created for this example.

No general license has been selected for the original ShapeRelay code yet.

- The Watchmaker S3 example is an independent adaptation of NVIDIA Research Nanolize, pinned Apache-2.0 `code2video-watchmaker` commit `069c75e3cdf15ff0638cf0b319ef4e1b5efcc05a`. No upstream source, original images/film/audio, external OCIO config/LUT or runtime binaries are bundled. See [example provenance and changes](examples/watchmaker/NOTICE.md) and the [full upstream license](examples/watchmaker/UPSTREAM-LICENSE.txt). This does not select or change a repository-wide license.
