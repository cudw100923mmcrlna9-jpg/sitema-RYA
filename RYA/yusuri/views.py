from datetime import datetime, time, timedelta
from functools import wraps

from django.contrib import messages
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.db.models import Count, Q
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from .forms import (
    AvisoForm, CalificacionForm, HorarioForm, JustificanteForm, LoginForm, MateriaForm,
    PerfilEstudianteForm, RegistroDocenteForm, RegistroEstudianteForm, RegistroPadreForm,
    ReporteDocenteForm, RetardoDocenteForm, SeleccionAsistenciaForm,
)
from .models import (
    Asistencia, Calificacion, DocumentoTramite, Horario, Materia, Notificacion,
    PerfilDocente, PerfilEstudiante, PerfilPadre, Usuario,
)


# ------------------------------------------------------------------ helpers

def estudiante_actual(user):
    """Estudiante al que pertenece la sesión: el propio alumno o el hijo del padre de familia."""
    if user.rol == 'estudiante':
        return getattr(user, 'perfil_estudiante', None)
    if user.rol == 'padre':
        perfil = getattr(user, 'perfil_padre', None)
        return perfil.estudiante if perfil else None
    return None


def familia_required(view):
    """Solo alumnos y padres de familia (con perfil creado)."""
    @wraps(view)
    def wrapper(request, *args, **kwargs):
        if request.user.es_personal:
            return redirect('dashboard_admin')
        estudiante = estudiante_actual(request.user)
        if estudiante is None:
            logout(request)
            messages.error(request, 'Tu cuenta no tiene un perfil de estudiante asociado.')
            return redirect('login')
        request.estudiante = estudiante
        return view(request, *args, **kwargs)
    return login_required(wrapper)


def personal_required(view):
    """Solo administradores y docentes autorizados."""
    @wraps(view)
    def wrapper(request, *args, **kwargs):
        if not request.user.es_personal:
            if request.user.rol in ('estudiante', 'padre'):
                return redirect('dashboard_alumno')
            logout(request)
            messages.error(request, 'Tu cuenta aún no está autorizada por el administrador.')
            return redirect('login')
        return view(request, *args, **kwargs)
    return login_required(wrapper)


def admin_required(view):
    """Solo administradores."""
    @wraps(view)
    def wrapper(request, *args, **kwargs):
        if request.user.rol != 'admin':
            messages.error(request, 'Solo el administrador puede entrar a esa sección.')
            return redirect('dashboard_admin')
        return view(request, *args, **kwargs)
    return personal_required(wrapper)


def notificar_familia(estudiante, mensaje):
    usuarios = [estudiante.usuario] + [p.usuario for p in estudiante.padres.select_related('usuario')]
    Notificacion.objects.bulk_create([Notificacion(usuario=u, mensaje=mensaje[:255]) for u in usuarios])


def resumen_asistencia(queryset):
    r = queryset.aggregate(
        total=Count('id'),
        asistencias=Count('id', filter=Q(estado='asistencia')),
        faltas=Count('id', filter=Q(estado='falta')),
        retardos=Count('id', filter=Q(estado='retardo')),
    )
    r['porcentaje'] = round(r['asistencias'] * 100 / r['total'], 1) if r['total'] else 0
    return r


def saludo():
    hora = timezone.localtime().hour
    if hora < 12:
        return 'buenos días'
    if hora < 19:
        return 'buenas tardes'
    return 'buenas noches'


def destino_por_rol(user):
    return 'dashboard_admin' if user.es_personal else 'dashboard_alumno'


# --------------------------------------------------------------------- auth

def login_view(request):
    if request.user.is_authenticated:
        return redirect(destino_por_rol(request.user))
    form = LoginForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        user = authenticate(request, username=form.cleaned_data['correo'].lower(),
                            password=form.cleaned_data['password'])
        if user is None:
            messages.error(request, 'Correo o contraseña incorrectos.')
        elif user.rol == 'docente' and not user.es_personal:
            messages.warning(request, 'Tu cuenta de docente está pendiente de autorización por el administrador.')
        else:
            login(request, user)
            return redirect(destino_por_rol(user))
    return render(request, 'auth/login.html', {'form': form})


def logout_view(request):
    logout(request)
    return redirect('login')


