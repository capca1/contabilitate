import json
import re


def inertia_page(response) -> dict:
    """Extrage obiectul Inertia (`component`, `props`, `flash`) dintr-un răspuns Django."""
    if response.headers.get('X-Inertia') == 'true':
        return json.loads(response.content)
    html = response.content.decode('utf-8')
    m = re.search(
        r'<script data-page="app" type="application/json">(.*?)</script>',
        html,
        re.DOTALL,
    )
    assert m, 'Răspunsul nu conține payload Inertia (<script data-page="app">).'
    raw = (
        m.group(1)
        .replace('\\u0026', '&')
        .replace('\\u003c', '<')
        .replace('\\u003e', '>')
    )
    return json.loads(raw)


def flash_text(response) -> str:
    """Concatenează toate mesajele flash din răspunsul Inertia."""
    page = inertia_page(response)
    msgs = (page.get('flash') or {}).get('messages') or []
    return '\n'.join(m.get('message', '') for m in msgs)
