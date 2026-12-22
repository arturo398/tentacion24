# Tentación 24 · Sistema de gestión comercial

Aplicación web en **Django** para administrar un comercio: inventario, compras, ventas con punto de venta (POS), caja y reportes en PDF. Pensada para el día a día de un negocio real y desplegada en **Render** con PostgreSQL.

## Funcionalidades

- **Inventario:** alta, edición y baja de productos con precio de compra y de venta, stock y alerta de stock mínimo.
- **Presentaciones y combos:** un mismo producto se vende por unidad o en packs (six-pack, pack x 24), y se arman combos de varios productos.
- **Compras:** registro de compras a proveedores con detalle, costo unitario, método de pago y costo de envío; alta rápida de productos desde la compra.
- **Ventas y POS:** pantalla de punto de venta para cobrar rápido, detalle de cada venta, cliente, envío y método de pago.
- **Caja:** movimientos de ingreso y egreso por categoría y método de pago, con caja inicial.
- **Reportes:** resumen del negocio y exportación a **PDF** (ReportLab).
- **Usuarios:** inicio y cierre de sesión con el sistema de autenticación de Django.

## Tecnologías

- Python 3.12 · Django 6
- PostgreSQL (producción) / SQLite (desarrollo) con `dj-database-url`
- Gunicorn + WhiteNoise para servir la app y los estáticos
- ReportLab para los PDF
- Deploy en Render (`build.sh` + `Procfile`)

## Estructura

```
core/         configuración del proyecto
inventario/   productos, presentaciones, combos y dashboard
compras/      compras a proveedores
ventas/       ventas y punto de venta
reportes/     caja y reportes PDF
templates/    plantillas compartidas (login)
```

## Cómo correrlo en local

```bash
git clone https://github.com/arturo398/tentacion24.git
cd tentacion24
python -m venv venv
venv\Scripts\activate        # Windows
# source venv/bin/activate   # Linux / macOS
pip install -r requirements.txt

# Variables de entorno para desarrollo
set DEBUG=True               # Windows (en Linux/macOS: export DEBUG=True)

python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
```

Abrí http://127.0.0.1:8000 e ingresá con el usuario creado.

## Variables de entorno

| Variable | Uso |
| --- | --- |
| `SECRET_KEY` | Clave secreta de Django (obligatoria en producción) |
| `DEBUG` | `True` solo en desarrollo; por defecto `False` |
| `DATABASE_URL` | Conexión a PostgreSQL; si no está, usa SQLite |
| `RENDER_EXTERNAL_HOSTNAME` | La define Render automáticamente |

## Autor

**Arturo Gabriel Balbi Saldias** · Técnico Superior en Programación e Innovación Tecnológica
[LinkedIn](https://linkedin.com/in/arturobalbi) · balbiarturo@gmail.com
