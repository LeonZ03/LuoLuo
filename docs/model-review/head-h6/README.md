# 猛虎王人形头部 H6.1

[Blender 工程](../../../assets/blender/menghu-head-h6.blend) · [静态 GLB](models/head.glb) · [离线预览说明](../../../README.md#查看模型)

头顶为前低后高的双向弧面，最高处稍偏后。头顶中央由 8 × 7 个四边形连接到周围的环线。造型参考[六视图](../../references/head-multiview-20260915/head-study-v3.png)，后脑和底部接口的深度按现有视图推定。[人形全身](../humanoid-h6/README.md)使用同一版头雕。

## 查看模型

在项目根目录执行 `npm ci` 和 `npm run build` 后，用浏览器打开 `public/studies/head-h6/index.html`即可拖动查看，支持滚轮或双指缩放。“正面叠图”将相机转回和定稿对齐的角度，可拖动滑块比较眉沿、眼角和下颌。切换到灰模可检查面罩的折线、镜片和护颊厚度。

同一个 Blender 模型的实际渲染

| 正面 | 斜侧 | 侧面 |
| --- | --- | --- |
| ![正面](renders/front.png) | ![斜侧](renders/three_quarter.png) | ![正交侧面](renders/side.png) |
| ![背面](renders/back.png) | ![后斜侧](renders/back_three_quarter.png) | ![俯视](renders/top.png) |

[接近定稿的侧面角度](renders/reference_side.png) · [仰视](renders/low.png) · [底面](renders/bottom.png) · [灰模](renders/clay.png)

## 结构

- 头盔由眉沿绕至后脑的连续网格构成。护颊单独包覆眼眶外侧，三段虎纹贴合各自的护颊曲面。
- 石墨色眼窝、银色眼框、红色镜片和镜片的切边具有不同的进深。上方拱形鼻甲盖住下方银色面罩，面罩的两道起伏分缝由网格塑形。
- Blender 工程保留控制网格、细分修改器、相机和摄影棚灯光。GLB 只导出头部网格与材质，预览页内嵌同一份 GLB。不同渲染器的高光和发光效果会有差异。

## 重新构建

在项目根目录运行以下命令。第一步使用 Blender 5.3 的后台模式，在空场景中生成 H6.1。可选的 `gpu` 参数适用于支持 OptiX 的机器。

```powershell
node scripts/blender-h6.mjs head export all
node scripts/build-head-h6.mjs
node scripts/verify-head-h6.mjs
```

预览页也可通过项目本地服务的 `/studies/head-h6/index.html` 打开。[几何报告](build-report.json)按零件检查闭合性、退化面与自身相交。相邻装甲件为装配关系，允许相互嵌入。[预览检查](verification.json)核对导出文件、交互和窄屏布局。
