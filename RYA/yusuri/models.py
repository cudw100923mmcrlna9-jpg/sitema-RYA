from decimal import Decimal

from django.contrib.auth.models import AbstractUser
from django.db import models


class Usuario(AbstractUser):
    ROLES = (
        ('estudiante', 'Estudiante'),
        ('docente', 'Docente'),
        ('padre', 'Padre de Familia'),
        ('admin', 'Administrador'),
    )
    rol = models.CharField(max_length=20, choices=ROLES, default='estudiante')
    nombre_completo = models.CharField(max_length=150, blank=True)

    def save(self, *args, **kwargs):
        # Los superusuarios creados con createsuperuser siempre son administradores.
        if self.is_superuser:
            self.rol = 'admin'
        super().save(*args, **kwargs)

    @property
    def nombre(self):
        return self.nombre_completo or self.username

    @property
    def es_personal(self):
        """Administrador o docente autorizado (acceso al panel)."""
        if self.rol == 'admin':
            return True
        if self.rol == 'docente':
            perfil = getattr(self, 'perfil_docente', None)
            return bool(perfil and perfil.autorizado)
        return False

    def __str__(self):
        return f"{self.nombre} ({self.get_rol_display()})"


class PerfilEstudiante(models.Model):
    TURNOS = (('Matutino', 'Matutino'), ('Vespertino', 'Vespertino'))
    SEXOS = (('Femenino', 'Femenino'), ('Masculino', 'Masculino'))

    usuario = models.OneToOneField(Usuario, on_delete=models.CASCADE, related_name='perfil_estudiante')
    curp = models.CharField(max_length=18, unique=True)
    numero_control = models.CharField(max_length=20, unique=True)
    grupo = models.CharField(max_length=10)
    semestre = models.PositiveSmallIntegerField(default=1)
    carrera_tecnica = models.CharField(max_length=100)
    turno = models.CharField(max_length=20, choices=TURNOS)
    plantel = models.CharField(max_length=100, default='CECyTEM')
    localidad = models.CharField(max_length=100, blank=True)
    fecha_nacimiento = models.DateField(null=True, blank=True)
    estado_nacimiento = models.CharField(max_length=50, blank=True)
    sexo = models.CharField(max_length=15, choices=SEXOS, blank=True)
    enfermedades = models.TextField(blank=True, default='Ninguna')
    telefono = models.CharField(max_length=15, blank=True)

    class Meta:
        ordering = ['grupo', 'usuario__nombre_completo']

    @property
    def promedio_general(self):
        """Promedio de los totales de todas las materias calificadas."""
        totales = [c.total for c in self.calificaciones.all() if c.total is not None]
        if not totales:
            return None
        return (sum(totales) / len(totales)).quantize(Decimal('0.01'))

    def __str__(self):
        return f"{self.usuario.nombre} - {self.numero_control}"


class PerfilDocente(models.Model):
    usuario = models.OneToOneField(Usuario, on_delete=models.CASCADE, related_name='perfil_docente')
    curp = models.CharField(max_length=18, unique=True)
    telefono = models.CharField(max_length=15, blank=True)
    # Un docente nuevo no ve datos de alumnos hasta que el administrador lo autorice.
    autorizado = models.BooleanField(default=False)

    def __str__(self):
        return f"Docente: {self.usuario.nombre}"


class PerfilPadre(models.Model):
    usuario = models.OneToOneField(Usuario, on_delete=models.CASCADE, related_name='perfil_padre')
    curp = models.CharField(max_length=18)
    estudiante = models.ForeignKey(PerfilEstudiante, on_delete=models.CASCADE, related_name='padres')

    def __str__(self):
        return f"Padre: {self.usuario.nombre} -> Alumno: {self.estudiante.numero_control}"


class Materia(models.Model):
    nombre = models.CharField(max_length=100)
    semestre = models.PositiveSmallIntegerField()

    class Meta:
        ordering = ['semestre', 'nombre']
        unique_together = ('nombre', 'semestre')

    def __str__(self):
        return f"{self.nombre} (sem. {self.semestre})"


