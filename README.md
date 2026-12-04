# MultiCodex

MultiCodex 在同一个项目里管理多个 ChatGPT 账号。每个账号有独立的凭据、缓存和日志，同一运行模式下的账号共享本地会话。

## 立即开始

下载到本地并解压，进入解压后的目录运行同一条安装命令。

```sh
bash install.sh
```

- 已装 Python 3.9+（含 curses）和 Codex 的用户可以下载源码 ZIP，也可以用 `git clone https://github.com/athelstan189/mcdx.git` 获取源码。 [下载源码 ZIP](https://github.com/athelstan189/mcdx/archive/refs/heads/main.zip)
- Linux x86_64 发行包自带 Codex 和 Python，在 Ubuntu 24.04 构建。 [查看 GitHub 发行包](https://github.com/athelstan189/mcdx/releases)

安装后，打开新终端，在任意项目目录运行 `mcdx`。也可以在当前终端直接运行 `~/.local/bin/mcdx`。请保留安装时使用的目录。

如果希望安装后在当前 Bash 立即使用 `mcdx`，在安装目录运行 `source ./install.sh`。

在 Windows PowerShell 中，先从安装目录运行 `wsl -e bash`，然后在 WSL Bash 中运行 `source ./install.sh`。从源码安装需要在 WSL 内已有 Linux 版 Codex。mcdx 会跳过从 Windows 盘继承的 Codex 启动脚本。 [Codex CLI 安装说明](https://learn.chatgpt.com/docs/codex/cli#get-started-with-codex-cli)

如果旧副本报出 `$'\r': command not found`，在 PowerShell 的项目目录运行 `wsl -e sed -i 's/\r$//' install.sh multicodex.py`，然后再进入 WSL 安装。

首次打开按 Enter，输入本地别名并回车，就会弹出登录方式选择。用方向键选设备码或浏览器登录，再按 Enter。设备码登录需要在 ChatGPT 开启设备码授权。弹窗会显示授权链接、进度和结果。使用 Tab 选中「打开浏览器」「复制链接」或「取消」，再按 Enter 执行。复制链接需要终端支持剪贴板。

管理卡片包含 Accounts 和 Actions 两个面板，快捷键与状态提示在卡片下方。Accounts 显示 Codex 的 5 小时和 7 天用量窗口的剩余百分比。`5h reset` 一列显示距离 5 小时额度重置的时间，并随时间倒计时。用 ↑ / ↓ 选择账号，Enter 直接打开 Codex，尚未登录的账号会先打开登录窗口。按 Tab 切到 Actions，选中 Check status 后按一次 Enter，Accounts 中的额度和重置时间会在后台刷新。缺失的数据以 `—` 显示。窄终端一次显示一个面板。

先在 Accounts 选中账号，再按 Tab 切到 Actions。**Change name** 修改本地别名，**Delete account** 在确认后移除该账号的本地凭据和设置，并保留共享会话。**Quit mcdx** 退出管理界面。

在 **Actions → Session locks** 查看当前运行模式下已保存会话的写锁。列表优先显示你在 Codex 中设置的会话名，选中后下方显示完整会话 ID。按 Enter 查看释放确认，默认是 **Keep lock**。选择 **Stop and release** 会向确认的本机 Codex 进程发送退出信号。同一进程持有的全部会话锁都会计入确认提示，运行中的任务会被中断。持有者无法核实时，可在原终端退出 Codex，再按 `r` 刷新。此功能在 Linux 上可用。

启动管理界面时，mcdx 会在后台检查 GitHub 正式版。发现新版时，卡片下方会提示版本，按 `u` 可以查看、打开或复制发布页链接，更新由你决定。用 `mcdx --version` 查看当前版本。

本机模式也可以用大写 `L` 直接进入浏览器登录弹窗，或用 `mcdx login 账号别名 --browser` 启动命令行登录。通过 SSH 使用远程服务器时，先从浏览器所在电脑建立回调端口转发，例如 `ssh -L 1455:localhost:1455 user@server`，再在该 SSH 会话中启动浏览器登录。Docker 模式的弹窗提供设备码登录。

默认工作目录是启动命令时的目录，也可用 `mcdx --workspace /path/to/project` 指定。

本机版直接读写原版 Codex 的 `~/.codex/sessions/`、`~/.codex/archived_sessions/` 和本地会话数据库。每个账号的凭据、配置、缓存和日志位于 `~/.codex/multicodex/accounts/` 下的专属目录，改名后继续使用同一个目录。旧版 MultiCodex 数据在首次启动时迁入。迁移需要退出仍在运行的旧版窗口。

本机版沿用 Codex 自带的沙箱。管理器的恢复菜单通过本地 App Server 枚举共享会话，再按 ID 在所选账号下打开。内置的 `/resume` 可通过面向 Codex 0.172.0 的 `patches/resume.patch` 放开账号筛选。

Linux 上由 mcdx 启动的 Codex 将 `XDG_CACHE_HOME` 指向安装目录下的 `.cache/`，Docker 模式在其中的 `docker/` 下为每个账号使用独立目录。源码目录的 `.cache/` 已加入 Git 忽略规则。

## Docker 版

已有 Docker Compose 环境的用户可以选择 `mcdx --docker`。维护者或自托管用户可以用 `mcdx build` 构建带有 `/resume` 补丁的镜像。运行需要对应的镜像和 Docker daemon 访问权限。

Docker 版的数据位于 `~/.codex/multicodex/docker/`。它的工作区及会话文件路径按容器环境记录。容器共用会话目录和 Codex 会话写锁。同一项目的两个 Docker 账号通过固定容器路径访问项目。先前默认工作区下的会话，可以回到 MultiCodex 源码目录下的 `workspace/` 打开。

Codex 默认使用 Bubblewrap。若 Docker 宿主限制嵌套沙箱，可显式运行 `MULTICODEX_CONTAINER_SANDBOX=1 mcdx --docker`，由 Docker 提供文件系统隔离并采用 `untrusted` 审批策略。获准执行的命令能访问当前容器挂载的数据。

## 开发与发布

- `mcdx/` 放账号管理器的 Python 代码，根目录的 `multicodex.py` 是启动入口。
- `docker/` 放 Compose 配置和镜像文件。
- `patches/` 放本机版和 Docker 版共用的 Codex 补丁。
- `scripts/` 放编译和打包脚本。

从源码运行需要 Python 3.9+（含 curses）和可执行的 Codex。可在 `codex-runtime/` 放入 Codex 运行时包，开发环境也可使用 `PATH` 中的 `codex`。

```sh
python3 /path/to/mcdx/multicodex.py
```

在目标平台上安装 PyInstaller 后，由维护者生成分发包。Linux 本机版可用 `scripts/build-patched-runtime.sh` 编译带补丁的主程序。该脚本需要 Rust 1.99.1、Codex 0.172.0 源码及运行时，以及对应主机目标的 upstream V8 资产。

```sh
bash scripts/build-patched-runtime.sh /path/to/codex-0.172.0-source /path/to/stock-runtime /path/to/v8-assets
bash scripts/package-release.sh ./codex-runtime /path/to/codex-0.172.0-source
```

压缩包和 SHA-256 校验文件输出到 `dist/`。同一账号可以在多个窗口同时处理不同会话。每条会话由 Codex 的写锁保护，已有窗口在写入时，另一个窗口可以查看历史。要接续同一条会话，退出占用它的窗口，再在另一窗口按 `r` 重试。

本机构建默认将 Cargo 的下载缓存和编译产物存放在 `.cache/mcdx-build/`。显式设置 `CARGO_HOME` 或 `CARGO_TARGET_DIR` 可以指定其他路径。

发布新版前更新 `mcdx/release_update.py` 里的 `VERSION`。将分发包和校验文件上传到 GitHub Release，并使用对应的 `v主版本.次版本.补丁版本` 标签。
