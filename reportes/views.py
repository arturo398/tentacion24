import io
from datetime import timedelta, datetime
from decimal import Decimal
from django.contrib.auth.models import User
from django.contrib.auth.decorators import login_required
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from ventas.models import Venta, DetalleVenta
from compras.models import Compra
from inventario.models import ConfiguracionCaja
from .models import MovimientoCaja
from django.utils import timezone
from django.db.models import Sum
from django.http import HttpResponse

from reportlab.lib.pagesizes import letter
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle


MESES_NOMBRES = {
    1: 'Enero', 2: 'Febrero', 3: 'Marzo', 4: 'Abril',
    5: 'Mayo', 6: 'Junio', 7: 'Julio', 8: 'Agosto',
    9: 'Septiembre', 10: 'Octubre', 11: 'Noviembre', 12: 'Diciembre'
}


@login_required
def reportes(request):
    # Verificar que sea Superusuario o Auditor
    user_groups = set(request.user.groups.values_list('name', flat=True))
    es_admin = request.user.is_superuser
    es_auditor = 'Auditor' in user_groups or 'Supervisor' in user_groups or 'Reportes' in user_groups

    if not (es_admin or es_auditor):
        messages.error(request, "No tienes permiso para acceder al módulo de Reportes.")
        return redirect('pos')

    hoy = timezone.localdate()
    ahora = timezone.localtime()

    # Capturar mes y año seleccionados (GET)
    try:
        mes_sel = int(request.GET.get('mes', ahora.month))
    except (ValueError, TypeError):
        mes_sel = ahora.month

    try:
        anio_sel = int(request.GET.get('anio', ahora.year))
    except (ValueError, TypeError):
        anio_sel = ahora.year

    if mes_sel not in MESES_NOMBRES:
        mes_sel = ahora.month

    # Cálculo de Semana de Lunes a Lunes (Lunes 00:00:00 a Próximo Lunes 00:00:00)
    lunes_actual = hoy - timedelta(days=hoy.weekday())
    domingo_actual = lunes_actual + timedelta(days=6)
    proximo_lunes = lunes_actual + timedelta(days=7)

    # Métricas Hoy
    ventas_hoy = Venta.objects.filter(fecha__date=hoy).prefetch_related('detalles__producto')
    facturacion_hoy = sum((venta.total() for venta in ventas_hoy), Decimal('0.00'))
    ganancia_hoy = sum((venta.ganancia() for venta in ventas_hoy), Decimal('0.00'))
    cantidad_ventas_hoy = ventas_hoy.count()

    # Métricas Semanal (Lunes a Lunes)
    ventas_semana = Venta.objects.filter(fecha__date__gte=lunes_actual, fecha__date__lt=proximo_lunes).prefetch_related('detalles__producto')
    facturacion_semana = sum((venta.total() for venta in ventas_semana), Decimal('0.00'))
    ganancia_semana = sum((venta.ganancia() for venta in ventas_semana), Decimal('0.00'))
    cantidad_ventas_semana = ventas_semana.count()

    # Métricas Mes Seleccionado
    ventas_mes = Venta.objects.filter(
        fecha__year=anio_sel,
        fecha__month=mes_sel
    ).prefetch_related('detalles__producto')
    facturacion_mes = sum((venta.total() for venta in ventas_mes), Decimal('0.00'))
    ganancia_mes = sum((venta.ganancia() for venta in ventas_mes), Decimal('0.00'))
    cantidad_ventas_mes = ventas_mes.count()

    nombre_mes_sel = MESES_NOMBRES.get(mes_sel, '')

    top_productos = (
        DetalleVenta.objects
        .values('producto__nombre')
        .annotate(total_vendido=Sum('cantidad'))
        .order_by('-total_vendido')[:10]
    )

    comisiones = []
    todas_ventas = Venta.objects.prefetch_related('detalles__producto')
    for usuario in User.objects.all():
        ventas_usuario = [v for v in todas_ventas if v.vendedor_id == usuario.id]
        ganancia_total = sum((venta.ganancia() for venta in ventas_usuario), Decimal('0.00'))
        comision = ganancia_total * Decimal('0.20')

        comisiones.append({
            'usuario': usuario.username,
            'ganancia': ganancia_total,
            'comision': comision
        })

    rango_semana = f"Lunes {lunes_actual.strftime('%d/%m')} al Domingo {domingo_actual.strftime('%d/%m')}"

    caja_config = ConfiguracionCaja.obtener_configuracion()
    caja_inicial = caja_config.monto_inicial
    fecha_inicio_caja = caja_config.fecha_inicio_caja

    ventas_caja = Venta.objects.filter(fecha__date__gte=fecha_inicio_caja, finalizada=True).prefetch_related('detalles__producto')
    compras_caja = Compra.objects.filter(fecha__date__gte=fecha_inicio_caja).prefetch_related('detalles__producto')
    compras_inversion = Compra.objects.filter(fecha__date__lt=fecha_inicio_caja).prefetch_related('detalles__producto')
    movs_caja = MovimientoCaja.objects.filter(fecha__date__gte=fecha_inicio_caja)

    facturacion_caja = sum((v.total() for v in ventas_caja), Decimal('0.00'))
    compras_caja_monetario = sum((c.total() for c in compras_caja), Decimal('0.00'))
    inversion_inicial = sum((c.total() for c in compras_inversion), Decimal('0.00'))
    mov_ingresos_caja = sum((m.monto for m in movs_caja if m.tipo == 'ingreso'), Decimal('0.00'))
    mov_egresos_caja = sum((m.monto for m in movs_caja if m.tipo == 'egreso'), Decimal('0.00'))

    saldo_caja = Decimal(str(caja_inicial)) + facturacion_caja + mov_ingresos_caja - compras_caja_monetario - mov_egresos_caja

    meses_opciones = [{'numero': k, 'nombre': v} for k, v in MESES_NOMBRES.items()]
    anios_opciones = list(range(2025, ahora.year + 2))

    contexto = {
        'facturacion_hoy': facturacion_hoy,
        'ganancia_hoy': ganancia_hoy,
        'cantidad_ventas_hoy': cantidad_ventas_hoy,
        'facturacion_semana': facturacion_semana,
        'ganancia_semana': ganancia_semana,
        'cantidad_ventas_semana': cantidad_ventas_semana,
        'rango_semana': rango_semana,
        'facturacion_mes': facturacion_mes,
        'ganancia_mes': ganancia_mes,
        'cantidad_ventas_mes': cantidad_ventas_mes,
        'top_productos': top_productos,
        'comisiones': comisiones,
        'caja_inicial': caja_inicial,
        'fecha_inicio_caja': fecha_inicio_caja,
        'facturacion_caja': facturacion_caja,
        'compras_caja_monetario': compras_caja_monetario,
        'inversion_inicial': inversion_inicial,
        'saldo_caja': saldo_caja,
        'mes_sel': mes_sel,
        'anio_sel': anio_sel,
        'nombre_mes_sel': nombre_mes_sel,
        'meses_opciones': meses_opciones,
        'anios_opciones': anios_opciones,
    }

    return render(request, 'reportes/reportes.html', contexto)


