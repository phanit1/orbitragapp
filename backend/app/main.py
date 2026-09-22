from urllib.parse import urlencode
from io import BytesIO
import re
import httpx
from fastapi import Depends, FastAPI, File, Header, HTTPException, Query, Request, UploadFile
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse
from google import genai
from itsdangerous import URLSafeTimedSerializer, BadSignature, SignatureExpired
import jwt
from passlib.context import CryptContext
from datetime import datetime, timedelta
from pydantic import BaseModel, Field
import logging
import random
import time
import uuid
from pydantic_settings import BaseSettings, SettingsConfigDict
from typing import Literal

class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file='.env', extra='ignore')
    # MongoDB Atlas connection URI and database name (required for data storage)
    mongodb_uri: str
    mongodb_db: str
    # JWT secret for issuing and verifying tokens
    jwt_secret: str
    gemini_api_key: str
    # Use stable model IDs in production.  Keep the fallback in a separate
    # model family so a temporary capacity issue has another route to try.
    gemini_model: str = 'gemini-3.6-flash'
    gemini_fallback_model: str = 'gemini-2.5-flash'
    gemini_retry_attempts: int = 3
    github_client_id: str; github_client_secret: str; github_callback_url: str
    frontend_url: str = 'http://localhost:5173'; state_secret: str

settings = Settings()
gemini = genai.Client(api_key=settings.gemini_api_key)
state = URLSafeTimedSerializer(settings.state_secret, salt='github-oauth')

# Password hashing and JWT helpers
pwd_context = CryptContext(schemes=["bcrypt_sha256", "bcrypt"], deprecated="auto")
JWT_ALGORITHM = 'HS256'
ACCESS_TOKEN_EXPIRE_MINUTES = 60 * 24 * 7

def verify_password(plain_password: str, hashed_password: str) -> bool:
    try:
        return pwd_context.verify(plain_password, hashed_password)
    except Exception:
        return False

def get_password_hash(password: str) -> str:
    return pwd_context.hash(password)

def create_access_token(data: dict, expires_delta: timedelta | None = None) -> str:
    to_encode = dict(data)
    expire = datetime.utcnow() + (expires_delta or timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES))
    to_encode.update({"exp": expire})
    return jwt.encode(to_encode, settings.jwt_secret, algorithm=JWT_ALGORITHM)

from .db_mongo import MongoDB

db = MongoDB(settings.mongodb_uri, settings.mongodb_db)


class ApiSuccessResponse(JSONResponse):
    """Wrap every JSON endpoint result in the shared API success envelope."""
    def render(self, content) -> bytes:
        if isinstance(content, dict) and 'success' in content:
            return super().render(content)
        return super().render({'success': True, 'data': content})


app = FastAPI(title='Orbit API', default_response_class=ApiSuccessResponse)
app.add_middleware(CORSMiddleware, allow_origins=[settings.frontend_url], allow_credentials=True, allow_methods=['*'], allow_headers=['*'])
logger = logging.getLogger("uvicorn.error")


@app.middleware('http')
async def log_api_request(request: Request, call_next):
    """Log request outcomes without ever logging request bodies or credentials."""
    request_id = request.headers.get('X-Request-ID') or uuid.uuid4().hex
    request.state.request_id = request_id
    started = time.perf_counter()
    try:
        response = await call_next(request)
    except Exception:
        logger.exception('Unhandled API error request_id=%s method=%s path=%s', request_id, request.method, request.url.path)
        raise
    elapsed_ms = round((time.perf_counter() - started) * 1000, 1)
    log = logger.warning if response.status_code >= 400 else logger.info
    log('API request_id=%s method=%s path=%s status=%s duration_ms=%s', request_id, request.method, request.url.path, response.status_code, elapsed_ms)
    response.headers['X-Request-ID'] = request_id
    return response


def api_error(status_code: int, message: str, request: Request, *, code: str, details: list[dict] | None = None) -> JSONResponse:
    request_id = getattr(request.state, 'request_id', request.headers.get('X-Request-ID', 'unavailable'))
    error = {'code': code, 'message': message, 'request_id': request_id}
    if details:
        error['details'] = details
    return JSONResponse(
        status_code=status_code,
        content={'success': False, 'error': error},
    )


