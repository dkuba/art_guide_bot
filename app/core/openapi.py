#app\core\openapi.py
# app/core/openapi.py
from fastapi import FastAPI
from fastapi.openapi.utils import get_openapi


def enable_bearer_security(app: FastAPI) -> None:
    """Патчит app.openapi, чтобы в Swagger была кнопка Authorize."""
    def custom_openapi():
        if app.openapi_schema:
            return app.openapi_schema
        schema = get_openapi(title=app.title, version=app.version, routes=app.routes)
        schema.setdefault("components", {}).setdefault("securitySchemes", {})
        schema["components"]["securitySchemes"]["BearerAuth"] = {
            "type": "http",
            "scheme": "bearer",
            "bearerFormat": "Token",
        }
        schema["security"] = [{"BearerAuth": []}]
        app.openapi_schema = schema
        return app.openapi_schema

    app.openapi = custom_openapi  # type: ignore[method-assign]