"""Pestaña "Nuevo vs Reventa" (v0.17): cuánto se paga por estrenar y cómo se mueve el precio en el tiempo.

Todo sale de lo que ya se descarga; lo único manual es una semilla (config/nuevo_vs_reventa.toml, hoy Open C60)
mientras la parte automática se llena.

Por proyecto del radar, tres momentos, cada precio con su FUENTE:
  base    (constructora) unidad base = la tipología más barata ("precio desde" con su "área desde"), primer día visto
  entrega (constructora) precio de la unidad base cuando la entrega pasa a "probable" o "confirmada"
  hoy     (mercado)      reventas en el mismo edificio: usados a <= 40 m del pin, que no son unidades de proyecto

Una tasa solo se calcula entre precios de la MISMA fuente:
  ① lista en obra        constructora -> constructora, antes de la entrega, mismo metraje ±10 %, 6+ meses
  ② prima de "nuevo"     mercado vs. constructora, área ±25 %, a menos de 9 meses (diferencia, no tasa anual)
  ③ después de entregar  mercado -> mercado, mismo metraje ±10 %, 6+ meses

Reventa = anuncio de usado a <= 40 m del pin que nombra el proyecto, o que es "menor a 1 año" en un pin sin
edificios más viejos (Fincaraíz ubica muchos anuncios de forma aproximada). Mientras la entrega esté a más de 6 meses
(o sin fecha), solo cuentan los que nombran el proyecto. Fincaraíz no identifica constructoras (owner.type es siempre
"inmobiliaria" o vacío), así que no hay prima automática fuera de los proyectos del radar.

Estado de la entrega (no se da por hecha con la fecha estimada, que se corre seguido):
  estimada   ninguna señal
  probable   >= 1 señal: la fecha estimada pasó (salvo que el proyecto figure "en construcción": eso es un aviso de
             revisar la fecha) · el portal dice "entrega inmediata" · reventas con administración en el edificio
  confirmada >= 2 señales y una es una reventa con administración
"""
from __future__ import annotations

import statistics
import tomllib
import unicodedata
from datetime import date
from pathlib import Path

from vivienda.config import CONFIG_DIR
from vivienda.geo import distancia_m

ARCHIVO_SEMILLA = CONFIG_DIR / "nuevo_vs_reventa.toml"
ARCHIVO_INDICES = CONFIG_DIR / "indices.toml"
RADIO_EDIFICIO_M = 40
TOL_MISMO_METRAJE = 0.10
TOL_PAREJA = 0.25
MAX_ANIOS_PAREJA = 0.75
MIN_ANIOS_TASA = 0.49
MAX_ANTIG_NUEVO = 1               # años: Fincaraíz solo da tramos; < 1 = "menor a 1 año"


# ---------------------------------------------------------------- utilidades

def fecha(txt: str | None) -> date | None:
    """'2026-10' (día 15) o '2026-10-25'."""
    if not txt:
        return None
    partes = [int(x) for x in str(txt)[:10].split("-")]
    if len(partes) == 1:
        return date(partes[0], 7, 1)
    return date(partes[0], partes[1], partes[2] if len(partes) > 2 else 15)


def anios(f0: date, f1: date) -> float:
    return (f1 - f0).days / 365.25


def _med(v):
    v = [x for x in v if x is not None]
    return statistics.median(v) if v else None


def _norm(t: str | None) -> str:
    t = unicodedata.normalize("NFKD", t or "").encode("ascii", "ignore").decode().lower()
    return " ".join("".join(c if c.isalnum() else " " for c in t).split())


def area_construida(u: dict) -> float | None:
    if not u.get("area"):
        return None
    return u["area"] / 0.88 if u.get("area_tipo") == "privada" else u["area"]


def m2(p: dict) -> float:
    return p["precio"] / p["area"]


def ipc_anual(path: Path = ARCHIVO_INDICES) -> float | None:
    """Última variación anual del IPC cargada (para la línea de referencia y las tasas reales)."""
    try:
        anual = (tomllib.loads(path.read_text(encoding="utf-8")).get("ipc") or {}).get("anual") or {}
    except FileNotFoundError:
        return None
    return anual[max(anual, key=int)] / 100 if anual else None


# ---------------------------------------------------------------- unidad base y reventas

