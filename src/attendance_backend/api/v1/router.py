from fastapi import APIRouter

from attendance_backend.modules.accounts.router import router as auth
from attendance_backend.modules.accounts.users import router as users

router = APIRouter()
router.include_router(auth)
router.include_router(users)
