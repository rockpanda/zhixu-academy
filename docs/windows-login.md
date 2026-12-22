# Windows Server 2022 本地账号登录

此功能默认关闭。学堂保留原密码和已启用的钉钉入口。文件服务器的 IIS 验证本机账号，学堂根据管理员核对过的 Windows 用户 SID 找到启用中的普通用户。仅导入同名用户不会建立登录绑定。不要填写任何员工的 Windows 密码。

## 部署条件

- 学堂与 IIS 使用两个独立的 HTTPS 主机名，两个站点的证书均应受到访问端信任。员工浏览器能打开两个站点，文件服务器能通过 HTTPS 访问学堂。请勿在公网暴露此 IIS 应用。
- 在学堂反向代理上保留 Host 与 Authorization 请求头，只允许文件服务器通过 HTTPS 向 `/auth/windows/attest` 发起 POST，关闭认证路径的查询串及请求头日志。禁止绕过代理直连应用端口。将学堂环境变量 `ACADEMY_PUBLIC_ORIGIN` 设为员工实际使用的 HTTPS 地址，例如 `https://academy.example.org`，再重建应用容器。
- 先在测试站验证。保留一个可用的学堂管理员密码，避免配置错误影响管理。Windows 登录不开放给管理角色。

## 配置文件服务器

1. 在文件服务器上使用独立的 IIS 站点、专用应用池（.NET CLR v4.0，集成模式）、.NET Framework 4.8、ASP.NET 4.x 和 Windows 身份验证组件。站点目录只放随包的 `iis/Login.ashx` 和 `iis/Web.config`。启用 HTTPS，要求 SSL。在 IIS 身份验证中关闭匿名和基本身份验证，打开 Windows 身份验证。参考微软的 [IIS Windows 身份验证说明](https://learn.microsoft.com/en-us/iis/configuration/system.webserver/security/authentication/windowsauthentication/)。
2. 修改 Web.config 中的 AcademyOrigin，使其与学堂公开地址一致，不带末尾斜杠。AcademyKeyFile 指向站点目录之外的绝对路径。使用密码管理器生成独立的 64 位随机字母数字串，按 ASCII 文本写入此文件和学堂数据目录的 `.secrets/windows-bridge`。分别只允许应用池身份、学堂服务账号和受信管理员读取对应文件。不要提交、上传、打印或复用此密钥。
3. 通过已核实的账户资料逐人确认本机用户 SID 与学堂账号。只允许本机普通用户。重建同名 Windows 用户会更换 SID，需重新核准绑定。

## 配置学堂

在学堂数据目录创建 `windows-login.json`，以 UTF-8 保存。下面为占位示例，替换所有示例值并核对完成后再将 enabled 改为 true。

```json
{
  "enabled": false,
  "endpoint": "https://files.example.org/Login.ashx",
  "bindings": {
    "S-1-5-21-111-222-333-1001": "demo_employee"
  }
}
```

每个 SID 和每个学堂账号仅使用一次。缺少配置、密钥或有效地址时，登录页隐藏 Windows 入口。学堂每次登录重新读取配置。仅当改变容器环境变量时需要重建应用容器。

## 验收和撤回

1. 用隐私窗口验证学堂密码登录及退出，再点「Windows 登录」。如浏览器提示，请在 IIS 的系统认证提示中使用文件服务器本机账号。确认进入正确的个人学习首页，操作日志显示「Windows 登录」。
2. 检查无绑定、停用、管理员和已改绑账号无法登录。验证退出后学堂不会继续显示受保护页面。浏览器可能仍保留当前 Windows 身份，共用设备应退出系统账号。
3. 将 enabled 改为 false 可关闭新登录。已登录的学堂会话最长保留 12 小时。紧急撤销请在学堂停用用户。Windows 账号停用不会自动停用学堂账号，也不会撤销学堂密码或现有会话。

## 可选的人员定时同步

登录与同步分别开启。只同步明确批准的本机 SID。脚本按 SID 逐条读取[本地用户](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.localaccounts/get-localuser?view=powershell-5.1)，不枚举共享目录或读取用户密码。

1. 将学堂数据目录下的 `windows-login.json` 增加以下三个顶层字段，保留已有 bindings。若只需同步，可以将登录开关 enabled 设为 false。

   ```json
   {
     "enabled": false,
     "syncEnabled": true,
     "syncCreate": false,
     "syncDisable": false,
     "bindings": {"S-1-5-21-111-222-333-1001": "demo_employee"}
   }
   ```

2. 另生成独立的 64 位随机字母数字串，分别存入学堂数据目录的 `.secrets/windows-sync` 和文件服务器的 `C:\ProgramData\Academy\windows-sync`，不要复用登录密钥。文件服务器将已核实的 SID 逐行保存到 `C:\ProgramData\Academy\approved.txt`。将脚本放在同一目录，保持在 IIS 站点目录之外。仅允许管理员修改脚本与清单，计划任务身份只需读取。学堂 HTTPS 代理仅允许文件服务器访问 `POST /integrations/windows/sync`，保留 Host 和 Authorization，不记录请求头和正文。
3. 确保两机时钟同步。先用隔离账号部署测试，核对姓名和部门，再在文件服务器的任务计划程序中以可读这些账号资料的专用身份运行 64 位 Windows PowerShell 5.1。可设置每 15 分钟触发，禁止重叠运行。程序使用系统自带的 powershell.exe，参数示例为

   ```text
   -NoProfile -NonInteractive -File "C:\ProgramData\Academy\Sync-Academy.ps1" -AcademyOrigin "https://academy.example.org" -ApprovedFile "C:\ProgramData\Academy\approved.txt" -KeyFile "C:\ProgramData\Academy\windows-sync"
   ```

4. 查看计划任务结果、学堂用户列表与操作日志。每批最多 200 人，批次独立提交。请求时间误差限 5 分钟。旧记录与重复记录跳过。普通账号的非空全名和与已有部门完全匹配的描述会更新，空白或未知部门保留原值。开启 syncCreate 后仅创建有绑定且部门已匹配的启用用户，创建方式与清单导入一致。开启 syncDisable 后，Windows 明确停用会停用对应普通用户并使其学堂会话失效。删除、读取失败、未绑定或清单缺失均不会触发停用。不会自动恢复、删除用户或修改管理账号。
5. 暂停同步请先停止计划任务，再将 syncEnabled 改为 false。停用同步不撤销已经写入的变更。修改绑定前请核对两侧人员身份。
