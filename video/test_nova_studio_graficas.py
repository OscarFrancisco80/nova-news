import os
import tempfile
import unittest
from unittest.mock import patch
from PIL import Image
from imagenes import resolver_imagenes

class GraficasTest(unittest.TestCase):
    def test_explicita_fallback_y_ninguna(self):
        escenas=[{"n":1,"voz":"El transporte","pantalla":"Trenes","imagen":"grafica:transporte"},
                 {"n":2,"voz":"Cambios de ley","pantalla":"Cambios"},
                 {"n":3,"voz":"Escena limpia","imagen":"ninguna"},
                 {"n":4,"voz":"Otra ley", "pantalla":"Ley"}]
        with tempfile.TemporaryDirectory() as t, patch.dict(os.environ, {"NOVA_SIN_RED":"1","NOVA_GRAFICAS_FALLBACK":"0"}):
            self.assertEqual(set(resolver_imagenes({},escenas,t,modo="ninguna")),{1})
            os.environ["NOVA_GRAFICAS_FALLBACK"]="1"
            r=resolver_imagenes({},escenas,t,modo="ninguna")
            self.assertEqual(set(r),{1,2})
            for v in r.values():
                with Image.open(v["ruta"]) as im:
                    self.assertEqual(im.size,(1200,800))
                self.assertEqual(v["etiqueta"],"Gráfica conceptual")
                self.assertEqual(v["licencia"],"Original del medio")
if __name__=="__main__":
    unittest.main()