class Horario(models.Model):
    DIAS = (
        (0, 'Lunes'), (1, 'Martes'), (2, 'Miércoles'),
        (3, 'Jueves'), (4, 'Viernes'),
    )
    grupo = models.CharField(max_length=10)
    materia = models.ForeignKey(Materia, on_delete=models.CASCADE, related_name='horarios')
    docente = models.ForeignKey(PerfilDocente, on_delete=models.SET_NULL, null=True, blank=True,
                                related_name='horarios')
    dia = models.PositiveSmallIntegerField(choices=DIAS)
    hora_inicio = models.TimeField()
    hora_fin = models.TimeField()

    class Meta:
        ordering = ['dia', 'hora_inicio']

    def __str__(self):
        return f"{self.grupo} {self.get_dia_display()} {self.hora_inicio:%H:%M} {self.materia.nombre}"


class Asistencia(models.Model):
    ESTADOS = (
        ('asistencia', 'Asistencia'),
        ('falta', 'Falta'),
        ('retardo', 'Retardo'),
    )
    estudiante = models.ForeignKey(PerfilEstudiante, on_delete=models.CASCADE, related_name='asistencias')
    materia = models.ForeignKey(Materia, on_delete=models.SET_NULL, null=True, blank=True)
    fecha = models.DateField()
    estado = models.CharField(max_length=20, choices=ESTADOS, default='asistencia')
    registrado = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-fecha', '-registrado']
        unique_together = ('estudiante', 'materia', 'fecha')

    def __str__(self):
        return f"{self.estudiante.numero_control} {self.fecha} {self.estado}"


class Calificacion(models.Model):
    estudiante = models.ForeignKey(PerfilEstudiante, on_delete=models.CASCADE, related_name='calificaciones')
    materia = models.ForeignKey(Materia, on_delete=models.CASCADE, related_name='calificaciones')
    parcial1 = models.DecimalField(max_digits=4, decimal_places=1, null=True, blank=True)
    parcial2 = models.DecimalField(max_digits=4, decimal_places=1, null=True, blank=True)
    parcial3 = models.DecimalField(max_digits=4, decimal_places=1, null=True, blank=True)

    class Meta:
        unique_together = ('estudiante', 'materia')
        ordering = ['materia__semestre', 'materia__nombre']

    @property
    def total(self):
        """Promedio de los parciales capturados (None si no hay ninguno)."""
        valores = [v for v in (self.parcial1, self.parcial2, self.parcial3) if v is not None]
        if not valores:
            return None
        return (sum(valores) / len(valores)).quantize(Decimal('0.1'))

    def __str__(self):
        return f"{self.estudiante.numero_control} - {self.materia.nombre}"


class DocumentoTramite(models.Model):
    TIPOS = (
        ('reporte', 'Reporte'),
        ('retardo', 'Retardo'),
        ('justificante', 'Justificante'),
    )
    ESTADOS = (
        ('pendiente', 'Pendiente'),
        ('aprobado', 'Aprobado'),
        ('rechazado', 'Rechazado'),
    )
    estudiante = models.ForeignKey(PerfilEstudiante, on_delete=models.CASCADE, related_name='tramites')
    creado_por = models.ForeignKey(Usuario, on_delete=models.SET_NULL, null=True, blank=True,
                                   related_name='tramites_creados')
    tipo = models.CharField(max_length=20, choices=TIPOS)
    materia = models.CharField(max_length=100, blank=True)
    fecha = models.DateField(auto_now_add=True)
    hora_sucedida = models.TimeField(null=True, blank=True)       # hora de llegada (retardo)
    fecha_inicio = models.DateField(null=True, blank=True)        # justificante: primer día de falta
    fecha_fin = models.DateField(null=True, blank=True)           # justificante: último día de falta
    motivo = models.TextField()
    estado = models.CharField(max_length=20, choices=ESTADOS, default='pendiente')

    class Meta:
        ordering = ['-fecha', '-id']

    @property
    def aprobado(self):
        return self.estado == 'aprobado'

    def __str__(self):
        return f"{self.get_tipo_display()} - {self.estudiante.usuario.nombre}"


class Notificacion(models.Model):
    usuario = models.ForeignKey(Usuario, on_delete=models.CASCADE, related_name='notificaciones')
    mensaje = models.CharField(max_length=255)
    fecha = models.DateTimeField(auto_now_add=True)
    leida = models.BooleanField(default=False)

    class Meta:
        ordering = ['-fecha']

    def __str__(self):
        return f"{self.usuario.nombre}: {self.mensaje[:40]}"
