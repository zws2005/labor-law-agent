#!/usr/bin/env python3
"""一键创建虚拟环境、检查配置并启动劳法智答。"""

from __future__ import annotations

import argparse
import os
import shutil
import signal
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
VENV_DIR = ROOT / ".venv"
REQUIREMENTS = ROOT / "requirements.txt"
LITE_REQUIREMENTS = ROOT / "requirements-lite.txt"
ENV_FILE = ROOT / ".env"
ENV_EXAMPLE = ROOT / ".env.example"
RUNTIME_DIR = ROOT / ".runtime"
LOG_FILE = RUNTIME_DIR / "streamlit.log"
PID_FILE = RUNTIME_DIR / "streamlit.pid"
KEY_PLACEHOLDER = "在这里填你的_API_Key"
FULL_IMPORT_CHECK = "import streamlit, openai, ms_agent, dotenv, dashscope"
LITE_IMPORT_CHECK = "import streamlit, openai, dotenv, dashscope"


def venv_python() -> Path:
    if os.name == "nt":
        return VENV_DIR / "Scripts" / "python.exe"
    return VENV_DIR / "bin" / "python"


def run(cmd: list[str], **kwargs):
    print("+", " ".join(str(part) for part in cmd), flush=True)
    return subprocess.run(cmd, cwd=ROOT, **kwargs)


def check_python() -> bool:
    version = sys.version_info
    print(f"Python：{version.major}.{version.minor}.{version.micro} ({sys.executable})")
    if version.major != 3:
        print("提示：当前不是 Python 3，部分依赖可能无法安装；仍会继续尝试。")
    elif version[:2] != (3, 11):
        print("提示：项目在 Python 3.11 / 3.13 上完整验证；当前版本不受限制，将直接尝试。")
    return True


def ensure_venv() -> Path | None:
    python = venv_python()
    if python.exists():
        return python
    print("首次运行：正在创建虚拟环境 .venv ...")
    result = run([sys.executable, "-m", "venv", str(VENV_DIR)])
    if result.returncode != 0 or not python.exists():
        print("创建虚拟环境失败。请确认 Python 安装完整，并允许写入项目目录。")
        return None
    return python


