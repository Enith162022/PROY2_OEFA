"""Extracción conservadora de tablas, con geometría y trazabilidad."""
import os
import traceback
import inspect
from contextlib import contextmanager
from functools import wraps
import re
from difflib import SequenceMatcher
from pathlib import Path

import pdfplumber
import pymupdf
from .config import TESSERACT_PATH, OCR_IDIOMAS
from .lector_pdf import generar_id_documento

os.environ['PATH'] = str(Path(TESSERACT_PATH).parent) + os.pathsep + os.environ.get('PATH', '')


def limpiar_celda(valor):
    return '' if valor is None else str(valor).strip()


def contenida(a, b):
    return a != b and all((a[0] >= b[0]-1, a[1] >= b[1]-1,
                           a[2] <= b[2]+1, a[3] <= b[3]+1))


def geometria_digital(tabla):
    return [[None if c is None else list(c) for c in fila.cells]
            for fila in tabla.rows]


def geometria_ocr(tabla):
    return [[None if c is None else [c.bbox.x1, c.bbox.y1, c.bbox.x2, c.bbox.y2]
             for c in fila] for fila in tabla.content.values()]


def similitud(a, b):
    def texto(t):
        return re.sub(r"\s+", " ", " ".join(limpiar_celda(c) for r in t['filas_originales'] for c in r)).lower()
    return SequenceMatcher(None, texto(a), texto(b), autojunk=False).ratio()



@contextmanager
def proteger_palabras_ocr():
    """Adaptador temporal para el fallo None en img2table; no modifica .venv."""
    from img2table.ocr import _types
    nombre = '_group_words_by_parent'
    clases = [c for c in vars(_types).values() if inspect.isclass(c)
              and nombre in vars(c)]
    clases = list(dict.fromkeys(clases))
    if len(clases) != 1:
        raise RuntimeError('API OCR distinta: revisar adaptador img2table')
    clase = clases[0]
    original = inspect.getattr_static(clase, nombre)
    funcion = original.__func__ if isinstance(original, (staticmethod, classmethod)) else original
    firma = inspect.signature(funcion)
    if 'words' not in firma.parameters:
        raise RuntimeError('API OCR distinta: falta argumento words')
    estadisticas = {'nulos': 0}

    @wraps(funcion)
    def segura(*args, **kwargs):
        llamada = firma.bind(*args, **kwargs)
        palabras = llamada.arguments['words']
        limpias = []
        for palabra in palabras:
            if palabra.get('value') is None:
                estadisticas['nulos'] += 1
                # Mantener geometria y posicion; no inventar texto.
                palabra = dict(palabra, value='')
            limpias.append(palabra)
        llamada.arguments['words'] = limpias
        return funcion(*llamada.args, **llamada.kwargs)

    reemplazo = type(original)(segura) if isinstance(original, (staticmethod, classmethod)) else segura
    setattr(clase, nombre, reemplazo)
    try:
        yield estadisticas
    finally:
        setattr(clase, nombre, original)


