# Variantes del punto 3 (tercera ronda)

Cada archivo es `atlas/reglas_sesgo.yaml` v9 con un solo cambio en el bloque `casos`. En todos, también en `actual.yaml`, el sesgo bajista está permitido (mínimo 2) solo para poder verlo en el desglose; el alcista no depende de eso.

Para repetir una pasada (solo el periodo de ajuste):

```bash
ATLAS_REGLAS=docs/resultados/ronda3_variantes/sin_caducidad.yaml atlas probar --hasta 2019-12-31
```

Resultados: `../ronda3_ajuste_2012_2019_variantes_cot.json`. No son reglas registradas: `atlas reglas` las marca como `cambiadas_sin_subir_version`, que es lo correcto.
