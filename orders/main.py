import os
import requests
from typing import Optional, List
from fastapi import FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from sqlmodel import Field, Session, SQLModel, create_engine, select

CATALOG_URL = os.getenv('CATALOG_URL', 'http://catalog:8001')
STOCK_URL   = os.getenv('STOCK_URL', 'http://stock:8003')

class Order(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    product_id: int
    quantity: int
    status: str = Field(default='confirmed')

class OrderCreate(SQLModel):
    product_id: int
    quantity: int

class OrderRead(SQLModel):
    id: int
    product_id: int
    quantity: int
    status: str

DATABASE_URL = os.getenv('DATABASE_URL', 'sqlite:///./orders.db')
engine = create_engine(DATABASE_URL, echo=False)

def create_db():
    SQLModel.metadata.create_all(engine)

app = FastAPI(title='Orders Service', version='1.0.0')

@app.on_event('startup')
def on_startup():
    create_db()

@app.get('/orders/', response_model=List[OrderRead])
def list_orders():
    with Session(engine) as session:
        return session.exec(select(Order)).all()

@app.get('/orders/{order_id}', response_model=OrderRead)
def get_order(order_id: int):
    with Session(engine) as session:
        order = session.get(Order, order_id)
        if not order:
            raise HTTPException(status_code=404, detail='Order not found')
        return order

@app.post('/orders/', response_model=OrderRead, status_code=201)
def create_order(order_in: OrderCreate):
    try:
        resp = requests.get(f'{CATALOG_URL}/products/{order_in.product_id}')
        if resp.status_code == 404:
            raise HTTPException(status_code=404, detail='Product not found in catalog')
        resp.raise_for_status()
    except requests.RequestException:
        raise HTTPException(status_code=503, detail='Catalog service unavailable')
    
    try:
        resp = requests.get(f'{STOCK_URL}/stock/{order_in.product_id}')
        if resp.status_code == 404:
            raise HTTPException(status_code=400, detail='No stock record for product')
        stock = resp.json()
        if stock['quantity'] < order_in.quantity:
            raise HTTPException(status_code=400, detail=f'Insufficient stock: available {stock["quantity"]}')
    except requests.RequestException:
        raise HTTPException(status_code=503, detail='Stock service unavailable')
    
    try:
        resp = requests.post(f'{STOCK_URL}/stock/{order_in.product_id}/reserve?qty={order_in.quantity}')
        resp.raise_for_status()
    except requests.RequestException:
        raise HTTPException(status_code=503, detail='Failed to reserve stock')
    
    order = Order(product_id=order_in.product_id, quantity=order_in.quantity, status='confirmed')
    with Session(engine) as session:
        session.add(order)
        session.commit()
        session.refresh(order)
        return order

@app.delete('/orders/{order_id}', status_code=204)
def cancel_order(order_id: int):
    with Session(engine) as session:
        order = session.get(Order, order_id)
        if not order:
            raise HTTPException(status_code=404, detail='Order not found')
        order.status = 'cancelled'
        session.add(order)
        session.commit()

app.mount('/static', StaticFiles(directory='static'), name='static')

@app.get('/')
def serve_ui():
    return FileResponse('static/index.html')