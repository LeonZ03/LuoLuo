# 百变机兽之洛洛历险记 · 角色档案

[在线角色档案](https://luoluo.leonz03.dpdns.org/)按猛兽族和机车族分组，目前开放猛虎王人形档案，其余角色用锁形图标标记。星云背景和猛兽族徽记参考 2008 年版[第 18 集《骄兵之计》](https://www.bilibili.com/video/BV1iT4y1K7ki/?p=19&t=1214)，[角色和绝招名称](https://zh.wikipedia.org/wiki/百变机兽之洛洛历险记)沿用原版。

猛虎王人形 H6.2 与独立头雕 H6.1 共用同一组头部网格，均为未绑定骨骼的静态模型。

![人形正面、斜侧与背面](docs/model-review/humanoid-h6/preview.png)

| 模型 | Blender 工程 | GLB | 查看细节 |
| --- | --- | --- | --- |
| 人形全身 | [工程文件](assets/blender/menghu-humanoid-h6.blend) | [全身模型](docs/model-review/humanoid-h6/models/humanoid.glb) | [六视图](docs/model-review/humanoid-h6/views.png) · [肩甲布线](docs/model-review/humanoid-h6/shoulder.png) |
| 独立头雕 | [工程文件](assets/blender/menghu-head-h6.blend) | [头部模型](docs/model-review/head-h6/models/head.glb) | [六视图](docs/model-review/head-h6/views.png) |

## 查看模型

可直接在 Blender 打开工程。浏览器预览需要 Node.js 22.12 或更高版本。Windows 用户可双击 `Start-LuoLuo.cmd` 启动，使用 `Stop-LuoLuo.cmd` 停止服务。

```sh
npm ci
npm run build
```

运行 `npm start` 后打开[本地角色档案](http://127.0.0.1:4173/)。拖动旋转、滚轮或双指缩放，点选头部、手部和尾根查看局部。

构建后双击 `public/index.html` 可以离线查看，另有模型下载和布线工具。选中“肩甲”再点“布线”，可查看细分前的四边形网格。

## 工程结构

- `site/` 是角色档案网页，`tools/` 包含网站构建与验证。见 [Cloudflare Pages 与 GitHub 部署](docs/deployment.md)。
- `assets/blender/` 存放可编辑的全身和头雕。
- `docs/model-review/` 存放 GLB、渲染图和网格检查结果。重建步骤见[人形全身](docs/model-review/humanoid-h6/README.md)与[头雕](docs/model-review/head-h6/README.md)。
- `studies/` 和 `scripts/` 包含预览页面、Blender 建模脚本及验证工具。`docs/references/` 提供预览使用的设定图。

运行 `npm test` 检查模型、离线副本和本地服务。安装 Edge、Chrome 或 Playwright Chromium 后，运行 `npm run test:e2e` 检查桌面和窄屏交互。