@login_required
def generar_pdf_reporte(request):
    user_groups = set(request.user.groups.values_list('name', flat=True))
    es_admin = request.user.is_superuser
    es_auditor = 'Auditor' in user_groups or 'Supervisor' in user_groups or 'Reportes' in user_groups

    if not (es_admin or es_auditor):
        messages.error(request, "No tienes permiso para descargar reportes.")
        return redirect('pos')

    tipo = request.GET.get('tipo', 'semanal').lower()
    ahora = timezone.localtime()
    hoy = timezone.localdate()

    lunes_actual = hoy - timedelta(days=hoy.weekday())
    domingo_actual = lunes_actual + timedelta(days=6)
    proximo_lunes = lunes_actual + timedelta(days=7)

    if tipo == 'semanal':
        ventas_periodo = Venta.objects.filter(fecha__date__gte=lunes_actual, fecha__date__lt=proximo_lunes)
        detalles_periodo = DetalleVenta.objects.filter(venta__in=ventas_periodo)
        titulo_pdf = f"TENTACIÓN 24 - Reporte Semanal (Lunes {lunes_actual.strftime('%d/%m')} a Domingo {domingo_actual.strftime('%d/%m')})"
        nombre_archivo = f"reporte_semanal_tentacion24_{lunes_actual.strftime('%Y%m%d')}.pdf"
        subtitulo_periodo = f"Período Semanal: Lunes {lunes_actual.strftime('%d/%m/%Y')} al Domingo {domingo_actual.strftime('%d/%m/%Y')}"
    else: # mensual
        try:
            mes_sel = int(request.GET.get('mes', ahora.month))
        except (ValueError, TypeError):
            mes_sel = ahora.month

        try:
            anio_sel = int(request.GET.get('anio', ahora.year))
        except (ValueError, TypeError):
            anio_sel = ahora.year

        nombre_mes = MESES_NOMBRES.get(mes_sel, str(mes_sel))
        ventas_periodo = Venta.objects.filter(fecha__year=anio_sel, fecha__month=mes_sel)
        detalles_periodo = DetalleVenta.objects.filter(venta__in=ventas_periodo)
        titulo_pdf = f"TENTACIÓN 24 - Reporte Mensual ({nombre_mes} {anio_sel})"
        nombre_archivo = f"reporte_mensual_{nombre_mes.lower()}_{anio_sel}.pdf"
        subtitulo_periodo = f"Período Mensual: {nombre_mes} {anio_sel}"

    buffer = io.BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=letter, rightMargin=36, leftMargin=36, topMargin=36, bottomMargin=36)
    elements = []
    styles = getSampleStyleSheet()

    title_style = ParagraphStyle(
        'ReportTitle',
        parent=styles['Heading1'],
        fontSize=18,
        leading=22,
        textColor=colors.HexColor('#0F172A'),
        spaceAfter=4
    )
    subtitle_style = ParagraphStyle(
        'ReportSubTitle',
        parent=styles['Normal'],
        fontSize=10,
        textColor=colors.HexColor('#64748B'),
        spaceAfter=15
    )

    elements.append(Paragraph(titulo_pdf, title_style))
    elements.append(Paragraph(f"{subtitulo_periodo} | Emisión: {ahora.strftime('%d/%m/%Y %H:%M')} | Por: {request.user.username}", subtitle_style))
    elements.append(Spacer(1, 10))

    # Métricas del Período Seleccionado
    facturacion_periodo = sum((v.total() for v in ventas_periodo), Decimal('0.00'))
    ganancia_periodo = sum((v.ganancia() for v in ventas_periodo), Decimal('0.00'))
    cantidad_ventas = ventas_periodo.count()

    summary_data = [
        ['Métrica', 'Valor'],
        ['Cantidad de Ventas', str(cantidad_ventas)],
        ['Facturación Total (Ventas + Envío Moto)', f"${facturacion_periodo:.2f}"],
        ['Ganancia Neta (Ventas Productos - Costos)', f"${ganancia_periodo:.2f}"]
    ]

    table_summary = Table(summary_data, colWidths=[270, 270])
    table_summary.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,0), colors.HexColor('#1E293B')),
        ('TEXTCOLOR', (0,0), (-1,0), colors.white),
        ('FONTNAME', (0,0), (-1,0), 'Helvetica-Bold'),
        ('FONTSIZE', (0,0), (-1,0), 10),
        ('BOTTOMPADDING', (0,0), (-1,0), 8),
        ('TOPPADDING', (0,0), (-1,0), 8),
        ('ALIGN', (1,0), (-1,-1), 'RIGHT'),
        ('GRID', (0,0), (-1,-1), 0.5, colors.HexColor('#CBD5E1')),
        ('ROWBACKGROUNDS', (0,1), (-1,-1), [colors.white, colors.HexColor('#F8FAFC')])
    ]))

    elements.append(Paragraph("<b>Resumen Financiero del Período</b>", styles['Heading2']))
    elements.append(Spacer(1, 5))
    elements.append(table_summary)
    elements.append(Spacer(1, 20))

    # Top productos del período
    top_productos_periodo = (
        detalles_periodo
        .values('producto__nombre')
        .annotate(total_vendido=Sum('cantidad'))
        .order_by('-total_vendido')[:10]
    )

    prod_data = [['#', 'Producto', 'Unidades Vendidas']]
    for idx, p in enumerate(top_productos_periodo, start=1):
        prod_data.append([str(idx), p['producto__nombre'], str(p['total_vendido'])])

    if len(prod_data) == 1:
        prod_data.append(['-', 'No hay ventas registradas en el período', '0'])

    table_prod = Table(prod_data, colWidths=[40, 340, 160])
    table_prod.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,0), colors.HexColor('#0284C7')),
        ('TEXTCOLOR', (0,0), (-1,0), colors.white),
        ('FONTNAME', (0,0), (-1,0), 'Helvetica-Bold'),
        ('FONTSIZE', (0,0), (-1,0), 10),
        ('BOTTOMPADDING', (0,0), (-1,0), 6),
        ('TOPPADDING', (0,0), (-1,0), 6),
        ('ALIGN', (0,0), (0,-1), 'CENTER'),
        ('ALIGN', (2,0), (2,-1), 'RIGHT'),
        ('GRID', (0,0), (-1,-1), 0.5, colors.HexColor('#E2E8F0')),
        ('ROWBACKGROUNDS', (0,1), (-1,-1), [colors.white, colors.HexColor('#F8FAFC')])
    ]))

    elements.append(Paragraph("<b>Productos Más Vendidos en el Período</b>", styles['Heading2']))
    elements.append(Spacer(1, 5))
    elements.append(table_prod)
    elements.append(Spacer(1, 20))

    # Comisiones del período
    com_data = [['Vendedor', 'Ganancia Generada en Período', 'Comisión (20%)']]
    for usuario in User.objects.all():
        ventas_u = ventas_periodo.filter(vendedor=usuario)
        ganancia_u = sum((v.ganancia() for v in ventas_u), Decimal('0.00'))
        if ganancia_u > 0 or usuario.is_superuser:
            comision = ganancia_u * Decimal('0.20')
            com_data.append([usuario.username, f"${ganancia_u:.2f}", f"${comision:.2f}"])

    if len(com_data) == 1:
        com_data.append(['Sin comisiones en el período', '$0.00', '$0.00'])

    table_com = Table(com_data, colWidths=[200, 170, 170])
    table_com.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,0), colors.HexColor('#16A34A')),
        ('TEXTCOLOR', (0,0), (-1,0), colors.white),
        ('FONTNAME', (0,0), (-1,0), 'Helvetica-Bold'),
        ('FONTSIZE', (0,0), (-1,0), 10),
        ('BOTTOMPADDING', (0,0), (-1,0), 6),
        ('TOPPADDING', (0,0), (-1,0), 6),
        ('ALIGN', (1,0), (-1,-1), 'RIGHT'),
        ('GRID', (0,0), (-1,-1), 0.5, colors.HexColor('#E2E8F0')),
        ('ROWBACKGROUNDS', (0,1), (-1,-1), [colors.white, colors.HexColor('#F8FAFC')])
    ]))

    elements.append(Paragraph("<b>Comisiones de Vendedores del Período</b>", styles['Heading2']))
    elements.append(Spacer(1, 5))
    elements.append(table_com)

    doc.build(elements)

    response = HttpResponse(buffer.getvalue(), content_type='application/pdf')
    response['Content-Disposition'] = f'attachment; filename="{nombre_archivo}"'
    return response


