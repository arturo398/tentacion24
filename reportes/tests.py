from django.test import TestCase, Client
from django.contrib.auth.models import User
from django.urls import reverse

class ReportesViewsTest(TestCase):
    def setUp(self):
        self.client = Client()
        self.admin_user = User.objects.create_superuser(
            username='admin_reportes',
            email='admin@test.com',
            password='password123'
        )

    def test_reportes_view_accessible_by_admin(self):
        self.client.login(username='admin_reportes', password='password123')
        response = self.client.get(reverse('reportes'))
        self.assertEqual(response.status_code, 200)
        self.assertIn('facturacion_semana', response.context)
        self.assertIn('ganancia_semana', response.context)
        self.assertIn('cantidad_ventas_semana', response.context)

    def test_generar_pdf_reporte_semanal_returns_pdf(self):
        self.client.login(username='admin_reportes', password='password123')
        response = self.client.get(reverse('generar_pdf_reporte') + '?tipo=semanal')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response['Content-Type'], 'application/pdf')
        self.assertTrue('reporte_semanal_tentacion24_' in response['Content-Disposition'])

    def test_generar_pdf_reporte_mensual_returns_pdf(self):
        self.client.login(username='admin_reportes', password='password123')
        response = self.client.get(reverse('generar_pdf_reporte') + '?tipo=mensual')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response['Content-Type'], 'application/pdf')
        self.assertTrue('reporte_mensual_tentacion24_' in response['Content-Disposition'])

    def test_movimientos_caja_view_access_and_totals(self):
        from reportes.models import MovimientoCaja
        from decimal import Decimal
        self.client.login(username='admin_reportes', password='password123')

        # Registrar movimiento manual de ingreso
        MovimientoCaja.objects.create(
            tipo='ingreso',
            monto=Decimal('5000.00'),
            metodo_pago='efectivo',
            categoria='apertura',
            descripcion='Apertura inicial',
            usuario=self.admin_user
        )

        response = self.client.get(reverse('movimientos_caja'))
        self.assertEqual(response.status_code, 200)
        self.assertIn('saldo_esperado_efectivo', response.context)
        self.assertEqual(response.context['saldo_esperado_efectivo'], Decimal('5000.00'))

    def test_registrar_movimiento_caja_manual(self):
        from reportes.models import MovimientoCaja
        self.client.login(username='admin_reportes', password='password123')

        response = self.client.post(reverse('registrar_movimiento_caja'), {
            'tipo': 'egreso',
            'monto': '1500.50',
            'metodo_pago': 'efectivo',
            'categoria': 'gastos',
            'descripcion': 'Pago de insumos varios'
        })
        self.assertRedirects(response, reverse('movimientos_caja'))

        mov = MovimientoCaja.objects.get(descripcion='Pago de insumos varios')
        self.assertEqual(mov.tipo, 'egreso')
        self.assertEqual(float(mov.monto), 1500.50)
        self.assertEqual(mov.usuario, self.admin_user)


