import os
from typing import Optional, List
from fastapi import FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from sqlmodel import Field, Session, SQLModel, create_engine, select

class ProductBase(SQLModel):
    name: str = Field(index=True)
    price: float
    category: str
    description: Optional[str] = None
    author: str = Field(default="")     
    pages: int = Field(default=0)        

class Product(ProductBase, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)

class ProductCreate(ProductBase):
    pass

class ProductRead(ProductBase):
    id: int

DATABASE_URL = os.getenv('DATABASE_URL', 'sqlite:///./catalog.db')
engine = create_engine(DATABASE_URL, echo=False)

def create_db():
    SQLModel.metadata.create_all(engine)

app = FastAPI(title='Catalog Service', version='1.0.0')

@app.on_event('startup')
def on_startup():
    create_db()

@app.get('/products/', response_model=List[ProductRead])
def list_products():
    with Session(engine) as session:
        products = session.exec(select(Product)).all()
        return products

@app.get('/products/{product_id}', response_model=ProductRead)
def get_product(product_id: int):
    with Session(engine) as session:
        product = session.get(Product, product_id)
        if not product:
            raise HTTPException(status_code=404, detail='Product not found')
        return product

@app.post('/products/', response_model=ProductRead, status_code=201)
def create_product(product_in: ProductCreate):
    product = Product(**product_in.dict())
    with Session(engine) as session:
        session.add(product)
        session.commit()
        session.refresh(product)
        return product

@app.delete('/products/{product_id}', status_code=204)
def delete_product(product_id: int):
    with Session(engine) as session:
        product = session.get(Product, product_id)
        if not product:
            raise HTTPException(status_code=404, detail='Product not found')
        session.delete(product)
        session.commit()

@app.patch('/products/{product_id}', response_model=ProductRead)
def update_product(product_id: int, product_update: ProductCreate):
    with Session(engine) as session:
        product = session.get(Product, product_id)
        if not product:
            raise HTTPException(status_code=404, detail='Product not found')
        for key, value in product_update.dict().items():
            setattr(product, key, value)
        session.add(product)
        session.commit()
        session.refresh(product)
        return product

app.mount('/static', StaticFiles(directory='static'), name='static')

@app.get('/')
def serve_ui():
    return FileResponse('static/index.html')