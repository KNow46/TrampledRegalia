from datetime import timedelta
import logging
import re
from typing import Any

from fastapi.concurrency import run_in_threadpool
from fastapi import HTTPException, status
from google.auth import exceptions as google_auth_exceptions
from google.auth.transport import requests as google_requests
from google.oauth2 import id_token
from sqlalchemy.exc import IntegrityError
from sqlmodel import col, select
from sqlmodel.ext.asyncio.session import AsyncSession

from app.core.config import settings
from app.core.language import DEFAULT_LANGUAGE
from app.core.security import (
    create_access_token,
    generate_urlsafe_token,
    get_password_hash,
    hash_token,
    utcnow,
    verify_password,
)
from app.models.user import EmailVerificationToken, PasswordResetToken, User
from app.repositories.users import (
    get_user_by_email,
    get_user_by_google_sub,
    get_user_by_username,
)
from app.schemas.auth import (
    GoogleAuthRequest,
    LoginRequest,
    RegisterRequest,
    ResetPasswordRequest,
    TokenResponse,
    UpdateUserRequest,
    UserRead,
    normalize_email,
)
from app.services import email as email_service

GOOGLE_ISSUERS = {"accounts.google.com", "https://accounts.google.com"}
# Without tolerance a fresh token is rejected as "used too early" when the server clock lags even slightly.
GOOGLE_CLOCK_SKEW_SECONDS = 10

# A child of uvicorn's logger, so that messages show up in the server output.
logger = logging.getLogger("uvicorn.error.auth")


def _verification_link(token: str) -> str:
    return f"{settings.frontend_url.rstrip('/')}/confirm-email?token={token}"


def _password_reset_link(token: str) -> str:
    return f"{settings.frontend_url.rstrip('/')}/reset-password?token={token}"


EMAIL_TEXTS = {
    "en": {
        "verification_subject": "Confirm your email address",
        "verification_body": (
            "Thanks for creating your Trampled Regalia account. Confirm your email address by opening this link:\n"
            "{link}\n\n"
            "This link expires in {hours} hours."
        ),
        "reset_subject": "Reset your password",
        "reset_body": (
            "Open this link to set a new password for your Trampled Regalia account:\n"
            "{link}\n\n"
            "This link expires in {minutes} minutes."
        ),
    },
    "pl": {
        "verification_subject": "Potwierdź swój adres e-mail",
        "verification_body": (
            "Dziękujemy za założenie konta w Trampled Regalia. Potwierdź adres e-mail, otwierając ten link:\n"
            "{link}\n\n"
            "Czas ważności linku w godzinach: {hours}."
        ),
        "reset_subject": "Ustaw nowe hasło",
        "reset_body": (
            "Otwórz ten link, aby ustawić nowe hasło do konta Trampled Regalia:\n"
            "{link}\n\n"
            "Czas ważności linku w minutach: {minutes}."
        ),
    },
}


def _email_texts(user: User) -> dict[str, str]:
    return EMAIL_TEXTS.get(user.language, EMAIL_TEXTS[DEFAULT_LANGUAGE])


async def _send_verification_email(user: User, token: str) -> None:
    texts = _email_texts(user)
    await email_service.send_email(
        to_email=user.email,
        subject=texts["verification_subject"],
        body=texts["verification_body"].format(
            link=_verification_link(token), hours=settings.email_verification_token_expire_hours
        ),
    )


async def _send_password_reset_email(user: User, token: str) -> None:
    texts = _email_texts(user)
    await email_service.send_email(
        to_email=user.email,
        subject=texts["reset_subject"],
        body=texts["reset_body"].format(
            link=_password_reset_link(token), minutes=settings.password_reset_token_expire_minutes
        ),
    )


async def _create_email_verification_token(session: AsyncSession, user: User) -> str:
    token = generate_urlsafe_token()
    db_token = EmailVerificationToken(
        user_id=user.id,
        token_hash=hash_token(token),
        expires_at=utcnow() + timedelta(hours=settings.email_verification_token_expire_hours),
    )
    session.add(db_token)
    await session.commit()
    return token


async def _create_password_reset_token(session: AsyncSession, user: User) -> str:
    token = generate_urlsafe_token()
    db_token = PasswordResetToken(
        user_id=user.id,
        token_hash=hash_token(token),
        expires_at=utcnow() + timedelta(minutes=settings.password_reset_token_expire_minutes),
    )
    session.add(db_token)
    await session.commit()
    return token


def _token_response_for_user(user: User) -> TokenResponse:
    access_token = create_access_token(subject=str(user.id))
    return TokenResponse(
        access_token=access_token,
        expires_in=settings.access_token_expire_minutes * 60,
        user=UserRead.model_validate(user),
    )


async def register_user(session: AsyncSession, payload: RegisterRequest) -> User:
    if await get_user_by_email(session, payload.email) is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="User with this email already exists",
        )
    if await get_user_by_username(session, payload.username) is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="User with this username already exists",
        )

    user = User(
        email=payload.email,
        hashed_password=get_password_hash(payload.password),
        username=payload.username,
        language=payload.language,
    )
    session.add(user)
    try:
        await session.commit()
    except IntegrityError as exc:
        await session.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="User with this email or username already exists",
        ) from exc
    await session.refresh(user)

    token = await _create_email_verification_token(session, user)
    await _send_verification_email(user, token)
    return user


async def authenticate_user(session: AsyncSession, payload: LoginRequest) -> TokenResponse:
    user = await get_user_by_email(session, payload.email)
    if user is None or not verify_password(payload.password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
    if not user.is_active:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="User account is inactive")
    if not user.is_verified:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Email address is not verified")

    return _token_response_for_user(user)


