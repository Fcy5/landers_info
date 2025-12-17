# 一级router
from fastapi import APIRouter

from API.app.lander.view import lander_router

ld_router = APIRouter(prefix="/api/v1/LanderInfo")
ld_router.include_router(lander_router)