def serie_base(proyecto: dict) -> list[dict]:
    """Serie de la unidad base (tipología más barata) en el tiempo. Un punto cada vez que cambia el par
    (área desde, precio desde). Fuente constructora."""
    series = []
    for t in proyecto.get("tipologias") or []:
        s = sorted((fecha(x.get("fecha")), x.get("precio"), bool(x.get("fecha_aprox")))
                   for x in (t.get("precios") or []) if x.get("precio") and x.get("fecha"))
        if s and t.get("area"):
            series.append((t, s))
    fechas = sorted({f for _, s in series for f, _, _ in s})
    out = []
    for f in fechas:
        vigentes = []
        for t, s in series:
            ultimo = [x for x in s if x[0] <= f]
            if ultimo:
                vigentes.append((ultimo[-1][1], t["area"], ultimo[-1][2]))
        if not vigentes:
            continue
        precio, area, aprox = min(vigentes)
        if not out or (out[-1]["precio"], out[-1]["area"]) != (precio, area):
            out.append({"fecha": f.isoformat(), "area": area, "precio": precio, "fuente": "c",
                        "estado": "aprox" if aprox else "ok", "origen": proyecto.get("fuente") or "Estrenar Vivienda"})
    return out


def reventas_edificio(lat: float | None, lng: float | None, usados: list[dict], nombre: str | None = None,
                      radio_m: float = RADIO_EDIFICIO_M) -> tuple[list[dict], list[dict]]:
    """(reventas, anuncios_a_<=radio_m). Fincaraíz ubica muchos anuncios de forma aproximada: en un mismo pin aparecen
    edificios de 1, 12 y 35 años. Por eso la distancia sola no basta. Un anuncio es reventa del proyecto si:
      - nombra el proyecto en la descripción -> 'ok', o
      - es "menor a 1 año" y el pin está limpio (ningún anuncio de 1+ años a <= radio_m) -> 'verificar'."""
    if lat is None or lng is None:
        return [], []
    nn = _norm(nombre)
    cerca = [u for u in usados if u.get("lat") is not None and distancia_m(lat, lng, u["lat"], u["lng"]) <= radio_m]
    limpio = all(u.get("antiguedad") is None or u["antiguedad"] < MAX_ANTIG_NUEVO for u in cerca)
    rev = []
    for u in cerca:
        ac = area_construida(u)
        if u.get("unidad_proyecto") or not ac or not u.get("precio"):
            continue
        nombra = bool(nn) and len(nn) >= 4 and nn in _norm(u.get("descripcion"))
        nuevo = u.get("antiguedad") is not None and u["antiguedad"] < MAX_ANTIG_NUEVO
        if not (nombra or (nuevo and limpio)):
            continue
        rev.append({"fecha": (u.get("creado_portal") or u.get("detectado") or "")[:10], "area": round(ac, 1),
                    "precio": u["precio"], "fuente": "m", "id": u.get("id"), "url": u.get("url"),
                    "admin": u.get("admin"), "piso": u.get("piso"), "estado": "ok" if nombra else "verificar",
                    "origen": "Fincaraíz (reventa)" + ("" if nombra else ", no nombra el edificio")})
    return sorted(rev, key=lambda r: r["fecha"]), cerca


def entrega_cercana(p: dict, hoy: date) -> bool:
    """¿Puede haber reventas ya? Solo si la entrega estimada pasó o está a <= 6 meses, o el portal dice
    'entrega inmediata'. Si no (o sin fecha), solo cuentan anuncios que nombran el proyecto."""
    ent = fecha(p.get("entrega"))
    return "inmediata" in (p.get("estado") or "").lower() or bool(ent and (ent - hoy).days <= 183)


def estado_entrega(p: dict, rev: list[dict], hoy: date) -> dict:
    senales, aviso = [], None
    ent = fecha(p.get("entrega"))
    estado_txt = (p.get("estado") or "").lower()
    en_obra = any(k in estado_txt for k in ("construcci", "planos", "preventa", "lanzamiento"))
    if ent and ent <= hoy:
        if en_obra:
            aviso = f"la fecha estimada ({p['entrega']}) pasó, pero figura '{p['estado']}': revisar la fecha"
        else:
            senales.append("la fecha estimada pasó")
    if "inmediata" in estado_txt:
        senales.append("el portal dice 'entrega inmediata'")
    con_admin = [r for r in rev if r.get("admin")]
    if con_admin:
        senales.append(f"{len(con_admin)} reventa(s) con administración en el edificio")
    estado = "confirmada" if len(senales) >= 2 and con_admin else "probable" if senales else "estimada"
    return {"estado": estado, "senales": senales, "aviso": aviso}


# ---------------------------------------------------------------- los tres números

