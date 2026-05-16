import statistics
from datetime import datetime
from typing import Optional
from fastapi import FastAPI, Depends
from pydantic import BaseModel
from sqlalchemy import Column, Integer, String, Float, DateTime, ForeignKey
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession
from sqlalchemy.orm import sessionmaker, declarative_base
from sqlalchemy.future import select

DATABASE_URL = "sqlite+aiosqlite:///./data.db"
engine = create_async_engine(DATABASE_URL, echo=False)
async_session = sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
Base = declarative_base()

class User(Base):
    __tablename__ = 'users'
    id = Column(Integer, primary_key=True, index=True)
    username = Column(String, unique=True, index=True)

class Device(Base):
    __tablename__ = 'devices'
    id = Column(String, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey('users.id'))

class DeviceData(Base):
    __tablename__ = 'device_data'
    id = Column(Integer, primary_key=True, index=True)
    device_id = Column(String, ForeignKey('devices.id'), index=True)
    timestamp = Column(DateTime, default=datetime.utcnow)
    x = Column(Float)
    y = Column(Float)
    z = Column(Float)

class UserCreate(BaseModel):
    username: str

class DeviceCreate(BaseModel):
    device_id: str
    user_id: int

class DataCreate(BaseModel):
    x: float
    y: float
    z: float

app = FastAPI()

@app.on_event("startup")
async def startup():
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

async def get_session():
    async with async_session() as session:
        yield session

def calc(vals):
    if not vals:
        return None
    return {
        "min": min(vals),
        "max": max(vals),
        "count": len(vals),
        "sum": sum(vals),
        "median": statistics.median(vals)
    }

@app.post("/users/")
async def create_user(user: UserCreate, db: AsyncSession = Depends(get_session)):
    new_user = User(username=user.username)
    db.add(new_user)
    await db.commit()
    return {"status": "ok", "user_id": new_user.id}

@app.post("/devices/")
async def link_device(device: DeviceCreate, db: AsyncSession = Depends(get_session)):
    new_device = Device(id=device.device_id, user_id=device.user_id)
    db.add(new_device)
    await db.commit()
    return {"status": "ok"}

@app.post("/device/{device_id}/data")
async def add_data(device_id: str, data: DataCreate, db: AsyncSession = Depends(get_session)):
    new_data = DeviceData(device_id=device_id, x=data.x, y=data.y, z=data.z)
    db.add(new_data)
    await db.commit()
    return {"status": "ok"}

@app.get("/device/{device_id}/stats")
async def get_stats(device_id: str, start_time: Optional[datetime] = None, end_time: Optional[datetime] = None, db: AsyncSession = Depends(get_session)):
    query = select(DeviceData).where(DeviceData.device_id == device_id)
    if start_time:
        query = query.where(DeviceData.timestamp >= start_time)
    if end_time:
        query = query.where(DeviceData.timestamp <= end_time)

    result = await db.execute(query)
    records = result.scalars().all()

    if not records:
        return {"detail": "No data"}

    x_vals = [r.x for r in records]
    y_vals = [r.y for r in records]
    z_vals = [r.z for r in records]

    return {"x": calc(x_vals), "y": calc(y_vals), "z": calc(z_vals)}

@app.get("/users/{user_id}/stats")
async def get_user_stats(user_id: int, db: AsyncSession = Depends(get_session)):
    dev_query = select(Device).where(Device.user_id == user_id)
    dev_result = await db.execute(dev_query)
    devices = dev_result.scalars().all()

    if not devices:
        return {"detail": "No devices found"}

    device_ids = [d.id for d in devices]
    data_query = select(DeviceData).where(DeviceData.device_id.in_(device_ids))
    data_result = await db.execute(data_query)
    records = data_result.scalars().all()

    if not records:
        return {"detail": "No data"}

    x_vals = [r.x for r in records]
    y_vals = [r.y for r in records]
    z_vals = [r.z for r in records]

    aggregated = {"x": calc(x_vals), "y": calc(y_vals), "z": calc(z_vals)}

    per_device = {}
    for d_id in device_ids:
        d_records = [r for r in records if r.device_id == d_id]
        if d_records:
            dx = [r.x for r in d_records]
            dy = [r.y for r in d_records]
            dz = [r.z for r in d_records]
            per_device[d_id] = {"x": calc(dx), "y": calc(dy), "z": calc(dz)}
        else:
            per_device[d_id] = "No data"

    return {"aggregated": aggregated, "per_device": per_device}