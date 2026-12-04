# 首次发布静态 Demo 到 GitHub Pages

先确定发布哪个版本、目标账号或组织、仓库名、仓库可见性，以及网站可供谁访问。已有授权直接沿用。用户说“沿用原仓库／原网址”时，转到已有仓库更新流程。查询仓库同名、返回 404 或连接器看不到仓库时，先核对身份、拼写和 App 授权范围。发现同名仓库就读取项目标识、默认分支和既有 Pages 配置，以免占用别人的项目。

**仓库可见性和网站访问范围是两个设置。** GitHub Free 通常从公开仓库发布。支持私有源仓库的套餐也可能把 Pages 网站公开。如果用户要求仅限内部访问，先验证组织的 Pages 访问控制及站点的实际访问范围。如果目标源仓库或网站需要公开，而发布授权未确定公开范围，准备好文件清单后再询问这一项。

## 1. 准备独立发布目录

纯 HTML 项目将可直接打开的 `index.html` 放在发布源顶层，带齐相对路径引用的 JS、CSS、图片、音频和下载附件。对于需要构建的前端，按仓库已有锁文件与构建命令生成静态产物，检查项目站点路径（通常为 `/仓库名/`）下的资源与路由。若应用依赖服务器端接口，确认接口已有可访问的部署，且客户端不包含私钥。

使用**新建的空目录**接收经核准的文件或静态构建产物。保留资源层级，排除原项目的 `.git`、`.env`、密钥、依赖目录、内部资料及无关项目。在初始化 Git 之前生成发布清单，保存到目录外。检查目录中每个文件的相对路径与内容、软链接、入口和附件。需要按原样发布已编译静态文件且不使用 Jekyll 时，可在这个目录顶层添加空的 `.nojekyll`。

## 2. 建仓并提交第一版

按本次环境中可用且获准的方式选择一条。两条路径最后都应取得实际仓库地址、默认分支与首个发布提交 SHA。

**已登录的 GitHub CLI。** 将下面变量替换成已核对的值。`visibility_flag` 在公开授权下为 `--public`，使用私有源时改为 `--private`。确认发布目录中没有原项目 Git 元数据，再为这个独立目录创建首次提交。

```sh
release_dir='/absolute/path/to/approved-release'
repo='OWNER/REPO'
visibility_flag='--public'
gh auth status
test -d "$release_dir" && test ! -e "$release_dir/.git" || exit 1
git -C "$release_dir" init -b main
git -C "$release_dir" add -- .
git -C "$release_dir" diff --cached --stat
git -C "$release_dir" ls-files
```

清单与核准范围一致后再执行。此路径由本地提交初始化远端，不添加独立的远端 README 提交。命令中 `--source` 必须指向刚核对的独立目录。

```sh
git -C "$release_dir" commit -m "Publish initial demo"
gh repo create "$repo" "$visibility_flag" --source="$release_dir" --remote=origin --push
gh repo view "$repo" --json nameWithOwner,visibility,defaultBranchRef,url
git -C "$release_dir" rev-parse HEAD
```

若建仓调用超时或推送失败，先查仓库、origin 和远端 HEAD。仓库已创建时，在该仓库续传并验证，避免重复建仓或生成第二段互不关联的历史。

