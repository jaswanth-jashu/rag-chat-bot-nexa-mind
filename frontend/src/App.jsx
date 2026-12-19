import { useState, useEffect, useRef } from "react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import { api } from "./services/api";
import { AuthScreen } from "./components/AuthScreen";
import { ProfileModal } from "./components/ProfileModal";
import { DocumentPreviewModal } from "./components/DocumentPreviewModal";
import "./App.css";

// Helper component for rendered code blocks with Copy button
function CodeBlock({ language, value }) {
  const [copied, setCopied] = useState(false);

  const handleCopy = () => {
    navigator.clipboard.writeText(value);
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  };

  return (
    <div className="code-block-container">
      <div className="code-block-header">
        <span className="code-lang">{language || "code"}</span>
        <button className="copy-code-btn" onClick={handleCopy} title="Copy code snippet">
          {copied ? "✓ Copied!" : "Copy"}
        </button>
      </div>
      <pre className="code-block-pre">
        <code>{value}</code>
      </pre>
    </div>
  );
}

// Deduplicates citations by filename and page_number
function getDeduplicatedSources(sources) {
  if (!sources || !Array.isArray(sources) || sources.length === 0) return [];
  const seen = new Set();
  const result = [];
  for (const s of sources) {
    const pageKey = s.page_number && s.page_number > 0 ? s.page_number : "nopage";
    const key = `${s.filename}_${pageKey}`;
    if (!seen.has(key)) {
      seen.add(key);
      result.push(s);
    }
  }
  return result;
}

