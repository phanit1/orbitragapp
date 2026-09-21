import { ChangeEvent, FormEvent, useEffect, useRef, useState } from 'react';
import { createRoot } from 'react-dom/client';
import ReactMarkdown from 'react-markdown';
import remarkGfm from 'remark-gfm';
import AdminPanelSettingsOutlinedIcon from '@mui/icons-material/AdminPanelSettingsOutlined';
import ArrowForwardIcon from '@mui/icons-material/ArrowForward';
import AutoAwesomeIcon from '@mui/icons-material/AutoAwesome';
import ChatBubbleOutlineIcon from '@mui/icons-material/ChatBubbleOutline';
import ChevronRightIcon from '@mui/icons-material/ChevronRight';
import ExpandMoreIcon from '@mui/icons-material/ExpandMore';
import GitHubIcon from '@mui/icons-material/GitHub';
import LogoutIcon from '@mui/icons-material/Logout';
import SendIcon from '@mui/icons-material/Send';
import UploadFileIcon from '@mui/icons-material/UploadFile';
import { api, uploadDocument } from './api';
import './styles.css';

type Msg = { id: string; role: 'user' | 'assistant'; content: string };
type ChatResponse = Msg & { conversation_title?: string };
type ChatMode = 'normal' | 'document' | 'github';
type Conv = { id: string; title: string; mode?: ChatMode; updated_at: string };
type Me = { email: string; profile: { full_name: string; role: string } | null; github?: { github_login: string } };
type UploadedDocument = { id: string; filename: string; chunk_count?: number; created_at?: string };

function Auth() {
  const [signup, setSignup] = useState(false);
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [name, setName] = useState('');
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);

  const submit = async (event: FormEvent) => {
    event.preventDefault();
    setBusy(true);
    setError('');
    try {
      const resp = signup
        ? await fetch((import.meta.env.VITE_API_URL || 'http://localhost:8000/api') + '/auth/register', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ email, password, name }) })
        : await fetch((import.meta.env.VITE_API_URL || 'http://localhost:8000/api') + '/auth/login', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ email, password }) });
      const raw = await resp.text();
      let payload: { success?: boolean; data?: { access_token?: string }; error?: { code?: string; message?: string; request_id?: string }; detail?: string; message?: string } = {};
      try {
        payload = raw ? JSON.parse(raw) : {};
      } catch {
        payload = { detail: raw || `Authentication request failed (HTTP ${resp.status}).` };
      }
      setBusy(false);
      if (!resp.ok) {
        const error = payload.error;
        const context = [error?.code, error?.request_id ? `request ${error.request_id}` : undefined].filter(Boolean).join(', ');
        setError(`${error?.message || payload.detail || payload.message || 'Authentication failed'}${context ? ` (${context})` : ''}`);
        return;
      }
      const data = payload.data || {};
      if (!data.access_token) {
        setError('Authentication succeeded but the server did not return an access token.');
        return;
      }
      localStorage.setItem('access_token', data.access_token);
      window.location.reload();
    } catch (err) {
      setBusy(false);
      setError(err instanceof Error ? err.message : 'Authentication failed');
    }
  };

  return (
    <main className="auth">
      <section className="intro">
        <div className="brand"><AutoAwesomeIcon className="brand-mark" />orbit</div>
        <div>
          <small>YOUR AI WORKSPACE</small>
          <h1>Build with<br /><em>clarity.</em></h1>
          <p>Bring GitHub projects and documents into a conversational workspace for your entire team.</p>
        </div>
      </section>
      <section className="auth-form">
        <div className="tabs">
          <button className={!signup ? 'on' : ''} onClick={() => setSignup(false)}>Sign in</button>
          <button className={signup ? 'on' : ''} onClick={() => setSignup(true)}>Create account</button>
        </div>
        <h2>{signup ? 'Create your workspace' : 'Welcome back'}</h2>
        <p>{signup ? 'Start collaborating with your team in minutes.' : 'Sign in to continue to your workspace.'}</p>
        <form onSubmit={submit}>
          {signup && (
            <label>
              Full name
              <input required value={name} onChange={(event) => setName(event.target.value)} placeholder="Alex O'Brien" />
            </label>
          )}
          <label>
            Work email
            <input required type="email" value={email} onChange={(event) => setEmail(event.target.value)} placeholder="you@company.com" />
          </label>
          <label>
            Password
            <input required minLength={6} type="password" value={password} onChange={(event) => setPassword(event.target.value)} placeholder="Password" />
          </label>
          {error && <div className="notice">{error}</div>}
          <button className="primary" disabled={busy}>{busy ? 'Please wait...' : <>{signup ? 'Create account' : 'Sign in'} <ArrowForwardIcon fontSize="small" /></>}</button>
        </form>
      </section>
    </main>
  );
}

