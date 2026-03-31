"""
AI Workbench - FastAPI 后端主入口
AI Agent 平台核心服务
"""

import asyncio
import json
import os
import uuid
from datetime import datetime
from pathlib import Path
from typing import Optional

import uvicorn
from fastapi import FastAPI, WebSocket, WebSocketDisconnect, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

# 配置
DATA_DIR = Path(__file__).parent.parent / "data"
SESSIONS_DIR = DATA_DIR / "sessions"
SESSIONS_DIR.mkdir(parents=True, exist_ok=True)

app = FastAPI(
    title="AI Workbench",
    description="类 WorkBuddy 的 AI Agent 桌面平台",
    version="0.1.0",
)

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ============ 工具系统 ============

class ToolResult:
    """工具执行结果"""
    def __init__(self, success: bool, output: str, error: str = ""):
        self.success = success
        self.output = output
        self.error = error
    
    def to_dict(self):
        return {
            "success": self.success,
            "output": self.output,
            "error": self.error,
        }


class BaseTool:
    """工具基类"""
    name: str = "base"
    description: str = ""
    
    async def execute(self, params: dict) -> ToolResult:
        raise NotImplementedError


class FileReadTool(BaseTool):
    name = "file_read"
    description = "读取文件内容"
    
    async def execute(self, params: dict) -> ToolResult:
        try:
            file_path = params.get("path", "")
            if not file_path:
                return ToolResult(False, "", "缺少文件路径参数")
            
            path = Path(file_path)
            if not path.exists():
                return ToolResult(False, "", f"文件不存在: {file_path}")
            
            content = path.read_text(encoding="utf-8", errors="replace")
            # 截断过长的文件
            if len(content) > 50000:
                content = content[:50000] + "\n\n... (文件过长，已截断)"
            
            return ToolResult(True, content)
        except Exception as e:
            return ToolResult(False, "", str(e))


class FileWriteTool(BaseTool):
    name = "file_write"
    description = "写入或创建文件"
    
    async def execute(self, params: dict) -> ToolResult:
        try:
            file_path = params.get("path", "")
            content = params.get("content", "")
            if not file_path:
                return ToolResult(False, "", "缺少文件路径参数")
            
            path = Path(file_path)
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content, encoding="utf-8")
            
            return ToolResult(True, f"文件已写入: {file_path} ({len(content)} 字符)")
        except Exception as e:
            return ToolResult(False, "", str(e))


class FileListTool(BaseTool):
    name = "file_list"
    description = "列出目录内容"
    
    async def execute(self, params: dict) -> ToolResult:
        try:
            dir_path = params.get("path", ".")
            path = Path(dir_path)
            if not path.exists():
                return ToolResult(False, "", f"目录不存在: {dir_path}")
            
            items = []
            for item in sorted(path.iterdir()):
                items.append({
                    "name": item.name,
                    "type": "dir" if item.is_dir() else "file",
                    "size": item.stat().st_size if item.is_file() else None,
                })
            
            return ToolResult(True, json.dumps(items, ensure_ascii=False, indent=2))
        except Exception as e:
            return ToolResult(False, "", str(e))


class TerminalTool(BaseTool):
    name = "terminal"
    description = "执行终端命令"
    
    async def execute(self, params: dict) -> ToolResult:
        try:
            command = params.get("command", "")
            timeout = params.get("timeout", 30)
            if not command:
                return ToolResult(False, "", "缺少命令参数")
            
            process = await asyncio.create_subprocess_shell(
                command,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
                cwd=params.get("cwd", None),
            )
            
            try:
                stdout, stderr = await asyncio.wait_for(
                    process.communicate(), timeout=timeout
                )
                output = stdout.decode("utf-8", errors="replace")
                error = stderr.decode("utf-8", errors="replace")
                
                result = output
                if error:
                    result += f"\n[stderr]\n{error}"
                
                return ToolResult(
                    process.returncode == 0,
                    result or "(无输出)",
                    error if not output and error else ""
                )
            except asyncio.TimeoutError:
                process.kill()
                return ToolResult(False, "", f"命令超时 ({timeout}s)")
        except Exception as e:
            return ToolResult(False, "", str(e))


