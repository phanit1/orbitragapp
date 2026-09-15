from urllib.parse import urlencode
from io import BytesIO
import re
import httpx
from fastapi import Depends, FastAPI, File, Header, HTTPException, Query, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import RedirectResponse
from google import genai
from itsdangerous import URLSafeTimedSerializer, BadSignature, SignatureExpired
from pydantic import BaseModel, Field
import logging
from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file='.env', extra='ignore')
    supabase_url: str; supabase_secret_key: str
    gemini_api_key: str; gemini_model: str = 'gemini-3.6-flash'
    github_client_id: str; github_client_secret: str; github_callback_url: str
    frontend_url: str = 'http://localhost:5173'; state_secret: str

settings = Settings()
gemini = genai.Client(api_key=settings.gemini_api_key)
state = URLSafeTimedSerializer(settings.state_secret, salt='github-oauth')

class SupabaseRest:
    """REST client that supports Supabase's current sb_secret API keys."""
    def __init__(self, url: str, secret_key: str):
        self.url = url.rstrip('/')
        self.headers = {'apikey': secret_key, 'Content-Type': 'application/json'}
    def request(self, method: str, path: str, *, params=None, json=None, headers=None, jwt: str | None = None):
        request_headers = {**self.headers, **(headers or {})}
        if jwt: request_headers['Authorization'] = f'Bearer {jwt}'
        response = httpx.request(method, self.url + path, params=params, json=json, headers=request_headers, timeout=15)
        if not response.is_success:
            try:
                error = response.json()
            except Exception:
                error = {}
            message = str(error.get('message') or '')
            code = str(error.get('code') or '')
            if response.status_code in {401, 403} or code == '42501' or 'row-level security policy' in message.lower() or 'jwt has expired' in message.lower():
                raise HTTPException(401, 'Your session has expired')
            raise HTTPException(502, f'Supabase request failed: {response.text[:180]}')
        return response.json() if response.content else None
    def select(self, table: str, *, columns='*', filters=None, order=None, limit=None, jwt: str | None = None):
        params = {'select': columns, **(filters or {})}
        if order: params['order'] = order
        if limit: params['limit'] = str(limit)
        return self.request('GET', f'/rest/v1/{table}', params=params, jwt=jwt)
    def one(self, table: str, *, columns='*', filters=None, jwt: str | None = None):
        rows = self.select(table, columns=columns, filters=filters, limit=1, jwt=jwt)
        return rows[0] if rows else None
    def insert(self, table: str, data: dict, *, jwt: str | None = None):
        return self.request('POST', f'/rest/v1/{table}', json=data, headers={'Prefer':'return=representation'}, jwt=jwt)[0]
    def insert_many(self, table: str, data: list[dict], *, jwt: str | None = None):
        return self.request('POST', f'/rest/v1/{table}', json=data, headers={'Prefer':'return=minimal'}, jwt=jwt)
    def update(self, table: str, data: dict, *, filters: dict, jwt: str | None = None):
        return self.request('PATCH', f'/rest/v1/{table}', params=filters, json=data, headers={'Prefer':'return=representation'}, jwt=jwt)
    def upsert(self, table: str, data: dict, *, conflict: str, jwt: str | None = None):
        return self.request('POST', f'/rest/v1/{table}', params={'on_conflict':conflict}, json=data, headers={'Prefer':'resolution=merge-duplicates,return=representation'}, jwt=jwt)

db = SupabaseRest(settings.supabase_url, settings.supabase_secret_key)
app = FastAPI(title='Orbit API')
app.add_middleware(CORSMiddleware, allow_origins=[settings.frontend_url], allow_credentials=True, allow_methods=['*'], allow_headers=['*'])
logger = logging.getLogger("uvicorn.error")


@app.on_event("startup")
def _startup_check():
    # Log which Gemini model is configured and auto-rewrite deprecated model names
    model = settings.gemini_model
    if isinstance(model, str) and model.startswith('gemini-2.5'):
        logger.warning('Configured Gemini model "%s" is deprecated; switching to gemini-3.6-flash at startup.', model)
        settings.gemini_model = 'gemini-3.6-flash'
    logger.info('Using Gemini model: %s', settings.gemini_model)
    # Log registered routes for debugging
    try:
        routes = [r.path for r in app.routes]
        logger.info('Registered routes: %s', ', '.join(routes))
    except Exception:
        logger.info('Could not enumerate routes at startup')
def eq(value: str) -> str: return f'eq.{value}'

def user_from_token(authorization: str = Header(...)):
    if not authorization.startswith('Bearer '): raise HTTPException(401, 'Bearer token required')
    try:
        jwt = authorization.removeprefix('Bearer ').strip()
        response = httpx.get(settings.supabase_url.rstrip('/') + '/auth/v1/user', headers={'apikey':settings.supabase_secret_key, 'Authorization':authorization}, timeout=15)
        if not response.is_success: raise ValueError()
        user = response.json()
        user['_jwt'] = jwt
        return user
    except Exception: raise HTTPException(401, 'Your session has expired')

