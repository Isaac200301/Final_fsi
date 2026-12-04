# Historial de prompts, decisiones e iteraciones durante el desarrollo

## 1. Propósito y metodología de trabajo

Este documento recoge el proceso de desarrollo del proyecto MercaRío ERP y el uso de herramientas de inteligencia
artificial como apoyo durante su construcción.

La inteligencia artificial se utilizó principalmente como herramienta de asistencia para consultar alternativas técnicas,
generar propuestas de código, revisar implementaciones, investigar errores y elaborar documentación. No se planteó como un
mecanismo al que se le entregara el proyecto completo para obtener automáticamente una solución terminada.

El desarrollo se abordó de manera incremental. Primero se analizó el problema, después se definieron las decisiones de
arquitectura y, posteriormente, se trabajó sobre cada componente del sistema. Las propuestas generadas por las
herramientas se revisaron antes de incorporarlas al proyecto.

> **Nota sobre la naturaleza de este historial:** las instrucciones incluidas en las siguientes etapas son
> reconstrucciones representativas elaboradas a partir de las fases, decisiones y problemas documentados durante el
> desarrollo. No deben interpretarse como transcripciones literales de conversaciones ni como un registro cronológico
> exacto de cada interacción.

## 2. Herramientas utilizadas

| Herramienta | Participación en el proyecto |
|---|---|
| Claude Code | Asistencia durante el desarrollo, análisis de estructura, propuestas de implementación, depuración y documentación. |
| API de Gemini | Motor de lenguaje utilizado en el chatbot y los agentes de IA del sistema. La aplicación también admite la API de Claude como proveedor alternativo (`LLM_PROVIDER=anthropic`). |
| Git y GitHub | Control de versiones, seguimiento de cambios y conservación del código fuente. |
| Pytest | Ejecución y verificación de pruebas automatizadas. |
| Playwright | Automatización de recorridos de la aplicación y generación de evidencias. |

### Responsabilidad del desarrollador

Las decisiones sobre el alcance, el escenario empresarial, el modelo de datos, la arquitectura, las reglas de negocio y
el comportamiento esperado de los agentes fueron responsabilidad del desarrollador.

La IA proporcionó propuestas que se evaluaron según su utilidad y coherencia con los requisitos. La implementación no se
consideró terminada simplemente porque el asistente generara código: fue necesario ejecutar, revisar, probar y corregir
los resultados.

## 3. Proceso de desarrollo e iteraciones

### Etapa 1. Análisis del enunciado y delimitación del problema

**Objetivo:** comprender el trabajo solicitado antes de comenzar a programar.

El primer paso consistió en revisar el enunciado académico e identificar los componentes funcionales que debía incluir
la solución. Se buscó evitar comenzar directamente con código sin tener claridad sobre el problema empresarial que se
quería resolver.

**Prompt de análisis:**

> Necesito desarrollar el trabajo final de Fundamentos de Sistemas de Información. Antes de empezar a programar, ayúdame
> a analizar el enunciado y separar los requisitos funcionales de los técnicos.
>
> Quiero identificar qué módulos necesita el sistema, qué información debería gestionar, qué procesos empresariales
> tendría que representar y qué funcionalidades relacionadas con inteligencia artificial son necesarias.
>
> No quiero que empieces a construir todo todavía. Primero necesito entender el alcance del proyecto, identificar
> posibles dificultades y organizar el trabajo por etapas.

**Iteración posterior:**

> Con base en los requisitos identificados, compara los escenarios disponibles y ayúdame a evaluar cuál permitiría
> construir un sistema ERP coherente, demostrable y que pueda desarrollar individualmente.
>
> Ten en cuenta la complejidad del modelo de datos, los procesos de negocio y la posibilidad de integrar agentes de IA.

**Decisión del desarrollador:** se seleccionó el escenario de una cadena de supermercados, denominado posteriormente
MercaRío ERP. Se estableció que el sistema debía integrar operaciones empresariales con herramientas de análisis y
asistencia inteligente.

**Resultado:** definición inicial del alcance y del escenario empresarial.

### Etapa 2. Selección de tecnologías y arquitectura inicial

**Objetivo:** establecer una base tecnológica que permitiera desarrollar y ejecutar el proyecto sin una infraestructura
excesivamente compleja.