**已授权浏览器 + GitHub 连接器。** 当连接器没有建仓工具时，在已登录浏览器打开 [New repository](https://github.com/new)，选对 Owner、填写 Repository name 和 Visibility，再点击 Create repository。准备通过连接器上传时，需要初始化文件且发布范围允许时，勾选 Add README 创建第一条提交。仓库原本为空时，可用 `github_create_file` 写入一个已核准的 UTF-8 文件，**省略 branch**，等待默认分支出现。再次读取分支 HEAD 后再以它为父提交批量上传。若 GitHub App 仅能访问所选仓库，由有权限的人在 App 安装设置中加入新仓库；无需扩大为所有仓库。对涉及登录、验证码、管理员授权的步骤按会话权限处理。

**仅使用 GitHub 网页上传。** 新空仓可从 Quick setup 的 uploading an existing file 进入，也可在已初始化的分支选择 Add file → Upload files。保留文件夹层级，将入口放到选定的发布源顶层。按网页当前接受的文件数和单文件大小分批，记录各批次路径和提交。如果音频等文件超过网页单文件限制，选择已授权且支持其大小的 Git 方式。全部文件到位后核对远端树，再启用 Pages；已有线上站点优先在工作分支完成并一次合入。

## 3. 在仓库启用 Pages

首次设置在仓库 **Settings → Pages → Build and deployment** 完成。已用 CLI 上传静态产物或连接器发布普通 HTML 时，选择 **Deploy from a branch**，选择已存在且包含发布文件的分支、`/(root)` 或 `/docs`，点击 **Save**。发布目录必须与入口位置相符。若远端维护编译流程，选择 **GitHub Actions**，沿用项目工作流或 GitHub 提供的 Pages 模板，构建并上传产物，随后部署到 `github-pages` 环境。产物顶层直接含 `index.html`，避免多包一层 `dist/`。构建可使用只读源码权限，部署 job 需要 `pages: write` 和 `id-token: write`。

已有授权的 CLI 也可配置分支源。先执行 `gh api "repos/$repo/pages"`；若已经启用并与目标相符，沿用配置。确认仓库、身份和权限均正确且尚未启用时，使用以下首次创建示例。分支与目录按实替换。

```sh
gh api --method POST "repos/$repo/pages" --input - <<'JSON'
{"source":{"branch":"main","path":"/"}}
JSON
gh api "repos/$repo/pages" --jq '{html_url,build_type,source,public}'
```

建仓资格取决于个人账号或组织策略，写入源码需要仓库 Contents 写权限。配置 Pages 需要管理员、维护者或具备管理 Pages 设置的角色。上述 Pages REST 建站接口对细粒度凭证要求 Pages 写和 Administration 写权限。日常向已配置的发布分支追加版本可使用原有内容写权限。遇到管理权限不足，可由已有管理权限的浏览器身份完成一次设置。

## 4. 验证首次上线

按本次发布的 SHA 查询 Actions，匹配 Pages 工作流及目标分支，确认部署 job 已成功。连接器中 `fetch_commit_workflow_runs` 可能只查到拉取请求触发的工作流，可按 `/repos/OWNER/REPO/actions/runs?head_sha=SHA` 查询并检查对应 run 的 jobs。若分支发布没有触发，核对 Pages 源、分支首提交及已验证的推送身份；由工作流使用默认 `GITHUB_TOKEN` 推送的提交不会触发分支式 Pages 构建。

从 Settings → Pages → **Visit site** 或 Pages API 的 `html_url` 取得实际地址。请求稳定首页并验证它能进入目标版本，再核对版本独立入口、核心脚本、图片或音频、至少一条关键用户路径。存在自定义域名时采用 GitHub 返回的站点地址。记录提交、部署 run 与实际验证结果。如 HTTP、浏览器交互或声音无法验证，逐项写明范围。

**官方参考** · [新建仓库](https://docs.github.com/en/repositories/creating-and-managing-repositories/creating-a-new-repository) · [gh repo create](https://cli.github.com/manual/gh_repo_create) · [初始化空 Git 仓库](https://docs.github.com/en/rest/guides/using-the-rest-api-to-interact-with-your-git-database) · [配置 Pages 发布源](https://docs.github.com/en/pages/getting-started-with-github-pages/configuring-a-publishing-source-for-your-github-pages-site) · [Pages REST 接口与权限](https://docs.github.com/en/rest/pages/pages) · [Pages 工作流](https://docs.github.com/en/pages/getting-started-with-github-pages/using-custom-workflows-with-github-pages)。
