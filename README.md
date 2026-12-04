# MercaRío ERP — Sistema de información empresarial inteligente

Prototipo funcional de un **ERP para una cadena de supermercados ficticia (MercaRío)** con cuatro sucursales en Antioquia.
Integra ventas, inventario por sucursal, compras a proveedores, un **chatbot empresarial**, **dos agentes de IA que
interactúan entre sí** y un **dashboard gerencial con 8 KPI** calculados a partir de los datos almacenados.

Trabajo final — Fundamentos de Sistemas de Información (escenario A: cadena de supermercados, sistema ERP).

## Funcionalidades

| Módulo | Qué permite |
|---|---|
| Gestión empresarial (CRUD) | Productos, proveedores y clientes: crear, consultar, actualizar y eliminar con reglas de integridad. |
| Flujo de ventas | Registrar una venta: valida existencias en la sucursal, descuenta inventario, guarda costo y margen (transacción atómica). |
| Flujo de abastecimiento | Orden de compra `BORRADOR → PENDIENTE (aprobación humana) → RECIBIDA` (aumenta existencias y mide cumplimiento) o `CANCELADA`. |
| Inventario | Existencias por sucursal, alertas (agotado / bajo mínimo) y ajuste por conteo físico con motivo. |
| Dashboard | 8 KPI con ficha técnica, 4 gráficos, filtros por periodo y sucursal, interpretación automática. |
| Reportes | Exportación CSV de ventas por producto y de reposición sugerida. |
| Chatbot | Preguntas en lenguaje natural respondidas con funciones de negocio reales; declara cuando no tiene información. |
| Agentes de IA | Analista de inventario y Analista comercial; ejecución coordinada con traspaso (handoff) de hallazgos. |
| Trazabilidad | Bitácora de operaciones y registro de cada ejecución de agente con las funciones que usó. |

## Arquitectura (resumen)

```
frontend/ (HTML + JS modular + Chart.js)  ──HTTP/JSON──▶  backend/app/api (FastAPI, validación, errores)
                                                              │
                                    services/ (reglas de negocio, analítica, KPI, reportes)
                                                              │
               ai/ (chatbot, agentes, registro de herramientas, cliente LLM) ── usa los mismos servicios
                                                              │
                                    repositories/ (acceso a datos)  ──▶  SQLite (SQLAlchemy ORM)
```

Detalle, diagramas y modelo entidad-relación en [docs/arquitectura.md](docs/arquitectura.md). Definición de KPI en [docs/kpis.md](docs/kpis.md).

## Requisitos

- Python 3.11 o superior (probado con 3.12)
- Opcional: clave de la API de Gemini (Google AI Studio) o de Claude (Anthropic) para el modo LLM

## Instalación y ejecución

```bash
git clone https://github.com/Isaac200301/Final_fsi.git
cd Final_fsi
python -m venv .venv
# Windows:  .venv\Scripts\activate      Linux/macOS:  source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env            # en Windows: copy .env.example .env
python -m backend.seed --reset  # crea la base SQLite y carga los datos de demostración
uvicorn backend.app.main:app --reload
```

Abrir **http://127.0.0.1:8000**. La documentación interactiva de la API está en **http://127.0.0.1:8000/docs**.

### Activar el modo LLM (opcional)

Sin credencial, el chatbot y los agentes funcionan en **modo determinista**: usan exactamente las mismas funciones de
negocio y redactan con plantillas. Para que un modelo de lenguaje redacte las respuestas y elija qué funciones
consultar, edite `.env` con uno de los dos proveedores soportados:

```
# Gemini (Google)                      # o bien Claude (Anthropic)
LLM_PROVIDER=gemini                    LLM_PROVIDER=anthropic
GOOGLE_API_KEY=su_clave                ANTHROPIC_API_KEY=su_clave
LLM_MODEL=gemini-3.5-flash-lite        LLM_MODEL=claude-opus-5-5
```

La clave nunca se sube al repositorio (`.env` está en `.gitignore`). Si la API falla, el sistema vuelve al modo
determinista y lo informa en la respuesta. Los errores pasajeros (500/503) se reintentan dos veces.

Nota sobre el plan gratuito de Gemini: cada modelo tiene un límite diario de solicitudes (por ejemplo, 20 por día).
Al agotarse, la API responde 429 y el sistema sigue funcionando en modo determinista hasta que la cuota se renueve.

