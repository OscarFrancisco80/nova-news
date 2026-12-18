import tempfile,unittest
from pathlib import Path
from unittest.mock import patch
from imagenes import resolver_imagen_manual,_descargar,_RedireccionPublica
class ImagenesSegurasTest(unittest.TestCase):
    def test_sin_licencia_no_descarga(self):
        with tempfile.TemporaryDirectory() as d, patch("imagenes._descargar") as mock:
            for value in ["https://example.org/a.jpg | Autor","https://example.org/a.jpg | Autor | CC BY-NC"]:
                with self.assertRaises(ValueError): resolver_imagen_manual(value,d,Path(d))
            mock.assert_not_called()
    def test_sin_red(self):
        with tempfile.TemporaryDirectory() as d, patch.dict("os.environ",{"NOVA_SIN_RED":"1"}), patch("imagenes._host_seguro") as mock:
            with self.assertRaises(ValueError): _descargar("https://example.org/a.jpg",Path(d)/"out")
            mock.assert_not_called()
    def test_local_fuera_carpeta(self):
        with tempfile.TemporaryDirectory() as d:
            base=Path(d)/"imagenes";base.mkdir()
            with self.assertRaises(ValueError): resolver_imagen_manual("../otra.jpg",base,Path(d))
    def test_redireccion_privada(self):
        with patch("imagenes._host_seguro",return_value=False):
            with self.assertRaises(ValueError): _RedireccionPublica().redirect_request(None,None,302,"",{}, "https://example.org")
if __name__=="__main__":unittest.main()