function App() {
  const [token, setToken] = useState<string | null>(localStorage.getItem('access_token'));
  useEffect(() => { setToken(localStorage.getItem('access_token')); }, []);
  return token ? <Workspace /> : <Auth />;
}

function Workspace() {
  const [me, setMe] = useState<Me | null>(null);
  const [convs, setConvs] = useState<Conv[]>([]);
  const [active, setActive] = useState('');
  const [messages, setMessages] = useState<Msg[]>([]);
  const [text, setText] = useState('');
  const [admin, setAdmin] = useState(false);
  const [loading, setLoading] = useState(false);
  const bottom = useRef<HTMLDivElement>(null);

  const load = async () => {
    try {
      const [m, c] = await Promise.all([api<Me>('/me'), api<Conv[]>('/conversations')]);
      setMe(m);
      setConvs(c);
      if (c[0]) setActive(c[0].id);
    } catch (error) {
      console.error(error);
    }
  };

  useEffect(() => { void load(); }, []);
  useEffect(() => {
    if (active) api<Msg[]>(`/conversations/${active}/messages`).then(setMessages).catch(console.error);
    else setMessages([]);
  }, [active]);
  useEffect(() => { bottom.current?.scrollIntoView({ behavior: 'smooth' }); }, [messages]);

  const makeConversation = async (mode: ChatMode = 'normal') => {
    const conversation = await api<Conv>('/conversations', { method: 'POST', body: JSON.stringify({ mode }) });
    setConvs((items) => [conversation, ...items]);
    setActive(conversation.id);
    setMessages([]);
    return conversation;
  };

  const send = async (event: FormEvent) => {
    event.preventDefault();
    if (!text.trim() || loading) return;

    const value = text.trim();
    const pendingMessageId = `pending-${Date.now()}`;
    setText('');
    setMessages((items) => [...items, { id: pendingMessageId, role: 'user', content: value }]);
    setLoading(true);

    try {
      const conversation = active ? undefined : await makeConversation();
      const conversationId = active || conversation?.id;
      if (!conversationId) throw new Error('Could not start a conversation. Please check the backend server.');
      const answer = await api<ChatResponse>('/chat', {
        method: 'POST',
        body: JSON.stringify({ conversation_id: conversationId, message: value })
      });
      setMessages((items) => [...items, answer]);
      setConvs((items) => items.map((conversationItem) => (
        conversationItem.id === conversationId ? { ...conversationItem, title: answer.conversation_title || conversationItem.title } : conversationItem
      )));
    } catch (error) {
      setMessages((items) => [
        ...items,
        { id: 'err', role: 'assistant', content: `Sorry, ${error instanceof Error ? error.message : 'the request failed'}` }
      ]);
    } finally {
      setLoading(false);
    }
  };

  const github = async () => {
    try {
      const { url } = await api<{ url: string }>('/github/authorize');
      window.location.assign(url);
    } catch (error) {
      alert(error instanceof Error ? error.message : 'Could not start GitHub authorization');
    }
  };

  const logout = () => {
    localStorage.removeItem('access_token');
    window.location.reload();
  };

  const activeMode: ChatMode = convs.find((conversation) => conversation.id === active)?.mode || 'normal';
  const chatModes: ChatMode[] = ['normal', 'document', 'github'];

  return (
    <div className="layout">
      <aside>
        <div className="brand"><AutoAwesomeIcon className="brand-mark" />orbit</div>
        <div className="session-list">
        {chatModes.map((mode) => (
          <div className="conversation-group" key={mode}>
            <nav>
              {convs.filter((conversation) => (conversation.mode || 'normal') === mode).map((conversation) => (
                <button key={conversation.id} className={active === conversation.id && !admin ? 'selected' : ''} onClick={() => { setAdmin(false); setActive(conversation.id); }}>
                  <ModeIcon mode={mode} /><span>{conversation.title}</span>
                </button>
              ))}
            </nav>
          </div>
        ))}
        </div>
        <div className="side-bottom">
          <button className="github" onClick={github}>
            <GitHubIcon className="sidebar-icon github-logo" />
            <span><b>{me?.github ? 'GitHub connected' : 'Connect GitHub'}</b><small>{me?.github ? `@${me.github.github_login}` : 'Import repositories'}</small></span>
            <ChevronRightIcon className="sidebar-icon" fontSize="small" />
          </button>
          <button className="account" onClick={() => setAdmin(!admin)}>
            <b>{initials(me?.profile?.full_name || me?.email)}</b><span><strong>{me?.profile?.full_name || me?.email}</strong><small>{admin ? 'Admin console' : 'Workspace settings'}</small></span><ExpandMoreIcon className="sidebar-icon" fontSize="small" />
          </button>
          <button className="logout" onClick={logout}><LogoutIcon fontSize="small" /> Sign out</button>
        </div>
      </aside>
      <main className="content">
        <header>
          <span>Workspace / <b>{admin ? 'Admin console' : 'Conversations'}</b></span>
          <button onClick={() => setAdmin(!admin)}>{admin ? <><ChatBubbleOutlineIcon fontSize="small" /> Open chat</> : <><AdminPanelSettingsOutlinedIcon fontSize="small" /> Admin dashboard</>}</button>
        </header>
        {admin ? <Admin me={me} github={github} /> : (
          <section className={`chat${messages.length > 0 || loading ? ' has-messages' : ''}`}>
            {messages.length === 0 && !loading && <>
              <div className="welcome">
                <div><AutoAwesomeIcon /></div>
                <h2>What can I help you build?</h2>
                <p>{activeMode === 'document' ? 'Ask questions about your uploaded documents.' : activeMode === 'github' ? 'Ask questions about your connected GitHub repositories.' : 'Ask general project and engineering questions.'}</p>
              </div>
              <div className="suggest">
                <button onClick={() => setText('Summarize the latest changes in my project')}>Summarize latest changes</button>
                <button onClick={() => setText('Explain the uploaded document')}>Explain uploaded document</button>
                <button onClick={() => setText('Review recent code for issues')}>Review code for issues</button>
              </div>
            </>}
            {activeMode === 'document' && <DocumentUpload />}
            <div className="messages">
              {messages.map((message) => (
                <article key={message.id} className={message.role}>
                  <i>{message.role === 'user' ? initials(me?.profile?.full_name || me?.email) : <AutoAwesomeIcon fontSize="small" />}</i>
                  {message.role === 'assistant' ? (
                    <div className="markdown"><ReactMarkdown remarkPlugins={[remarkGfm]}>{message.content}</ReactMarkdown></div>
                  ) : <div>{message.content}</div>}
                </article>
              ))}
              {loading && <article className="assistant"><i><AutoAwesomeIcon fontSize="small" /></i><div className="typing">Orbit is thinking<span>...</span></div></article>}
              <div ref={bottom} />
            </div>
            <form className="composer" onSubmit={send}>
              <textarea
                value={text}
                onChange={(event) => setText(event.target.value)}
                onKeyDown={(event) => {
                  if (event.key === 'Enter' && !event.shiftKey) {
                    event.preventDefault();
                    (event.currentTarget.form as HTMLFormElement).requestSubmit();
                  }
                }}
                placeholder="Message Orbit..."
                rows={1}
              />
              <button disabled={loading} title="Send message" aria-label="Send message"><SendIcon fontSize="small" /></button>
            </form>
            <p className="disclaimer">Orbit may make mistakes. Check important information.</p>
          </section>
        )}
      </main>
    </div>
  );
}

