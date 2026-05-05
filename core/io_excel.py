"""
core/io_excel.py
================
Lectura y escritura de archivos Excel para LBEn.
Soporta Análisis Exploratorio, Modelo M1, M2 y M3.
"""

import os
import shutil
from tkinter import filedialog, messagebox
from datetime import datetime
import pandas as pd
import numpy as np
from openpyxl import load_workbook
from openpyxl.styles import Font, PatternFill, Alignment
from openpyxl.utils import get_column_letter
import sys


def _get_data_dir():
    if hasattr(sys, '_MEIPASS'):
        return os.path.join(sys._MEIPASS, "data")
    return os.path.join(os.path.dirname(__file__), "..", "data")


# ── Rutas a plantillas ────────────────────────────────────────────────────────
_DIR_DATA = _get_data_dir()
_PLANTILLA_M1 = os.path.join(_DIR_DATA, "Plantilla_LBEn_M1_modelo.xlsx")
_PLANTILLA_M2 = os.path.join(_DIR_DATA, "Plantilla_LBEn_M2_modelo.xlsx")
_PLANTILLA_M3 = os.path.join(_DIR_DATA, "Plantilla_LBEn_M3_modelo.xlsx")
_PLANTILLA_EXPLORATORIA = os.path.join(
    _DIR_DATA, "plantilla_exploracion_modelo.xlsx")

# ═══════════════════════════════════════════════════════════════════════════════
# A — GENERACIÓN DE PLANTILLAS
# ═══════════════════════════════════════════════════════════════════════════════


def generar_plantilla_exploratoria(nombre_proyecto, fecha_ini, fecha_fin, var_dep, vars_ind):
    if not os.path.exists(_PLANTILLA_EXPLORATORIA):
        messagebox.showerror("Error", f"No se encontró la plantilla.")
        return False
    nombre_archivo = f"exploracion_{_limpiar_nombre(nombre_proyecto)}.xlsx"
    ruta_destino = filedialog.asksaveasfilename(
        defaultextension=".xlsx", initialfile=nombre_archivo)
    if not ruta_destino:
        return False
    shutil.copy2(_PLANTILLA_EXPLORATORIA, ruta_destino)
    try:
        wb = load_workbook(ruta_destino)
        _escribir_hoja_periodo(wb, fecha_ini, fecha_fin, var_dep, vars_ind)
        wb.save(ruta_destino)
        messagebox.showinfo("Éxito", "Plantilla generada.")
        return True
    except Exception as e:
        messagebox.showerror("Error", str(e))
        return False


def generar_plantilla_m1(data: dict) -> bool:
    return _generar_plantilla_generic(_PLANTILLA_M1, f"M1_{_limpiar_nombre(data['nombre'])}.xlsx", data, 1)


def generar_plantilla_m2(data: dict) -> bool:
    return _generar_plantilla_generic(_PLANTILLA_M2, f"M2_{_limpiar_nombre(data['nombre'])}.xlsx", data, 2)


def generar_plantilla_m3(data: dict) -> bool:
    return _generar_plantilla_generic(_PLANTILLA_M3, f"M3_{_limpiar_nombre(data['nombre'])}.xlsx", data, 3)


def _generar_plantilla_generic(path_tpl, default_name, data, mod_num):
    if not os.path.exists(path_tpl):
        messagebox.showerror("Error", "No se encontró la plantilla.")
        return False
    ruta_destino = filedialog.asksaveasfilename(
        defaultextension=".xlsx", initialfile=default_name)
    if not ruta_destino:
        return False
    try:
        shutil.copy2(path_tpl, ruta_destino)
        wb = load_workbook(ruta_destino)
        if mod_num == 1:
            _escribir_m1_identificacion(wb, data)
            _escribir_m1_periodo_base(wb, data)
            _escribir_m1_monitoreo(wb, data)
        elif mod_num == 2:
            _escribir_m2_identificacion(wb, data)
            _escribir_m1_periodo_base(wb, data)
            _escribir_m1_monitoreo(wb, data)
        elif mod_num == 3:
            _escribir_m3_identificacion(wb, data)
            _escribir_m3_hojas_datos(wb, data, "Período_Base")
            _escribir_m3_hojas_datos(wb, data, "Monitoreo")
        wb.save(ruta_destino)
        messagebox.showinfo("Éxito", "Plantilla generada.")
        return True
    except Exception as e:
        messagebox.showerror("Error", str(e))
        return False

# ── Helpers Escritura de Plantilla ──────────────────────────────────────────


def _escribir_m1_identificacion(wb, data):
    ws = wb["Modelo_LBEn"]
    ws["D5"] = data["nombre"]
    ws["D6"] = data["fuente"]
    ws["D7"] = data["unidad"]
    ws["D8"] = data.get("zona")
    ws["D9"] = data.get("area")


def _escribir_m1_periodo_base(wb, data):
    ws = wb["Período_Base"]
    fechas = _generar_fechas_mensuales(data["pb_ini"], data["pb_fin"])
    for i, f_str in enumerate(fechas):
        ws[f"B{8+i}"] = f_str


def _escribir_m2_identificacion(wb, data):
    _escribir_m1_identificacion(wb, data)
    ws = wb["Modelo_LBEn"]
    ws["D10"] = data.get("var_relevante_nom")
    ws["D11"] = data.get("var_relevante_uni")


def _escribir_m3_identificacion(wb, data):
    _escribir_m1_identificacion(wb, data)
    ws = wb["Modelo_LBEn"]
    vars_ind = data.get("vars_ind", [])
    for i in range(5):
        # B10:C10 combinadas → escribir en B (celda maestra)
        ws[f"B{10+i}"] = vars_ind[i] if i < len(vars_ind) else "—"


def _escribir_m3_hojas_datos(wb, data, sheet_name):
    ws = wb[sheet_name]
    vars_ind = data.get("vars_ind", [])
    for i in range(5):
        col_let = get_column_letter(5 + i)   # E=Var1, F=Var2, ..., I=Var5
        if i < len(vars_ind):
            ws[f"{col_let}6"].value = vars_ind[i]
        else:
            ws[f"{col_let}6"].value = "—"
            ws.column_dimensions[col_let].hidden = True
    f_ini = data["pb_ini"] if sheet_name == "Período_Base" else data["pr_ini"]
    f_fin = data["pb_fin"] if sheet_name == "Período_Base" else "12/2050"
    fechas = _generar_fechas_mensuales(f_ini, f_fin)
    for i, f_str in enumerate(fechas):
        ws[f"B{8+i}"] = f_str


def _escribir_m1_monitoreo(wb, data):
    ws = wb["Monitoreo"]
    fechas = _generar_fechas_mensuales(data["pr_ini"], data["pr_fin"])
    for i, f_str in enumerate(fechas):
        ws[f"B{8+i}"] = f_str


