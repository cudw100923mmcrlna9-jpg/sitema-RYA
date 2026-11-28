from django.utils import timezone


def cecytem(request):
    contexto = {'hoy': timezone.localtime()}
    user = getattr(request, 'user', None)
    if user is not None and user.is_authenticated:
        contexto['sin_leer'] = user.notificaciones.filter(leida=False).count()
    return contexto
