from django.urls import path
from . import views

urlpatterns = [
    path('', views.reportes, name='reportes'),
    path('pdf/', views.generar_pdf_reporte, name='generar_pdf_reporte'),
    path('caja/', views.movimientos_caja, name='movimientos_caja'),
    path('caja/nuevo/', views.registrar_movimiento_caja, name='registrar_movimiento_caja'),
    path('caja/eliminar/<int:movimiento_id>/', views.eliminar_movimiento_caja, name='eliminar_movimiento_caja'),
]