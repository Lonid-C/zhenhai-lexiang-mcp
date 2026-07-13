---
name: lexiang-setup
description: Guide a user through securely configuring and using the local Zhenhai Lexiang knowledge-base MCP service.
---

# 震海乐享知识库配置

当用户要求配置、诊断或使用乐享知识库时，先检查 MCP 工具是否已可用。

若工具返回“配置不完整”或用户尚未配置，请说明需要用户在自己的终端运行：

```bash
lexiang-mcp configure
lexiang-mcp doctor
```

不要要求用户在聊天中粘贴 `LEXIANG_APP_SECRET`、App Key 或任何其他密钥；不要尝试读取或显示本地 `.env`。向导会在本机以隐藏输入收集密钥。

工具选择：

- 需要浏览目录时使用 `list_kb_tree`；
- 需要回答知识库问题时优先使用 `rag_search`；
- 已知节点 ID 或需要正文时使用 `get_kb_entry`。

若 `rag_search` 提示成员帐号错误，提醒用户运行 `lexiang-mcp configure` 并确认 `LEXIANG_STAFF_ID` 是乐享通讯录成员帐号，不是部门 ID。
