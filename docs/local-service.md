# 本机常驻服务

配置日期：2026-12-19。用户明确要求启动并配置常驻。此配置只托管本地看板，不构成资产数据正确性或覆盖验收。

## 访问与生命周期

- 地址：`http://127.0.0.1:63329/dashboard`
- 服务：`com.local.exchange-dashboard`
- 管理器：macOS per-user `launchd`，注册于当前用户的 `gui` 域。
- 登录自动启动（RunAtLoad），进程退出自动重启（KeepAlive，10秒节流）；不依赖终端或聊天会话。
- 仅回环监听，不开放局域网/公网。需要本机用户登录；休眠期间无法对外服务，不承诺登录前或关机时可用。
- 自动刷新间隔设为0：不会定时访问交易所。页面的“刷新实时数据”按钮会执行现有五账户刷新流程；本次验证未点击。
- 启动使用已安装的 `/opt/homebrew/bin/uv run --offline --no-editable python`，不在启动时下载依赖。
- 当前显式配置文件默认为 `accounts.yaml`（若不存在则回退至 `accounts.example.yaml`）。若以后迁移配置，需要相应修改 LaunchAgent。

## 配置与日志

LaunchAgent：`$HOME/Library/LaunchAgents/com.local.exchange-dashboard.plist`

日志：

- `$HOME/Library/Logs/ExchangeDashboard/stdout.log`
- `$HOME/Library/Logs/ExchangeDashboard/stderr.log`

配置/日志0600，日志目录0700。启动时日志不能放在 Documents 中：实际 launchd 错误为 `Unable to open stdout path ..., error 0x1 - Operation not permitted`，导致 `78: EX_CONFIG`。改到标准 Library/Logs 后成功运行；没有修改系统隐私权限，也没有关闭安全边界。

项目内 `runtime/service` 保留了最初空日志与本次验证截图；不把这两个空日志当作当前服务日志。

## 管理命令

查看状态：

```bash
launchctl print "gui/$(id -u)/com.local.exchange-dashboard"
curl --noproxy '*' -sS http://127.0.0.1:63329/api/status
```

重启当前服务：

```bash
launchctl kickstart -k "gui/$(id -u)/com.local.exchange-dashboard"
```

停止并禁用登录启动（避免只杀进程后又被KeepAlive拉起）：

```bash
launchctl disable "gui/$(id -u)/com.local.exchange-dashboard"
launchctl bootout "gui/$(id -u)/com.local.exchange-dashboard"
```

禁用/卸载后重新启用并启动：

```bash
launchctl enable "gui/$(id -u)/com.local.exchange-dashboard"
launchctl bootstrap "gui/$(id -u)" "$HOME/Library/LaunchAgents/com.local.exchange-dashboard.plist"
```

上述最后一个bootstrap用于服务未加载时；已经加载只需kickstart，不要反复bootstrap。

## 已完成验证

- `plutil -lint` 通过，实际配置回读确认 `RunAtLoad` / `KeepAlive` / `--auto-refresh 0` 及日志路径。
- `launchctl print` 为 `running`，有实际 PID；首次正常启动未退出，stderr 为空。
- 受控 `kickstart -k` 重启后，状态接口与页面重新可访问。
- `/dashboard` 返回 200 且响应字节与现存 `reports/dashboard.html` 完全一致。
- `/api/status` 返回 `refreshing=false`、`auto_refresh_sec=0`、`last_error=null`。
- 浏览器实页正常渲染看板卡片与刷新按钮；未自动触发交易所取数。

上述配置只改变服务生命周期与启动方式，不修改业务代码；“下次登录自动启动”依据已持久化的 LaunchAgent plist。