def metricas(base: list[dict], entrega: list[dict], lista: list[dict], hoy_: list[dict],
             fin_obra: date | None) -> dict:
    C = sorted(base + entrega + lista, key=lambda x: x["fecha"])
    M = sorted(hoy_, key=lambda x: x["fecha"])
    obra = None
    CO = [c for c in C if not fin_obra or fecha(c["fecha"]) <= fin_obra]
    for i, a in enumerate(CO):
        for b in reversed(CO[i + 1:]):
            t = anios(fecha(a["fecha"]), fecha(b["fecha"]))
            if abs(b["area"] / a["area"] - 1) <= TOL_MISMO_METRAJE and t >= MIN_ANIOS_TASA:
                acc = m2(b) / m2(a) - 1
                obra = {"acc": acc, "anual": (1 + acc) ** (1 / t) - 1, "desde": a["fecha"], "hasta": b["fecha"],
                        "verificar": "verificar" in (a["estado"], b["estado"])}
                break
        if obra:
            break
    prima = None
    pares = []
    for m in M:
        cands = [c for c in C if abs(anios(fecha(c["fecha"]), fecha(m["fecha"]))) <= MAX_ANIOS_PAREJA]
        cands.sort(key=lambda c: abs(c["area"] - m["area"]))
        if cands and abs(m["area"] / cands[0]["area"] - 1) <= TOL_PAREJA:
            pares.append((m2(m) / m2(cands[0]) - 1, m["estado"] == "verificar" or cands[0]["estado"] == "verificar"))
    if pares:
        v = [x for x, _ in pares]
        prima = {"v": statistics.median(v), "min": min(v), "max": max(v), "n": len(v),
                 "verificar": any(f for _, f in pares)}
    post = None
    if len(M) > 1:
        a, b = M[0], M[-1]
        t = anios(fecha(a["fecha"]), fecha(b["fecha"]))
        if t >= MIN_ANIOS_TASA and abs(b["area"] / a["area"] - 1) <= TOL_MISMO_METRAJE:
            post = {"anual": (m2(b) / m2(a)) ** (1 / t) - 1, "acc": m2(b) / m2(a) - 1, "anios": t,
                    "desde": a["fecha"], "hasta": b["fecha"]}
    return {"obra": obra, "prima": prima, "post": post}


def tramos(base: list[dict]) -> list[list[dict]]:
    """Parte la serie de la unidad base en tramos del mismo metraje (±10 %). Un tramo nuevo = la tipología más
    barata se agotó (o el portal cambió el "área desde") y la base pasó a otra."""
    out: list[list[dict]] = []
    for b in base:
        if out and abs(b["area"] / out[-1][0]["area"] - 1) <= TOL_MISMO_METRAJE:
            out[-1].append(b)
        else:
            out.append([b])
    return out


def variacion(base: list[dict], hoy: date, ipc: float | None = None) -> dict:
    """① Base -> Entrega (en obra): cambio del $/m² de la MISMA tipología, nominal y real (descontado el IPC del
    mismo período). Se mide en el tramo actual; si el actual tiene un solo precio y el anterior tiene historia, se
    muestra el anterior (su cambio sigue siendo información válida). 'agotada' explica el cambio de base."""
    if not base:
        return {}
    ts = tramos(base)
    t = ts[-1] if len(ts[-1]) > 1 or len(ts) == 1 or len(ts[-2]) < 2 else ts[-2]
    a, b = t[0], t[-1]
    fin = fecha(b["fecha"]) if t is not ts[-1] else hoy
    años = max(0.0, (fin - fecha(a["fecha"])).days / 365.25)
    acc = m2(b) / m2(a) - 1
    out = {"cambio": acc, "real": (1 + acc) / (1 + (ipc or 0)) ** años - 1, "desde": a["fecha"], "hasta": b["fecha"],
           "dias": (hoy - fecha(a["fecha"])).days}
    if len(ts) > 1:
        prev = ts[-2]
        out.update({"agotada": prev[-1]["area"], "nueva": ts[-1][0]["area"], "cambio_fecha": ts[-1][0]["fecha"]})
    return out


# ---------------------------------------------------------------- semilla manual

def cargar_semilla(path: Path = ARCHIVO_SEMILLA) -> list[dict]:
    if not path.exists():
        return []
    out = []
    for p in tomllib.loads(path.read_text(encoding="utf-8")).get("proyecto", []):
        puntos = {"base": [], "entrega": [], "lista": [], "hoy": []}
        for x in p.get("precio", []):
            puntos[x["momento"]].append({"fecha": x["fecha"], "area": x["area"], "precio": x["precio"],
                                         "fuente": "m" if x["momento"] == "hoy" else "c",
                                         "estado": x.get("estado", "ok"), "origen": x.get("origen"),
                                         "url": x.get("url")})
        meta = {k: v for k, v in p.items() if k != "precio"}
        meta["fecha_entrega"] = meta.pop("entrega", None)       # "entrega" queda para la lista de precios
        out.append({**meta, **puntos})
    return out


# ---------------------------------------------------------------- todo junto

