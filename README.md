# CLAUDIA

**C**anopy **L**ayer **A**nalysis **U**sing **D**ual-season **I**magery and **A**mplitude.

"Amplitud" en los dos sentidos: la subida de verdor de secas a lluvias, que separa perenne de caducifolio, y la amplitud de retrodispersión del radar.

Plugin de QGIS (3.28 o superior) para localizar arbolado perenne y caducifolio con Sentinel-2, usando Sentinel-1 y un mapa de altura de dosel para separar los caducifolios del pasto. Versión 0.4.0, experimental. Interfaz en español e inglés. Sin dependencias extra (solo GDAL y numpy, que ya trae QGIS).

Autores: Daniel Ibarra-Marinas, Alejandro Fenollar-Rueda, Saida Lucero Contreras Mata, María Cristina Nicolás Rodríguez y Jailene Marlen Jaramillo Pérez. Facultad de Ingeniería y Ciencias, Universidad Autónoma de Tamaulipas.

## Instalar

QGIS → Complementos → Administrar e instalar → Instalar a partir de ZIP → `claudia_v0.1.0.zip`. Sale en su propia barra de herramientas, en Complementos → CLAUDIA y en Ráster → CLAUDIA.

## Pestañas

| Pestaña | Apartados | Qué hace |
|---|---|---|
| (portada, sin nombre) | | Créditos: es lo primero que se ve al abrir |
| Inicio | | Instrucciones, idioma |
| 1 · Imágenes | 1 Zona *, 2 Ventanas y fuente *, 3 Índices y salida * | Busca Sentinel-2 L2A en dos ventanas, descarta pasadas nubladas, hace compuestos de mediana |
| 2 · Perennes | 1 Datos *, 2 Regla, 3 Coníferas | Verde en secas y en lluvias; coníferas candidatas con NIR bajo, altitud y marca de umbría |
| 3 · Caducifolios | 1 Datos *, 2 Radar Sentinel-1, 3 Altura de dosel, 4 Regla | Verde solo en lluvias, confirmado como leñoso con radar y altura; alto / bajo con la altura |
| 4 · Informe | 1 Datos *, 2 Salida * | PDF con índice paginado, mapas, tablas e histogramas; tablas en .xlsx y/o GeoPackage; superficies por grupo (municipio, parcela...) |

## Ventanas por defecto (Tamaulipas)

| Ventana | Fechas | Lógica |
|---|---|---|
| Secas | 15 de marzo a 15 de mayo | Caducifolios, matorral y pasto parados; lo perenne sigue verde |
| Lluvias | 25 de septiembre a 10 de noviembre | Todo verde |

Son una propuesta para revisar con conocimiento de la zona. Para otro clima se cambian a mano.

## Índices

Todos en la malla común de 10 m (UTM de la zona). B8A y B11 son de 20 m y se pasan a 10 m con bilineal, así que NDMI y BSI tienen en realidad 20 m.

| Índice | Fórmula (B = B02, R = B04, N = B08) |
|---|---|
| OSAVI | (N − R) / (N + R + 0,16) |
| MSAVI2 | (2N + 1 − √((2N + 1)² − 8(N − R))) / 2 |
| EVI2 | 2,5 (N − R) / (N + 2,4R + 1) |
| EVI | 2,5 (N − R) / (N + 6R − 7,5B + 1) |
| SAVI | 1,5 (N − R) / (N + R + 0,5) |
| NDVI | (N − R) / (N + R) |
| NDMI | (B8A − B11) / (B8A + B11) |
| NIR | B08 (reflectancia), para coníferas |
| BSI | ((B11 + R) − (N + B)) / ((B11 + R) + (N + B)) |

Compuesto: mediana por píxel de las pasadas despejadas (SCL 4 y 5). Se guarda también `n_obs_<ventana>.tif` con el número de fechas despejadas por píxel.

## Reglas

- **Perenne**: verdor ≥ umbral en las dos ventanas; opcional NDMI de secas ≥ umbral; opcional BSI de secas < umbral (máscara de suelo).
- **Estacional**: verdor de lluvias ≥ umbral, subida de secas a lluvias ≥ umbral, y no perenne.
- **Caducifolio leñoso candidato**: estacional, con VH de secas ≥ umbral (si se usa radar) y altura media ≥ umbral (si se usa altura).
- **Conífera candidata**: perenne con NIR de secas < umbral (0,27 de partida) y, opcional, altitud ≥ umbral (800 m de partida). Si la ladera está en sombra (iluminación relativa < 0,75 con el sol hacia las 10:30 en mitad de la ventana de secas), sale como **conífera dudosa**.
- **Alto / bajo**: con la altura de dosel, perenne de hoja ancha y caducifolio leñoso se separan en alto y bajo (6 m de partida). Bajo no quiere decir cultivo.
- **Dudoso**: menos de 2 fechas despejadas (ajustable) en alguna ventana. Tapa la clase en los mapas; las métricas no se tocan.

