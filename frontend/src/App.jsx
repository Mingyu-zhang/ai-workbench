import React, { useState, useEffect, useRef, useCallback } from 'react'

const API_BASE = 'http://localhost:8765'

// ============ 图标组件 ============
const Icons = {
  Robot: () => <span>🤖</span>,
  User: () => <span>👤</span>,
  Send: () => <span>➤</span>,
  Plus: () => <span>+</span>,
  File: () => <span>📄</span>,
  Terminal: () => <span>💻</span>,
  Search: () => <span>🔍</span>,
  Folder: () => <span>📁</span>,
  Wrench: () => <span>🔧</span>,
  Think: () => <span>💭</span>,
  Check: () => <span>✓</span>,
  Cross: () => <span>✗</span>,
  Spinner: () => (
    <span className="typing-indicator">
      <span /><span /><span />
    </span>
  ),
}

// ============ 侧边栏组件 ============
function Sidebar({ sessions, activeSession, onSelectSession, onNewSession }) {
  return (
    <div className="sidebar">
      <div className="sidebar-header">
        <h2><span>⚡</span> AI Workbench</h2>
        <button className="new-chat-btn" onClick={onNewSession}>
          <Icons.Plus /> 新会话
        </button>
      </div>
      
      <div className="session-list">
        {sessions.length === 0 && (
          <div style={{ padding: '20px 12px', color: 'var(--text-muted)', fontSize: 13, textAlign: 'center' }}>
            暂无会话记录
          </div>
        )}
        {sessions.map((session) => (
          <div
            key={session.id}
            className={`session-item ${activeSession === session.id ? 'active' : ''}`}
            onClick={() => onSelectSession(session.id)}
          >
            <span className="session-icon">💬</span>
            <div className="session-info">
              <div className="session-title">{session.title}</div>
              <div className="session-meta">
                {session.message_count} 条消息 · {new Date(session.created_at).toLocaleDateString()}
              </div>
            </div>
          </div>
        ))}
      </div>
      
      <div className="sidebar-tools">
        <div className="tools-title">可用工具</div>
        <span className="tool-tag">📁 文件操作</span>
        <span className="tool-tag">💻 终端</span>
        <span className="tool-tag">🔍 搜索</span>
        <span className="tool-tag">🤖 Agent</span>
      </div>
    </div>
  )
}

