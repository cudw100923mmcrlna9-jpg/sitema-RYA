from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .models import (
    Asistencia, Calificacion, DocumentoTramite, Horario, Materia, Notificacion,
    PerfilDocente, PerfilEstudiante, PerfilPadre, Usuario,
)


@admin.register(Usuario)
class UsuarioAdmin(UserAdmin):
    fieldsets = UserAdmin.fieldsets + (('CECyTEM', {'fields': ('rol', 'nombre_completo')}),)
    add_fieldsets = UserAdmin.add_fieldsets + (('CECyTEM', {'fields': ('rol', 'nombre_completo')}),)
    list_display = ('username', 'nombre_completo', 'rol', 'is_active')
    list_filter = ('rol', 'is_active')


@admin.register(PerfilEstudiante)
class PerfilEstudianteAdmin(admin.ModelAdmin):
    list_display = ('numero_control', 'usuario', 'grupo', 'semestre', 'turno')
    list_filter = ('grupo', 'semestre', 'turno')
    search_fields = ('numero_control', 'curp', 'usuario__nombre_completo')


@admin.register(PerfilDocente)
class PerfilDocenteAdmin(admin.ModelAdmin):
    list_display = ('usuario', 'curp', 'autorizado')
    list_filter = ('autorizado',)


@admin.register(Asistencia)
class AsistenciaAdmin(admin.ModelAdmin):
    list_display = ('estudiante', 'materia', 'fecha', 'estado')
    list_filter = ('estado', 'fecha')


@admin.register(DocumentoTramite)
class DocumentoTramiteAdmin(admin.ModelAdmin):
    list_display = ('estudiante', 'tipo', 'fecha', 'estado')
    list_filter = ('tipo', 'estado')


admin.site.register(PerfilPadre)
admin.site.register(Materia)
admin.site.register(Horario)
admin.site.register(Calificacion)
admin.site.register(Notificacion)