function App() {
  // Auth state
  const [user, setUser] = useState(api.getUser());
  const [showProfile, setShowProfile] = useState(false);

  // Chat and conversation states
  const [messages, setMessages] = useState([]);
  const [input, setInput] = useState("");
  const [loading, setLoading] = useState(false);
  const [conversationId, setConversationId] = useState(null);
  const [conversations, setConversations] = useState([]);
  const [editingConvId, setEditingConvId] = useState(null);
  const [editingTitle, setEditingTitle] = useState("");

  // Document management states
  const [documents, setDocuments] = useState([]);
  const [uploading, setUploading] = useState(false);
  const [uploadStatus, setUploadStatus] = useState({ type: "", message: "" });
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [isDragging, setIsDragging] = useState(false);
  const [previewDocId, setPreviewDocId] = useState(null);
  const [previewCitation, setPreviewCitation] = useState(null);

  const chatEndRef = useRef(null);
  const textareaRef = useRef(null);

  // Auto-scroll to bottom of chat
  const scrollToBottom = () => {
    chatEndRef.current?.scrollIntoView({ behavior: "smooth" });
  };

  useEffect(() => {
    scrollToBottom();
  }, [messages, loading]);

  // Adjust textarea height dynamically
  useEffect(() => {
    if (textareaRef.current) {
      textareaRef.current.style.height = "auto";
      textareaRef.current.style.height = `${Math.min(textareaRef.current.scrollHeight, 180)}px`;
    }
  }, [input]);

  // Listen for auth expiration events
  useEffect(() => {
    const handleExpired = () => {
      setUser(null);
    };
    window.addEventListener("nexamind_auth_expired", handleExpired);
    return () => window.removeEventListener("nexamind_auth_expired", handleExpired);
  }, []);

  // Fetch documents and conversations when authenticated
  const fetchDocuments = async () => {
    if (!user) return;
    try {
      const data = await api.getDocuments();
      setDocuments(data.documents || []);
    } catch (err) {
      console.error("Failed to fetch documents:", err);
    }
  };

  const fetchConversations = async () => {
    if (!user) return;
    try {
      const data = await api.getConversations();
      setConversations(data || []);
    } catch (err) {
      console.error("Failed to fetch conversations:", err);
    }
  };

  useEffect(() => {
    if (user) {
      fetchDocuments();
      fetchConversations();
    }
  }, [user]);

  // Handle successful login
  const handleAuthSuccess = (authenticatedUser) => {
    setUser(authenticatedUser);
    setMessages([]);
    setConversationId(null);
  };

  const handleLogout = async () => {
    await api.logout();
    setUser(null);
    setShowProfile(false);
    setMessages([]);
    setConversationId(null);
    setDocuments([]);
    setConversations([]);
  };

  // Load specific conversation history
  const handleSelectConversation = async (convId) => {
    if (loading || convId === conversationId) return;
    setLoading(true);
    try {
      const conv = await api.getConversation(convId);
      setConversationId(conv.id);
      const loadedMessages = (conv.messages || []).map((m) => ({
        role: m.role,
        content: m.content,
        mode: m.mode,
        sources: m.sources || []
      }));
      setMessages(loadedMessages);
      setSidebarOpen(false);
    } catch (err) {
      alert(`Could not load conversation: ${err.message}`);
    } finally {
      setLoading(false);
    }
  };

  // Reset conversation to start New Chat
  const handleNewChat = () => {
    setMessages([]);
    setConversationId(null);
    setInput("");
    if (textareaRef.current) {
      textareaRef.current.style.height = "auto";
    }
    setSidebarOpen(false);
  };

  // Conversation rename
  const handleStartRename = (conv) => {
    setEditingConvId(conv.id);
    setEditingTitle(conv.title);
  };

  const handleSaveRename = async (convId) => {
    if (!editingTitle.trim()) return;
    try {
      await api.updateConversation(convId, editingTitle.trim());
      setEditingConvId(null);
      fetchConversations();
    } catch (err) {
      alert(`Rename failed: ${err.message}`);
    }
  };

  // Delete conversation
  const handleDeleteConversation = async (e, convId) => {
    e.stopPropagation();
    if (!window.confirm("Are you sure you want to delete this conversation?")) return;
    try {
      await api.deleteConversation(convId);
      if (conversationId === convId) {
        handleNewChat();
      }
      fetchConversations();
    } catch (err) {
      alert(`Failed to delete conversation: ${err.message}`);
    }
  };

  // Handle File Upload
  const uploadFile = async (file) => {
    if (!file) return;

    setUploading(true);
    setUploadStatus({ type: "info", message: `Uploading ${file.name}...` });

    try {
      const data = await api.uploadDocument(file);
      setUploadStatus({
        type: "success",
        message: `✓ ${data.filename} indexed (${data.chunks_created} chunks)`,
      });
      fetchDocuments();
    } catch (err) {
      setUploadStatus({
        type: "error",
        message: `✕ ${err.message}`,
      });
    } finally {
      setUploading(false);
      setTimeout(() => {
        setUploadStatus({ type: "", message: "" });
      }, 4000);
    }
  };

  const handleFileInputChange = (e) => {
    const file = e.target.files[0];
    if (file) {
      uploadFile(file);
      e.target.value = "";
    }
  };

  const handleDragOver = (e) => {
    e.preventDefault();
    setIsDragging(true);
  };

  const handleDragLeave = (e) => {
    e.preventDefault();
    setIsDragging(false);
  };

  const handleDrop = (e) => {
    e.preventDefault();
    setIsDragging(false);
    if (e.dataTransfer.files && e.dataTransfer.files[0]) {
      uploadFile(e.dataTransfer.files[0]);
    }
  };

  // Delete document
  const handleDeleteDocument = async (docId, filename) => {
    if (!window.confirm(`Are you sure you want to delete "${filename}"?`)) return;

    try {
      await api.deleteDocument(docId);
      fetchDocuments();
    } catch (err) {
      alert(`Delete Error: ${err.message}`);
    }
  };

  const handleOpenDocumentPreview = (doc, citation = null) => {
    if (!doc || !doc.document_id) return;
    setPreviewDocId(doc.document_id);
    setPreviewCitation(citation || { filename: doc.filename, page_number: null, snippet: "" });
  };

  // Send query to backend
  const handleSendQuery = async (queryText) => {
    const question = (queryText || input).trim();
    if (!question || loading) return;

    setMessages((prev) => [
      ...prev,
      {
        role: "user",
        content: question,
      },
    ]);

    setInput("");
    if (textareaRef.current) {
      textareaRef.current.style.height = "auto";
    }
    setLoading(true);

    try {
      const data = await api.sendChat(question, conversationId);

      if (data.conversation_id) {
        setConversationId(data.conversation_id);
      }

      setMessages((prev) => [
        ...prev,
        {
          role: "assistant",
          content: data.answer,
          mode: data.mode,
          sources: data.sources || [],
        },
      ]);

      // Refresh conversations list to update titles and message counts
      fetchConversations();
    } catch (error) {
      setMessages((prev) => [
        ...prev,
        {
          role: "assistant",
          content: `❌ **Error**: ${error.message || "Unable to reach the AI assistant. Please try again."}`,
          mode: "error",
          sources: [],
        },
      ]);
    } finally {
      setLoading(false);
    }
  };

  const handleKeyDown = (e) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      handleSendQuery();
    }
  };

  // Quick Prompt Recommendations
  const quickPrompts = [
    "Summarize my documents",
    "What are the key points?",
    "Compare the uploaded documents",
    "Explain this topic simply",
  ];

  // If unauthenticated, render AuthScreen
  if (!user) {
    return <AuthScreen onAuthSuccess={handleAuthSuccess} />;
  }

  return (
    <div className="app-layout">
      {/* Mobile Drawer Overlay */}
      {sidebarOpen && (
        <div
          className="sidebar-overlay"
          onClick={() => setSidebarOpen(false)}
        />
      )}

      {/* LEFT SIDEBAR */}
      <aside className={`sidebar ${sidebarOpen ? "open" : ""}`}>
        <div className="sidebar-header">
          <div className="brand">
            <span className="brand-logo">✦</span>
            <span className="brand-title">NexaMind</span>
          </div>
          <button
            className="mobile-close-btn"
            onClick={() => setSidebarOpen(false)}
            title="Close sidebar"
          >
            ✕
          </button>
        </div>

        {/* User Profile Summary Card */}
        <div className="sidebar-user-card" onClick={() => setShowProfile(true)} title="View Profile">
          <div className="user-card-avatar">
            {user.name ? user.name[0].toUpperCase() : "👤"}
          </div>
          <div className="user-card-info">
            <span className="user-card-name">{user.name || "User"}</span>
            <span className="user-card-email">{user.email || user.phone}</span>
          </div>
          <span className="user-card-gear">⚙️</span>
        </div>

        <button className="new-chat-btn" onClick={handleNewChat}>
          <span className="plus-icon">+</span> New Chat
        </button>

        {/* CONVERSATION HISTORY SECTION */}
        <div className="sidebar-section conversations-section">
          <div className="section-title">
            <span>CHATS ({conversations.length})</span>
          </div>
          <div className="conversation-list">
            {conversations.length === 0 ? (
              <div className="empty-notice">No past conversations.</div>
            ) : (
              conversations.map((conv) => (
                <div
                  key={conv.id}
                  className={`conv-item ${conv.id === conversationId ? "active" : ""}`}
                  onClick={() => handleSelectConversation(conv.id)}
                >
                  <span className="conv-icon">💬</span>
                  {editingConvId === conv.id ? (
                    <input
                      type="text"
                      className="conv-rename-input"
                      value={editingTitle}
                      onChange={(e) => setEditingTitle(e.target.value)}
                      onBlur={() => handleSaveRename(conv.id)}
                      onKeyDown={(e) => {
                        if (e.key === "Enter") handleSaveRename(conv.id);
                        if (e.key === "Escape") setEditingConvId(null);
                      }}
                      autoFocus
                      onClick={(e) => e.stopPropagation()}
                    />
                  ) : (
                    <span className="conv-title" title={conv.title}>
                      {conv.title}
                    </span>
                  )}
                  <div className="conv-actions">
                    <button
                      className="conv-btn-icon"
                      title="Rename"
                      onClick={(e) => {
                        e.stopPropagation();
                        handleStartRename(conv);
                      }}
                    >
                      ✏️
                    </button>
                    <button
                      className="conv-btn-icon"
                      title="Delete"
                      onClick={(e) => handleDeleteConversation(e, conv.id)}
                    >
                      🗑️
                    </button>
                  </div>
                </div>
              ))
            )}
          </div>
        </div>

        {/* DOCUMENTS SECTION */}
        <div className="sidebar-section documents-section">
          <div className="section-title">
            <span>DOCUMENTS ({documents.length})</span>
          </div>

          {/* Upload Drop Zone */}
          <div
            className={`upload-dropzone ${isDragging ? "dragging" : ""} ${uploading ? "uploading" : ""}`}
            onDragOver={handleDragOver}
            onDragLeave={handleDragLeave}
            onDrop={handleDrop}
          >
            <label className="upload-label">
              <span className="upload-icon">📁</span>
              <span className="upload-text">
                {uploading
                  ? "Indexing file..."
                  : "Click or drag documents here"}
              </span>
              <span className="upload-hint">PDF, DOCX, TXT, MD (Max 10MB)</span>
              <input
                type="file"
                accept=".pdf,.docx,.txt,.md"
                onChange={handleFileInputChange}
                disabled={uploading}
                hidden
              />
            </label>
          </div>

          {uploadStatus.message && (
            <div className={`upload-status-badge ${uploadStatus.type}`}>
              {uploadStatus.message}
            </div>
          )}

          {/* Uploaded Document List */}
          <div className="document-list">
            {documents.length === 0 ? (
              <div className="empty-docs-notice">
                No documents uploaded yet.
              </div>
            ) : (
              documents.map((doc) => (
                <div
                  key={doc.document_id}
                  className="doc-card"
                  onClick={() => handleOpenDocumentPreview(doc)}
                  role="button"
                  tabIndex={0}
                  onKeyDown={(event) => {
                    if (event.key === "Enter" || event.key === " ") {
                      event.preventDefault();
                      handleOpenDocumentPreview(doc);
                    }
                  }}
                >
                  <div className="doc-card-icon">
                    {doc.file_type === "pdf"
                      ? "📕"
                      : doc.file_type === "docx"
                        ? "📘"
                        : doc.file_type === "md"
                          ? "📝"
                          : "📄"}
                  </div>
                  <div className="doc-card-details">
                    <span className="doc-card-name" title={doc.filename}>
                      {doc.filename}
                    </span>
                    <span className="doc-card-meta">
                      {doc.file_type.toUpperCase()} • {doc.chunk_count} chunk
                      {doc.chunk_count === 1 ? "" : "s"}
                    </span>
                  </div>
                  {!doc.is_legacy && doc.document_id !== "legacy_resume" && doc.document_id !== "legacy" ? (
                    <button
                      className="doc-card-delete-btn"
                      onClick={() =>
                        handleDeleteDocument(doc.document_id, doc.filename)
                      }
                      title="Delete document"
                    >
                      🗑️
                    </button>
                  ) : (
                    <span className="protected-tag" title="Baseline Document">
                      Protected
                    </span>
                  )}
                </div>
              ))
            )}
          </div>
        </div>
      </aside>

      {/* MAIN CHAT CANVAS */}
      <main className="chat-canvas">
        {/* TOP HEADER */}
        <header className="chat-header">
          <button
            className="mobile-hamburger-btn"
            onClick={() => setSidebarOpen(true)}
            aria-label="Open Menu"
          >
            ☰
          </button>
          <div className="header-info">
            <h2 className="header-title">NexaMind Assistant</h2>
            <span className="header-badge">Groq • ChromaDB</span>
          </div>
          <div className="header-right">
            <button className="header-profile-btn" onClick={() => setShowProfile(true)}>
              <span className="profile-dot"></span>
              {user.name || "Account"}
            </button>
            <button className="header-new-chat" onClick={handleNewChat}>
              + New
            </button>
          </div>
        </header>

        {/* CHAT MESSAGES / EMPTY STATE */}
        <div className="messages-container">
          {messages.length === 0 ? (
            <div className="empty-state">
              <div className="empty-state-logo">✦</div>
              <h1 className="empty-state-heading">
                NexaMind
              </h1>
              <p className="empty-state-subtext">
                Welcome, {user.name || "friend"}! Upload documents and ask questions grounded strictly in your files — or ask general questions when your documents don't contain the answer.
              </p>

              <div className="quick-prompts-grid">
                {quickPrompts.map((promptText, idx) => (
                  <button
                    key={idx}
                    className="quick-prompt-card"
                    onClick={() => handleSendQuery(promptText)}
                  >
                    <span className="quick-prompt-icon">💡</span>
                    <span className="quick-prompt-text">{promptText}</span>
                  </button>
                ))}
              </div>
            </div>
          ) : (
            messages.map((msg, index) => (
              <div
                key={index}
                className={`message-bubble-row ${msg.role}`}
              >
                <div className="avatar-cell">
                  {msg.role === "assistant" ? (
                    <div className="ai-avatar">✦</div>
                  ) : (
                    <div className="user-avatar">
                      {user.name ? user.name[0].toUpperCase() : "👤"}
                    </div>
                  )}
                </div>

                <div className="message-content-cell">
                  <div className="message-header-meta">
                    <span className="sender-name">
                      {msg.role === "assistant" ? "NexaMind" : "You"}
                    </span>
                    {msg.mode && (
                      <span className={`mode-pill ${msg.mode}`}>
                        {msg.mode === "rag"
                          ? "📄 Document-grounded"
                          : msg.mode === "general"
                            ? "🌐 General knowledge"
                            : "⚠️ System"}
                      </span>
                    )}
                  </div>

                  <div className="markdown-body">
                    {msg.role === "user" ? (
                      <p>{msg.content}</p>
                    ) : (
                      <ReactMarkdown
                        remarkPlugins={[remarkGfm]}
                        components={{
                          code({ node, inline, className, children, ...props }) {
                            const match = /language-(\w+)/.exec(className || "");
                            return !inline && match ? (
                              <CodeBlock
                                language={match[1]}
                                value={String(children).replace(/\n$/, "")}
                              />
                            ) : !inline ? (
                              <CodeBlock
                                language=""
                                value={String(children).replace(/\n$/, "")}
                              />
                            ) : (
                              <code className={className} {...props}>
                                {children}
                              </code>
                            );
                          },
                        }}
                      >
                        {msg.content}
                      </ReactMarkdown>
                    )}
                  </div>

                  {/* RAG Source Citations Display */}
                  {msg.mode === "rag" &&
                    msg.sources &&
                    msg.sources.length > 0 && (
                      <div className="sources-container">
                        <div className="sources-header">Sources</div>
                        <div className="sources-pills-list">
                          {getDeduplicatedSources(msg.sources).map(
                            (src, sIdx) => (
                              <button
                                key={sIdx}
                                type="button"
                                className="source-pill"
                                onClick={() => {
                                  const matchedDocument = documents.find(
                                    (doc) => doc.document_id === src.document_id
                                  );
                                  handleOpenDocumentPreview(
                                    matchedDocument || { document_id: src.document_id, filename: src.filename },
                                    src
                                  );
                                }}
                                title="Open cited document passage"
                              >
                                <span className="source-icon">📄</span>
                                <span className="source-filename">
                                  {src.filename}
                                </span>
                                {src.page_number && src.page_number > 0 ? (
                                  <span className="source-page">
                                    — Page {src.page_number}
                                  </span>
                                ) : null}
                              </button>
                            )
                          )}
                        </div>
                      </div>
                    )}
                </div>
              </div>
            ))
          )}

          {loading && (
            <div className="message-bubble-row assistant loading-row">
              <div className="avatar-cell">
                <div className="ai-avatar pulse">✦</div>
              </div>
              <div className="message-content-cell">
                <div className="typing-indicator">
                  <span></span>
                  <span></span>
                  <span></span>
                </div>
              </div>
            </div>
          )}
          <div ref={chatEndRef} />
        </div>

        {/* BOTTOM INPUT COMPOSER */}
        <div className="composer-container">
          <div className="composer-box">
            <textarea
              ref={textareaRef}
              className="composer-textarea"
              placeholder="Ask anything about your documents or general topics..."
              rows={1}
              value={input}
              onChange={(e) => setInput(e.target.value)}
              onKeyDown={handleKeyDown}
              disabled={loading}
            />
            <button
              className="composer-send-btn"
              onClick={() => handleSendQuery()}
              disabled={loading || !input.trim()}
              title="Send Message"
            >
              ➤
            </button>
          </div>
          <div className="composer-footer-note">
            NexaMind retrieves strictly from your authenticated documents, or falls back to general AI knowledge.
          </div>
        </div>
      </main>

      {/* USER PROFILE MODAL */}
      {showProfile && (
        <ProfileModal
          user={user}
          onClose={() => setShowProfile(false)}
          onUserUpdated={(updated) => setUser(updated)}
          onLogout={handleLogout}
        />
      )}

      {previewDocId && (
        <DocumentPreviewModal
          documentId={previewDocId}
          citation={previewCitation}
          onClose={() => {
            setPreviewDocId(null);
            setPreviewCitation(null);
          }}
        />
      )}
    </div>
  );
}

export default App;