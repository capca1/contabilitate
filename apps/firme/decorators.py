from functools import wraps

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect


def firma_necesara(view):
    """Cere autentificare + o firmă activă; altfel trimite la alegerea firmei."""
    @login_required
    @wraps(view)
    def wrapper(request, *a, **kw):
        if request.firma is None:
            messages.warning(request, 'Nu ai acces la nicio firmă. Cere unui administrator să te adauge.')
            return redirect('firme:alege')
        return view(request, *a, **kw)
    return wrapper