**Prompt inicial:**

> Ahora que tenemos definido el escenario, necesito analizar qué tecnologías serían adecuadas para implementar el ERP.
>
> Quiero una aplicación que pueda ejecutarse localmente, que tenga una API para conectar el frontend con el backend y que
> permita incorporar un chatbot y agentes inteligentes.
>
> Compara alternativas de backend, base de datos y frontend. Ten en cuenta la facilidad de desarrollo, mantenimiento,
> separación de responsabilidades y posibilidades de crecimiento.
>
> No elijas tecnologías solamente porque sean populares. Justifica cada decisión según las necesidades del proyecto.

**Iteración:**

> Me interesa mantener una estructura organizada, pero tampoco quiero introducir demasiada complejidad para un proyecto
> académico individual.
>
> Propón una arquitectura modular y explícame cómo separar las reglas de negocio, el acceso a datos, las rutas de la API
> y los componentes relacionados con IA.

**Decisión del desarrollador:** se adoptó la siguiente base tecnológica:

- Python y FastAPI para el backend.
- SQLite y SQLAlchemy para persistencia.
- Pydantic para validación de datos.
- HTML, CSS y JavaScript para el frontend.
- Chart.js para visualización de indicadores.

También se estableció una configuración mediante variables de entorno y un archivo `.env.example`.

**Resultado:** estructura tecnológica inicial y criterios de organización del proyecto.

### Etapa 3. Diseño del modelo de datos

**Objetivo:** definir las entidades y relaciones necesarias antes de implementar los módulos.

**Prompt inicial:**

> Quiero empezar por el modelo de datos del ERP. Antes de crear endpoints o pantallas, necesitamos determinar qué
> información debe almacenar el sistema.
>
> El escenario es una cadena de supermercados con diferentes sucursales. Debemos gestionar productos, proveedores,
> clientes, inventario, ventas y órdenes de compra.
>
> Analiza qué entidades necesitamos, qué relaciones existen entre ellas y qué información debería guardar cada una.
>
> Ten especial cuidado con el inventario: las existencias no deberían ser un único valor global del producto, sino que
> deben poder consultarse por sucursal.

**Iteración:**

> Revisa el modelo propuesto pensando en los procesos que posteriormente tendremos que implementar.
>
> Necesito que podamos registrar ajustes de inventario, conservar información de ventas, gestionar órdenes de compra y
> mantener trazabilidad de las operaciones.
>
> Identifica posibles problemas de integridad y evita duplicar información que pueda obtenerse mediante relaciones.

**Decisión del desarrollador:** se definió una estructura que contempla catálogo, sucursales, inventario por sucursal,
ventas, compras, bitácora de operaciones y ejecuciones de agentes. Se priorizó que el modelo pudiera soportar las reglas
de negocio y los indicadores analíticos posteriores.

**Resultado:** modelo de datos y base para la documentación de arquitectura.

### Etapa 4. Organización del backend y separación de responsabilidades

**Objetivo:** evitar que toda la lógica del sistema terminara concentrada en un único archivo o en las rutas de la API.

**Prompt inicial:**

> Con el modelo de datos definido, quiero organizar el backend.
>
> Propón una estructura de carpetas que separe modelos, esquemas de validación, repositorios, servicios y endpoints.
>
> Quiero aplicar separación de responsabilidades y mantener una estructura que permita modificar la base de datos o las
> reglas de negocio sin tener que reescribir toda la aplicación.
>
> Explícame qué responsabilidad tendría cada capa antes de empezar a implementar.

**Iteración:**

> Revisa si las rutas de FastAPI deberían contener directamente consultas SQL y cálculos de negocio.
>
> Mi intención es que los endpoints reciban solicitudes, validen los datos y deleguen el trabajo a los servicios
> correspondientes.
>
> También necesito que las operaciones de persistencia estén aisladas mediante repositorios.

**Decisión del desarrollador:** se adoptaron esquemas Pydantic para DTO y validaciones, el patrón Repository para el
acceso a datos y servicios independientes para implementar la lógica empresarial.

**Resultado:** estructura modular del backend.

### Etapa 5. Implementación de las reglas de negocio

**Objetivo:** construir primero las operaciones empresariales fundamentales del ERP.

**Prompt inicial:**

