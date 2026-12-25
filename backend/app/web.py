"""Serves the built React app, so the screens and the API share one origin."""

from pathlib import PurePath

from starlette.exceptions import HTTPException
from starlette.responses import Response
from starlette.staticfiles import StaticFiles
from starlette.types import Scope


class Screens(StaticFiles):
    async def get_response(self, path: str, scope: Scope) -> Response:
        top = next(iter(PurePath(path).parts), "")
        try:
            response = await super().get_response(path, scope)
        except HTTPException as error:
            # The app's own addresses, such as /calls/1, exist only in the browser.
            screen = not PurePath(path).suffix and top not in ("api", "assets")
            if error.status_code != 404 or not screen:
                raise
            response = await super().get_response("index.html", scope)
        # Asset names change with their content. The page that names them must always be fresh.
        response.headers["Cache-Control"] = (
            "public, max-age=31536000, immutable" if top == "assets" else "no-cache"
        )
        return response
