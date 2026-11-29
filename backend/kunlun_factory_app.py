"""Same-origin Kunlun deployment wrapper; upstream API contracts stay unchanged."""
from pathlib import Path
from contextlib import asynccontextmanager

from fastapi import FastAPI
from starlette.exceptions import HTTPException
from starlette.staticfiles import StaticFiles

from factory_app import app as factory
from api.kunlun_access import router as shared_access
from api.tensor_missions import write_mission_supervision_event
from services.mission_supervision import mission_supervision_lifespan


class ConsoleFiles(StaticFiles):
    async def get_response(self, path, scope):
        try:
            return await super().get_response(path, scope)
        except HTTPException as exc:
            # API failures and missing assets must not turn into successful HTML.
            if (exc.status_code != 404 or scope['method'] not in {'GET', 'HEAD'}
                    or path == 'api' or path.startswith('api/')
                    or Path(path).suffix or path.startswith('assets/')):
                raise
            return await super().get_response('index.html', scope)


factory.include_router(shared_access, prefix='/api/v1')
factory.mount('/', ConsoleFiles(
    directory=Path(__file__).resolve().parents[1] / 'frontend-factory/dist',
    html=True), name='kunlun-console')
app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
app.mount('/factory-v2', factory)


@asynccontextmanager
async def lifespan(_app):
    # ASGI lifespan is delivered to the top-level wrapper, not its mounted app.
    # Keep the shared mission supervision state on the mounted API instance so
    # its health endpoint and claim path observe the same supervisor.
    async with mission_supervision_lifespan(
        factory, event_writer=write_mission_supervision_event
    ):
        yield


app.router.lifespan_context = lifespan