def verify_google_id_token(credential: str) -> dict[str, Any]:
    if not settings.google_client_id:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Google authentication is not configured",
        )

    try:
        google_payload = id_token.verify_oauth2_token(
            credential,
            google_requests.Request(),
            settings.google_client_id,
            clock_skew_in_seconds=GOOGLE_CLOCK_SKEW_SECONDS,
        )
    except ValueError as exc:
        logger.warning("Rejected Google credential: %s", exc)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid Google credential",
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc
    except google_auth_exceptions.GoogleAuthError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Could not validate Google credential",
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc

    if google_payload.get("iss") not in GOOGLE_ISSUERS:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid Google credential issuer",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return google_payload


async def _generate_google_username(session: AsyncSession, email: str) -> str:
    base = re.sub(r"[^A-Za-z0-9_.-]+", "-", email.split("@", 1)[0]).strip("._-") or "user"
    if len(base) < 3:
        base = f"{base}-user"
    base = base[:50].strip("._-") or "user"

    for suffix_number in range(1000):
        suffix = "" if suffix_number == 0 else f"-{suffix_number}"
        candidate = f"{base[: 50 - len(suffix)]}{suffix}"
        if await get_user_by_username(session, candidate) is None:
            return candidate

    raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Could not generate a unique username")


async def authenticate_google_user(session: AsyncSession, payload: GoogleAuthRequest) -> TokenResponse:
    google_payload = await run_in_threadpool(verify_google_id_token, payload.credential)

    google_sub = google_payload.get("sub")
    if not isinstance(google_sub, str) or not google_sub:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid Google credential")

    raw_email = google_payload.get("email")
    if not isinstance(raw_email, str):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Google credential does not contain email")

    email_verified = google_payload.get("email_verified")
    if email_verified is not True and email_verified != "true":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Google email address is not verified")

    try:
        email = normalize_email(raw_email)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid Google email address") from exc

    user = await get_user_by_google_sub(session, google_sub)
    if user is not None:
        if not user.is_active:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="User account is inactive")
        if not user.is_verified:
            user.is_verified = True
            user.updated_at = utcnow()
            session.add(user)
            await session.commit()
            await session.refresh(user)
        return _token_response_for_user(user)

    user = await get_user_by_email(session, email)
    if user is not None:
        if not user.is_active:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="User account is inactive")
        if user.google_sub and user.google_sub != google_sub:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Email is linked to another Google account",
            )

        user.google_sub = google_sub
        user.is_verified = True
        user.updated_at = utcnow()
    else:
        user = User(
            email=email,
            username=await _generate_google_username(session, email),
            google_sub=google_sub,
            is_verified=True,
            language=payload.language,
        )

    session.add(user)
    try:
        await session.commit()
    except IntegrityError as exc:
        await session.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Google account is already linked to another user",
        ) from exc
    await session.refresh(user)
    return _token_response_for_user(user)


async def update_user(session: AsyncSession, user: User, payload: UpdateUserRequest) -> User:
    user.language = payload.language
    user.updated_at = utcnow()
    session.add(user)
    await session.commit()
    return user


async def confirm_email(session: AsyncSession, token: str) -> User:
    # noinspection PyTypeChecker
    token_query = select(EmailVerificationToken).where(
        col(EmailVerificationToken.token_hash) == hash_token(token),
        col(EmailVerificationToken.used_at).is_(None),
    )
    token_result = await session.exec(token_query)
    db_token = token_result.one_or_none()
    if db_token is None or db_token.expires_at < utcnow():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid or expired email confirmation token",
        )

    # noinspection PyTypeChecker
    user = await session.get(User, db_token.user_id)
    if user is None or not user.is_active:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid email confirmation token")

    db_token.used_at = utcnow()
    user.is_verified = True
    user.updated_at = utcnow()
    session.add(user)
    session.add(db_token)
    await session.commit()
    await session.refresh(user)
    return user


async def resend_verification_email(session: AsyncSession, email: str) -> None:
    user = await get_user_by_email(session, email)
    if user is None or not user.is_active or user.is_verified:
        return

    token = await _create_email_verification_token(session, user)
    await _send_verification_email(user, token)


async def request_password_reset(session: AsyncSession, email: str) -> None:
    user = await get_user_by_email(session, email)
    if user is None or not user.is_active:
        return

    token = await _create_password_reset_token(session, user)
    await _send_password_reset_email(user, token)


async def reset_password(session: AsyncSession, payload: ResetPasswordRequest) -> None:
    # noinspection PyTypeChecker
    token_query = select(PasswordResetToken).where(
        col(PasswordResetToken.token_hash) == hash_token(payload.token),
        col(PasswordResetToken.used_at).is_(None),
    )
    token_result = await session.exec(token_query)
    db_token = token_result.one_or_none()
    if db_token is None or db_token.expires_at < utcnow():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid or expired password reset token",
        )

    # noinspection PyTypeChecker
    user = await session.get(User, db_token.user_id)
    if user is None or not user.is_active:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid password reset token")

    now = utcnow()
    user.hashed_password = get_password_hash(payload.new_password)
    user.updated_at = now
    active_tokens_result = await session.exec(
        select(PasswordResetToken).where(
            col(PasswordResetToken.user_id) == user.id,
            col(PasswordResetToken.used_at).is_(None),
        )
    )
    active_tokens = active_tokens_result.all()
    for active_token in active_tokens:
        active_token.used_at = now
        session.add(active_token)
    session.add(user)
    await session.commit()
