from django.urls import path

from . import views

urlpatterns = [
    # autenticación
    path('', views.login_view, name='login'),
    path('logout/', views.logout_view, name='logout'),
    path('registro/estudiante/', views.registro_estudiante, name='registro_estudiante'),
    path('registro/docente/', views.registro_docente, name='registro_docente'),
    path('registro/padre/', views.registro_padre, name='registro_padre'),

    # alumno / padre de familia
    path('inicio/', views.dashboard_alumno, name='dashboard_alumno'),
    path('calificaciones/', views.calificaciones, name='calificaciones'),
    path('horario/', views.horario, name='horario'),
    path('notificaciones/', views.notificaciones, name='notificaciones'),
    path('calendario/', views.calendario, name='calendario'),
    path('justificante/', views.generar_justificante, name='generar_justificante'),
    path('tramites/', views.mis_tramites, name='mis_tramites'),
    path('tramites/<int:pk>/', views.tramite_detalle, name='tramite_detalle'),
    path('perfil/', views.perfil_alumno, name='perfil_alumno'),
    path('perfil/editar/', views.perfil_editar, name='perfil_editar'),

    # panel administrador / docente
    path('panel/', views.dashboard_admin, name='dashboard_admin'),
    path('panel/alumnos/', views.alumnos, name='alumnos'),
    path('panel/alumnos/<int:pk>/', views.alumno_detalle, name='alumno_detalle'),
    path('panel/alumnos/<int:pk>/calificar/', views.calificar_alumno, name='calificar_alumno'),
    path('panel/asistencia/', views.registrar_asistencia, name='asistencia'),
    path('panel/materias/', views.materias, name='materias'),
    path('panel/horarios/', views.horarios, name='horarios'),
    path('panel/profesores/', views.profesores, name='profesores'),
    path('panel/profesores/<int:pk>/autorizar/', views.profesor_autorizar, name='profesor_autorizar'),
    path('panel/reportes/', views.reportes, name='reportes'),
    path('panel/reportes/nuevo/', views.crear_reporte, name='crear_reporte'),
    path('panel/retardos/nuevo/', views.crear_retardo, name='crear_retardo'),
    path('panel/justificantes/', views.justificantes, name='justificantes'),
    path('panel/tramites/<int:pk>/resolver/', views.tramite_resolver, name='tramite_resolver'),
    path('panel/avisos/', views.avisos, name='avisos'),
    path('panel/configuracion/', views.panel_configuracion, name='panel_configuracion'),
]