def _escribir_hoja_periodo(wb, f_ini, f_fin, var_dep, vars_ind):
    ws = wb["Periodo_Análisis"]
    ws["C6"] = var_dep
    for i, var in enumerate(vars_ind or []):
        col = get_column_letter(4 + i)
        ws[f"{col}6"] = var
    fechas = _generar_fechas_mensuales(f_ini, f_fin)
    for i, f_str in enumerate(fechas):
        ws[f"B{8+i}"] = f_str


def _generar_fechas_mensuales(f_ini, f_fin):
    meses_es = {1: "Ene", 2: "Feb", 3: "Mar", 4: "Abr", 5: "May", 6: "Jun",
                7: "Jul", 8: "Ago", 9: "Sep", 10: "Oct", 11: "Nov", 12: "Dic"}
    try:
        ini = datetime.strptime(f_ini, "%m/%Y")
        fin = datetime.strptime(f_fin, "%m/%Y")
        res = []
        curr = ini
        while curr <= fin:
            res.append(f"{meses_es[curr.month]}-{curr.year}")
            if curr.month == 12:
                curr = curr.replace(year=curr.year+1, month=1)
            else:
                curr = curr.replace(month=curr.month+1)
        return res
    except:
        return []


def _limpiar_nombre(n):
    import re
    return re.sub(r"[^\w\s-]", "", n.strip().lower()).replace(" ", "_")[:50]


def _clean_num(val):
    """Limpia strings numéricos con comas de miles y puntos decimales."""
    if val is None:
        return 0.0
    if isinstance(val, (int, float)):
        return float(val)
    try:
        # Ejemplo: "1,020.00" -> "1020.00"
        s = str(val).replace(",", "").strip()
        return float(s)
    except:
        return 0.0

# ═══════════════════════════════════════════════════════════════════════════════
# B — LECTURA DE DATOS
# ═══════════════════════════════════════════════════════════════════════════════


def leer_excel_exploratorio(path):
    wb = load_workbook(path, data_only=True)
    ws = wb["Periodo_Análisis"]
    headers = []
    c = 2
    while True:
        v = ws.cell(row=6, column=c).value
        if not v:
            break
        headers.append(str(v).strip())
        c += 1
    datos = []
    r = 8
    while True:
        fv = ws.cell(row=r, column=2).value
        if not fv:
            break
        row = {"Fecha": str(fv)}
        for i, h in enumerate(headers[1:]):
            row[h] = ws.cell(row=r, column=3+i).value
        datos.append(row)
        r += 1
    df = pd.DataFrame(datos)
    return df, {"var_dep": headers[1], "vars_ind": headers[2:]}, []


def leer_excel_m1(path):
    wb = load_workbook(path, data_only=True)
    df_b = _leer_hoja_datos_generica(wb["Período_Base"])
    df_m = _leer_hoja_datos_generica(wb["Monitoreo"])
    ws_mod = wb["Modelo_LBEn"]
    meta = {
        "entidad": ws_mod["D5"].value,
        "fuente":  ws_mod["D6"].value,
        "unidad":  ws_mod["D7"].value,
        "zona":    ws_mod["D8"].value,
        "area":    ws_mod["D9"].value,
    }
    return df_b, df_m, meta, []


def leer_excel_m2(path):
    df_b, df_m, meta, err = leer_excel_m1(path)
    wb = load_workbook(path, data_only=True)
    ws_mod = wb["Modelo_LBEn"]
    meta.update({
        "var_relevante_nom": ws_mod["D10"].value,
        "var_relevante_uni": ws_mod["D11"].value
    })
    return df_b, df_m, meta, err


def _leer_hoja_datos_generica(ws):
    headers = ["Fecha"]
    for c in range(3, 15):
        v = ws.cell(row=6, column=c).value
        if v:
            headers.append(str(v).strip())
        else:
            break

    datos_completos = []

    idx_excluir = None
    for i, h in enumerate(headers):
        if h and "exclu" in h.lower():
            idx_excluir = i
            break

    for r in range(8, 2000):
        fecha_v = ws.cell(row=r, column=2).value
        if not fecha_v:
            break

        row = {"Fecha": str(fecha_v)}
        excluir = False

        for i, h in enumerate(headers[1:]):
            val = ws.cell(row=r, column=3 + i).value
            h_lower = str(h).lower()

            if idx_excluir is not None and (i + 1) == idx_excluir:
                if str(val).strip().lower() in ["si", "sí", "x", "1", "true"]:
                    excluir = True
                # ← guardar el valor original en la columna para que el motor lo lea
                row[h] = "SI" if excluir else "NO"

            elif "ajuste" in h_lower:
                if val is None:
                    row[h] = ""
                else:
                    txt = str(val).strip().lower()
                    txt = txt.replace("í", "i").replace(
                        "á", "a").replace("é", "e")
                    row[h] = "SI" if txt in [
                        "si", "s", "x", "true", "1"] else "NO"
            else:
                row[h] = _clean_num(val)

        # ← guardar SIEMPRE, excluidas y no excluidas
        datos_completos.append(row)

    if len(headers) < 2:
        return pd.DataFrame()

    col_consumo = headers[1]
    last_idx = -1
    for i, d in enumerate(datos_completos):
        # solo contar filas NO excluidas para el truncado
        if d.get(col_consumo, 0) > 0:
            last_idx = i

    if last_idx != -1:
        return pd.DataFrame(datos_completos[:last_idx + 1])

    return pd.DataFrame()

# ═══════════════════════════════════════════════════════════════════════════════
# C — ESCRITURA DE RESULTADOS
# ═══════════════════════════════════════════════════════════════════════════════


