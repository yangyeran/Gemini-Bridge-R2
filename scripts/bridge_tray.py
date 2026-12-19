"""Windows companion for Gemini Bridge R3. Start idle; public access requires consent."""
import contextlib
import json
import logging
from logging.handlers import RotatingFileHandler
import os
from pathlib import Path
import queue
import subprocess
import sys
import threading
import time
from types import SimpleNamespace

TITLE = "Gemini Bridge R3.1"
HERE = Path(__file__).resolve()
HOME = Path(os.environ["LOCALAPPDATA"]) / "GeminiBridge"
PY = HOME / "install/venv/Scripts/python.exe"
PROVIDERS = {"cloudflare": "Cloudflare 临时地址", "tailscale": "Tailscale Funnel"}
LABEL = {"idle": "已停止", "starting": "正在启动", "waiting": "本机在线，等待公网",
         "unverified": "公网待验证", "verified": "公网探测通过", "degraded": "公网探测异常",
         "cooldown": "受到限流，等待重试", "auth": "需要安装或授权 Tailscale",
         "retry": "服务退出，等待恢复", "offline": "本机探测无响应", "paused": "恢复失败，已暂停",
         "busy": "已有服务在运行", "stopping": "正在停止", "changed": "地址已变，请更新 Gemini",
         "mcp": "近两分钟有 MCP HTTP 200 响应", "wake": "检测到系统恢复，重新检查连接"}


def worker(provider):
    """Own the managed service; parent EOF also shuts down the tunnel."""
    from gemini_bridge.desktop_ui import ServiceController
    from gemini_bridge.settings import state_lock
    output = sys.stdout
    sys.stdout = sys.stderr
    stop = threading.Event()
    os.environ["GEMINI_BRIDGE_STATE_DIR"] = str(HOME)
    for key in ("GEMINI_BRIDGE_TUNNEL_TOKEN", "GEMINI_BRIDGE_ORIGIN"):
        os.environ.pop(key, None)
    os.environ["GEMINI_BRIDGE_TUNNEL_PROTOCOL"] = "http2"
    os.environ["PATH"] = str(HOME / "bin") + os.pathsep + os.environ.get("PATH", "")
    try:
        with state_lock(HOME):
            pass
    except ValueError:
        return 20

    def shutdown():
        sys.stdin.readline()
        stop.set()
    threading.Thread(target=shutdown, daemon=True).start()
    controller = ServiceController(HOME)
    args = SimpleNamespace(command="tunnel", mode="tunnel", auth="oauth", port=None,
                           tunnel_token=None, origin=None, enable_power=False, no_plugins=True,
                           plugin=None, approval_wait=None, tunnel_provider=provider)

    def report():
        while not stop.wait(2):
            status = controller.status()
            try:
                print(json.dumps([status["retrySeconds"], controller._tailscale_link if provider == "tailscale" else "",
                                  bool(status["tunnelWarning"])]), file=output, flush=True)
            except (BrokenPipeError, OSError):
                stop.set()
    threading.Thread(target=report, daemon=True).start()
    try:
        controller.run_managed(args, lambda *a: None, stop, console=True)
    except OSError:
        return 21
    except ValueError:
        return 22
    except RuntimeError:
        return 23
    finally:
        controller.stop()
    return 0


def spawn(provider):
    if provider not in PROVIDERS:
        raise ValueError("Unexpected provider")
    return subprocess.Popen([str(PY), "-I", "-B", "-X", "utf8", str(HERE), "--worker", provider],
                            cwd=HOME, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                            stderr=subprocess.DEVNULL, text=True, encoding="utf-8",
                            creationflags=subprocess.CREATE_NO_WINDOW)


def read_reports(child, messages):
    try:
        for line in child.stdout:
            messages.put((child, json.loads(line)))
    except (OSError, ValueError):
        pass
    finally:
        child.stdout.close()