> Necesitamos implementar los procesos principales del supermercado.
>
> Empecemos con el registro de ventas. Una venta debe comprobar las existencias de la sucursal, registrar los productos
> vendidos y descontar el inventario correspondiente.
>
> Analiza cómo garantizar que la operación sea atómica y que no se produzcan ventas con cantidades superiores a las
> disponibles.
>
> No mezcles la lógica de negocio con los endpoints.

**Iteración:**

> Ahora revisemos el proceso de abastecimiento.
>
> Una orden de compra debe tener estados explícitos. Se crea en borrador y queda a la espera de aprobación; una vez
> aprobada pasa a pendiente de entrega y finalmente se recibe o se cancela.
>
> La recepción debe actualizar las existencias de la sucursal correspondiente. La aprobación debe depender de una acción
> humana y no de una decisión automática de un agente.

**Decisión del desarrollador:** se implementaron los servicios de ventas e inventario, junto con el ciclo de órdenes de
compra y sus transiciones de estado (BORRADOR → PENDIENTE → RECIBIDA, con cancelación posible antes de la recepción).
También se estableció `AnalyticsService` como fuente común de información para el dashboard, el chatbot y los agentes.

**Resultado:** operaciones empresariales principales implementadas.

### Etapa 6. Construcción de datos de demostración

**Objetivo:** disponer de información suficiente para demostrar y comprobar el funcionamiento del sistema.

**Prompt inicial:**

> Necesitamos preparar datos ficticios para poder probar el ERP y demostrar sus funcionalidades.
>
> El escenario tiene cuatro sucursales. Quiero productos, proveedores, clientes, ventas e inventario con información
> coherente.
>
> Los datos deberían permitir identificar diferentes situaciones: productos con buena demanda, productos de baja
> rotación, existencias agotadas y productos por debajo del inventario mínimo.
>
> Evita generar información completamente aleatoria que no permita comprobar resultados.

**Iteración:**

> Necesito que la generación de datos sea reproducible. Si ejecuto nuevamente el proceso de inicialización, quiero
> obtener el mismo escenario de demostración.
>
> Utiliza una semilla fija y revisa que las fechas de las operaciones sean coherentes con el momento de ejecución.
>
> Los datos deben permitir validar los indicadores y las recomendaciones de los agentes.

**Decisión del desarrollador:** se implementó un generador de datos ficticios deterministas, con tendencias
diferenciadas por sucursal y situaciones de inventario que permiten obtener hallazgos verificables.

**Resultado:** entorno de demostración reproducible.

### Etapa 7. Desarrollo del dashboard e indicadores KPI

**Objetivo:** transformar la información almacenada en indicadores útiles para la gestión empresarial.

**Prompt inicial:**

> Quiero desarrollar el dashboard gerencial del ERP.
>
> Antes de implementar los gráficos, necesitamos definir qué indicadores tienen sentido para una cadena de
> supermercados.
>
> Analiza indicadores relacionados con ventas, ingresos, inventario y comportamiento de productos.
>
> Para cada KPI, define qué mide, cómo se calcula, qué datos necesita y qué interpretación empresarial puede tener.
>
> Evita indicadores que no puedan calcularse correctamente con nuestro modelo de datos.

**Iteración:**

> Revisa que los cálculos no estén duplicados en diferentes partes de la aplicación.
>
> Los mismos indicadores deberían poder consultarse desde el dashboard y utilizarse posteriormente por el chatbot y los
> agentes.
>
> También necesitamos filtros por periodo y sucursal, y una respuesta adecuada cuando no existan datos suficientes.

**Decisión del desarrollador:** se centralizaron los cálculos en `AnalyticsService` y se desarrolló un dashboard con
ocho KPI, gráficos y filtros.

**Resultado:** módulo de análisis gerencial conectado con los datos del ERP.

### Etapa 8. Diseño e implementación del agente de inventario

**Objetivo:** incorporar un primer agente especializado en detectar problemas de abastecimiento.

**Prompt inicial:**

> Quiero incorporar un agente de IA especializado en análisis de inventario.
>
> Su responsabilidad será consultar las existencias de las sucursales, identificar productos agotados o por debajo del
> mínimo y elaborar recomendaciones de reposición.
>
> Necesito que sus decisiones estén basadas en información real obtenida del ERP, no en cifras inventadas.
>
> Define qué herramientas necesita, qué información puede consultar y qué criterios debería utilizar para priorizar los
> productos.

