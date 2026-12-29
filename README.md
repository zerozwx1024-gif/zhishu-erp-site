# 指数 ERP

面向小型企业的 ERP 与亚马逊商品上架辅助系统。

## 技术栈

- 前端：Vue 3、Vite、Element Plus、Vue Router、Pinia、Axios
- 主后端：Django 5、Django REST Framework、MySQL 8.0
- 在线业务服务：Python 3.13、openpyxl、requests、PyMySQL
- 测试与质量：Django TestCase、Vitest、ESLint、GitHub Actions

## 主要能力

- 组织、部门、员工、角色和账号管理
- 基于角色的服务端功能权限
- 登录限流、自动锁定、Token 撤销和审计日志
- 亚马逊 Excel/XLSM 批量导入与错误回显
- 样本 ASIN 抓取、手工样本、Listing 缓存
- AI Listing 异步任务、候选选择、冲突检测和配额
- AI 配置（生成 Listing、审核 Listing）、Prompt 预览、违禁词与违禁品牌
- 生成与审核模型独立保存，支持 DeepSeek、ChatGPT 及自定义 OpenAI 兼容 Base URL
- 系统配置支持 Mihomo 代理订阅、代理组与代理节点管理

## 目录

```text
zhishu-ERP/
├─ backend/
│  ├─ config/             Django 配置
│  ├─ core/               账号、权限、组织、审计
│  └─ services/amazon/    导入、抓取、AI 与后台任务
├─ frontend/              Vue 前端
├─ .github/workflows/     CI
└─ docker-compose.yml     容器化部署
```

在线业务代码不再位于 `frontend/src`。浏览器只访问 `/api` 和 `/api/online`，
由开发代理或 Nginx 转发到内部服务。

## 本地启动

Windows 下可直接双击 `start-all.cmd`，或执行：

```powershell
.\start-all.ps1
```

该脚本会执行迁移，并幂等启动 Django、Vite、在线 HTTP 服务、审计 Outbox 投递进程、
样本抓取工作进程和 AI 工作进程。已在运行的端口不会重复启动。

如果数据库位于云服务器的 Docker 中，使用开发入口：

```powershell
.\start-dev.ps1
```

首次运行会询问云服务器公网 IP 和 SSH 用户，并把非敏感参数保存到被 Git 忽略的
`.tunnel.env`。随后脚本在单独窗口建立 SSH 隧道，要求输入服务器 SSH 密码；密码不会
保存。隧道端口与 `backend/.env` 的 `DB_PORT` 保持一致，隧道就绪后自动执行迁移并启动
全部开发进程。后续重复执行同一条 `.\start-dev.ps1` 即可。

如果数据库配置为直连远端地址，`start-dev.ps1` 会自动跳过 SSH 隧道。

### 1. 配置环境

复制 `backend/.env.example` 为 `backend/.env`，至少修改：

```dotenv
DJANGO_SECRET_KEY=<长随机字符串>
PASSWORD_ENCRYPTION_KEY=<独立且长期固定的随机字符串>
DB_PASSWORD=<数据库密码>
AI_API_KEY=<需要 AI 功能时填写>
```

生产环境必须保持 `DJANGO_DEBUG=False`，并配置正式域名：

```dotenv
DJANGO_ALLOWED_HOSTS=erp.example.com
CORS_ALLOWED_ORIGINS=https://erp.example.com
APP_ENVIRONMENT=production
TRUST_PROXY_HEADERS=True
```

### 2. 创建 Python 环境

```powershell
cd D:\Code\python\zhishu-ERP\backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python manage.py migrate
```

已有数据库也需要先执行迁移。在线服务表结构、审计表和权限数据均由迁移创建。

### 3. 创建首个超级管理员

```powershell
python manage.py create_erp_superadmin --username admin
```

账号首次登录后会强制进入修改密码页面。

### 4. 启动主后端

```powershell
python manage.py runserver 127.0.0.1:8000
```

健康检查：`http://127.0.0.1:8000/api/health/`

### 5. 启动在线业务服务

```powershell
.\services\amazon\start_amazon_import_service.ps1
```

