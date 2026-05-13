# Guia de Produccion para Principiantes

Esta guia es para personas que no tienen experiencia tecnica y necesitan seguir el proceso de produccion sin perderse.

Si algo no te queda claro, no improvises: detente y pide ayuda a una persona responsable del despliegue.

## Antes de empezar

- No hagas cambios en produccion sin autorizacion.
- Trabaja primero en staging.
- Ten a mano a una persona tecnica de apoyo.
- Si usas Windows, abre una terminal de PowerShell en la carpeta del repositorio.

## Como leer las fases

Cada fase tiene tres partes:

1. Que se busca.
2. Que hay que comprobar.
3. Cuando parar y pedir ayuda.

Los comandos exactos, si los necesitas, estan en [PRODUCTION_DEPLOYMENT.md](PRODUCTION_DEPLOYMENT.md).

## Fase 0: Probar antes de publicar

Objetivo: confirmar que el sistema funciona en staging antes de tocar produccion.

Haz esto:

- Verifica que la version correcta ya esta en `main`.
- Comprueba que los tests importantes ya pasaron.
- Revisa que Docker y las configuraciones necesarias existan.
- Ejecuta los smoke tests de audio e imagen en staging.
- Confirma que no aparecen errores graves en los logs.

Esto esta bien cuando:

- El sistema responde en `/health`.
- Las pruebas de audio e imagen devuelven una respuesta correcta.
- No aparecen errores de bloqueo, caidas o reinicios.

Para si:

- No sabes que significa algun error.
- El despliegue en staging falla.
- Los tests devuelven errores repetidos.

## Fase 1: Tener un plan para volver atras

Objetivo: saber como deshacer el cambio si algo sale mal.

Haz esto:

- Revisa el plan de rollback antes de desplegar.
- Confirma que sabes volver a la version anterior.
- Asegura que alguien mas tambien conoce el plan.

Esto esta bien cuando:

- Puedes explicar en una frase como volver a la version anterior.
- La version anterior esta identificada.

Para si:

- No puedes decir con claridad como deshacer el despliegue.

## Fase 2: Avisar al equipo

Objetivo: que nadie se entere tarde del despliegue.

Haz esto:

- Escribe un mensaje corto al equipo.
- Indica la fecha, la hora y el alcance.
- Explica quien estara pendiente durante la ventana de despliegue.

Esto esta bien cuando:

- El equipo sabe que habra un cambio.
- Hay una persona responsable para responder dudas.

Para si:

- Nadie confirma que recibio el aviso.

## Fase 3: Publicar en produccion

Objetivo: mover la version validada a produccion con el menor riesgo posible.

Haz esto:

- Despliega solo despues de que staging haya salido bien.
- Usa la ventana de baja carga.
- Comprueba el estado del servicio apenas termine.

Esto esta bien cuando:

- El servicio responde con normalidad.
- No suben los errores de forma anormal.

Para si:

- El estado del servicio cambia a error.
- Aparecen fallos repetidos o el sistema se vuelve lento.

## Fase 4: Vigilar despues del despliegue

Objetivo: detectar problemas rapido mientras la version nueva ya esta en uso.

Haz esto:

- Revisa logs y metricas durante las primeras 24 horas.
- Mira si hay errores, reinicios o latencia alta.
- Mantente disponible para actuar si algo empeora.

Esto esta bien cuando:

- Los errores se mantienen bajos.
- Las respuestas siguen siendo rapidas.

Para si:

- Los errores suben mucho.
- El sistema deja de responder con normalidad.

## Fase 5: Cerrar el proceso

Objetivo: dejar constancia de que el despliegue termino bien.

Haz esto:

- Confirma que no hubo incidentes durante el periodo de observacion.
- Guarda la evidencia de pruebas y metricas.
- Marca la version como lista para uso normal.

Esto esta bien cuando:

- El periodo de observacion termino sin incidentes importantes.
- El equipo responsable da el visto bueno final.

## Regla simple para principiantes

Si no entiendes un paso, no lo completes por tu cuenta.

La ruta correcta es esta:

1. Revisar esta guia.
2. Abrir [PRODUCTION_DEPLOYMENT.md](PRODUCTION_DEPLOYMENT.md) si necesitas los comandos.
3. Pedir ayuda a la persona tecnica responsable.