@app.exception_handler(HTTPException)
async def http_exception_handler(request: Request, exc: HTTPException):
    message = exc.detail if isinstance(exc.detail, str) else 'Request failed.'
    logger.warning('API error request_id=%s status=%s method=%s path=%s detail=%s', getattr(request.state, 'request_id', 'unavailable'), exc.status_code, request.method, request.url.path, message)
    return api_error(exc.status_code, message, request, code='http_error')


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    errors = exc.errors()
    message = errors[0].get('msg', 'Invalid request.') if errors else 'Invalid request.'
    logger.warning('Validation error request_id=%s method=%s path=%s errors=%s', getattr(request.state, 'request_id', 'unavailable'), request.method, request.url.path, errors)
    return api_error(422, message, request, code='validation_error', details=errors)


@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception):
    logger.exception('Unhandled API error request_id=%s method=%s path=%s', getattr(request.state, 'request_id', 'unavailable'), request.method, request.url.path)
    return api_error(500, 'An unexpected server error occurred. Please try again later.', request, code='internal_error')


@app.on_event("startup")
def _startup_check():
    logger.info(
        'Using Gemini primary model=%s fallback model=%s retry_attempts=%s',
        settings.gemini_model, settings.gemini_fallback_model, settings.gemini_retry_attempts,
    )
    # Log registered routes for debugging
    try:
        routes = [r.path for r in app.routes]
        logger.info('Registered routes: %s', ', '.join(routes))
    except Exception:
        logger.info('Could not enumerate routes at startup')
def eq(value: str) -> str: return f'eq.{value}'

def user_from_token(authorization: str = Header(...)):
    if not authorization.startswith('Bearer '): raise HTTPException(401, 'Bearer token required')
    token = authorization.removeprefix('Bearer ').strip()
    try:
        payload = jwt.decode(token, settings.jwt_secret, algorithms=[JWT_ALGORITHM])
        user_id = payload.get('user_id')
        if not user_id: raise HTTPException(401, 'Invalid token payload')
        # fetch user from MongoDB (or fallback DB)
        user = db.one('users', filters={'id': eq(user_id)})
        if not user: raise HTTPException(401, 'User not found')
        user['_jwt'] = token
        return user
    except jwt.ExpiredSignatureError:
        raise HTTPException(401, 'Token expired')
    except Exception:
        raise HTTPException(401, 'Your session has expired')

class ConversationCreate(BaseModel):
    title: str = Field('New conversation', max_length=100)
    mode: Literal['normal', 'document', 'github'] = 'normal'
class ConversationRename(BaseModel):
    title: str = Field(min_length=1, max_length=100)
class ChatRequest(BaseModel): conversation_id: str; message: str = Field(min_length=1, max_length=12000)
MAX_DOCUMENT_BYTES = 10 * 1024 * 1024


class AuthRegister(BaseModel):
    email: str; password: str; name: str | None = None; invite_token: str | None = None


class AuthLogin(BaseModel):
    email: str; password: str


class TeamInviteCreate(BaseModel):
    email: str = Field(..., min_length=3, max_length=255)
    role: Literal['member', 'admin'] = 'member'


class TeamInviteResponse(BaseModel):
    email: str
    role: str
    status: str
    invite_token: str
    invite_url: str


class TeamMemberRoleUpdate(BaseModel):
    role: Literal['member', 'admin']


def require_workspace_admin(user: dict) -> None:
    if user.get('role') not in {'admin', 'owner'}:
        raise HTTPException(403, 'Only workspace admins can perform this action.')


def require_workspace_owner(user: dict) -> None:
    if user.get('role') != 'owner':
        raise HTTPException(403, 'Only the workspace owner can perform this action.')


def create_invite_token(*, email: str, role: str, invited_by: str, expires_minutes: int = 60 * 24 * 7) -> str:
    payload = {
        'email': email,
        'role': role,
        'invited_by': invited_by,
        'exp': datetime.utcnow() + timedelta(minutes=expires_minutes),
    }
    return jwt.encode(payload, settings.jwt_secret, algorithm=JWT_ALGORITHM)


def validate_invite_token(token: str) -> dict:
    try:
        payload = jwt.decode(token, settings.jwt_secret, algorithms=[JWT_ALGORITHM])
    except jwt.ExpiredSignatureError as exc:
        raise HTTPException(401, 'Invitation expired. Please request a new invite.') from exc
    except Exception as exc:
        raise HTTPException(401, 'Invalid invitation token.') from exc
    email = payload.get('email')
    if not email:
        raise HTTPException(401, 'Invitation payload is missing the email.')
    return payload


