# Cloudflare Pages 发布

[角色档案](https://luoluo.leonz03.dpdns.org)采用 Cloudflare Pages 的 [GitHub 集成](https://developers.cloudflare.com/pages/configuration/git-integration/github-integration/)。生产部署配置如下。

| 设置 | 值 |
| --- | --- |
| Pages 项目 | [luoluo](https://luoluo-136.pages.dev/) |
| 仓库 | `LeonZ03/LuoLuo` |
| 生产分支 | `main` |
| 根目录 | 仓库根目录 |
| 框架预设 | None |
| 构建命令 | `npm run build:pages` |
| 输出目录 | `dist` |
| Node.js | 由 `.node-version` 指定 |
| [自定义域名](https://developers.cloudflare.com/pages/configuration/custom-domains/) | `luoluo.leonz03.dpdns.org` |

## GitHub 连接

在 GitHub 的 Cloudflare Workers and Pages 应用中，选定仓库列表须包含 `LeonZ03/LuoLuo`。Pages 能读取公开仓库时，首次构建成功也可能没有后续推送事件。若新提交未出现，先检查该应用的仓库列表和 Pages 的分支控制，再用新提交核验。

## 更新与验证

1. 修改 `site/` 后在项目根目录运行 `npm ci` 和 `npm run test:pages`。运行 `npm run preview` 可打开[本地页面](http://127.0.0.1:4173/)。
2. 更新[人形模型](model-review/humanoid-h6/README.md)后，先运行 `npm run build:pages`，再用 `node tools/check-pages.mjs --posters` 生成同一模型的静态全身、头部、手部与尾根渲染图。重新运行 `npm run test:pages` 并提交模型与预览图。
3. Git 集成启用后，推送到 `main` 即触发构建。核对 Pages 控制台的生产部署状态，再对比 [version.json](https://luoluo.leonz03.dpdns.org/version.json) 的 `revision` 与 `git rev-parse HEAD`，确认正式域名切换到本次提交。

运行 `npm run check:live` 检查正式站点的 HTTPS 首页、提交版本和模型完整性。刚推送时需要等待生产部署完成。

网站使用已导出的 GLB，线上构建无需 Blender 或浏览器。仅发布 `dist/` 内的网页、预览图、GLB 与压缩副本。原工程、建模脚本和离线工具保留在仓库。浏览器优先读取 gzip 文件，缺少解压能力时读取原始 GLB，无法使用 WebGL 时仍可查看四个静态视角。

首页和版本文件每次重新校验，带内容哈希的静态资源可长期缓存。配置见 [构建脚本](../tools/build-pages.mjs)。
