"""Installation, configuration, diagnosis and serving commands."""

from __future__ import annotations

import argparse
import getpass
import json
import shutil
import subprocess
import sys
from pathlib import Path

from .client import LexiangClient, LexiangError
from .settings import DEFAULT_BASE_URL, LexiangSettings, config_path, config_permission_is_private, read_values, write_values


def main() -> None:
    parser = argparse.ArgumentParser(prog="lexiang-mcp", description="腾讯乐享知识库本地 MCP 服务")
    commands = parser.add_subparsers(dest="command", required=True)
    configure = commands.add_parser("configure", help="交互式配置乐享凭据")
    configure.add_argument("--config", type=Path, help="覆盖默认私有配置路径")
    doctor = commands.add_parser("doctor", help="检查本地配置与乐享连接")
    doctor.add_argument("--config", type=Path, help="覆盖默认私有配置路径")
    serve = commands.add_parser("serve", help="运行 MCP stdio 服务")
    serve.add_argument("--config", type=Path, help="覆盖默认私有配置路径")
    install = commands.add_parser("install", help="安装到智能体客户端")
    install.add_argument("--target", choices=("codex", "claude", "gemini", "workbuddy"), required=True)
    install.add_argument("--yes", action="store_true", help="跳过写入前确认")
    setup = commands.add_parser("setup", help="一键完成配置、验证和智能体接入")
    setup.add_argument("--target", choices=("codex", "claude", "gemini", "workbuddy"), help="跳过智能体选择")
    setup.add_argument("--yes", action="store_true", help="自动确认客户端配置写入")
    args = parser.parse_args()
    if args.command == "configure":
        configure_command(args.config)
    elif args.command == "doctor":
        doctor_command(args.config)
    elif args.command == "serve":
        if args.config:
            import os
            os.environ["LEXIANG_CONFIG_PATH"] = str(args.config.expanduser())
        from .server import run
        run()
    elif args.command == "install":
        install_command(args.target, args.yes)
    else:
        setup_command(args.target, args.yes)


def configure_command(path: Path | None = None) -> None:
    target = path or config_path()
    existing = read_values(target)
    print("将配置写入本机私有文件；输入不会回显，且不会上传。")
    values = {
        "LEXIANG_BASE_URL": existing.get("LEXIANG_BASE_URL", DEFAULT_BASE_URL),
        "LEXIANG_APP_KEY": _prompt("LEXIANG_APP_KEY", existing.get("LEXIANG_APP_KEY", ""), secret=True),
        "LEXIANG_APP_SECRET": _prompt("LEXIANG_APP_SECRET", existing.get("LEXIANG_APP_SECRET", ""), secret=True),
        "LEXIANG_TEAM_ID": _prompt("LEXIANG_TEAM_ID", existing.get("LEXIANG_TEAM_ID", ""), secret=False),
        "LEXIANG_STAFF_ID": _prompt("LEXIANG_STAFF_ID（乐享通讯录成员帐号）", existing.get("LEXIANG_STAFF_ID", ""), secret=False),
        "LEXIANG_DEFAULT_SPACE_ID": existing.get("LEXIANG_DEFAULT_SPACE_ID", ""),
        "LEXIANG_REQUEST_TIMEOUT": existing.get("LEXIANG_REQUEST_TIMEOUT", "60"),
    }
    write_values(values, target)
    print(f"配置已安全写入：{target}")
    _choose_default_space(target)


def setup_command(selected_target: str | None, assume_yes: bool) -> None:
    print("\n欢迎使用震海乐享知识库一键安装向导。")
    print("整个过程约需两分钟；您的凭据只保存在这台电脑。\n")
    configure_command()
    doctor_command()
    target = selected_target or _select_target()
    if target:
        try:
            install_command(target, assume_yes=True)
        except SystemExit as exc:
            print("客户端尚未自动接入：" + str(exc))
            print("乐享配置仍已完成；安装该客户端后重新运行此向导即可。")
    print("\n安装完成。请重启所选智能体，然后直接询问乐享知识库。")
    print("如需再次运行向导：" + sys.argv[0] + " setup")


