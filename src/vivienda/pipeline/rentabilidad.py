"""Pestaña "Detalle Proyecto Nuevo" (v0.18): rentabilidad por apartamento, plano al lado de su cascada.

Fuente: config/rentabilidad.toml (una [[unidad]] por cotización) + web/planos/<id>.jpg (plano amoblado).
El cálculo se hace en el navegador (web/index.html, funciones rt*), igual al handoff Borrador2; aquí solo se
valida y se arma dashboard.json["rentabilidad"].

Formato de planos: JPG, 1200 px de lado mayor, calidad 85, fondo blanco (los renders amoblados pesan
5–15 veces menos que en PNG sin diferencia visible). `vivienda plano` convierte un PNG/JPG a ese formato.
"""
from __future__ import annotations

import shutil
import subprocess
import tempfile
import tomllib
from pathlib import Path

from vivienda import config as cfgmod

ARCHIVO = cfgmod.ROOT / "config" / "rentabilidad.toml"
PLANOS = cfgmod.ROOT / "web" / "planos"
LADO_MAX = 1200
CALIDAD = 85
MARCAS = ("circulo", "cuadrado", "rombo", "triangulo", "hexagono")
_OBLIGATORIOS = ("id", "proyecto", "nombre", "area_construida", "precios", "cuota_inicial")
RENTA_CORTA = {"permitida": "Permitida", "prohibida": "No permitida"}


def cargar(path: Path = ARCHIVO) -> dict:
    if not path.exists():
        return {}
    try:
        return tomllib.loads(path.read_text(encoding="utf-8"))
    except tomllib.TOMLDecodeError as e:
        raise ValueError(f"{path.name}: TOML inválido: {e}") from e


def _num(v) -> float | None:
    return None if v is None else float(v)


def construir(datos: dict, planos: Path = PLANOS) -> tuple[dict | None, list[str]]:
    """-> (bloque para dashboard.json o None si no hay unidades, avisos). Errores de datos -> ValueError."""
    unidades = datos.get("unidad", [])
    if not unidades:
        return None, []
    avisos: list[str] = []
    vistos: set[str] = set()
    proyectos: list[str] = []
    salida = []
    for i, u in enumerate(unidades, 1):
        falta = [k for k in _OBLIGATORIOS if u.get(k) in (None, "", [])]
        if falta:
            raise ValueError(f"rentabilidad.toml, unidad {i} ({u.get('id', '?')}): falta {', '.join(falta)}")
        uid = str(u["id"])
        if uid in vistos:
            raise ValueError(f"rentabilidad.toml: id repetido '{uid}'")
        vistos.add(uid)
        precios = [[str(e), float(v)] for e, v in u["precios"]]
        if any(v <= 0 for _, v in precios):
            raise ValueError(f"rentabilidad.toml, {uid}: precio no positivo")
        ci = float(u["cuota_inicial"])
        if not 0 < ci < 1:
            raise ValueError(f"rentabilidad.toml, {uid}: cuota_inicial debe ser una fracción (0.30 = 30 %)")
        if float(u["area_construida"]) <= 0:
            raise ValueError(f"rentabilidad.toml, {uid}: area_construida no positiva")
        nombre_plano = u.get("plano") or f"{uid}.jpg"
        if (planos / nombre_plano).exists():
            plano = f"planos/{nombre_plano}"
        else:
            plano = None
            avisos.append(f"{uid}: sin plano (web/planos/{nombre_plano})")
        if u["proyecto"] not in proyectos:
            proyectos.append(u["proyecto"])
        salida.append({
            "id": uid, "proyecto": u["proyecto"], "nombre": u["nombre"], "chip": u.get("chip") or u["nombre"],
            "area_construida": float(u["area_construida"]), "area_privada": _num(u.get("area_privada")),
            "precios": precios, "ci": ci,
            "arriendo": _num(u.get("arriendo")), "administracion": _num(u.get("administracion")),
            "seguro": float(u.get("seguro", 0.4)), "acab": _num(u.get("acabados")),
            "plano": plano, "entrega": u.get("entrega"), "cotizacion": u.get("cotizacion"),
            "distribucion": u.get("distribucion"), "aviso": u.get("aviso"),
        })
    pred = datos.get("predial", {})
    tarifas = [[None if float(lim) == 0 else float(lim), float(t)] for lim, t in pred.get("tarifas", [])]
    if not tarifas or tarifas[-1][0] is not None:
        raise ValueError("rentabilidad.toml: [predial] tarifas debe terminar en un tramo sin límite (límite 0)")
    detalles = {}
    for pr in datos.get("proyecto", []):
        nombre = pr.get("nombre")
        if not nombre:
            raise ValueError("rentabilidad.toml: [[proyecto]] sin nombre")
        rc = pr.get("renta_corta")
        if rc is not None and rc not in RENTA_CORTA:
            raise ValueError(f"rentabilidad.toml, proyecto {nombre}: renta_corta debe ser 'permitida' o 'prohibida'")
        detalles[nombre] = {k: (None if pr.get(k) in (None, "") else str(pr[k]))
                            for k in ("constructora", "pisos", "aptos", "estrato", "fuente")}
        detalles[nombre]["renta_corta"] = RENTA_CORTA.get(rc)
        if nombre not in proyectos:
            avisos.append(f"proyecto '{nombre}' sin unidades en rentabilidad.toml")
    sel = [s for s in datos.get("seleccion_inicial", []) if s in vistos] or [salida[0]["id"]]
    return {
        "supuestos": datos.get("supuestos", {}),
        "tarifas_predial": tarifas, "tarifas_anio": pred.get("anio"),
        "proyectos": [{"id": p, "nombre": p, "marca": MARCAS[i % len(MARCAS)]} for i, p in enumerate(proyectos)],
        "unidades": salida, "seleccion_inicial": sel, "nota": datos.get("nota", ""), "detalles": detalles,
    }, avisos


