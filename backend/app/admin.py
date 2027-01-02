"""Admin panel at /admin, available to users with is_admin set."""

from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.concurrency import run_in_threadpool
from sqladmin import Admin, ModelView
from sqladmin.authentication import AuthenticationBackend
from sqlalchemy.ext.asyncio import AsyncEngine
from sqlmodel.ext.asyncio.session import AsyncSession
from starlette.requests import Request

from app.core.config import settings
from app.core.security import verify_password
from app.models import (
    Army,
    ArmyPathStep,
    Battle,
    Building,
    Player,
    PlayerRelation,
    RecruitmentOrder,
    Territory,
    User,
    World,
)
from app.repositories.users import get_user_by_email, get_user_by_google_sub
from app.schemas.auth import normalize_email
from app.services.auth import verify_google_id_token

SESSION_KEY = "admin_user_id"
TEMPLATES_DIR = Path(__file__).parent / "templates"


def _can_use_admin(user: User | None) -> bool:
    return user is not None and user.is_admin and user.is_active and user.is_verified


class AdminAuth(AuthenticationBackend):
    def __init__(self, engine: AsyncEngine) -> None:
        super().__init__(secret_key=settings.secret_key, max_age=8 * 60 * 60)
        self.engine = engine

    async def login(self, request: Request) -> bool:
        form = await request.form()
        if credential := form.get("credential"):
            user = await self._google_user(str(credential))
        else:
            user = await self._password_user(str(form.get("username", "")), str(form.get("password", "")))
        if not _can_use_admin(user):
            return False

        request.session[SESSION_KEY] = user.id
        return True

    async def _password_user(self, email: str, password: str) -> User | None:
        try:
            email = normalize_email(email)
        except ValueError:
            return None
        async with AsyncSession(self.engine) as session:
            user = await get_user_by_email(session, email)
        if user is None or not verify_password(password, user.hashed_password):
            return None
        return user

    async def _google_user(self, credential: str) -> User | None:
        """Find an existing account for a Google token. Unlike the game login, this never creates one."""
        try:
            payload = await run_in_threadpool(verify_google_id_token, credential)
        except HTTPException:
            return None

        google_sub = payload.get("sub")
        if not google_sub:
            return None
        async with AsyncSession(self.engine) as session:
            if user := await get_user_by_google_sub(session, google_sub):
                return user
            if payload.get("email_verified") not in (True, "true"):
                return None
            user = await get_user_by_email(session, str(payload.get("email", "")).strip().lower())
        # An account already linked to a different Google account must not match by e-mail.
        if user is None or user.google_sub:
            return None
        return user

    async def logout(self, request: Request) -> bool:
        request.session.clear()
        return True

    async def authenticate(self, request: Request) -> bool:
        # Checked against the database on every request, so revoking is_admin works immediately.
        user_id = request.session.get(SESSION_KEY)
        if user_id is None:
            return False
        async with AsyncSession(self.engine) as session:
            return _can_use_admin(await session.get(User, user_id))


class UserAdmin(ModelView, model=User):
    column_list = [User.id, User.email, User.username, User.is_admin, User.is_active, User.is_verified]
    column_details_exclude_list = [User.hashed_password]
    column_export_exclude_list = [User.hashed_password]
    form_columns = [User.email, User.username, User.is_admin, User.is_active, User.is_verified, User.language]
    column_searchable_list = [User.email, User.username]
    can_create = False  # accounts need a password or a Google login


class GameModelView(ModelView):
    column_list = "__all__"
    # Without this sqladmin leaves foreign keys out of the forms.
    form_include_pk = True


class WorldAdmin(GameModelView, model=World):
    form_columns = [World.is_active, World.created_at]


class PlayerAdmin(GameModelView, model=Player):
    form_columns = [
        Player.user_id,
        Player.world_id,
        Player.nickname,
        Player.wood,
        Player.stone,
        Player.food,
        Player.iron,
        Player.gold,
        Player.resources_updated_at,
        Player.hunger,
    ]


class PlayerRelationAdmin(GameModelView, model=PlayerRelation):
    form_columns = [PlayerRelation.player_id, PlayerRelation.target_id, PlayerRelation.stance]


class TerritoryAdmin(GameModelView, model=Territory):
    form_columns = [
        Territory.world_id,
        Territory.owner_id,
        Territory.q,
        Territory.r,
        Territory.has_castle,
        Territory.terrain,
    ]
    column_sortable_list = [Territory.id, Territory.owner_id, Territory.q, Territory.r, Territory.has_castle]
    # Castles first, otherwise they are lost among thousands of empty hexes.
    column_default_sort = [(Territory.has_castle, True), (Territory.id, False)]


class BuildingAdmin(GameModelView, model=Building):
    form_columns = [
        Building.territory_id,
        Building.building_type,
        Building.is_external,
        Building.level,
        Building.hp,
        Building.upgrade_finishes_at,
    ]


class ArmyAdmin(GameModelView, model=Army):
    name_plural = "Armies"
    form_columns = [
        Army.owner_id,
        Army.territory_id,
        Army.next_territory_id,
        Army.units,
        Army.start_progress,
        Army.target_progress,
        Army.departed_at,
        Army.arrives_at,
        Army.battle_id,
    ]


class BattleAdmin(GameModelView, model=Battle):
    column_list = [Battle.id, Battle.world_id, Battle.q, Battle.r, Battle.round, Battle.next_round_at]
    form_columns = [Battle.next_round_at, Battle.finished_at]
    can_create = False


class ArmyPathStepAdmin(GameModelView, model=ArmyPathStep):
    form_columns = [
        ArmyPathStep.army_id,
        ArmyPathStep.position,
        ArmyPathStep.territory_id,
        ArmyPathStep.target_progress,
    ]


class RecruitmentOrderAdmin(GameModelView, model=RecruitmentOrder):
    form_columns = [
        RecruitmentOrder.barracks_id,
        RecruitmentOrder.position,
        RecruitmentOrder.unit_type,
        RecruitmentOrder.remaining,
        RecruitmentOrder.seconds_per_unit,
        RecruitmentOrder.next_unit_at,
    ]


def setup_admin(app: FastAPI, engine: AsyncEngine) -> None:
    admin = Admin(
        app,
        engine,
        title=f"{settings.app_name} Admin",
        authentication_backend=AdminAuth(engine),
        templates_dir=str(TEMPLATES_DIR),
    )
    admin.templates.env.globals["google_client_id"] = settings.google_client_id
    for view in (
        UserAdmin,
        WorldAdmin,
        PlayerAdmin,
        PlayerRelationAdmin,
        TerritoryAdmin,
        BuildingAdmin,
        ArmyAdmin,
        BattleAdmin,
        ArmyPathStepAdmin,
        RecruitmentOrderAdmin,
    ):
        admin.add_view(view)