def doctor_command(path: Path | None = None) -> None:
    target = path or config_path()
    if not target.exists():
        raise SystemExit("未找到配置文件。请先运行 `lexiang-mcp configure`。")
    if not config_permission_is_private(target):
        raise SystemExit(f"配置文件权限过宽：{target}。请限制为仅当前用户可读写后重试。")
    settings = LexiangSettings.load(target)
    missing = settings.missing(require_team=True, require_staff=True)
    if missing:
        raise SystemExit("配置不完整，缺少：" + "、".join(missing))
    try:
        spaces = LexiangClient(settings).list_spaces(limit=1)
    except LexiangError as exc:
        raise SystemExit("乐享连接失败：" + str(exc)) from exc
    print("配置文件权限：正常")
    print("乐享令牌与知识库连接：正常")
    print("可访问知识库：" + (spaces[0]["name"] if spaces else "未返回知识库"))
    print("提示：Staff ID 的有效性会在首次检索时由乐享接口确认。")


def install_command(target: str, assume_yes: bool) -> None:
    server_command, server_args = _server_spec()
    commands = {
        "codex": ["codex", "mcp", "add", "zhenhai-lexiang", "--", server_command, *server_args],
        "claude": ["claude", "mcp", "add", "--scope", "user", "zhenhai-lexiang", "--", server_command, *server_args],
        "gemini": ["gemini", "mcp", "add", "--scope", "user", "zhenhai-lexiang", server_command, *server_args],
    }
    if target == "workbuddy":
        path = config_path().parent / "workbuddy-mcp.json"
        payload = {"mcpServers": {"zhenhai-lexiang": {"command": server_command, "args": server_args}}}
        print("将生成可导入的腾讯 WorkBuddy MCP 配置：" + str(path))
        if not _confirm(assume_yes):
            print("已取消。")
            return
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print("已生成。请在 WorkBuddy 的“自定义 MCP”入口导入该文件并验证 3 个工具。")
        return
    command = commands[target]
    if not shutil.which(command[0]):
        raise SystemExit(f"未找到 `{command[0]}` 命令。请先安装对应客户端，或使用 README 中的 JSON 配置模板。")
    print("即将执行：" + " ".join(command))
    if not _confirm(assume_yes):
        print("已取消。")
        return
    subprocess.run(command, check=True)
    print(f"已安装到 {target}。请重启客户端后验证 MCP 工具列表。")


def _choose_default_space(path: Path) -> None:
    """Use the user's real spaces to avoid making them look up an opaque ID."""
    try:
        spaces = LexiangClient(LexiangSettings.load(path)).list_spaces(limit=100)
    except LexiangError as exc:
        print("暂时无法验证或列出知识库：" + str(exc))
        print("配置已保存；检查网络和凭据后可运行 `lexiang-mcp doctor`。")
        return
    if not spaces:
        print("乐享连接成功，但当前帐号没有可访问的知识库。")
        return
    print("\n已连接乐享。请选择默认知识库（直接回车选择第一个）：")
    for index, space in enumerate(spaces, start=1):
        print(f"  {index}. {space['name']}  [{space['id']}]")
    while True:
        value = input("请输入编号 [1]: ").strip() or "1"
        if value.isdigit() and 1 <= int(value) <= len(spaces):
            choice = spaces[int(value) - 1]
            write_values({"LEXIANG_DEFAULT_SPACE_ID": choice["id"]}, path)
            print("默认知识库已设为：" + choice["name"])
            return
        print(f"请输入 1 至 {len(spaces)} 之间的编号。")


def _select_target() -> str | None:
    options = {"1": "codex", "2": "claude", "3": "gemini", "4": "workbuddy", "5": None}
    print("\n请选择要自动接入的智能体：")
    print("  1. Codex\n  2. Claude\n  3. Gemini CLI\n  4. 腾讯 WorkBuddy\n  5. 稍后再接入")
    while True:
        value = input("请输入编号 [1]: ").strip() or "1"
        if value in options:
            return options[value]
        print("请输入 1 至 5 之间的编号。")


def _server_spec() -> tuple[str, list[str]]:
    """Pin clients to this installation, avoiding a user PATH requirement."""
    return sys.executable, ["-m", "zhenhai_lexiang_mcp.cli", "serve"]


def _prompt(label: str, current: str, *, secret: bool, required: bool = True) -> str:
    suffix = "（直接回车保留当前值）" if current else ""
    while True:
        value = (getpass.getpass(f"{label}{suffix}: ") if secret else input(f"{label}{suffix}: ")).strip()
        if value:
            return value
        if current:
            return current
        if not required:
            return ""
        print("此项为必填。")


def _confirm(assume_yes: bool) -> bool:
    return assume_yes or input("确认继续？[y/N] ").strip().lower() in {"y", "yes"}


if __name__ == "__main__":
    main()
