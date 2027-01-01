import base64
import json
import re
from hashlib import sha256
from pathlib import Path

from mewgenics_api.docs import PAGE, SWAGGER_UI

FIREBASE = Path(__file__).parent.parent / "firebase.json"


def test_the_content_policy_allows_the_docs_page() -> None:
    headers = json.loads(FIREBASE.read_text(encoding="utf-8"))["hosting"]["headers"][0]["headers"]
    [policy] = [header["value"] for header in headers if header["key"] == "Content-Security-Policy"]
    directives = {name: values for name, *values in map(str.split, policy.split(";"))}
    [script] = re.findall(r"<script>(.*?)</script>", PAGE, re.DOTALL)
    digest = base64.b64encode(sha256(script.encode()).digest()).decode()
    assert directives["script-src"] == ["'self'", f"'sha256-{digest}'", f"{SWAGGER_UI}/"]
    assert f"{SWAGGER_UI}/" in directives["style-src"]
    assert directives["frame-ancestors"] == ["'none'"]