class SearchTool(BaseTool):
    name = "search"
    description = "在文件中搜索内容"
    
    async def execute(self, params: dict) -> ToolResult:
        try:
            pattern = params.get("pattern", "")
            directory = params.get("directory", ".")
            if not pattern:
                return ToolResult(False, "", "缺少搜索模式参数")
            
            results = []
            search_dir = Path(directory)
            if not search_dir.exists():
                return ToolResult(False, "", f"目录不存在: {directory}")
            
            for file_path in search_dir.rglob("*"):
                if file_path.is_file() and file_path.suffix in (
                    ".py", ".js", ".ts", ".jsx", ".tsx", ".html", ".css",
                    ".json", ".md", ".txt", ".yaml", ".yml", ".toml", ".env"
                ):
                    try:
                        content = file_path.read_text(encoding="utf-8", errors="replace")
                        for i, line in enumerate(content.splitlines(), 1):
                            if pattern.lower() in line.lower():
                                results.append({
                                    "file": str(file_path),
                                    "line": i,
                                    "text": line.strip()[:200],
                                })
                                if len(results) >= 50:
                                    break
                    except (PermissionError, OSError):
                        continue
                if len(results) >= 50:
                    break
            
            if not results:
                return ToolResult(True, f"未找到匹配 '{pattern}' 的结果")
            
            return ToolResult(True, json.dumps(results, ensure_ascii=False, indent=2))
        except Exception as e:
            return ToolResult(False, "", str(e))


# 工具注册表
class ToolRegistry:
    def __init__(self):
        self.tools: dict[str, BaseTool] = {}
    
    def register(self, tool: BaseTool):
        self.tools[tool.name] = tool
    
    def get(self, name: str) -> Optional[BaseTool]:
        return self.tools.get(name)
    
    def list_tools(self) -> list[dict]:
        return [
            {"name": t.name, "description": t.description}
            for t in self.tools.values()
        ]


tool_registry = ToolRegistry()
tool_registry.register(FileReadTool())
tool_registry.register(FileWriteTool())
tool_registry.register(FileListTool())
tool_registry.register(TerminalTool())
tool_registry.register(SearchTool())


# ============ Agent 引擎 ============

class AgentMessage:
    """Agent 消息"""
    def __init__(self, role: str, content: str, tool_calls: list = None):
        self.role = role
        self.content = content
        self.tool_calls = tool_calls or []
        self.timestamp = datetime.now().isoformat()
    
    def to_dict(self):
        return {
            "role": self.role,
            "content": self.content,
            "tool_calls": self.tool_calls,
            "timestamp": self.timestamp,
        }


class AgentStep:
    """Agent 执行步骤"""
    def __init__(self, step_type: str, content: str, result: dict = None):
        self.step_type = step_type  # "thinking" | "tool_call" | "tool_result" | "response"
        self.content = content
        self.result = result or {}
        self.timestamp = datetime.now().isoformat()
    
    def to_dict(self):
        return {
            "step_type": self.step_type,
            "content": self.content,
            "result": self.result,
            "timestamp": self.timestamp,
        }