function DocumentUpload() {
  const [documents, setDocuments] = useState<UploadedDocument[]>([]);
  const [status, setStatus] = useState('');
  const [uploading, setUploading] = useState(false);
  const input = useRef<HTMLInputElement>(null);

  useEffect(() => {
    let active = true;
    api<UploadedDocument[]>('/documents')
      .then((items) => { if (active) setDocuments(items); })
      .catch((error) => { if (active) setStatus(error instanceof Error ? error.message : 'Could not load documents'); });
    return () => { active = false; };
  }, []);

  const onFile = async (event: ChangeEvent<HTMLInputElement>) => {
    const file = event.target.files?.[0];
    if (!file) return;
    setUploading(true);
    setStatus(`Uploading ${file.name}...`);
    try {
      const document = await uploadDocument<UploadedDocument>(file);
      setDocuments((items) => [document, ...items]);
      setStatus(`${document.filename} indexed into ${document.chunk_count ?? 0} chunks.`);
      if (input.current) input.current.value = '';
    } catch (error) {
      setStatus(error instanceof Error ? error.message : 'Upload failed');
    } finally {
      setUploading(false);
    }
  };

  return (
    <div className="documents">
      <input ref={input} type="file" onChange={onFile} accept=".pdf,.docx,.txt,.md,.csv,.json,.py,.js,.ts,.html,.css" />
      <button type="button" className="upload-button" disabled={uploading} onClick={() => input.current?.click()}>
        <UploadFileIcon fontSize="small" /> {uploading ? 'Indexing...' : 'Upload document'}
      </button>
      <div className="document-list">
        {documents.slice(0, 4).map((document) => <span key={document.id} className="document-chip">{document.filename}</span>)}
      </div>
      {status && <small className="upload-status">{status}</small>}
    </div>
  );
}

