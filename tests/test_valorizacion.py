import tempfile
import unittest
from datetime import date
from pathlib import Path

from vivienda.pipeline import valorizacion as v
from vivienda.pipeline.usados import motivo_sospechoso

LAT, LNG = 4.6400, -74.0640
HOY = date(2026, 11, 16)


def proyecto(**kw):
    p = {"id": "p1", "nombre": "Torre Prueba", "zona": "chu", "lat": LAT, "lng": LNG, "entrega": "2028-03",
         "estado": "En construcción",
         "tipologias": [
             {"area": 30.0, "precio": 300e6, "precios": [{"fecha": "2025-11-01", "precio": 300e6},
                                                          {"fecha": "2026-11-01", "precio": 330e6}]},
             {"area": 50.0, "precio": 500e6, "precios": [{"fecha": "2025-11-01", "precio": 500e6}]}]}
    p.update(kw)
    return p


def usado(**kw):
    u = {"id": "FR-1", "lat": LAT + 0.0001, "lng": LNG, "zona": "chu", "area": 31.0, "area_tipo": "construida",
         "precio": 290e6, "admin": 300_000, "creado_portal": "2026-10-20", "descripcion": "apto en Torre Prueba"}
    u.update(kw)
    return u


class TestNuevoVsReventa(unittest.TestCase):
    def test_serie_base_toma_la_mas_barata(self):
        s = v.serie_base(proyecto())
        self.assertEqual([(x["area"], x["precio"]) for x in s], [(30.0, 300e6), (30.0, 330e6)])
        self.assertTrue(all(x["fuente"] == "c" for x in s))

    def test_lista_en_obra(self):
        m = v.metricas(v.serie_base(proyecto()), [], [], [], date(2028, 3, 15))["obra"]
        self.assertAlmostEqual(m["acc"], 0.10, places=3)

    def test_sin_tasa_si_cambia_el_metraje(self):
        p = proyecto(tipologias=[{"area": 30.0, "precios": [{"fecha": "2025-11-01", "precio": 300e6}]},
                                 {"area": 45.0, "precios": [{"fecha": "2026-11-01", "precio": 280e6}]}])
        self.assertIsNone(v.metricas(v.serie_base(p), [], [], [], None)["obra"])
        var = v.variacion(v.serie_base(p), HOY)
        self.assertEqual((var["agotada"], var["nueva"], var["cambio"]), (30.0, 45.0, 0.0))

    def test_entrega_estimada_sin_senales(self):
        est = v.estado_entrega(proyecto(), [], HOY)
        self.assertEqual(est["estado"], "estimada")

    def test_entrega_confirmada_con_reventa_y_fecha(self):
        p = proyecto(entrega="2026-06", estado=None)
        rev, _ = v.reventas_edificio(LAT, LNG, [usado()], p["nombre"])
        self.assertEqual(v.estado_entrega(p, rev, HOY)["estado"], "confirmada")
        self.assertEqual(rev[0]["estado"], "ok")         # el anuncio nombra el edificio

    def test_reventa_lejos_no_cuenta(self):
        rev, pin = v.reventas_edificio(LAT, LNG, [usado(lat=LAT + 0.002)], "Torre Prueba")
        self.assertEqual((rev, pin), ([], []))

    # casos reales del 16-nov-2026 (salida de `vivienda nvr`)
    def test_los_robles_entrega_lejana_no_tiene_reventas(self):
        u = usado(descripcion="apartamento en Morato", antiguedad=0.5)
        datos = {"proyectos": [proyecto(entrega="2028-09", estado="Sin dato")], "usados": [u]}
        f = v.construir(datos, HOY, semilla=Path("/no/existe.toml"))["proyectos"][0]
        self.assertEqual((f["entrega_estado"]["estado"], f["hoy"]), ("estimada", []))

    def test_torres_del_valle_pin_con_edificios_viejos(self):
        us = [usado(id="a", descripcion="", antiguedad=0.5), usado(id="b", descripcion="", antiguedad=12.0)]
        rev, cerca = v.reventas_edificio(LAT, LNG, us, "Torres del Valle")
        self.assertEqual((rev, len(cerca)), ([], 2))

    def test_pin_limpio_menor_a_un_anio_es_por_verificar(self):
        rev, _ = v.reventas_edificio(LAT, LNG, [usado(descripcion="", antiguedad=0.5)], "Torres del Valle")
        self.assertEqual(rev[0]["estado"], "verificar")

    def test_balmes_fecha_vencida_en_construccion(self):
        est = v.estado_entrega(proyecto(entrega="2026-03", estado="En construcción"), [], HOY)
        self.assertEqual(est["estado"], "estimada")
        self.assertIn("revisar la fecha", est["aviso"])

    def test_construir_prima_solo_tras_entrega(self):
        datos = {"proyectos": [proyecto(entrega="2026-06", estado=None)], "usados": [usado()]}
        b = v.construir(datos, HOY, semilla=Path("/no/existe.toml"))
        f = b["proyectos"][0]
        self.assertEqual(f["entrega_estado"]["estado"], "confirmada")
        self.assertAlmostEqual(f["metricas"]["prima"]["v"], (290e6 / 31) / (330e6 / 30) - 1, places=4)
        datos = {"proyectos": [proyecto()], "usados": []}
        self.assertIsNone(v.construir(datos, HOY, semilla=Path("/no/existe.toml"))["proyectos"][0]["metricas"]["prima"])

    def test_fuera_de_zona_tambien_entra(self):
        datos = {"proyectos": [proyecto(fuera_de_zona=True, distancia_zona_m=400)], "usados": []}
        f = v.construir(datos, HOY, semilla=Path("/no/existe.toml"))["proyectos"][0]
        self.assertEqual(f["fuera_m"], 400)

    def test_variacion_nominal_y_real(self):
        var = v.variacion(v.serie_base(proyecto()), date(2026, 11, 1), ipc=0.05)
        self.assertAlmostEqual(var["cambio"], 0.10, places=4)
        self.assertAlmostEqual(var["real"], 1.10 / 1.05 ** ((date(2026, 11, 1) - date(2025, 11, 1)).days / 365.25) - 1, places=4)

    def test_base_agotada_muestra_tramo_anterior(self):
        base = [{"fecha": "2024-12", "area": 25.4, "precio": 300e6, "estado": "ok"},
                {"fecha": "2026-05", "area": 26.6, "precio": 305e6, "estado": "ok"},
                {"fecha": "2026-11", "area": 35.7, "precio": 360e6, "estado": "ok"}]
        var = v.variacion(base, HOY, ipc=0.05)
        self.assertEqual((var["desde"], var["hasta"], var["agotada"], var["nueva"]), ("2024-12", "2026-05", 26.6, 35.7))
        self.assertLess(var["cambio"], 0)

    def test_semilla(self):
        toml = """
[[proyecto]]
id = "s"
nombre = "S"
entrega = "2025-06"
  [[proyecto.precio]]
  momento = "base"
  fecha = "2024-12"
  area = 25.0
  precio = 300_000_000
  [[proyecto.precio]]
  momento = "hoy"
  fecha = "2025-06"
  area = 25.0
  precio = 282_000_000
"""
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "s.toml"
            p.write_text(toml, encoding="utf-8")
            b = v.construir({"proyectos": [], "usados": []}, HOY, semilla=p)
        f = b["proyectos"][0]
        self.assertTrue(f["manual"])
        self.assertEqual(f["entrega"], "2025-06")          # la fecha no la pisa la lista de precios de entrega
        self.assertAlmostEqual(f["metricas"]["prima"]["v"], -0.06, places=4)
        self.assertIn("NUEVO VS REVENTA", v.reporte(b))

    def test_semilla_real_carga(self):
        self.assertEqual([s["id"] for s in v.cargar_semilla()], ["semilla-open-c60"])


class TestSospechosos(unittest.TestCase):
    def test_area_imposible(self):
        self.assertIsNotNone(motivo_sospechoso(550e6, 803, 2))      # el caso de Pasadena

    def test_m2_imposible(self):
        self.assertIsNotNone(motivo_sospechoso(50e6, 60, 2))

    def test_normal(self):
        self.assertIsNone(motivo_sospechoso(550e6, 80.3, 2))


if __name__ == "__main__":
    unittest.main()