class Agent:
    """
    AI Agent 核心引擎
    支持多步骤任务解析与执行
    """
    
    SYSTEM_PROMPT = """你是 AI Workbench 的智能助手，一个能够自主完成复杂任务的 AI Agent。

你的能力：
- 读取和写入文件
- 执行终端命令
- 搜索代码和文件
- 多步骤推理和任务执行

工作方式：
1. 理解用户的任务意图
2. 将复杂任务分解为可执行的步骤
3. 使用工具逐步完成每个步骤
4. 汇总结果并回复用户

工具调用格式（JSON）：
{"tool": "tool_name", "params": {"key": "value"}}

可用工具：
- file_read: 读取文件 {"path": "文件路径"}
- file_write: 写入文件 {"path": "文件路径", "content": "内容"}
- file_list: 列出目录 {"path": "目录路径"}
- terminal: 执行命令 {"command": "命令", "cwd": "工作目录(可选)"}
- search: 搜索内容 {"pattern": "搜索模式", "directory": "目录"}

请始终用中文回复用户。当需要调用工具时，使用明确的 JSON 格式。
"""
    
    def __init__(self):
        self.history: list[AgentMessage] = []
        self.steps: list[AgentStep] = []
    
    def _parse_tool_calls(self, content: str) -> tuple[str, list[dict]]:
        """从回复中解析工具调用"""
        import re
        
        tool_calls = []
        # 匹配 JSON 格式的工具调用
        json_pattern = r'\{[^{}]*"tool"\s*:\s*"[^"]*"[^{}]*\}'
        matches = re.findall(json_pattern, content)
        
        clean_content = content
        for match in matches:
            try:
                call = json.loads(match)
                if "tool" in call and "params" in call:
                    tool_calls.append(call)
                    clean_content = clean_content.replace(match, "").strip()
            except json.JSONDecodeError:
                continue
        
        return clean_content, tool_calls
    
    async def execute_tool(self, tool_call: dict) -> ToolResult:
        """执行单个工具调用"""
        tool_name = tool_call.get("tool", "")
        params = tool_call.get("params", {})
        
        tool = tool_registry.get(tool_name)
        if not tool:
            return ToolResult(False, "", f"未知工具: {tool_name}")
        
        self.steps.append(AgentStep("tool_call", f"调用工具: {tool_name}", {
            "tool": tool_name,
            "params": params,
        }))
        
        result = await tool.execute(params)
        
        self.steps.append(AgentStep("tool_result", 
            f"{'✓' if result.success else '✗'} {tool_name}", 
            result.to_dict()
        ))
        
        return result
    
    async def think(self, user_message: str) -> str:
        """
        Agent 核心推理循环
        1. 分析用户意图
        2. 规划执行步骤
        3. 调用工具
        4. 生成回复
        """
        self.history.append(AgentMessage("user", user_message))
        
        # 分析用户意图，决定需要调用哪些工具
        self.steps.append(AgentStep("thinking", "分析任务意图..."))
        
        # 简单的意图识别和工具选择（实际项目中会用 LLM 来做）
        tool_calls = self._plan_actions(user_message)
        
        # 执行所有工具调用
        tool_results = []
        for tc in tool_calls:
            result = await self.execute_tool(tc)
            tool_results.append(f"[{tc['tool']}] {'成功' if result.success else '失败'}\n{result.output}")
            if result.error:
                tool_results.append(f"错误: {result.error}")
        
        # 构建最终回复
        if tool_results:
            response = self._generate_response(user_message, tool_results)
        else:
            response = self._generate_response(user_message, [])
        
        self.history.append(AgentMessage("assistant", response))
        self.steps.append(AgentStep("response", response))
        
        return response
    
    def _plan_actions(self, message: str) -> list[dict]:
        """基于消息内容规划工具调用（简化版，实际用 LLM）"""
        actions = []
        msg_lower = message.lower()
        
        # 文件读取
        if any(kw in msg_lower for kw in ["读取", "查看", "打开", "read", "show", "看看", "读一下"]):
            # 尝试提取文件路径
            import re
            paths = re.findall(r'["\']?([a-zA-Z]:[\\/][^\s"\']+\.\w+|[^\s"\']+\.\w+)["\']?', message)
            for p in paths:
                actions.append({"tool": "file_read", "params": {"path": p}})
        
        # 文件列表
        if any(kw in msg_lower for kw in ["列出", "目录", "文件夹", "list", "ls", "文件结构"]):
            dir_match = re.findall(r'["\']?([a-zA-Z]:[\\/][^\s"\']*)["\']?', message)
            dir_path = dir_match[0] if dir_match else "."
            actions.append({"tool": "file_list", "params": {"path": dir_path}})
        
        # 搜索
        if any(kw in msg_lower for kw in ["搜索", "查找", "find", "search", "grep"]):
            actions.append({"tool": "search", "params": {"pattern": message, "directory": "."}})
        
        # 终端命令
        if any(kw in msg_lower for kw in ["执行", "运行", "命令", "run", "exec", "安装"]):
            # 提取可能引用的命令
            import re
            cmd_match = re.findall(r'`([^`]+)`|"([^"]+)"|\'([^\']+)\'', message)
            for m in cmd_match:
                cmd = m[0] or m[1] or m[2]
                if cmd:
                    actions.append({"tool": "terminal", "params": {"command": cmd}})
        
        # 创建/写入文件
        if any(kw in msg_lower for kw in ["创建", "写入", "新建", "create", "write"]):
            paths = re.findall(r'["\']?([a-zA-Z]:[\\/][^\s"\']+\.\w+|[^\s"\']+\.\w+)["\']?', message)
            for p in paths:
                actions.append({"tool": "file_write", "params": {"path": p, "content": ""}})
        
        return actions
    
    def _generate_response(self, user_message: str, tool_results: list[str]) -> str:
        """基于上下文和工具结果生成回复"""
        if tool_results:
            results_text = "\n\n".join(tool_results)
            return f"好的，我来帮你处理。\n\n**执行结果：**\n\n{results_text}\n\n还有什么需要我做的吗？"
        else:
            return f"收到你的消息：「{user_message}」\n\n我可以帮你：\n- 📁 读取和操作文件\n- 💻 执行终端命令\n- 🔍 搜索代码和文件\n- 🤖 多步骤任务自动执行\n\n请告诉我你具体想做什么？"
    
    def get_steps(self) -> list[dict]:
        """获取执行步骤流"""
        return [s.to_dict() for s in self.steps]
    
    def clear_steps(self):
        """清理步骤记录"""
        self.steps = []


# ============ 会话管理 ============

