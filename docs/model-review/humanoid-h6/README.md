# 猛虎王人形全身 H6.2

[离线预览说明](../../../README.md#查看模型) · [Blender 工程](../../../assets/blender/menghu-humanoid-h6.blend) · [静态 GLB](models/humanoid.glb) · [六视图](views.png)

![同一模型的正面、斜侧和背面](preview.png)

## 原片对照

主要对照《百变机兽之洛洛历险记》[第 18 集《骄兵之计》20 分 14 秒至 20 分 35 秒](https://www.bilibili.com/video/BV1iT4y1K7ki/?p=19&t=1214)。重点检查了摊手、握剑齿和出招前的胸像。

- [手部特写](renders/hand.png)中，三根主指与拇指对握。紫色指垫沿指节分段，银色护弓外侧保留两长两短四枚剑齿。原先并排的护圈和多余横杆已经移除。站姿下的握持角度与出招时不同。
- [胸像](renders/bust.png)补上了领口的橙色弧边，移除胸前多余的紫色方块、肘边外露的小轴和背面悬空的铆钉。橙漆保留小块明亮高光，绿色肩甲与紫色胸板的反光更柔和。
- [尾根特写](renders/mount.png)可见收口的背甲、深色关节和沿尾巴出射方向的银色套环。原片这段没有拍清背部接口。尾根的位置参考项目人形设定图，内部连接方式按当前模型推定。

## 造型与布线

- 头盔顶部呈前低后高的弧面，头部中心在身体中轴前方 0.12 个 Blender 单位。
- 绿色肩甲每侧有 1,082 个四边形。前后两片曲面在顶部相连，纵脊、低一阶的外侧甲面和内壁沿同一组四边形环线延伸，给上臂留出拱形开口。
- 背部炮管高出头盔。尾巴从背部自然下垂，向角色左侧弯出，尾尖上翘。尾巴的摆向和卷曲幅度根据站姿选定。
- 预览页点“肩甲”可单独旋转甲壳。选择“布线”会显示直接从 Blender 导出的细分前四边形。切回“原色”查看细分效果，选择“全身”返回整机。

![肩甲正面、斜侧、侧面、下方开口及四边形布线](shoulder.png)

## 查看与编辑

执行 `npm ci` 和 `npm run build` 后，在本地打开 `public/index.html`即可拖动旋转，滚轮或双指缩放。鼠标右键拖动可平移。选择头雕、胸甲、手部、尾根或腿足可直接看细节。“正面叠图”会把镜头调回正面，滑动调节原图透明度。预览页内嵌完整 GLB，打开时无需联网。浏览器和 Blender 的灯光不同，高光会有所差异。

工程沿用[独立 H6.1 头雕](../head-h6/README.md)的 21 件网格。头雕已随工程保存。大纲视图中的 `MH6_Root` 是整机根节点，`MH6_Head` 控制头部。左右肩甲与上臂分别分组。前臂和手掌跟随上臂，小腿和脚掌跟随大腿。22 个分组保留各自的旋转中心，方便在 Blender 内调整姿态。模型没有骨骼、动作片段或变形机构。改变姿势时需检查相邻装甲是否碰撞。

## 造型依据

以[正面定稿](../../references/approved/人形/exec-e622bdaa-9929-4039-b35c-80dc80e1b7d5.png)确定肩宽、胸甲开口、胯膝高度和脚掌外轮廓。侧面厚度、背部装甲和接地面参考[人形设定图](../../references/approved/humanoid-preview-decoded.png)。

- 肩甲主体采用连续曲面，中央保留纵向凹槽。每侧三片橙色翼片都有独立厚度。橙色胸甲向下弯成 U 形，包住紫色胸板和浮雕纹章。
- 黑色虎纹根据护臂和护胫表面塑形。手指分节，三趾脚掌从脚背延伸到趾缝。每脚有三枚前足垫和一枚后跟垫。
- 不同定稿的背饰比例和尾巴位置有差异。整机各视角共用同一份几何，背部装饰在正面也会露出一段。

## 高清渲染

[正面](renders/front.png) · [斜侧](renders/three_quarter.png) · [侧面](renders/side.png) · [后斜侧](renders/rear_quarter.png) · [背面](renders/back.png) · [俯视](renders/top.png) · [仰视](renders/low.png) · [足底](renders/bottom.png) · [胸像](renders/bust.png) · [灰模](renders/clay.png)

## 重建与检查

项目根目录下的启动脚本在后台运行 Blender。已在 Blender 5.3 验证。脚本优先使用环境变量 `BLENDER_EXE` 指定的安装路径，再查找本机安装位置和系统路径。配置、扩展和渲染缓存仅在子进程中重定向到项目的 `.runtime/full-h6/`。日常使用的 Blender 配置不受影响。

```powershell
node scripts/blender-h6.mjs humanoid export all
node scripts/blender-h6.mjs humanoid check
node scripts/build-humanoid-h6.mjs
node scripts/verify-humanoid-h6.mjs
```

第一条命令会从独立头雕和建模脚本重新生成整机及全部渲染，覆盖同名输出。手工改过的工程请另存后再运行。支持 OptiX 时可以在 `export` 前加 `gpu`。只想检查现有工程可从第二条命令开始。

[几何报告](build-report.json)逐件检查网格是否闭合、有无退化面和自相交。相邻零件在装配处允许互相嵌入。[装配检查](assembly.json)回读保存的工程，验证所有零件与躯干连通、八个足垫共面、肩甲开口和四边形布线，手指握持、剑齿与护弓连接、尾根接合以及尾部与四肢的间隙。检查时会生成展示用的 [肩甲控制网格](shoulder-cage.json)。[预览检查](verification.json)核对 GLB、离线副本、头部及四肢层级、桌面和窄屏交互。