## Pruebas

```bash
pytest
```

64 pruebas: fórmulas de KPI verificadas contra valores calculados a mano, flujos de venta y compra (incluida la
atomicidad y las transiciones de estado inválidas), chatbot (intenciones, preguntas sin respuesta, uso y caída del LLM),
agentes (priorización, handoff, borradores solo con autorización), proveedor Gemini (adaptación de esquemas, ciclo de
llamadas a funciones, errores 403/429/503 y reintentos, con respuestas HTTP simuladas) y API (validaciones en español, 404, 422, CSV).

### Capturas de evidencia

Con la aplicación en ejecución:

```bash
pip install -r requirements-dev.txt && playwright install chromium
python -m backend.seed --reset   # el recorrido crea registros de prueba
python tools/capture_evidence.py
```

Recorre los flujos en un navegador real y guarda las imágenes en `docs/capturas/`.

## Estructura del proyecto

```
backend/
  app/
    core/          configuración, base de datos, reloj, excepciones de dominio
    models/        modelos ORM (catálogo, ventas, compras, trazabilidad)
    schemas/       DTO de entrada/salida con validaciones (Pydantic)
    repositories/  acceso a datos (patrón Repository)
    services/      lógica de negocio, analítica, KPI y reportes
    ai/
      tools/       registro de herramientas (function calling) sobre los servicios
      llm/         contrato del motor de lenguaje, fábrica e implementaciones (Gemini y Claude)
      agents/      agente base, analista de inventario, analista comercial, orquestador
      chatbot/     servicio del chatbot y enrutador de intenciones
    api/           dependencias, rutas REST y traducción de errores
    main.py        aplicación FastAPI
  seed.py          datos de demostración ficticios y deterministas
  tests/           pruebas automatizadas (pytest)
frontend/          SPA: index.html, css/, js/ (api, ui, vistas)
docs/              arquitectura, KPI, historial de prompts, capturas
tools/             script de captura de evidencias
```

## Endpoints principales

| Método | Ruta | Descripción |
|---|---|---|
| GET/POST/PATCH/DELETE | `/api/products`, `/api/customers`, `/api/suppliers` | CRUD de catálogo |
| GET, POST | `/api/inventory`, `/api/inventory/adjust` | Existencias y ajuste |
| GET, POST | `/api/sales` | Consultar / registrar ventas |
| GET, POST | `/api/purchase-orders`, `/{id}/approve`, `/{id}/receive`, `/{id}/cancel` | Ciclo de compras |
| GET | `/api/dashboard?start=&end=&branch_id=` | KPI, gráficos e interpretación |
| GET | `/api/reports/sales-by-product.csv`, `/api/reports/replenishment.csv` | Reportes |
| POST | `/api/ai/chat` | Chatbot |
| POST | `/api/ai/agents/inventory`, `/commercial`, `/coordinated` | Agentes |
| GET | `/api/ai/agents/runs`, `/api/audit-logs` | Trazabilidad |

## Seguridad, privacidad y transparencia de IA

- Todos los datos son ficticios (dominios `.example`, documentos inventados).
- Validación de entradas en el servidor (Pydantic) y reglas de negocio en los servicios; mensajes de error en español.
- Las respuestas de IA se identifican como tales y las recomendaciones llevan la marca *requiere validación humana*.
- Los agentes tienen herramientas de solo lectura; la única escritura posible es crear órdenes en **BORRADOR**, y solo
  si el usuario lo autoriza explícitamente. Ninguna orden se aprueba sin una persona.
- Sin secretos en el repositorio: credenciales solo por variables de entorno (`.env.example` como plantilla).

## Limitaciones conocidas

- Sin autenticación de usuarios ni roles (prototipo académico de uso local).
- SQLite para facilitar la ejecución; para producción se recomienda PostgreSQL.
- La rotación de inventario reconstruye el inventario inicial/final a partir de ventas y recepciones; no considera los
  ajustes manuales de inventario.

### Informe

```bash
python tools/build_report.py --repo-url https://github.com/<usuario>/<repositorio>
```

Genera `informe/Informe_Trabajo_Final_FSI.pdf` con las cifras actuales de la base de datos, el resultado real de `pytest`
y las capturas de `docs/capturas/`.
