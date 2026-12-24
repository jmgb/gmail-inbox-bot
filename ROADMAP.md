# ROADMAP

El plan inicial (portar el bot de Pacto Mundial a Gmail API) está terminado y en producción. Se
conserva en [`docs/archive/ROADMAP_2026-08.md`](docs/archive/ROADMAP_2026-08.md).

- **Qué hace el bot hoy:** [`README.md`](README.md)
- **Reglas de clasificación:** [`docs/CLASSIFICATION_RULES.md`](docs/CLASSIFICATION_RULES.md)
- **Trabajo pendiente:** [`TASKS.md`](TASKS.md)

## A la espera

- Usar esfuerzo `max` en `gpt-6-luna` cuando entra como fallback de Groq, sin cambiar el del modelo
  principal. Depende de que `neutral-llm-gateway` admita esfuerzo por modelo; la 0.21.0 no lo permite.
