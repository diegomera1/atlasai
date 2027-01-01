# AtlasAI · guía de estudio

## Problema y recorrido

La empresa ficticia tiene documentos útiles, excepciones y contenido que un lector normal no puede consultar. Una respuesta solo es revisable si conserva su fuente y versión. El objetivo es saber cuándo recuperar, cuándo abstenerse y quién puede actuar.

1. Lee `atlas/content.py`. Explica por qué la normalización y las posiciones de caracteres se calculan sobre el mismo texto. Busca una prueba con dos frases idénticas.
2. En `atlas/catalog.py` sigue una actualización. El documento conserva su clave, pero cambia la revisión. Intenta abrir la cita anterior. Compara el permiso que se aplica al descargar y el que se aplica antes de recuperar.
3. Revisa `atlas/retrieval.py` y `atlas/providers.py`. Explica BM25, producto escalar sobre vectores unitarios y el peso de la coincidencia léxica. Una puntuación de ranking no es una probabilidad.
4. En `atlas/engine.py` dibuja el camino de una respuesta. Identifica qué devuelve Qwen, qué valida el servidor y por qué se conserva una reserva de tokens ante una respuesta incierta.
5. Compara `eval/initial.json` con `eval/reference.json`. En la primera ejecución todas las citas mostradas existían, pero dos no respondían la pregunta. Reproduce Q09 y Q24 y explica el fallo.
6. Abre `atlas/tools.py`, `atlas/client.py` y `tests/test_mcp.py`. Separa lo que puede pedir el cliente de lo que puede aprobar una persona.

## Un fallo para explicar en una entrevista

Abre M03-es en los dos informes del observatorio. La hora de apertura de la trampilla del techo era literal. La pregunta se refería a la entrada sur. Explica por qué recuperar el documento correcto y verificar la cita no bastaban. Sigue la pregunta desde `atlas/providers.py` hasta `atlas/measures.py` y `atlas/engine.py`. El segundo paso del modelo compara el sujeto preguntado con el documentado. El servidor verifica que la hora y el lugar solicitado compartan una frase. Ante una discrepancia devuelve una abstención y conserva la traza.

Después, cambia una hora del miércoles al viernes en un ejemplo temporal y comprueba los dos idiomas. Prueba una excepción expresada en otra frase. Explica el costo de rechazar una respuesta válida y cómo distinguir ese caso de una caída del servidor. Describe los 146 casos como pruebas de regresión reutilizadas y conserva por separado la primera ejecución de cualquier conjunto nuevo.

## Ejercicios personales

- Crea seis preguntas nuevas antes de cambiar el sistema. Guarda la referencia, documento y sección, o indica que falta evidencia. Registra las respuestas incluso si fallan.
- Añade un caso en que una política cambia de versión después de que otro usuario crea la propuesta. Comprueba que la decisión obsoleta falla sin alterar el documento.
- Calcula Recall@1 y Recall@5 a mano sobre tres casos. Cambia un peso de la mezcla y explica qué se pierde cuando una pregunta en español tiene pocas palabras en común con el documento inglés.
- Desconecta el servidor de inferencia durante una prueba aislada. Comprueba que no se muestra una respuesta inventada, y distingue un fallo del proveedor de un resultado sin evidencia.

## Preguntas para entrevista

| Pregunta | Explicación que debes preparar |
| --- | --- |
| Why avoid relying on the LLM to decide access? | La autorización se aplica en código antes de recuperar y al abrir la cita. El modelo recibe únicamente fragmentos elegibles. |
| Why can a real citation still be wrong? | La literalidad y la pertinencia son propiedades distintas. Un importe auténtico puede pertenecer a otra política. |
| Is this a general chat model? | La aplicación usa RAG extractivo con salida estructurada, limitado a un pasaje. La decisión adicional usa el mismo modelo. |
| Why not rely on a perfect score? | El conjunto es pequeño y sintético. Treinta preguntas guiaron los ajustes. Doce adicionales se probaron aparte, sobre el mismo manual. |
| What would change at scale? | Índice especializado con filtros de acceso, aislamiento real, ingestión en segundo plano, observabilidad de costos y evaluación independiente por idioma y tipo de consulta. |

**Ensayo.** “The first run returned thirteen exact quotations, but only eleven were relevant. I can show which two cases failed, what the support check does, and how the application prevents the model from approving a request.”

La frase es para practicar. Registra lo que implementes y revises personalmente en [el seguimiento de IA](AI-ASSISTANCE.md).

## Diagnóstico bilingüe posterior

Compara las versiones de B08-es en Evaluations. El fragmento correcto era el cuarto. Revisa B14-es y B16-es. En cada una hay una frase literal que no contiene el dato pedido. Comprueba qué afirmación se puede sostener y cuál debe quedar sin respuesta.

La [comparación de siete variantes](adr/003-candidates.md) usa los datos del manual. Explica por qué la variante con 30 de 32 aciertos no fue la elegida. Contrasta las 24 comprobaciones de la imprenta con las 12 preguntas subyacentes. Las respuestas en dos idiomas no son muestras independientes de una empresa real.
