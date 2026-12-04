# Arquitectura y modelo de datos

## Vista por capas

```mermaid
flowchart TB
  UI["Frontend SPA<br/>HTML + JS modular + Chart.js"] -->|HTTP / JSON| API["API REST (FastAPI)<br/>validación Pydantic · manejo de errores"]
  API --> SRV["Servicios de negocio<br/>Ventas · Compras · Catálogo · Inventario"]
  API --> ANA["AnalyticsService · KpiService · ReportService"]
  API --> AI["Capa de IA"]
  subgraph AI_LAYER["Capa de IA"]
    CB["ChatbotService"] --> REG["ToolRegistry<br/>(funciones de negocio)"]
    AG1["Analista de inventario"] --> REG
    AG2["Analista comercial"] --> REG
    ORC["AgentOrchestrator"] --> AG2
    ORC --> AG1
    CB -.-> LLM["ToolCallingLLM<br/>(Claude vía API)"]
    AG1 -.-> LLM
    AG2 -.-> LLM
  end
  AI --- AI_LAYER
  REG --> ANA
  REG --> SRV
  SRV --> REPO["Repositorios"]
  ANA --> DB[("SQLite<br/>SQLAlchemy ORM")]
  REPO --> DB
```

## Principios de diseño aplicados

| Principio | Dónde se aplica |
|---|---|
| **S** — Responsabilidad única | Cada servicio tiene un propósito (`SalesService`, `PurchasingService`, `AnalyticsService`…); los repositorios solo acceden a datos; las rutas solo traducen HTTP. |
| **O** — Abierto/cerrado | Un agente nuevo hereda de `BaseAgent` e implementa `analyze()` y `role_description()` sin modificar la base. Una herramienta nueva se registra sin tocar el chatbot. |
| **L** — Sustitución de Liskov | Cualquier implementación de `ToolCallingLLM` (Claude, o el doble `FakeLLM` de las pruebas) es intercambiable. |
| **I** — Segregación de interfaces | `ToolRegistry.subset()` entrega a cada agente solo las herramientas que necesita (mínimo privilegio). |
| **D** — Inversión de dependencias | Agentes y chatbot dependen del protocolo `ToolCallingLLM`, no del SDK; FastAPI inyecta servicios, reloj (`Clock`) y LLM con `Depends`, lo que permite sustituirlos en pruebas. |
| Patrón Repository | `backend/app/repositories/` |
| Patrón Template Method | `BaseAgent.run()` define el flujo; cada agente define su análisis. |
| Fuente única de verdad | Dashboard, reportes, chatbot y agentes usan `AnalyticsService`; sus cifras coinciden. |

## Funcionamiento del chatbot

```mermaid
sequenceDiagram
  actor U as Usuario
  participant C as ChatbotService
  participant L as LLM: Gemini o Claude (si hay credencial)
  participant T as ToolRegistry
  participant A as AnalyticsService
  U->>C: pregunta en lenguaje natural
  alt Modo LLM
    C->>L: pregunta + historial + esquemas de herramientas
    L->>C: llamada a función get_stock_risks({...})
    C->>T: execute()
    T->>A: consulta real a la base de datos
    A-->>C: datos
    C->>L: resultado de la función
    L-->>C: respuesta redactada con los datos
  else Modo determinista (sin credencial o si el LLM falla)
    C->>C: enrutador de intenciones por palabras clave
    C->>T: execute(herramienta de la intención)
    T->>A: consulta
    C-->>C: respuesta con plantilla
  end
  C-->>U: respuesta + funciones consultadas + aviso de IA
  Note over C,U: Si ninguna función aplica, responde "No tengo información suficiente…"
```

## Interacción entre agentes

```mermaid
sequenceDiagram
  participant O as Orquestador
  participant AC as Analista comercial
  participant AI as Analista de inventario
  participant DB as Base de datos
  O->>AC: run(periodo)
  AC->>DB: compare_periods, get_sales_by_category, get_top_products, get_low_rotation_products…
  AC-->>O: informe + handoff {productos en alza, sucursales en caída}
  O->>AI: run(periodo, handoff)
  AI->>DB: get_stock_risks, get_pending_purchase_orders
  AI->>AI: +20 % de cantidad/prioridad a productos en alza (dentro del mismo nivel de severidad)
  opt Usuario autoriza escrituras
    AI->>DB: create_purchase_order_draft (estado BORRADOR)
  end
  AI-->>O: informe de reposición
  Note over AC,AI: Cada ejecución se guarda en agent_runs con las funciones usadas
```

## Modelo entidad-relación

```mermaid
erDiagram
  BRANCHES ||--o{ INVENTORY : tiene
  PRODUCTS ||--o{ INVENTORY : "se almacena en"
  CATEGORIES ||--o{ PRODUCTS : agrupa
  SUPPLIERS ||--o{ PRODUCTS : suministra
  BRANCHES ||--o{ SALES : registra
  CUSTOMERS |o--o{ SALES : realiza
  SALES ||--|{ SALE_ITEMS : contiene
  PRODUCTS ||--o{ SALE_ITEMS : "se vende en"
  SUPPLIERS ||--o{ PURCHASE_ORDERS : recibe
  BRANCHES ||--o{ PURCHASE_ORDERS : "es destino de"
  PURCHASE_ORDERS ||--|{ PURCHASE_ORDER_ITEMS : contiene
  PRODUCTS ||--o{ PURCHASE_ORDER_ITEMS : "se pide en"

  BRANCHES { int id PK
    string name
    string city
    string address
    bool active }
  CATEGORIES { int id PK
    string name }
  SUPPLIERS { int id PK
    string name
    string nit UK
    string email
    string phone
    int lead_time_days
    bool active }
  PRODUCTS { int id PK
    string sku UK
    string name
    int category_id FK
    int supplier_id FK
    decimal unit_cost
    decimal unit_price
    int min_stock
    bool active }
  INVENTORY { int id PK
    int branch_id FK
    int product_id FK
    int quantity }
  CUSTOMERS { int id PK
    string document UK
    string full_name
    string email
    string phone }
  SALES { int id PK
    int branch_id FK
    int customer_id FK
    datetime created_at
    decimal total
    decimal total_cost }
  SALE_ITEMS { int id PK
    int sale_id FK
    int product_id FK
    int quantity
    decimal unit_price
    decimal unit_cost }
  PURCHASE_ORDERS { int id PK
    int supplier_id FK
    int branch_id FK
    string status
    datetime created_at
    date expected_date
    date received_date
    string created_by
    string notes }
  PURCHASE_ORDER_ITEMS { int id PK
    int order_id FK
    int product_id FK
    int quantity
    decimal unit_cost }
  AUDIT_LOGS { int id PK
    datetime created_at
    string actor
    string action
    string entity
    int entity_id
    text detail }
  AGENT_RUNS { int id PK
    datetime created_at
    string agent
    string mode
    text request
    text summary
    text tool_calls
    text findings }
```

Reglas de integridad principales: SKU, NIT y documento únicos; un registro de inventario por par sucursal-producto;
precio > costo; existencias nunca negativas (la venta se rechaza); un producto con ventas no se elimina (se desactiva);
las órdenes solo siguen transiciones válidas de estado.