def extraer_tablas_documento(ruta_pdf):
    ruta_pdf = Path(ruta_pdf)
    resultado = dict(id_documento=generar_id_documento(ruta_pdf),
                     archivo=ruta_pdf.name, tablas=[], advertencias=[],
                     errores=[], tablas_auxiliares=[])
    ocr = None
    anterior = None

    def aviso(pagina, mensaje, **extra):
        resultado['advertencias'].append(dict(pagina=pagina, mensaje=mensaje, **extra))

    with pymupdf.open(ruta_pdf) as documento, pdfplumber.open(ruta_pdf) as pdf:
        for indice, pagina in enumerate(documento):
            numero = indice + 1
            print(f'Procesando pagina {numero}/{len(documento)}')
            candidatos = []
            try:
                p = pdf.pages[indice]
                if sum(c.isalnum() for c in pagina.get_text()) >= 50:
                    for t in p.find_tables():
                        candidatos.append(dict(filas_originales=t.extract(), bbox=list(t.bbox),
                                               metodo='PDFPLUMBER', coordenadas='PDF_PT',
                                               celdas=[list(c) for c in t.cells], geometria_filas=geometria_digital(t)))
            except Exception as error:
                aviso(numero, f'Extraccion digital fallida: {error}')

            def auxiliar(t, grupo):
                filas = t['filas_originales']
                texto = ' '.join(limpiar_celda(c) for r in filas for c in r).lower()
                if any(contenida(t['bbox'], b['bbox']) for b in grupo):
                    return 'fragmento contenido en otra tabla'
                if len(filas) == 1 and 'ministerio' in texto and 'supervisi' in texto:
                    return 'encabezado institucional probable'
                return None

            principales = [t for t in candidatos if not auxiliar(t, candidatos)]
            # Una página con imágenes y texto puede contener tablas no detectadas.
            # Solo imágenes grandes: evita activar OCR por logotipos pequeños.
            area = pagina.rect.get_area()
            imagen_grande = any(pymupdf.Rect(i['bbox']).get_area() >= area * 0.12
                                for i in pagina.get_image_info())
            if not principales or imagen_grande:
                try:
                    from img2table.document import PDF
                    from img2table.ocr import TesseractOCR
                    if ocr is None:
                        ocr = TesseractOCR(n_threads=1, lang=OCR_IDIOMAS)
                    for modo in (False, True):
                        with proteger_palabras_ocr() as estadisticas:
                            grupos = PDF(src=str(ruta_pdf), pages=[indice], pdf_text_extraction=False).extract_tables(
                                ocr=ocr, implicit_rows=modo, borderless_tables=modo, min_confidence=50)
                        if estadisticas['nulos']:
                            aviso(numero, 'OCR: valores nulos tratados como texto vacio; revisar fuente',
                                  cantidad=estadisticas['nulos'], modo='AMPLIADO' if modo else 'BORDES')
                        for grupo in grupos.values():
                            for t in grupo:
                                b = t.bbox
                                candidato = dict(filas_originales=t.df.fillna('').values.tolist(),
                                    bbox=[b.x1,b.y1,b.x2,b.y2], metodo='IMG2TABLE_TESSERACT', coordenadas='IMAGEN_PX',
                                    modo_ocr='AMPLIADO' if modo else 'BORDES')
                                try:
                                    candidato['geometria_filas'] = geometria_ocr(t)
                                except Exception as error:
                                    aviso(numero, f'Geometria OCR no disponible: {error}')
                                if modo or principales:
                                    candidato['motivo_revision'] = 'Candidato complementario; verificar antes de consolidar'
                                candidatos.append(candidato)
                except Exception as error:
                    detalle = traceback.format_exc()
                    resultado['errores'].append(dict(pagina=numero, error=str(error), detalle=detalle))
                    print(f'  ERROR OCR: {error}')
                    print(detalle)

            conservadas = []
            for posicion, t in enumerate(candidatos, 1):
                filas = [[limpiar_celda(c) for c in r] for r in t['filas_originales']]
                registro = dict(t, id_tabla=f"{resultado['id_documento']}_P{numero}_T{posicion}",
                                pagina=numero, numero_tabla=posicion, filas=filas,
                                total_filas=len(filas), total_columnas=max(map(len, filas), default=0))
                grupo = [b for b in candidatos if b['coordenadas'] == t['coordenadas'] and not b.get("motivo_revision")]
                motivo = t.get("motivo_revision") or auxiliar(t, grupo)
                if motivo and t.get("motivo_revision"):
                    if any(similitud(t, x) >= 0.95 for x in conservadas):
                        motivo = "Candidato complementario similar a tabla principal"
                    aviso(numero, motivo, id_tabla=registro["id_tabla"])
                if motivo:
                    resultado['tablas_auxiliares'].append(dict(registro, motivo=motivo))
                    continue
                if not filas or not any(c for r in filas for c in r):
                    aviso(numero, 'Tabla sin texto reconocido', id_tabla=registro['id_tabla'])
                if registro['metodo'] == 'IMG2TABLE_TESSERACT':
                    aviso(numero, 'Tabla OCR: verificar valores y encabezados', id_tabla=registro['id_tabla'])
                conservadas.append(registro)
            conservadas.sort(key=lambda t: (t['bbox'][1], t['bbox'][0]))
            if anterior and conservadas:
                actual = conservadas[0]
                if (anterior['pagina'] == numero-1 and anterior['total_columnas'] == actual['total_columnas']
                    and anterior['metodo'] == actual['metodo']):
                    actual['continuacion_posible_de'] = anterior['id_tabla']
                    aviso(numero, 'Posible continuacion: no fusionada automaticamente', id_tabla=actual['id_tabla'])
            anterior = conservadas[-1] if conservadas else None
            resultado['tablas'].extend(conservadas)
            if not conservadas:
                aviso(numero, 'No se detectaron tablas de datos; revisar si corresponde')
            print(f'  Tablas detectadas: {len(conservadas)}')
    return resultado
