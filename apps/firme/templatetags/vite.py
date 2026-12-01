import json
from functools import lru_cache
from pathlib import Path

from django import template
from django.conf import settings
from django.templatetags.static import static
from django.utils.safestring import mark_safe

register = template.Library()


@lru_cache(maxsize=4)
def _load_manifest(path_str: str) -> dict:
    path = Path(path_str)
    if not path.exists():
        return {}
    return json.loads(path.read_text(encoding='utf-8'))


def _manifest() -> dict:
    path = Path(settings.BASE_DIR) / 'static' / 'dist' / '.vite' / 'manifest.json'
    if settings.DEBUG:
        _load_manifest.cache_clear()
    return _load_manifest(str(path))


@register.simple_tag
def vite_assets() -> str:
    """Include bundle-ul Vite compilat din static/dist sau serverul HMR în dezvoltare."""
    if getattr(settings, 'VITE_DEV', False):
        dev = 'http://127.0.0.1:5173/static/dist'
        return mark_safe(
            '<script type="module">'
            f'import RefreshRuntime from "{dev}/@react-refresh";'
            'RefreshRuntime.injectIntoGlobalHook(window);'
            'window.$RefreshReg$ = () => {};'
            'window.$RefreshSig$ = () => (type) => type;'
            'window.__vite_plugin_react_preamble_installed__ = true;'
            '</script>'
            f'<script type="module" src="{dev}/@vite/client"></script>'
            f'<script type="module" src="{dev}/src/main.tsx"></script>'
        )

    manifest = _manifest()
    entry = manifest.get('src/main.tsx')
    if not entry:
        return ''

    tags: list[str] = []
    for css in entry.get('css', []):
        tags.append(f'<link rel="stylesheet" href="{static(f"dist/{css}")}">')
    for imp in entry.get('imports', []):
        imp_entry = manifest.get(imp)
        if imp_entry:
            for css in imp_entry.get('css', []):
                tags.append(f'<link rel="stylesheet" href="{static(f"dist/{css}")}">')
    entry_file = entry['file']
    tags.append(f'<script type="module" src="{static(f"dist/{entry_file}")}"></script>')
    return mark_safe('\n  '.join(tags))