function ModeIcon({ mode }: { mode: ChatMode }) {
  if (mode === 'normal') return <ChatBubbleOutlineIcon className="mode-icon normal" aria-hidden="true" />;
  if (mode === 'document') return <UploadFileIcon className="mode-icon document" aria-hidden="true" />;
  return <GitHubIcon className="mode-icon github" aria-hidden="true" />;
}

function Admin({ me, github }: { me: Me | null; github: () => void }) {
  return (
    <section className="admin">
      <div className="admin-title">
        <div><small>ADMIN CONSOLE</small><h2>Workspace overview</h2><p>Manage your team, repository access, and activity.</p></div>
        <button className="primary" onClick={() => alert('Invite flow is ready to connect to your email provider.')}>Invite member <ArrowForwardIcon fontSize="small" /></button>
      </div>
      <div className="stats">
        <Card label="TEAM MEMBERS" value="1" sub="Start inviting your team" />
        <Card label="CONNECTED REPOS" value={me?.github ? 'Connected' : '0'} sub={me?.github ? `@${me.github.github_login}` : 'GitHub integration'} />
        <Card label="YOUR ROLE" value={me?.profile?.role === 'admin' ? 'Admin' : 'Member'} sub="Workspace access" />
      </div>
      <div className="admin-cards">
        <article>
          <h3>GitHub integration</h3>
          <p>{me?.github ? `GitHub account @${me.github.github_login} is connected. Orbit can use repository metadata as chat context.` : 'Connect GitHub to let Orbit ground its answers in your repositories.'}</p>
          <button onClick={github}>{me?.github ? 'Reconnect GitHub' : 'Connect GitHub'}</button>
        </article>
        <article>
          <h3>Workspace owner</h3>
          <div className="owner"><b>{initials(me?.profile?.full_name || me?.email)}</b><span><strong>{me?.profile?.full_name || 'Workspace user'}</strong><small>{me?.email}</small></span><em>{me?.profile?.role || 'member'}</em></div>
        </article>
      </div>
    </section>
  );
}

function Card({ label, value, sub }: { label: string; value: string; sub: string }) {
  return <article><small>{label}</small><strong>{value}</strong><span>{sub}</span></article>;
}

function initials(value?: string) {
  return (value || 'Orbit User').split(' ').map((part) => part[0]).slice(0, 2).join('').toUpperCase();
}

createRoot(document.getElementById('root')!).render(<App />);
