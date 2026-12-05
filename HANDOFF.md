# HANDOFF — Proyecto Vivienda Colombia (v0.18.1, 05-dic-2026)

Documento para retomar el proyecto en una conversación nueva con Claude. Contiene el contexto, las
decisiones tomadas (y por qué), el estado real, lo que falta y cómo trabajar con el usuario.
Léelo completo antes de proponer cambios. El README tiene el detalle operativo de cada módulo.

**Para arrancar un chat nuevo:** sube `proyecto_vivienda_colombia.zip` + este archivo y pega:
> Retomo el Proyecto Vivienda Colombia. Lee HANDOFF.md completo, descomprime el zip, corre las pruebas
> y dime en 5 líneas el estado. No cambies nada todavía.

El repo público (https://github.com/fjmartinez0/proyecto_vivienda_colombia) refleja la última publicación del
usuario; el zip es la fuente de verdad del código (puede ir adelante del repo hasta que el usuario lo instale y publique).
**El zip es SIEMPRE el proyecto completo** (todo el código, config, web, pruebas y docs), no un parche; solo excluye
`data/`, `logs/`, `.run/` y `__pycache__`, que viven en la Mac del usuario.

**Cómo se arma el zip (Claude):** desde la carpeta padre del proyecto,
`find proyecto_vivienda_colombia -name __pycache__ -prune -o -type f -print | grep -v -e '/data/' -e '/\.run/' | zip -q proyecto_vivienda_colombia.zip -@`
y se envía junto con este HANDOFF.md.

**Mockups:** el usuario quiere ver un mockup HTML antes de cualquier cambio visual. Hay un artifact privado
"Mockup · pestaña Nuevo vs Reventa" (https://claude.ai/artifact/XUAhcjU1PqWy6wnc7ATCAT) con la versión aprobada de
la pestaña. Mejor práctica que funcionó: construir el cambio en `web/index.html`, renderizarlo con datos simulados
(Playwright) y publicar una instantánea estática como mockup; así lo que se aprueba es exactamente el código.

---

## 1. Qué es

Radar de inversión inmobiliaria personal. Compara **proyectos de vivienda nueva** con **vivienda usada
comparable** en zonas específicas, para decidir dónde comprar para arrendar (renta larga o corta).

- **Zonas (v0.8, dibujadas por el usuario en `config/zonas_dibujadas.geojson`):** Bogotá — Chapinero Central (chu,
  Cl. 53–72 Caracas–7ª), Country – Chapinero Norte (lag, Cl. 76–85 Caracas–11), Navarra – San Patricio (nav),
  La Castellana (cas), Pasadena (pas), Morato – Pontevedra – Potosí (mor), Galerías – Chapinero Occidental (teu).
  Floridablanca — Cañaveral – El Bosque (can, redibujada v2; en el dashboard "Bucaramanga").
  v0.8.1: c72 = Quinta Camacho – Calle 72 (Cl. 70–76, Caracas–7ª), armada con los vértices de borde de chu y lag
  (sin hueco ni traslape; hay prueba de no-traslape). Chapinero Alto EXCLUIDO (sector quitado de config.toml).
  v3 (30-oct): + Los Andes (and), El Batán (bat), Santa Bárbara (sba).
  v4 (05-dic): + Usaquén – Sta. Bárbara Oriental (usa), Prado Veraniego – Spring (pra), Cedritos – Los Cedros –
  Contador (ced). Total 15 polígonos.
  cor se retiró. Al oeste de la Caracas no hay zona (p. ej. 64 Estorias, Cra. 15 con Cl. 64B: fuera).
- **Reglas duras:** precio total ≤ $600 M (incluye parqueadero), **con ascensor**.
- **Variables clave:** administración (y admin/m²), estrato, parqueadero (regla flexible), habitaciones, ascensor,
  antigüedad (los edificios viejos suelen prohibir renta corta), área privada vs. construida.
- Uso **personal y con propósitos educativos**. Todo debe ser **gratis** (sin APIs pagas).

## 2. Cómo trabajar con el usuario (Fernando)

- Escribe en **español**, directo, sin relleno. Le gusta un consultor que discute, no que solo asiente.
- **"Hazlo simple, no tan preciso."** Ya pidió dos veces simplificar cuando se sobre-diseñó (polígonos por
  esquinas que tardaban; demasiada precisión geográfica). Preferir lo simple que funciona.
- **Convenciones de la vista (pedidas por él):** todo precio con "$"; cada vez que se diga "real" va
  "(descontado el IPC)"; un precio siempre junto a su área; explicaciones una por línea; selectores como dropdown;
  nada de tasas anuales en Nuevo vs Reventa; mockup antes de construir; no tocar otras pestañas sin pedirlo.
- **No agregar datos a mano** salvo lo que él pida (única excepción hoy: la semilla de Open C60).
- **Modelo de IA:** siempre el más barato (`haiku`). Subir de modelo solo con evidencia medida y por corrida
  (`--modelo sonnet`), nunca cambiando el default.
- **Dirección de agregador:** si es la única que hay, se usa (precisión baja, "pendiente de confirmar") hasta que
  aparezca una oficial.
- **Entorno:** Mac mini, Python de Homebrew, **sin entorno virtual** (`pip --user --break-system-packages`).
  Proyecto en **`/Users/fernandomartinez/personal_projects/proyecto_vivienda_colombia`**.
  Alias en `~/.zshrc`:
  `alias vivienda="PYTHONPATH=/Users/fernandomartinez/personal_projects/proyecto_vivienda_colombia/src python3 -m vivienda"`
- **Claude no puede llegar a los sitios.** El sandbox de Claude no accede a estrenarvivienda.com ni a
  fincaraiz.com.co (allowlist). Flujo de trabajo: Claude edita el código, corre las pruebas con datos
  simulados, entrega un **zip**; el usuario lo instala, corre los comandos y pega la salida.
- **Instalar un zip nuevo sin dejar basura en Descargas** (las carpetas `v064`, `v065` y `noche.txt` que
  aparecieron en Descargas venían de los comandos de instalación anteriores, no del código):
  ```bash
  T=$(mktemp -d) && unzip -q ~/Downloads/proyecto_vivienda_colombia.zip -d "$T" \
    && rsync -a "$T/proyecto_vivienda_colombia/" ~/personal_projects/proyecto_vivienda_colombia/ \
    && rm -rf "$T" ~/Downloads/proyecto_vivienda_colombia.zip
  ```
  `rsync` sin `--delete` no toca `data/`. Los logs de corridas largas van a `logs/` dentro del proyecto
  (ya está en `.gitignore`), no a Descargas: `... > ~/personal_projects/proyecto_vivienda_colombia/logs/AAAA-MM-DD.txt 2>&1`.
  El zip excluye `data/`, `__pycache__` y `.run/`.

## 3. Arquitectura (del blueprint del usuario)

1. **La IA propone; el código decide.** El agente (Claude Code headless) solo escribe JSON en `proposals/`;
   Python valida rangos, evidencia y reglas antes de aplicar.
2. **Evidencia antes que afirmaciones:** cada dato lleva URL fuente; agregadores no cuentan como evidencia oficial.
3. **Historial append-only:** nada se borra, se marca inactivo. Bitácora en `data/checks.jsonl`.
4. **Stack simple:** Python + JSON en archivos + HTML estático (Leaflet). Sin base de datos ni servidor.
5. **Blueprint completo:** corrida diaria con launchd (`vivienda programar`), git + GitHub Pages
   (`vivienda publicar`) y alertas ntfy ya están implementados (v0.10+).

## 4. Estado actual (v0.17.2, 16-nov-2026)

| Módulo | Estado |
|---|---|
| Nuevos: Estrenar Vivienda, 17 sectores (`[estrenar]`) + historial de tipologías + registro `PRY-xxxx` | ✅ |
| Proyectos manuales (`config/proyectos_manuales.toml`, 30) | ✅ lumina-77, la-cite, street-52, distrito-kb, mava-92, heritage-97, torres-del-valle, verona-amarilo, viu-park-home, alma-72, ivin-refugio, ivin-lago, palco, loto-122, edificio-balmes, altus-124, 64-estorias, kobe-50, reserva-26, g95 + (05-dic) kasa-polo, legacy-116, nqs-101, siento34, novara-143, arezzo-124, nidus-95, solara-93, be-122, area106 |
| Correcciones a proyectos de portal (`config/ajustes_proyectos.toml`, v0.14) | ✅ dirección/pin por nombre + `[excluir]` |
| Geocodificación sin IA (cruce de vías en Overpass, una consulta por zona, alias de avenidas) | ✅ |
| Agente `ubicar` (haiku) | ✅ solo si hay proyectos nuevos |
| Usados: Fincaraíz, 29 barrios, + pasada extra de apartaestudios en Bogotá | ✅ |
| Limpieza de muestra: puntos genéricos, unidades de proyecto, duplicados, máx. 2 por edificio | ✅ v0.13.1 |
| Segmentos Estándar (≥ 30 m²) / Micro (18–30 m²) en pestañas separadas | ✅ v0.13 |
| Zonas dibujadas (geojson, 15 polígonos) | ✅ |
| Corrida diaria (`diario`, `programar` → launchd), alertas ntfy `fmz_proyecto_vivienda`, publicación en Pages | ✅ |
| Dashboard publicado | https://fjmartinez0.github.io/proyecto_vivienda_colombia/web/ (repo público fjmartinez0/proyecto_vivienda_colombia) |
| Pestaña Estadísticas (v0.15) | ✅ en el navegador, sin Python nuevo |
| Pestaña Nuevo vs Reventa (v0.17 → v0.17.2: tabla "Proyecto por proyecto", todos los proyectos del mapa) | ✅ automática + semilla Open C60; se llena con las corridas diarias |
| Oportunidades por zona y tamaño + filtro de anuncios imposibles (v0.17) | ✅ |
| Pestaña Detalle Proyecto Nuevo (v0.18: rentabilidad por apartamento, plano + cascada lado a lado) | ✅ 17 unidades con cotización y plano; 6 completas (faltan arriendos) |
| Arriendos reales / ADR medido | ❌ supuestos en `web/index.html` |
| Segunda fuente de usados (Metrocuadrado/Ciencuadras) + dedupe entre portales | ❌ siguiente módulo recomendado |
| Instagram de constructoras | ❌ solo plan (Graph API Business Discovery) |

123 pruebas pasan: `PYTHONPATH=src python3 -m unittest discover -s tests` (los fixtures HTML no se publican en el repo).

## 5. Mapa del código

```
config/config.toml               filtros (precio_max, area_min=30, area_min_micro=18), [agente], [estrenar] 17 sectores,
                                 [fincaraiz] 29 barrios, [diario] (publicar=true, url_dashboard, alertas)
config/zonas_dibujadas.geojson   15 zonas dibujadas por el usuario (mandan sobre zonas.toml): chu c72 lag nav cas pas
                                 mor teu can and bat sba usa pra ced
config/zonas.toml                nombres/metadatos y respaldo de círculos
config/proyectos_manuales.toml   proyectos fuera de portales (lat/lng, precision, seguimiento, tipologías)
config/ajustes_proyectos.toml    correcciones por nombre a proyectos de Estrenar + exclusiones
config/ntfy_tema.txt             tema ntfy (fuera del repo)
config/nuevo_vs_reventa.toml     semilla manual de la pestaña Nuevo vs Reventa (solo Open C60)
config/rentabilidad.toml         unidades cotizadas de Detalle Proyecto Nuevo + supuestos + tarifas de predial
web/planos/                      planos amoblados (JPG 1200 px, q85, fondo blanco); `vivienda plano` los convierte
src/vivienda/pipeline/rentabilidad.py  carga/valida rentabilidad.toml -> dashboard.json["rentabilidad"]; convertir_plano
config/indices.toml              IPC (cargado; línea de referencia y tasas reales de Nuevo vs Reventa)
src/vivienda/cli.py              todos los comandos; _proyectos_al_dia = manuales → sincronizar → ajustes → rezonificar
src/vivienda/ajustes.py          aplica ajustes_proyectos.toml (marca `excluido`, dirección 'manual', lat/lng)
src/vivienda/sources/estrenar/   fetcher, parser (tarjeta = tipología), ficha (dirección, entrega, categorías)
src/vivienda/sources/fincaraiz/  cliente + parser (ascensor, antigüedad, área, publicador)
src/vivienda/sources/manual.py, brochure.py
src/vivienda/pipeline/           historial, proyectos, filtros (segmento), geocodificar, aplicar, brochures,
                                 usados (para_dashboard: rezonifica, segmento, ubicaciones genéricas, unidades de proyecto),
                                 zonas, exportar (construir: seguimiento/fuera_de_zona, segmento por tipología), diario
src/vivienda/pipeline/valorizacion.py  pestaña Nuevo vs Reventa (unidad base, reventas del edificio, entrega,
                                 ①②③, prima automática en Fincaraíz); `vivienda nvr`
src/vivienda/geo.py              asignar_zona (tolerancia 150 m para proyectos), distancia_a_poligono_m, bbox
src/vivienda/geocodificacion.py  cruce de vías (Overpass, 3 servidores), alias (Caracas=Cra 14, Tv 60=Av. Suba…)
src/vivienda/agente.py           Claude Code headless (haiku), solo escribe en proposals/
web/index.html                   dashboard Leaflet (comparables, segmentos, paneles, tabla, supuestos)
scripts/configurar_github.sh     primera configuración del repo/Pages
docs/                            copia saneada que sirve GitHub Pages (la genera `vivienda publicar`)
```

Comandos: `nuevos`, `geocodificar`, `ubicar`, `aplicar`, `direccion`, `brochures`, `brochure`, `usados`, `zonas`,
`diario`, `publicar`, `programar`, `estado`, `exportar`, `web`, `plano`.
Solo `ubicar` y la lectura asistida de brochures consumen Claude (haiku); el resto es Python puro.

## 6. Decisiones clave (no cambiar sin discutir)

**Nuevos (Estrenar Vivienda)**
- Cada tarjeta es una tipología; los proyectos se agrupan por URL. Solo cuentan para "corrida completa" los
  sectores `verificado = true` (los candidatos que den 404 no bloquean).
- **(v0.8) La zona la decide el punto**, también para proyectos: dentro del polígono, o a ≤ 150 m del borde (error de
  ubicación + dibujo; queda nota). Más lejos → "fuera de zonas". El sector del sitio solo desempata traslapes.
- Ubicación: señales A (dirección en página oficial), B (calle OSM en esas coordenadas), C (enlace Maps/Waze).
  alta = 2–3, media = 1, baja = 0. Nunca se reemplaza por una de peor precisión.
- Categoría "Renta Corta" del portal = apto según el portal, con bandera (es mercadeo, no reglamento).
- Área privada: brochure o manual; si no hay, construida × 0,88.

**Usados (Fincaraíz) — lógica heredada del proyecto anterior del usuario (documento maestro)**
- Datos en `__NEXT_DATA__` → `props.pageProps.fetchResult.searchFast {data, paginatorInfo}`.
- Bogotá: `/venta/{ruta}/bogota[/paginaN]?ordenListado=3` (sin tipo; se filtra en código).
  Floridablanca: `/venta/{apartamentos|apartaestudios}/canaveral/floridablanca/floridablanca` (un recorrido por tipo).
- La paginación es segmento de ruta (`/pagina2`); `?pagina=` se ignora en silencio.
- `san-felipe` corto lleva a otro lugar del país → usar `san-felipe/zona-noroccidente`.
- Pausas 3–6 s, pausa larga 15–25 s cada 10 páginas; si dos barrios seguidos dan bloqueo (403/429/captcha), se detiene.
- **Usados de entorno (v0.8):** los anuncios fuera de toda zona se guardan con `zona = null`: no son inventario de
  ninguna zona (no salen en mapa/tabla de usados) pero sí referencia fuera de zona (informativa).
  Sin esto, con zonas ajustadas, Country y Chapinero quedaban sin comparables.
- **La zona la da el punto del anuncio, no el barrio** (la URL de barrio trae vecinos). Zonas traslapadas:
  gana la de menor distancia/radio (si no, el corredor se tragaba a Pasadena).
- Campos: admin = `commonExpenses` (86 % lleno); área privada = `m2apto` (72 %); estrato válido 1–6;
  `isProject` fuera; `to_number` toma el primer bloque numérico ("55 m2" → 55).
- **Pisos del edificio llega en 0 cuando no se sabe** → se trata como sin dato.
- Ascensor (misma regla para comprar y para comparar): campo/amenidad del anuncio > descripción ("sin ascensor"
  gana) > edificio 6+ pisos o apartamento en piso 6+ = *probable* (cuenta como sí). Sin dato = **descartado**.
- Historial `usados.json`: primer/último visto y cada cambio de precio; vigente si se vio en los últimos 7 días.
- `el-lago` se quitó (mismo listado que `lago-gaitan`). `chico-norte` (2.987) y `chico-navarra` (1.709) son
  listados de sector, no de barrio: no importa porque se filtra por punto.
- Se capturan también fecha de publicación (`created_at`), amenidades (`facilities`) y descripción (700 caracteres).

**Dashboard**
- Sobreprecio real = m² del nuevo en valor presente (+ acabados si obra gris + arriendo perdido durante obra)
  vs. m² de usados comparables con descuento de negociación (7 %). Supuestos editables en la pestaña Supuestos.
- Comparables: misma zona, estrato (del proyecto si se conoce), habitaciones, área privada ±15 %, antigüedad ≤ 15
  años (si se conoce), con ascensor. Parqueadero flexible.
- **Comparables (v0.8.2): SOLO de la misma zona** (las zonas son submercados; antes Morato tomaba comparables de
  Pasadena, 14 % más cara, y el sobreprecio salía bajo). Paso 0 estricto; si hay < `min_comps` (5), paso 1 dentro de
  la zona con área ±25 %, antigüedad ≤ 25 y estrato ±1 (pin con `≈`). < 3 → `s/c`. El estrato solo filtra si el
  proyecto lo tiene confirmado. Usados de otras zonas o del entorno a ≤ 1,5 km se muestran como **referencia
  informativa** en el panel/tooltip, nunca en el pin. Se probó y descartó un ajuste por ubicación con medianas de
  zona: con 40–60 anuncios por zona las medianas son ruido (Morato salía más cara que Pasadena).
  Ojo: área ampliada hacia unidades más grandes infla el sobreprecio (el $/m² baja con el tamaño).
- Pin de proyecto = nombre + valor (v0.7.2), siempre visible.
- Tooltip de comparables (v0.11.1) = el mismo de la capa de usados (tipo, m², barrio, precio, $/m² vs. zona) + $/m² ajustado.
- **Proyectos en seguimiento (v0.9):** `seguimiento = true` en proyectos_manuales.toml los muestra en el mapa aunque
  queden fuera de zonas (pin punteado). Se publican con `fuera_de_zona`, la zona más cercana (solo para supuestos de
  arriendo/ADR) y comparables por distancia (≤ 1 km estricto, ≤ 1,5 km ampliado, cualquier zona). `lat`/`lng` en el
  manual fijan la ubicación sin geocodificar. Hoy: Mava 92, Heritage 97 (Chicó, fuera) y Torres del Valle (Cañaveral).
- **Escaneo web 30-oct (WebFetch sí llega a Estrenar/Fincaraíz/Ciencuadras, pero solo a URLs salidas de WebSearch):**
  nada nuevo en zonas que pase filtros. Palco (Galerías, 22,7 m²) y Verona/Amarilo (Puente Largo, 27 m²) quedan bajo
  30 m²; Open C60 (Chapinero occidental, sin dirección), View 63 y Serendipia (Chapinero Alto, excluido), Optimus 61
  (San Luis, 20 m²), UR 67 (agotado).
- **Zonas v3 (30-oct):** + Los Andes – La Floresta (and, tal cual se dibujó), Alhambra – Batán (bat) y Santa Bárbara
  (sba); bat y sba con la rendija de 14–26 m contra Pasadena/Navarra cerrada (cierre morfológico, +0,8 % y +0,1 %).
  NO se cerró and–pas (61 m): metía a Zento en Los Andes. and–mor/cas quedan a 17–27 m (ancho de calle).
  Nombres de las 3 zonas = provisionales (deducidos de la ubicación). Rutas nuevas en config.toml como CANDIDATAS
  (Estrenar: los-andes, batan, santa-barbara; Fincaraíz: la-floresta, andes-norte, alhambra, el-batan,
  santa-barbara-central/occidental) → confirmar con `usados --probar`. Hoy esas zonas tienen 0–5 usados.
  Escaneo: Loto122 (21,9 m²), Edificio Balmes (21–22 m²), Córdoba 127 ($928 M), Solara 93 (20,8 m²) no pasan filtros.
  Verona (Amarilo) agregado como manual: Fincaraíz 32 m² $450 M (antes se descartó por los 27 m² de Ciencuadras).
- **Comparables de unidades pequeñas (30-oct, sin zip aún):** (1) en Bogotá `usados` hace además un recorrido
  `/venta/apartaestudios/{barrio}/bogota` por barrio: el general (más recientes, tope de páginas) enterraba los
  apartaestudios; un error en ese recorrido extra no marca el barrio como fallido. (2) Se probó admitir para comparar usados sin
  dato de ascensor con edificio ≤ 15 años y el USUARIO LO RECHAZÓ: la regla es una sola para comprar y comparar —
  ascensor confirmado, o edificio de 6+ pisos / apto en piso 6+ ("probable"); si no, se descarta. No reabrir. En Fincaraíz hay una reventa de Ciento5I (33 m², $362 M)
  vs. lista nueva $422 M. Rutas nuevas candidatas: navarra/zona-norte, san-patricio/zona-norte.
- Torres del Valle salía "sin ubicar" (el cruce Calle 158 × Carrera 18 no está así en OSM): ahora usa el pin de
  Google Maps del usuario (7.069997, -73.1151028). OJO: el punto de "FOSUNAB" del círculo viejo (7.0705, -73.1065)
  quedaba ~950 m al oriente; no usarlo como referencia. Verona: dirección cambiada a "Avenida Suba con Calle 106" (Tv 60 = Av. Suba;
  "Tv 60 # 106" se interpretaba como Diagonal 106). Alias nuevo ("transversal","60") → Avenida Suba.
- Escaneo profundo zonas nuevas: Viu Park Home (Gradeco, Santa Bárbara Occ., 36,45 m², $395 M, publicado 2024 —
  confirmar vigencia) agregado. El Polo (Cl 84 # 28B-45, 28 m²), UBA y Torre de Los Andes (retirados), Altus 124
  (18 m², obra gris) no entran.
- **Carga 30-oct (apartaestudios + rutas nuevas):** 29 barrios, sin bloqueos, las 10 rutas candidatas verificadas.
  4.960 usados vigentes (391 apartaestudios), 2.066 de entorno. Zonas (total/cumplen): nav 987/85, sba 659/77,
  pas 316/70, bat 181/47, chu 129/62, can 264/103, mor 87/26, lag 64/22, teu 61/26, cas 58/15, c72 56/4, and 32/13.
- **Muestra limpia (v0.12):** `unidad_proyecto` = la publica una constructora o es de un edificio con ≥ 4 anuncios
  todos sin antigüedad / < 1 año (inventario nuevo subido unidad por unidad: El Refugio/IVIN en Country, Chicó Norte,
  Santa Paula; 55 marcadas). No cuentan como comparables. Máximo 2 comparables por edificio (clave = punto a ~11 m).
  Efecto: La Cité, Lumina 77 y Metro 73 → s/c (sus "comparables" eran El Refugio). Nueva referencia informativa
  **vs. proyectos nuevos cercanos** (unidades de proyecto + otros proyectos del radar, ≤ 1,5 km, mismas alcobas, área
  ±25 %, $/m² de lista, mediana por edificio): La Cité −11 % (4 proyectos), Lumina −24 %, Metro 73 +8 %.
- 77 Estorias ya no aparece en Estrenar (inactivo: vendido o retirado).
- **Segmento MICRO (v0.13, 01-nov):** pestaña aparte en el visor ("Estándar · ≥ 30 m²" | "Micro · < 30 m²"), nunca
  mezcladas; se recuerda en el navegador. Corte = `[filtros] area_min` (30 m² CONSTRUIDOS); piso `area_min_micro` = 18.
  Las tipologías de 18–30 m² ya no se descartan: se exportan con `segmento: "micro"`; los usados igual (área construida,
  o privada ÷ 0,88). Un proyecto mixto (Metro 73, Ciento5I, Zento, Heritage) sale en ambas pestañas con sus tipos.
  Comparables micro (decisión del usuario: la renta corta es un producto nuevo): SOLO edificios con antigüedad
  CONOCIDA ≤ `micro_max_antig` (8 años = tramos Fincaraíz "menor a 1" y "1 a 8"); sin dato de antigüedad no entra;
  no exige alcobas; área ±20 % (±30 % ampliado, la antigüedad NO se amplía); misma zona; misma regla de ascensor,
  limpieza de unidades de proyecto y máx. 2 por edificio. ADR micro = ADR 1 alcoba × `adr_micro` (0,85, supuesto).
  Bandera de reglamento/regulación de renta corta en cada ficha micro. Manuales micro agregados: Alma 72, IVIN
  Refugio, El Polo, Palco, Loto122, Edificio Balmes, Altus 124 (+ tipos micro de Verona y Mava 92). Sin ubicar aún:
  Signature Virrey, Solara 93, Paloverde, Atelier 68, Nau House. Mockup previo: claude.ai/artifact/YJXfg9hJcSThVjee9kRryH
- **Limpieza de muestra v0.13.1 (01-nov):** (1) `ubicacion_generica`: un punto con ≥ 10 anuncios de ≥ 6 barrios
  distintos es el centroide que Fincaraíz pone a los anuncios sin ubicación; se sacan del export (eran 174: 72 caían en
  Cañaveral, 46 en Quinta Camacho). (2) Comparables cruzan segmentos: la pestaña decide qué se MUESTRA, el área ± tolerancia
  qué se COMPARA (pool COMP_U/COMP_UT con todos los usados). (3) Duplicados: mismo precio, área y alcobas a ≤ 150 m = uno.
  Resultado: La Cité y Lumina 77 tienen 2 comparables reales (s/c por el mínimo de 3); Metro 73 0 (Quinta Camacho casi
  no tiene unidades pequeñas ubicadas). El Polo manual se quitó: lo trae Estrenar (micro). Ampliar cobertura = segunda
  fuente de usados (Metrocuadrado/Ciencuadras) y probar la ruta `el-lago/zona-nororiental` para apartaestudios.
- **v0.14.0 (01-nov):** (1) Tabla de comparables: columna Precio (2.ª). (2) `config/ajustes_proyectos.toml` +
  `src/vivienda/ajustes.py`: correcciones por NOMBRE a proyectos de Estrenar (dirección en forma de cruce o lat/lng,
  `seguimiento`) y `[excluir] nombres` (marca `excluido`, no se exporta). Se aplica en `_proyectos_al_dia` antes de
  rezonificar/geocodificar. Cargados: Novus Florida (Cra 8 con Cl 10, Floridablanca: la ficha no publica dirección,
  por eso salía sin ubicar), Atelier 68 (Cra 15 con Cl 67), Nau House (Cl 85A con Cra 28C); excluido Signature Virrey
  (fuera de presupuesto). (3) IVIN Refugio corregido: estaba con las coordenadas de IVIN Lago; ahora dirección
  Transversal 5 con Calle 86A (fuera de zonas, seguimiento). Quitar lat/lng de un manual borra la ubicación manual y
  la re-geocodifica. (4) IVIN Lago agregado (Cra 16A # 79-76, micro 22–29 m²). (5) SOHO 26 (Marval, Salitre/Av. 26)
  analizado: sin precios hasta el lanzamiento (5-nov-2026); agregar como manual en seguimiento cuando haya lista.
- **v0.14.1 (01-nov):** shortlist de Estrenar agregada como manuales en seguimiento con lat/lng de las fichas:
  64 Estorias (a 260 m de chu, al oeste de la Caracas), Kobe 50 (DENTRO de teu, micro), Reserva de la 26 (La Soledad,
  ~1 km de teu) y G95 (Chicó Norte, ~490 m de nav). Nueva regla en `ajustes.aplicar`: si un manual y un proyecto de
  portal tienen el mismo nombre, manda el manual y el del portal se marca `excluido` + `duplicado_de` (evita doble pin).
  Si Estrenar usa otro nombre, agregar ese nombre a `[excluir]`. Zonas nuevas: NO se crearon (ver recomendación).
- **v0.15.0 (12-nov): pestaña Estadísticas** (mockup aprobado: claude.ai/artifact/NE3YeXH6LJnuEDsZX7SE3T). Función
  `renderEst()` en `web/index.html`, calculada en el navegador sobre USADOS/PROYECTOS del segmento y la ciudad.
  Muestra = `elegible()` sin `unidad_proyecto` y `sinDuplicados`; $/m² de lista sobre área privada (igual que Usados).
  Nuevos: mediana por proyecto, sin los `fuera_de_zona`. Rebaja = 1 − precio actual / máximo del historial `precios`;
  días publicado = HOY − `creado_portal` (o `detectado`). Mínimo 5 anuncios por zona para medianas confiables
  (`ST_MIN_N`); oportunidad = $/m² ≤ −10 % de la mediana de su zona (`ST_OPORT`), mismo umbral que el verde del mapa.
  Paleta de gráficos validada (usados ámbar `#c97a2c`, nuevos azul `#2f6db5`; tonos propios en modo oscuro).
  Tabla "Parámetros por zona (ficticios)" de Supuestos renombrada a "(supuestos)"; los valores medidos viven en
  Estadísticas. Pedido del usuario: "pensado para un inversionista" → se agregaron Oportunidades, liquidez (días
  publicado, % con rebaja) y rentabilidad neta por zona. La rentabilidad sale casi plana entre zonas porque el arriendo
  supuesto es proporcional al precio: no sirve para elegir zona hasta medir arriendos.
- **v0.16.0 (16-nov): valorización** (metodología del usuario: preventa → entrega → hoy, mediana de 8–12 proyectos,
  nominal/real/vs. índice). Ajustes acordados: (1) lo transferible es el EXCESO sobre el índice, no la cifra nominal
  (2014–2019 no se parece a 2026–2028); (2) obra vs. IPVN DANE (por estrato: bajo 1-3, medio 4, alto 5-6) y después de
  la entrega vs. IPVU BanRep (el IPVN no mide usados); (3) mediana siempre con n y rango, mínimo 5 completos;
  (4) la fase post-entrega mezcla la caída única de la prima de lo nuevo con la tendencia (pendiente separarlas: la
  prima nuevo/usado por zona ya está en Estadísticas). Archive.org NO es alcanzable desde el sandbox (WebFetch lo
  bloquea): el usuario captura los snapshots o habilita el dominio. Piloto = 64 Estorias (Chapinero); muestra
  candidata en `config/valorizacion.toml` (7 Estorias de Accanto —mismo constructor—, Studio 48, Portal 40, View 63,
  Open C60; Urbano 48 y Estación 59 son micro, con pista de preventa ~2021 de la feria de Estrenar). Hallazgo: casi no
  hay unidades pequeñas entregadas hace 4–8 años en Chapinero; la ventana se amplió a entregas 2020–2025.
  Plan B / complemento ("comencemos con los proyectos que tenemos"): `historial.serie_precios` guarda la serie completa
  de cada tipología (migra registros viejos con fecha aproximada); `valorizacion.seguimiento` mide el cambio de lista
  desde el primer día visto, anualiza desde 180 días, toma el precio de entrega de la serie y las reventas del edificio.
  IPC 2011–2025 cargado en `config/indices.toml`; IPVN e IPVU vacíos (pendiente). Sin pin verificado no se buscan
  reventas (no inventar coordenadas). 64 Estorias: Accanto anunció lanzamiento 16–17 nov; su web dice "desde
  $271,85 M" vs. $280,6 M del manual (otra unidad o precio de lanzamiento): actualizar el manual con la lista oficial.
- **v0.17.0 (16-nov): Nuevo vs Reventa + Oportunidades.** La valorización de v0.16 se sacó de Estadísticas. Wayback
  y archive.ph no sirvieron (sin snapshots útiles), así que el estudio retrospectivo se abandonó: se mide hacia
  adelante y se compara constructora vs. reventas en el mismo edificio. Pestaña separada visualmente del grupo de 6
  pestañas; el selector Estándar/Micro se atenúa solo en ella. Regla C: base (constructora) → entrega (constructora,
  cuando la entrega es probable/confirmada) → hoy (reventas a ≤ 40 m, antigüedad < 2); tasas solo entre la misma
  fuente (① obra, ② prima, ③ post). Entran solos los proyectos del radar en zona o a ≤ 150 m; sin tope de precio,
  ascensor ni segmento. Única carga manual: Open C60 (`config/nuevo_vs_reventa.toml`; base dic-2024 ≈ 25,39 m²
  $300 M, may-2026 26,65 m² $305 M, nov-2026 35,68 m² $360 M; reventas nov-2026 36 m² $340 M y 20 m² $215 M "por
  verificar"; ① −3,1 %, ② −6 %). Por qué las reventas piden menos que la lista: compraron en preventa, la entrega
  crea vendedores apurados, la lista incluye plan de pagos/descuentos privados, listas viejas que siguen publicadas.
  Oportunidades: el primer resultado era Pasadena "803 m²" a $550 M (error de digitación) → filtro en
  `usados.motivo_sospechoso` y comparación por zona × rango de tamaño (el $/m² baja con el tamaño).
- **v0.17.1 (16-nov): falsos positivos de Nuevo vs Reventa.** La primera corrida real dio 5 entregas "probables"
  falsas y 0 edificios automáticos. Diagnóstico con los datos: (1) Albura, Cortteza y Flora (Parque Central Los
  Robles) comparten pin y tomaron el mismo anuncio de Morato (37 m², $375 M, "menor a 1 año"), con entregas 2028-09;
  (2) Torres del Valle: 13 anuncios a ≤ 24 m con antigüedades de 0,5 a 12 años (ubicación aproximada de Fincaraíz);
  (3) Edificio Balmes: entrega 2026-03 vencida pero el manual dice "En construcción"; (4) `publicador` es siempre
  "inmobiliaria" o vacío (5.131 usados) y los anuncios `isProject` se descartan al descargar → la prima automática
  por publicador es imposible y se quitó. Reglas nuevas: reventa = nombra el proyecto, o "menor a 1 año" en pin
  limpio; con entrega a > 6 meses o sin fecha, solo las que nombran el proyecto; fecha vencida + "en construcción" =
  aviso, no señal; la señal de administración sale solo de reventas aceptadas.
- **v0.17.2 (16-nov): vista final de Nuevo vs Reventa (aprobada por mockup, varias iteraciones).**
  - Entran **todos los proyectos del mapa** (32), dentro o fuera de zona; la fila dice "N m fuera de zona". La regla
    "solo zonas ± 150 m" se quitó: la pestaña compara cada proyecto consigo mismo y con su edificio, no con su zona.
  - Sección 2 queda solo con la gráfica índice vs. IPC. "Detalle por proyecto" y "Base → entrega → hoy" se fusionaron
    en la sección 3 **"Proyecto por proyecto"**: `<details>` colapsado con una tabla de 11 columnas y color suave por
    grupo (verde = Precio de lista hoy: área desde, precio desde, $/m² base · Entrega: fecha + UNA etiqueta
    (estimada/probable/confirmada, o "revisar fecha" en su lugar) · azul = Tres momentos $/m²: Base, Entrega, Hoy ·
    ámbar = Cambio entre momentos, nominal / real (descontado el IPC): ① Base → Entrega (en obra), ② Entrega → Hoy
    (prima de "nuevo"), ③ Hoy → después (reventas)). Columna del proyecto fija; etiquetas "cotizado" (verde) y
    "semilla". Clic en la fila → detalle: avisos/notas, contacto, fecha de cotización, historial de la constructora,
    5 reventas más recientes, cálculo de ①②③. Orden: más información / ① / $/m² base / entrega.
  - Se quitaron (por pedido): columna Cotización (la cotización se maneja por otro proceso), columna "Variación del
    precio" (redundante con ①), tasas anuales, línea de tiempo de todos los proyectos, gráfica por proyecto,
    columna Contacto (pasó al detalle).
  - ① ahora es la variación del $/m² de la MISMA tipología desde el primer día visto (sin esperar 6 meses), nominal /
    real. `valorizacion.tramos()` parte la serie base por metraje (±10 %); si la tipología más barata se agota, la
    fila muestra "ver nota" y el detalle explica el cambio de base (si el tramo nuevo tiene un solo precio y el
    anterior tiene historia, ① muestra el anterior).
  - Campo opcional `cotizado = "AAAA-MM-DD"` en `proyectos_manuales.toml`: solo prende la etiqueta.
  - Error corregido: la semilla perdía su fecha de entrega (la lista de precios "entrega" la pisaba) → Open C60 salía
    "jul-1900". Ahora se guarda como `fecha_entrega` al cargar.
- **v0.17.3 (29-nov): Estrenar se cayó en silencio el 21-nov.** Los 11 proyectos de Estrenar (Ciento5I, Metro 73,
  Zento, 67 Estorias, Albura/Cortteza/Flora, La Floresta Living, Novus Florida, Atelier 68, Nau House) pasaron a
  `activo=false` el mismo día; el mapa quedó con los 20 manuales (31 → 20). Ciento5I sigue a la venta (Ciencuadras).
  Causa: la descarga dio 200 con `card-project__wrapper`, pero el parser/filtros dejaron ~0 tipologías y la corrida
  contó como "completa" → desaparecidas. Blindaje: `historial.caida_sospechosa` (si hoy se ven < 50 % de las activas,
  con ≥ 5 activas, la corrida pasa a parcial, no marca desaparecidas y manda alerta de falla). Al volver a leerse, las
  tipologías se reactivan solas con su historia. Causa raíz del parser: PENDIENTE (comparar HTML crudo 20 vs 21-nov).
- **v0.17.4 (29-nov): un proyecto registrado NUNCA sale del visor (pedido del usuario).** `exportar.construir`
  publica también los proyectos inactivos con su última foto (las tipologías vistas el último día) y los campos
  `vigente = false` + `ultimo_visto`. Tooltip y panel dicen "No visto en <fuente> desde <fecha>". Pin sin cambio visual
  Si reaparece en el portal vuelve a vigente con su historia.
- **v0.17.5 (29-nov): pin "contorno" para no vigentes** (mockup aprobado, opción A:
  claude.ai/artifact/J9xHnu2qscT9cFNp7gXURX). Clase `.pin.proy.nov`: fondo blanco, borde y texto del color del
  sobreprecio (`--c`). Se descartaron: gris (ya es "s/c"), cuadrado (Micro ya usa esquinas rectas + anillo morado),
  rayado y chip de fecha. Lenguaje de pines: óvalo = estándar, esquinas rectas + anillo morado = Micro,
  punteado = fuera de zonas, contorno = no vigente; se combinan.
- **v0.17.6 (05-dic): zonas v4 + 8 proyectos manuales.**
  - El geojson del usuario (`proyecto_vivienda_zonas_json_v4`) traía las 11 zonas viejas idénticas (sin c72, que es
    nuestra), 3 polígonos nuevos y 2 "polígonos" de un solo punto (clics sueltos: descartados). Las nuevas no se
    traslapan; quedan a 18–137 m de sus vecinas (calles; Autopista entre pra y ced): NO se cerraron las rendijas.
    Registradas en geojson, zonas.toml, ZONAS del visor (supuestos COPIADOS de sba/pas, sin medir), prueba de zonas.
    Nombres provisionales. Rutas de Estrenar y Fincaraíz CANDIDATAS (`verificado = false`): confirmar con `--probar`.
  - Manuales nuevos (todos `seguimiento`): Kasa Polo (Aranjuez, Av. Cra. 20 # 87-29), Legacy 116 (BUENVIVIR, pin de
    Estrenar, cae en sba), NQS 101 (Av. Cra. 9 con Cl. 101, sin precios), Siento34 Living (Cra. 13 # 134-10, sin
    precios), Novara 143 (Delta, sala de ventas Cl. 143 # 16A-07), Arezzo 124 (Epyca, Cra. 7 Bis # 124-19), Nidus 95
    (Coandes, Cl. 95 # 11A-63), Solara 93 (Campos Saab, Cl. 93B con Cra. 15). Altus 124 pasa a zona usa.
    Area106: NO encontrado en ningún portal (pedir enlace al usuario). Precios inconsistentes entre portales en
    Kasa Polo, Arezzo 124 y Nidus 95 (ver notas): cotizar. Legacy 116 y Solara 93 también están en Estrenar: con el
    mismo nombre manda el manual.
- **v0.17.7 (05-dic): cotizaciones del usuario cargadas** (8 PDFs, nov-2026; los PDF NO se guardan en el repo).
  Etiqueta `cotizado` + `contacto` + tipología "(cotizado)" con el precio real; donde contradice a los portales,
  manda la cotización. Loto122 apto 407 20,21 m² $245 M (VIS 150 SMMLV, tope $297,8 M; escritura 4T-2028, antes
  decía 1S-2027); Altus 124 apto 206 18,3 m² $249,9 M (dirección real Cra. 7A # 124-26, obra gris, entrega 2027-12
  inferida); Kasa Polo U217 K2B 32,28 m² $476,1 M (reemplaza los $363 M de Bancolombia); Legacy 116 apto 509
  25,61 m² $335,7 M; NQS 101 apto 301 35,67 m² $445,9 M + garaje $42 M (entrega 2028-06 inferida); Novara 143
  apto 506 41,28 m² $483,4 M + parq. $30 M; Arezzo 124 apto 216 25,15 m² $321 M (sin fecha impresa).
  NUEVO: BE-122 (Axxus, Cra. 7C # 122-15, zona usa): VIS 37 m² $330 M o 175 SMMLV, obra gris, 11 pisos, entrega
  2028-02. Loto122 y Altus 124 pasan a zona usa. Ojo: los ids de tipología de manuales son por posición
  (`<id>-1`): cambiar el área/precio de la primera tipología se registra como cambio de precio de la misma.
- **v0.18.0 (05-dic): pestaña "Detalle Proyecto Nuevo"** (handoff del usuario "Borrador2", mockup aprobado:
  claude.ai/artifact/2FXtS13b15o5akefXBcKAS). Rentabilidad de un año típico arrendado por apartamento: plano
  amoblado (lupa + visor a pantalla completa) al lado de 4 indicadores, cascada horizontal (todas con la MISMA
  escala) y tabla "Lado a lado" con el mejor valor en verde. Supuestos editables a la izquierda (no se guardan; la
  fuente es el archivo). Pedidos del usuario: pestaña SEPARADA de Nuevo vs Reventa (grupo propio `#tabs3`; las dos
  pestañas especiales van en `.solos` y bajan juntas de fila, nunca una sola), nombre "Detalle Proyecto Nuevo",
  precios públicos OK (sin campo privado), formato de plano = JPG 1200 px q85 fondo blanco (`vivienda plano
  ARCHIVO ID`; Pillow o, si no está, sips de macOS — sips no aplana transparencia).
  - Datos: `config/rentabilidad.toml` (una [[unidad]] por cotización; montos en MILLONES) + `web/planos/<id>.jpg`.
    Unidad sin arriendo, administración o costo de acabados (obra gris) = "incompleta": se ve (área, $/m², cuota
    inicial, qué falta) pero no se calcula. Hoy: 6 completas (borrador oct-2026) y 8 cotizaciones de nov-2026 sin
    plano ni arriendo. 05-dic: + planos de Novara 143 (506), NQS 101 (301; el plano muestra 2 baños: confirmar) y BE-122.
  - Cálculo en el navegador (funciones `rt*` de web/index.html), copiado del handoff; las 30 cifras de control de
    su sección 7 verificadas en el navegador con `exportar` real. Cascadas en SVG propio (no Chart.js).
  - `preparar_docs` copia `web/planos/` a docs/ (GitHub Pages).
  - PENDIENTE (decisión aplazada por simplicidad): las cotizaciones viven en DOS lugares (tipologías "(cotizado)"
    en proyectos_manuales.toml y unidades en rentabilidad.toml), enlazadas por nombre de proyecto. Unificar.
  - Arriendo: lo estima el usuario (≥ 5 anuncios comparables). Advertencias del handoff (arriendos optimistas,
    admin. baja de Ciento5i, tiempo hasta la entrega) en `nota`.
- **v0.18.0 — cierre (05-dic, versión oficial):** las 17 unidades de Detalle Proyecto Nuevo tienen cotización y
  plano (16 JPG, 1,8 MB; Ciento5i 501 y 306 comparten). Completas solo las 6 del borrador: a las 11 de nov/dic-2026
  les falta el ARRIENDO (lo estima el usuario) y a varias la administración; Altus 124 y BE-122, el costo de
  acabados (obra gris). Datos del 05-dic:
  - Nidus 95 APT-601 Tipo C 24,75 m² $539,1 M (con dotación +$12 M) = $21,8 M/m², el más caro; Fincaraíz decía
    $384 M por 22,07 m² (era el área privada). El plano recibido es un loft dúplex: confirmar que es el Tipo C.
  - Area106 (NUEVO en el radar, Calle 106 # 14B-11, estrato 6): 25 m² $336 M, CI 30 % (2 % + 28 % hasta dic-2028),
    administración $500.000 (~$20.000/m², muy alta). No aparece en portales.
  - Siento34: 22,26 m² construidos / 20,05 privados, $260 M con acabados, estrato 5, entrega dic-2028 (supuesto del
    usuario). SUPUESTOS míos: cuota inicial 30 % y administración $230.000 (~$10.000/m²).
  - Legacy 116: administración $12.000/m² × 23 m² privados = $276.000 (si es sobre construida, $307.000).
  - NQS 101: el plano muestra 2 baños en 35,67 m² "1 alcoba": confirmar.
  - Solara 93 se quitó de la matriz de seguimiento del usuario (sigue en el mapa como manual).
- **v0.18.1 (05-dic): rediseño de Detalle Proyecto Nuevo** (mockup aprobado por el usuario):
  - Se quitaron los chips "Comparar". Cada columna (máx. 4) tiene un desplegable encima: un renglón por
    apartamento cotizado ("Proyecto · apto"), sin agrupar ni "incompleta"; el que ya está en otra columna sale
    desactivado. Columnas en localStorage `rt-cols`; botón "+ columna" y ✕ por columna.
  - Tabla resumen arriba con los 17 apartamentos: proyecto, constructora, pisos, aptos, estrato, renta corta |
    área constr., precio, $/m², cuota inicial, entrega, arriendo/mes. Ordenable por encabezado. Sin dato = "—".
  - Datos de proyecto: bloques `[[proyecto]]` en `config/rentabilidad.toml` (constructora, pisos, aptos, estrato,
    renta_corta, fuente) -> `dashboard.json["rentabilidad"]["detalles"]`. Investigados en web (dic-2026);
    renta corta = dato del usuario: permitida en La Cité, Ciento5i, Legacy 116, Kasa Polo, Arezzo 124, BE-122,
    Loto122, Altus 124, Nidus 95, Area106; prohibida en Albura Los Robles, NQS 101, Novara 143, Siento34 Living.
  - `rentabilidad.aplicar_renta_corta` (llamado en `_proyectos_al_dia`) copia ese dato al proyecto del radar con el
    mismo nombre (manuales y Estrenar), y manda sobre el enriquecimiento -> el filtro de renta corta del mapa lo usa.
  - Nombres de unidad normalizados a "Proyecto · apto". 125 pruebas OK; render claro/oscuro sin errores y las
    cifras de control del borrador iguales.
- **Instagram (pendiente, solo plan):** ver respuesta del 30-oct; camino legal = Graph API Business Discovery, no scraping.
- Street 52: cotización apto 303 $365,5 M; entrega 2028-01 INFERIDA (cuota inicial termina ~dic-2027).
- Estado de obra: Estrenar no lo publica; el tooltip muestra la fecha de entrega cuando no hay estado.
- Color de usados en el mapa: $/m² vs. mediana de su zona (verde ≤ −10 %, rojo ≥ +10 %). Grupos en gris.

## 7. Limitaciones conocidas

- Arriendo largo y ADR de renta corta por zona son **supuestos** en `web/index.html`; yields indicativos.
- Pocos comparables en Country/Lago (La Cité, Lumina 77: 2 reales → "s/c" por mínimo de 3) y Quinta Camacho
  (Metro 73: 0). Causa: una sola fuente (Fincaraíz) y pocos anuncios pequeños bien ubicados.
- Renta corta de usados siempre "desconocida" (el anuncio no lo dice).
- Claude (sandbox) no llega a estrenarvivienda.com, fincaraiz, Nominatim ni Overpass desde la shell: no puede
  geocodificar ni correr el scraper; WebFetch sí lee fichas de Estrenar y webs de constructoras.
- Mapas en artifacts de claude.ai salen grises (no cargan teselas remotas).
- `rsync` de instalación no borra archivos eliminados entre versiones.

## 8. Próximos pasos

0. **v0.18 (Detalle Proyecto Nuevo):** cargar el arriendo de las 11 unidades nuevas (y la administración que falte,
   y acabados de Altus 124 y BE-122) en `config/rentabilidad.toml`. Unificar las cotizaciones en una sola fuente
   (hoy están en proyectos_manuales.toml y en rentabilidad.toml). Arreglar el parser de Estrenar (caído desde el
   21-nov; ver v0.17.3) y confirmar rutas de las zonas v4 con `vivienda usados --probar`.
00. **Verificar v0.17.2** con la salida de `vivienda exportar && vivienda nvr && vivienda publicar` (debe listar ~32
   proyectos y Open C60 con entrega 2025-06) y mirar la pestaña publicada (Cmd+Shift+R si no aparece: caché).
   **Nuevo vs Reventa:** corregir la fecha de entrega de Edificio Balmes (y ponerle una a Torres del Valle) en el
   manual. Opción v0.18: guardar los anuncios `isProject` de Fincaraíz (hoy se descartan) para tener la lista de
   constructoras en el mismo portal que las reventas → prima automática real. Revisar tras unas corridas que las reventas detectadas por pin sean del edificio (si hay
   falsos positivos, subir la exigencia a que el anuncio nombre el edificio). Filtros propios de la pestaña (ciudad,
   zona) pendientes. Borrar la semilla de Open C60 cuando haya ≥ 5 edificios automáticos.
1. **Verificar v0.14** con la salida de `vivienda nuevos && vivienda geocodificar && vivienda publicar`: que Novus
   Florida, Atelier 68, Nau House e IVIN Refugio queden ubicados; si alguno sigue "sin ubicar", pedir el pin de
   Google Maps y ponerlo como lat/lng en `ajustes_proyectos.toml` (o en el manual, para IVIN).
2. **SOHO 26** (Marval): lanzamiento 5-nov-2026. Con lista de precios, plan de pagos, reglamento (renta corta),
   fiducia y punto de equilibrio → agregarlo como manual `seguimiento = true`; considerar barrios de Salitre en
   `[fincaraiz]` para tener comparables.
3. **64 Estorias y Kobe 50**: se ofreció agregarlos en seguimiento (pendiente respuesta del usuario).
4. Segunda fuente de usados (Metrocuadrado/Ciencuadras) con dedupe entre portales; probar la ruta Fincaraíz
   `el-lago/zona-nororiental` para apartaestudios.
5. Arriendos reales (Fincaraíz `operacion="arriendo"`) → yields de mercado. **Prioridad alta tras v0.15**: convierte
   las columnas de arriendo y rentabilidad de Estadísticas en medidas.
6. Instagram: ejecutar el plan solo si el usuario lo pide.

## 9. Historial de errores que no hay que repetir

- Poner comentarios `#` dentro de comandos para copiar/pegar: zsh los rompe. Comandos limpios, sin comentarios.
- Asignar coordenadas sin verificar: IVIN Refugio tuvo las de IVIN Lago (corregido v0.14); Torres del Valle tuvo un
  punto de referencia a ~950 m (corregido con el pin del usuario).
- Relajar la regla del ascensor (p. ej. "≤ 15 años"): el usuario la rechazó. Regla única: dice ascensor → sí;
  no dice → 6+ pisos se asume con ascensor; si no → descartado, como compra y como comparable.
- Comparar entre zonas distintas (Morato vs. Pasadena): solo misma zona.

- Usar opus por defecto (el usuario lo pidió explícitamente: siempre haiku).
- Sobre-diseñar la geografía (polígonos por esquinas en cada corrida): ahora es opcional y una sola vez.
- Asignar zona de usados por nombre de barrio o por el primer círculo que contenga el punto.
- Confiar en ceros de Fincaraíz como datos (pisos del edificio).
- Dejar carpetas y logs en Descargas con los comandos de instalación.
- Usar el alias `vivienda` dentro de `sh -c`, `caffeinate` o launchd: los alias de zsh no existen ahí
  (`sh: vivienda: command not found`). En scripts usar `PYTHONPATH=<proyecto>/src python3 -m vivienda ...`.
- Redirigir la salida a un archivo sin `python3 -u` (o `PYTHONUNBUFFERED=1`): Python la guarda en búfer y el log
  se ve vacío durante minutos aunque esté corriendo. En scripts y launchd usar siempre `python3 -u`.

## 10. Análisis de mercado entregados (01-nov-2026)

**SOHO 26 Distrito Urbano (Marval)** — Av. Calle 26 / Ciudad Salitre, sala de ventas Cra 66 # 23-69; lote de la
antigua Empresa de Energía (48.300 m²), ~2.000 viviendas (otras fuentes: 2.500–3.000), primera etapa 40/60/80 m²,
primera torre 2030, lanzamiento 5-nov-2026, sin precios; primer proyecto con certificados CDCD de Renobo; EDGE;
TransMilenio Salitre El Greco, RegioTram futuro, aeropuerto 15 min. Fuera de las zonas.
Veredicto: buena ubicación, negocio no evaluable aún. Riesgos: plata comprometida ~4 años, oferta masiva de
unidades iguales al entregar, renta corta incierta en conjunto grande, mecanismo CDCD sin historial. A favor:
precio de lanzamiento. Regla de decisión: su $/m² del tipo 40 m² debe ser claramente menor que 64 Estorias
(8,5 M/m², entrega 2028) y Kobe 50 (10,6 M/m²); si no, la espera extra no compensa.

**Shortlist Estrenar (fuera o al borde de zonas):**
| Proyecto | Dirección | Base | $/m² | Entrega | Nota |
|---|---|---|---|---|---|
| 64 Estorias (Accanto) | Cra 15 # 64B-11, Chapinero, E3 (4.652834,-74.065246) | 32,93 m² $280,6 M; 37,15 m² $306,9 M | 8,5 M | 1T-2028 | mejor valor; renta corta permitida; 14 pisos, 2 asc.; Fid. Davivienda |
| Kobe 50 (CSB) | Cl 50 # 19-38, Teusaquillo, E3 (4.638341,-74.07151) | 22,38 m² $238 M | 10,6 M | 2T-2028 | renta corta permitida; 5–6 pisos, 1 asc. |
| Reserva de la 26 (AR) | Cl 34 # 29-38, La Soledad, E4 (4.624891,-74.079283) | 27 m² $294 M; 30 m² $371 M | 10,9 M | 4T-2028 | 481 unidades, 24 pisos; política de renta corta no explícita |
| G95 (Gallery) | Cl 95 # 14-48, Chicó, E6 (4.68083,-74.049505) | 36,76 m² ~$522 M | 14,2 M | 4T-2026 | casi entregado; caro; precios inconsistentes en la ficha |
Descartados: 77 Estorias (Chapinero Alto, excluido), Essenza 72 (Engativá), VIS del centro (restricciones).

**Otros datos:** Novus Florida = Marval VIS, Cra 8 # 10-172 Floridablanca, 41–54 m² desde $263,976 M, 4 torres × 16
pisos. IVIN Lago: 72 % vendido, obra ~40 %, Fiduciaria Aval.
