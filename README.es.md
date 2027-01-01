# AtlasAI

**En desarrollo** · [English](README.md)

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
4. Compara las ejecuciones de Evaluations. El resultado de 30/30 pertenece al conjunto que orientó los ajustes. El de 12/12 corresponde a una comprobación adicional sobre el mismo manual sintético.

La sesión y el proveedor de identidad son de demostración. R2 se ejecuta localmente. Vectorize, Workers AI y AI Gateway no se activaron en una cuenta real. El costo observado de APIs de pago fue USD 0. No incluye electricidad, equipos ni tiempo de trabajo.

[Pruebas](docs/evidence.md) · [Guía de entrevista](docs/study.md) · [Herramientas MCP](docs/mcp.md) · [Participación de IA](docs/AI-ASSISTANCE.md)