@login_required
def movimientos_caja(request):
    caja_config = ConfiguracionCaja.obtener_configuracion()
    caja_inicial = caja_config.monto_inicial
    fecha_inicio_caja = caja_config.fecha_inicio_caja

    periodo = request.GET.get('periodo', 'acumulado').lower()
    filtro_metodo = request.GET.get('metodo_pago', 'todos').lower()
    fecha_inicio_raw = request.GET.get('fecha_inicio', '')
    fecha_fin_raw = request.GET.get('fecha_fin', '')

    ahora = timezone.localtime()
    hoy = timezone.localdate()

    if periodo == 'hoy':
        fecha_inicio_dt = timezone.make_aware(datetime.combine(hoy, datetime.min.time()))
        fecha_fin_dt = timezone.make_aware(datetime.combine(hoy, datetime.max.time()))
    elif periodo == 'ayer':
        fecha_inicio_dt = timezone.make_aware(datetime.combine(hoy - timedelta(days=1), datetime.min.time()))
        fecha_fin_dt = timezone.make_aware(datetime.combine(hoy - timedelta(days=1), datetime.max.time()))
    elif periodo == 'semana':
        lunes_actual = hoy - timedelta(days=hoy.weekday())
        fecha_inicio_dt = timezone.make_aware(datetime.combine(lunes_actual, datetime.min.time()))
        fecha_fin_dt = timezone.make_aware(datetime.combine(hoy, datetime.max.time()))
    elif periodo == 'mes':
        inicio_mes = hoy.replace(day=1)
        fecha_inicio_dt = timezone.make_aware(datetime.combine(inicio_mes, datetime.min.time()))
        fecha_fin_dt = timezone.make_aware(datetime.combine(hoy, datetime.max.time()))
    elif periodo == 'personalizado' and fecha_inicio_raw and fecha_fin_raw:
        try:
            d_start = datetime.strptime(fecha_inicio_raw, '%Y-%m-%d').date()
            d_end = datetime.strptime(fecha_fin_raw, '%Y-%m-%d').date()
            fecha_inicio_dt = timezone.make_aware(datetime.combine(d_start, datetime.min.time()))
            fecha_fin_dt = timezone.make_aware(datetime.combine(d_end, datetime.max.time()))
        except ValueError:
            fecha_inicio_dt = timezone.make_aware(datetime.combine(fecha_inicio_caja, datetime.min.time()))
            fecha_fin_dt = timezone.make_aware(datetime.combine(hoy, datetime.max.time()))
            periodo = 'acumulado'
    else:
        # Por defecto 'acumulado' desde fecha_inicio_caja (13/06/2026)
        periodo = 'acumulado'
        fecha_inicio_dt = timezone.make_aware(datetime.combine(fecha_inicio_caja, datetime.min.time()))
        fecha_fin_dt = timezone.make_aware(datetime.combine(hoy, datetime.max.time()))

    # Obtener registros del período
    ventas = Venta.objects.filter(fecha__gte=fecha_inicio_dt, fecha__lte=fecha_fin_dt, finalizada=True).select_related('vendedor')
    compras = Compra.objects.filter(fecha__gte=fecha_inicio_dt, fecha__lte=fecha_fin_dt)
    movimientos_manuales = MovimientoCaja.objects.filter(fecha__gte=fecha_inicio_dt, fecha__lte=fecha_fin_dt).select_related('usuario')

    # Cálculos por método de pago
    ventas_efectivo = sum((v.total() for v in ventas if v.metodo_pago == 'efectivo'), Decimal('0.00'))
    ventas_transferencia = sum((v.total() for v in ventas if v.metodo_pago == 'transferencia'), Decimal('0.00'))

    compras_efectivo = sum((c.total() for c in compras if getattr(c, 'metodo_pago', 'efectivo') == 'efectivo'), Decimal('0.00'))
    compras_transferencia = sum((c.total() for c in compras if getattr(c, 'metodo_pago', 'efectivo') == 'transferencia'), Decimal('0.00'))

    mov_ingreso_efectivo = sum((m.monto for m in movimientos_manuales if m.tipo == 'ingreso' and m.metodo_pago == 'efectivo'), Decimal('0.00'))
    mov_ingreso_transferencia = sum((m.monto for m in movimientos_manuales if m.tipo == 'ingreso' and m.metodo_pago == 'transferencia'), Decimal('0.00'))

    mov_egreso_efectivo = sum((m.monto for m in movimientos_manuales if m.tipo == 'egreso' and m.metodo_pago == 'efectivo'), Decimal('0.00'))
    mov_egreso_transferencia = sum((m.monto for m in movimientos_manuales if m.tipo == 'egreso' and m.metodo_pago == 'transferencia'), Decimal('0.00'))

    # Totales Consolidados del Período
    ingresos_efectivo = ventas_efectivo + mov_ingreso_efectivo
    ingresos_transferencia = ventas_transferencia + mov_ingreso_transferencia
    total_ingresos = ingresos_efectivo + ingresos_transferencia

    egresos_efectivo = compras_efectivo + mov_egreso_efectivo
    egresos_transferencia = compras_transferencia + mov_egreso_transferencia
    total_egresos = egresos_efectivo + egresos_transferencia

    # Si es periodo acumulado desde inicio, incluir monto_inicial de caja
    monto_inicial_aplicado = Decimal(str(caja_inicial)) if periodo == 'acumulado' else Decimal('0.00')
    
    saldo_esperado_efectivo = ingresos_efectivo - egresos_efectivo
    saldo_esperado_transferencia = ingresos_transferencia - egresos_transferencia
    saldo_total = monto_inicial_aplicado + total_ingresos - total_egresos

    # También calculamos el Saldo Total Histórico Acumulado (siempre disponible para el arqueo)
    fecha_inicio_caja_dt = timezone.make_aware(datetime.combine(fecha_inicio_caja, datetime.min.time()))
    v_todas_caja = Venta.objects.filter(fecha__gte=fecha_inicio_caja_dt, finalizada=True)
    c_todas_caja = Compra.objects.filter(fecha__gte=fecha_inicio_caja_dt)
    m_todas_caja = MovimientoCaja.objects.filter(fecha__gte=fecha_inicio_caja_dt)

    tot_v_caja = sum((v.total() for v in v_todas_caja), Decimal('0.00'))
    tot_c_caja = sum((c.total() for c in c_todas_caja), Decimal('0.00'))
    tot_mov_ing = sum((m.monto for m in m_todas_caja if m.tipo == 'ingreso'), Decimal('0.00'))
    tot_mov_egr = sum((m.monto for m in m_todas_caja if m.tipo == 'egreso'), Decimal('0.00'))

    saldo_historico_acumulado = Decimal(str(caja_inicial)) + tot_v_caja + tot_mov_ing - tot_c_caja - tot_mov_egr

    # Construcción de Timeline Unificada
    actividades = []

    for v in ventas:
        if filtro_metodo != 'todos' and v.metodo_pago != filtro_metodo:
            continue
        actividades.append({
            'fecha': v.fecha,
            'tipo': 'ingreso',
            'origen': 'Venta',
            'ref': f"Venta #{v.id}",
            'descripcion': f"Cliente: {v.cliente}",
            'metodo_pago': v.metodo_pago,
            'monto': v.total(),
            'usuario': v.vendedor.username if v.vendedor else 'Sistema',
            'es_manual': False,
            'id': v.id
        })

    for c in compras:
        m_pago = getattr(c, 'metodo_pago', 'efectivo')
        if filtro_metodo != 'todos' and m_pago != filtro_metodo:
            continue
        actividades.append({
            'fecha': c.fecha,
            'tipo': 'egreso',
            'origen': 'Compra',
            'ref': f"Compra #{c.id}",
            'descripcion': f"Proveedor: {c.proveedor}",
            'metodo_pago': m_pago,
            'monto': c.total(),
            'usuario': 'Administrador',
            'es_manual': False,
            'id': c.id
        })

    for m in movimientos_manuales:
        if filtro_metodo != 'todos' and m.metodo_pago != filtro_metodo:
            continue
        actividades.append({
            'fecha': m.fecha,
            'tipo': m.tipo,
            'origen': 'Manual',
            'ref': m.get_categoria_display(),
            'descripcion': m.descripcion or 'Movimiento de caja manual',
            'metodo_pago': m.metodo_pago,
            'monto': m.monto,
            'usuario': m.usuario.username if m.usuario else 'Sistema',
            'es_manual': True,
            'id': m.id
        })

    actividades.sort(key=lambda x: x['fecha'], reverse=True)

    contexto = {
        'periodo': periodo,
        'filtro_metodo': filtro_metodo,
        'fecha_inicio': fecha_inicio_raw or fecha_inicio_dt.strftime('%Y-%m-%d'),
        'fecha_fin': fecha_fin_raw or fecha_fin_dt.strftime('%Y-%m-%d'),
        'fecha_inicio_caja': fecha_inicio_caja,
        'caja_inicial': caja_inicial,
        
        'ventas_efectivo': ventas_efectivo,
        'ventas_transferencia': ventas_transferencia,
        'compras_efectivo': compras_efectivo,
        'compras_transferencia': compras_transferencia,

        'mov_ingreso_efectivo': mov_ingreso_efectivo,
        'mov_ingreso_transferencia': mov_ingreso_transferencia,
        'mov_egreso_efectivo': mov_egreso_efectivo,
        'mov_egreso_transferencia': mov_egreso_transferencia,

        'ingresos_efectivo': ingresos_efectivo,
        'ingresos_transferencia': ingresos_transferencia,
        'total_ingresos': total_ingresos,

        'egresos_efectivo': egresos_efectivo,
        'egresos_transferencia': egresos_transferencia,
        'total_egresos': total_egresos,

        'saldo_esperado_efectivo': saldo_esperado_efectivo,
        'saldo_esperado_transferencia': saldo_esperado_transferencia,
        'saldo_total': saldo_total,
        'saldo_historico_acumulado': saldo_historico_acumulado,

        'actividades': actividades,
        'categorias_choices': MovimientoCaja.CATEGORIA_CHOICES
    }

    return render(request, 'reportes/caja.html', contexto)


