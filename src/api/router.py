from fastapi.routing import APIRouter

from api.api_v1 import admin, auth, feed, posts, users

api_router = APIRouter()
api_router.include_router(auth.router)
api_router.include_router(users.router)
api_router.include_router(posts.router)
api_router.include_router(feed.router)
api_router.include_router(admin.router)
