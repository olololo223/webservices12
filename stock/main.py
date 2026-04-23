import os
from typing import Optional, List
from fastapi import FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from sqlmodel import Field, Session, SQLModel, create_engine, select

class StockItem(SQLModel, table=True):
    product_id: int = Field(primary_key=True)
    quantity: int = Field(default=0, ge=0)

class StockItemCreate(SQLModel):
    product_id: int
    quantity: int

class StockItemUpdate(SQLModel):
    quantity: int

DATABASE_URL = os.getenv('DATABASE_URL', 'sqlite:///./stock.db')
engine = create_engine(DATABASE_URL, echo=False)

def create_db():
    SQLModel.metadata.create_all(engine)

app = FastAPI(title='Stock Service', version='1.0.0')

@app.on_event('startup')
def on_startup():
    create_db()

@app.get('/stock/', response_model=List[StockItem])
def list_stock():
    with Session(engine) as session:
        return session.exec(select(StockItem)).all()

@app.get('/stock/{product_id}', response_model=StockItem)
def get_stock(product_id: int):
    with Session(engine) as session:
        item = session.get(StockItem, product_id)
        if not item:
            raise HTTPException(status_code=404, detail='Stock record not found')
        return item

@app.post('/stock/', response_model=StockItem, status_code=201)
def create_stock(item_in: StockItemCreate):
    with Session(engine) as session:
        existing = session.get(StockItem, item_in.product_id)
        if existing:
            raise HTTPException(status_code=400, detail='Stock record already exists')
        item = StockItem(**item_in.dict())
        session.add(item)
        session.commit()
        session.refresh(item)
        return item

@app.patch('/stock/{product_id}', response_model=StockItem)
def update_stock(product_id: int, update: StockItemUpdate):
    with Session(engine) as session:
        item = session.get(StockItem, product_id)
        if not item:
            raise HTTPException(status_code=404, detail='Stock record not found')
        item.quantity = update.quantity
        session.add(item)
        session.commit()
        session.refresh(item)
        return item

@app.post('/stock/{product_id}/reserve', response_model=StockItem)
def reserve_stock(product_id: int, qty: int = 1):
    with Session(engine) as session:
        item = session.get(StockItem, product_id)
        if not item:
            raise HTTPException(status_code=404, detail='Stock record not found')
        if qty > item.quantity:
            raise HTTPException(status_code=400, detail=f'Insufficient stock: available {item.quantity}')
        item.quantity -= qty
        session.add(item)
        session.commit()
        session.refresh(item)
        return item

app.mount('/static', StaticFiles(directory='static'), name='static')

@app.get('/')
def serve_ui():
    return FileResponse('static/index.html')