def escribir_resultados_exploratorios(path, rec, just, tabla, config):
    try:
        wb = load_workbook(path)

        # 1. Hoja de Instrucciones (Configuración)
        if "Instrucciones" in wb.sheetnames:
            ws_inst = wb["Instrucciones"]
            ws_inst["C11"] = config.get("var_dep", "No definida")
            ws_inst["C12"] = ", ".join(config.get("vars_ind", []))
            ws_inst["C13"] = f"{config.get('f_ini','?')} a {config.get('f_fin','?')}"

        # 2. Hoja Modelo_LBEn
        ws_mod = wb["Modelo_LBEn"]
        ws_mod["C5"] = rec
        ws_mod["C6"] = "Mayor correlación estadística (Pearson r) y p-valor < 0.05"
        ws_mod["C7"] = just

        # Tabla de resultados (Ranking) - comienza en fila 12
        # B=Var, C=r, D=p, E=Sig, F=Grado, G=Interpretacion, H=Sugerencia
        for i, row in enumerate(tabla):
            f = 12 + i
            r_val = row.get("r_pearson", 0)
            p_val = row.get("p_valor", 1.0)
            sig = "Sí" if p_val < 0.05 else "No"

            # Grado de influencia
            r_abs = abs(r_val)
            if r_abs >= 0.8:
                grado = "Muy Alto"
            elif r_abs >= 0.6:
                grado = "Alto"
            elif r_abs >= 0.4:
                grado = "Moderado"
            else:
                grado = "Bajo"

            # Interpretación
            interp = row.get("interpretacion", "")
            if not interp:
                interp = "Recomendada para el modelo" if sig == "Sí" and r_abs > 0.6 else "Poca influencia detectada"
                if sig == "No":
                    interp = "No representativa estadísticamente"

            # Sugerencia (viene del motor, o fallback)
            sug = row.get("sugerencia", "Incluir" if sig ==
                          "Sí" else "Excluir")

            ws_mod.cell(row=f, column=2, value=row.get("variable"))
            ws_mod.cell(row=f, column=3, value=r_val)
            ws_mod.cell(row=f, column=4, value=p_val)
            ws_mod.cell(row=f, column=5, value=sig)
            ws_mod.cell(row=f, column=6, value=grado)
            ws_mod.cell(row=f, column=7, value=interp)
            ws_mod.cell(row=f, column=8, value=sug)

        wb.save(path)
        return True
    except Exception as e:
        print(f"Error escribiendo Excel: {e}, El archivo probablemente está abierto en Excel u otro programa.\n"
            "Ciérrelo e intente de nuevo")
        return False


def escribir_resultados_m1(path, df_lben, df_mon, df_base_f, df_excluidos, meta, config):
    if not os.path.exists(path):
        return False

    wb = load_workbook(path)
    fmt = "#,##0.00"
    fmt_pct = "0.0%"

    # ── 1. Hoja Modelo_LBEn ─────────────────────────────────────
    ws_mod = wb["Modelo_LBEn"]

    ws_mod["D5"] = config.get("nombre", "")
    ws_mod["D6"] = config.get("fuente", "")
    ws_mod["D7"] = config.get("unidad", "")
    ws_mod["D8"] = config.get("zona", "")
    ws_mod["D9"] = config.get("area", "")

    ws_mod["K5"] = "M1 (Consumo Absoluto)"
    ws_mod["M5"] = config.get("pb_ini", "")
    ws_mod["M6"] = config.get("pb_fin", "")

    ws_mod["K6"].value = int(meta.get("n_inicial", 0))
    ws_mod["K7"].value = int(meta.get("n_filt_est", 0))
    ws_mod["K8"].value = int(meta.get("n_filt_man", 0))
    ws_mod["K9"].value = int(meta.get("n_final", 0))
    ws_mod["K10"].value = round(meta.get("fiabilidad", 0), 2)
    ws_mod["K10"].number_format = fmt

    ws_mod["M7"].value = meta.get("consumo_promedio_anual", 0)
    ws_mod["M7"].number_format = fmt
    ws_mod["M8"].value = meta.get("potencial_ahorro_kwh", 0)
    ws_mod["M8"].number_format = fmt
    ws_mod["M9"].value = meta.get("potencial_ahorro_pct", 0) / 100
    ws_mod["M9"].number_format = fmt_pct
    ws_mod["M10"].value = meta.get(
        "meta_15", meta.get("consumo_promedio_anual", 0) * 0.15)
    ws_mod["M10"].number_format = fmt

    meses_orden = ["Enero", "Febrero", "Marzo", "Abril", "Mayo", "Junio",
                   "Julio", "Agosto", "Septiembre", "Octubre", "Noviembre", "Diciembre"]

    if df_lben is not None and not df_lben.empty:
        lben_dict = {}
        for _, row in df_lben.iterrows():
            mes_nom = str(row.get("mes", "")).strip()
            lben_dict[mes_nom] = row

        for i, mes in enumerate(meses_orden):
            fila = 16 + i
            r = lben_dict.get(mes, None)
            if r is not None:
                lben_val = float(r.get("lben", 0) or 0)
                n_usados = int(r.get("n_usados", 0) or 0)
                lim_inf = float(r.get("lim_inf", 0) or 0)
                lim_sup = float(r.get("lim_sup", 0) or 0)
                min_hist = float(r.get("min_hist", 0) or 0)
                ahorro_kwh = lben_val - min_hist
                ahorro_pct = (ahorro_kwh / lben_val *
                              100) if lben_val > 0 else 0

                # Tabla LBEn Mensual
                ws_mod.cell(row=fila, column=3).value = lben_val
                ws_mod.cell(row=fila, column=3).number_format = fmt
                ws_mod.cell(row=fila, column=4).value = n_usados
                ws_mod.cell(row=fila, column=5).value = lim_inf
                ws_mod.cell(row=fila, column=5).number_format = fmt
                ws_mod.cell(row=fila, column=6).value = lim_sup
                ws_mod.cell(row=fila, column=6).number_format = fmt

                # Tabla Ahorro Potencial
                ws_mod.cell(row=fila, column=10).value = lben_val
                ws_mod.cell(row=fila, column=10).number_format = fmt
                ws_mod.cell(row=fila, column=11).value = min_hist
                ws_mod.cell(row=fila, column=11).number_format = fmt
                ws_mod.cell(row=fila, column=12).value = ahorro_kwh
                ws_mod.cell(row=fila, column=12).number_format = fmt
                ws_mod.cell(row=fila, column=13).value = ahorro_pct / 100
                ws_mod.cell(row=fila, column=13).number_format = fmt_pct

        # ── Fila 28: PROMEDIO ANUAL ──
        filas_validas = [(float(r.get("lben", 0) or 0), float(r.get("min_hist", 0) or 0))
                         for _, r in df_lben.iterrows()
                         if float(r.get("lben", 0) or 0) > 0]

        if filas_validas:
            sum_lben = sum(l for l, _ in filas_validas)
            sum_min = sum(m for _, m in filas_validas)
            sum_ahorro = sum_lben - sum_min
            pct_anual = (sum_ahorro / sum_lben * 100) if sum_lben > 0 else 0

            ws_mod.cell(row=28, column=10).value = sum_lben
            ws_mod.cell(row=28, column=10).number_format = fmt
            ws_mod.cell(row=28, column=11).value = sum_min
            ws_mod.cell(row=28, column=11).number_format = fmt
            ws_mod.cell(row=28, column=12).value = sum_ahorro
            ws_mod.cell(row=28, column=12).number_format = fmt
            ws_mod.cell(row=28, column=13).value = pct_anual / 100
            ws_mod.cell(row=28, column=13).number_format = fmt_pct

    # ── Datos excluidos (fila 35+) ──
    if df_excluidos is not None and not df_excluidos.empty:
        for i, row in df_excluidos.reset_index(drop=True).iterrows():
            fila = 35 + i
            ws_mod.cell(row=fila, column=2).value = str(row.get("Fecha", ""))
            ws_mod.cell(row=fila, column=4).value = float(
                pd.to_numeric(row.get("Consumo", 0), errors="coerce") or 0)
            ws_mod.cell(row=fila, column=4).number_format = fmt

    # ── 2. Hoja Período_Base ────────────────────────────
    if df_base_f is not None and not df_base_f.empty:
        ws_base = wb["Período_Base"]

        # 🔑 filas excluidas reales del Excel
        filas_excluidas = _filas_excluidas(ws_base)

        # 🔑 mapa por fecha
        df_base_tmp = df_base_f.copy()
        df_base_tmp["Fecha"] = df_base_tmp["Fecha"].astype(str).str.strip()
        mapa = {row["Fecha"]: row for _, row in df_base_tmp.iterrows()}

        for fila_excel in range(8, 2000):
            fecha = ws_base.cell(row=fila_excel, column=2).value
            if not fecha:
                break

            fecha_str = str(fecha).strip()

            # 🔴 1. SI ESTÁ EXCLUIDA → LIMPIAR Y NO ESCRIBIR
            if fila_excel in filas_excluidas:
                ws_base.cell(row=fila_excel, column=11).value = None
                ws_base.cell(row=fila_excel, column=12).value = None
                continue

            # 🔴 2. SI NO EXISTE EN DF → también limpiar
            if fecha_str not in mapa:
                ws_base.cell(row=fila_excel, column=11).value = None
                ws_base.cell(row=fila_excel, column=12).value = None
                continue

            # ✅ 3. ESCRIBIR SOLO SI ES VÁLIDA
            row = mapa[fecha_str]

            ws_base.cell(row=fila_excel, column=11).value = row.get("Normalizado", 0)
            ws_base.cell(row=fila_excel, column=11).number_format = fmt

            ws_base.cell(row=fila_excel, column=12).value = row.get("Ajustado", 0)
            ws_base.cell(row=fila_excel, column=12).number_format = fmt

    # ── 3. Hoja Monitoreo ───────────────────────────────────────
    if df_mon is not None and not df_mon.empty:
        ws_mon = wb["Monitoreo"]
        filas_excluidas = _filas_excluidas(ws_mon)
        idx_df = 0
        df_mon_tmp = df_mon.reset_index(drop=True)

        for fila_excel in range(8, 2000):
            if fila_excel in filas_excluidas:
                continue
            fecha = ws_mon.cell(row=fila_excel, column=2).value
            if not fecha:
                continue
            if idx_df >= len(df_mon_tmp):
                continue

            row = df_mon_tmp.iloc[idx_df]
            idx_df += 1

            ws_mon.cell(row=fila_excel, column=2, value=row.get('Fecha', ''))

            mapping = [
                ('Normalizado', 12), ('Ajustado', 13), ('LBEn_Mes', 14),
                ('Desemp_kWh', 15),  ('Desemp_Pct', 16), ('CUSUM_kWh', 17),
                ('Avance_Pot', 18),  ('Avance_15', 19),  ('Desemp_COP', 20),
                ('CUSUM_COP', 21),   ('Desemp_CO2', 22), ('CUSUM_CO2', 23)
            ]

            for col_name, col_idx in mapping:
                val = row.get(col_name, 0)
                cell = ws_mon.cell(row=fila_excel, column=col_idx, value=val)
                if col_idx in [16, 18, 19]:
                    cell.value = val / \
                        100 if isinstance(val, (int, float)) else 0
                    cell.number_format = fmt_pct
                else:
                    cell.number_format = fmt

    try:
        wb.save(path)
        return True
    except PermissionError:
        messagebox.showerror(
            "Error al guardar",
            f"No se pudo guardar el archivo:\n{path}\n\n"
            "El archivo probablemente está abierto en Excel u otro programa.\n"
            "Ciérrelo e intente de nuevo."
        )
        return False
    except Exception as e:
        messagebox.showerror(
            "Error al guardar",
            f"No se pudo guardar el archivo:\n{path}\n\nDetalle: {str(e)}"
        )
        return False