class SessionManager:
    """会话持久化管理"""
    
    def create_session(self) -> str:
        session_id = str(uuid.uuid4())[:8]
        session_file = SESSIONS_DIR / f"{session_id}.json"
        session_data = {
            "id": session_id,
            "created_at": datetime.now().isoformat(),
            "messages": [],
            "title": "新会话",
        }
        session_file.write_text(json.dumps(session_data, ensure_ascii=False, indent=2), encoding="utf-8")
        return session_id
    
    def get_session(self, session_id: str) -> Optional[dict]:
        session_file = SESSIONS_DIR / f"{session_id}.json"
        if not session_file.exists():
            return None
        return json.loads(session_file.read_text(encoding="utf-8"))
    
    def save_message(self, session_id: str, role: str, content: str):
        session = self.get_session(session_id)
        if not session:
            return
        
        session["messages"].append({
            "role": role,
            "content": content,
            "timestamp": datetime.now().isoformat(),
        })
        
        session_file = SESSIONS_DIR / f"{session_id}.json"
        session_file.write_text(json.dumps(session, ensure_ascii=False, indent=2), encoding="utf-8")
    
    def list_sessions(self) -> list[dict]:
        sessions = []
        for f in SESSIONS_DIR.glob("*.json"):
            try:
                data = json.loads(f.read_text(encoding="utf-8"))
                sessions.append({
                    "id": data["id"],
                    "title": data.get("title", "新会话"),
                    "created_at": data.get("created_at", ""),
                    "message_count": len(data.get("messages", [])),
                })
            except (json.JSONDecodeError, KeyError):
                continue
        
        return sorted(sessions, key=lambda x: x.get("created_at", ""), reverse=True)
    
    def delete_session(self, session_id: str):
        session_file = SESSIONS_DIR / f"{session_id}.json"
        if session_file.exists():
            session_file.unlink()


session_manager = SessionManager()


# ============ API 路由 ============

class ChatRequest(BaseModel):
    message: str
    session_id: str = None
    working_dir: str = "."


class ToolCallRequest(BaseModel):
    tool: str
    params: dict = {}


@app.get("/api/health")
async def health_check():
    return {"status": "ok", "version": "0.1.0"}


@app.get("/api/tools")
async def list_tools():
    return {"tools": tool_registry.list_tools()}


@app.post("/api/tools/execute")
async def execute_tool(request: ToolCallRequest):
    tool = tool_registry.get(request.tool)
    if not tool:
        raise HTTPException(404, f"未知工具: {request.tool}")
    
    result = await tool.execute(request.params)
    return result.to_dict()


@app.get("/api/sessions")
async def get_sessions():
    return {"sessions": session_manager.list_sessions()}


@app.post("/api/sessions")
async def create_session():
    session_id = session_manager.create_session()
    return {"session_id": session_id}


@app.get("/api/sessions/{session_id}")
async def get_session(session_id: str):
    session = session_manager.get_session(session_id)
    if not session:
        raise HTTPException(404, "会话不存在")
    return session


@app.delete("/api/sessions/{session_id}")
async def delete_session(session_id: str):
    session_manager.delete_session(session_id)
    return {"status": "ok"}


@app.post("/api/chat")
async def chat(request: ChatRequest):
    """同步聊天接口"""
    if not request.session_id:
        request.session_id = session_manager.create_session()
    
    agent = Agent()
    session_manager.save_message(request.session_id, "user", request.message)
    
    response = await agent.think(request.message)
    session_manager.save_message(request.session_id, "assistant", response)
    
    return {
        "response": response,
        "session_id": request.session_id,
        "steps": agent.get_steps(),
    }


@app.websocket("/ws/chat")
async def websocket_chat(websocket: WebSocket):
    """WebSocket 流式聊天接口"""
    await websocket.accept()
    
    agent = Agent()
    session_id = session_manager.create_session()
    
    try:
        while True:
            data = await websocket.receive_json()
            message = data.get("message", "")
            
            if not message:
                continue
            
            # 保存用户消息
            session_manager.save_message(session_id, "user", message)
            
            # 发送思考状态
            await websocket.send_json({
                "type": "status",
                "content": "正在分析任务...",
            })
            
            # 执行 Agent 推理
            response = await agent.think(message)
            
            # 流式发送步骤
            for step in agent.get_steps():
                await websocket.send_json({
                    "type": "step",
                    "data": step,
                })
            
            # 发送最终回复
            session_manager.save_message(session_id, "assistant", response)
            await websocket.send_json({
                "type": "response",
                "content": response,
                "session_id": session_id,
            })
            
            agent.clear_steps()
            
    except WebSocketDisconnect:
        pass


# ============ 启动 ============

if __name__ == "__main__":
    import sys
    import io
    # 修复 Windows 控制台编码问题
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8', errors='replace')
    
    print("AI Workbench 启动中...")
    print("API: http://localhost:8765")
    print("WebSocket: ws://localhost:8765/ws/chat")
    print("API 文档: http://localhost:8765/docs")
    
    uvicorn.run(
        "main:app",
        host="0.0.0.0",
        port=8765,
        reload=True,
        log_level="info",
    )
