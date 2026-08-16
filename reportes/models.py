from django.db import models
from django.contrib.auth.models import User
from django.utils import timezone

class MovimientoCaja(models.Model):
    TIPO_CHOICES = [
        ('ingreso', 'Ingreso (+)'),
        ('egreso', 'Egreso (-)'),
    ]

    METODO_PAGO_CHOICES = [
        ('efectivo', 'Efectivo'),
        ('transferencia', 'Transferencia'),
    ]

    CATEGORIA_CHOICES = [
        ('apertura', 'Apertura / Cambio de Caja'),
        ('gastos', 'Gastos Varios / Operativos'),
        ('retiro', 'Retiro / Retención de Ganancias'),
        ('flete', 'Flete / Envío / Logística'),
        ('proveedor', 'Pago Insumos / Proveedores'),
        ('ajuste', 'Ajuste de Diferencia de Caja'),
        ('otro', 'Otro Movimiento'),
    ]

    tipo = models.CharField(max_length=10, choices=TIPO_CHOICES)
    monto = models.DecimalField(max_digits=10, decimal_places=2)
    metodo_pago = models.CharField(max_length=20, choices=METODO_PAGO_CHOICES, default='efectivo')
    categoria = models.CharField(max_length=50, choices=CATEGORIA_CHOICES, default='otro')
    descripcion = models.CharField(max_length=255, blank=True, null=True)
    usuario = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True)
    fecha = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ['-fecha']
        verbose_name = 'Movimiento de Caja'
        verbose_name_plural = 'Movimientos de Caja'

    def __str__(self):
        signo = '+' if self.tipo == 'ingreso' else '-'
        return f"{signo}${self.monto} ({self.get_metodo_pago_display()}) - {self.get_categoria_display()}"