@app.post('/api/auth/register')
def register(body: AuthRegister):
    email = body.email.strip().lower()
    existing = db.one('users', filters={'email': eq(email)})
    if existing:
        raise HTTPException(400, 'User already exists')

    role = 'member'
    invite_payload = None
    if body.invite_token:
        invite_payload = validate_invite_token(body.invite_token)
        if invite_payload.get('email') != email:
            raise HTTPException(403, 'This invitation is for a different email address.')
        invite = db.one('team_invites', filters={'invite_token': eq(body.invite_token), 'status': eq('pending')})
        if not invite:
            raise HTTPException(401, 'This invitation has already been used or was revoked.')
        role = invite_payload.get('role', 'member')
        if role not in {'member', 'admin'}:
            role = 'member'

    member_count = db.select('users', limit='1000', jwt=None)
    if not member_count:
        role = 'admin'

    user = db.insert('users', {'email': email, 'password_hash': get_password_hash(body.password), 'full_name': body.name or '', 'role': role})
    db.upsert('profiles', {'id': user['id'], 'full_name': body.name or email, 'role': role}, conflict='id')

    if invite_payload:
        db.update('team_invites', {
            'status': 'accepted',
            'accepted_at': datetime.utcnow().isoformat(),
        }, filters={'invite_token': eq(body.invite_token), 'status': eq('pending')})

    token = create_access_token({'user_id': user['id']})
    return {'access_token': token, 'token_type': 'bearer', 'user': user, 'profile': {'id': user['id'], 'full_name': body.name or body.email, 'role': role}}


@app.post('/api/auth/login')
def login(body: AuthLogin):
    user = db.one('users', filters={'email': eq(body.email.lower())})
    if not user or not verify_password(body.password, user.get('password_hash', '')):
        raise HTTPException(401, 'Invalid credentials')
    token = create_access_token({'user_id': user['id']})
    return {'access_token': token, 'token_type': 'bearer', 'user': user}

def extract_document_text(filename: str, content: bytes) -> str:
    extension = filename.rsplit('.', 1)[-1].lower() if '.' in filename else ''
    if extension in {'txt', 'md', 'csv', 'json', 'py', 'js', 'ts', 'html', 'css'}:
        return content.decode('utf-8', errors='replace')
    if extension == 'pdf':
        from pypdf import PdfReader
        return '\n'.join(page.extract_text() or '' for page in PdfReader(BytesIO(content)).pages)
    if extension == 'docx':
        from docx import Document
        return '\n'.join(paragraph.text for paragraph in Document(BytesIO(content)).paragraphs)
    raise HTTPException(415, 'Supported formats: PDF, DOCX, TXT, MD, CSV, JSON, and code files.')

def chunk_text(text: str, size: int = 1200, overlap: int = 180) -> list[str]:
    text = re.sub(r'\s+', ' ', text).strip()
    chunks, start = [], 0
    while start < len(text):
        end = min(len(text), start + size)
        if end < len(text):
            boundary = max(text.rfind('. ', start, end), text.rfind(' ', start, end))
            if boundary > start + size // 2: end = boundary + 1
        chunks.append(text[start:end].strip())
        start = max(end - overlap, start + 1)
    return [chunk for chunk in chunks if chunk]

def document_context(user_id: str, question: str, jwt: str) -> str:
    documents = db.select('documents', columns='id,filename', filters={'user_id':eq(user_id)}, limit=500, jwt=jwt)
    names = {document['id']: document['filename'] for document in documents}
    chunks = db.select('document_chunks', columns='document_id,content', filters={'user_id':eq(user_id)}, limit=500, jwt=jwt)
    terms = {word.lower() for word in re.findall(r'[a-zA-Z0-9_]{3,}', question)}
    ranked = sorted(chunks, key=lambda item: sum(term in item['content'].lower() for term in terms), reverse=True)
    relevant = [item for item in ranked[:5] if any(term in item['content'].lower() for term in terms)]
    if not relevant: return 'No relevant uploaded document excerpts were found.'
    return '\n\n'.join(f"[Document: {names.get(item['document_id'], 'upload')}]\n{item['content']}" for item in relevant)
