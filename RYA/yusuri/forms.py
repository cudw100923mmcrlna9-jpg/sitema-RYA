from django import forms
from django.contrib.auth.password_validation import validate_password

from .models import (
    Calificacion, DocumentoTramite, Horario, Materia,
    PerfilDocente, PerfilEstudiante, Usuario,
)

CARRERAS = [
    ('', 'carrera técnica'),
    ('Programación', 'Programación'),
    ('Contabilidad', 'Contabilidad'),
    ('Administración', 'Administración'),
    ('Enfermería general', 'Enfermería general'),
    ('Informática', 'Informática'),
]


class BootstrapMixin:
    """Agrega las clases de Bootstrap a todos los campos del formulario."""

    def _aplicar_bootstrap(self, pill=False):
        for campo in self.fields.values():
            w = campo.widget
            if isinstance(w, (forms.CheckboxInput, forms.RadioSelect)):
                continue
            base = 'form-select' if isinstance(w, forms.Select) else 'form-control'
            extra = ' input-pill' if pill else ''
            w.attrs['class'] = f"{w.attrs.get('class', '')} {base}{extra}".strip()
            if pill and not isinstance(w, forms.Select):
                w.attrs.setdefault('placeholder', campo.label or '')


class LoginForm(BootstrapMixin, forms.Form):
    correo = forms.EmailField(label='correo electrónico')
    password = forms.CharField(label='contraseña', widget=forms.PasswordInput)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._aplicar_bootstrap(pill=True)


class RegistroBaseForm(BootstrapMixin, forms.Form):
    """Datos de cuenta comunes a estudiante, docente y padre de familia."""
    nombre = forms.CharField(label='nombre completo', max_length=150)
    correo = forms.EmailField(label='correo electrónico')
    password = forms.CharField(label='contraseña', widget=forms.PasswordInput)
    curp = forms.CharField(label='curp', max_length=18, min_length=18,
                           help_text='La CURP tiene 18 caracteres.')

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._aplicar_bootstrap(pill=True)

    def clean_correo(self):
        correo = self.cleaned_data['correo'].lower()
        if Usuario.objects.filter(username__iexact=correo).exists():
            raise forms.ValidationError('Ya existe una cuenta con ese correo.')
        return correo

    def clean_curp(self):
        return self.cleaned_data['curp'].upper().strip()

    def clean_password(self):
        password = self.cleaned_data['password']
        validate_password(password)
        return password


class RegistroEstudianteForm(RegistroBaseForm):
    numero_control = forms.CharField(label='número de control', max_length=20)
    grupo = forms.CharField(label='grupo', max_length=10)
    semestre = forms.ChoiceField(label='semestre', choices=[(i, f'semestre {i}') for i in range(1, 7)])
    carrera_tecnica = forms.ChoiceField(label='carrera técnica', choices=CARRERAS)
    turno = forms.ChoiceField(label='turno', choices=[('', 'turno')] + list(PerfilEstudiante.TURNOS))

    def clean_curp(self):
        curp = super().clean_curp()
        if PerfilEstudiante.objects.filter(curp=curp).exists():
            raise forms.ValidationError('Esa CURP ya está registrada.')
        return curp

    def clean_numero_control(self):
        nc = self.cleaned_data['numero_control'].strip()
        if PerfilEstudiante.objects.filter(numero_control=nc).exists():
            raise forms.ValidationError('Ese número de control ya está registrado.')
        return nc


class RegistroDocenteForm(RegistroBaseForm):
    telefono = forms.CharField(label='teléfono', max_length=15, required=False)

    def clean_curp(self):
        curp = super().clean_curp()
        if PerfilDocente.objects.filter(curp=curp).exists():
            raise forms.ValidationError('Esa CURP ya está registrada.')
        return curp


class RegistroPadreForm(RegistroBaseForm):
    numero_control = forms.CharField(label='número de control del estudiante', max_length=20)

    def clean_numero_control(self):
        nc = self.cleaned_data['numero_control'].strip()
        if not PerfilEstudiante.objects.filter(numero_control=nc).exists():
            raise forms.ValidationError('No existe ningún estudiante registrado con ese número de control.')
        return nc


# ---------------------------------------------------------------- trámites