def aplicar_renta_corta(prys: dict[str, dict], datos: dict, hoy) -> list[str]:
    """renta_corta de cada [[proyecto]] -> enriquecimiento del proyecto del radar con el mismo nombre (manda)."""
    from vivienda.texto import normalizar
    por_nombre: dict[str, list[dict]] = {}
    for p in prys.values():
        por_nombre.setdefault(normalizar(p.get("nombre")), []).append(p)
    cambios = []
    for pr in datos.get("proyecto", []):
        rc = pr.get("renta_corta")
        if rc not in RENTA_CORTA:
            continue
        for p in por_nombre.get(normalizar(pr.get("nombre")), []):
            enr = p.setdefault("enriquecimiento", {})
            if (enr.get("renta_corta") or {}).get("valor") != rc:
                enr["renta_corta"] = {"valor": rc, "fuente": "file://rentabilidad.toml (dato del usuario)",
                                      "verificado": hoy.isoformat()}
                cambios.append(f"{p['id']} {p.get('nombre')}: renta corta {rc}")
    return cambios


def completas(bloque: dict) -> int:
    return sum(1 for u in bloque["unidades"]
               if u["plano"] and None not in (u["arriendo"], u["administracion"], u["acab"]))


def convertir_plano(origen: Path, uid: str, planos: Path = PLANOS) -> Path:
    """PNG/JPG -> web/planos/<uid>.jpg (1200 px, calidad 85, fondo blanco). Pillow si está; si no, sips (macOS)."""
    planos.mkdir(parents=True, exist_ok=True)
    destino = planos / f"{uid}.jpg"
    try:
        from PIL import Image
    except ImportError:
        if not shutil.which("sips"):
            raise RuntimeError("Falta Pillow: pip3 install --user --break-system-packages pillow")
        with tempfile.TemporaryDirectory() as t:   # ojo: sips no aplana la transparencia (un PNG transparente puede quedar con fondo negro)
            tmp = Path(t) / "p.jpg"
            subprocess.run(["sips", "-s", "format", "jpeg", "-s", "formatOptions", str(CALIDAD), "-Z", str(LADO_MAX),
                            str(origen), "--out", str(tmp)], check=True, capture_output=True)
            shutil.copy2(tmp, destino)
        return destino
    with Image.open(origen) as im:
        im = im.convert("RGBA")
        fondo = Image.new("RGB", im.size, "white")
        fondo.paste(im, mask=im.getchannel("A"))
        fondo.thumbnail((LADO_MAX, LADO_MAX))
        fondo.save(destino, "JPEG", quality=CALIDAD, optimize=True, progressive=True)
    return destino
