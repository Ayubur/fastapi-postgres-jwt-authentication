from fastapi import APIRouter, Depends, status

from app.core import messages
from app.core.enums import ResponseType
from app.dependencies import get_auth_service
from app.schemas.auth import LoginRequest, RefreshRequest, TokenResponse
from app.schemas.response import APIResponse
from app.schemas.user import UserCreate, UserOut
from app.services.auth_service import AuthService

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/register", response_model=APIResponse[UserOut], status_code=status.HTTP_201_CREATED)
async def register(
    payload: UserCreate, service: AuthService = Depends(get_auth_service)
) -> APIResponse[UserOut]:
    user = await service.register(payload.email, payload.password)
    return APIResponse(
        type=ResponseType.RESULT,
        message=messages.USER_REGISTERED,
        result=UserOut.model_validate(user),
        code=status.HTTP_201_CREATED,
    )


@router.post("/login", response_model=APIResponse[TokenResponse])
async def login(
    payload: LoginRequest, service: AuthService = Depends(get_auth_service)
) -> APIResponse[TokenResponse]:
    tokens = await service.login(payload.email, payload.password)
    return APIResponse(
        type=ResponseType.RESULT,
        message=messages.LOGIN_SUCCESSFUL,
        result=tokens,
        code=status.HTTP_200_OK,
    )


@router.post("/refresh", response_model=APIResponse[TokenResponse])
async def refresh(
    payload: RefreshRequest, service: AuthService = Depends(get_auth_service)
) -> APIResponse[TokenResponse]:
    tokens = await service.refresh_token(payload.refresh_token)
    return APIResponse(
        type=ResponseType.RESULT,
        message=messages.TOKEN_REFRESHED,
        result=tokens,
        code=status.HTTP_200_OK,
    )