class TramiteBaseForm(BootstrapMixin, forms.ModelForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._aplicar_bootstrap()


class ReporteForm(TramiteBaseForm):
    class Meta:
        model = DocumentoTramite
        fields = ['materia', 'motivo']
        labels = {'materia': 'materia', 'motivo': 'motivo por el cual se genera el reporte'}
        widgets = {'motivo': forms.Textarea(attrs={'rows': 6})}


class RetardoForm(TramiteBaseForm):
    class Meta:
        model = DocumentoTramite
        fields = ['hora_sucedida', 'motivo']
        labels = {'hora_sucedida': 'hora de llegada', 'motivo': 'motivo por el cual se llegó tarde'}
        widgets = {
            'hora_sucedida': forms.TimeInput(attrs={'type': 'time'}),
            'motivo': forms.Textarea(attrs={'rows': 6}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['hora_sucedida'].required = True


def _etiqueta_alumno(e):
    return f"{e.usuario.nombre} — {e.numero_control} (grupo {e.grupo})"


class ReporteDocenteForm(ReporteForm):
    class Meta(ReporteForm.Meta):
        fields = ['estudiante', 'materia', 'motivo']
        labels = {'estudiante': 'nombre del estudiante', 'materia': 'materia',
                  'motivo': 'motivo por el cual se genera el reporte'}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['estudiante'].queryset = PerfilEstudiante.objects.select_related('usuario').order_by('grupo', 'usuario__nombre_completo')
        self.fields['estudiante'].label_from_instance = _etiqueta_alumno


class RetardoDocenteForm(RetardoForm):
    class Meta(RetardoForm.Meta):
        fields = ['estudiante', 'hora_sucedida', 'motivo']
        labels = {'estudiante': 'nombre del estudiante', 'hora_sucedida': 'hora de llegada',
                  'motivo': 'motivo por el cual se llegó tarde'}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['estudiante'].queryset = PerfilEstudiante.objects.select_related('usuario').order_by('grupo', 'usuario__nombre_completo')
        self.fields['estudiante'].label_from_instance = _etiqueta_alumno


class JustificanteForm(TramiteBaseForm):
    class Meta:
        model = DocumentoTramite
        fields = ['fecha_inicio', 'fecha_fin', 'motivo']
        labels = {
            'fecha_inicio': 'primer día de falta',
            'fecha_fin': 'último día de falta',
            'motivo': 'motivo de la(s) falta(s)',
        }
        widgets = {
            'fecha_inicio': forms.DateInput(attrs={'type': 'date'}, format='%Y-%m-%d'),
            'fecha_fin': forms.DateInput(attrs={'type': 'date'}, format='%Y-%m-%d'),
            'motivo': forms.Textarea(attrs={'rows': 5}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['fecha_inicio'].required = True
        self.fields['fecha_fin'].required = True

    def clean(self):
        datos = super().clean()
        ini, fin = datos.get('fecha_inicio'), datos.get('fecha_fin')
        if ini and fin and fin < ini:
            self.add_error('fecha_fin', 'La fecha final no puede ser anterior a la inicial.')
        return datos


# ------------------------------------------------------------------ panel

class MateriaForm(BootstrapMixin, forms.ModelForm):
    class Meta:
        model = Materia
        fields = ['nombre', 'semestre']

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._aplicar_bootstrap()


class HorarioForm(BootstrapMixin, forms.ModelForm):
    class Meta:
        model = Horario
        fields = ['grupo', 'materia', 'docente', 'dia', 'hora_inicio', 'hora_fin']
        widgets = {
            'hora_inicio': forms.TimeInput(attrs={'type': 'time'}),
            'hora_fin': forms.TimeInput(attrs={'type': 'time'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['docente'].queryset = PerfilDocente.objects.filter(autorizado=True)
        self._aplicar_bootstrap()


class SeleccionAsistenciaForm(BootstrapMixin, forms.Form):
    grupo = forms.CharField(max_length=10)
    materia = forms.ModelChoiceField(queryset=Materia.objects.all(), required=False,
                                     empty_label='(sin materia)')
    fecha = forms.DateField(widget=forms.DateInput(attrs={'type': 'date'}, format='%Y-%m-%d'))

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._aplicar_bootstrap()


class CalificacionForm(BootstrapMixin, forms.ModelForm):
    class Meta:
        model = Calificacion
        fields = ['materia', 'parcial1', 'parcial2', 'parcial3']
        widgets = {
            name: forms.NumberInput(attrs={'min': 0, 'max': 10, 'step': '0.1'})
            for name in ('parcial1', 'parcial2', 'parcial3')
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._aplicar_bootstrap()

    def clean(self):
        datos = super().clean()
        for campo in ('parcial1', 'parcial2', 'parcial3'):
            v = datos.get(campo)
            if v is not None and not (0 <= v <= 10):
                self.add_error(campo, 'La calificación debe estar entre 0 y 10.')
        return datos


class AvisoForm(BootstrapMixin, forms.Form):
    DESTINOS = (
        ('todos', 'Todos (alumnos y padres de familia)'),
        ('grupo', 'Un grupo en específico'),
    )
    destino = forms.ChoiceField(choices=DESTINOS)
    grupo = forms.CharField(max_length=10, required=False, help_text='Solo si el destino es un grupo.')
    mensaje = forms.CharField(max_length=255, widget=forms.Textarea(attrs={'rows': 3}))

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._aplicar_bootstrap()

    def clean(self):
        datos = super().clean()
        if datos.get('destino') == 'grupo' and not datos.get('grupo'):
            self.add_error('grupo', 'Indica el grupo.')
        return datos


class PerfilEstudianteForm(BootstrapMixin, forms.ModelForm):
    class Meta:
        model = PerfilEstudiante
        fields = ['localidad', 'fecha_nacimiento', 'estado_nacimiento', 'sexo', 'enfermedades', 'telefono']
        widgets = {
            'fecha_nacimiento': forms.DateInput(attrs={'type': 'date'}, format='%Y-%m-%d'),
            'enfermedades': forms.Textarea(attrs={'rows': 2}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._aplicar_bootstrap()