Modos de umbral: manuales, automáticos (Otsu, un umbral por variable sobre el histograma de la zona) o solo métricas. **Los umbrales de fábrica no están calibrados.**

## Informe (pestaña 4)

PDF A4 con índice y número de página: resumen, zona, datos usados, método (con los umbrales que se usaron de verdad), resultados (mapas, superficies, barras, superficies por grupo, histogramas con los umbrales), calidad de los datos, limitaciones y avisos del cálculo, cómo citar y anexos (escenas, parámetros, glosario). Usa el último mapa de perennes y el último de arbolado de la carpeta. El fondo de OpenStreetMap es opcional y necesita internet.

El libro .xlsx (y el GeoPackage, si se pide) tiene las hojas `escenas`, `escenas_s1`, `superficies`, `superficies_grupo`, `umbrales` y `parametros`. Se escriben con GDAL, sin instalar nada.

## Datos externos

- **Sentinel-2 L2A**: Earth Search (Element 84, AWS), sin cuenta; o Copernicus Data Space con claves S3.
- **Sentinel-1 RTC**: Microsoft Planetary Computer, colección `sentinel-1-rtc`. Necesita una clave de suscripción de Planetary Computer (la colección está marcada como de cuenta obligatoria). El plugin pide el token SAS con la cabecera `Ocp-Apim-Subscription-Key`. VH se compone como mediana en lineal y se pasa a dB.
- **DEM**: Copernicus DEM GLO-30, bucket público `copernicus-dem-30m` de AWS, sin cuenta. Es un modelo de superficie (incluye la vegetación). Se usa para la altitud mínima de coníferas y para la marca de umbría.
- **Altura de dosel**: WRI y Meta, High Resolution Canopy Height Maps v1, bucket público `dataforgood-fb-data` (sin cuenta), teselas por quadkey de nivel 9. En la malla de 10 m se usa la media de los píxeles de 1 m.

## Salida (carpeta de trabajo)

```
malla.json            malla común (no cambiar de zona en la misma carpeta)
escenas.csv           todas las pasadas y el motivo de cada descarte
parametros.json       ajustes de cada paso (nunca la clave de Planetary Computer)
s2/                   por pasada, una carpeta S2_<fecha>_<satélite>/ con una banda por fichero y un S2_<...>.vrt que las apila (DN, con scale/offset)
s1/                   VH lineal por escena
compuestos/           <ÍNDICE>_seca.tif, <ÍNDICE>_lluvias.tif, n_obs_*, VH_dB_seca.tif, altura_dosel_m.tif, dem_m.tif
resultados/           perennes_<modo>.tif, arbolado_<modo>.tif y métricas, con su estilo .qml
informe/              informe_claudia.pdf, informe_claudia.xlsx, informe_claudia_tablas.gpkg
```

## Zonas grandes

Todo se procesa por franjas de filas: las descargas van directas a disco y los compuestos, las clasificaciones, Otsu (sobre una muestra aleatoria de toda la zona) y el informe leen la malla por trozos. La memoria no crece con la zona; el disco sí. Cada pasada de Sentinel-2 ocupa del orden de 0,06 GB por cada 1.000 km² (6 bandas, comprimidas). Los rásters grandes llevan pirámides para que QGIS los dibuje rápido.

Probado con una zona sintética de 2.400 km² (24 millones de píxeles): mismos resultados con franjas pequeñas que grandes, y memoria acotada (el máximo lo marca la caché de GDAL). No probado todavía con un estado entero.

## Limitaciones

- A 10 m un píxel mezcla copa y suelo. Los árboles sueltos se ven mal, y la altura media de un píxel con un árbol aislado sale baja.
- Caña, sorgo de riego y olivo regado pueden salir como perennes.
- Con dos fechas, un caducifolio y un pastizal se parecen mucho. Sin radar ni altura, lo estacional queda como "sin confirmar".
- El mapa de altura es de una sola época (sobre todo 2018 a 2020) y su error medio declarado ronda los 2,8 m.
- Las coníferas son la regla más floja: una umbría con frondosas puede salir como conífera aunque se marque la sombra.
- Sin datos de campo no se conoce la exactitud.

En la pestaña 1, **Probar conexión** comprueba las cuatro fuentes antes de una descarga larga.

## Comprobado

- Núcleo probado con datos sintéticos (escenas, radar y altura simulados): descarta la pasada nublada, los compuestos dan los valores esperados y el mapa combinado coincide con la verdad simulada en más del 99 %.
- Ventana probada en QGIS 3.34 (Linux, sin pantalla): las cinco pestañas se abren, el paso 1 corre como tarea en segundo plano y encadena el paso 2, y las capas se cargan con su estilo.
- **No probado contra los servidores reales** (Earth Search, Planetary Computer, bucket de Meta): hay que hacer una primera prueba con una zona pequeña.

## Licencia

GPL v2 o posterior (ver `LICENSE`).