@login_required
def registrar_movimiento_caja(request):
    if request.method == 'POST':
        tipo = request.POST.get('tipo')
        monto_raw = request.POST.get('monto')
        metodo_pago = request.POST.get('metodo_pago', 'efectivo')
        categoria = request.POST.get('categoria', 'otro')
        descripcion = request.POST.get('descripcion', '').strip()

        try:
            monto = Decimal(monto_raw)
            if monto <= 0:
                raise ValueError("El monto debe ser mayor a 0.")

            MovimientoCaja.objects.create(
                tipo=tipo,
                monto=monto,
                metodo_pago=metodo_pago,
                categoria=categoria,
                descripcion=descripcion,
                usuario=request.user
            )
            messages.success(request, f"Movimiento de caja registrado correctamente (${monto:.2f}).")
        except Exception as e:
            messages.error(request, f"Error al registrar movimiento: {str(e)}")

    return redirect('movimientos_caja')


@login_required
def eliminar_movimiento_caja(request, movimiento_id):
    if not request.user.is_superuser:
        messages.error(request, "Solo los administradores pueden eliminar movimientos manuales de caja.")
        return redirect('movimientos_caja')

    mov = get_object_or_404(MovimientoCaja, id=movimiento_id)
    mov.delete()
    messages.success(request, "Movimiento manual eliminado correctamente.")
    return redirect('movimientos_caja')