// ============ 右侧面板组件 ============
function RightPanel({ tools, steps }) {
  return (
    <div className="right-panel">
      <div className="panel-header">
        <h3><Icons.Wrench /> 任务面板</h3>
      </div>
      <div className="panel-content">
        {/* 工具列表 */}
        <div style={{ marginBottom: 20 }}>
          <div className="tools-title" style={{ marginBottom: 8 }}>工具箱</div>
          {tools.map((tool) => (
            <div key={tool.name} className="tool-card">
              <div className="tool-name">
                {tool.name === 'file_read' ? <Icons.File /> :
                 tool.name === 'terminal' ? <Icons.Terminal /> :
                 tool.name === 'search' ? <Icons.Search /> :
                 tool.name === 'file_list' ? <Icons.Folder /> :
                 <Icons.Wrench />}
                {tool.name}
              </div>
              <div className="tool-desc">{tool.description}</div>
            </div>
          ))}
        </div>
        
        {/* 执行步骤 */}
        {steps.length > 0 && (
          <div>
            <div className="tools-title" style={{ marginBottom: 8 }}>
              执行记录 ({steps.length})
            </div>
            {steps.map((step, i) => (
              <div key={i} className={`step ${step.step_type}`}>
                <div className="step-icon">
                  {step.step_type === 'thinking' ? <Icons.Think /> :
                   step.step_type === 'tool_call' ? <Icons.Wrench /> :
                   step.step_type === 'tool_result' ? (
                     step.result?.success ? <Icons.Check /> : <Icons.Cross />
                   ) : '📝'}
                </div>
                <div className="step-content">
                  <div className="step-title">{step.content}</div>
                  {step.result && (step.result.output || step.result.error) && (
                    <div className="step-detail">
                      {step.result.output || step.result.error}
                    </div>
                  )}
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  )
}

// ============ 消息组件 ============
function Message({ message }) {
  const isUser = message.role === 'user'
  
  return (
    <div className={`message ${message.role}`}>
      <div className="message-avatar">
        {isUser ? <Icons.User /> : <Icons.Robot />}
      </div>
      <div className="message-bubble">
        <div style={{ whiteSpace: 'pre-wrap' }}>{message.content}</div>
        {message.steps && message.steps.length > 0 && (
          <div className="steps-container">
            {message.steps.map((step, i) => (
              <div key={i} className={`step ${step.step_type} ${!step.result?.success && step.step_type === 'tool_result' ? 'error' : ''}`}>
                <div className="step-icon">
                  {step.step_type === 'thinking' ? <Icons.Think /> :
                   step.step_type === 'tool_call' ? <Icons.Wrench /> :
                   step.step_type === 'tool_result' ? (
                     step.result?.success !== false ? <Icons.Check /> : <Icons.Cross />
                   ) : '📝'}
                </div>
                <div className="step-content">
                  <div className="step-title">{step.content}</div>
                  {step.result && step.result.output && (
                    <div className="step-detail">{step.result.output}</div>
                  )}
                  {step.result && step.result.error && (
                    <div className="step-detail" style={{ color: 'var(--accent-danger)' }}>{step.result.error}</div>
                  )}
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  )
}

// ============ 欢迎页面 ============
function Welcome({ onQuickAction }) {
  return (
    <div className="welcome">
      <div className="welcome-icon">⚡</div>
      <h1>AI Workbench</h1>
      <p>你的 AI Agent 工作台。支持文件操作、终端命令、代码搜索和多步骤任务自动执行。</p>
      
      <div className="quick-actions">
        <div className="quick-action" onClick={() => onQuickAction('帮我列出当前目录的文件')}>
          <div className="qa-icon">📁</div>
          <div className="qa-title">浏览文件</div>
          <div className="qa-desc">列出目录内容，查看文件结构</div>
        </div>
        <div className="quick-action" onClick={() => onQuickAction('帮我执行 npm --version 查看版本')}>
          <div className="qa-icon">💻</div>
          <div className="qa-title">运行命令</div>
          <div className="qa-desc">执行终端命令并查看结果</div>
        </div>
        <div className="quick-action" onClick={() => onQuickAction('搜索所有 Python 文件中的 import 语句')}>
          <div className="qa-icon">🔍</div>
          <div className="qa-title">搜索代码</div>
          <div className="qa-desc">在项目中搜索代码片段</div>
        </div>
        <div className="quick-action" onClick={() => onQuickAction('帮我创建一个 hello.py 文件，内容是一个简单的 Hello World 程序')}>
          <div className="qa-icon">📝</div>
          <div className="qa-title">创建文件</div>
          <div className="qa-desc">生成代码并写入文件</div>
        </div>
      </div>
    </div>
  )
}

// ============ 主应用 ============
export default function App() {
  const [messages, setMessages] = useState([])
  const [inputValue, setInputValue] = useState('')
  const [isLoading, setIsLoading] = useState(false)
  const [sessions, setSessions] = useState([])
  const [activeSession, setActiveSession] = useState(null)
  const [tools, setTools] = useState([])
  const [currentSteps, setCurrentSteps] = useState([])
  const [allSteps, setAllSteps] = useState([])
  const [connected, setConnected] = useState(false)
  const chatEndRef = useRef(null)
  const wsRef = useRef(null)
  const textareaRef = useRef(null)

  // 初始化
  useEffect(() => {
    loadSessions()
    loadTools()
    connectWebSocket()
  }, [])

  // 自动滚动到底部
  useEffect(() => {
    chatEndRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [messages])

  // 加载会话列表
  const loadSessions = async () => {
    try {
      const res = await fetch(`${API_BASE}/api/sessions`)
      const data = await res.json()
      setSessions(data.sessions)
    } catch (e) {
      console.warn('加载会话失败:', e)
    }
  }

  // 加载工具列表
  const loadTools = async () => {
    try {
      const res = await fetch(`${API_BASE}/api/tools`)
      const data = await res.json()
      setTools(data.tools)
    } catch (e) {
      console.warn('加载工具列表失败:', e)
    }
  }

  // WebSocket 连接
  const connectWebSocket = useCallback(() => {
    try {
      const ws = new WebSocket('ws://localhost:8765/ws/chat')
      
      ws.onopen = () => {
        setConnected(true)
        console.log('WebSocket 已连接')
      }
      
      ws.onclose = () => {
        setConnected(false)
        console.log('WebSocket 已断开')
        // 3秒后重连
        setTimeout(connectWebSocket, 3000)
      }
      
      ws.onmessage = (event) => {
        const data = JSON.parse(event.data)
        
        switch (data.type) {
          case 'status':
            setIsLoading(true)
            break
            
          case 'step':
            setCurrentSteps(prev => [...prev, data.data])
            setAllSteps(prev => [...prev, data.data])
            break
            
          case 'response':
            setMessages(prev => [...prev, {
              role: 'assistant',
              content: data.content,
              steps: [...currentSteps],
            }])
            setCurrentSteps([])
            setIsLoading(false)
            if (data.session_id && !activeSession) {
              setActiveSession(data.session_id)
              loadSessions()
            }
            break
        }
      }
      
      ws.onerror = () => {
        setConnected(false)
      }
      
      wsRef.current = ws
    } catch (e) {
      console.warn('WebSocket 连接失败:', e)
      setConnected(false)
    }
  }, [activeSession, currentSteps])

  // 发送消息
  const sendMessage = useCallback(async (text) => {
    if (!text.trim() || isLoading) return
    
    const message = text.trim()
    setInputValue('')
    setCurrentSteps([])
    
    // 添加用户消息
    setMessages(prev => [...prev, { role: 'user', content: message }])
    setIsLoading(true)
    
    // 通过 WebSocket 发送
    if (wsRef.current?.readyState === WebSocket.OPEN) {
      wsRef.current.send(JSON.stringify({ message }))
    } else {
      // 降级到 HTTP
      try {
        const res = await fetch(`${API_BASE}/api/chat`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ message, session_id: activeSession }),
        })
        const data = await res.json()
        
        setMessages(prev => [...prev, {
          role: 'assistant',
          content: data.response,
          steps: data.steps || [],
        }])
        
        if (data.steps) {
          setAllSteps(prev => [...prev, ...data.steps])
        }
        
        if (data.session_id) {
          setActiveSession(data.session_id)
          loadSessions()
        }
      } catch (e) {
        setMessages(prev => [...prev, {
          role: 'assistant',
          content: '❌ 请求失败：无法连接到后端服务。\n\n请确保后端已启动：\n```\ncd backend\npython main.py\n```',
        }])
      }
    }
    
    setIsLoading(false)
  }, [isLoading, activeSession])

  // 新建会话
  const handleNewSession = async () => {
    setMessages([])
    setActiveSession(null)
    setCurrentSteps([])
    setAllSteps([])
  }

  // 快捷操作
  const handleQuickAction = (message) => {
    sendMessage(message)
  }

  // 键盘事件
  const handleKeyDown = (e) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault()
      sendMessage(inputValue)
    }
  }

  // 自动调整 textarea 高度
  const handleInputChange = (e) => {
    setInputValue(e.target.value)
    const textarea = e.target
    textarea.style.height = 'auto'
    textarea.style.height = Math.min(textarea.scrollHeight, 200) + 'px'
  }

  return (
    <div className="app-layout">
      {/* 侧边栏 */}
      <Sidebar
        sessions={sessions}
        activeSession={activeSession}
        onSelectSession={(id) => setActiveSession(id)}
        onNewSession={handleNewSession}
      />
      
      {/* 主内容区 */}
      <div className="main-content">
        {/* 顶部栏 */}
        <div className="top-bar">
          <div className="title">
            {activeSession ? `会话 ${activeSession}` : 'AI Workbench'}
          </div>
          <div className="status">
            <div className={`status-dot ${connected ? '' : 'disconnected'}`} />
            {connected ? '已连接' : '未连接'}
          </div>
          <div className="spacer" />
          <button className="top-bar-btn" onClick={loadSessions}>
            🔄 刷新
          </button>
          <button className="top-bar-btn" onClick={loadTools}>
            🔧 工具
          </button>
        </div>
        
        {/* 对话区域 */}
        <div className="chat-area">
          {messages.length === 0 ? (
            <Welcome onQuickAction={handleQuickAction} />
          ) : (
            messages.map((msg, i) => (
              <Message key={i} message={msg} />
            ))
          )}
          
          {isLoading && currentSteps.length === 0 && (
            <div className="message assistant">
              <div className="message-avatar"><Icons.Robot /></div>
              <div className="message-bubble">
                <Icons.Spinner />
              </div>
            </div>
          )}
          
          <div ref={chatEndRef} />
        </div>
        
        {/* 输入区域 */}
        <div className="input-area">
          <div className="input-wrapper">
            <textarea
              ref={textareaRef}
              value={inputValue}
              onChange={handleInputChange}
              onKeyDown={handleKeyDown}
              placeholder="输入你的任务或问题... (Enter 发送, Shift+Enter 换行)"
              rows={1}
              disabled={isLoading}
            />
            <button
              className="send-btn"
              onClick={() => sendMessage(inputValue)}
              disabled={!inputValue.trim() || isLoading}
            >
              <Icons.Send />
            </button>
          </div>
          <div className="input-hint">
            AI Workbench v0.1.0 · 支持 Agent 多步任务执行 · 按 Enter 发送消息
          </div>
        </div>
      </div>
      
      {/* 右侧面板 */}
      <RightPanel tools={tools} steps={allSteps} />
    </div>
  )
}