脚本使用项目虚拟环境，也可以设置 `ERP_PYTHON` 指定 Python 路径。服务默认监听
`127.0.0.1:8003`，并分别启动样本抓取工作进程和 AI Listing 工作进程。HTTP 服务默认
不执行 AI 任务，避免开发时误触发外部调用。

导入完成后会自动按以下规则创建任务：

- `导入状态=可导入` 且 `AI写listing=开`。
- 样本来源为 `样本ASIN处抓取`：抓取任务成功后自动创建 AI Listing 任务。
- 样本来源为 `直接提供样本数据`：导入时立即创建 AI Listing 任务。
- 已存在当前版本任务时不会重复创建。

Linux 环境可分别启动：

```bash
python services/amazon/amazon_import_service.py
python services/amazon/amazon_listing_worker.py
python services/amazon/amazon_ai_worker.py
```

### 6. 启动前端

```powershell
cd D:\Code\python\zhishu-ERP\frontend
npm install
npm run dev
```

前端地址：`http://127.0.0.1:5173`。

## 权限

角色权限在“组织管理 → 角色管理”中分配。权限点包括：

- 组织和部门查看、管理
- 用户、角色、账号查看和管理
- 账号密码重置
- 在线表查看、管理和 AI 生成
- AI 配置管理
- 审计日志查看

角色编辑采用左侧导航分组：先控制页面是否显示，再配置该页面的管理操作。
勾选管理权限会自动补齐对应查看权限，父级导航由子页面权限自动显示。

权限分为三层：

- 页面访问：控制左侧导航和路由能否进入。
- 页面操作：新建、修改、删除、密码重置、在线导入、业务修改和 AI 生成。
- 特殊列：账号/用户联系方式、最后登录 IP、竞品样本、Prompt 和 Listing 结果。

新增和修改权限不会隐式包含其他操作权限；页面访问权限由后端自动补齐。特殊列权限
只控制数据的可见性，会同时从 API 响应中移除对应字段，而不是只在前端隐藏。

前端菜单和按钮只是体验层，后端 API 始终执行权限校验。普通账号不能提升自己的
超级管理员状态，也不能删除最后一个启用的超级管理员。

## 密码策略

登录校验使用 Django 的单向密码哈希，不依赖可逆明文。为支持管理员在授权范围内向账号
使用人交付密码，账号同时保存一份 Fernet 加密的 `password_ciphertext`。密文密钥取
`PASSWORD_ENCRYPTION_KEY`；未配置时回退到 `DJANGO_SECRET_KEY`。生产环境应在产生
密码密文前配置独立且长期稳定的 `PASSWORD_ENCRYPTION_KEY`，之后不能随意更换，否则已有
密文将无法解密。历史账号若尚未启用密码查看，需要由管理员重新设置密码后才能查看。

明文查看由 `account.reveal_password` 权限单独控制，前端隐藏不是数据边界；后端只在
通过权限校验后解密，普通管理员不能查看超级管理员密码。响应禁止缓存，并记录
`password_reveal` 审计事件（成功和解密失败均记录）。没有该权限的接口响应不会包含
密文或明文。

管理员仍可重置密码并一次性获得临时密码；用户使用临时密码登录后必须设置新密码。
退出登录、密码修改和密码重置都会使旧 Token 失效。

登录同时受账号锁定、账号/IP 组合限流和 IP 限流保护，限流参数见
`backend/.env.example` 中的 `LOGIN_*` 配置。

## AI 配额

`AI_MONTHLY_LIMIT_PER_ACCOUNT` 控制单账号每月可触发的 AI 生成次数。客户端不能提交
任意 Prompt，服务端根据商品与受控 Prompt 模板生成请求。每次触发都会写入审计日志。
`AI_ALLOWED_MODELS` 控制允许使用的模型列表，`AI_LISTING_WORKERS_ENABLED` 仅保留给
单进程调试；标准部署应使用独立的 AI 工作进程。

Listing 生成任务成功后，后台会自动为该次生成的两个候选各创建一次审核任务。
审核 Worker 使用“审核 Listing”独立的模型、Base URL、Key、Prompt 和两个可编辑数据源。
运营人员人工选择或微调候选不会重新领取审核任务；只有重新生成 Listing 才会再次审核。