def construir(datos: dict, hoy: date, semilla: Path = ARCHIVO_SEMILLA) -> dict:
    """Todos los proyectos del mapa (dentro o fuera de zona) + la semilla."""
    usados = datos.get("usados") or []
    ipc = ipc_anual()
    filas = []
    for p in datos.get("proyectos") or []:
        base = serie_base(p)
        if not base:
            continue
        rev, _ = reventas_edificio(p.get("lat"), p.get("lng"), usados, p.get("nombre"))
        if not entrega_cercana(p, hoy):
            rev = [r for r in rev if r["estado"] == "ok"]
        est = estado_entrega(p, rev, hoy)
        entrega = []
        if est["estado"] != "estimada":
            ent = fecha(p.get("entrega")) or hoy
            antes = [b for b in base if fecha(b["fecha"]) <= max(ent, fecha(base[0]["fecha"]))]
            if antes:
                entrega = [{**antes[-1], "estado": "ok" if est["estado"] == "confirmada" else "aprox"}]
        hoy_ = rev if est["estado"] != "estimada" else []
        fin = fecha(p.get("entrega"))
        filas.append({"id": p["id"], "nombre": p.get("nombre"), "constructora": p.get("constructora"),
                      "zona": p.get("zona"), "fuera_de_zona": p.get("fuera_de_zona"), "lat": p.get("lat"),
                      "lng": p.get("lng"), "entrega": p.get("entrega"), "entrega_estado": est,
                      "base": base, "entrega_pts": entrega, "lista": [], "hoy": hoy_,
                      "metricas": metricas(base, entrega, [], hoy_, fin), "variacion": variacion(base, hoy, ipc),
                      "manual": False, "contacto": p.get("contacto"), "cotizado": p.get("cotizado"),
                      "fuera_m": round(p["distancia_zona_m"]) if p.get("fuera_de_zona") and p.get("distancia_zona_m")
                      else None})
    for s in cargar_semilla(semilla):
        fin = fecha(s.get("entrega_obra") or s.get("fecha_entrega"))
        filas.append({"id": s["id"], "nombre": s["nombre"], "constructora": s.get("constructora"),
                      "zona": s.get("zona"), "fuera_de_zona": False, "lat": s.get("lat"), "lng": s.get("lng"),
                      "entrega": s.get("fecha_entrega"), "entrega_estado": {"estado": s.get("estado_entrega", "confirmada"),
                                                                      "senales": ["cargado a mano"], "aviso": None},
                      "base": s["base"], "entrega_pts": s["entrega"], "lista": s["lista"], "hoy": s["hoy"],
                      "metricas": metricas(s["base"], s["entrega"], s["lista"], s["hoy"], fin),
                      "variacion": variacion(s["base"], hoy, ipc), "manual": True, "nota": s.get("nota"),
                      "fase": s.get("fase"), "contacto": s.get("contacto"), "cotizado": s.get("cotizado"),
                      "fuera_m": None})
    primas = [f["metricas"]["prima"]["v"] for f in filas if f["metricas"]["prima"]]
    obras = [f["variacion"]["cambio"] for f in filas if f["variacion"]]
    obras_r = [f["variacion"]["real"] for f in filas if f["variacion"]]
    return {"proyectos": filas, "ipc_anual": ipc,
            "resumen": {"prima_mediana": _med(primas), "n_prima": len(primas),
                        "n_con_reventas": sum(1 for f in filas if f["hoy"] and not f["manual"]),
                        "obra_mediana": _med(obras), "obra_real_mediana": _med(obras_r), "n_obra": len(obras),
                        "entregas": {e: sum(1 for f in filas if f["entrega_estado"]["estado"] == e)
                                     for e in ("estimada", "probable", "confirmada")}}}


def _pct(v):
    return "—" if v is None else f"{v * 100:+.1f} %".replace(".", ",")


def reporte(b: dict) -> str:
    r = b["resumen"]
    lineas = [f"NUEVO VS REVENTA · prima de 'nuevo' mediana {_pct(r['prima_mediana'])} (n={r['n_prima']}, "
              f"{r['n_con_reventas']} del radar con reventas) · ① base -> entrega mediana {_pct(r['obra_mediana'])} / real {_pct(r['obra_real_mediana'])} (n={r['n_obra']})",
              f"Entregas: {r['entregas']}"]
    for f in b["proyectos"]:
        m = f["metricas"]
        lineas.append(f"  {'*' if f['manual'] else ' '} {f['nombre']:<24} entrega {f['entrega_estado']['estado']:<10} "
                      f"① {_pct(f['variacion'].get('cambio'))} / {_pct(f['variacion'].get('real'))}  "
                      f"② {_pct((m['prima'] or {}).get('v'))}  "
                      f"reventas {len(f['hoy'])}")
        if f["entrega_estado"].get("aviso"):
            lineas.append(f"      ! {f['entrega_estado']['aviso']}")
    lineas.append("  * = semilla manual (config/nuevo_vs_reventa.toml)")
    return "\n".join(lineas)