@app.get('/')
def service_description():
        """Show a small landing page when the backend domain is opened directly."""
        return HTMLResponse(
                content='''<!doctype html>
<html lang="en">
    <head>
        <meta charset="utf-8">
        <meta name="viewport" content="width=device-width, initial-scale=1">
        <title>Orbit API</title>
        <style>
            :root { color-scheme: dark; font-family: system-ui, sans-serif; }
            body { margin: 0; min-height: 100vh; display: grid; place-items: center; background: #101820; color: #f4f7f8; }
            main { width: min(680px, calc(100% - 40px)); padding: 42px; border: 1px solid #30424b; border-radius: 16px; background: #18242c; box-sizing: border-box; }
            h1 { margin: 0 0 12px; font-size: clamp(2rem, 6vw, 3.5rem); letter-spacing: .02em; }
            p { color: #b8c8ce; line-height: 1.6; }
            nav { display: flex; flex-wrap: wrap; gap: 12px; margin-top: 28px; }
            a { padding: 11px 16px; border-radius: 9px; background: #77d4c5; color: #10201f; font-weight: 700; text-decoration: none; }
            a.secondary { background: #2a3c45; color: #f4f7f8; }
            .status { color: #77d4c5; font-size: .9rem; font-weight: 700; letter-spacing: .08em; text-transform: uppercase; }
        </style>
    </head>
    <body>
        <main>
            <div class="status">Service online</div>
            <h1>Orbit API</h1>
            <p>Backend services for the Orbit AI Workspace, including authentication, conversations, document ingestion, GitHub integration, and Gemini-powered chat.</p>
            <nav>
                <a href="/api/health">Health check</a>
                <a class="secondary" href="/docs">API documentation</a>
            </nav>
        </main>
    </body>
</html>''',
                status_code=200,
        )


@app.get('/api/health')
def health(): return {'ok': True}
@app.get('/api/debug/model')
def debug_model():
    """Development-only endpoint: returns the effective Gemini model the server is using."""
    return {'gemini_model': settings.gemini_model}


@app.get('/debug/model')
def debug_model_root():
    """Alternate development-only endpoint (no /api prefix)."""
    return {'gemini_model': settings.gemini_model}


@app.get('/api/debug/storage')
def debug_storage():
    """Debug endpoint to report the configured MongoDB database and collections."""
    try:
        cols = db.db.list_collection_names()
        return {'storage': 'mongodb', 'mongodb_db': settings.mongodb_db, 'collections': cols}
    except Exception as e:
        raise HTTPException(500, f'Debug storage check failed: {e}')
@app.get('/api/me')
def me(user=Depends(user_from_token)):
    profile = db.one('profiles', filters={'id':eq(user['id'])}, jwt=user['_jwt'])
    if not profile:
        profile = {'id': user['id'], 'full_name': user.get('full_name') or user.get('email', 'Workspace user'), 'role': user.get('role', 'member')}
    if user.get('role') and profile.get('role') != user['role']:
        profile['role'] = user['role']
    connection = db.one('github_connections', columns='github_login,connected_at', filters={'user_id':eq(user['id'])}, jwt=user['_jwt'])
    return {'id':user['id'], 'email':user['email'], 'profile':profile, 'github':connection}


@app.get('/api/team/members')
def team_members(user=Depends(user_from_token)):
    require_workspace_admin(user)
    members = db.select('users', columns='id,email,full_name,role', jwt=user['_jwt'])
    profiles = db.select('profiles', columns='id,full_name,role', jwt=user['_jwt'])
    profile_map = {item['id']: item for item in profiles}
    formatted = []
    for member in members:
        profile = profile_map.get(member['id'], {})
        formatted.append({
            'id': member['id'],
            'email': member['email'],
            'full_name': profile.get('full_name') or member.get('full_name') or member['email'],
            'role': member.get('role') or profile.get('role') or 'member',
        })
    return formatted


@app.get('/api/team/invites')
def team_invites(user=Depends(user_from_token)):
    require_workspace_admin(user)
    invites = db.select('team_invites', filters={'status':eq('pending')}, order='created_at.desc', jwt=user['_jwt'])
    return [
        {
            'id': invite['id'], 'email': invite['email'], 'role': invite['role'],
            'status': invite['status'], 'created_at': invite.get('created_at'),
            'expires_at': invite.get('expires_at'),
            'invite_url': f"{settings.frontend_url}/?invite_token={invite['invite_token']}",
        }
        for invite in invites
    ]


