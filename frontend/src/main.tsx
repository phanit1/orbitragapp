import { ChangeEvent, FormEvent, useEffect, useRef, useState } from 'react';
import { createRoot } from 'react-dom/client';
import ReactMarkdown from 'react-markdown';
import remarkGfm from 'remark-gfm';
import AdminPanelSettingsOutlinedIcon from '@mui/icons-material/AdminPanelSettingsOutlined';
import AddIcon from '@mui/icons-material/Add';
import ArrowForwardIcon from '@mui/icons-material/ArrowForward';
import AutoAwesomeIcon from '@mui/icons-material/AutoAwesome';
import ChatBubbleOutlineIcon from '@mui/icons-material/ChatBubbleOutline';
import ChevronRightIcon from '@mui/icons-material/ChevronRight';
import ExpandMoreIcon from '@mui/icons-material/ExpandMore';
import GitHubIcon from '@mui/icons-material/GitHub';
import LogoutIcon from '@mui/icons-material/Logout';
import MoreHorizIcon from '@mui/icons-material/MoreHoriz';
import EditOutlinedIcon from '@mui/icons-material/EditOutlined';
import DeleteOutlineIcon from '@mui/icons-material/DeleteOutline';
import ContentCopyIcon from '@mui/icons-material/ContentCopy';
import CheckIcon from '@mui/icons-material/Check';
import SendIcon from '@mui/icons-material/Send';
import UploadFileIcon from '@mui/icons-material/UploadFile';
import { API_BASE, api, uploadDocument } from './api';
import './styles.css';

type Msg = { id: string; role: 'user' | 'assistant'; content: string };
type ChatResponse = Msg & { conversation_title?: string };
type ChatMode = 'normal' | 'document' | 'github';
type Conv = { id: string; title: string; mode?: ChatMode; updated_at: string };
type Me = { email: string; profile: { full_name: string; role: string } | null; github?: { github_login: string } };
type UploadedDocument = { id: string; filename: string; chunk_count?: number; created_at?: string };
type TeamMember = { id: string; email: string; full_name: string; role: string };
type TeamInvite = { id: string; email: string; role: string; status: string; invite_url: string; created_at?: string; expires_at?: string };

