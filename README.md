# 复旦大学光华楼 · Blender 写实建模与渲染

用 Blender 5.3 的 Python API 从零程序化生成的**复旦大学光华楼（Guanghua Twin Towers）**及其前草坪环境：
建筑、幕墙、柱廊、场地、树木、天空和六个机位的相机全部由脚本生成，材质全部是程序化节点，不含任何外部贴图或第三方模型。

![光华楼正面全景](renders/hero_front.png)

## 成果一览

| 机位 | 说明 |
|---|---|
| ![正面全景](renders/hero_front.png) | **正面全景**（`hero_front`）：从北侧大草坪看双塔、连接体与柱廊 |
| ![三分之四视角](renders/three_quarter_golden.png) | **三分之四视角**（`three_quarter`）：黄金时刻的低角度阳光擦亮西立面 |
| ![广场低角度](renders/plaza_low.png) | **广场低角度**（`plaza_low`）：柱廊、金铜柱与塔顶柱廊冠 |
| ![鸟瞰](renders/aerial.png) | **鸟瞰**（`aerial`）：整组建筑、草坪与邯郸路 |
| ![塔顶细部](renders/crown_detail.png) | **塔顶细部**（`crown_detail`）：壁柱柱廊、机房与桅杆 |
| ![北立面图](renders/north_elevation.png) | **北立面图**（`north_elevation`）：正交投影，无透视，可对照照片校核比例 |
| ![黄昏](renders/hero_front_dusk.png) | **黄昏**（`hero_front`，`--profile dusk`）：亮灯的窗与柱廊 |

成品图在 [`renders/`](renders)，可直接打开的场景文件是 [`scenes/guanghua_tower.blend`](scenes/guanghua_tower.blend)。
全部机位（含 `south_elevation`）定义在 `blender/lib/scene_setup.py` 的 `CAMERAS` 列表里。

## 这栋楼：建模依据

光华楼 2005 年复旦百年校庆时落成，由东西两座主楼和东西两座辅楼组成，高 142 m、地上 30 层，
建成时被称为"中国高校第一楼"。东西主楼 1–15 层连通；原规划在两楼之间再搭一条连廊，
但连廊只建了框架——就是连接体顶部那圈敞开的柱子。

模型的外形不是凭印象做的。建模前对多张不同距离拍摄的正面照片做了像素级边缘测量，
再用公开资料（142 m、30 层、1–15 层连通、西辅楼一到五楼）交叉验证，得到一套自洽的竖向分层：

| 部位 | 高度 | 备注 |
|---|---|---|
| 底层柱廊 + 檐部 | 0 – 13.5 m | 圆形石柱，门厅玻璃后退 6 m |
| 两层高窗带 | 13.5 – 27.2 m | 窗间是金铜色附墙圆柱 |
| 标准层 | 28.5 – 124 m | 21 层 × 4.55 m，每面 8 个窗列 |
| 柱廊冠 | 125.7 – 138.7 m | 每面 8 根向上收分的壁柱，玻璃在后 |
| 女儿墙顶 | 142 m | 之上有机房和两根桅杆 |
| 连接体顶 | 67.1 m | 9 层幕墙 + 3 层高的敞开柱廊框架 |
| 翼楼 / 端部楼 | 35.3 m / 30.3 m | 翼楼 4 个标准层，端部楼 3 层 + 玻璃金字塔 |

完整的资料出处、测量方法和**哪些数字是推断**都记录在 [`docs/research.md`](docs/research.md)。
平面进深、南立面、内院等缺少照片依据的部分是合理推断，文档里逐条标明。

## 仓库结构

```
.
├── scenes/guanghua_tower.blend   成品场景（Blender 5.3，已压缩）
├── renders/                      成品渲染图（Cycles，CPU）
├── blender/
│   ├── build_scene.py            主脚本：建场景 → 保存 → 渲染预览
│   ├── render.py                 从 .blend 渲染成品图
│   └── lib/
│       ├── geom.py               几何工具：盒体 / 棱柱 / 圆柱 / 合并构建器 / 盒式 UV
│       ├── mats.py               程序化材质：石材分格、逐窗随机玻璃、幕墙、草坪…
│       ├── building.py           光华楼主体：塔楼、连接体、翼楼、柱廊、台阶
│       ├── site_env.py           场地：草坪、道路、栅栏、树木、路灯、周边楼群
│       └── scene_setup.py        天空、太阳、相机、渲染设置、日/暮/夜照明
└── docs/research.md              调研记录与建模依据
```