@app.post('/api/team/invite')
def invite_team_member(body: TeamInviteCreate, user=Depends(user_from_token)):
    require_workspace_admin(user)
    if body.role == 'admin':
        require_workspace_owner(user)
    email = body.email.strip().lower()
    if db.one('users', filters={'email': eq(email)}, jwt=user['_jwt']):
        raise HTTPException(400, 'That email is already a workspace member.')
    existing_invite = db.one('team_invites', filters={'email': eq(email), 'status': eq('pending')}, jwt=user['_jwt'])
    if existing_invite:
        raise HTTPException(400, 'A pending invite already exists for that email.')
    token = create_invite_token(email=email, role=body.role, invited_by=user['id'])
    invite = db.insert('team_invites', {
        'email': email,
        'role': body.role,
        'status': 'pending',
        'invite_token': token,
        'invited_by': user['id'],
        'expires_at': (datetime.utcnow() + timedelta(days=7)).isoformat(),
    }, jwt=user['_jwt'])
    invite_url = f"{settings.frontend_url}/?invite_token={token}"
    return {**invite, 'invite_url': invite_url, 'invite_token': token}


@app.patch('/api/team/members/{member_id}')
def change_team_member_role(member_id: str, body: TeamMemberRoleUpdate, user=Depends(user_from_token)):
    require_workspace_owner(user)
    member = db.one('users', filters={'id': eq(member_id)}, jwt=user['_jwt'])
    if not member:
        raise HTTPException(404, 'Workspace member not found.')
    if member['id'] == user['id'] or member.get('role') == 'owner':
        raise HTTPException(400, 'The workspace owner role cannot be changed here.')
    updated = db.update('users', {'role': body.role}, filters={'id': eq(member_id)}, jwt=user['_jwt'])
    return {'id': updated['id'], 'email': updated['email'], 'full_name': updated.get('full_name') or updated['email'], 'role': updated['role']}


@app.delete('/api/team/invites/{invite_id}')
def cancel_team_invite(invite_id: str, user=Depends(user_from_token)):
    require_workspace_admin(user)
    invite = db.one('team_invites', filters={'id': eq(invite_id), 'status': eq('pending')}, jwt=user['_jwt'])
    if not invite:
        raise HTTPException(404, 'Pending invitation not found.')
    db.update('team_invites', {'status': 'cancelled', 'cancelled_at': datetime.utcnow().isoformat()}, filters={'id': eq(invite_id)}, jwt=user['_jwt'])
    return {'id': invite_id, 'cancelled': True}


@app.get('/api/conversations')
def conversations(user=Depends(user_from_token)): return db.select('conversations', columns='id,title,mode,updated_at', filters={'user_id':eq(user['id'])}, order='updated_at.desc', jwt=user['_jwt'])
@app.post('/api/conversations')
def create_conversation(body: ConversationCreate, user=Depends(user_from_token)): return db.insert('conversations', {'user_id':user['id'],'title':body.title, 'mode':body.mode, 'messages': []}, jwt=user['_jwt'])
@app.patch('/api/conversations/{conversation_id}')
def rename_conversation(conversation_id: str, body: ConversationRename, user=Depends(user_from_token)):
    conversation = db.update('conversations', {'title': body.title.strip()}, filters={'id':eq(conversation_id), 'user_id':eq(user['id'])}, jwt=user['_jwt'])
    if not conversation: raise HTTPException(404, 'Conversation not found')
    return conversation
@app.delete('/api/conversations/{conversation_id}')
def delete_conversation(conversation_id: str, user=Depends(user_from_token)):
    if not db.delete('conversations', filters={'id':eq(conversation_id), 'user_id':eq(user['id'])}, jwt=user['_jwt']):
        raise HTTPException(404, 'Conversation not found')
    return {'id': conversation_id, 'deleted': True}
@app.get('/api/documents')
def documents(user=Depends(user_from_token)):
    return db.select('documents', filters={'user_id':eq(user['id'])}, order='created_at.desc', jwt=user['_jwt'])
