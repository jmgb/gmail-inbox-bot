# TASKS — gmail-inbox-bot

## Pendiente de desplegar: destinos `*_sin_confirmar` (24 dic 2026)

El umbral del 3 oct degradaba spam y newsletters dudosos a categorías sin `routing`: 666 correos
cayeron en `PENDIENTE GESTIONAR`. Corregido en `90463fa` y, desde entonces, un buzón sin esos
destinos para el arranque.

- [ ] Aprobar y aplicar la promoción con la configuración `1afb069a…` (ya copiada en el VPS, sin
  activar). **Cierre:** los correos nuevos de esas dos categorías ya no salen como `PENDIENTE GESTIONAR`:
  ```sql
  SELECT created_at, mailbox, category, action FROM email_metrics
  WHERE category LIKE '%sin_confirmar' ORDER BY created_at DESC LIMIT 20;
  ```

El 24 dic se reetiquetaron los 180 que seguían en el inbox (68 a `Spam IA`, 112 a `REVISAR IA`); 3 de
spam con estrella se dejaron. Registro con las etiquetas previas, para revertir:
`logs/retro_sin_confirmar_2026-12-24.jsonl` (solo en local, no versionado).

## Recalibrar `CONFIDENCE_FLOORS` para adoptar `jev-1.16.0` (P3, 23 dic 2026)

El clasificador está fijado en `jev-1.14.0`. Con 257 correos recientes, la 1.16.0 cambió 68 categorías
(ruido: 14), mandó 8-9 a la papelera en vez de 5 (uno, del formulario de presupuestor.com) y subió
`spam_sin_confirmar` de 14-15 a 27-28. La 1.14.0 no tiene retirada anunciada; no corre prisa.

- [ ] Etiquetar una muestra de correos dudosos, elegir umbrales con la 1.16.0 y cambiar la versión en
  `jev_classifier.py`. **Cierre:** ningún correo legítimo en `spam` en la muestra, o decisión de seguir en 1.14.0.

Usar correos recientes. Las 59 discrepancias Jev/LLM de septiembre (de 286 comparadas, 26 en la
frontera `spam`/`newsletters`) son de una versión anterior y ya no crecen: solo sirven de apoyo.

## Cerradas el 24 dic 2026

Detalle en [`docs/archive/TASKS_2026-12.md`](docs/archive/TASKS_2026-12.md).

- Revisión de `facturas`: 13 de 62 por debajo de 0.8, ninguna parecía pedir acción.
- Umbral de confianza por categoría. Caer al LLM con confianza baja quedó descartado.
- `jev_error`: 4 en total, ninguno desde el 30 oct. El dashboard los sigue contando.
- Respuestas automáticas con plantilla: retiradas.

## Mantenimiento periódico

- [ ] **Rotar secretos de alto impacto cada 90 días (próxima: 2027-02-03).** Alcance en este repo: Supabase, refresh tokens OAuth. El resto, una vez al año o tras un incidente. Al terminar, mover la fecha 90 días. Excepción: un secreto expuesto en un sitio público o a terceros (repo, Sentry, email, servicio externo) o invalidado se rota en el momento; una aparición en la transcripción local de una sesión espera al calendario.
