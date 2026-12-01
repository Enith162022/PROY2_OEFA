from pathlib import Path
import csv, json, re, unicodedata, hashlib
from collections import defaultdict

BASE = Path(__file__).resolve().parent
NOMBRES = ['01_informacion_general','02_informacion_preliminar','03_muestreo_ambiental','04_resultados_campo','05_resultados_laboratorio','06_informacion_adicional']
PATRONES = ['informacion general','informacion preliminar de la supervision','muestreo ambiental','resultados de campo','resultados de laboratorio']

def norm(s):
    return ' '.join(''.join(c for c in unicodedata.normalize('NFD',str(s).lower()) if not unicodedata.combining(c)).split())

def encabezado(s):
    n=norm(s)
    for i,pat in enumerate(PATRONES):
        if re.fullmatch(r'[ihl1v0-9.,\s]*'+pat+r'[\d.!?\s]*',n): return NOMBRES[i]
    m=re.fullmatch(r'\s*(?:[IVXLCDM]+(?:\.\d+)*|\d+(?:\.\d+)*)[.)]\s+([A-ZÁÉÍÓÚÑ][^\n]{4,100})',s.strip())
    if m and m[1].isupper() and len(m[1].split())<=12 and not re.search(r'\d|[;:=]',m[1]):
        slug=re.sub(r'[^a-z0-9]+','_',norm(m[1])).strip('_')
        return 'extra_'+slug[:80]+'_'+hashlib.sha256(slug.encode()).hexdigest()[:8]
    return None

def clasificar(t):
    filas=filas_de(t); cab=norm(' '.join(str(c if c is not None else '') for r in filas[:8] for c in r)); compacto=re.sub(r'\s+','',cab)
    if 'expediente' in cab and 'administrado' in cab: return NOMBRES[0]
    if 'componentes' in cab or 'puntos de incidencia' in cab: return NOMBRES[1]
    if 'matriz' in cab and ('coordenadas' in cab or 'descripcion' in cab): return NOMBRES[2]
    if 'temperatura' in compacto and ('conductividad' in compacto or 'ph' in compacto): return NOMBRES[3]
    if ('parametros' in compacto and 'unidad' in compacto) or ('muestreo' in cab and 'total' in cab): return NOMBRES[4]
    return None


def filas_de(t):
    return t.get('filas_reconstruidas', t.get('filas', []))

def firma(r):
    return tuple(norm(c) for c in r if c is not None and str(c).strip())

def evaluar_auxiliar(t, principales):
    filas = filas_de(t)
    motivo = norm(t.get('motivo', ''))
    if 'encabezado institucional' in motivo:
        return 'INSTITUCIONAL', None
    if 'fragmento contenido' in motivo:
        return 'FRAGMENTO_REVISAR', None
    s = clasificar(t)
    if s not in NOMBRES[2:5]:
        texto = norm(' '.join(str(c) for r in filas for c in r if c is not None))
        if ('agua superficial' in texto or 'punto de muestreo' in texto or 'captacion' in texto) and any(re.search(r'\\b\\d[ ]?\\d{3}[ ]?\\d{3}\\b',str(c)) for r in filas for c in r):
            s = NOMBRES[2]
        elif sum(bool(r and re.search(r'[a-z]+(?:-[a-z0-9]+)+',norm(r[0])) and sum(bool(re.fullmatch(r'\\d+(?:[.,]\\d+)?',str(c).strip())) for c in r[1:])>=3) for r in filas)>=2:
            s = NOMBRES[3]
        else:
            return 'REVISAR_SIN_ENCABEZADO', None
    mismas = [x for x in principales if x['pagina'] == t['pagina']]
    if any(t['id_tabla'] == x['id_tabla'] for x in principales):
        return 'ID_DUPLICADO', s
    firmas = {firma(r) for x in mismas for r in filas_de(x) if firma(r)}
    if any(firma(r) in firmas for r in filas if firma(r)):
        return 'REVISAR_COINCIDENCIA', s
    # Sin geometria comparable no se puede descartar solapamiento.
    for x in mismas:
        a, b = t.get('bbox'), x.get('bbox')
        if not a or not b or len(a)!=4 or len(b)!=4 or not t.get('coordenadas') or t.get('coordenadas') != x.get('coordenadas'):
            return 'REVISAR_GEOMETRIA', s
        if min(a[2],b[2]) > max(a[0],b[0]) and min(a[3],b[3]) > max(a[1],b[1]):
            return 'REVISAR_SOLAPAMIENTO', s
    # Una tabla OCR puede contener varias mediciones en una celda.
    # No incorporar sin validacion de estructura y contenido.
    return 'CANDIDATA_TECNICA_REVISAR', s