@app.post('/api/documents')
async def upload_document(file: UploadFile = File(...), user=Depends(user_from_token)):
    if not file.filename: raise HTTPException(400, 'Choose a document first.')
    content = await file.read()
    if not content: raise HTTPException(400, 'The uploaded file is empty.')
    if len(content) > MAX_DOCUMENT_BYTES: raise HTTPException(413, 'Documents must be 10 MB or smaller.')
    text = extract_document_text(file.filename, content)
    chunks = chunk_text(text)
    if not chunks: raise HTTPException(422, 'No readable text was found in this document.')
    document = db.insert('documents', {'user_id':user['id'], 'filename':file.filename, 'mime_type':file.content_type or 'application/octet-stream', 'size_bytes':len(content)}, jwt=user['_jwt'])
    rows = [{'document_id':document['id'], 'user_id':user['id'], 'chunk_index':index, 'content':chunk} for index, chunk in enumerate(chunks)]
    for start in range(0, len(rows), 100): db.insert_many('document_chunks', rows[start:start + 100], jwt=user['_jwt'])
    return {**document, 'chunk_count':len(chunks)}
@app.get('/api/conversations/{conversation_id}/messages')
def get_messages(conversation_id: str, user=Depends(user_from_token)):
    conversation = db.one('conversations', filters={'id':eq(conversation_id),'user_id':eq(user['id'])}, jwt=user['_jwt'])
    if not conversation: raise HTTPException(404, 'Conversation not found')
    return conversation.get('messages', [])
def github_context(user_id: str, jwt: str) -> str:
    connection = db.one('github_connections', columns='github_login,access_token', filters={'user_id':eq(user_id)}, jwt=jwt)
    if not connection: return 'No GitHub account is connected. Do not claim access to repositories.'
    try:
        r = httpx.get('https://api.github.com/user/repos?per_page=10&sort=updated', headers={'Authorization':f"Bearer {connection['access_token']}", 'Accept':'application/vnd.github+json'}, timeout=8)
        repos = [f"{x['full_name']} ({x.get('description') or 'no description'})" for x in r.json()] if r.is_success else []
        return 'Connected GitHub account: ' + connection['github_login'] + '. Recent repositories: ' + '; '.join(repos)
    except Exception: return 'A GitHub account is connected, but repository metadata is temporarily unavailable.'


def generate_conversation_title(history: list[dict], answer: str, fallback: str) -> str:
    """Create a short topic title from the discussion, never from the latest question alone."""
    context = '\n'.join(f"{item['role']}: {item['content']}" for item in history[-6:])
    title_prompt = (
        'Write one precise 3-8 word title for this conversation. Infer the overall topic from '
        'the discussion and answer; do not merely repeat the last question. Return only the title, '
        'with no quotes, label, punctuation at the end, or Markdown.\n\n'
        f'Discussion:\n{context}\n\nLatest answer:\n{answer[:1600]}'
    )
    try:
        # A title is optional; do not add retries or a fallback request here.
        title = generate_gemini_content(title_prompt, attempts=1, allow_fallback=False) or ''
        title = re.sub(r'\s+', ' ', title).strip().strip('"\'` ').rstrip('.!?:;')
        if title:
            return title[:60]
    except Exception:
        logger.warning('Could not generate a conversation title; using fallback.', exc_info=True)
    return fallback[:60]


def is_transient_gemini_error(error: Exception) -> bool:
    """Whether a failed Gemini request is safe to retry."""
    error_text = str(error).upper()
    return any(marker in error_text for marker in (
        '429', '500', '502', '503', '504', 'UNAVAILABLE',
        'RESOURCE_EXHAUSTED', 'SERVICE_UNAVAILABLE', 'DEADLINE_EXCEEDED',
    ))


def generate_gemini_content(prompt: str, *, attempts: int | None = None, allow_fallback: bool = True) -> str:
    """Generate a response while handling temporary Gemini capacity failures.

    The Google API can return 503 when a shared model is under load. Retrying
    the same request with capped exponential backoff is the recommended action.
    """
    attempt_count = max(1, attempts if attempts is not None else settings.gemini_retry_attempts)

    def request_model(model: str) -> str:
        last_error: Exception | None = None
        for attempt in range(attempt_count):
            try:
                response = gemini.models.generate_content(model=model, contents=prompt)
                return response.text or ''
            except Exception as error:
                last_error = error
                if not is_transient_gemini_error(error) or attempt == attempt_count - 1:
                    raise
                # 0.75s, 1.5s, 3s (plus jitter), capped to keep API latency bounded.
                delay = min(8.0, 0.75 * (2 ** attempt)) + random.uniform(0, 0.25)
                logger.warning(
                    'Gemini transient failure model=%s attempt=%s/%s; retrying in %.2fs',
                    model, attempt + 1, attempt_count, delay,
                )
                time.sleep(delay)
        raise last_error  # pragma: no cover - loop either returns or raises

    try:
        return request_model(settings.gemini_model)
    except Exception as primary_error:
        fallback_model = settings.gemini_fallback_model
        if (
            not allow_fallback
            or fallback_model == settings.gemini_model
            or not is_transient_gemini_error(primary_error)
        ):
            raise
        logger.warning('Gemini primary model failed after retries; trying fallback model=%s', fallback_model)
        return request_model(fallback_model)