@transaction.atomic
def registro_estudiante(request):
    form = RegistroEstudianteForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        d = form.cleaned_data
        user = Usuario.objects.create_user(
            username=d['correo'], email=d['correo'], password=d['password'],
            nombre_completo=d['nombre'], rol='estudiante',
        )
        PerfilEstudiante.objects.create(
            usuario=user, curp=d['curp'], numero_control=d['numero_control'], grupo=d['grupo'],
            semestre=int(d['semestre']), carrera_tecnica=d['carrera_tecnica'], turno=d['turno'],
        )
        messages.success(request, 'Perfil de estudiante creado. Ya puedes iniciar sesión.')
        return redirect('login')
    return render(request, 'auth/registro.html', {
        'form': form, 'titulo': 'creación de perfil', 'icono': 'bi-person-vcard',
    })


@transaction.atomic
def registro_docente(request):
    form = RegistroDocenteForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        d = form.cleaned_data
        user = Usuario.objects.create_user(
            username=d['correo'], email=d['correo'], password=d['password'],
            nombre_completo=d['nombre'], rol='docente',
        )
        PerfilDocente.objects.create(usuario=user, curp=d['curp'], telefono=d['telefono'])
        messages.success(request, 'Perfil de docente creado. El administrador debe autorizar tu cuenta antes de que puedas entrar.')
        return redirect('login')
    return render(request, 'auth/registro.html', {
        'form': form, 'titulo': 'creación de perfil de docente', 'icono': 'bi-person-workspace',
    })


@transaction.atomic
def registro_padre(request):
    form = RegistroPadreForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        d = form.cleaned_data
        estudiante = PerfilEstudiante.objects.get(numero_control=d['numero_control'])
        user = Usuario.objects.create_user(
            username=d['correo'], email=d['correo'], password=d['password'],
            nombre_completo=d['nombre'], rol='padre',
        )
        PerfilPadre.objects.create(usuario=user, curp=d['curp'], estudiante=estudiante)
        messages.success(request, 'Perfil de padre de familia creado. Ya puedes iniciar sesión.')
        return redirect('login')
    return render(request, 'auth/registro.html', {
        'form': form, 'titulo': 'creación de perfil de padre de familia', 'icono': 'bi-people',
    })


# ------------------------------------------- alumno / padre de familia

def _clases_proximas(grupo, limite=4):
    """Clases que le quedan hoy; si ya no hay, las del siguiente día con clases."""
    ahora = timezone.localtime()
    for adelanto in range(0, 7):
        fecha = ahora.date() + timedelta(days=adelanto)
        if fecha.weekday() > 4:
            continue
        clases = Horario.objects.filter(grupo=grupo, dia=fecha.weekday()).select_related('materia')
        if adelanto == 0:
            clases = clases.filter(hora_fin__gte=ahora.time())
        clases = list(clases[:limite])
        if clases:
            etiqueta = 'hoy' if adelanto == 0 else ('mañana' if adelanto == 1 else clases[0].get_dia_display().lower())
            return clases, etiqueta
    return [], ''


@familia_required
def dashboard_alumno(request):
    est = request.estudiante
    resumen = resumen_asistencia(est.asistencias.all())
    clases, etiqueta = _clases_proximas(est.grupo)
    return render(request, 'alumno/dashboard.html', {
        'perfil': est,
        'resumen': resumen,
        'barra_asist': round(resumen['asistencias'] * 100 / resumen['total']) if resumen['total'] else 0,
        'barra_falta': round(resumen['faltas'] * 100 / resumen['total']) if resumen['total'] else 0,
        'barra_retardo': round(resumen['retardos'] * 100 / resumen['total']) if resumen['total'] else 0,
        'clases': clases,
        'etiqueta_dia': etiqueta,
        'ultimas': est.asistencias.select_related('materia')[:4],
    })


@familia_required
def calificaciones(request):
    est = request.estudiante
    try:
        semestre = int(request.GET.get('semestre', est.semestre))
    except ValueError:
        semestre = est.semestre
    semestre = min(max(semestre, 1), 6)
    filas = est.calificaciones.filter(materia__semestre=semestre).select_related('materia')
    totales = [f.total for f in filas if f.total is not None]
    promedio = round(sum(totales) / len(totales), 1) if totales else None
    return render(request, 'alumno/calificaciones.html', {
        'perfil': est, 'filas': filas, 'semestre': semestre,
        'semestres': range(1, est.semestre + 1), 'promedio': promedio,
    })


@familia_required
def horario(request):
    est = request.estudiante
    por_dia = []
    for numero, nombre in Horario.DIAS:
        por_dia.append((nombre, Horario.objects.filter(grupo=est.grupo, dia=numero).select_related('materia', 'docente__usuario')))
    return render(request, 'alumno/horario.html', {'perfil': est, 'por_dia': por_dia})