def escribir_resultados_m2(path, df_lben, df_mon, df_base_f, df_excluidos, meta, config):
    if not os.path.exists(path):
        return False

    wb = load_workbook(path)
    fmt = "#,##0.00"
    fmt_pct = "0.0%"

    # ── 1. Hoja Modelo_LBEn ─────────────────────────────────────
    ws_mod = wb["Modelo_LBEn"]

    ws_mod["D5"] = config.get("nombre", "")
    ws_mod["D6"] = config.get("fuente", "")
    ws_mod["D7"] = config.get("unidad", "")
    ws_mod["D8"] = config.get("zona", "")
    ws_mod["D9"] = config.get("area", "")
    ws_mod["D10"] = config.get("var_relevante_nom", "")
    ws_mod["D11"] = config.get("var_relevante_uni", "")

    ws_mod["K5"] = "M2 (Cociente de Valores Medidos)"
    ws_mod["M5"] = config.get("pb_ini", "")
    ws_mod["M6"] = config.get("pb_fin", "")

    ws_mod["K6"].value = int(meta.get("n_inicial", 0))
    ws_mod["K7"].value = int(meta.get("n_filtrado", 0))
    ws_mod["K8"].value = int(meta.get("n_filt_man", 0))
    ws_mod["K9"].value = int(meta.get("n_final", 0))
    ws_mod["K10"].value = round(meta.get("fiabilidad", 0), 2)
    ws_mod["K10"].number_format = fmt

    ws_mod["M7"].value = meta.get("consumo_promedio_anual", 0)
    ws_mod["M7"].number_format = fmt
    ws_mod["M8"].value = meta.get("potencial_ahorro_kwh", 0)
    ws_mod["M8"].number_format = fmt
    ws_mod["M9"].value = meta.get("potencial_ahorro_pct", 0) / 100
    ws_mod["M9"].number_format = fmt_pct
    ws_mod["M10"].value = meta.get(
        "meta_15", meta.get("consumo_promedio_anual", 0) * 0.15)
    ws_mod["M10"].number_format = fmt

    meses_orden = ["Enero", "Febrero", "Marzo", "Abril", "Mayo", "Junio",
                   "Julio", "Agosto", "Septiembre", "Octubre", "Noviembre", "Diciembre"]

    if df_lben is not None and not df_lben.empty:
        lben_dict = {}
        for _, row in df_lben.iterrows():
            mes_nom = str(row.get("mes", "")).strip()
            lben_dict[mes_nom] = row

        for i, mes in enumerate(meses_orden):
            fila = 16 + i
            r = lben_dict.get(mes, None)
            if r is not None:
                lben_val = float(r.get("lben", 0) or 0)
                n_usados = int(r.get("n_usados", 0) or 0)
                lim_inf = float(r.get("lim_inf", 0) or 0)
                lim_sup = float(r.get("lim_sup", 0) or 0)
                min_hist = float(r.get("min_hist", 0) or 0)
                prom_var = float(r.get("prom_var_rel", 0) or 0)
                aho_coc = lben_val - min_hist
                aho_kwh = aho_coc * prom_var
                aho_pct = (aho_kwh / (lben_val * prom_var) *
                           100) if (lben_val * prom_var) > 0 else 0

                ws_mod.cell(row=fila, column=3).value = lben_val
                ws_mod.cell(row=fila, column=3).number_format = fmt
                ws_mod.cell(row=fila, column=4).value = n_usados
                ws_mod.cell(row=fila, column=5).value = lim_inf
                ws_mod.cell(row=fila, column=5).number_format = fmt
                ws_mod.cell(row=fila, column=6).value = lim_sup
                ws_mod.cell(row=fila, column=6).number_format = fmt
                ws_mod.cell(row=fila, column=7).value = prom_var
                ws_mod.cell(row=fila, column=7).number_format = fmt

                ws_mod.cell(row=fila, column=10).value = lben_val
                ws_mod.cell(row=fila, column=10).number_format = fmt
                ws_mod.cell(row=fila, column=11).value = min_hist
                ws_mod.cell(row=fila, column=11).number_format = fmt
                ws_mod.cell(row=fila, column=12).value = aho_coc
                ws_mod.cell(row=fila, column=12).number_format = fmt
                ws_mod.cell(row=fila, column=13).value = aho_kwh
                ws_mod.cell(row=fila, column=13).number_format = fmt
                ws_mod.cell(row=fila, column=14).value = aho_pct / 100
                ws_mod.cell(row=fila, column=14).number_format = fmt_pct

        # ── Fila 28: PROMEDIO ANUAL M2 ──
        filas_validas = df_lben[df_lben['lben'] > 0].copy()
        if not filas_validas.empty:
            # Cocientes (J, K, L): promedio del indicador
            prom_lben_coc = filas_validas['lben'].mean()
            prom_min_coc = filas_validas['min_hist'].mean()
            prom_coc = prom_lben_coc - prom_min_coc

            # kWh y % (M, N): suma anual real
            sum_aho_kwh = (
                (filas_validas['lben'] - filas_validas['min_hist']) *
                filas_validas['prom_var_rel']
            ).sum()
            sum_lben_kwh = (
                filas_validas['lben'] * filas_validas['prom_var_rel']
            ).sum()
            pct_anual = (sum_aho_kwh / sum_lben_kwh *
                         100) if sum_lben_kwh > 0 else 0

            ws_mod.cell(row=28, column=10).value = prom_lben_coc
            ws_mod.cell(row=28, column=10).number_format = fmt
            ws_mod.cell(row=28, column=11).value = prom_min_coc
            ws_mod.cell(row=28, column=11).number_format = fmt
            ws_mod.cell(row=28, column=12).value = prom_coc
            ws_mod.cell(row=28, column=12).number_format = fmt
            ws_mod.cell(row=28, column=13).value = sum_aho_kwh
            ws_mod.cell(row=28, column=13).number_format = fmt
            ws_mod.cell(row=28, column=14).value = pct_anual / 100
            ws_mod.cell(row=28, column=14).number_format = fmt_pct

    # ── Datos excluidos (fila 35+) ──
    if df_excluidos is not None and not df_excluidos.empty:
        for i, row in df_excluidos.reset_index(drop=True).iterrows():
            fila = 35 + i
            ws_mod.cell(row=fila, column=2).value = str(row.get("Fecha", ""))
            ws_mod.cell(row=fila, column=4).value = float(
                pd.to_numeric(row.get("Consumo", 0), errors="coerce") or 0)
            ws_mod.cell(row=fila, column=4).number_format = fmt

    # ── 2. Hoja Período_Base ──────────────────────────
    if df_base_f is not None and not df_base_f.empty:
        ws_base = wb["Período_Base"]

        filas_excluidas = _filas_excluidas(ws_base)

        df_base_tmp = df_base_f.copy()
        df_base_tmp["Fecha"] = df_base_tmp["Fecha"].astype(str).str.strip()
        mapa = {row["Fecha"]: row for _, row in df_base_tmp.iterrows()}

        for fila_excel in range(8, 2000):
            fecha = ws_base.cell(row=fila_excel, column=2).value
            if not fecha:
                break

            fecha_str = str(fecha).strip()

            # 🔴 EXCLUIDA → limpiar y NO tocar
            if fila_excel in filas_excluidas:
                ws_base.cell(row=fila_excel, column=12).value = None
                ws_base.cell(row=fila_excel, column=13).value = None
                ws_base.cell(row=fila_excel, column=14).value = None
                continue

            # 🔴 no está en df → limpiar
            if fecha_str not in mapa:
                ws_base.cell(row=fila_excel, column=12).value = None
                ws_base.cell(row=fila_excel, column=13).value = None
                ws_base.cell(row=fila_excel, column=14).value = None
                continue

            # ✅ escribir
            row = mapa[fecha_str]

            ws_base.cell(row=fila_excel, column=12).value = row.get("Normalizado", 0)
            ws_base.cell(row=fila_excel, column=12).number_format = fmt

            ws_base.cell(row=fila_excel, column=13).value = row.get("Ajustado", 0)
            ws_base.cell(row=fila_excel, column=13).number_format = fmt

            ws_base.cell(row=fila_excel, column=14).value = row.get("Cociente", 0)
            ws_base.cell(row=fila_excel, column=14).number_format = fmt

    # ── 3. Hoja Monitoreo ───────────────────────────────────────
    if df_mon is not None and not df_mon.empty:
        ws_mon = wb["Monitoreo"]
        filas_excluidas = _filas_excluidas(ws_mon)
        idx_df = 0
        df_mon_tmp = df_mon.reset_index(drop=True)

        for fila_excel in range(8, 2000):
            if fila_excel in filas_excluidas:
                continue
            fecha = ws_mon.cell(row=fila_excel, column=2).value
            if not fecha:
                continue
            if idx_df >= len(df_mon_tmp):
                continue

            row = df_mon_tmp.iloc[idx_df]
            idx_df += 1

            ws_mon.cell(row=fila_excel, column=2, value=row.get('Fecha', ''))

            mapping = [
                ('Normalizado', 13), ('Ajustado', 14), ('Cociente_Real', 15),
                ('LBEn_Ratio', 16),  ('Desemp_kWh', 17), ('Desemp_Pct', 18),
                ('CUSUM_kWh', 19),   ('Avance_Pot', 20),  ('Avance_15', 21),
                ('Desemp_COP', 22),  ('CUSUM_COP', 23),   ('Desemp_CO2', 24),
                ('CUSUM_CO2', 25)
            ]

            for col_name, col_idx in mapping:
                val = row.get(col_name, 0)
                cell = ws_mon.cell(row=fila_excel, column=col_idx, value=val)
                if col_idx in [18, 20, 21]:
                    cell.value = val / \
                        100 if isinstance(val, (int, float)) else 0
                    cell.number_format = fmt_pct
                else:
                    cell.number_format = fmt

    try:
        wb.save(path)
        return True
    except PermissionError:
        messagebox.showerror(
            "Error al guardar",
            f"No se pudo guardar el archivo:\n{path}\n\n"
            "El archivo probablemente está abierto en Excel u otro programa.\n"
            "Ciérrelo e intente de nuevo."
        )
        return False
    except Exception as e:
        messagebox.showerror(
            "Error al guardar",
            f"No se pudo guardar el archivo:\n{path}\n\nDetalle: {str(e)}"
        )
        return False


