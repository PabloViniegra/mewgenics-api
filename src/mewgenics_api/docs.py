"""The page to try the API at `/docs`."""

from fastapi import APIRouter
from fastapi.responses import HTMLResponse

# It runs on the origin of the session cookie, so the browser must refuse any other file. A new
# version needs the hashes of its two files.
SWAGGER_UI = "https://cdn.jsdelivr.net/npm/swagger-ui-dist@5.36.0"
CSS_HASH = "sha384-z/AtSaOHGn5MJ5auAHXUypohywlIWLBZo1jeGmhdpVIbCnFhxAH92cwdV41oyINc"
JS_HASH = "sha384-fUpRgC19yPykTqzdrUbdAg8NTiu16NEKf9U12J+IJWCg8/1mEI8f2+PEIz60Wyd+"

PAGE = f"""<!doctype html>
<html lang="en">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>Mewgenics API - Swagger UI</title>
    <link rel="stylesheet" href="{SWAGGER_UI}/swagger-ui.css"
      integrity="{CSS_HASH}" crossorigin="anonymous">
  </head>
  <body>
    <div id="swagger-ui"></div>
    <script src="{SWAGGER_UI}/swagger-ui-bundle.js"
      integrity="{JS_HASH}" crossorigin="anonymous"></script>
    <script>
      SwaggerUIBundle({{
        url: "openapi.json",
        dom_id: "#swagger-ui",
        deepLinking: true,
        showExtensions: true,
        showCommonExtensions: true,
      }});
    </script>
  </body>
</html>
"""

router = APIRouter()


@router.get("/docs", include_in_schema=False)
def docs() -> HTMLResponse:
    return HTMLResponse(PAGE)
