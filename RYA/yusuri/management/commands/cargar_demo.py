"""Carga datos de ejemplo para probar el sistema: python manage.py cargar_demo"""
from datetime import time, timedelta
from decimal import Decimal

from django.core.management.base import BaseCommand
from django.utils import timezone

from yusuri.models import (
    Asistencia, Calificacion, Horario, Materia, Notificacion,
    PerfilDocente, PerfilEstudiante, PerfilPadre, Usuario,
)

PASSWORD = 'cecytem2026'
MATERIAS = ['Lengua y comunicación', 'Pensamiento matemático', 'Inglés',
            'Pensamiento filosófico', 'Ciencias naturales y experimentales', 'Submódulo 1', 'Submódulo 2']
HORAS = [(8, 9), (9, 10), (10, 11), (11, 12), (12, 13), (13, 14), (14, 15)]


class Command(BaseCommand):
    help = 'Crea un administrador, un docente, un alumno con su padre y datos de ejemplo.'

    def handle(self, *args, **opts):
        admin, nuevo = Usuario.objects.get_or_create(
            username='admin@cecytem.mx',
            defaults={'email': 'admin@cecytem.mx', 'nombre_completo': 'Lic. Wendy',
                      'rol': 'admin', 'is_staff': True, 'is_superuser': True})
        if nuevo:
            admin.set_password(PASSWORD)
            admin.save()

        mats = [Materia.objects.get_or_create(nombre=n, semestre=3)[0] for n in MATERIAS]

        du, nuevo = Usuario.objects.get_or_create(
            username='docente@cecytem.mx',
            defaults={'email': 'docente@cecytem.mx', 'nombre_completo': 'Profra. Laura Gómez', 'rol': 'docente'})
        if nuevo:
            du.set_password(PASSWORD)
            du.save()
        docente, _ = PerfilDocente.objects.get_or_create(
            usuario=du, defaults={'curp': 'GOLA800101MMCMPR01', 'autorizado': True})

        au, nuevo = Usuario.objects.get_or_create(
            username='ana@cecytem.mx',
            defaults={'email': 'ana@cecytem.mx', 'nombre_completo': 'Ana Martínez López', 'rol': 'estudiante'})
        if nuevo:
            au.set_password(PASSWORD)
            au.save()
        ana, _ = PerfilEstudiante.objects.get_or_create(
            usuario=au, defaults={'curp': 'MALA100101MMCRPN01', 'numero_control': '1234567890', 'grupo': '310',
                                  'semestre': 3, 'carrera_tecnica': 'Programación', 'turno': 'Matutino',
                                  'localidad': 'Toluca'})

        pu, nuevo = Usuario.objects.get_or_create(
            username='padre@cecytem.mx',
            defaults={'email': 'padre@cecytem.mx', 'nombre_completo': 'Luis Martínez', 'rol': 'padre'})
        if nuevo:
            pu.set_password(PASSWORD)
            pu.save()
        PerfilPadre.objects.get_or_create(usuario=pu, defaults={'curp': 'MALL700101HMCRPS01', 'estudiante': ana})

        if not Horario.objects.exists():
            for dia in range(5):
                for (ini, fin), m in zip(HORAS, mats):
                    Horario.objects.create(grupo='310', materia=m, docente=docente, dia=dia,
                                           hora_inicio=time(ini), hora_fin=time(fin))

        for i, m in enumerate(mats):
            Calificacion.objects.get_or_create(
                estudiante=ana, materia=m,
                defaults={'parcial1': Decimal(8 + i % 3), 'parcial2': Decimal(9), 'parcial3': Decimal(8 + (i + 1) % 3)})

        if not Asistencia.objects.exists():
            hoy = timezone.localdate()
            for d in range(22):
                estado = 'falta' if d in (3, 9, 15) else ('retardo' if d == 6 else 'asistencia')
                Asistencia.objects.create(estudiante=ana, materia=mats[d % len(mats)],
                                          fecha=hoy - timedelta(days=d), estado=estado)

        if not Notificacion.objects.filter(usuario=au).exists():
            Notificacion.objects.create(usuario=au, mensaje='Suspensión de clases el próximo viernes.')
            Notificacion.objects.create(usuario=au, mensaje='La alumna ha asistido a todas sus clases.')

        self.stdout.write(self.style.SUCCESS(
            f'Listo. Contraseña de todas las cuentas: {PASSWORD}\n'
            '  admin@cecytem.mx   (administrador)\n  docente@cecytem.mx (docente)\n'
            '  ana@cecytem.mx     (estudiante)\n  padre@cecytem.mx   (padre de familia)'))
