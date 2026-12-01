import argparse
import json
import math
import os
import tempfile
import traceback
from pathlib import Path

import numpy as np
from src.config import PRUEBAS_DIR
from src.lector_pdf import obtener_archivos_pdf
from src.extractor_tablas import extraer_tablas_documento


def normalizar(valor, ruta='$'):
    if isinstance(valor, np.ndarray):
        return normalizar(valor.tolist(), ruta)
    if isinstance(valor, np.generic):
        return normalizar(valor.item(), ruta)
    if valor is None or isinstance(valor, (str, bool, int)):
        return valor
    if isinstance(valor, float):
        if not math.isfinite(valor):
            raise ValueError(f'Numero no finito en {ruta}: {valor}')
        return valor
    if isinstance(valor, (list, tuple)):
        return [normalizar(v, f'{ruta}[{i}]') for i, v in enumerate(valor)]
    if isinstance(valor, dict):
        if any(not isinstance(k, str) for k in valor):
            raise TypeError(f'Clave no textual en {ruta}')
        return {k: normalizar(v, f'{ruta}.{k}') for k, v in valor.items()}
    raise TypeError(f'Tipo no compatible en {ruta}: {type(valor).__name__}')


def guardar_json_seguro(resultado, destino):
    destino = Path(destino)
    destino.parent.mkdir(parents=True, exist_ok=True)
    datos = normalizar(resultado)
    temporal = None
    try:
        with tempfile.NamedTemporaryFile(mode='w', encoding='utf-8',
                dir=destino.parent, suffix='.tmp', delete=False) as f:
            temporal = Path(f.name)
            json.dump(datos, f, ensure_ascii=False, indent=2, allow_nan=False)
            f.flush()
            os.fsync(f.fileno())
        with temporal.open(encoding='utf-8') as f:
            comprobado = json.load(f)
        if comprobado != datos:
            raise ValueError('El JSON guardado no coincide con los datos originales normalizados')
        os.replace(temporal, destino)
    finally:
        if temporal is not None:
            temporal.unlink(missing_ok=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--solo', help='Prefijo opcional del nombre PDF')
    args = parser.parse_args()
    archivos = [a for a in obtener_archivos_pdf() if not args.solo or a.name.startswith(args.solo)]
    print(f'PDF encontrados: {len(archivos)}')
    total_tablas = exitos = fallos = 0
    for archivo in archivos:
        print('\n' + '=' * 60)
        print(f'DOCUMENTO: {archivo.name}')
        try:
            resultado = extraer_tablas_documento(archivo)
            destino = PRUEBAS_DIR / (archivo.stem + '_' + resultado['id_documento'] + '_tablas.json')
            guardar_json_seguro(resultado, destino)
            cantidad = len(resultado['tablas'])
            total_tablas += cantidad
            exitos += 1
            print(f'Tablas extraidas: {cantidad}')
            print(f"Errores de extraccion: {len(resultado['errores'])}")
            print(f"Advertencias: {len(resultado['advertencias'])}")
            print(f'JSON VALIDO: {destino.name}')
            if resultado['errores']:
                print('ATENCION: extraccion con errores; revisar antes de consolidar')
        except Exception as error:
            fallos += 1
            print(f'ERROR DOCUMENTO {archivo.name}: {error}')
            traceback.print_exc()
    print('\n' + '=' * 60)
    print('PRUEBA DE TABLAS FINALIZADA')
    print(f'JSON guardados y validados: {exitos}')
    print(f'Documentos con fallo de procesamiento: {fallos}')
    print(f'TOTAL TABLAS EXTRAIDAS: {total_tablas}')
    return 1 if fallos or not archivos else 0


if __name__ == '__main__':
    raise SystemExit(main())
