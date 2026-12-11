from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.orm import Session
from app.database import get_db
from app.models import User
from app.schemas import UserCreate, UserResponse, Token
from app.security import hash_password, verify_password, create_access_token
from app.deps import get_current_user

router = APIRouter(prefix="/api/auth", tags=["Auth"])

from pydantic import BaseModel

class LoginRequest(BaseModel):
    username: str
    password: str

@router.post("/register", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
def register_user(user_data: UserCreate, db: Session = Depends(get_db)):
    # Проверяем, передан ли хотя бы email или телефон
    if not user_data.email and not user_data.phone:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Необходимо указать либо email, либо телефон."
        )

    # Проверка на существование пользователя с таким email
    normalized_email = str(user_data.email).strip().lower() if user_data.email else None
    if normalized_email:
        existing_user_email = db.query(User).filter(User.email == normalized_email).first()
        if existing_user_email:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Пользователь с таким email уже зарегистрирован."
            )

    # Проверка на существование пользователя с таким телефоном
    if user_data.phone:
        existing_user_phone = db.query(User).filter(User.phone == user_data.phone).first()
        if existing_user_phone:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Пользователь с таким телефоном уже зарегистрирован."
            )

    # Создание нового пользователя
    new_user = User(
        name=user_data.name,
        email=normalized_email,
        phone=user_data.phone,
        password_hash=hash_password(user_data.password)
    )

    db.add(new_user)
    db.commit()
    db.refresh(new_user)

    return new_user

@router.post("/login", response_model=Token)
def login_for_access_token(
    login_data: LoginRequest,
    db: Session = Depends(get_db)
):
    # Поиск пользователя по email или телефону
    login_value = login_data.username.strip()
    user = db.query(User).filter(
        (User.email == login_value.lower()) | (User.phone == login_value)
    ).first()

    if not user or not user.password_hash or not verify_password(login_data.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Неверный email/телефон или пароль",
            headers={"WWW-Authenticate": "Bearer"},
        )

    # Создание JWT токена
    access_token = create_access_token(data={"sub": str(user.id)})
    return {"access_token": access_token, "token_type": "bearer"}

@router.get("/me", response_model=UserResponse)
def get_me(current_user: User = Depends(get_current_user)):
    return current_user

class YandexLoginRequest(BaseModel):
    access_token: str


@router.post("/yandex", response_model=Token)
def yandex_login(
    login_data: YandexLoginRequest,
    db: Session = Depends(get_db),
):
    import json
    import os
    import urllib.error
    import urllib.request
    from sqlalchemy.exc import IntegrityError

    oauth_token = login_data.access_token.strip()

    if not oauth_token or len(oauth_token) > 4096:
        raise HTTPException(status_code=401, detail="Некорректный токен Яндекса")

    client_id = os.getenv("YANDEX_CLIENT_ID")
    if not client_id:
        raise HTTPException(status_code=500, detail="Не настроен Яндекс OAuth")

    request = urllib.request.Request(
        "https://login.yandex.ru/info?format=json",
        headers={
            "Authorization": f"OAuth {oauth_token}",
            "Accept": "application/json",
        },
    )

    try:
        with urllib.request.urlopen(request, timeout=10) as response:
            profile = json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError:
        raise HTTPException(status_code=401, detail="Яндекс не подтвердил авторизацию")
    except (urllib.error.URLError, TimeoutError):
        raise HTTPException(status_code=502, detail="Сервис Яндекса временно недоступен")
    except (ValueError, UnicodeDecodeError):
        raise HTTPException(status_code=502, detail="Некорректный ответ Яндекса")

    if not isinstance(profile, dict):
        raise HTTPException(status_code=401, detail="Некорректный ответ Яндекса")

    if str(profile.get("client_id", "")) != client_id:
        raise HTTPException(status_code=401, detail="Токен выдан для другого приложения")

    yandex_id = str(profile.get("id", "")).strip()
    if not yandex_id:
        raise HTTPException(status_code=401, detail="Не получен ID пользователя Яндекса")

    user = db.query(User).filter(User.yandex_id == yandex_id).first()

    if not user:
        email = profile.get("default_email")
        email = str(email).strip().lower() if email else None

        if email:
            existing_user = db.query(User).filter(User.email == email).first()
            if existing_user:
                raise HTTPException(
                    status_code=409,
                    detail="Аккаунт с таким email уже существует. Войдите обычным способом.",
                )

        name = (
            profile.get("real_name")
            or profile.get("display_name")
            or profile.get("login")
            or "Пользователь"
        )
        name = str(name).strip()[:100] or "Пользователь"

        user = User(
            name=name,
            email=email,
            yandex_id=yandex_id,
        )

        db.add(user)

        try:
            db.commit()
            db.refresh(user)
        except IntegrityError:
            db.rollback()
            user = db.query(User).filter(User.yandex_id == yandex_id).first()
            if not user:
                raise HTTPException(
                    status_code=409,
                    detail="Не удалось создать аккаунт. Попробуйте ещё раз.",
                )

    access_token = create_access_token(data={"sub": str(user.id)})

    return {
        "access_token": access_token,
        "token_type": "bearer",
    }
