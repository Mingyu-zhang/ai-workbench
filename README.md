# AI Workbench - 类 WorkBuddy 的 AI Agent 桌面平台

## 架构概述

```
ai-workbench/
├── backend/            # FastAPI 后端
│   ├── agents/         # Agent 引擎（任务解析、多步执行）
│   ├── tools/          # 工具集成（文件、终端、搜索等）
│   ├── sessions/       # 会话管理
│   ├── main.py         # API 入口
│   └── requirements.txt
├── frontend/           # React 前端
│   └── src/
│       ├── components/ # UI 组件
│       ├── styles/     # 样式
│       └── App.jsx     # 主应用
├── electron/           # Electron 桌面壳
│   └── main.js
├── data/               # 数据存储
│   └── sessions/       # 会话持久化
└── README.md
```

## 核心功能

1. **AI Agent 引擎** - 多步骤任务自动拆解与执行
2. **工具系统** - 文件操作、终端执行、代码搜索、网络请求
3. **对话式界面** - 流式对话 + 任务面板
4. **会话管理** - 多会话、上下文记忆、历史记录
5. **桌面应用** - Electron 打包

## 快速启动

```bash
# 后端
cd backend
pip install -r requirements.txt
python main.py

# 前端
cd frontend
npm install
npm run dev
```

## 技术栈

- **后端**: Python 3.10+ / FastAPI / WebSockets / LangChain
- **前端**: React 18 / Vite / CSS Modules
- **桌面**: Electron 28+
- **AI**: 支持 OpenAI / Azure OpenAI / 本地模型