**Iteración:**

> Revisa cómo ordenar las recomendaciones. Un producto agotado debería tener mayor prioridad que uno que simplemente
> esté por debajo del mínimo.
>
> También quiero registrar las ejecuciones del agente y las herramientas utilizadas para poder revisar posteriormente
> qué información consultó.
>
> El agente no debe aprobar compras automáticamente.

**Decisión del desarrollador:** se definió un analista de inventario con herramientas específicas, criterios de
priorización y registro de ejecuciones. Se mantuvo la intervención humana para las decisiones de compra: el agente solo
puede proponer órdenes en borrador cuando el usuario lo autoriza.

**Resultado:** primer agente especializado.

### Etapa 9. Incorporación del agente comercial y coordinación

**Objetivo:** ampliar el análisis empresarial incorporando información sobre tendencias de venta y comportamiento de
productos.

**Prompt inicial:**

> Ahora quiero desarrollar un segundo agente especializado en análisis comercial.
>
> Su función será identificar productos que presenten tendencias positivas de venta y proporcionar información útil
> para la gestión comercial.
>
> Debe utilizar los datos de ventas del ERP y distinguir entre productos con un crecimiento real y productos que
> simplemente presentan movimientos aislados.
>
> Define su responsabilidad y las herramientas que necesita, procurando que no duplique innecesariamente las funciones
> del agente de inventario.

**Iteración:**

> Necesitamos que ambos agentes puedan colaborar.
>
> Cuando el agente comercial identifique productos con una tendencia positiva, puede trasladar esos hallazgos al agente
> de inventario para que compruebe si existe riesgo de desabastecimiento.
>
> Revisa qué información debe contener ese traspaso y cómo evitar recomendaciones contradictorias.
>
> El agente comercial no debería enviar productos que estén clasificados como de baja rotación.

**Decisión del desarrollador:** se implementaron dos agentes con responsabilidades diferenciadas y un mecanismo de
coordinación mediante *handoff*.

**Resultado:** sistema de agentes coordinados para análisis comercial e inventario.

### Etapa 10. Desarrollo del chatbot empresarial

**Objetivo:** permitir que el usuario consulte información del ERP mediante lenguaje natural.

**Prompt inicial:**

> Quiero incorporar un chatbot que permita consultar información del sistema utilizando preguntas en lenguaje natural.
>
> Por ejemplo, el usuario debería poder preguntar por el precio de un producto, las ventas de una sucursal o el estado
> del inventario.
>
> El chatbot debe consultar los datos reales del sistema mediante herramientas y no responder utilizando cifras
> inventadas.
>
> Analiza cómo implementar llamadas a funciones para conectar el modelo de lenguaje con los servicios existentes.

**Iteración:**

> Hay que controlar las preguntas que no pertenezcan al dominio empresarial del ERP.
>
> Si el usuario pregunta algo que no puede responderse utilizando los datos o herramientas disponibles, el chatbot debe
> reconocer que no tiene información suficiente.
>
> También necesitamos un mecanismo alternativo que permita responder consultas básicas cuando el proveedor de IA no esté
> disponible.

**Decisión del desarrollador:** se implementó el chatbot con herramientas de consulta, enrutamiento de intenciones como
alternativa y reglas explícitas para evitar respuestas sin respaldo.

**Resultado:** interfaz conversacional conectada con la lógica empresarial.

### Etapa 11. Selección del proveedor de lenguaje e integración con Gemini

**Objetivo:** integrar un proveedor de lenguaje sin acoplar todo el sistema a una única API.

**Prompt inicial:**

> Tenemos una estructura funcional para el chatbot y los agentes. Ahora necesitamos integrar el proveedor de lenguaje.
>
> Quiero evaluar cómo incorporar Gemini manteniendo el funcionamiento independiente de los servicios de negocio y las
> herramientas.
>
> La integración debería permitir llamadas a funciones y mantener un contrato común para el motor de lenguaje.
>
> Evita que el código de los agentes dependa directamente de las particularidades de Gemini.

**Iteración:**

