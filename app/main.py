from fastapi import FastAPI, HTTPException, Depends
from pydantic import BaseModel
from typing import Optional, List
import asyncpg
import os
from contextlib import asynccontextmanager

# Конфигурация из переменных окружения
DB_HOST = os.getenv("DB_HOST", "localhost")
DB_PORT = os.getenv("DB_PORT", "5432")
DB_NAME = os.getenv("DB_NAME", "userdb")
DB_USER = os.getenv("DB_USER", "postgres")
DB_PASSWORD = os.getenv("DB_PASSWORD", "postgres")

# Глобальный пул подключений
db_pool = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup
    global db_pool
    db_pool = await asyncpg.create_pool(
        host=DB_HOST,
        port=DB_PORT,
        database=DB_NAME,
        user=DB_USER,
        password=DB_PASSWORD,
        min_size=5,
        max_size=20
    )
    yield
    # Shutdown
    await db_pool.close()


app = FastAPI(title="User CRUD API", lifespan=lifespan)


# Модели Pydantic
class UserCreate(BaseModel):
    username: str
    email: str
    first_name: Optional[str] = None
    last_name: Optional[str] = None


class UserUpdate(BaseModel):
    username: Optional[str] = None
    email: Optional[str] = None
    first_name: Optional[str] = None
    last_name: Optional[str] = None


class User(BaseModel):
    id: int
    username: str
    email: str
    first_name: Optional[str] = None
    last_name: Optional[str] = None


# Dependency для получения подключения
async def get_db_connection():
    async with db_pool.acquire() as connection:
        yield connection


@app.get("/")
async def root():
    return {"message": "User CRUD API", "version": "1.0"}


@app.get("/health")
async def health_check():
    try:
        async with db_pool.acquire() as conn:
            await conn.fetchval("SELECT 1")
        return {"status": "healthy"}
    except Exception as e:
        raise HTTPException(status_code=503, detail=f"Database unavailable: {str(e)}")


@app.post("/users", response_model=User, status_code=201)
async def create_user(user: UserCreate, conn=Depends(get_db_connection)):
    try:
        row = await conn.fetchrow(
            """
            INSERT INTO users (username, email, first_name, last_name)
            VALUES ($1, $2, $3, $4)
            RETURNING id, username, email, first_name, last_name
            """,
            user.username, user.email, user.first_name, user.last_name
        )
        return dict(row)
    except asyncpg.UniqueViolationError:
        raise HTTPException(status_code=400, detail="Username or email already exists")


@app.get("/users", response_model=List[User])
async def get_users(conn=Depends(get_db_connection)):
    rows = await conn.fetch("SELECT id, username, email, first_name, last_name FROM users ORDER BY id")
    return [dict(row) for row in rows]


@app.get("/users/{user_id}", response_model=User)
async def get_user(user_id: int, conn=Depends(get_db_connection)):
    row = await conn.fetchrow(
        "SELECT id, username, email, first_name, last_name FROM users WHERE id = $1",
        user_id
    )
    if not row:
        raise HTTPException(status_code=404, detail="User not found")
    return dict(row)


@app.put("/users/{user_id}", response_model=User)
async def update_user(user_id: int, user: UserUpdate, conn=Depends(get_db_connection)):
    # Проверяем существование пользователя
    existing = await conn.fetchrow("SELECT id FROM users WHERE id = $1", user_id)
    if not existing:
        raise HTTPException(status_code=404, detail="User not found")

    # Формируем запрос на обновление только переданных полей
    update_data = user.dict(exclude_unset=True)
    if not update_data:
        raise HTTPException(status_code=400, detail="No fields to update")

    set_clauses = []
    values = []
    for idx, (key, value) in enumerate(update_data.items(), start=1):
        set_clauses.append(f"{key} = ${idx}")
        values.append(value)

    values.append(user_id)
    query = f"""
        UPDATE users 
        SET {', '.join(set_clauses)}
        WHERE id = ${len(values)}
        RETURNING id, username, email, first_name, last_name
    """

    try:
        row = await conn.fetchrow(query, *values)
        return dict(row)
    except asyncpg.UniqueViolationError:
        raise HTTPException(status_code=400, detail="Username or email already exists")


@app.delete("/users/{user_id}", status_code=204)
async def delete_user(user_id: int, conn=Depends(get_db_connection)):
    result = await conn.execute("DELETE FROM users WHERE id = $1", user_id)
    if result == "DELETE 0":
        raise HTTPException(status_code=404, detail="User not found")
    return None