class Watch:
    def __init__(self, announce, launch=spawn, record=lambda reason: None):
        self.announce, self.launch = announce, launch
        self.record = record
        self.messages = queue.SimpleQueue()
        self.child = self.provider = None
        self.since = self.due = self.failed = self.misses = 0
        self.status = "idle"
        self.link = self.endpoint = self.previous = ""
        self.cooldown = 0
        self.warning = self.recent = self.stopping = False
        self.good_since = None

    def change(self, code):
        if code != self.status:
            self.status = code
            self.announce(code)

    def start(self, provider):
        if self.child or provider not in PROVIDERS:
            return
        self.provider, self.failed, self.due = provider, 0, 0
        self.tick()

    def stop(self, restart=False):
        if not restart:
            self.provider = None
        self.endpoint = self.link = ""
        self.cooldown = self.due = self.failed = 0
        self.recent = False
        if self.child:
            self.stopping = True
            self.change("stopping")
            with contextlib.suppress(OSError):
                self.child.stdin.close()
        else:
            self.change("idle")

    def retry(self, now):
        self.failed += 1
        if self.failed > 5:
            self.provider = None
            self.change("paused")
        else:
            self.due = now + min(120, 5 * 2 ** (self.failed - 1))
            self.change("retry")

    def tick(self):
        from gemini_bridge.native_host import health
        now = time.monotonic()
        if self.child and (rc := self.child.poll()) is not None:
            self.child.stdin.close()
            self.child = None
            self.endpoint = self.link = ""
            self.cooldown = 0
            self.recent = False
            if self.stopping:
                self.stopping = False
                self.change("idle")
            elif rc == 20:
                self.provider = None
                self.change("busy")
            else:
                self.record({21: "本机网络或文件访问错误", 22: "配置或实例锁错误",
                             23: "本机服务意外停止"}.get(rc, "服务进程退出，退出码 %d" % rc))
                self.retry(now)
        if not self.provider or self.stopping:
            return
        if not self.child:
            if now < self.due:
                return
            try:
                self.child = self.launch(self.provider)
            except OSError:
                self.record("无法启动助手进程")
                self.retry(now)
                return
            self.since, self.good_since, self.misses, self.warning = now, None, 0, False
            threading.Thread(target=read_reports, args=(self.child, self.messages), daemon=True).start()
            self.change("starting")
            return
        while not self.messages.empty():
            owner, data = self.messages.get()
            if owner is self.child:
                self.cooldown, self.link, self.warning = data
        try:
            origin, info = health(HOME)
        except (ValueError, KeyError, TypeError, OSError):
            origin, info = None, {}
        if not origin:
            self.good_since = None
            self.misses += 1
            if self.misses >= 3:
                self.endpoint = ""
                self.recent = False
                self.change("offline")
            return
        self.misses = 0
        if self.good_since is None:
            self.good_since = now
        if now - self.good_since >= 120:
            self.failed = 0
        self.recent = info.get("mcpRecent", False)
        self.endpoint = origin + "/mcp" if origin.startswith("https://") else ""
        if self.endpoint:
            if self.previous and self.previous != self.endpoint:
                self.announce("changed")
            self.previous = self.endpoint
        status = info.get("tunnel")
        self.change("auth" if self.link else "cooldown" if self.cooldown else
                    "degraded" if self.warning and not self.endpoint and now - self.since > 45 else
                    "waiting" if not self.endpoint else
                    status if status in ("verified", "degraded") else "unverified")

    def summary(self):
        now = time.monotonic()
        details = [LABEL[self.status]]
        if self.provider:
            details.append(PROVIDERS[self.provider])
        if self.child:
            details.append("本次服务进程运行 %d 分钟" % ((now - self.since) // 60))
        if self.status in ("retry", "cooldown"):
            details.append("约 %d 秒后重试" % max(0, self.cooldown, self.due - now))
        if self.recent:
            details.append(LABEL["mcp"])
        return "\n".join(details)


def main():
    import win32api
    import win32con as c
    import win32gui as g
    import win32clipboard
    from win32com.shell import shell, shellcon
    from gemini_bridge.settings import state_lock
    from gemini_bridge.tailscale_funnel import AUTH, DOWNLOAD, executable
    if not (HOME / "projects.json").is_file():
        raise RuntimeError("请先安装 Bridge")
    startup = Path(shell.SHGetFolderPath(0, shellcon.CSIDL_STARTUP, None, 0)) / "Gemini Bridge R3.1.lnk"
    logfile = HOME / "r31-events.log"
    logger = logging.getLogger("r31")
    logger.setLevel(logging.INFO)
    handler = RotatingFileHandler(logfile, maxBytes=131072, backupCount=2, encoding="utf8")
    handler.setFormatter(logging.Formatter("%(asctime)s %(message)s"))
    logger.addHandler(handler)
    click = c.WM_USER + 31
    taskbar = g.RegisterWindowMessage("TaskbarCreated")
    icon = g.LoadIcon(0, c.IDI_APPLICATION)
    quit_requested = False

    def say(text, confirm=False):
        return g.MessageBox(hwnd, text, TITLE, c.MB_SETFOREGROUND |
                            (c.MB_YESNO | c.MB_DEFBUTTON2 | c.MB_ICONWARNING if confirm else c.MB_OK)) == c.IDYES

    def refresh(op=g.NIM_MODIFY, msg=""):
        flags = g.NIF_ICON | g.NIF_MESSAGE | g.NIF_TIP
        data = (hwnd, 1, flags | (g.NIF_INFO if msg else 0), click, icon,
                (TITLE + " · " + watch.summary().replace("\n", " · "))[:120])
        if msg:
            data += (msg, 6000, TITLE, g.NIIF_INFO)
        try:
            g.Shell_NotifyIcon(op, data)
        except g.error:
            if op == g.NIM_ADD:
                raise

    def announce(code):
        logger.info("%s %s", watch.provider or "-", LABEL[code])
        if code in ("changed", "retry", "offline", "paused", "auth", "busy",
                    "cooldown", "verified", "degraded"):
            refresh(msg=LABEL[code])

    watch = Watch(announce, record=logger.warning)

    def toggle_startup():
        if startup.exists():
            if say("取消当前用户登录时自启动？不会停止本次运行。", True):
                startup.unlink()
            return
        if not watch.provider or watch.stopping or watch.status != "verified":
            say("请先启动希望登录后恢复的隧道。")
            return
        if not say("登录 Windows 后自动启动 " + PROVIDERS[watch.provider] +
                   "，持续公开 OAuth 保护的 MCP 端点，直至停止或退出。是否启用？", True):
            return
        import win32com.client
        shortcut = win32com.client.Dispatch("WScript.Shell").CreateShortcut(str(startup))
        shortcut.TargetPath = str(PY.with_name("pythonw.exe"))
        shortcut.Arguments = subprocess.list2cmdline(["-I", "-B", "-X", "utf8", str(HERE), "--login", watch.provider])
        shortcut.WorkingDirectory = str(HOME)
        shortcut.Save()

    def act(cmd):
        nonlocal quit_requested
        if cmd == 1:
            say(watch.summary() + "\n\n仅统计进程运行时间，不代表公网持续在线。")
        elif cmd in (2, 3):
            provider = "cloudflare" if cmd == 2 else "tailscale"
            if provider == "tailscale" and not executable():
                say("本机未安装 Tailscale。请先安装并登录，再选择此项。")
                return
            if say("使用 " + PROVIDERS[provider] + " 将 MCP 端点开放至公网？\n保留 OAuth 和项目审批，不加载插件。", True):
                watch.start(provider)
        elif cmd == 4:
            watch.stop(True)
        elif cmd == 5:
            watch.stop()
        elif cmd == 6 and watch.endpoint:
            win32clipboard.OpenClipboard(hwnd)
            try:
                win32clipboard.EmptyClipboard()
                win32clipboard.SetClipboardText(watch.endpoint, c.CF_UNICODETEXT)
            finally:
                win32clipboard.CloseClipboard()
            refresh(msg="已复制 MCP 地址，请勿公开分享")
        elif cmd == 7:
            os.startfile(str(logfile))
        elif cmd == 8:
            toggle_startup()
        elif cmd == 9:
            quit_requested = True
            watch.stop()
        elif cmd == 10 and (watch.link == DOWNLOAD or AUTH.fullmatch(watch.link)):
            os.startfile(watch.link)

    def menu():
        busy = bool(watch.provider or watch.child)
        items = [(1, LABEL[watch.status] + " · 查看详情", True),
                 (2, "启动 Cloudflare（临时）", not busy),
                 (3, "启动 Tailscale Funnel", not busy),
                 (10, "打开 Tailscale 授权页面", bool(watch.link)),
                 (6, "复制 MCP 地址", bool(watch.endpoint)),
                 (4, "重新连接", busy and not watch.stopping),
                 (5, "停止本次服务", busy),
                 (7, "查看断线记录", True),
                 (8, "取消登录自启" if startup.exists() else "启用登录自启…", True),
                 (9, "退出并停止服务", True)]
        m = g.CreatePopupMenu()
        try:
            for i, text, enabled in items:
                g.AppendMenu(m, c.MF_STRING if enabled else c.MF_GRAYED, i, text)
            x, y = g.GetCursorPos()
            g.SetForegroundWindow(hwnd)
            g.TrackPopupMenu(m, c.TPM_LEFTALIGN | c.TPM_RIGHTBUTTON, x, y, 0, hwnd, None)
            g.PostMessage(hwnd, c.WM_NULL, 0, 0)
        finally:
            g.DestroyMenu(m)

    def proc(h, msg, w, l):
        try:
            if msg == click and l in (c.WM_RBUTTONUP, c.WM_LBUTTONUP):
                menu()
            elif msg == taskbar:
                refresh(g.NIM_ADD)
            elif msg == c.WM_COMMAND:
                act(w & 65535)
                refresh()
            elif msg == c.WM_POWERBROADCAST and w in (7, 18):
                announce("wake")
            elif msg in (c.WM_CLOSE, c.WM_ENDSESSION):
                if msg == c.WM_CLOSE or w:
                    act(9)
            else:
                return g.DefWindowProc(h, msg, w, l)
        except Exception as exc:
            logger.error("UI %s", type(exc).__name__)
            say("操作未完成：" + type(exc).__name__)
        return 0

    with state_lock(HOME, name="r31-tray.lock"):
        wc = g.WNDCLASS()
        wc.hInstance = win32api.GetModuleHandle(None)
        wc.lpszClassName = "GeminiBridgeR31Tray"
        wc.lpfnWndProc = proc
        hwnd = g.CreateWindow(g.RegisterClass(wc), TITLE, 0, 0, 0, 0, 0, 0, 0, wc.hInstance, None)
        refresh(g.NIM_ADD, "右键菜单选择连接方式，尚未启动公网" if not sys.argv[1:] else "")
        try:
            if sys.argv[1:2] == ["--test-tray"]:
                print("tray initialized", watch.summary())
                return
            if sys.argv[1:2] == ["--login"] and startup.exists():
                watch.start(sys.argv[2])
            due = 0
            while not quit_requested or watch.child:
                g.PumpWaitingMessages()
                if time.monotonic() >= due:
                    watch.tick()
                    refresh()
                    due = time.monotonic() + (3 if watch.child else 1)
                time.sleep(.1)
        finally:
            watch.stop()
            with contextlib.suppress(g.error):
                g.Shell_NotifyIcon(g.NIM_DELETE, (hwnd, 1))
            g.DestroyWindow(hwnd)


if __name__ == "__main__":
    if sys.argv[1:2] == ["--worker"] and sys.argv[2:] in ([p] for p in PROVIDERS):
        sys.exit(worker(sys.argv[2]))
    try:
        main()
    except Exception as exc:
        if "--test-tray" in sys.argv:
            raise
        import win32gui
        win32gui.MessageBox(0, "请检查是否已经运行托盘或缺少依赖：" + type(exc).__name__, TITLE, 0)
        raise
