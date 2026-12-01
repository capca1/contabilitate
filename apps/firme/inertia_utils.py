import json
from typing import Any

from django.http import QueryDict


def payload_dict(request) -> dict[str, Any]:
    """Extrage datele trimise prin POST/PUT/PATCH (JSON din Inertia sau form-data clasic)."""
    if request.content_type and 'application/json' in request.content_type:
        if not request.body:
            return {}
        try:
            data = json.loads(request.body.decode('utf-8'))
            return data if isinstance(data, dict) else {}
        except (ValueError, UnicodeDecodeError):
            return {}
    return request.POST


def payload_querydict(request) -> QueryDict:
    """Construiește un QueryDict compatibil cu Django Form din JSON sau POST clasic."""
    if not (request.content_type and 'application/json' in request.content_type):
        return request.POST
    data = payload_dict(request)
    qd = QueryDict(mutable=True)
    for k, v in data.items():
        if isinstance(v, list):
            qd.setlist(k, ['' if x is None else str(x) for x in v])
        elif isinstance(v, bool):
            qd[k] = 'on' if v else 'false'
        elif v is None:
            qd[k] = ''
        else:
            qd[k] = str(v)
    return qd


def form_errors(form) -> dict[str, str]:
    """Returnează prima eroare pe fiecare câmp (inclusiv `__all__`) pentru Inertia."""
    return {k: str(v[0]) for k, v in form.errors.items() if v}


def page_meta(page) -> dict[str, Any]:
    """Metadate de paginare standardizate pentru componenta PaginationBar."""
    return {
        'page': page.number,
        'numPages': page.paginator.num_pages,
        'hasPrevious': page.has_previous(),
        'hasNext': page.has_next(),
        'previousPage': page.previous_page_number() if page.has_previous() else None,
        'nextPage': page.next_page_number() if page.has_next() else None,
    }