@familia_required
def notificaciones(request):
    lista = list(request.user.notificaciones.all()[:50])
    request.user.notificaciones.filter(leida=False).update(leida=True)
    return render(request, 'alumno/notificaciones.html', {'lista': lista})


@familia_required
def calendario(request):
    return render(request, 'alumno/calendario.html')


def _crear_tramite(request, form_class, tipo, plantilla, titulo):
    est = request.estudiante
    form = form_class(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        t = form.save(commit=False)
        t.estudiante = est
        t.creado_por = request.user
        t.tipo = tipo
        t.save()
        messages.success(request, f'{t.get_tipo_display()} generado correctamente.')
        return redirect('tramite_detalle', pk=t.pk)
    return render(request, plantilla, {'form': form, 'perfil': est, 'titulo': titulo})


@familia_required
def generar_justificante(request):
    return _crear_tramite(request, JustificanteForm, 'justificante', 'alumno/tramite_form.html', 'generar justificante')


@familia_required
def mis_tramites(request):
    return render(request, 'alumno/mis_tramites.html', {
        'tramites': request.estudiante.tramites.all(),
    })


@login_required
def tramite_detalle(request, pk):
    """Vista imprimible de un reporte, retardo o justificante."""
    t = get_object_or_404(DocumentoTramite.objects.select_related('estudiante__usuario'), pk=pk)
    if request.user.es_personal:
        pass
    elif estudiante_actual(request.user) != t.estudiante:
        raise Http404
    est = t.estudiante
    filas = []
    if t.tipo == 'justificante':
        for m in Materia.objects.filter(semestre=est.semestre):
            h = Horario.objects.filter(grupo=est.grupo, materia=m).select_related('docente__usuario').first()
            filas.append({'materia': m.nombre, 'docente': h.docente.usuario.nombre if h and h.docente else ''})
        filas += [{'materia': '', 'docente': ''}] * max(0, 5 - len(filas))
    return render(request, 'alumno/tramite_detalle.html', {
        't': t, 'perfil': est, 'filas': filas, 'es_personal': request.user.es_personal,
    })


@familia_required
def perfil_alumno(request):
    return render(request, 'alumno/perfil.html', {'perfil': request.estudiante})


@familia_required
def perfil_editar(request):
    if request.user.rol != 'estudiante':
        messages.error(request, 'Solo el estudiante puede editar su perfil.')
        return redirect('perfil_alumno')
    form = PerfilEstudianteForm(request.POST or None, instance=request.estudiante)
    if request.method == 'POST' and form.is_valid():
        form.save()
        messages.success(request, 'Perfil actualizado.')
        return redirect('perfil_alumno')
    return render(request, 'alumno/perfil_editar.html', {'form': form, 'perfil': request.estudiante})


# ------------------------------------------------ panel (admin / docente)

@personal_required
def dashboard_admin(request):
    hoy = timezone.localdate()
    de_hoy = Asistencia.objects.filter(fecha=hoy)
    hoy_res = resumen_asistencia(de_hoy)
    general = resumen_asistencia(Asistencia.objects.all())

    total = general['total'] or 1
    a, f, r = (general[k] * 100 / total for k in ('asistencias', 'faltas', 'retardos'))
    if general['total']:
        donut = (f"conic-gradient(#8e7cc3 0 {a:.2f}%, #e8a5b1 {a:.2f}% {a + f:.2f}%, "
                 f"#efd08f {a + f:.2f}% 100%)")
    else:
        donut = 'conic-gradient(#cfc8de 0 100%)'

    grupos = []
    for g in (Asistencia.objects.values('estudiante__grupo')
              .annotate(total=Count('id'), ok=Count('id', filter=Q(estado='asistencia')))
              .order_by('estudiante__grupo')):
        grupos.append({'grupo': g['estudiante__grupo'], 'pct': round(g['ok'] * 100 / g['total'])})

    actividades = []
    for x in Asistencia.objects.filter(estado='falta').select_related('estudiante__usuario')[:5]:
        actividades.append((x.registrado, f'se registró una falta del alumno {x.estudiante.usuario.nombre}'))
    for t in DocumentoTramite.objects.select_related('estudiante__usuario')[:5]:
        verbo = {'aprobado': 'se aprobó', 'rechazado': 'se rechazó'}.get(t.estado, 'se generó')
        actividades.append((timezone.make_aware(datetime.combine(t.fecha, time.min)),
                            f'{verbo} un {t.get_tipo_display().lower()} del alumno {t.estudiante.usuario.nombre}'))
    actividades.sort(key=lambda x: x[0], reverse=True)

    return render(request, 'panel/dashboard.html', {
        'total_alumnos': PerfilEstudiante.objects.count(),
        'presentes': hoy_res['asistencias'], 'retardos': hoy_res['retardos'], 'faltas': hoy_res['faltas'],
        'general': general, 'donut': donut, 'grupos': grupos,
        'actividades': [x[1] for x in actividades[:3]],
        'saludo': saludo(),
    })


@personal_required
def alumnos(request):
    q = request.GET.get('q', '').strip()
    lista = PerfilEstudiante.objects.select_related('usuario')
    if q:
        lista = lista.filter(
            Q(usuario__nombre_completo__icontains=q) | Q(numero_control__icontains=q)
            | Q(grupo__icontains=q) | Q(curp__icontains=q)
        )
    return render(request, 'panel/alumnos.html', {'lista': lista, 'q': q})


@personal_required
def alumno_detalle(request, pk):
    est = get_object_or_404(PerfilEstudiante.objects.select_related('usuario'), pk=pk)
    return render(request, 'panel/alumno_detalle.html', {
        'perfil': est,
        'resumen': resumen_asistencia(est.asistencias.all()),
        'calificaciones': est.calificaciones.select_related('materia'),
        'tramites': est.tramites.all()[:10],
    })


@personal_required
def calificar_alumno(request, pk):
    est = get_object_or_404(PerfilEstudiante.objects.select_related('usuario'), pk=pk)
    form = CalificacionForm(request.POST or None)
    form.fields['materia'].queryset = Materia.objects.filter(semestre=est.semestre)
    if request.method == 'POST' and form.is_valid():
        d = form.cleaned_data
        Calificacion.objects.update_or_create(
            estudiante=est, materia=d['materia'],
            defaults={'parcial1': d['parcial1'], 'parcial2': d['parcial2'], 'parcial3': d['parcial3']},
        )
        notificar_familia(est, f"Se registraron calificaciones de {d['materia'].nombre}.")
        messages.success(request, 'Calificaciones guardadas.')
        return redirect('alumno_detalle', pk=est.pk)
    return render(request, 'panel/calificar.html', {'form': form, 'perfil': est})


@personal_required
def registrar_asistencia(request):
    hoy = timezone.localdate()
    datos = request.POST if request.method == 'POST' else request.GET
    form = SeleccionAsistenciaForm(datos) if datos else SeleccionAsistenciaForm(initial={'fecha': hoy})
    filas, contexto = [], {}
    if datos and form.is_valid():
        grupo, materia, fecha = form.cleaned_data['grupo'], form.cleaned_data['materia'], form.cleaned_data['fecha']
        estudiantes = list(PerfilEstudiante.objects.filter(grupo__iexact=grupo).select_related('usuario'))
        existentes = {a.estudiante_id: a.estado for a in
                      Asistencia.objects.filter(fecha=fecha, materia=materia, estudiante__in=estudiantes)}
        if request.method == 'POST':
            with transaction.atomic():
                for e in estudiantes:
                    estado = request.POST.get(f'est_{e.pk}')
                    if estado not in dict(Asistencia.ESTADOS):
                        continue
                    anterior = existentes.get(e.pk)
                    Asistencia.objects.update_or_create(
                        estudiante=e, materia=materia, fecha=fecha, defaults={'estado': estado})
                    if estado != anterior and estado in ('falta', 'retardo'):
                        notificar_familia(
                            e, f"{'Falta' if estado == 'falta' else 'Retardo'} registrado el {fecha:%d/%m/%Y}"
                               f"{' en ' + materia.nombre if materia else ''}.")
            messages.success(request, f'Asistencia del grupo {grupo} guardada.')
            return redirect('asistencia')
        filas = [{'e': e, 'estado': existentes.get(e.pk, 'asistencia')} for e in estudiantes]
        contexto = {
            'grupo': grupo, 'fecha_iso': fecha.isoformat(),
            'materia_id': materia.pk if materia else '', 'consultado': True,
        }
    return render(request, 'panel/asistencia.html', {
        'form': form, 'filas': filas, 'estados': Asistencia.ESTADOS, **contexto,
    })


@admin_required
def materias(request):
    form = MateriaForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        form.save()
        messages.success(request, 'Materia agregada.')
        return redirect('materias')
    return render(request, 'panel/materias.html', {'form': form, 'lista': Materia.objects.all()})


@admin_required
def horarios(request):
    form = HorarioForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        form.save()
        messages.success(request, 'Clase agregada al horario.')
        return redirect('horarios')
    return render(request, 'panel/horarios.html', {
        'form': form, 'lista': Horario.objects.select_related('materia', 'docente__usuario'),
    })


@admin_required
def profesores(request):
    return render(request, 'panel/profesores.html', {
        'lista': PerfilDocente.objects.select_related('usuario').order_by('autorizado', 'usuario__nombre_completo'),
    })


@admin_required
@require_POST
def profesor_autorizar(request, pk):
    docente = get_object_or_404(PerfilDocente, pk=pk)
    docente.autorizado = not docente.autorizado
    docente.save(update_fields=['autorizado'])
    messages.success(request, f"Docente {'autorizado' if docente.autorizado else 'desautorizado'}.")
    return redirect('profesores')


def _crear_tramite_personal(request, form_class, tipo, titulo):
    """El docente (o administrador) genera un reporte o retardo para un alumno."""
    inicial = {}
    if request.GET.get('alumno', '').isdigit():
        inicial['estudiante'] = request.GET['alumno']
    form = form_class(request.POST or None, initial=inicial)
    if request.method == 'POST' and form.is_valid():
        t = form.save(commit=False)
        t.creado_por = request.user
        t.tipo = tipo
        t.save()
        notificar_familia(t.estudiante, f"Se generó un {t.get_tipo_display().lower()} a "
                                        f"{t.estudiante.usuario.nombre} el {t.fecha:%d/%m/%Y}.")
        messages.success(request, f'{t.get_tipo_display()} generado correctamente.')
        return redirect('tramite_detalle', pk=t.pk)
    return render(request, 'panel/tramite_form.html', {'form': form, 'titulo': titulo})


@personal_required
def crear_reporte(request):
    return _crear_tramite_personal(request, ReporteDocenteForm, 'reporte', 'generar reporte')


@personal_required
def crear_retardo(request):
    return _crear_tramite_personal(request, RetardoDocenteForm, 'retardo', 'generar retardo')


@personal_required
def reportes(request):
    return render(request, 'panel/tramites.html', {
        'titulo': 'reportes y retardos', 'resolver': False,
        'lista': DocumentoTramite.objects.filter(tipo__in=['reporte', 'retardo']).select_related('estudiante__usuario'),
    })


@personal_required
def justificantes(request):
    return render(request, 'panel/tramites.html', {
        'titulo': 'justificantes', 'resolver': True,
        'lista': DocumentoTramite.objects.filter(tipo='justificante').select_related('estudiante__usuario'),
    })


@personal_required
@require_POST
def tramite_resolver(request, pk):
    t = get_object_or_404(DocumentoTramite, pk=pk)
    accion = request.POST.get('accion')
    if accion in ('aprobado', 'rechazado'):
        t.estado = accion
        t.save(update_fields=['estado'])
        notificar_familia(t.estudiante, f"Tu {t.get_tipo_display().lower()} del {t.fecha:%d/%m/%Y} fue "
                                        f"{'aprobado' if accion == 'aprobado' else 'rechazado'}.")
        messages.success(request, f'{t.get_tipo_display()} {accion}.')
    return redirect('reportes' if request.POST.get('next') == 'reportes' else 'justificantes')


@personal_required
def avisos(request):
    form = AvisoForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        d = form.cleaned_data
        if d['destino'] == 'grupo':
            estudiantes = PerfilEstudiante.objects.filter(grupo__iexact=d['grupo'])
        else:
            estudiantes = PerfilEstudiante.objects.all()
        usuarios = set()
        for e in estudiantes.select_related('usuario').prefetch_related('padres__usuario'):
            usuarios.add(e.usuario)
            usuarios.update(p.usuario for p in e.padres.all())
        Notificacion.objects.bulk_create([Notificacion(usuario=u, mensaje=d['mensaje']) for u in usuarios])
        messages.success(request, f'Aviso enviado a {len(usuarios)} usuario(s).')
        return redirect('avisos')
    return render(request, 'panel/avisos.html', {'form': form})


@personal_required
def panel_configuracion(request):
    return render(request, 'panel/configuracion.html')