def _set_val(ws, r, c, val, fmt=None):
    """Escribe en una celda de forma segura, ignorando si es una celda combinada hija."""
    from openpyxl.cell.cell import MergedCell
    try:
        if isinstance(c, str):
            cell = ws[c]
        else:
            cell = ws.cell(row=r, column=c)
        
        if isinstance(cell, MergedCell): return
        cell.value = val
        if fmt: cell.number_format = fmt
    except: pass
def escribir_resultados_m3(path, res, config):
    """
    Escribe resultados del Modelo M3 en la plantilla Excel.
    Coordenadas validadas contra mapa real de la plantilla Plantilla_LBEn_M3_modelo.xlsx.
    """
    if not os.path.exists(path):
        return False
    wb = load_workbook(path)
    fmt_num = "#,##0.00"
    fmt_pct = "0.0%"

    from core.models.m3_regresion import formatear_ecuacion
    from openpyxl.styles import Font as XlFont

    # ── 1. Hoja Período_Base — columnas calculadas Q, R, S ──────────────────
    ws_base = wb["Período_Base"]

    # Índices de registros limpios y atípicos
    idx_limpios   = set(res['df_base'].index)
    idx_atipicos  = set(res.get('df_excluidos', pd.DataFrame()).index)

    # Mapa de datos para registros limpios
    mapa_resultados = {}
    for idx, row in res['df_base'].iterrows():
        mapa_resultados[idx] = {
            'pred':    float(row.get('y_pred_lben', 0) or 0),
            'consumo': float(row.get('Consumo', 0) or 0),
            'afect':   float(row.get('Afectacion', 0) or 0)
        }

    # Mapa de datos para atípicos (para poder escribir su valor en Q)
    mapa_atipicos = {}
    for idx, row in res.get('df_excluidos', pd.DataFrame()).iterrows():
        mapa_atipicos[idx] = {
            'consumo': float(row.get('Consumo', 0) or 0),
            'afect':   float(row.get('Afectacion', 0) or 0)
        }

    # Mapa de datos para exclusiones manuales PB (mismo trato que atípicos)
    mapa_manuales_pb = {}
    for idx, row in res.get('df_excl_manuales_pb', pd.DataFrame()).iterrows():
        mapa_manuales_pb[idx] = {
            'consumo': float(row.get('Consumo', 0) or 0),
            'afect':   float(row.get('Afectacion', 0) or 0)
        }

    # Recorremos todas las filas del Excel (8 en adelante)
    for f in range(8, 2000):
        fecha_celda = ws_base.cell(row=f, column=2).value
        if fecha_celda is None: break

        idx_buscado = f - 7

        if idx_buscado in mapa_resultados:
            # Registro limpio: escribir Q, R, S en negro
            data  = mapa_resultados[idx_buscado]
            ajust = data['consumo'] + data['afect']
            desv  = ajust - data['pred']
            _set_val(ws_base, f, 17, ajust,        fmt_num)  # Q
            _set_val(ws_base, f, 18, data['pred'], fmt_num)  # R
            _set_val(ws_base, f, 19, desv,         fmt_num)  # S
            try:
                ws_base.cell(row=f, column=17).font = XlFont(color="000000", bold=False)
            except: pass

        elif idx_buscado in mapa_atipicos or idx_buscado in mapa_manuales_pb:
            # Outlier estadístico O exclusión manual: Q en ROJO, R y S vacías
            data = mapa_atipicos.get(idx_buscado) or mapa_manuales_pb.get(idx_buscado)
            ajust = data['consumo'] + data['afect']
            _set_val(ws_base, f, 17, ajust, fmt_num)  # Q — rojo
            try:
                ws_base.cell(row=f, column=17).font = XlFont(color="FF0000", bold=True)
            except: pass
            _set_val(ws_base, f, 18, None)  # R — vacía
            _set_val(ws_base, f, 19, None)  # S — vacía

    # ── 2. Hoja Diag_Modelo ─────────────────────────────────────────────────
    ws_diag = wb["Diag_Modelo"]
    m = res['metrics']

    # 2a. Resumen estadístico global (col C, filas 7-11)
    _set_val(ws_diag, 7,  3, m['r2'],      fmt_num)
    _set_val(ws_diag, 8,  3, m['r2_adj'],  fmt_num)
    _set_val(ws_diag, 9,  3, m['rmse'],    fmt_num)
    _set_val(ws_diag, 10, 3, m['cv_rmse'], fmt_num)
    _set_val(ws_diag, 11, 3, m['f_pval'],  fmt_num)

    # 2b. Tabla de coeficientes (filas 15-20)
    ct = res['coef_table']
    for i in range(len(ct['vars'])):
        f = 15 + i
        _set_val(ws_diag, f, 3, ct['betas'][i],   fmt_num)
        _set_val(ws_diag, f, 4, ct['std_err'][i], fmt_num)
        _set_val(ws_diag, f, 5, ct['p_vals'][i],  fmt_num)
        vif_val = ct['vif'][i]
        try:
            if vif_val is not None and not np.isinf(float(vif_val)) and not np.isnan(float(vif_val)):
                _set_val(ws_diag, f, 6, vif_val, fmt_num)
                # VIF > 5 → resaltar en rojo
                from openpyxl.styles import Font as XlFont, PatternFill
                cell_vif = ws_diag.cell(row=f, column=6)
                if float(vif_val) > 5:
                    cell_vif.font = XlFont(color="FF0000", bold=True)
                    cell_vif.fill = PatternFill(fill_type="solid", fgColor="FFE0E0")
                else:
                    cell_vif.font = XlFont(color="000000", bold=False)
                    cell_vif.fill = PatternFill(fill_type=None)
        except: pass

    # 2c. Ecuación LBEn en B21
    _set_val(ws_diag, 21, 2, formatear_ecuacion(res['model_lben'], config['vars_ind']))

    # 2d. Correlaciones de Pearson (filas 26-30)
    correls = res.get('correls', [])
    for i, cor in enumerate(correls):
        f = 26 + i
        _set_val(ws_diag, f, 3, cor['r'], fmt_num)
        _set_val(ws_diag, f, 4, cor['p'], fmt_num)
        # El grado de influencia (col E) suele ser texto
        r_abs = abs(cor['r'])
        grado = "Fuerte" if r_abs >= 0.8 else "Moderada" if r_abs >= 0.5 else "Débil"
        _set_val(ws_diag, f, 5, grado)

    # 2e. Breusch-Pagan (fila 36)
    _set_val(ws_diag, 36, 4, m['bp_pval'], fmt_num)
    _set_val(ws_diag, 36, 5, "Varianza constante" if m['bp_pval'] > 0.05 else "Heterocedasticidad")


    # ── 3. Hoja Modelo_LBEn ─────────────────────────────────────────────────
    # Mapa confirmado por inspección de plantilla:
    #   B:C combinadas = etiquetas | D = valor identificación
    #   I:J combinadas = etiquetas métricas | K = valor métrica
    #   L = etiqueta potencial | M = valor potencial
    ws_mod = wb["Modelo_LBEn"]
    p = res['potenciales']

    # Datos del proyecto (columna D)
    _set_val(ws_mod, 5, 4, config.get("nombre", ""))
    _set_val(ws_mod, 6, 4, config.get("fuente", ""))
    _set_val(ws_mod, 7, 4, config.get("unidad", ""))
    _set_val(ws_mod, 8, 4, config.get("zona",   ""))
    _set_val(ws_mod, 9, 4, config.get("area",   "---"))

    # Variables independientes: etiquetas en B10:B14, nombres en D10:D14
    vars_ind = config.get("vars_ind", [])
    for i in range(5):
        _set_val(ws_mod, 10+i, 2, f"Variable {i+1}")
        _set_val(ws_mod, 10+i, 4, vars_ind[i] if i < len(vars_ind) else "")


    # Métricas (K6-K10)
    # Contar directamente en el Excel (col C = Consumo)
    ws_pb_chk = wb["Período_Base"]
    n_total = 0
    fecha_ini_real = ""
    fecha_fin_real = ""
    for r in range(8, 2000):
        consumo_val = ws_pb_chk.cell(row=r, column=3).value   # Col C = Consumo
        fecha_val   = ws_pb_chk.cell(row=r, column=2).value   # Col B = Fecha
        if consumo_val is None and fecha_val is None:
            break
        if consumo_val is not None:
            n_total += 1
            if not fecha_ini_real and fecha_val:
                fecha_ini_real = str(fecha_val)
            if fecha_val:
                fecha_fin_real = str(fecha_val)

    df_excl      = res.get('df_excluidos', pd.DataFrame())
    df_manuales  = res.get('df_excl_manuales_pb', pd.DataFrame())
    n_excl       = len(df_excl)
    n_manuales   = len(df_manuales)
    df_b_clean   = res['df_base']
    n_usados     = len(df_b_clean)
    fiabilidad   = (n_usados / n_total * 100) if n_total > 0 else 0

    _set_val(ws_mod, 6,  11, n_total)
    _set_val(ws_mod, 7,  11, n_excl)
    _set_val(ws_mod, 8,  11, n_manuales)   # K8 = exclusiones manuales
    _set_val(ws_mod, 9,  11, n_usados)
    _set_val(ws_mod, 10, 11, fiabilidad, fmt_num)

    # Potenciales (M5-M10)
    _set_val(ws_mod, 5, 13, fecha_ini_real)
    _set_val(ws_mod, 6, 13, fecha_fin_real)
    _set_val(ws_mod, 7, 13, p['prom_real'] * 12,  fmt_num)
    _set_val(ws_mod, 8, 13, p['ahorro_kwh'] * 12, fmt_num)
    _set_val(ws_mod, 9, 13, p['ahorro_pct'] / 100, fmt_pct)
    _set_val(ws_mod, 10, 13, p['prom_real'] * 12 * 0.15, fmt_num)

    # Tabla resumen (D17-D23)
    _set_val(ws_mod, 17, 4, formatear_ecuacion(res['model_lben'], config['vars_ind']))
    _set_val(ws_mod, 18, 4, formatear_ecuacion(res['model_lmen'], config['vars_ind']))
    _set_val(ws_mod, 19, 4, p['prom_real'],   fmt_num)
    _set_val(ws_mod, 20, 4, p['prom_lben'],   fmt_num)
    _set_val(ws_mod, 21, 4, p['prom_lmen'],   fmt_num)
    _set_val(ws_mod, 22, 4, p['ahorro_kwh'],  fmt_num)
    _set_val(ws_mod, 23, 4, p['ahorro_pct'] / 100, fmt_pct)

    # Tabla de excluidos en Modelo_LBEn (B30:D) — estadísticos + manuales
    # Unificar ambas listas (estadísticos primero, luego manuales)
    df_excl_stat = res.get('df_excluidos', pd.DataFrame()).copy()
    df_excl_man  = res.get('df_excl_manuales_pb', pd.DataFrame()).copy()
    if not df_excl_stat.empty: df_excl_stat['_tipo'] = 'Estadístico'
    if not df_excl_man.empty:  df_excl_man['_tipo']  = 'Manual'
    df_todos_excl = pd.concat([df_excl_stat, df_excl_man], ignore_index=True)
    for i, row in df_todos_excl.iterrows():
        fila_excl = 30 + i
        _set_val(ws_mod, fila_excl, 2, str(row.get('Fecha', '')))
        _set_val(ws_mod, fila_excl, 4,
                 float(pd.to_numeric(row.get('Consumo', 0), errors='coerce') or 0), fmt_num)


    # ── 4. Hoja Monitoreo — columnas calculadas R a AB ──────────────────────
    # REGLA: solo calcular filas donde hay consumo en col C.
    # LBEn (S) viene de df_mon calculado por el modelo.
    # Afectación (M), Tarifa (J), Factor Emisión (K) se leen del workbook (datos del usuario).
    ws_mon = wb["Monitoreo"]
    df_mon = res.get('df_mon', pd.DataFrame())

    pot_anual  = p['ahorro_kwh'] * 12
    meta_anual = p['prom_real'] * 12 * 0.15

    def _extraer_año_local(fecha_val):
        try:
            s = str(fecha_val).replace("/", "-")
            for parte in s.split("-"):
                if len(parte) == 4 and parte.isdigit():
                    return int(parte)
        except Exception:
            pass
        return None

    cusum_acum = 0.0
    año_actual = None
    df_mon_reset = df_mon.reset_index(drop=True) if not df_mon.empty else pd.DataFrame()
    j = 0  # Índice de df_mon_reset — solo avanza en filas no excluidas manualmente

    for i in range(0, 2000):
        fila_excel = 8 + i

        # Leer consumo de col C directamente del workbook (usuario lo escribe)
        consumo_raw = ws_mon.cell(row=fila_excel, column=3).value  # C = Consumo_kWh
        if consumo_raw is None:
            break  # No más datos → stop

        consumo_r = _clean_num(consumo_raw)
        if consumo_r <= 0:
            continue  # Fila sin consumo real → saltar

        # Leer datos del usuario directamente del workbook
        fecha_raw  = ws_mon.cell(row=fila_excel, column=2).value   # B = Fecha
        afect_raw  = ws_mon.cell(row=fila_excel, column=13).value  # M = Afectación NR
        tarifa_raw = ws_mon.cell(row=fila_excel, column=10).value  # J = Tarifa
        factor_raw = ws_mon.cell(row=fila_excel, column=11).value  # K = Factor Emisión

        afect_r  = _clean_num(afect_raw)
        tarifa_r = _clean_num(tarifa_raw)
        factor_r = _clean_num(factor_raw)

        # ── Verificar Exclusión Manual ANTES de leer df_mon (evita corrimiento) ──
        excl_raw = ws_mon.cell(row=fila_excel, column=15).value
        es_excluido_manual = str(excl_raw).strip().lower() == "si" if excl_raw else False

        if es_excluido_manual:
            # R en ROJO, S:AB vacíos, CUSUM pausa (no acumula este mes)
            # j NO avanza — este mes no consume posición en df_mon_reset
            R_excl = consumo_r + afect_r
            _set_val(ws_mon, fila_excel, 18, R_excl, fmt_num)
            try: ws_mon.cell(row=fila_excel, column=18).font = XlFont(color="FF0000", bold=True)
            except: pass
            for c_idx in range(19, 29):   # S (19) hasta AB (28)
                ws_mon.cell(row=fila_excel, column=c_idx).value = None
            # Actualizar año para reinicio de enero pero NO acumular CUSUM
            año_fila = _extraer_año_local(fecha_raw)
            if año_fila is not None and año_fila != año_actual:
                cusum_acum = 0.0
                año_actual = año_fila
            continue

        # LBEn viene del df_mon: usar j (no i) para evitar corrimiento
        lben_r = None
        if not df_mon_reset.empty and j < len(df_mon_reset):
            lben_raw = df_mon_reset.iloc[j].get('lben_mes', None)
            if lben_raw is not None and not pd.isna(lben_raw):
                lben_r = float(lben_raw)
        j += 1  # Avanzar j solo después de leer una fila no excluida

        # Si no hay LBEn calculado para este mes, dejamos la fila vacía en resultados
        if lben_r is None:
            for c_idx in range(18, 29): # R (18) hasta AB (28)
                ws_mon.cell(row=fila_excel, column=c_idx).value = None
            continue

        # CUSUM anual: reiniciar al cambiar de año
        año_fila = _extraer_año_local(fecha_raw)
        if año_fila is not None and año_fila != año_actual:
            cusum_acum = 0.0
            año_actual = año_fila

        # Cálculos según especificación:
        R = consumo_r + afect_r              # R = C + M
        S = lben_r                           # S = LBEn mes (modelo)
        T = R - S                            # T = R - S (negativo=ahorro, positivo=sobreconsumo)
        U = (T / S * 100) if S > 0 else 0   # U = T/S × 100 (%)
        cusum_acum += T                      # V acumula T, reinicia cada año
        V = cusum_acum
        W = (V / pot_anual  * 100 * -1) if pot_anual  != 0 else 0  # W = V/M8×100×-1
        X = (V / meta_anual * 100 * -1) if meta_anual != 0 else 0  # X = V/M10×100×-1
        Y  = T * tarifa_r                    # Y = T × J
        Z  = V * tarifa_r                    # Z = V × J
        AA = T * factor_r                    # AA = T × K
        AB = V * factor_r                    # AB = V × K

        # --- ESCRITURA SEGURA ---
        _set_val(ws_mon, fila_excel, 18, R, fmt_num)        # R
        try: ws_mon.cell(row=fila_excel, column=18).font = XlFont(color="000000", bold=False)
        except: pass
        _set_val(ws_mon, fila_excel, 19, S, fmt_num)        # S
        _set_val(ws_mon, fila_excel, 20, T, fmt_num)        # T
        _set_val(ws_mon, fila_excel, 21, U / 100, fmt_pct)  # U
        _set_val(ws_mon, fila_excel, 22, V, fmt_num)        # V
        _set_val(ws_mon, fila_excel, 23, W / 100, fmt_pct)  # W
        _set_val(ws_mon, fila_excel, 24, X / 100, fmt_pct)  # X
        _set_val(ws_mon, fila_excel, 25, Y, fmt_num)        # Y
        _set_val(ws_mon, fila_excel, 26, Z, fmt_num)        # Z
        _set_val(ws_mon, fila_excel, 27, AA, fmt_num)       # AA
        _set_val(ws_mon, fila_excel, 28, AB, fmt_num)       # AB

    try:
        wb.save(path)
        return True
    except PermissionError:
        messagebox.showerror(
            "Error al guardar",
            f"No se pudo guardar el archivo:\n{path}\n\n"
            "El archivo probablemente está abierto en Excel u otro programa.\n"
            "Ciérrelo e intente de nuevo."
        )
        return False
    except Exception as e:
        messagebox.showerror(
            "Error al guardar",
            f"No se pudo guardar el archivo:\n{path}\n\nDetalle: {str(e)}"
        )
        return False



def _filas_excluidas(ws):
    filas_excluidas = set()

    col_excluir = None
    for c in range(3, 15):
        h = ws.cell(row=6, column=c).value
        if h and "exclu" in str(h).lower():
            col_excluir = c
            break

    if col_excluir is None:
        return filas_excluidas

    for r in range(8, 2000):
        val = ws.cell(row=r, column=col_excluir).value
        if str(val).strip().lower() in ["si", "sí", "x", "1", "true"]:
            filas_excluidas.add(r)

    return filas_excluidas