所有尺寸都写在 `blender/lib/building.py` 顶部的常量区，改动后重跑脚本即可得到新模型。

## 复现

需要 Blender 5.3.1（5.0 及以上应可运行）。渲染走 CPU，不需要独立显卡。

```bash
# 1) 生成场景并渲染每个机位的低分辨率预览（预览默认写到仓库旁的 ../_scratch/preview）
blender --python blender/build_scene.py

# 2) 渲染全部机位的成品图：每个机位用各自的光照，1920×1080，160 采样，OpenImageDenoise 降噪
blender -b scenes/guanghua_tower.blend --python blender/render.py

# 只渲染部分机位，或统一指定光照（指定后文件名带后缀，如 hero_front_dusk.png）
blender -b scenes/guanghua_tower.blend --python blender/render.py -- --camera hero_front --profile dusk
```

`build_scene.py` 支持的环境变量：

| 变量 | 作用 | 默认 |
|---|---|---|
| `GH_BLEND_PATH` | .blend 输出路径 | `scenes/guanghua_tower.blend` |
| `GH_PREVIEW_DIR` | 预览图目录 | `../_scratch/preview` |
| `GH_PREVIEW_RES` / `GH_PREVIEW_SAMPLES` | 预览分辨率 / 采样数 | `640x360` / `16` |
| `GH_PROFILE` | 照明：`auto`（各机位用自己的）/ `day` / `morning` / `golden` / `dusk` / `night` | `auto` |
| `GH_NO_PREVIEW` | 设为 1 则只建场景不渲染预览 | — |

`render.py` 的参数：`--camera <名称>`（可重复）、`--profile auto|day|morning|golden|dusk|night`、`--samples`、`--res`、`--out`。

各机位的默认光照：`hero_front`、`north_elevation` 用 `day`（北立面在 31°N 永远背光，靠天光）；
`three_quarter` 用 `golden`（傍晚低角度的阳光照亮西立面）；`plaza_low`、`aerial`、`crown_detail`、`south_elevation`
用 `morning`（上午的阳光照亮东立面）。

## 场景说明

- 坐标：+X 向东，+Y 向北（正立面朝北面向草坪和邯郸路），+Z 向上，单位米
- 标高：柱廊地面为 0，草坪为 −2.6 m，女儿墙顶 142 m
- 集合：`Guanghua Tower`（建筑）、`Site`（场地）、`Vegetation`（树木路灯）、`Lighting and Cameras`
- 材质特点：塔楼窗玻璃带"格心"UV——每扇窗一个随机编号，驱动房间明暗、百叶和夜间亮灯；
  石材用盒式 UV 投影做出 1.6 × 2.2 m 的面板分格
- 渲染：Cycles / CPU，AgX 视图变换，物理天空模型 + 太阳光
- 曝光不是手调的：脚本先在 5 km 高空用一块白色朗伯板测出天空的水平辐照度，再按晴天"直射 / 散射"比
  （太阳高度 32° 时约 7.5）定太阳灯强度，按天空应落在显示曲线上的位置定曝光，所以 `day / golden / dusk / night`
  四套照明彼此一致（见 `scene_setup.measure_sky` 和 `PROFILES`）

## 已知简化

- 未建室内、地下层和设备层内部
- 树木、路灯、周边楼群为示意性低模
- 塔楼进深、南立面、端部楼向南延伸的长度等为推断值

## 许可

- 代码（`blender/`）：[MIT](LICENSE)
- 渲染图与 `.blend` 场景：[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)，署名 Zhu-Zirui
- 参考照片版权归各自作者，仓库不分发原图，出处见 `docs/research.md`

---

*English: a procedural Blender 5.3 reconstruction of Fudan University's Guanghua Twin Towers —
scripted with bpy, procedural materials only, rendered with Cycles. Rebuild with
`blender --python blender/build_scene.py`. Research notes and measurements: `docs/research.md`.*
