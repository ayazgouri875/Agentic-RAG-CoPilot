const chat = document.getElementById('chat');
const form = document.getElementById('chatForm');
const question = document.getElementById('question');
const trace = document.getElementById('trace');
const sourceUsed = document.getElementById('sourceUsed');
const chatHistory = document.getElementById('chatHistory');
const newChatBtn = document.getElementById('newChatBtn');

const WELCOME_HTML = chat.innerHTML;
function genSessionId(){return (crypto && crypto.randomUUID) ? crypto.randomUUID() : 'sess-' + Date.now() + '-' + Math.random().toString(36).slice(2,8);}
let currentSessionId = genSessionId();

function escapeHtml(s=''){return s.replace(/[&<>'"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;',"'":'&#39;','"':'&quot;'}[c]));}
function formatText(s=''){return escapeHtml(s).replace(/\n/g,'<br>');}
function addMessage(role, text, source='', citations=[]){
  const wrap=document.createElement('div'); wrap.className=`message ${role}`;
  const citeHtml=citations.length?`<div class="citations"><strong>Sources</strong><br>${citations.map(c=>c.url?`<a href="${escapeHtml(c.url)}" target="_blank" rel="noopener">${escapeHtml(c.title)}</a>`:escapeHtml(c.title)).join('<br>')}</div>`:'';
  wrap.innerHTML=`<div class="avatar">AI</div><div class="bubble">${formatText(text)}${source?`<div class="answer-source">Source: ${escapeHtml(source)}</div>`:''}${citeHtml}</div>`;
  chat.appendChild(wrap); chat.scrollTop=chat.scrollHeight;
}
function renderTrace(items=[]){trace.innerHTML=items.length?items.map(x=>`<div class="trace-item">${escapeHtml(x)}</div>`).join(''):'<div class="empty">No trace.</div>';}
async function askAgent(q){
  addMessage('user',q); question.value=''; renderTrace(['Running LangGraph workflow...']); sourceUsed.textContent='Running';
  const btn=form.querySelector('button'); btn.disabled=true;
  try{
    const res=await fetch('/api/chat',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({question:q,session_id:currentSessionId})});
    const data=await res.json(); if(!res.ok) throw new Error(data.detail||'Request failed');
    addMessage('assistant',data.answer,data.source_used,data.citations||[]); renderTrace(data.trace||[]); sourceUsed.textContent=data.source_used;
    loadHistory();
  }catch(e){addMessage('assistant',`Error: ${e.message}`); renderTrace(['Request failed']); sourceUsed.textContent='Error';}
  finally{btn.disabled=false;}
}
form.addEventListener('submit',e=>{e.preventDefault(); const q=question.value.trim(); if(q) askAgent(q);});
document.querySelectorAll('.example').forEach(b=>b.addEventListener('click',()=>askAgent(b.textContent.trim())));

const modal=document.getElementById('uploadModal');
document.getElementById('openUpload').onclick=()=>modal.classList.remove('hidden');
document.getElementById('closeUpload').onclick=()=>modal.classList.add('hidden');
document.getElementById('uploadBtn').onclick=async()=>{
  const file=document.getElementById('fileInput').files[0]; const key=document.getElementById('adminKey').value; const status=document.getElementById('uploadStatus');
  if(!file){status.textContent='Choose a file first.'; return;}
  status.textContent='Indexing document...'; const fd=new FormData(); fd.append('file',file);
  try{const r=await fetch('/api/ingest',{method:'POST',headers:{'X-Admin-Key':key},body:fd}); const d=await r.json(); if(!r.ok) throw new Error(d.detail||'Upload failed'); status.textContent=`Indexed ${d.file}: ${d.chunks} chunks.`;}catch(e){status.textContent=`Error: ${e.message}`;}
};


function startNewChat(){
  currentSessionId = genSessionId();
  chat.innerHTML = WELCOME_HTML;
  trace.innerHTML = '<div class="empty">No request yet.</div>';
  sourceUsed.textContent = '—';
  document.querySelectorAll('.history-item').forEach(el => el.classList.remove('active'));
}

async function loadHistory(){
  try{
    const res = await fetch('/api/chats');
    const data = await res.json();
    const sessions = data.sessions || [];
    if(!sessions.length){
      chatHistory.innerHTML = '<div class="empty">No chats yet.</div>';
      return;
    }
    chatHistory.innerHTML = sessions.map(s => `
      <div class="history-item ${s.id === currentSessionId ? 'active' : ''}" data-id="${escapeHtml(s.id)}">
        <span class="history-title" title="${escapeHtml(s.title)}">${escapeHtml(s.title)}</span>
        <button class="history-del" data-del="${escapeHtml(s.id)}" title="Delete chat" type="button">×</button>
      </div>
    `).join('');
    chatHistory.querySelectorAll('.history-item').forEach(item => {
      item.addEventListener('click', (e) => {
        if(e.target.dataset.del) return;
        loadSession(item.dataset.id);
      });
    });
    chatHistory.querySelectorAll('.history-del').forEach(btn => {
      btn.addEventListener('click', async (e) => {
        e.stopPropagation();
        const id = btn.dataset.del;
        await fetch(`/api/chats/${encodeURIComponent(id)}`, {method:'DELETE'});
        if(id === currentSessionId) startNewChat();
        loadHistory();
      });
    });
  }catch(_e){}
}

async function loadSession(sessionId){
  try{
    const res = await fetch(`/api/chats/${encodeURIComponent(sessionId)}`);
    const data = await res.json();
    currentSessionId = sessionId;
    chat.innerHTML = '';
    let lastTrace = [];
    let lastSource = '—';
    (data.messages || []).forEach(m => {
      addMessage(m.role, m.content, m.role === 'assistant' ? m.source_used : '', m.citations || []);
      if(m.role === 'assistant'){
        lastTrace = m.trace || [];
        lastSource = m.source_used || '—';
      }
    });
    renderTrace(lastTrace);
    sourceUsed.textContent = lastSource;
    loadHistory();
  }catch(_e){}
}

newChatBtn.addEventListener('click', startNewChat);
loadHistory();