## 翻译

样本和候选 Listing 翻译由在线服务通过 `freetrans-py` 代理调用免费翻译服务。浏览器只访问
本站 `/api/online/translate/`，不会直接连接第三方翻译接口。该接口无正式 SLA 和可用性
保证，接口提供方变更或限流时，业务会提示翻译暂时不可用。翻译结果按文本哈希持久化缓存，
减少重复请求。翻译时文本仍会由服务端发送给翻译服务提供方，请按数据敏感级别使用。

接口为 `POST /api/online/translate/`，请求体为
`{"texts": ["English title", "English bullet"]}`，调用者需要
`online.field.sample` 权限，响应按原顺序返回 `translations` 数组。

## 代理配置

“系统配置 → 代理配置”使用独立权限 `proxy.manage`，可保存 Clash/Mihomo 订阅链接，
并展示当前代理组、选中节点、节点状态与延迟。完整订阅链接只在提交时发送到后端，
保存后页面仅显示订阅域名。

服务器上的 `zhishu-mihomo.service` 以 `zhishu` 用户运行，混合代理只监听
`127.0.0.1:7897`，控制接口只监听 `127.0.0.1:9090`。保存订阅后，在线服务会原子替换
Mihomo 配置并通过本机控制接口热重载；加载失败会恢复旧配置。freetrans 通过
`FREE_TRANSLATE_PROXY_URL=http://127.0.0.1:7897` 使用该代理。

## 数据边界

指数 ERP 按单组织部署。组织树用于内部架构管理，拥有全局业务查看权限的账号可以查看
全部业务数据，不提供多个独立组织之间的数据隔离。

## 测试与构建

```powershell
cd backend
.\.venv\Scripts\python.exe manage.py test

cd ..\frontend
npm run lint
npm run test
npm run build
npm audit --omit=dev --audit-level=high
```

独立部署时还需常驻运行审计 Outbox 投递进程：

```bash
python backend/manage.py run_audit_relay
```

## Docker Compose

准备根目录 `.env`，至少设置：

```dotenv
DJANGO_SECRET_KEY=<长随机字符串>
PASSWORD_ENCRYPTION_KEY=<独立且长期固定的随机字符串>
DB_PASSWORD=<数据库密码>
MYSQL_ROOT_PASSWORD=<MySQL root 密码>
AI_API_KEY=<可选>
```

启动：

```bash
docker compose up --build -d
```

访问：`http://localhost:8080`

首次部署可执行：

```bash
docker compose run --rm backend python manage.py create_erp_superadmin --username admin
```

容器由 Nginx 统一提供前端、`/api` 和 `/api/online`，在线服务不直接暴露到公网。

## 运行与维护

- 数据库结构变更必须通过 Django migration 提交。
- 在线服务启动前必须确保 `manage.py migrate` 已完成。
- 生产环境必须通过 HTTPS 反向代理访问，并保持 `DJANGO_DEBUG=False`。
- 审计日志为只追加数据，建议定期备份并按保留策略归档。
- 亚马逊抓取依赖第三方页面结构，失败时应使用手工样本数据兜底。

## 源码与 GitHub Pages 发布

本仓库是唯一源码源，并同时保存 GitHub Pages 构建产物：

```powershell
.\deploy\publish-pages.ps1 -Message "deploy: update frontend"
```

脚本会从 `frontend/` 重新构建，更新根目录静态产物并推送到当前仓库。
生产构建地址由 `frontend/.env.production` 配置。

## MySQL 与 Redis 配置

根目录 `.env.example` 同时包含 MySQL、Redis、Django 和任务服务配置。
启用 Redis ACL 认证时：

```bash
cp .env.example .env
cp redis-auth.conf.example redis-auth.conf
# 将 .env 的 REDIS_PASSWORD 与 redis-auth.conf 中的密码改为同一个强密码

docker compose \
  -f docker-compose.yml \
  -f docker-compose.redis.yml \
  up --build -d
```

直接使用 systemd 部署时，以 `backend/.env.example` 为模板创建
`backend/.env`。真实 `.env`、`redis-auth.conf` 和
`backend/.env.*` 均不会提交到 Git。
