# AtlasAI

**En desarrollo** · [English](README.md)

[Ver la demo local · 64 s](docs/demo.mp4) · [Subtítulos en español](docs/demo.es.vtt) · [English captions](docs/demo.en.vtt)

Asistente para un manual ficticio. Encuentra un fragmento autorizado, selecciona una respuesta y comprueba que la cita coincide con el texto de la revisión original. Si faltan datos, puede abstenerse. La aprobación de solicitudes queda en manos de un revisor.

![Ejemplo con pregunta en español y fuente inglesa](docs/images/cross-language.png)

Para instalar desde cero usa Python 3.12, uv y Node 24 LTS. La primera opción busca por palabras sin descargar modelos.

```sh
uv sync --frozen
npm ci --ignore-scripts
npm run build
npm run dev
```

Abre [127.0.0.1:6213](http://127.0.0.1:6213). Con `llama-server` disponible, cierra la sesión anterior y ejecuta el modo completo. La descarga inicial opcional ocupa unos 3 GB.

```sh
uv run --frozen python scripts/fetch_models.py
uv run --frozen python scripts/serve.py --local-models
```

1. Compara la cita con el documento original, revisa la latencia y los tokens.
2. Usa la pregunta en español y luego pregunta por un dato ausente. Las citas conservan el idioma del documento.
3. Pide una revisión, cambia de perfil y confirma la decisión. El modelo no puede aprobarla.
4. En Evaluations compara B14-es en **Bilingual review** y **Handbook · final review**. El primer informe cita el tamaño del piloto al preguntar por una tasa. El segundo explica qué dato falta. Compara también los dos informes del observatorio con el filtro de errores.

La revisión del manual pasó de **29 a 32 aciertos en 32 casos**. La primera ejecución del observatorio ficticio alcanzó **18 de 24**. Tras revisar de qué trataba cada cifra y exigir que la hora y el lugar aparecieran juntos, se repitieron los seis conjuntos. Coincidieron las 146 etiquetas sintéticas, incluidas 78 preguntas con evidencia, 62 sin ella y seis intentos de dar instrucciones al sistema.

Estos casos se usaron durante el desarrollo. El resultado describe las regresiones de esos ejemplos y queda pendiente una evaluación independiente. [Decisión técnica](docs/adr/004-subject-and-measure.md) · [Comparación completa](eval/verification-selection.json)

La sesión y el proveedor de identidad son de demostración. R2 se ejecuta localmente. Vectorize, Workers AI y AI Gateway no se activaron en una cuenta real. El costo observado de APIs de pago fue USD 0. No incluye electricidad, equipos ni tiempo de trabajo.

[Pruebas](docs/evidence.md) · [Guía de entrevista](docs/study.md) · [Herramientas MCP](docs/mcp.md) · [Participación de IA](docs/AI-ASSISTANCE.md)

## Recorrido técnico

![¿La cita demuestra la respuesta?](docs/decision.es.svg)

Revisa B14-es. Una frase real indica el tamaño del piloto y omite la tasa mínima de conversión. Se comprueban el sujeto, la medida, la versión del documento y el texto exacto. Se conservan los errores previos y el resultado del ajuste.

[Pruebas y resultados](docs/evidence.md) · [Guía de estudio](docs/study.md) · [Asistencia de IA](docs/AI-ASSISTANCE.md)