> Quiero que el proveedor pueda cambiarse mediante una variable de entorno.
>
> Si utilizamos Gemini o Claude, los servicios del chatbot y los agentes deberían seguir utilizando el mismo contrato.
>
> También necesitamos controlar errores de conexión, límites de solicitudes y disponibilidad del modelo.
>
> Si el proveedor falla, el sistema debe poder continuar mediante el modo determinista.

**Decisión del desarrollador:** se incorporó Gemini mediante una implementación específica del contrato
`ToolCallingLLM`, una fábrica de proveedores y configuración mediante variables de entorno (`LLM_PROVIDER`,
`GOOGLE_API_KEY`, `LLM_MODEL`).

**Resultado:** integración desacoplada del proveedor de lenguaje.

### Etapa 12. Desarrollo del frontend e integración de módulos

**Objetivo:** conectar las funcionalidades implementadas con una interfaz de usuario coherente.

**Prompt inicial:**

> Necesitamos comenzar a integrar los módulos en el frontend.
>
> Quiero una interfaz para gestionar productos, clientes, proveedores, inventario, ventas y órdenes de compra.
>
> También debe existir un dashboard gerencial y apartados específicos para interactuar con el chatbot y ejecutar los
> agentes.
>
> Mantén una organización modular del JavaScript y utiliza los endpoints existentes de la API.

**Iteración:**

> Revisa los estados de carga, los mensajes de error y la navegación entre vistas.
>
> Los mensajes deben ser comprensibles para un usuario empresarial y estar en español.
>
> Comprueba también que los formularios no permanezcan abiertos al cambiar de sección y que las operaciones reflejen
> correctamente los cambios realizados en el backend.

**Decisión del desarrollador:** se integró una SPA con módulos de gestión, dashboard, agentes, chatbot y bitácora,
conectada mediante solicitudes HTTP a FastAPI.

**Resultado:** interfaz funcional del ERP.

### Etapa 13. Pruebas, detección de errores y correcciones

**Objetivo:** comprobar el funcionamiento real del sistema e identificar errores que no eran evidentes durante la
implementación.

Esta etapa fue especialmente importante porque permitió contrastar las propuestas generadas durante el desarrollo con el
comportamiento efectivo de la aplicación.

**Prompt de revisión:**

> Ahora necesitamos revisar el proyecto como un sistema integrado.
>
> No quiero que te limites a comprobar si el código parece correcto. Necesito identificar posibles errores de lógica,
> inconsistencias entre módulos y situaciones límite.
>
> Revisa especialmente los cálculos de inventario, las recomendaciones de los agentes, las consultas del chatbot y las
> validaciones de los endpoints.
>
> Propón pruebas que permitan reproducir los problemas y comprobar que las correcciones realmente funcionan.

**Iteraciones representativas:**

1. **Inconsistencia en el costo de reposición**
   > Al revisar las propuestas de reposición, he detectado que el costo estimado siempre aparece en cero. Analiza de
   > dónde debería obtenerse el costo unitario y revisa el cálculo para que la estimación refleje el valor real de los
   > productos.

2. **Contradicción entre recomendaciones comerciales y de inventario**
   > He encontrado un caso donde un producto de baja rotación aparece como producto en alza y termina recibiendo
   > recomendaciones contradictorias. Revisa los criterios de selección del agente comercial y las condiciones del
   > handoff para evitar que estos productos se trasladen al agente de inventario.

3. **Problemas de búsqueda de productos**
   > Al probar el chatbot, una consulta como «precio del café» no encuentra correctamente el producto «Café molido».
   > Revisa la normalización del texto, el tratamiento de tildes y la extracción de términos de las consultas.

4. **Fechas inconsistentes en los datos de demostración**
   > Durante las pruebas he observado registros de ventas con fechas posteriores al momento actual. Revisa el generador
   > de datos y asegúrate de que las operaciones de demostración no se ubiquen en el futuro.

5. **Priorización de productos**
   > Necesitamos comprobar que el porcentaje adicional por tendencia no altere los criterios de gravedad del inventario.
   > Un producto agotado debe conservar prioridad sobre uno que simplemente está por debajo del mínimo. Revisa el
   > criterio de ordenamiento y prepara una prueba automatizada.

6. **Validación de periodos del dashboard**
   > He detectado que cuando la fecha inicial es posterior a la fecha final, la API devuelve un error interno. Revisa
   > las validaciones de entrada y transforma este caso en un error de validación controlado, con un mensaje
   > comprensible.

