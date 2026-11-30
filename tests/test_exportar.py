import unittest
import unittest.mock

from vivienda.pipeline import exportar

ZONAS = {"type": "FeatureCollection", "features": []}


def tip(tid, activo, ultimo, precio=362_000_000):
    return {"fuente": "estrenarvivienda", "typology_id": tid, "proyecto_clave": "e:P4", "activo": activo,
            "primer_visto": "2026-10-25", "ultimo_visto": ultimo, "precio_desde": precio, "area": 26.11, "habs": 1}


class TestNuncaSeBorra(unittest.TestCase):
    """v0.17.4: un proyecto registrado no sale del mapa aunque ya no aparezca en el portal."""

    def construir(self, tips):
        prys = {"P4": {"id": "P4", "nombre": "Ciento5I", "clave": "e:P4", "activo": False, "zona": "nav",
                       "ubicacion": {"lat": 4.69, "lng": -74.05}}}
        with unittest.mock.patch.object(exportar, "clave_proyecto", lambda t: t["proyecto_clave"]):
            return exportar.construir(prys, tips, ZONAS)["proyectos"]

    def test_inactivo_se_publica_con_su_ultima_foto(self):
        tips = {"a": tip("a", False, "2026-11-20"), "b": tip("b", False, "2026-11-20", 380_000_000),
                "c": tip("c", False, "2026-11-02")}           # se agotó antes: no es parte de la última foto
        (p,) = self.construir(tips)
        self.assertFalse(p["vigente"])
        self.assertEqual(p["ultimo_visto"], "2026-11-20")
        self.assertEqual(sorted(t["id"] for t in p["tipologias"]), ["a", "b"])

    def test_vigente_muestra_solo_activas(self):
        tips = {"a": tip("a", True, "2026-11-29"), "c": tip("c", False, "2026-11-02")}
        (p,) = self.construir(tips)
        self.assertTrue(p["vigente"])
        self.assertEqual([t["id"] for t in p["tipologias"]], ["a"])


if __name__ == "__main__":
    unittest.main()
