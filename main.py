from datetime import datetime
from pathlib import Path
from fastapi import FastAPI, Depends, HTTPException
from fastapi.responses import HTMLResponse
from pydantic import BaseModel
from sqlalchemy import create_engine, Column, Integer, String, Text, DateTime
from sqlalchemy.orm import declarative_base, sessionmaker, Session

DB = Path(__file__).with_name('service_desk.db')
engine = create_engine(f'sqlite:///{DB}', connect_args={'check_same_thread': False})
SessionLocal = sessionmaker(bind=engine)
Base = declarative_base()

class Ticket(Base):
    __tablename__ = 'tickets'
    id = Column(Integer, primary_key=True)
    title = Column(String(120), nullable=False)
    description = Column(Text, nullable=False)
    category = Column(String(40), default='Other')
    impact = Column(String(20), default='Low')
    urgency = Column(String(20), default='Low')
    priority = Column(String(20), default='Low')
    status = Column(String(20), default='Open')
    assigned_to = Column(String(80), default='Unassigned')
    resolution = Column(Text, default='')
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

Base.metadata.create_all(engine)
app = FastAPI(title='IT Service Desk & Incident Management Platform', version='1.0')

class TicketCreate(BaseModel):
    title: str
    description: str
    category: str = 'Other'
    impact: str = 'Low'
    urgency: str = 'Low'
    assigned_to: str = 'Unassigned'

class TicketUpdate(BaseModel):
    status: str | None = None
    assigned_to: str | None = None
    resolution: str | None = None


def db():
    s = SessionLocal()
    try: yield s
    finally: s.close()

def priority(impact, urgency):
    if impact == 'High' and urgency == 'High': return 'Critical'
    if impact == 'High' or urgency == 'High': return 'High'
    if impact == 'Medium' or urgency == 'Medium': return 'Medium'
    return 'Low'

def ticket_dict(t):
    return {k: getattr(t, k) for k in ['id','title','description','category','impact','urgency','priority','status','assigned_to','resolution','created_at','updated_at']}

@app.get('/', response_class=HTMLResponse)
def home():
    return '''<!doctype html><html><head><title>IT Service Desk</title><style>body{font-family:Arial;max-width:1000px;margin:40px auto;padding:0 20px}input,textarea,select,button{padding:9px;margin:5px;width:95%}button{width:auto;cursor:pointer}.card{border:1px solid #ddd;border-radius:8px;padding:15px;margin:12px 0}</style></head><body><h1>IT Service Desk</h1><p>Incident and service request tracking lab.</p><h2>Create Ticket</h2><form id="f"><input id="title" placeholder="Issue title" required><textarea id="description" placeholder="Description" required></textarea><select id="category"><option>Network</option><option>Hardware</option><option>Software</option><option>Access</option><option>Email</option><option>Printer</option><option>Other</option></select><select id="impact"><option>Low</option><option>Medium</option><option>High</option></select><select id="urgency"><option>Low</option><option>Medium</option><option>High</option></select><input id="assigned_to" value="Unassigned"><button>Create Ticket</button></form><h2>Tickets</h2><div id="tickets"></div><script>async function load(){let r=await fetch('/tickets');let d=await r.json();document.getElementById('tickets').innerHTML=d.map(t=>`<div class="card"><b>INC-${String(t.id).padStart(4,'0')} — ${t.title}</b><p>${t.description}</p><small>${t.category} | ${t.priority} priority | ${t.status} | ${t.assigned_to}</small></div>`).join('')}document.getElementById('f').onsubmit=async e=>{e.preventDefault();await fetch('/tickets',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({title:title.value,description:description.value,category:category.value,impact:impact.value,urgency:urgency.value,assigned_to:assigned_to.value})});e.target.reset();assigned_to.value='Unassigned';load()};load()</script></body></html>'''

@app.post('/tickets')
def create_ticket(payload: TicketCreate, s: Session = Depends(db)):
    t = Ticket(**payload.model_dump(), priority=priority(payload.impact, payload.urgency))
    s.add(t); s.commit(); s.refresh(t)
    return ticket_dict(t)

@app.get('/tickets')
def list_tickets(status: str | None = None, s: Session = Depends(db)):
    q = s.query(Ticket)
    if status: q = q.filter(Ticket.status == status)
    return [ticket_dict(t) for t in q.order_by(Ticket.id.desc()).all()]

@app.get('/tickets/{ticket_id}')
def get_ticket(ticket_id: int, s: Session = Depends(db)):
    t = s.get(Ticket, ticket_id)
    if not t: raise HTTPException(404, 'Ticket not found')
    return ticket_dict(t)

@app.patch('/tickets/{ticket_id}')
def update_ticket(ticket_id: int, payload: TicketUpdate, s: Session = Depends(db)):
    t = s.get(Ticket, ticket_id)
    if not t: raise HTTPException(404, 'Ticket not found')
    for k,v in payload.model_dump(exclude_none=True).items(): setattr(t,k,v)
    s.commit(); s.refresh(t)
    return ticket_dict(t)