7. **Problemas en la interfaz**
   > Durante el recorrido automatizado se ha observado que un modal permanece abierto al cambiar de vista. Revisa el
   > comportamiento del enrutador del frontend y asegúrate de que los elementos temporales se cierren al navegar.

**Decisión del desarrollador:** los errores se reprodujeron, se analizaron y se corrigieron mediante cambios en las
reglas de negocio, servicios, validaciones y componentes de interfaz. No se consideraron válidas las correcciones
únicamente por haber sido propuestas por la IA: se verificaron mediante ejecución y pruebas.

**Resultado:** correcciones de inconsistencias funcionales y ampliación de la cobertura de pruebas.

### Etapa 14. Validación final, evidencias y documentación

**Objetivo:** comprobar el funcionamiento global y preparar las evidencias del trabajo.

**Prompt inicial:**

> El desarrollo funcional está prácticamente terminado. Ahora necesitamos realizar una revisión global antes de darlo
> por finalizado.
>
> Revisa que la documentación corresponda con la estructura real del proyecto, que los módulos estén conectados y que
> las instrucciones de instalación sean reproducibles.
>
> Necesito comprobar los procesos de venta, inventario, abastecimiento, dashboard, chatbot y agentes.
>
> También quiero identificar qué limitaciones tiene el prototipo y qué aspectos serían necesarios para llevarlo a un
> entorno productivo.

**Iteración:**

> Necesito organizar las evidencias de manera que permitan demostrar el funcionamiento de la aplicación.
>
> Revisa cómo automatizar recorridos con Playwright, generar capturas de las principales funcionalidades y ejecutar la
> suite de pruebas con pytest.
>
> Las evidencias deben corresponder a resultados reales de la aplicación.

**Decisión del desarrollador:** se consolidó la documentación, se preparó la ejecución reproducible y se incorporaron
herramientas para generar evidencias del funcionamiento. El proyecto documenta 64 pruebas automatizadas y un proceso
de captura de evidencias mediante Playwright.

**Resultado:** versión integrada y documentada de MercaRío ERP.

## 4. Incidencias encontradas durante la revisión

Los siguientes problemas quedaron identificados durante las pruebas y revisiones del proyecto:

| Problema identificado | Corrección documentada |
|---|---|
| El costo estimado de reposición siempre era cero. | Se incorporó el costo unitario al cálculo del riesgo de inventario. |
| Productos de baja rotación aparecían como productos en alza. | Se modificaron los criterios de selección y *handoff* del agente comercial. |
| El chatbot no encontraba correctamente algunos productos con tildes. | Se normalizó el texto de búsqueda y se corrigió la expresión regular. |
| Caracteres de control afectaban una expresión regular. | Se reescribió la expresión y se verificó con casos de prueba. |
| El generador producía ventas con fechas futuras. | Se ajustó la generación de fechas. |
| La tendencia podía alterar la prioridad de productos agotados. | Se estableció un ordenamiento por severidad y puntuación. |
| Los periodos invertidos generaban errores internos. | Se incorporó validación y respuesta HTTP 422. |
| Un modal permanecía abierto al navegar. | Se ajustó el comportamiento del enrutador. |
| Un valor esperado de una prueba KPI estaba mal calculado. | Se corrigió el cálculo esperado mediante una comprobación explícita. |
| El modelo de Gemini configurado inicialmente no estaba disponible para nuevas cuentas. | Se actualizó el modelo predeterminado y se mantuvo la configuración por entorno. |
| Se agotaba la cuota diaria gratuita de solicitudes de Gemini. | Se cambió el modelo predeterminado a `gemini-3.5-flash-lite` (cuota independiente); mientras tanto, el modo determinista mantiene el servicio. |
| Algunos errores temporales del proveedor interrumpían ejecuciones. | Se incorporaron reintentos ante errores 500 y 503. |
| El visor mostraba incorrectamente algunas fórmulas y separadores. | Se ajustaron las instrucciones de salida y el soporte del visor Markdown. |
| El chatbot respondía preguntas ajenas al dominio del ERP. | Se reforzaron las reglas para declarar la falta de información. |

## 5. Prompts de sistema utilizados dentro de la aplicación

