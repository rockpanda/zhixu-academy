知序学堂 __VERSION__ · Windows x64 离线部署
提交 __COMMIT__

请完整解压至独立目录，在 Docker Desktop 中使用 Linux 容器。建议先在测试机演练。
应用、转码和通知镜像随包提供，服务器不需要 Python 或 Node.js。

已有站点请用 02、03
1. 保持旧容器可识别，不要执行 docker compose down。确认数据库、密钥和配置有可恢复备份。
2. 双击 02-check-upgrade.bat，拖入旧版包含 compose.yaml 和 data 的文件夹，按回车。
   支持 v0.4.14、v0.4.20-rc.3 和当前版本重试，限默认项目、内置 PostgreSQL 16 及本地 data。
   预检会加载本地镜像，但不会停止旧站或写入旧数据。出现错误请先核对路径。
3. 在维护窗口运行 03-upgrade.bat，选择同一目录。确认预检结果后输入 Y。
   只在原目录更新部署文件，不搬迁课程或数据库。已有 .env 保持原样。旧版无 .env 且实际监听
   0.0.0.0:8765 时，确认后会生成 .env 保留原地址。旧部署文件存入 upgrade-history。
   从 v0.4.14 升级会轮换内置数据库密码。切勿删除 data 下的 .secrets。
4. 升级后仍在原目录管理站点。以后请用原目录内新版 04-start.bat，不要再运行旧安装脚本。
   核对容器版本、原账号、课程播放和历史学习记录。回退需恢复配套的升级前数据库、密钥和配置，
   upgrade-history 只有部署文件，不是数据备份。

新站点请用 01
双击 01-install.bat，确认新建后输入 Y。已有 data 或同名容器时会停止安装。
默认地址 http://127.0.0.1:8765/ 。管理员账号 admin，首次登录密码在
runtime\data\initial-passwords\admin.txt，首次登录后请立即改密。

平时启动、修改配置请用 04
编辑实际站点中与 compose.yaml 同级的 .env，保存后双击 04-start.bat。旧站未配置 .env 时
可复制 env.example 为 .env。不要保存成 .env.txt。查看窗口输出的实际绑定端口。
局域网按需设置 ACADEMY_HOST=0.0.0.0 和 ACADEMY_PORT=8765，限制可信网段访问。
启用微信学习提醒可设置 ACADEMY_WECHAT_NOTICES=1，用户在个人设置中连接。
如果 Windows 提示执行策略阻止，请联系本机管理员按组织策略审核脚本，不要关闭系统防护。