@app.post('/api/chat')
def chat(body: ChatRequest, user=Depends(user_from_token)):
    conversation = db.one('conversations', filters={'id':eq(body.conversation_id),'user_id':eq(user['id'])}, jwt=user['_jwt'])
    if not conversation: raise HTTPException(404, 'Conversation not found')
    messages = list(conversation.get('messages') or [])
    user_message = {'id': uuid.uuid4().hex, 'role': 'user', 'content': body.message, 'created_at': datetime.utcnow().isoformat()}
    messages.append(user_message)
    # Persist the question immediately. Each conversation document owns its complete transcript.
    db.update('conversations', {'messages': messages}, filters={'id':eq(body.conversation_id)}, jwt=user['_jwt'])
    history = messages[-12:]
    mode = conversation.get('mode', 'normal')
    context = ''
    if mode == 'document':
        context = '\n\nRelevant uploaded document excerpts:\n' + document_context(user['id'], body.message, user['_jwt'])
    elif mode == 'github':
        context = '\n\nGitHub context:\n' + github_context(user['id'], user['_jwt'])
    prompt = 'You are Orbit, a precise, friendly engineering workspace assistant. Answer with useful Markdown.' + context + '\n\nConversation:\n' + '\n'.join(f"{m['role']}: {m['content']}" for m in history)
    try:
        answer = generate_gemini_content(prompt)
    except Exception as error:
        if is_transient_gemini_error(error):
            raise HTTPException(503, 'The AI service is temporarily busy. Please try again in a moment.') from error
        logger.exception('Gemini request failed with a non-retryable error.')
        raise HTTPException(502, 'The AI service could not process this request.') from error
    saved = {'id': uuid.uuid4().hex, 'role': 'assistant', 'content': answer, 'created_at': datetime.utcnow().isoformat()}
    messages.append(saved)
    title = generate_conversation_title(history, answer, body.message)
    try: db.update('conversations', {'title':title, 'messages':messages}, filters={'id':eq(body.conversation_id)}, jwt=user['_jwt'])
    except HTTPException:
        logger.warning('Could not update title for conversation %s', body.conversation_id, exc_info=True)
    return {**saved, 'conversation_title': title}
@app.get('/api/github/authorize')
def github_authorize(user=Depends(user_from_token)):
    params = urlencode({'client_id':settings.github_client_id,'redirect_uri':settings.github_callback_url,'scope':'read:user repo','state':state.dumps({'user_id':user['id']})})
    return {'url':'https://github.com/login/oauth/authorize?' + params}
@app.get('/api/github/callback')
def github_callback(code: str = Query(...), oauth_state: str = Query(..., alias='state')):
    try: user_id = state.loads(oauth_state, max_age=600)['user_id']
    except (BadSignature, SignatureExpired): return RedirectResponse(settings.frontend_url + '?github=error')
    token = httpx.post('https://github.com/login/oauth/access_token', data={'client_id':settings.github_client_id,'client_secret':settings.github_client_secret,'code':code,'redirect_uri':settings.github_callback_url}, headers={'Accept':'application/json'}, timeout=10).json().get('access_token')
    if not token: return RedirectResponse(settings.frontend_url + '?github=error')
    identity = httpx.get('https://api.github.com/user', headers={'Authorization':f'Bearer {token}','Accept':'application/vnd.github+json'}, timeout=10).json()
    db.upsert('github_connections', {'user_id':user_id,'github_login':identity.get('login','github-user'),'access_token':token,'scopes':'read:user,repo'}, conflict='user_id')
    return RedirectResponse(settings.frontend_url + '?github=connected')
