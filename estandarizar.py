from pathlib import Path
import csv, re, unicodedata, json
from collections import defaultdict
BASE = Path(__file__).resolve().parent

def norm(s):
    return re.sub(r'[^a-z0-9]+',' ', ''.join(c for c in unicodedata.normalize('NFD',s.lower()) if not unicodedata.combining(c))).strip()
def cells(r):
    return [(r[k] or '').strip() for k in sorted((k for k in r if re.fullmatch(r'col_\d+',k)),key=lambda k:int(k[4:]))]
def meta(r):
    return {k:r.get(k,'') for k in ('id_documento','archivo','pagina','id_tabla','fila','metodo')}
def point(s):
    return bool(re.fullmatch(r'[A-Za-z][A-Za-z0-9]*(?:\s*-\s*[A-Za-z0-9]+)+\s*(?:\([^)]*\))?',s.strip()))
def coord(s):
    return re.fullmatch(r'\d+',re.sub(r'\s','',s)) is not None

def measurement(r,p,parameter,unit,value,j,**extra):
    m=re.fullmatch(r'\s*(<=|>=|<|>|≤|≥|=)?\s*([+-]?\d+(?:[,.]\d+)?)\s*',value)
    return dict(meta(r),punto=p,parametro=parameter,unidad=unit,resultado_original=value,operador=(m[1] or '=') if m else '',valor_numerico=m[2].replace(',','.') if m else '',columna_origen=j+1,estado_validacion='PENDIENTE_REVISION',**extra)


def interpretar(section, rows, a):
    # Identificar encabezados por contenido, no por nombre de archivo.
    for i, line in enumerate(a[:12]):
        h=[norm(v).replace(' ','') for v in line]
        if section.startswith('03_'):
            aliases={'punto':('codigodepunto','puntodemuestreo','codigo'), 'numero_muestras':('nrodemuestras','numerodemuestras','ndemuestras'), 'matriz':('matriz',), 'descripcion':('descripcion',), 'altitud':('altitud',), 'solicita_dirimencia':('solicitadirimencia',), 'numero':('nro','numero')}
            m={k:j for k,vs in aliases.items() for j,v in enumerate(h) if any(v.startswith(x) for x in vs)}
            if not {'punto','matriz'} <= m.keys(): continue
            for l in a[i:i+8]:
                for j,v in enumerate(l):
                    if norm(v) in ('norte','este'): m[norm(v)]=j
            context=' '.join(v for l in a[i:i+8] for v in l)
            datum=re.search(r'WGS\s*84',context,re.I); zone=re.search(r'Zona\s+(\d{1,2}[A-Z]?)',context,re.I)
            out=[]; used=set()
            for n in range(i+1,len(a)):
                l=a[n]; vals={k:l[j] if j<len(l) else '' for k,j in m.items()}
                if not point(vals['punto']) or not vals['matriz']: continue
                out.append(dict(meta(rows[n]),**vals,sistema_coordenadas=datum[0] if datum else '',zona=zone[1] if zone else '',estado_validacion='PENDIENTE_REVISION'))
                used.add(n)
            if out:return out,used
        if section.startswith('04_'):
            if not any('muestreo' in norm(v) for v in line):continue
            pj=next(j for j,v in enumerate(line) if 'muestreo' in norm(v))
            start=next((n for n in range(i+1,len(a)) if pj<len(a[n]) and point(a[n][pj])),None)
            if start is None:continue
            heads=[]
            for j in range(len(line)):
                raw=' '.join(l[j] for l in a[i+1:start] if j<len(l) and l[j]); z=norm(raw)
                if not any(x in z for x in ('temperatura','conductividad','oxigeno','caudal','ph')):continue
                u=re.search(r'\(([^()]*)\)\s*$',raw); heads.append((j,raw[:u.start()].strip() if u else raw,u[1] if u else ''))
            if len(heads)<2:continue
            out=[];used=set()
            for n in range(start,len(a)):
                l=a[n]
                if pj>=len(l) or not point(l[pj]):continue
                vals=[(j,v) for j,v in enumerate(l) if j!=pj and v]
                # Solo alinear por orden si todos los resultados estan presentes.
                if len(vals)!=len(heads):continue
                if any(not re.fullmatch(r'(?i)\s*(?:[<>≤≥=]?\s*[+-]?\d[\d ,.]*|N\.?\s*[DA]\.?|[-–—]+)\s*',v) for j,v in vals):continue
                for (hj,param,unit),(j,v) in zip(heads,vals):
                    out.append(measurement(rows[n],l[pj],param,unit,v,j,columna_encabezado=hj+1,criterio_alineacion='ORDEN_COMPLETO_REVISAR'))
                used.add(n)
            if out:return out,used
    return [],set()

