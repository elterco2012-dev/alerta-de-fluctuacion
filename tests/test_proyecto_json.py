"""
Pruebas de PROYECTO.json y de la corrida diaria (scripts/sync_y_alertas.bat).

PROYECTO.json lo lee el mapa de conocimiento-wurth: si trae una IP, un mail, una dirección de internet o una ruta del
perfil de alguien, el mapa no se publica, y lo que pasa del largo máximo de cada campo se corta. Las corridas
(lo que corre solo, desde el 30/11) tienen que nombrar scripts y tareas que existan.

Correr desde la carpeta del proyecto:
    python -m unittest discover -s tests -v
"""

import json
import re
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
DATOS = json.loads((RAIZ / "PROYECTO.json").read_text(encoding="utf-8"))

# Las claves de cada corrida y su largo máximo en el mapa (coordinacion/mapa.py de conocimiento-wurth, 30/11).
CORRIDA = (("nombre", 120), ("que_hace", 900), ("cuando", 300), ("tarea", 200), ("cuenta", 200),
           ("lee", 400), ("genera", 600), ("afecta_a", 300), ("si_falla", 600), ("donde_mirar", 300),
           ("estado", 300))

# Lo que el mapa no deja salir (coordinacion/mapa.py, _PROHIBIDO). El nombre de la VM va aparte: está en «vm».
PROHIBIDO = (
    ("una IP", re.compile(r"\b(?!127\.0\.0\.1\b)(?:\d{1,3}\.){3}\d{1,3}\b")),
    ("una dirección de internet", re.compile(r"https?://", re.I)),
    ("un mail", re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")),
    ("una ruta de un perfil de Windows", re.compile(r"[A-Za-z]:\\+Users\\+", re.I)),
)


class LasCorridas(unittest.TestCase):
    def test_cada_corrida_tiene_todo_y_entra_entera_en_el_mapa(self):
        self.assertTrue(DATOS.get("corridas"))
        for corrida in DATOS["corridas"]:
            with self.subTest(corrida=corrida.get("nombre")):
                self.assertEqual(list(corrida), [k for k, _ in CORRIDA])
                for clave, largo in CORRIDA:
                    valor = " ".join(str(corrida[clave]).split())
                    self.assertTrue(valor, f"{clave} vacío")
                    self.assertLessEqual(len(valor), largo, f"{clave}: el mapa lo corta")

    def test_nada_que_el_mapa_no_deje_salir(self):
        texto = json.dumps(DATOS, ensure_ascii=False)
        for que, patron in PROHIBIDO:
            with self.subTest(que=que):
                self.assertIsNone(patron.search(texto))
        vm = DATOS["vm"].split(".")[0].strip()
        self.assertTrue(vm)
        self.assertNotIn(vm.lower(), json.dumps(DATOS["corridas"], ensure_ascii=False).lower())

    def test_los_scripts_que_nombra_existen(self):
        texto = json.dumps(DATOS["corridas"], ensure_ascii=False).replace("\\\\", "\\")
        nombrados = set(re.findall(r"(?:scripts|src)[\\/][\w.]+\.(?:py|bat)", texto))
        self.assertTrue(nombrados)
        for ruta in nombrados:
            with self.subTest(ruta=ruta):
                self.assertTrue((RAIZ / ruta.replace("\\", "/")).exists())

    def test_cada_tarea_tiene_su_corrida_y_cada_corrida_una_tarea_declarada(self):
        tareas = {t["nombre"] for t in DATOS["tareas"]}
        de_las_corridas = {c["tarea"].split()[0] for c in DATOS["corridas"]}
        self.assertEqual(de_las_corridas, tareas)


class LaCorridaDiaria(unittest.TestCase):
    BAT = (RAIZ / "scripts" / "sync_y_alertas.bat").read_text(encoding="utf-8").splitlines()

    def pasos(self):
        return [linea.strip() for linea in self.BAT if linea.strip().startswith(("%PY32%", "%PY64%"))]

    def test_cada_paso_deja_lo_que_muestra_en_el_registro(self):
        self.assertEqual(len(self.pasos()), 6)
        for paso in self.pasos():
            with self.subTest(paso=paso):
                self.assertTrue(paso.endswith('>>"%LOG%" 2>&1'))

    def test_python_escribe_el_registro_en_utf8(self):
        # Con la salida en un archivo, Python escribe en cp1252: las flechas y líneas de los sync lo harían fallar.
        primero = next(i for i, linea in enumerate(self.BAT) if linea.strip().startswith(("%PY32%", "%PY64%")))
        self.assertIn('set "PYTHONIOENCODING=utf-8"', self.BAT[:primero])

    def test_los_pasos_son_los_que_declara_la_corrida(self):
        scripts = [re.search(r"scripts\\(\w+\.py)", paso).group(1) for paso in self.pasos()]
        diaria = next(c for c in DATOS["corridas"] if c["que_hace"].startswith("scripts\\sync_y_alertas.bat"))
        posiciones = [diaria["que_hace"].find(s) for s in scripts]
        self.assertNotIn(-1, posiciones)
        self.assertEqual(posiciones, sorted(posiciones))

    def test_el_bat_es_solo_ascii(self):
        # cmd lee el .bat con la página de códigos de la consola: una tilde se vería mal o rompería una línea.
        for numero, linea in enumerate(self.BAT, 1):
            with self.subTest(linea=numero):
                self.assertTrue(linea.isascii())


if __name__ == "__main__":
    unittest.main()
