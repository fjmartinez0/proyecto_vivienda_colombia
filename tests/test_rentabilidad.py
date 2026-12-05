"""Detalle Proyecto Nuevo (v0.18): config/rentabilidad.toml -> dashboard.json["rentabilidad"].
El cálculo vive en web/index.html (rt*); sus cifras de control (handoff Borrador2, sección 7) se verificaron en
el navegador. Aquí: carga, validación, planos."""
import tempfile
import unittest
from pathlib import Path

from vivienda.pipeline import rentabilidad as r


def unidad(**k):
    u = {"id": "x-1", "proyecto": "X", "nombre": "X 1", "area_construida": 30, "precios": [["Lista", 300]],
         "cuota_inicial": 0.3, "arriendo": 2.5, "administracion": 0.3, "seguro": 0.4, "acabados": 0}
    u.update(k)
    return u


PREDIAL = {"anio": 2026, "tarifas": [[300, 6], [0, 7]]}


class TestRentabilidad(unittest.TestCase):
    def test_archivo_real(self):
        b, avisos = r.construir(r.cargar())
        ids = [u["id"] for u in b["unidades"]]
        self.assertEqual(len(ids), 17)
        self.assertEqual(len(ids), len(set(ids)))
        self.assertEqual(b["seleccion_inicial"], ["la-cite-1201", "ciento5i-501", "albura-0407"])
        self.assertEqual(r.completas(b), 6)                 # las 6 del borrador; las 8 de nov-2026 sin plano/arriendo
        self.assertIsNone(b["tarifas_predial"][-1][0])      # último tramo sin límite
        por_id = {u["id"]: u for u in b["unidades"]}
        self.assertEqual(por_id["la-cite-1201"]["precios"][0], ["Con bono", 416.04])
        self.assertEqual(por_id["la-cite-1201"]["ci"], 0.20)
        self.assertEqual(por_id["albura-0407"]["acab"], 35)
        self.assertEqual(por_id["ciento5i-306"]["plano"], "planos/ciento5i-tipo-a.jpg")   # plano compartido
        self.assertIsNone(por_id["be-122"]["acab"])         # obra gris sin costo -> incompleta
        self.assertEqual(len(avisos), 0)          # 05-dic: todas las cotizaciones con plano

    def test_validacion(self):
        with self.assertRaisesRegex(ValueError, "falta precios"):
            r.construir({"unidad": [unidad(precios=[])], "predial": PREDIAL})
        with self.assertRaisesRegex(ValueError, "repetido"):
            r.construir({"unidad": [unidad(), unidad()], "predial": PREDIAL})
        with self.assertRaisesRegex(ValueError, "fracción"):
            r.construir({"unidad": [unidad(cuota_inicial=30)], "predial": PREDIAL})
        with self.assertRaisesRegex(ValueError, "sin límite"):
            r.construir({"unidad": [unidad()], "predial": {"tarifas": [[300, 6]]}})
        self.assertEqual(r.construir({}), (None, []))

    def test_plano_por_defecto_y_marcas(self):
        with tempfile.TemporaryDirectory() as t:
            (Path(t) / "x-1.jpg").write_bytes(b"jpg")
            b, avisos = r.construir({"unidad": [unidad(), unidad(id="y-1", proyecto="Y")], "predial": PREDIAL}, Path(t))
        self.assertEqual(b["unidades"][0]["plano"], "planos/x-1.jpg")
        self.assertIsNone(b["unidades"][1]["plano"])
        self.assertEqual(avisos, ["y-1: sin plano (web/planos/y-1.jpg)"])
        self.assertEqual([p["marca"] for p in b["proyectos"]], ["circulo", "cuadrado"])
        self.assertEqual(b["seleccion_inicial"], ["x-1"])   # sin selección inicial: la primera

    def test_convertir_plano(self):
        try:
            from PIL import Image
        except ImportError:
            self.skipTest("sin Pillow")
        with tempfile.TemporaryDirectory() as t:
            png = Path(t) / "p.png"
            Image.new("RGBA", (2400, 1200), (0, 0, 0, 0)).save(png)          # transparente -> fondo blanco
            out = r.convertir_plano(png, "z-1", Path(t) / "planos")
            with Image.open(out) as im:
                self.assertEqual((im.format, im.size), ("JPEG", (1200, 600)))
                self.assertEqual(im.getpixel((5, 5)), (255, 255, 255))


if __name__ == "__main__":
    unittest.main()