Además de las instrucciones empleadas durante el desarrollo, el sistema incluye instrucciones permanentes que regulan el
comportamiento de sus componentes inteligentes.

### Chatbot

Archivo: `backend/app/ai/chatbot/service.py` (`SYSTEM_PROMPT`).

El prompt del chatbot establece criterios como:

- Consultar herramientas del ERP para responder preguntas empresariales.
- No inventar cifras ni información.
- Reconocer explícitamente cuando no existe información suficiente ("No tengo información suficiente en el sistema para
  responder esa pregunta.").
- Mantener respuestas concisas.
- Identificar las recomendaciones que requieren validación humana.
- Evitar responder como si tuviera acceso a información que no ha consultado.

### Agentes

Archivos principales:

- `backend/app/ai/agents/base.py` (`COMMON_RULES` y `system_prompt()`).
- Implementaciones específicas de cada agente (`inventory_agent.py`, `commercial_agent.py`, `orchestrator.py`).

Las instrucciones comunes definen las restricciones y el comportamiento general. Cada agente incorpora además una
descripción de sus responsabilidades, criterios de análisis y herramientas disponibles.

El agente de inventario se orienta a la identificación de riesgos de abastecimiento. El agente comercial analiza
tendencias y comportamiento de ventas.

La coordinación se realiza mediante un mecanismo de *handoff* que permite compartir hallazgos sin eliminar las
responsabilidades individuales de cada agente.

## 6. Control humano y responsabilidad sobre los resultados

Durante el desarrollo se mantuvo una distinción entre las propuestas de la IA y las decisiones definitivas del proyecto.

El proceso de trabajo siguió estos criterios:

1. El desarrollador definía el problema o la funcionalidad que necesitaba implementar.
2. La herramienta de IA proponía una solución técnica o una alternativa.
3. El desarrollador revisaba la propuesta y solicitaba ajustes cuando era necesario.
4. El código se incorporaba al proyecto después de evaluar su coherencia con la arquitectura.
5. Se ejecutaba la aplicación o las pruebas correspondientes.
6. Los resultados incorrectos se utilizaban para identificar nuevas tareas de corrección.
7. Las funcionalidades se consideraban terminadas después de su verificación.

La IA no tenía responsabilidad sobre la definición del problema, los requisitos académicos ni la aceptación de los
resultados.

## 7. Evaluación crítica del uso de inteligencia artificial

La utilización de herramientas de IA facilitó determinadas tareas de programación y permitió explorar soluciones
técnicas con mayor rapidez. Sin embargo, también se evidenciaron limitaciones importantes.

En diferentes momentos fue necesario corregir propuestas que presentaban errores de lógica, problemas de integración o
comportamientos que no coincidían con las reglas de negocio.

Uno de los aprendizajes más importantes fue que generar código no equivale a desarrollar una solución correcta. Una
implementación puede parecer coherente y, aun así, presentar errores cuando se ejecuta con datos reales de prueba o
cuando interactúa con otros módulos.

También fue necesario revisar las respuestas del modelo de lenguaje, controlar las llamadas a herramientas y establecer
mecanismos alternativos para evitar que la disponibilidad de un proveedor externo condicionara el funcionamiento
completo del ERP.

Por tanto, el uso de IA se mantuvo como una herramienta de apoyo dentro de un proceso de ingeniería dirigido y
supervisado por el desarrollador.

## 8. Conclusión

El desarrollo de MercaRío ERP fue un proceso incremental en el que las decisiones de diseño, la implementación de
funcionalidades y la validación técnica se abordaron de manera progresiva.

La inteligencia artificial contribuyó a acelerar tareas de programación, análisis y documentación, pero su
participación no sustituyó la comprensión del problema ni la revisión técnica.

La selección de tecnologías, la definición del modelo de datos, las reglas de negocio, los criterios de los agentes y la
aceptación de las funcionalidades fueron decisiones que requirieron intervención directa del desarrollador.

Las incidencias encontradas durante las pruebas también permitieron comprobar la importancia de mantener un proceso de
revisión independiente de las respuestas generadas por la IA.

En definitiva, MercaRío ERP representa un desarrollo asistido por inteligencia artificial en el que la herramienta
facilitó el trabajo técnico, mientras que la dirección, el criterio, la integración y la validación del sistema
permanecieron bajo responsabilidad humana.