def deps_ready(python: Path, lite: bool = False) -> bool:
    check = LITE_IMPORT_CHECK if lite else FULL_IMPORT_CHECK
    result = subprocess.run(
        [str(python), "-c", check],
        cwd=ROOT,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    return result.returncode == 0


def deps_error(python: Path, lite: bool = False) -> str:
    check = LITE_IMPORT_CHECK if lite else FULL_IMPORT_CHECK
    result = subprocess.run(
        [str(python), "-c", check],
        cwd=ROOT,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    return (result.stderr or result.stdout or "").strip()


def install_deps(python: Path, lite: bool = False) -> bool:
    requirements = LITE_REQUIREMENTS if lite else REQUIREMENTS
    label = "轻量依赖" if lite else "完整依赖"
    estimate = "约 1–3 分钟" if lite else "约 5–15 分钟，视网络而定"
    print(f"正在安装{label}（{estimate}），请保持网络连接 ...")
    print("首次安装需要下载较多依赖；安装成功后再次启动不会重复下载。")
    run([str(python), "-m", "pip", "install", "--upgrade", "pip"],
        check=False)
    result = run(
        [str(python), "-m", "pip", "install", "-r", str(requirements)],
        check=False,
    )
    if result.returncode != 0:
        print("依赖安装失败。可尝试：")
        print("  1. 确认网络可访问 pypi.org；")
        print("  2. 如依赖不兼容，可换用 Python 3.11 / 3.13（实测版本）；")
        print("  3. 手动执行 pip install -r requirements.txt 查看完整报错；")
        print("  4. 网络较慢时使用轻量模式：start.bat --lite")
        return False
    if not deps_ready(python, lite=lite):
        error = deps_error(python, lite=lite)
        print("依赖已安装，但导入检查未通过：")
        if error:
            for line in error.splitlines()[-8:]:
                print("  " + line)
        print("可尝试 start.bat --lite 使用轻量后端。")
        return False
    return True


def env_key_ready() -> bool:
    if not ENV_FILE.exists():
        return False
    for line in ENV_FILE.read_text(encoding="utf-8", errors="replace").splitlines():
        stripped = line.strip()
        if stripped.startswith("DASHSCOPE_API_KEY="):
            key = stripped.split("=", 1)[1].strip().strip("\"'")
            return bool(key) and KEY_PLACEHOLDER not in key
    return False


def ensure_env() -> tuple[bool, bool]:
    """返回 (Key 是否已填, 是否是本次新建的 .env)。"""
    created = False
    if not ENV_FILE.exists():
        shutil.copyfile(ENV_EXAMPLE, ENV_FILE)
        created = True
        print(f"已生成配置文件：{ENV_FILE}")
    return env_key_ready(), created


def configured_python() -> Path | None:
    value = os.environ.get("LABOR_AGENT_PYTHON", "").strip()
    if not value:
        return None
    path = Path(value).expanduser()
    return path if path.exists() else None


def _read_pid() -> int | None:
    if not PID_FILE.exists():
        return None
    try:
        return int(PID_FILE.read_text(encoding="utf-8").strip())
    except (OSError, ValueError):
        return None


def _pid_alive(pid: int) -> bool:
    if pid <= 0:
        return False
    if os.name == "nt":
        import ctypes
        kernel32 = ctypes.windll.kernel32
        kernel32.OpenProcess.restype = ctypes.c_void_p
        handle = kernel32.OpenProcess(0x1000, False, pid)
        if not handle:
            return False
        try:
            exit_code = ctypes.c_ulong()
            kernel32.GetExitCodeProcess.argtypes = [
                ctypes.c_void_p, ctypes.POINTER(ctypes.c_ulong),
            ]
            if not kernel32.GetExitCodeProcess(handle, ctypes.byref(exit_code)):
                return False
            return exit_code.value == 259
        finally:
            kernel32.CloseHandle.argtypes = [ctypes.c_void_p]
            kernel32.CloseHandle(handle)
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


def stop_background() -> int:
    pid = _read_pid()
    if pid is None:
        PID_FILE.unlink(missing_ok=True)
        print("没有找到后台运行记录（可能未用 --background 启动，或已经停止）。")
        return 0
    if not _pid_alive(pid):
        PID_FILE.unlink(missing_ok=True)
        print(f"后台进程 {pid} 已不在运行，已清理记录。")
        return 0
    if os.name == "nt":
        subprocess.run(
            ["taskkill", "/PID", str(pid), "/T", "/F"],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
    else:
        try:
            os.killpg(pid, signal.SIGTERM)
        except ProcessLookupError:
            pass
    PID_FILE.unlink(missing_ok=True)
    print(f"已停止后台服务（PID {pid}）。")
    return 0


def start_background(cmd: list[str]) -> int:
    RUNTIME_DIR.mkdir(exist_ok=True)
    pid = _read_pid()
    if pid is not None and _pid_alive(pid):
        print(f"后台服务已在运行（PID {pid}），无需重复启动。")
        print("访问地址：http://localhost:8501")
        print(f"日志文件：{LOG_FILE}")
        return 0
    PID_FILE.unlink(missing_ok=True)

    log_handle = open(LOG_FILE, "wb")
    kwargs: dict = {
        "cwd": ROOT,
        "stdin": subprocess.DEVNULL,
        "stdout": log_handle,
        "stderr": subprocess.STDOUT,
    }
    if os.name == "nt":
        kwargs["creationflags"] = (
            subprocess.CREATE_NEW_PROCESS_GROUP | subprocess.DETACHED_PROCESS
        )
    else:
        kwargs["start_new_session"] = True
    try:
        proc = subprocess.Popen(cmd, **kwargs)
    finally:
        log_handle.close()

    time.sleep(1.5)
    if proc.poll() is not None:
        PID_FILE.unlink(missing_ok=True)
        print(f"后台启动失败（退出码 {proc.returncode}）。日志：{LOG_FILE}")
        tail = LOG_FILE.read_text(encoding="utf-8", errors="replace").splitlines()[-15:]
        for line in tail:
            print("  " + line)
        return 1

    PID_FILE.write_text(str(proc.pid), encoding="utf-8")
    print(f"已在后台启动 Streamlit（PID {proc.pid}）。")
    print("访问地址：http://localhost:8501（等服务就绪后刷新）")
    print(f"日志文件：{LOG_FILE}")
    print("停止服务：start.bat --stop 或 python run.py --stop")
    return 0


def check_only(lite: bool = False) -> int:
    print(f"项目目录：{ROOT}")
    ok = check_python()
    forced = configured_python()
    if forced:
        python = forced
        print(f"指定解释器：{python}")
    else:
        python = venv_python()
        if python.exists():
            print(f"虚拟环境：已存在 {VENV_DIR}")
        else:
            print("虚拟环境：未创建，首次运行 start.bat / start.sh 会自动创建")
            python = Path(sys.executable)
    full_ok = deps_ready(python, lite=False)
    lite_ok = deps_ready(python, lite=True)
    print(f"完整依赖（含 ms_agent）：{'已安装' if full_ok else '未安装或不完整'}")
    print(f"轻量依赖（openai_compat）：{'已安装' if lite_ok else '未安装或不完整'}")
    required_ok = lite_ok if lite else full_ok
    key_ok = env_key_ready()
    if not ENV_FILE.exists():
        print("配置：尚无 .env，首次启动会自动从 .env.example 生成")
    elif key_ok:
        print("配置：已检测到 DASHSCOPE_API_KEY")
    else:
        print("配置：.env 缺少有效的 DASHSCOPE_API_KEY")
    return 0 if (ok and required_ok and key_ok) else 1


def main() -> int:
    parser = argparse.ArgumentParser(description="启动劳法智答")
    parser.add_argument(
        "--check",
        action="store_true",
        help="只检查 Python、依赖和 .env，不安装、不启动",
    )
    parser.add_argument(
        "--lite",
        action="store_true",
        help="安装轻量依赖并使用 openai_compat 后端，跳过 ms-agent",
    )
    parser.add_argument(
        "-b", "--background",
        action="store_true",
        help="后台启动 Streamlit，关闭终端后服务继续运行",
    )
    parser.add_argument(
        "--stop",
        action="store_true",
        help="停止由 --background 启动的后台服务",
    )
    args = parser.parse_args()

    os.chdir(ROOT)
    if args.stop:
        return stop_background()
    if args.check:
        return check_only(lite=args.lite)

    if not check_python():
        return 1

    forced = configured_python()
    if forced:
        python = forced
        print(f"使用指定解释器：{python}")
        if not deps_ready(python, lite=args.lite):
            print("指定解释器缺少依赖，请先在该环境中安装：")
            print(f"  pip install -r {LITE_REQUIREMENTS if args.lite else REQUIREMENTS}")
            return 1
    else:
        python = ensure_venv()
        if python is None:
            return 1
        if not deps_ready(python, lite=args.lite) and not install_deps(
            python, lite=args.lite
        ):
            return 1

    if args.lite:
        os.environ["AGENT_BACKEND"] = "openai_compat"
        print("轻量模式：本次使用 openai_compat 后端，未加载 ms-agent。")

    key_ok, created = ensure_env()
    if not key_ok:
        print("=" * 62)
        print("还差最后一步：填写阿里云百炼 API Key")
        print(f"用记事本打开：{ENV_FILE}")
        print("把 DASHSCOPE_API_KEY=... 改成你的 Key，保存后重新运行。")
        if created:
            print("本次仍会打开界面，可先浏览知识库；问答会提示 Key 未配置。")
        print("=" * 62)

    cmd = [str(python), "-m", "streamlit", "run", str(ROOT / "app.py")]
    if args.background:
        print("正在后台启动 Streamlit ...")
        return start_background(cmd)
    print("正在启动 Streamlit，浏览器稍后会自动打开 ...")
    try:
        return run(cmd).returncode
    except KeyboardInterrupt:
        return 130


if __name__ == "__main__":
    raise SystemExit(main())
