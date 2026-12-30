from fastapi import APIRouter, Depends, status
from sqlmodel.ext.asyncio.session import AsyncSession

from app.api.deps import get_current_verified_user
from app.db.session import get_session
from app.models.user import User
from app.schemas.auth import (
    ConfirmEmailRequest,
    EmailRequest,
    GoogleAuthRequest,
    LoginRequest,
    MessageResponse,
    RegisterRequest,
    ResetPasswordRequest,
    TokenResponse,
    UpdateUserRequest,
    UserRead,
)
from app.services.auth import (
    authenticate_user,
    authenticate_google_user,
    confirm_email,
    register_user,
    request_password_reset,
    resend_verification_email,
    reset_password,
    update_user,
)

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/register", response_model=UserRead, status_code=status.HTTP_201_CREATED)
async def register(payload: RegisterRequest, session: AsyncSession = Depends(get_session)) -> User:
    return await register_user(session, payload)


@router.post("/login", response_model=TokenResponse)
async def login(payload: LoginRequest, session: AsyncSession = Depends(get_session)) -> TokenResponse:
    return await authenticate_user(session, payload)


@router.post("/google", response_model=TokenResponse)
async def google_auth(payload: GoogleAuthRequest, session: AsyncSession = Depends(get_session)) -> TokenResponse:
    return await authenticate_google_user(session, payload)


@router.post("/confirm-email", response_model=MessageResponse)
async def confirm_email_address(
    payload: ConfirmEmailRequest,
    session: AsyncSession = Depends(get_session),
) -> MessageResponse:
    await confirm_email(session, payload.token)
    return MessageResponse(detail="Email address confirmed")


@router.post("/resend-verification", response_model=MessageResponse)
async def resend_email_verification(
    payload: EmailRequest,
    session: AsyncSession = Depends(get_session),
) -> MessageResponse:
    await resend_verification_email(session, payload.email)
    return MessageResponse(detail="If the account exists and is not verified, a confirmation email has been sent")


@router.post("/forgot-password", response_model=MessageResponse)
async def forgot_password(payload: EmailRequest, session: AsyncSession = Depends(get_session)) -> MessageResponse:
    await request_password_reset(session, payload.email)
    return MessageResponse(detail="If the account exists, a password reset email has been sent")


@router.post("/reset-password", response_model=MessageResponse)
async def reset_user_password(
    payload: ResetPasswordRequest,
    session: AsyncSession = Depends(get_session),
) -> MessageResponse:
    await reset_password(session, payload)
    return MessageResponse(detail="Password has been reset")


@router.get("/me", response_model=UserRead)
async def read_current_user(current_user: User = Depends(get_current_verified_user)) -> User:
    return current_user


@router.patch("/me", response_model=UserRead)
async def edit_current_user(
    payload: UpdateUserRequest,
    current_user: User = Depends(get_current_verified_user),
    session: AsyncSession = Depends(get_session),
) -> User:
    return await update_user(session, current_user, payload)