def main():
    md,jd,cd,qc=[BASE/x for x in ['02_MARKDOWN_PROCESADO','03_JSON_ESTRUCTURADO','04_CSV_CONSOLIDADO','05_CONTROL_CALIDAD']]
    for p in (md,jd,cd,qc): p.mkdir(exist_ok=True)
    datos=defaultdict(list); control=[]; vistos=set(); revision_aux=[]
    rutas=sorted((BASE/'03_JSON_ESTRUCTURADO').glob('*_tablas_reconstruido.json'))
    if not rutas: raise SystemExit('No se encontraron JSON de tablas; no se modificaron los CSV.')
    for ruta in rutas:
        d=json.loads(ruta.read_text(encoding='utf-8')); ident=d['id_documento']; archivo=d['archivo']
        if ident in vistos: raise ValueError('JSON duplicado para '+ident)
        vistos.add(ident); txt=BASE/'06_PRUEBAS'/f'{ident}.txt'
        bloques=defaultdict(list); secciones=defaultdict(list); pagina=0; sec=NOMBRES[5]
        if txt.exists():
            for linea in txt.read_text(encoding='utf-8').splitlines():
                m=re.fullmatch(r'PAGINA: (\d+)',linea)
                if m: pagina=int(m[1]); continue
                if not pagina or not linea.strip() or linea.startswith(('====','METODO:')): continue
                h=encabezado(linea)
                if h: sec=h
                bloques[pagina,sec].append(linea)
                if sec not in secciones[pagina]: secciones[pagina].append(sec)
        else: control.append(dict(archivo=archivo,aviso='TXT faltante; se conservan las tablas'))
        tablas=[]; excluidas=[]; prev={}; conteo=defaultdict(int)
        for t in sorted(d['tablas'],key=lambda t:(t['pagina'],t['numero_tabla'])):
            filas=filas_de(t); p=t['pagina']; tid=t['id_tabla']; contenido=norm(' '.join(str(c if c is not None else '') for r in filas for c in r))
            if t['total_filas']<=2 and ('organismo de evaluacion y fiscalizacion' in contenido or 'direccion de supervision ambiental en energia y minas' in contenido):
                excluidas.append(t); continue
            s=clasificar(t); motivo='encabezado de tabla'
            anterior=prev.get(t.get('continuacion_posible_de'))
            if not s and anterior: s=anterior; motivo='continuacion posible; revisar'
            candidatos=secciones[p]
            if not s:
                s=candidatos[0] if len(candidatos)==1 else NOMBRES[5]; motivo='contexto de pagina; revisar' if len(candidatos)==1 else 'seccion ambigua; revisar'
            if s not in candidatos or 'revisar' in motivo: control.append(dict(archivo=archivo,tabla=tid,pagina=p,aviso=motivo,seccion=s))
            prev[tid]=s; conteo[s]+=1; tablas.append(dict(t,seccion=s,clasificacion=motivo))
            for n,r in enumerate(filas,1):
                if any(str(c if c is not None else '').strip() for c in r): datos[s].append(dict(id_documento=ident,archivo=archivo,pagina=p,id_tabla=tid,fila=n,metodo=t['metodo'],tipo='tabla',clasificacion=motivo,**{f'col_{i+1}':c for i,c in enumerate(r)}))
        for t in d.get('tablas_auxiliares', []):
            estado, sugerida = evaluar_auxiliar(t, d['tablas'])
            revision_aux.append(dict(archivo=archivo,id_documento=ident,pagina=t['pagina'],id_tabla=t['id_tabla'],estado=estado,seccion_sugerida=sugerida or '',motivo=t.get('motivo',''),filas=filas_de(t)))
        print('  Auxiliares evaluadas:',len(d.get('tablas_auxiliares', [])))
        for (p,s),ls in bloques.items(): datos[s].append(dict(id_documento=ident,archivo=archivo,pagina=p,tipo='texto',texto='\n'.join(ls)))
        for s in {k[1] for k in bloques}-{NOMBRES[5]}:
            if not conteo[s]: control.append(dict(archivo=archivo,aviso=s+': texto presente sin tabla clasificada'))
        control.extend(dict(e,archivo=archivo) for e in d.get('errores',[])+d.get('advertencias',[]))
        salida=dict(id_documento=ident,archivo=archivo,tablas=tablas,tablas_institucionales=excluidas,tablas_auxiliares=d.get('tablas_auxiliares',[]),bloques=[dict(pagina=p,seccion=s,texto='\n'.join(ls)) for (p,s),ls in bloques.items()])
        (jd/f'{Path(archivo).stem}_{ident}.json').write_text(json.dumps(salida,ensure_ascii=False,separators=(',',':')),encoding='utf-8')
        partes=[f'# {archivo}']
        for (p,s),ls in bloques.items(): partes.extend([f'\n## {s} - pagina {p}','\n'.join(ls)])
        for t in tablas:
            partes.append(f"\n## {t['seccion']} - {t['id_tabla']}")
            ancho=max(map(len,filas_de(t)),default=0)
            partes.extend(['| '+' | '.join(f'Col {i+1}' for i in range(ancho))+' |','| '+' | '.join(['---']*ancho)+' |'])
            for r in filas_de(t):
                if any(str(c if c is not None else '').strip() for c in r): partes.append('| '+' | '.join(str(c if c is not None else '').replace('|','\\|').replace('\n','<br>') for c in r+['']*(ancho-len(r)))+' |')
        (md/f'{Path(archivo).stem}_{ident}.md').write_text('\n'.join(partes),encoding='utf-8')
        print(archivo,':',len(tablas),'tablas conservadas;',len(excluidas),'institucionales;',len(d.get('tablas_auxiliares',[])),'auxiliares')
    campos=['id_documento','archivo','pagina','id_tabla','fila','metodo','tipo','clasificacion','texto']
    for nombre in NOMBRES+sorted(set(datos)-set(NOMBRES)):
        filas=datos[nombre]; ancho=max((int(k[4:]) for r in filas for k in r if k.startswith('col_')),default=0)
        with (cd/f'{nombre}.csv').open('w',encoding='utf-8-sig',newline='') as f:
            w=csv.DictWriter(f,fieldnames=campos+[f'col_{i+1}' for i in range(ancho)],delimiter=';'); w.writeheader(); w.writerows(filas)
        print(nombre,':',len(filas),'registros')
    (qc/'revision_consolidacion.json').write_text(json.dumps(control,ensure_ascii=False,indent=2),encoding='utf-8')
    (qc/'revision_auxiliares_consolidacion.json').write_text(json.dumps(revision_aux,ensure_ascii=False,indent=2),encoding='utf-8')
    print('Auxiliares evaluadas:',len(revision_aux))
    print('CONSOLIDACION FINALIZADA')

if __name__=='__main__': main()