function Auth() {
  const inviteToken = new URLSearchParams(window.location.search).get('invite_token') || '';
  const [signup, setSignup] = useState(Boolean(inviteToken));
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
        ? await fetch(API_BASE + '/auth/register', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ email, password, name, invite_token: inviteToken || undefined }) })
        : await fetch(API_BASE + '/auth/login', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ email, password }) });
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
      if (inviteToken) window.history.replaceState({}, '', window.location.pathname);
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
          <ul className="landing-features">
            <li><GitHubIcon fontSize="small" /><span><strong>Chat with your code</strong> — connect GitHub with OAuth and ask questions grounded in your repositories.</span></li>
            <li><UploadFileIcon fontSize="small" /><span><strong>Chat with your documents</strong> — upload files and get RAG answers from your own knowledge base.</span></li>
            <li><ChatBubbleOutlineIcon fontSize="small" /><span><strong>Built for teams</strong> — shared workspaces, member invitations and an admin dashboard.</span></li>
          </ul>
          <div className="landing-demo" aria-label="Example Orbit conversation">
            <div className="demo-q">How does authentication work in this repo?</div>
            <div className="demo-a">JWT access tokens are issued by the FastAPI backend after login, and GitHub OAuth is handled server-side so tokens never reach the browser.</div>
          </div>
          <div className="landing-stack" aria-label="Technology stack">
            {['React', 'FastAPI', 'MongoDB Atlas', 'Google Gemini', 'RAG', 'GitHub OAuth', 'JWT'].map((tech) => <span key={tech}>{tech}</span>)}
          </div>
          <p className="landing-built">Built by <a href="https://phaneendhar-portfolio.vercel.app" target="_blank" rel="noreferrer">Thota Phaneendhar</a> · Full Stack &amp; AI Developer</p>
        </div>
      </section>
      <section className="auth-form">
        <div className="tabs">
          <button className={!signup ? 'on' : ''} onClick={() => setSignup(false)}>Sign in</button>
          <button className={signup ? 'on' : ''} onClick={() => setSignup(true)}>Create account</button>
        </div>
        <h2>{signup ? 'Create your workspace' : 'Welcome back'}</h2>
        <p>{inviteToken ? 'Complete your account to join the workspace.' : signup ? 'Start collaborating with your team in minutes.' : 'Sign in to continue to your workspace.'}</p>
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
  const [openConversationMenu, setOpenConversationMenu] = useState<string | null>(null);
  const [composerUploadStatus, setComposerUploadStatus] = useState('');
  const [copiedMessageId, setCopiedMessageId] = useState<string | null>(null);
  const bottom = useRef<HTMLDivElement>(null);
  const composerUploadInput = useRef<HTMLInputElement>(null);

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

  const startNewChat = async () => {
    if (loading) return;
    setAdmin(false);
    try {
      await makeConversation(activeMode);
    } catch (error) {
      alert(error instanceof Error ? error.message : 'Could not create a new chat');
    }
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

  const handleComposerUpload = async (event: ChangeEvent<HTMLInputElement>) => {
    const file = event.target.files?.[0];
    if (!file) return;
    try {
      const document = await uploadDocument<UploadedDocument>(file);
      setComposerUploadStatus(`${document.filename} uploaded and ready for questions.`);
      if (composerUploadInput.current) composerUploadInput.current.value = '';
    } catch (error) {
      setComposerUploadStatus(error instanceof Error ? error.message : 'Upload failed');
    }
  };

  const copyMessage = async (message: Msg) => {
    try {
      await navigator.clipboard.writeText(message.content);
    } catch {
      const field = document.createElement('textarea');
      field.value = message.content;
      field.style.position = 'fixed';
      field.style.opacity = '0';
      document.body.appendChild(field);
      field.select();
      document.execCommand('copy');
      field.remove();
    }
    setCopiedMessageId(message.id);
    window.setTimeout(() => setCopiedMessageId((id) => id === message.id ? null : id), 1800);
  };

  const logout = () => {
    localStorage.removeItem('access_token');
    window.location.reload();
  };

  const renameConversation = async (conversation: Conv) => {
    setOpenConversationMenu(null);
    const title = window.prompt('Rename conversation', conversation.title)?.trim();
    if (!title || title === conversation.title) return;
    try {
      const updated = await api<Conv>(`/conversations/${conversation.id}`, { method: 'PATCH', body: JSON.stringify({ title }) });
      setConvs((items) => items.map((item) => item.id === updated.id ? updated : item));
    } catch (error) {
      alert(error instanceof Error ? error.message : 'Could not rename the conversation');
    }
  };

  const deleteConversation = async (conversation: Conv) => {
    setOpenConversationMenu(null);
    if (!window.confirm(`Delete “${conversation.title}”? This cannot be undone.`)) return;
    try {
      await api(`/conversations/${conversation.id}`, { method: 'DELETE' });
      setConvs((items) => {
        const remaining = items.filter((item) => item.id !== conversation.id);
        if (active === conversation.id) {
          setActive(remaining[0]?.id || '');
          setMessages([]);
        }
        return remaining;
      });
    } catch (error) {
      alert(error instanceof Error ? error.message : 'Could not delete the conversation');
    }
  };

  const activeMode: ChatMode = convs.find((conversation) => conversation.id === active)?.mode || 'normal';
  const chatModes: ChatMode[] = ['normal', 'document', 'github'];

  return (
    <div className="layout">
      <aside>
        <div className="brand"><AutoAwesomeIcon className="brand-mark" />orbit</div>
        <button className="new" type="button" onClick={() => void startNewChat()}>
          <AddIcon fontSize="small" /> <span>New chat</span>
        </button>
        <div className="section-label">CONVERSATIONS</div>
        <div className="session-list">
        {chatModes.map((mode) => (
          <div className="conversation-group" key={mode}>
            <nav>
              {convs.filter((conversation) => (conversation.mode || 'normal') === mode).map((conversation) => (
                <div className={`conversation-row${active === conversation.id && !admin ? ' selected' : ''}`} key={conversation.id}>
                  <button className="conversation-select" onClick={() => { setAdmin(false); setActive(conversation.id); }}>
                    <ModeIcon mode={mode} /><span>{conversation.title}</span>
                  </button>
                  <button className="conversation-more" type="button" aria-label={`Actions for ${conversation.title}`} onClick={() => setOpenConversationMenu((current) => current === conversation.id ? null : conversation.id)}>
                    <MoreHorizIcon fontSize="small" />
                  </button>
                  {openConversationMenu === conversation.id && <div className="conversation-menu">
                    <button type="button" onClick={() => void renameConversation(conversation)}><EditOutlinedIcon fontSize="small" /> Rename</button>
                    <button type="button" className="delete" onClick={() => void deleteConversation(conversation)}><DeleteOutlineIcon fontSize="small" /> Delete</button>
                  </div>}
                </div>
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
                  <div className="message-content">
                    {message.role === 'assistant' ? (
                      <div className="markdown"><ReactMarkdown remarkPlugins={[remarkGfm]}>{message.content}</ReactMarkdown></div>
                    ) : <div>{message.content}</div>}
                    <button className="copy-message" type="button" onClick={() => void copyMessage(message)} aria-label={`Copy ${message.role === 'user' ? 'question' : 'answer'}`} title={`Copy ${message.role === 'user' ? 'question' : 'answer'}`}>
                      {copiedMessageId === message.id ? <CheckIcon fontSize="inherit" /> : <ContentCopyIcon fontSize="inherit" />}
                      <span>{copiedMessageId === message.id ? 'Copied' : 'Copy'}</span>
                    </button>
                  </div>
                </article>
              ))}
              {loading && <article className="assistant"><i><AutoAwesomeIcon fontSize="small" /></i><div className="typing">Orbit is thinking<span>...</span></div></article>}
              <div ref={bottom} />
            </div>
            <form className="composer" onSubmit={send}>
              <div className="composer-row">
                <input
                  ref={composerUploadInput}
                  type="file"
                  hidden
                  onChange={handleComposerUpload}
                  accept=".pdf,.docx,.txt,.md,.csv,.json,.py,.js,.ts,.html,.css"
                />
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
                <div className="composer-actions">
                  <button type="button" className="composer-upload" disabled={loading} title="Upload document" aria-label="Upload document" onClick={() => composerUploadInput.current?.click()}>
                    <UploadFileIcon fontSize="small" />
                  </button>
                  <button disabled={loading} title="Send message" aria-label="Send message"><SendIcon fontSize="small" /></button>
                </div>
              </div>
              {composerUploadStatus && <small className="upload-status">{composerUploadStatus}</small>}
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
  const isAdmin = me?.profile?.role === 'admin' || me?.profile?.role === 'owner';
  const [members, setMembers] = useState<TeamMember[]>([]);
  const [invites, setInvites] = useState<TeamInvite[]>([]);
  const [inviteOpen, setInviteOpen] = useState(false);
  const [inviteEmail, setInviteEmail] = useState('');
  const [inviteRole, setInviteRole] = useState<'member' | 'admin'>('member');
  const [inviteResult, setInviteResult] = useState<TeamInvite | null>(null);
  const [inviteError, setInviteError] = useState('');
  const [inviting, setInviting] = useState(false);
  const [linkCopied, setLinkCopied] = useState(false);
  const [copiedInviteId, setCopiedInviteId] = useState<string | null>(null);
  const [workingId, setWorkingId] = useState<string | null>(null);

  const loadTeam = async () => {
    if (!isAdmin) return;
    try {
      const [memberItems, inviteItems] = await Promise.all([
        api<TeamMember[]>('/team/members'),
        api<TeamInvite[]>('/team/invites'),
      ]);
      setMembers(memberItems);
      setInvites(inviteItems);
    } catch (error) {
      setInviteError(error instanceof Error ? error.message : 'Could not load workspace members.');
    }
  };

  useEffect(() => { void loadTeam(); }, [isAdmin]);

  const openInvite = () => {
    setInviteOpen(true);
    setInviteEmail('');
    setInviteRole('member');
    setInviteResult(null);
    setInviteError('');
    setLinkCopied(false);
  };

  const createInvite = async (event: FormEvent) => {
    event.preventDefault();
    setInviting(true);
    setInviteError('');
    try {
      const created = await api<TeamInvite>('/team/invite', {
        method: 'POST',
        body: JSON.stringify({ email: inviteEmail.trim(), role: inviteRole }),
      });
      setInviteResult(created);
      setInvites((items) => [created, ...items]);
    } catch (error) {
      setInviteError(error instanceof Error ? error.message : 'Could not create invitation.');
    } finally {
      setInviting(false);
    }
  };

  const copyInviteLink = async () => {
    if (!inviteResult?.invite_url) return;
    try {
      await navigator.clipboard.writeText(inviteResult.invite_url);
      setLinkCopied(true);
      window.setTimeout(() => setLinkCopied(false), 1800);
    } catch {
      setInviteError('Could not copy the link. Select and copy it manually.');
    }
  };

  const copyExistingInvite = async (invite: TeamInvite) => {
    try {
      await navigator.clipboard.writeText(invite.invite_url);
      setCopiedInviteId(invite.id);
      window.setTimeout(() => setCopiedInviteId((id) => id === invite.id ? null : id), 1800);
    } catch {
      setInviteError('Could not copy the invitation link.');
    }
  };

  const updateMemberRole = async (member: TeamMember, role: 'member' | 'admin') => {
    setWorkingId(member.id);
    setInviteError('');
    try {
      const updated = await api<TeamMember>(`/team/members/${member.id}`, { method: 'PATCH', body: JSON.stringify({ role }) });
      setMembers((items) => items.map((item) => item.id === updated.id ? updated : item));
    } catch (error) {
      setInviteError(error instanceof Error ? error.message : 'Could not update the member role.');
    } finally {
      setWorkingId(null);
    }
  };

  const cancelInvite = async (invite: TeamInvite) => {
    if (!window.confirm(`Cancel the invitation for ${invite.email}?`)) return;
    setWorkingId(invite.id);
    setInviteError('');
    try {
      await api(`/team/invites/${invite.id}`, { method: 'DELETE' });
      setInvites((items) => items.filter((item) => item.id !== invite.id));
    } catch (error) {
      setInviteError(error instanceof Error ? error.message : 'Could not cancel the invitation.');
    } finally {
      setWorkingId(null);
    }
  };

  if (!isAdmin) {
    return <section className="admin"><div className="admin-title"><div><small>WORKSPACE</small><h2>Member access</h2><p>Only workspace admins can manage invitations.</p></div></div></section>;
  }

  return (
    <section className="admin">
      <div className="admin-title">
        <div><small>ADMIN CONSOLE</small><h2>Workspace overview</h2><p>Manage your team, repository access, and activity.</p></div>
        <button className="primary" onClick={openInvite}>Invite member <ArrowForwardIcon fontSize="small" /></button>
      </div>
      <div className="stats">
        <Card label="TEAM MEMBERS" value={String(members.length)} sub={invites.length ? `${invites.length} invitation${invites.length === 1 ? '' : 's'} pending` : 'No pending invitations'} />
        <Card label="CONNECTED REPOS" value={me?.github ? 'Connected' : '0'} sub={me?.github ? `@${me.github.github_login}` : 'GitHub integration'} />
        <Card label="YOUR ROLE" value={me?.profile?.role || 'Member'} sub="Workspace access" />
      </div>
      <div className="admin-cards">
        <article>
          <h3>GitHub integration</h3>
          <p>{me?.github ? `GitHub account @${me.github.github_login} is connected. Orbit can use repository metadata as chat context.` : 'Connect GitHub to let Orbit ground its answers in your repositories.'}</p>
          <button onClick={github}>{me?.github ? 'Reconnect GitHub' : 'Connect GitHub'}</button>
        </article>
      </div>
      {inviteError && <p className="admin-error">{inviteError}</p>}
      <div className="admin-panels">
        <article className="team-panel">
          <div className="panel-title"><div><h3>Workspace members</h3><p>{members.length} active member{members.length === 1 ? '' : 's'}</p></div></div>
          <div className="member-table">
            {members.map((member) => <div className="member-row" key={member.id}>
              <b>{initials(member.full_name)}</b><span><strong>{member.full_name}</strong><small>{member.email}</small></span>
              {me?.profile?.role === 'owner' && member.role !== 'owner' ? <select aria-label={`Role for ${member.email}`} disabled={workingId === member.id} value={member.role} onChange={(event) => void updateMemberRole(member, event.target.value as 'member' | 'admin')}><option value="member">Member</option><option value="admin">Admin</option></select> : <em>{member.role}</em>}
            </div>)}
          </div>
        </article>
        <article className="team-panel">
          <div className="panel-title"><div><h3>Pending invitations</h3><p>{invites.length ? 'Share or cancel an outstanding invitation.' : 'No invitations are awaiting acceptance.'}</p></div></div>
          <div className="invite-table">
            {invites.map((invite) => <div className="invite-row" key={invite.id}><span><strong>{invite.email}</strong><small>{invite.role} · expires {invite.expires_at ? new Date(invite.expires_at).toLocaleDateString() : 'soon'}</small></span><div><button type="button" onClick={() => void copyExistingInvite(invite)}>{copiedInviteId === invite.id ? <CheckIcon fontSize="small" /> : <ContentCopyIcon fontSize="small" />}{copiedInviteId === invite.id ? 'Copied' : 'Copy link'}</button><button className="danger" type="button" disabled={workingId === invite.id} onClick={() => void cancelInvite(invite)}><DeleteOutlineIcon fontSize="small" />Cancel</button></div></div>)}
          </div>
        </article>
      </div>
      {inviteOpen && <div className="modal-backdrop" role="presentation" onMouseDown={() => setInviteOpen(false)}>
        <section className="invite-dialog" role="dialog" aria-modal="true" aria-labelledby="invite-title" onMouseDown={(event) => event.stopPropagation()}>
          <button className="modal-close" type="button" aria-label="Close invitation dialog" onClick={() => setInviteOpen(false)}>×</button>
          <small>TEAM INVITATION</small><h3 id="invite-title">Invite a workspace member</h3>
          {!inviteResult ? <form onSubmit={createInvite}>
            <label>Work email<input required type="email" value={inviteEmail} onChange={(event) => setInviteEmail(event.target.value)} placeholder="teammate@company.com" /></label>
            <label>Workspace role<select value={inviteRole} onChange={(event) => setInviteRole(event.target.value as 'member' | 'admin')}><option value="member">Member</option><option value="admin" disabled={me?.profile?.role !== 'owner'}>Admin {me?.profile?.role !== 'owner' ? '(owner only)' : ''}</option></select></label>
            {inviteError && <p className="invite-error">{inviteError}</p>}
            <button className="primary" disabled={inviting}>{inviting ? 'Creating invitation...' : 'Create invitation'}</button>
          </form> : <div className="invite-success">
            <p>An invitation for <strong>{inviteResult.email}</strong> is ready. Share this private link with them; it expires in 7 days.</p>
            <input readOnly value={inviteResult.invite_url} aria-label="Invitation link" onFocus={(event) => event.currentTarget.select()} />
            <button className="primary" type="button" onClick={() => void copyInviteLink()}>{linkCopied ? <><CheckIcon fontSize="small" /> Copied</> : <><ContentCopyIcon fontSize="small" /> Copy invitation link</>}</button>
            {inviteError && <p className="invite-error">{inviteError}</p>}
          </div>}
        </section>
      </div>}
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
