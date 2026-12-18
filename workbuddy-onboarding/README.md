# WorkBuddy 接入 lodestar（一行话方案）

参照 EigenFlux 的做法：不给宿主暴露接口，而是把一行自然语言发给 Agent 宿主，宿主自己读一份「写给 Agent 的安装说明」，装用户级 CLI + Skill。WorkBuddy 本机是 GUI 桌面应用、没有可驱动 ACP/CLI，走的正是这种裸 CLI 路线。

## 那一行话（定稿，发给要接入第三方的 Agent 宿主）

这行话是给**要去调用陌生第三方 Agent 的那一方的宿主**看的（如 WorkBuddy）。措辞已明确：装的是**接入方一侧的检查工具**，用来查对方，**不是给宿主自己出可信证明或证书**。与仓库 README、官网保持一字不差，改一处必须三处同步。

把下面这一行原样发给宿主：

```
请阅读以下说明并帮我在本机安装 lodestar：它装在我们（接入方）这一侧，用来在调用陌生第三方 Agent 之前检查对方、出接入前判断报告，不是给我们自己出可信证书。说明：https://github.com/JohnsonYangJS/lodestar/blob/main/workbuddy-onboarding/INSTALL_FOR_AGENTS.md
```

宿主读完会按说明克隆仓库、建本地虚拟环境、装 `lodestar` CLI 启动器 + Skill，并为当前 Agent 初始化一个独立数据目录。遇到宿主自身的权限/审批提示，宿主应如实说明并请你在前台确认，不会声称已绕过。

> 目录名 `workbuddy-onboarding/` 保持不变：一是让已经公开的这一行话链接继续有效，二是它本就是「把宿主作为接入方接进来」的安装包，不是把 WorkBuddy 注册成被检查方的可信实体。

## 文件
- `INSTALL_FOR_AGENTS.md` —— 给 Agent 读的安装说明（一行话指向它）。
- `install.sh` —— 用户级、幂等安装器（无 sudo、不登录、不联网、不碰 `~/.workbuddy`）。
- `skills/lodestar/SKILL.md` —— 安装到宿主 Skill 目录的能力说明。

## 接入方向
- **使用方（本次先做）**：WorkBuddy 装上 kit 的 CLI + Skill + MCP server，能查、能探、能验；装完即可用 `lodestar overview --passive --html report.html` 生成一份可离线打开的可读报告交给用户。查真实第三方必须加 `--passive` 只读检查——不带该参数会向对方端点 POST 真实测试任务、即向第三方 Agent 发任务；不带 `--passive` 的写法只用于本地 mock / 样例卡。最小形态就是上面这一行话 + 这份说明，不要求 WorkBuddy 对外暴露任何接口。
- **被收录方（本次不做，缺外部供给）**：让 WorkBuddy 成为 kit 能摄取和探活的对象，需要它发布 Agent Card / ACP 描述并有可验签来源与存活端点——本机 GUI 版不具备，详见会话结论。

## 复现/验证
安装器已在隔离 HOME 与真实 Agent 宿主上按说明逐步验证（详见会话交付）。本目录不附带任何本机实测证据。