def run(entrada,salida,calidad):
    salida.mkdir(parents=True,exist_ok=True); calidad.mkdir(parents=True,exist_ok=True)
    out=defaultdict(list); audit=[]; general=defaultdict(lambda:defaultdict(set)); gm={}
    def review(section,r,reason):
        audit.append(dict(meta(r),seccion=section,motivo=reason,original=json.dumps(r,ensure_ascii=False)))
    aliases={'n expediente':'expediente','cod sinada':'sinada','administrado':'administrado','unidad fiscalizable':'unidad_fiscalizable','departamento':'departamento','provincia':'provincia','distrito':'distrito','direccion y o referencia':'direccion','fecha de supervision':'fecha_supervision','fecha supervision':'fecha_supervision','fecha de la accion de supervision':'fecha_supervision','actividad':'actividad','etapa':'etapa','estado':'estado'}
    def label(s): return aliases.get(re.sub(r'\s*\d+$','',norm(s).removeprefix('none ')))
    for path in sorted(entrada.glob('*.csv')):
        section=path.stem; out[section]; groups=defaultdict(list)
        with path.open(encoding='utf-8-sig',newline='') as f:
            for r in csv.DictReader(f,delimiter=';'):
                if not r.get('id_documento'): raise ValueError(f'ID ausente: {path}')
                groups[(r['id_documento'],r.get('id_tabla',''))].append(r)
        for (doc,tid),rows in groups.items():
            a=[cells(r) for r in rows]
            if section.startswith('01_'):
                gm[doc]=meta(rows[0]); g=general[doc]
                for i,(r,line) in enumerate(zip(rows,a)):
                    for j,s in enumerate(line):
                        key=label(s)
                        if not key: continue
                        vals=[]
                        for v in line[j+1:]:
                            if label(v)==key: continue
                            if label(v): break
                            if v: vals.append(v)
                        vals=list(dict.fromkeys(vals))
                        if not vals:
                            offset=-1 if key in ('administrado','unidad_fiscalizable','expediente') else 1
                            if 0<=i+offset<len(a):
                                other=a[i+offset]; vals=list(dict.fromkeys(v for v in other if v and not label(v))) if not any(label(v) for v in other) else []
                        if len(vals)==1:g[key].add(vals[0])
                    for s in line:
                        if re.fullmatch(r'\d{3,6}-\d{4}-[A-Z]+-[A-Z]+',s):g['expediente'].add(s)
                    review(section,r,'Fuente administrativa conservada')
                continue
            if not tid:
                out[section].extend(dict(meta(r),texto=r.get('texto',''),estado_validacion='PENDIENTE_REVISION') for r in rows); continue
            nuevos, usados = interpretar(section, rows, a)
            if nuevos:
                out[section].extend(nuevos)
                for n,r in enumerate(rows):
                    review(section,r,'Encabezado o fuente interpretada; verificar alineacion')
                    if n not in usados:
                        out[section].append(dict(r,estado_validacion='SIN_ESTRUCTURAR'))
                continue
            if section.startswith(('02_','03_','06_')):
                geo=[]
                for r,line in zip(rows,a):
                    non=[v for v in line if v]; nums=[v for v in non if coord(v)]
                    if len(non)>=4 and len(nums)>=3 and all(coord(v) for v in non[-3:]) and len(re.sub(r'\s','',non[-3]))==7 and len(re.sub(r'\s','',non[-2]))==6: geo.append((r,non))
                if geo:
                    target='02_informacion_preliminar' if section.startswith('06_') else section
                    for r,non in geo:
                        prefix=non[:-3]; number=prefix.pop(0) if prefix and coord(prefix[0]) else ''
                        if target.startswith('03_'):
                            review(section,r,'Muestreo: encabezados y coordenadas requieren validacion')
                            out[target].append(dict(meta(r),numero=number,punto=prefix[0] if prefix else '',detalle_original=' | '.join(prefix[1:]),norte=non[-3],este=non[-2],altitud=non[-1],estado_validacion='PENDIENTE_REVISION'))
                        else:out[target].append(dict(meta(r),numero=number,componente=' | '.join(prefix),norte=non[-3],este=non[-2],altitud=non[-1],estado_validacion='PENDIENTE_REVISION'))
                    for r in rows:review(section,r,'Fuente geografica; revisar encabezados y reclasificacion')
                    continue
            if section.startswith(('04_','05_')):
                header=a[0]; stations={j:v for j,v in enumerate(header) if point(v)}
                if stations and any('parametro' in norm(v) for line in a[1:5] for v in line):
                    for r,line in zip(rows[1:],a[1:]):
                        if not line or not line[0] or 'parametro' in norm(line[0]) or not line[1]:continue
                        for j,p in stations.items():
                            if j<len(line) and line[j]:out[section].append(measurement(r,p,line[0],line[1],line[j],j))
                    for r in rows:review(section,r,'Fuente vertical; verificar normas, grupos y alineacion')
                    continue
                if 'muestreo' in norm(header[0]) and norm(' '.join(header[1:])) != 'parametros' and any(point(line[0]) for line in a[1:] if line):
                    # Solo mapear columnas cuando los encabezados y valores coinciden exactamente.
                    for r,line in zip(rows[1:],a[1:]):
                        if not line or not point(line[0]):continue
                        for j,v in enumerate(line[1:],1):
                            if not v:continue
                            h=header[j] if j<len(header) else ''
                            if not h or norm(h)=='parametros':continue
                            u=re.search(r'\(([^()]*)\)\s*$',h)
                            out[section].append(measurement(r,line[0],h[:u.start()].strip() if u else h,u[1] if u else '',v,j))
                    for r in rows:review(section,r,'Fuente horizontal; revisar columnas desplazadas y unidades')
                    continue
            for r in rows:
                out[section].append(dict(r,estado_validacion='SIN_ESTRUCTURAR')); review(section,r,'Formato no reconocido; conservado completo')
    for doc,g in general.items():
        row=dict(gm[doc]); issues=[]
        for key in dict.fromkeys(aliases.values()):
            vals=g[key]; row[key]=next(iter(vals)) if len(vals)==1 else ''
            if len(vals)!=1:issues.append(key+': '+('ambiguo' if vals else 'ausente'))
        row.update(observaciones=' | '.join(issues),estado_validacion='PENDIENTE_REVISION'); out['01_informacion_general'].append(row)
    def write(path,rows):
        fields=list(dict.fromkeys(k for r in rows for k in r)) or ['id_documento','estado_validacion']
        with path.open('w',encoding='utf-8-sig',newline='') as f:
            w=csv.DictWriter(f,fieldnames=fields,delimiter=';');w.writeheader();w.writerows(rows)
    for section,rows in sorted(out.items()):
        write(salida/(section+'.csv'),rows);print(section,len(rows),'registros')
    write(calidad/'revision_estandarizacion.csv',audit)
    print('Filas fuente para revision:',len(audit))
if __name__=='__main__':
    run(BASE/'04_CSV_CONSOLIDADO',BASE/'07_CSV_ESTANDARIZADO',BASE/'05_CONTROL_CALIDAD')