class ConversationCreate(BaseModel): title: str = Field('New conversation', max_length=100)
class ChatRequest(BaseModel): conversation_id: str; message: str = Field(min_length=1, max_length=12000)
MAX_DOCUMENT_BYTES = 10 * 1024 * 1024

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
@app.get('/api/me')
def me(user=Depends(user_from_token)):
    profile = db.one('profiles', filters={'id':eq(user['id'])}, jwt=user['_jwt'])
    if not profile: profile = {'id': user['id'], 'full_name': user.get('email', 'Workspace user'), 'role': 'member'}
    connection = db.one('github_connections', columns='github_login,connected_at', filters={'user_id':eq(user['id'])}, jwt=user['_jwt'])
    return {'id':user['id'], 'email':user['email'], 'profile':profile, 'github':connection}
@app.get('/api/conversations')
def conversations(user=Depends(user_from_token)): return db.select('conversations', filters={'user_id':eq(user['id'])}, order='updated_at.desc', jwt=user['_jwt'])
@app.post('/api/conversations')
def create_conversation(body: ConversationCreate, user=Depends(user_from_token)): return db.insert('conversations', {'user_id':user['id'],'title':body.title}, jwt=user['_jwt'])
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
    if not db.one('conversations', columns='id', filters={'id':eq(conversation_id),'user_id':eq(user['id'])}, jwt=user['_jwt']): raise HTTPException(404, 'Conversation not found')
    return db.select('messages', filters={'conversation_id':eq(conversation_id)}, order='created_at.asc', jwt=user['_jwt'])
def github_context(user_id: str, jwt: str) -> str:
    connection = db.one('github_connections', columns='github_login,access_token', filters={'user_id':eq(user_id)}, jwt=jwt)
    if not connection: return 'No GitHub account is connected. Do not claim access to repositories.'
    try:
        r = httpx.get('https://api.github.com/user/repos?per_page=10&sort=updated', headers={'Authorization':f"Bearer {connection['access_token']}", 'Accept':'application/vnd.github+json'}, timeout=8)
        repos = [f"{x['full_name']} ({x.get('description') or 'no description'})" for x in r.json()] if r.is_success else []
        return 'Connected GitHub account: ' + connection['github_login'] + '. Recent repositories: ' + '; '.join(repos)
    except Exception: return 'A GitHub account is connected, but repository metadata is temporarily unavailable.'
@app.post('/api/chat')
def chat(body: ChatRequest, user=Depends(user_from_token)):
    if not db.one('conversations', columns='id', filters={'id':eq(body.conversation_id),'user_id':eq(user['id'])}, jwt=user['_jwt']): raise HTTPException(404, 'Conversation not found')
    db.insert('messages', {'conversation_id':body.conversation_id,'user_id':user['id'],'role':'user','content':body.message}, jwt=user['_jwt'])
    history = db.select('messages', columns='role,content', filters={'conversation_id':eq(body.conversation_id)}, order='created_at.desc', limit=12, jwt=user['_jwt'])[::-1]
    prompt = 'You are Orbit, a precise, friendly engineering workspace assistant. Answer with useful Markdown. Use uploaded document excerpts when relevant and cite their filename. Never invent document facts.\n\nGitHub context:\n' + github_context(user['id'], user['_jwt']) + '\n\nRelevant uploaded document excerpts:\n' + document_context(user['id'], body.message, user['_jwt']) + '\n\nConversation:\n' + '\n'.join(f"{m['role']}: {m['content']}" for m in history)
    try:
        answer = gemini.models.generate_content(model=settings.gemini_model, contents=prompt).text
    except Exception as error:
        err_text = str(error)
        # If the configured model is no longer available, retry with a recommended fallback
        if ('NOT_FOUND' in err_text or 'no longer available' in err_text or '404' in err_text) and settings.gemini_model != 'gemini-3.6-flash':
            try:
                answer = gemini.models.generate_content(model='gemini-3.6-flash', contents=prompt).text
            except Exception as error2:
                raise HTTPException(502, f'Gemini could not answer (fallback failed): {str(error2)}')
        else:
            raise HTTPException(502, f'Gemini could not answer: {err_text}')
    saved = db.insert('messages', {'conversation_id':body.conversation_id,'user_id':user['id'],'role':'assistant','content':answer}, jwt=user['_jwt'])
    try: db.update('conversations', {'title':body.message[:60]}, filters={'id':eq(body.conversation_id)}, jwt=user['_jwt'])
    except HTTPException: pass
    return saved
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
