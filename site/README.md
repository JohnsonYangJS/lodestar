# lodestar 官网源码

本目录是 lodestar 官网的静态站点源码，对应线上页面：<https://xagent.cc/lodestar/>

文件：

- `index.html` — 页面结构
- `styles.css` — 样式
- `app.js` — 首屏一句话的复制交互
- `favicon.svg` — 站点图标

所有资源均使用相对路径（如 `./styles.css`、`./app.js`、`./favicon.svg`），可直接挂在任意子路径下，不依赖站点根目录。

页面内容以「接入方一侧的接入前检查工具」为定位：首屏是可一键复制的一句话安装说明，正文包含报告字段样例、真实现状（一次 2026-12-16 只读试点的记录，非对任何公司的评价）与信任边界。真实现状的完整记录在仓库 [`docs/third-party-findings.md`](../docs/third-party-findings.md)；一句话安装说明在 [`workbuddy-onboarding/INSTALL_FOR_AGENTS.md`](../workbuddy-onboarding/INSTALL_FOR_AGENTS.md)。

研究预览：页面结论不构成安全背书，也不替使用者做接入决策。
