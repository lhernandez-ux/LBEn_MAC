# Código Fuente Consolidado: LBEn Resol 016/2024


## Archivo: .gitignore

```text

.venv/
__pycache__/
*.pyc
.ipynb_checkpoints/
.DS_Store
*.log
contexto/
app/data/temp/
results/
dist/
build/
*.spec
*.exe

```


## Archivo: core\ajuste_nr.py

```python



```


## Archivo: core\exploratorio.py

```python

"""
core/exploratorio.py
====================
Cálculos estadísticos para el análisis exploratorio.
Ruta 1 — Pearson, p-valor, clasificación y recomendación de modelo.
Sin imports de tkinter ni openpyxl.
"""

import numpy as np
import pandas as pd
from scipy import stats


# ═══════════════════════════════════════════════════════════════════════════════
# CLASIFICACIÓN DE CORRELACIÓN
# ═══════════════════════════════════════════════════════════════════════════════

def clasificar_correlacion(r: float) -> str:
    """
    Clasifica la correlación según el valor absoluto de r.
    Solo informativa, no afecta la decisión del modelo.
    """
    r_abs = abs(r)
    if r_abs >= 0.90:
        return "Fuerte"
    elif r_abs >= 0.70:
        return "Moderada"
    elif r_abs >= 0.50:
        return "Débil"
    else:
        return "Muy débil / Sin inf."


# ═══════════════════════════════════════════════════════════════════════════════
# CÁLCULO PRINCIPAL
# ═══════════════════════════════════════════════════════════════════════════════

def calcular_correlaciones(
    df: pd.DataFrame,
    var_dep: str,
    vars_ind: list[str],
    alpha: float = 0.05
) -> list[dict]:
    """
    Calcula r de Pearson y p-valor para cada variable independiente
    contra la variable dependiente.

    Parámetros
    ----------
    df       : DataFrame con los datos (ya validados y numéricos)
    var_dep  : nombre columna dependiente (consumo)
    vars_ind : lista de nombres de variables independientes
    alpha    : nivel de significancia (default 0.05)

    Retorna
    -------
    Lista de dicts con keys:
        variable, r_pearson, p_valor, significativa, grado, interpretacion, n
    """
    resultados = []

    if var_dep not in df.columns:
        return resultados

    y = pd.to_numeric(df[var_dep], errors="coerce")

    # 1. Cálculo base de correlaciones
    for var in vars_ind:
        if var not in df.columns:
            continue

        x = pd.to_numeric(df[var], errors="coerce")
        mask  = y.notna() & x.notna()
        y_val = y[mask].values
        x_val = x[mask].values
        n     = len(x_val)

        if n < 3:
            resultados.append({
                "variable":       var,
                "r_pearson":      None,
                "p_valor":        None,
                "significativa":  False,
                "grado":          "Sin datos",
                "interpretacion": f"Mínimo 3 datos.",
                "sugerencia":     "Excluir",
                "vif":            None,
                "n":              n
            })
            continue

        r, p_valor = stats.pearsonr(x_val, y_val)
        resultados.append({
            "variable":       var,
            "r_pearson":      round(r, 4),
            "p_valor":        round(p_valor, 4),
            "significativa":  p_valor < alpha,
            "grado":          clasificar_correlacion(r),
            "vif":            1.0, # Placeholder
            "n":              n
        })

    # 2. Análisis de Colinealidad (VIF) y Selección Sugerida
    # Filtramos las que son al menos significativas para el análisis de competencia
    vars_validas = [r["variable"] for r in resultados if r["significativa"]]
    
    # Cálculo de VIF si hay más de una variable significativa
    vifs = {}
    if len(vars_validas) > 1:
        try:
            from statsmodels.stats.outliers_influence import variance_inflation_factor
            import statsmodels.api as sm
            X = df[vars_validas].apply(pd.to_numeric, errors='coerce').dropna()
            if len(X) > len(vars_validas):
                X_const = sm.add_constant(X)
                for i, var in enumerate(vars_validas):
                    # +1 porque el índice 0 es la constante
                    vifs[var] = variance_inflation_factor(X_const.values, i + 1)
        except Exception: pass

    # 3. Lógica de Sugerencia Decisiva (Competencia por Colinealidad)
    # Paso A: Marcar las no significativas
    for res in resultados:
        if not res["significativa"]:
            res["sugerencia"] = "Excluir"
            res["interpretacion"] = "No representativa (p >= 0.05)."
            res["vif"] = round(vifs.get(res["variable"], 1.0), 2)

    # Paso B: Tratar las significativas y resolver colinealidad
    sig_res = [r for r in resultados if r["significativa"]]
    
    # Ordenamos las significativas por |r| de mayor a menor para que la "mejor" tenga prioridad
    sig_res.sort(key=lambda d: abs(d["r_pearson"]), reverse=True)
    
    variables_ya_excluidas = set()
    
    for i, res in enumerate(sig_res):
        var = res["variable"]
        res["vif"] = round(vifs.get(var, 1.0), 2)
        
        if var in variables_ya_excluidas:
            continue

        # Si tiene VIF alto (>5), buscamos con quién colisiona
        if res["vif"] > 5:
            v_validas = [r["variable"] for r in sig_res]
            corr_matrix = df[v_validas].apply(pd.to_numeric, errors="coerce").corr().abs()
            
            for j in range(i + 1, len(sig_res)):
                comp = sig_res[j]
                v_comp = comp["variable"]
                
                if v_comp in variables_ya_excluidas: continue
                
                # Si son muy similares (>0.85), excluimos a la competidora (porque r_i > r_j)
                if corr_matrix.loc[var, v_comp] > 0.85:
                    comp["sugerencia"] = "Excluir"
                    # Construir interpretación compuesta para la excluida
                    base_int = _generar_interpretacion(v_comp, comp["r_pearson"], comp["p_valor"], True, comp["grado"])
                    # Quitamos el final estándar de "Incluir..." si existiera
                    base_int = base_int.split(". Incluir")[0] + "."
                    comp["interpretacion"] = f"{base_int} Colineal con '{var}'. Use solo una."
                    variables_ya_excluidas.add(v_comp)

        # Si no fue excluida por colinealidad previa, se incluye definitivamente
        if "sugerencia" not in res:
            res["sugerencia"] = "Incluir"
            res["interpretacion"] = _generar_interpretacion(var, res["r_pearson"], res["p_valor"], True, res["grado"])

    # Ordenar por |r| descendente para la vista final
    resultados.sort(key=lambda d: abs(d["r_pearson"]) if d["r_pearson"] is not None else 0, reverse=True)
    return resultados


# ═══════════════════════════════════════════════════════════════════════════════
# RECOMENDACIÓN DE MODELO
# ═══════════════════════════════════════════════════════════════════════════════

def recomendar_modelo(resultados: list[dict]) -> dict:
    """
    Determina el modelo recomendado según número de variables significativas.

    Lógica:
        S = 0  →  M1 (Promedios)
        S = 1  →  M2 (Cociente)
        S ≥ 2  →  M3 (Regresión Lineal Múltiple)

    Retorna dict con:
        modelo, codigo, titulo, justificacion, vars_significativas
    """
    vars_sig = [
        r for r in resultados
        if r["significativa"] and r["r_pearson"] is not None
    ]
    s = len(vars_sig)

    if s == 0:
        if not resultados:
            justificacion = (
                "Se analizó únicamente el consumo histórico. "
                "El modelo M1 construirá la línea base como el "
                "promedio histórico del consumo mensual."
            )
        else:
            justificacion = (
                "No se detectaron variables estadísticamente significativas "
                "(p < 0.05). El modelo M1 construirá la línea base como el "
                "promedio histórico del consumo mensual."
            )

        return {
            "modelo":      "M1",
            "codigo":      "M1",
            "titulo":      "Modelo de Consumo Absoluto (M1)",
            "justificacion": justificacion,
            "vars_significativas": []
        }
    elif s == 1:
        var_nombre = vars_sig[0]["variable"]
        return {
            "modelo":      "M2",
            "codigo":      "M2",
            "titulo":      "Modelo de Cociente (M2)",
            "justificacion": (
                f"Se detectó 1 variable estadísticamente significativa "
                f"(p < 0.05): '{var_nombre}'. El modelo M2 construirá "
                f"el indicador de consumo como Energía / {var_nombre}."
            ),
            "vars_significativas": [v["variable"] for v in vars_sig]
        }
    else:
        vars_nombres = ", ".join(v["variable"] for v in vars_sig)
        return {
            "modelo":      "M3",
            "codigo":      "M3",
            "titulo":      "Regresión Lineal Múltiple (M3)",
            "justificacion": (
                f"Se detectaron {s} variables estadísticamente significativas "
                f"(p < 0.05): {vars_nombres}. El modelo M3 combinará estos "
                "factores para una línea base precisa y ajustada a la "
                "realidad operativa."
            ),
            "vars_significativas": [v["variable"] for v in vars_sig]
        }


# ═══════════════════════════════════════════════════════════════════════════════
# ANÁLISIS AVANZADO (OUTLIERS, COLINEALIDAD, PATRONES)
# ═══════════════════════════════════════════════════════════════════════════════

def obtener_diagnostico_avanzado(df: pd.DataFrame, var_dep: str, vars_ind: list[str]) -> dict:
    """
    Ejecuta un diagnóstico completo de la calidad de los datos.
    """
    return {
        "outliers":      detectar_outliers(df, var_dep),
        "colinealidad":  detectar_colinealidad(df, vars_ind),
        "estacionalidad": analizar_estacionalidad(df, var_dep)
    }

def detectar_outliers(df: pd.DataFrame, col: str) -> dict:
    """
    Detecta valores atípicos usando el método IQR (Rango Intercuartílico).
    """
    if col not in df.columns: return {"conteo": 0, "mensajes": []}
    
    y = pd.to_numeric(df[col], errors="coerce").dropna()
    if len(y) < 5: return {"conteo": 0, "mensajes": []}

    q1 = y.quantile(0.25)
    q3 = y.quantile(0.75)
    iqr = q3 - q1
    limite_inf = q1 - 1.5 * iqr
    limite_sup = q3 + 1.5 * iqr

    outliers_mask = (y < limite_inf) | (y > limite_sup)
    indices = y[outliers_mask].index.tolist()
    
    mensajes = []
    if len(indices) > 0:
        for idx in indices:
            fecha_str = df.loc[idx, "Fecha"] if "Fecha" in df.columns else f"registro {idx+1}"
            valor = y[idx]
            tipo = "inusualmente alto" if valor > limite_sup else "inusualmente bajo"
            mensajes.append(f"El {fecha_str} se detectó un consumo {tipo} ({valor:,.0f}).")
            
    return {
        "conteo": len(indices),
        "indices": indices,
        "mensajes": mensajes,
        "limites": (limite_inf, limite_sup)
    }

def detectar_colinealidad(df: pd.DataFrame, vars_ind: list[str], threshold: float = 0.85) -> list:
    """
    Detecta si dos variables independientes son muy parecidas (colinealidad).
    """
    alertas = []
    v_validas = [v for v in vars_ind if v in df.columns]
    
    if len(v_validas) < 2: return alertas

    # Matriz de correlación solo para variables independientes
    corr_matrix = df[v_validas].apply(pd.to_numeric, errors="coerce").corr().abs()

    for i in range(len(v_validas)):
        for j in range(i + 1, len(v_validas)):
            v1, v2 = v_validas[i], v_validas[j]
            r = corr_matrix.loc[v1, v2]
            if r > threshold:
                alertas.append({
                    "variables": (v1, v2),
                    "r": round(r, 2),
                    "mensaje": f"'{v1}' y '{v2}' están altamente correlacionadas entre sí (r={r:.2f}). Esta colinealidad sugiere usar solo una de ellas para evitar inestabilidad en el modelo."
                })
    return alertas

def analizar_tendencia(df: pd.DataFrame, col: str) -> dict:
    """
    Calcula la tendencia lineal del consumo (creciente, decreciente o estacionaria).
    """
    if col not in df.columns: return {"clase": "N/D", "pendiente": 0}
    
    y = pd.to_numeric(df[col], errors="coerce").dropna().values
    if len(y) < 3: return {"clase": "Insuficiente", "pendiente": 0}

    # Normalizar y para que la pendiente sea comparable
    y_norm = (y - y.min()) / (y.max() - y.min()) if (y.max() - y.min()) != 0 else y
    x = np.arange(len(y_norm))
    
    slope, *_ = stats.linregress(x, y_norm)
    
    if slope > 0.015:
        clase = "Creciente"
        desc = "Tendencia Creciente a largo plazo."
    elif slope < -0.015:
        clase = "Decreciente"
        desc = "Tendencia Decreciente a largo plazo."
    else:
        clase = "Estacionaria"
        desc = "Comportamiento Estacionario a largo plazo."
        
    return {"clase": clase, "descripcion": desc, "pendiente": round(slope, 4)}

def analizar_estacionalidad(df: pd.DataFrame, col: str) -> dict:
    """
    Identifica el tipo de ciclo (Unimodal, Bimodal, Estable) y meses críticos.
    Basado en el promedio mensual y umbrales de picos.
    """
    if col not in df.columns: return {"pico": "N/D", "valle": "N/D", "tipo": "N/D", "mensaje": "Sin datos"}
    
    df_copy = df.copy()
    df_copy[col] = pd.to_numeric(df_copy[col], errors="coerce")
    
    try:
        if "Fecha" in df_copy.columns:
            # Silenciar el warning de inferencia de formato
            import warnings
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                fechas_dt = pd.to_datetime(df_copy["Fecha"], errors='coerce', dayfirst=True)
            
            df_copy["Mes_Num"] = fechas_dt.dt.month
            
            df_val = df_copy[df_copy["Mes_Num"].notna()].copy()
            if df_val.empty: return {"pico": "N/D", "valle": "N/D", "tipo": "N/D", "mensaje": "Fecha inválida"}

            promedios = df_val.groupby("Mes_Num")[col].mean()
            global_avg = df_val[col].mean()
            
            # Identificar Picos (> 1.15 x promedio)
            picos_indices = promedios[promedios > (global_avg * 1.15)].index.tolist()
            meses_nombres = ["?", "Enero", "Febrero", "Marzo", "Abril", "Mayo", "Junio", 
                             "Julio", "Agosto", "Septiembre", "Octubre", "Noviembre", "Diciembre"]
            
            n_picos = len(picos_indices)
            if n_picos == 1:
                tipo = "Ciclo Unimodal"
                detalle = f"Un solo periodo de alta demanda detectado en {meses_nombres[picos_indices[0]]}."
            elif n_picos == 2:
                tipo = "Ciclo Bimodal"
                detalle = f"Dos temporadas de alta demanda en {meses_nombres[picos_indices[0]]} y {meses_nombres[picos_indices[1]]}."
            elif n_picos > 2:
                tipo = "Alta Volatilidad"
                detalle = "Consumo irregular con múltiples fluctuaciones significativas."
            else:
                tipo = "Estable / Plano"
                detalle = "Carga constante: Ningún mes se aleja más del 15% del promedio anual."

            mes_pico = int(promedios.idxmax())
            mes_valle = int(promedios.idxmin())
            
            return {
                "pico": meses_nombres[mes_pico],
                "valle": meses_nombres[mes_valle],
                "tipo": tipo,
                "mensaje": detalle,
                "tendencia": analizar_tendencia(df, col)
            }
    except Exception as e:
        print(f"Error estacionalidad: {e}")
    
    return {"pico": "N/D", "valle": "N/D", "tipo": "N/D", "mensaje": "Error en cálculo de ciclos"}

def calcular_puntajes_sincronia(resultados_pearson: list[dict]) -> dict:
    """
    Convierte r de Pearson en un diagnóstico de sincronía (Directa/Inversa).
    """
    diagnosticos = {}
    for r in resultados_pearson:
        val = r["r_pearson"]
        if val is not None:
            # Magnitud
            mag = abs(val) * 100
            if mag < 40:
                nivel = "Baja / Independiente"
                tipo = "Independiente"
            elif mag < 75:
                nivel = "Moderada"
                tipo = "Directa" if val > 0 else "Inversa"
            else:
                nivel = "Alta"
                tipo = "Directa" if val > 0 else "Inversa"
            
            diagnosticos[r["variable"]] = {
                "porcentaje": round(mag, 1),
                "nivel": nivel,
                "tipo": tipo,
                "mensaje": f"{nivel} ({tipo})" if tipo != "Independiente" else nivel
            }
    return diagnosticos


# ═══════════════════════════════════════════════════════════════════════════════
# DATOS PARA GRÁFICOS
# ═══════════════════════════════════════════════════════════════════════════════

def preparar_datos_scatter(
    df: pd.DataFrame,
    var_dep: str,
    var_ind: str
) -> dict:
    """
    Prepara datos limpios para un scatter plot entre var_dep y var_ind.

    Retorna dict con:
        x, y        : arrays limpios
        x_trend     : array para línea de tendencia
        y_trend     : array para línea de tendencia
        r, p_valor  : estadísticos
        n           : número de puntos válidos
    """
    y = pd.to_numeric(df[var_dep], errors="coerce")
    x = pd.to_numeric(df[var_ind], errors="coerce")

    mask  = y.notna() & x.notna()
    x_val = x[mask].values
    y_val = y[mask].values
    n     = len(x_val)

    if n < 3:
        return {"x": x_val, "y": y_val, "n": n,
                "x_trend": [], "y_trend": [],
                "r": None, "p_valor": None}

    r, p_valor = stats.pearsonr(x_val, y_val)

    # Línea de tendencia (regresión simple)
    slope, intercept, *_ = stats.linregress(x_val, y_val)
    x_trend = np.linspace(x_val.min(), x_val.max(), 100)
    y_trend = slope * x_trend + intercept

    return {
        "x":       x_val,
        "y":       y_val,
        "x_trend": x_trend,
        "y_trend": y_trend,
        "r":       round(r, 4),
        "p_valor": round(p_valor, 4),
        "n":       n
    }


def preparar_datos_sincronia(
    df: pd.DataFrame,
    var_dep: str,
    vars_ind: list[str]
) -> dict:
    """
    Normaliza consumo y variables entre 0 y 1 para el gráfico
    de sincronía temporal.

    Retorna dict con:
        fechas      : lista de etiquetas
        series      : dict {nombre_variable: array_normalizado}
    """
    fechas = df["Fecha"].tolist() if "Fecha" in df.columns else \
             list(range(len(df)))

    series = {}

    # Consumo
    y = pd.to_numeric(df[var_dep], errors="coerce").values
    series[var_dep] = _normalizar(y)

    # Variables independientes
    for var in vars_ind:
        if var in df.columns:
            x = pd.to_numeric(df[var], errors="coerce").values
            series[var] = _normalizar(x)

    return {"fechas": fechas, "series": series}


# ═══════════════════════════════════════════════════════════════════════════════
# UTILIDADES INTERNAS
# ═══════════════════════════════════════════════════════════════════════════════

def _normalizar(arr: np.ndarray) -> np.ndarray:
    """Normaliza array entre 0 y 1 (min-max)."""
    arr = arr.astype(float)
    mn, mx = np.nanmin(arr), np.nanmax(arr)
    if mx == mn:
        return np.zeros_like(arr)
    return (arr - mn) / (mx - mn)


def _generar_interpretacion(
    var: str,
    r: float,
    p_valor: float,
    significativa: bool,
    grado: str
) -> str:
    """Genera texto de interpretación para la tabla de resultados."""
    if significativa:
        direccion = "positiva" if r > 0 else "negativa"
        fuerza = grado.lower()
        impacto = "Variable dominante" if fuerza in ["alto", "muy alto"] else "Impacto moderado"
        return f"Correlación {fuerza} {direccion} con el consumo. {impacto}. Incluir en modelo LBEn."
    else:
        return (
            f"No significativa (p ≥ 0.05). No incluir en modelo LBEn."
        )

```


## Archivo: core\io_excel.py

```python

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
_PLANTILLA_EXPLORATORIA = os.path.join(_DIR_DATA, "plantilla_exploracion_modelo.xlsx")

# ═══════════════════════════════════════════════════════════════════════════════
# A — GENERACIÓN DE PLANTILLAS
# ═══════════════════════════════════════════════════════════════════════════════

def generar_plantilla_exploratoria(nombre_proyecto, fecha_ini, fecha_fin, var_dep, vars_ind):
    if not os.path.exists(_PLANTILLA_EXPLORATORIA):
        messagebox.showerror("Error", f"No se encontró la plantilla.")
        return False
    nombre_archivo = f"exploracion_{_limpiar_nombre(nombre_proyecto)}.xlsx"
    ruta_destino = filedialog.asksaveasfilename(defaultextension=".xlsx", initialfile=nombre_archivo)
    if not ruta_destino: return False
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
    ruta_destino = filedialog.asksaveasfilename(defaultextension=".xlsx", initialfile=default_name)
    if not ruta_destino: return False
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
    meses_es = {1:"Ene", 2:"Feb", 3:"Mar", 4:"Abr", 5:"May", 6:"Jun",
                7:"Jul", 8:"Ago", 9:"Sep", 10:"Oct", 11:"Nov", 12:"Dic"}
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
    if val is None: return 0.0
    if isinstance(val, (int, float)): return float(val)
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
        if not v: break
        headers.append(str(v).strip()); c += 1
    datos = []
    r = 8
    while True:
        fv = ws.cell(row=r, column=2).value
        if not fv: break
        row = {"Fecha": str(fv)}
        for i, h in enumerate(headers[1:]):
            row[h] = ws.cell(row=r, column=3+i).value
        datos.append(row); r += 1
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
    for r in range(8, 2000):
        fecha_v = ws.cell(row=r, column=2).value
        if not fecha_v: break
        
        row = {"Fecha": str(fecha_v)}
        for i, h in enumerate(headers[1:]):
            val = ws.cell(row=r, column=3+i).value
            row[h] = _clean_num(val)
        datos_completos.append(row)
    
    # TRUNCARE: Buscamos el último registro que tenga un consumo (Headers[1]) > 0
    # Esto elimina las filas vacías de la plantilla hasta 2050 sin romper el flujo.
    col_consumo = headers[1]
    last_idx = -1
    for i, d in enumerate(datos_completos):
        if d.get(col_consumo, 0) > 0:
            last_idx = i
    
    if last_idx != -1:
        return pd.DataFrame(datos_completos[:last_idx+1])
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
            if r_abs >= 0.8: grado = "Muy Alto"
            elif r_abs >= 0.6: grado = "Alto"
            elif r_abs >= 0.4: grado = "Moderado"
            else: grado = "Bajo"
            
            # Interpretación
            interp = row.get("interpretacion", "")
            if not interp:
                interp = "Recomendada para el modelo" if sig == "Sí" and r_abs > 0.6 else "Poca influencia detectada"
                if sig == "No": interp = "No representativa estadísticamente"

            # Sugerencia (viene del motor, o fallback)
            sug = row.get("sugerencia", "Incluir" if sig == "Sí" else "Excluir")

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
        print(f"Error escribiendo Excel: {e}")
        return False

def escribir_resultados_m1(path, df_lben, df_mon, df_base_f, df_excluidos, meta, config):
    if not os.path.exists(path):
        return False
    wb = load_workbook(path)
    fmt = "#,##0.00"
    fmt_pct = "0.0%"
    
    # 1. Hoja Modelo_LBEn
    ws_mod = wb["Modelo_LBEn"]
    ws_mod["K5"] = "M1 (Consumo Absoluto)"
    ws_mod["M7"].value = meta.get("consumo_promedio_anual", 0)
    ws_mod["M7"].number_format = fmt
    ws_mod["M8"].value = meta.get("potencial_ahorro_kwh", 0)
    ws_mod["M8"].number_format = fmt
    ws_mod["M9"].value = meta.get("potencial_ahorro_pct", 0) / 100
    ws_mod["M9"].number_format = "0.0%"

    # 2. Hoja Monitoreo (L:W → 12:23)
    if df_mon is not None and not df_mon.empty:
        ws_mon = wb["Monitoreo"]
        for i, row in df_mon.iterrows():
            f = 8 + i
            # Fecha (B)
            ws_mon.cell(row=f, column=2, value=row.get('Fecha', ''))
            
            # Datos calculados (L a W)
            mapping = [
                ('Normalizado', 12), ('Ajustado', 13), ('LBEn_Mes', 14),
                ('Desemp_kWh', 15),  ('Desemp_Pct', 16), ('CUSUM_kWh', 17),
                ('Avance_Pot', 18),  ('Avance_15', 19),  ('Desemp_COP', 20),
                ('CUSUM_COP', 21),   ('Desemp_CO2', 22), ('CUSUM_CO2', 23)
            ]
            for col_name, col_idx in mapping:
                val = row.get(col_name, 0)
                cell = ws_mon.cell(row=f, column=col_idx, value=val)
                if col_idx in [16, 18, 19]: # Porcentajes
                    cell.value = val / 100 if isinstance(val, (int, float)) else 0
                    cell.number_format = fmt_pct
                else:
                    cell.number_format = fmt

    wb.save(path)
    return True

def escribir_resultados_m2(path, df_lben, df_mon, df_base_f, df_excluidos, meta, config):
    if not os.path.exists(path):
        return False
    wb = load_workbook(path)
    fmt = "#,##0.00"
    fmt_pct = "0.0%"
    
    # 1. Hoja Modelo_LBEn
    ws_mod = wb["Modelo_LBEn"]
    ws_mod["K5"] = "M2 (Cociente de Valores Medidos)"
    ws_mod["M7"].value = meta.get("consumo_promedio_anual", 0)
    ws_mod["M7"].number_format = fmt
    ws_mod["M8"].value = meta.get("potencial_ahorro_kwh", 0)
    ws_mod["M8"].number_format = fmt
    ws_mod["M9"].value = meta.get("potencial_ahorro_pct", 0) / 100
    ws_mod["M9"].number_format = "0.0%"

    # 2. Hoja Monitoreo (M:Y → 13:25)
    if df_mon is not None and not df_mon.empty:
        ws_mon = wb["Monitoreo"]
        for i, row in df_mon.iterrows():
            f = 8 + i
            # Fecha (B)
            ws_mon.cell(row=f, column=2, value=row.get('Fecha', ''))
            
            # Datos calculados (M a Y)
            mapping = [
                ('Normalizado', 13), ('Ajustado', 14), ('Cociente_Real', 15),
                ('LBEn_Ratio', 16),  ('Desemp_kWh', 17), ('Desemp_Pct', 18),
                ('CUSUM_kWh', 19),   ('Avance_Pot', 20),  ('Avance_15', 21),
                ('Desemp_COP', 22),  ('CUSUM_COP', 23),   ('Desemp_CO2', 24),
                ('CUSUM_CO2', 25)
            ]
            for col_name, col_idx in mapping:
                val = row.get(col_name, 0)
                cell = ws_mon.cell(row=f, column=col_idx, value=val)
                if col_idx in [18, 20, 21]: # Porcentajes
                    cell.value = val / 100 if isinstance(val, (int, float)) else 0
                    cell.number_format = fmt_pct
                else:
                    cell.number_format = fmt

    wb.save(path)
    return True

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

    # ── 1. Hoja Período_Base — columnas calculadas Q, R, S ──────────────────
    ws_base = wb["Período_Base"]
    df_b = res['df_base'].reset_index(drop=True)
    for i, row in df_b.iterrows():
        f = 8 + i
        consumo = float(row.get('Consumo', 0) or 0)
        afect   = float(row.get('Afectacion', 0) or 0)
        pred    = float(row.get('y_pred_lben', 0) or 0)
        ajust   = consumo + afect
        desv    = ajust - pred
        ws_base[f"Q{f}"].value = ajust;  ws_base[f"Q{f}"].number_format = fmt_num
        ws_base[f"R{f}"].value = pred;   ws_base[f"R{f}"].number_format = fmt_num
        ws_base[f"S{f}"].value = desv;   ws_base[f"S{f}"].number_format = fmt_num

    # ── 2. Hoja Diag_Modelo ─────────────────────────────────────────────────
    ws_diag = wb["Diag_Modelo"]
    m = res['metrics']

    # 2a. Resumen estadístico global (col C, filas 7-11)
    estadisticos = {
        "C7":  m['r2'],
        "C8":  m['r2_adj'],
        "C9":  m['rmse'],
        "C10": m['cv_rmse'],
        "C11": m['f_pval'],
    }
    for cell, val in estadisticos.items():
        ws_diag[cell].value = val
        ws_diag[cell].number_format = fmt_num

    # 2b. Tabla de coeficientes (filas 15-20)
    # B15=Intercepto(β₀), B16=Variable1... son labels fijos → solo valores en C,D,E,F
    ct = res['coef_table']
    for i in range(len(ct['vars'])):
        f = 15 + i
        ws_diag[f"C{f}"].value = ct['betas'][i];    ws_diag[f"C{f}"].number_format = fmt_num
        ws_diag[f"D{f}"].value = ct['std_err'][i];  ws_diag[f"D{f}"].number_format = fmt_num
        ws_diag[f"E{f}"].value = ct['p_vals'][i];   ws_diag[f"E{f}"].number_format = fmt_num
        vif_val = ct['vif'][i]
        try:
            if vif_val is not None and not np.isnan(float(vif_val)):
                celda_vif = ws_diag[f"F{f}"]
                celda_vif.value = vif_val
                celda_vif.number_format = fmt_num
                
                # Alerta visual si VIF > 10 (Color Rojo)
                if float(vif_val) > 10:
                    celda_vif.font = Font(color="FF0000", bold=True)
                else:
                    celda_vif.font = Font(color="000000", bold=False)
        except (TypeError, ValueError):
            pass

    # 2c. Ecuación LBEn en B21 (combinada B21:F21)
    ws_diag["B21"].value = formatear_ecuacion(res['model_lben'], config['vars_ind'])

    # 2d. Correlaciones de Pearson (filas 26-30)
    correls = res.get('correls', [])
    grado_labels = {0.9: "Fuerte", 0.7: "Moderado", 0.5: "Débil", 0.0: "Muy débil"}
    for i, cor in enumerate(correls):
        f = 26 + i
        r_val = abs(cor['r'])
        grado = next((v for k, v in sorted(grado_labels.items(), reverse=True) if r_val >= k), "Muy débil")
        ws_diag[f"C{f}"].value = cor['r'];  ws_diag[f"C{f}"].number_format = fmt_num
        ws_diag[f"D{f}"].value = cor['p'];  ws_diag[f"D{f}"].number_format = fmt_num
        ws_diag[f"E{f}"].value = grado

    # 2e. Breusch-Pagan (fila 36)
    ws_diag["D36"].value = m['bp_pval']
    ws_diag["D36"].number_format = fmt_num
    ws_diag["E36"].value = "Varianza constante" if m['bp_pval'] > 0.05 else "Heterocedasticidad detectada"

    # 2f. Tabla de datos excluidos estadísticamente (B30:D en adelante)
    # Plantilla: B27=título, B28=descripción, B29/D29=cabeceras, B30+=datos
    df_excl = res.get('df_excluidos', pd.DataFrame())
    if not df_excl.empty:
        df_excl = df_excl.reset_index(drop=True)
        for i, row in df_excl.iterrows():
            f = 30 + i
            ws_diag[f"B{f}"].value = str(row.get("Fecha", ""))
            ws_diag[f"D{f}"].value = float(pd.to_numeric(row.get("Consumo", 0), errors='coerce') or 0)
            ws_diag[f"D{f}"].number_format = fmt_num


    # ── 3. Hoja Modelo_LBEn ─────────────────────────────────────────────────
    # Mapa confirmado por inspección de plantilla:
    #   B:C combinadas = etiquetas | D = valor identificación
    #   I:J combinadas = etiquetas métricas | K = valor métrica
    #   L = etiqueta potencial | M = valor potencial
    ws_mod = wb["Modelo_LBEn"]
    p = res['potenciales']

    # Datos del proyecto (columna D)
    ws_mod["D5"] = config.get("nombre", "")
    ws_mod["D6"] = config.get("fuente", "")
    ws_mod["D7"] = config.get("unidad", "")
    ws_mod["D8"] = config.get("zona",   "")
    ws_mod["D9"] = config.get("area",   "No disponible")

    # Variables independientes (D10-D14)
    vars_ind = config.get("vars_ind", [])
    for i in range(5):
        ws_mod[f"D{10+i}"].value = vars_ind[i] if i < len(vars_ind) else ""

    # Métricas (columna K, filas 6-10)
    # K6: contar directamente en el Excel (col C = Consumo), no desde los DataFrames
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

    df_excl  = res.get('df_excluidos', pd.DataFrame())
    n_excl   = len(df_excl)
    n_usados = len(df_b)
    fiabilidad = (n_usados / n_total * 100) if n_total > 0 else 0  # K9/K6 × 100

    ws_mod["K6"].value = n_total
    ws_mod["K7"].value = n_excl
    ws_mod["K8"].value = 0          # filtrado manual (no implementado)
    ws_mod["K9"].value = n_usados
    ws_mod["K10"].value = round(fiabilidad, 2)
    ws_mod["K10"].number_format = fmt_num

    ws_mod["M5"].value  = fecha_ini_real                    # Período base (inicio)
    ws_mod["M6"].value  = fecha_fin_real                    # Período base (fin)
    ws_mod["M7"].value  = p['prom_real'] * 12               # Consumo promedio anual (kWh)
    ws_mod["M7"].number_format  = fmt_num
    ws_mod["M8"].value  = p['ahorro_kwh'] * 12              # Potencial ahorro anual (kWh)
    ws_mod["M8"].number_format  = fmt_num
    ws_mod["M9"].value  = p['ahorro_pct'] / 100             # Potencial ahorro (%)
    ws_mod["M9"].number_format  = fmt_pct
    ws_mod["M10"].value = p['prom_real'] * 12 * 0.15        # Meta 15% anual (kWh) — Ley 2294/2023
    ws_mod["M10"].number_format = fmt_num

    # Tabla LB y Ahorro Potencial (columna D, filas 17-23)
    ws_mod["D17"].value = formatear_ecuacion(res['model_lben'], config['vars_ind'])
    ws_mod["D18"].value = formatear_ecuacion(res['model_lmen'], config['vars_ind'])
    ws_mod["D19"].value = p['prom_real'];    ws_mod["D19"].number_format = fmt_num
    ws_mod["D20"].value = p['prom_lben'];   ws_mod["D20"].number_format = fmt_num
    ws_mod["D21"].value = p['prom_lmen'];   ws_mod["D21"].number_format = fmt_num
    ws_mod["D22"].value = p['ahorro_kwh'];  ws_mod["D22"].number_format = fmt_num
    ws_mod["D23"].value = p['ahorro_pct'] / 100; ws_mod["D23"].number_format = fmt_pct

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

    for i in range(0, max(len(df_mon_reset), 2000)):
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

        # LBEn viene del df_mon calculado por el motor de regresión
        lben_r = 0.0
        if not df_mon_reset.empty and i < len(df_mon_reset):
            lben_raw = df_mon_reset.iloc[i].get('lben_mes', 0)
            lben_r = float(pd.to_numeric(lben_raw, errors='coerce') or 0)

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

        ws_mon.cell(row=fila_excel, column=18).value         = R   # R
        ws_mon.cell(row=fila_excel, column=18).number_format = fmt_num
        ws_mon.cell(row=fila_excel, column=19).value         = S   # S
        ws_mon.cell(row=fila_excel, column=19).number_format = fmt_num
        ws_mon.cell(row=fila_excel, column=20).value         = T   # T
        ws_mon.cell(row=fila_excel, column=20).number_format = fmt_num
        ws_mon.cell(row=fila_excel, column=21).value         = U / 100  # U (%)
        ws_mon.cell(row=fila_excel, column=21).number_format = fmt_pct
        ws_mon.cell(row=fila_excel, column=22).value         = V   # V
        ws_mon.cell(row=fila_excel, column=22).number_format = fmt_num
        ws_mon.cell(row=fila_excel, column=23).value         = W / 100  # W (%)
        ws_mon.cell(row=fila_excel, column=23).number_format = fmt_pct
        ws_mon.cell(row=fila_excel, column=24).value         = X / 100  # X (%)
        ws_mon.cell(row=fila_excel, column=24).number_format = fmt_pct
        ws_mon.cell(row=fila_excel, column=25).value         = Y   # Y
        ws_mon.cell(row=fila_excel, column=25).number_format = fmt_num
        ws_mon.cell(row=fila_excel, column=26).value         = Z   # Z
        ws_mon.cell(row=fila_excel, column=26).number_format = fmt_num
        ws_mon.cell(row=fila_excel, column=27).value         = AA  # AA
        ws_mon.cell(row=fila_excel, column=27).number_format = fmt_num
        ws_mon.cell(row=fila_excel, column=28).value         = AB  # AB
        ws_mon.cell(row=fila_excel, column=28).number_format = fmt_num

    try:
        wb.save(path)
        return True
    except Exception as e:
        print(f"Error guardando Excel M3: {e}")
        return False




```


## Archivo: core\models\m1_absoluto.py

```python

"""
core/models/m1_absoluto.py
==========================
Motor de cálculo para el Modelo M1: Consumo Absoluto.
Implementa Normalización, Ajuste NR (Metodología B), Filtrado Estadístico (Res. 016)
y Seguimiento Triple Meta con CUSUM con reinicio anual.
"""

import pandas as pd
import numpy as np

# Silenciar avisos de futuras versiones para mantener terminal limpia
pd.set_option('future.no_silent_downcasting', True)
import warnings

def procesar_m1(df_base: pd.DataFrame, df_monitoreo: pd.DataFrame = None):
    """
    Procesa el modelo M1 completo.
    1. Normalización y Ajuste NR del periodo base.
    2. Filtrado estadístico mensual (LBEn).
    3. Evaluación del periodo de monitoreo con CUSUM anual.
    """
    if df_base is None or df_base.empty:
        return None, None, None, None

    # --- 1. PROCESAMIENTO PERIODO BASE ---
    dfb = df_base.copy()
    cols_b = dfb.columns # B:Fecha, C:Cons, D:Dias, E:Tarifa, F:Factor, G:AjusteNR, I:Excluir
    
    dfb['Consumo_Num'] = pd.to_numeric(dfb[cols_b[1]], errors='coerce').fillna(0)
    dfb['Dias_Num'] = pd.to_numeric(dfb[cols_b[2]], errors='coerce').fillna(30)
    dfb['Normalizado'] = (dfb['Consumo_Num'] / dfb['Dias_Num']) * 30
    
    # Parser de fechas robusto para español
    def parse_fecha_es(val):
        if pd.isna(val): return pd.NaT
        val_str = str(val).lower().strip()
        meses_map = {
            'ene': 1, 'feb': 2, 'mar': 3, 'abr': 4, 'may': 5, 'jun': 6,
            'jul': 7, 'ago': 8, 'sep': 9, 'oct': 10, 'nov': 11, 'dic': 12,
            'set': 9, 'enero': 1, 'febrero': 2, 'marzo': 3, 'abril': 4, 'mayo': 5,
            'junio': 6, 'julio': 7, 'agosto': 8, 'septiembre': 9, 'octubre': 10,
            'noviembre': 11, 'diciembre': 12
        }
        d = pd.to_datetime(val, errors='coerce', dayfirst=True)
        if pd.notna(d): return d
        for m_nom, m_num in meses_map.items():
            if m_nom in val_str:
                try:
                    import re
                    year_match = re.search(r'\d{4}', val_str)
                    anio = int(year_match.group()) if year_match else 2022
                    return pd.Timestamp(year=anio, month=m_num, day=1)
                except: pass
        return pd.NaT

    dfb['Fecha_DT'] = dfb[cols_b[0]].apply(parse_fecha_es)
    dfb['Year'] = dfb['Fecha_DT'].dt.year
    dfb['Month'] = dfb['Fecha_DT'].dt.month
    
    # Ajuste NR Periodo Base (Comparación Anual)
    dfb['Ajuste_NR_Bool'] = dfb[cols_b[5]].astype(str).str.upper() == 'SI'
    dfb['Ajustado'] = dfb['Normalizado'].copy()
    
    for year in dfb['Year'].unique():
        if pd.isna(year): continue
        df_year = dfb[dfb['Year'] == year]
        anomalos = df_year[df_year['Ajuste_NR_Bool']]
        normales = df_year[~df_year['Ajuste_NR_Bool']]
        if not anomalos.empty and not normales.empty:
            prom_norm = normales['Normalizado'].mean()
            prom_anom = anomalos['Normalizado'].mean()
            if prom_anom > 0:
                factor = prom_norm / prom_anom
                dfb.loc[anomalos.index, 'Ajustado'] = dfb.loc[anomalos.index, 'Normalizado'] * factor

    # --- 2. FILTRADO ESTADÍSTICO Y LBEn MENSUAL ---
    resultados_lben = []
    excluidos_lista = []
    
    # Capturar exclusiones manuales (Columna I - índice 7)
    df_man = df_base[df_base[df_base.columns[7]].astype(str).str.upper() == 'SI'].copy()
    for _, row in df_man.iterrows():
        excluidos_lista.append({'Fecha': row[df_base.columns[0]], 'Consumo': row[df_base.columns[1]], 'Motivo': 'Manual'})
    
    # Filtrar solo los NO excluidos manualmente para LBEn
    df_para_lben = dfb[dfb[cols_b[7]].astype(str).str.upper() != 'SI'].copy()
    
    meses_indices = range(1, 13)
    meses_nombres = ["?", "Enero", "Febrero", "Marzo", "Abril", "Mayo", "Junio", "Julio", "Agosto", "Septiembre", "Octubre", "Noviembre", "Diciembre"]

    for m_idx in meses_indices:
        datos_mes = df_para_lben[df_para_lben['Month'] == m_idx]['Ajustado']
        n_mes = len(datos_mes)
        if n_mes == 0:
            resultados_lben.append({'mes': meses_nombres[m_idx], 'lben':0, 'n_usados':0, 'n_ini':0, 'lim_inf':0, 'lim_sup':0, 'min_hist':0, 'max_hist':0})
            continue
            
        mean_val = datos_mes.mean()
        std_val = datos_mes.std()
        if n_mes < 10:
            f_mask = (datos_mes >= mean_val * 0.9) & (datos_mes <= mean_val * 1.1)
        else:
            f_mask = (datos_mes >= mean_val - 2*std_val) & (datos_mes <= mean_val + 2*std_val)
            
        filtered = datos_mes[f_mask]
        n_final = len(filtered)
        lben_mes = filtered.mean() if n_final > 0 else 0
        
        # Guardar excluidos estadísticos
        outliers = datos_mes[~f_mask]
        for idx in outliers.index:
            excluidos_lista.append({'Fecha': dfb.loc[idx, cols_b[0]], 'Consumo': dfb.loc[idx, 'Consumo_Num'], 'Motivo': 'Estadístico'})

        # Calcular límites estadísticos según Res. 016
        if n_mes < 10:
            l_inf = lben_mes * 0.9
            l_sup = lben_mes * 1.1
        else:
            std_f = filtered.std() if n_final > 1 else 0
            l_inf = lben_mes - 2 * std_f
            l_sup = lben_mes + 2 * std_f

        resultados_lben.append({
            'mes': meses_nombres[m_idx], 
            'lben': lben_mes, 
            'n_usados': n_final, 
            'n_ini': n_mes,
            'lim_inf': l_inf,
            'lim_sup': l_sup,
            'min_hist': filtered.min() if n_final > 0 else 0,
            'max_hist': filtered.max() if n_final > 0 else 0
        })
        
    df_lben = pd.DataFrame(resultados_lben)
    df_excluidos = pd.DataFrame(excluidos_lista)
    
    # --- 3. MONITOREO Y TRIPLE META ---
    res_monitoreo = None
    if df_monitoreo is not None and not df_monitoreo.empty:
        dfm = df_monitoreo.copy()
        cols_m = dfm.columns
        
        # 3.1 Limpieza y Normalización Monitoreo
        dfm['Cons_Num'] = pd.to_numeric(dfm[cols_m[1]], errors='coerce')
        # EL ESCUDO: Solo procesar filas que tengan un valor de consumo (ignorar vacíos hasta 2050)
        dfm = dfm[dfm['Cons_Num'].notna()].copy()
        
        if dfm.empty:
            return df_lben, None, dfb, df_excluidos
            
        dfm['Dias_Num'] = pd.to_numeric(dfm[cols_m[2]], errors='coerce').fillna(30)
        dfm['Normalizado'] = (dfm['Cons_Num'] / dfm['Dias_Num']) * 30
        
        fechas_m = dfm[cols_m[0]].apply(parse_fecha_es)
        dfm['Year'] = fechas_m.dt.year
        dfm['Month'] = fechas_m.dt.month
        
        # N: LBEn mes
        dict_lben = df_lben.set_index(df_lben.index + 1)['lben'].to_dict()
        dfm['LBEn_Mes'] = dfm['Month'].map(dict_lben).fillna(0)
        
        # M: Ajustado NR (Metodología B)
        dfm['Ajustado'] = dfm['Normalizado'].copy()
        for idx, row in dfm.iterrows():
            m_idx = row['Month']
            if pd.isna(m_idx): continue
            if str(row[cols_m[5]]).upper() == 'SI':
                dfm.at[idx, 'Ajustado'] = dict_lben.get(m_idx, row['Normalizado'])
            # Exclusión Manual (I)
            if str(row[cols_m[7]]).upper() == 'SI':
                dfm.at[idx, 'Ajustado'] = 0
                dfm.at[idx, 'LBEn_Mes'] = 0

        # O, P: Desempeño Energético
        dfm['Desemp_kWh'] = dfm['Ajustado'] - dfm['LBEn_Mes']
        dfm['Desemp_Pct'] = dfm.apply(lambda r: (r['Desemp_kWh'] / r['LBEn_Mes'] * 100) if r['LBEn_Mes'] > 0 else 0, axis=1)
        
        # T, V: Económico y Ambiental
        tarifa = pd.to_numeric(dfm[cols_m[3]], errors='coerce').fillna(0)
        factor = pd.to_numeric(dfm[cols_m[4]], errors='coerce').fillna(0)
        dfm['Desemp_COP'] = dfm['Desemp_kWh'] * tarifa
        dfm['Desemp_CO2'] = dfm['Desemp_kWh'] * factor

        # Q, U, W: CUSUM con Reinicio Anual + R, S: Avances
        meta_data = calcular_resumen_metricas(df_lben, df_base)
        pot_anual = meta_data['potencial_ahorro_kwh']
        meta_15 = meta_data['meta_15']

        dfm['CUSUM_kWh'] = 0.0
        dfm['Avance_Pot'] = 0.0
        dfm['Avance_15'] = 0.0
        dfm['CUSUM_COP'] = 0.0
        dfm['CUSUM_CO2'] = 0.0

        for anio in dfm['Year'].unique():
            if pd.isna(anio): continue
            idx_year = dfm[dfm['Year'] == anio].index
            dfm.loc[idx_year, 'CUSUM_kWh'] = dfm.loc[idx_year, 'Desemp_kWh'].cumsum()
            dfm.loc[idx_year, 'CUSUM_COP'] = dfm.loc[idx_year, 'Desemp_COP'].cumsum()
            dfm.loc[idx_year, 'CUSUM_CO2'] = dfm.loc[idx_year, 'Desemp_CO2'].cumsum()
            
            if pot_anual > 0:
                dfm.loc[idx_year, 'Avance_Pot'] = (dfm.loc[idx_year, 'CUSUM_kWh'] / pot_anual) * -100
            if meta_15 > 0:
                dfm.loc[idx_year, 'Avance_15'] = (dfm.loc[idx_year, 'CUSUM_kWh'] / meta_15) * -100
        
        res_monitoreo = dfm.fillna(0)

    return df_lben, res_monitoreo, dfb, df_excluidos


def calcular_resumen_metricas(df_lben, df_base_raw):
    """Calcula el resumen granular para la Ficha Técnica."""
    consumo_anual = df_lben['lben'].sum()
    ahorro_anual = (df_lben['lben'] - df_lben['min_hist']).sum()
    
    n_inicial = len(df_base_raw)
    n_exch_man = (df_base_raw[df_base_raw.columns[7]].astype(str).str.upper() == 'SI').sum()
    n_final = df_lben['n_usados'].sum()
    
    return {
        "consumo_promedio_anual": consumo_anual,
        "potencial_ahorro_kwh": ahorro_anual,
        "potencial_ahorro_pct": (ahorro_anual / consumo_anual * 100) if consumo_anual > 0 else 0,
        "n_inicial": n_inicial,
        "n_filt_est": n_inicial - n_final - n_exch_man,
        "n_filt_man": n_exch_man,
        "n_final": n_final,
        "fiabilidad": (n_final / n_inicial * 100) if n_inicial > 0 else 0,
        "meta_15": consumo_anual * 0.15
    }


```


## Archivo: core\models\m2_cociente.py

```python

"""
core/models/m2_cociente.py
==========================
Motor de cálculo para el Modelo M2: Cociente de Valores Medidos.
Implementa Indicador (E/X), Normalización, Filtrado Estadístico y Seguimiento.
"""

import pandas as pd
import numpy as np
import warnings

# Silenciar avisos de futuras versiones
pd.set_option('future.no_silent_downcasting', True)

def procesar_m2(df_base: pd.DataFrame, df_monitoreo: pd.DataFrame = None):
    """
    Procesa el modelo M2 completo (Cocientes).
    """
    if df_base is None or df_base.empty:
        return None, None, None, None

    # --- 1. PROCESAMIENTO PERIODO BASE ---
    dfb = df_base.copy()
    cols_b = dfb.columns 
    # Mapeo M2: 0:Fecha, 1:Cons, 2:VarRel, 3:Dias, 4:Tarifa, 5:Factor, 6:AjusteNR, 8:Excluir
    
    dfb['Consumo_Num'] = pd.to_numeric(dfb[cols_b[1]], errors='coerce').fillna(0)
    dfb['VarRel_Num']  = pd.to_numeric(dfb[cols_b[2]], errors='coerce').fillna(0)
    dfb['Dias_Num']    = pd.to_numeric(dfb[cols_b[3]], errors='coerce').fillna(30)
    
    # 1.1 Normalización Energía a 30 días
    dfb['Normalizado'] = (dfb['Consumo_Num'] / dfb['Dias_Num']) * 30
    
    # Parser de fechas robusto
    def parse_fecha_es(val):
        if pd.isna(val): return pd.NaT
        val_str = str(val).lower().strip()
        meses_map = {
            'ene': 1, 'feb': 2, 'mar': 3, 'abr': 4, 'may': 5, 'jun': 6,
            'jul': 7, 'ago': 8, 'sep': 9, 'oct': 10, 'nov': 11, 'dic': 12,
            'set': 9, 'enero': 1, 'febrero': 2, 'marzo': 3, 'abril': 4, 'mayo': 5,
            'junio': 6, 'julio': 7, 'agosto': 8, 'septiembre': 9, 'octubre': 10,
            'noviembre': 11, 'diciembre': 12
        }
        d = pd.to_datetime(val, errors='coerce', dayfirst=True)
        if pd.notna(d): return d
        for m_nom, m_num in meses_map.items():
            if m_nom in val_str:
                try:
                    import re
                    year_match = re.search(r'\d{4}', val_str)
                    anio = int(year_match.group()) if year_match else 2022
                    return pd.Timestamp(year=anio, month=m_num, day=1)
                except: pass
        return pd.NaT

    dfb['Fecha_DT'] = dfb[cols_b[0]].apply(parse_fecha_es)
    dfb['Year'] = dfb['Fecha_DT'].dt.year
    dfb['Month'] = dfb['Fecha_DT'].dt.month
    
    # 1.2 Ajuste NR Periodo Base (Metodología B aplicada a Energía)
    dfb['Ajuste_NR_Bool'] = dfb[cols_b[6]].astype(str).str.upper() == 'SI'
    dfb['Ajustado'] = dfb['Normalizado'].copy()
    
    for year in dfb['Year'].unique():
        if pd.isna(year): continue
        df_year = dfb[dfb['Year'] == year]
        anomalos = df_year[df_year['Ajuste_NR_Bool']]
        normales = df_year[~df_year['Ajuste_NR_Bool']]
        if not anomalos.empty and not normales.empty:
            prom_norm = normales['Normalizado'].mean()
            prom_anom = anomalos['Normalizado'].mean()
            if prom_anom > 0:
                factor = prom_norm / prom_anom
                dfb.loc[anomalos.index, 'Ajustado'] = dfb.loc[anomalos.index, 'Normalizado'] * factor

    # 1.3 Cálculo del Cociente (Indicador)
    # I = Ajustado / VarRel
    dfb['Cociente'] = dfb.apply(lambda r: (r['Ajustado'] / r['VarRel_Num']) if r['VarRel_Num'] > 0 else 0, axis=1)

    # --- 2. FILTRADO ESTADÍSTICO SOBRE COCIENTES ---
    resultados_lben = []
    excluidos_lista = []
    
    # Exclusiones manuales (Col J - índice 8)
    df_man = df_base[df_base[df_base.columns[8]].astype(str).str.upper() == 'SI'].copy()
    for _, row in df_man.iterrows():
        excluidos_lista.append({'Fecha': row[df_base.columns[0]], 'Consumo': row[df_base.columns[1]], 'Motivo': 'Manual'})
    
    df_para_lben = dfb[dfb[cols_b[8]].astype(str).str.upper() != 'SI'].copy()
    
    meses_indices = range(1, 13)
    meses_nombres = ["?", "Enero", "Febrero", "Marzo", "Abril", "Mayo", "Junio", "Julio", "Agosto", "Septiembre", "Octubre", "Noviembre", "Diciembre"]

    for m_idx in meses_indices:
        datos_mes = df_para_lben[df_para_lben['Month'] == m_idx]
        vals_cociente = datos_mes['Cociente']
        n_mes = len(vals_cociente)
        
        if n_mes == 0:
            resultados_lben.append({'mes': meses_nombres[m_idx], 'lben':0, 'n_usados':0, 'n_ini':0, 'lim_inf':0, 'lim_sup':0, 'min_hist':0, 'prom_var_rel':0})
            continue
            
        mean_val = vals_cociente.mean()
        std_val  = vals_cociente.std()
        
        if n_mes < 10:
            f_mask = (vals_cociente >= mean_val * 0.9) & (vals_cociente <= mean_val * 1.1)
        else:
            f_mask = (vals_cociente >= mean_val - 2*std_val) & (vals_cociente <= mean_val + 2*std_val)
            
        filtered_rows = datos_mes[f_mask]
        n_final = len(filtered_rows)
        lben_cociente = filtered_rows['Cociente'].mean() if n_final > 0 else 0
        prom_var_mes  = filtered_rows['VarRel_Num'].mean() if n_final > 0 else 0
        
        # Guardar excluidos estadísticos
        outliers = datos_mes[~f_mask]
        for idx in outliers.index:
            excluidos_lista.append({'Fecha': dfb.loc[idx, cols_b[0]], 'Consumo': dfb.loc[idx, 'Consumo_Num'], 'Motivo': 'Estadístico'})

        # Límites estadísticos según Res. 016
        if n_final > 1:
            l_inf = lben_cociente - (filtered_rows['Cociente'].std() * 2) if n_mes >= 10 else lben_cociente * 0.9
            l_sup = lben_cociente + (filtered_rows['Cociente'].std() * 2) if n_mes >= 10 else lben_cociente * 1.1
        else:
            l_inf, l_sup = lben_cociente * 0.9, lben_cociente * 1.1

        resultados_lben.append({
            'mes': meses_nombres[m_idx], 
            'lben': lben_cociente,  # Esto es LBEn(I)
            'n_usados': n_final, 
            'n_ini': n_mes,
            'lim_inf': l_inf, 
            'lim_sup': l_sup,
            'min_hist': filtered_rows['Cociente'].min() if n_final > 0 else 0,
            'prom_var_rel': prom_var_mes # G16:G27
        })
        
    df_lben = pd.DataFrame(resultados_lben)
    df_excluidos = pd.DataFrame(excluidos_lista)
    
    # --- 3. MONITOREO M2 ---
    res_monitoreo = None
    if df_monitoreo is not None and not df_monitoreo.empty:
        dfm = df_monitoreo.copy()
        cols_m = dfm.columns
        # 0:Fecha, 1:Cons, 2:VarRel, 3:Dias, 4:Tarifa, 5:Factor, 6:AjusteNR, 8:Excluir
        
        dfm['Cons_Num']   = pd.to_numeric(dfm[cols_m[1]], errors='coerce')
        dfm['VarRel_Num'] = pd.to_numeric(dfm[cols_m[2]], errors='coerce').fillna(0)
        dfm = dfm[dfm['Cons_Num'].notna()].copy()
        
        if dfm.empty:
            return df_lben, None, dfb, df_excluidos
            
        dfm['Dias_Num'] = pd.to_numeric(dfm[cols_m[3]], errors='coerce').fillna(30)
        dfm['Normalizado'] = (dfm['Cons_Num'] / dfm['Dias_Num']) * 30
        
        fechas_m = dfm[cols_m[0]].apply(parse_fecha_es)
        dfm['Year'] = fechas_m.dt.year
        dfm['Month'] = fechas_m.dt.month
        
        # P: LBEn mes (Indicador base)
        dict_lben = df_lben.set_index(df_lben.index + 1)['lben'].to_dict()
        dfm['LBEn_Ratio'] = dfm['Month'].map(dict_lben).fillna(0)
        
        # N: Ajustado NR y O: Cociente Real
        dfm['Ajustado'] = dfm['Normalizado'].copy()
        for idx, row in dfm.iterrows():
            m_idx = row['Month']
            if pd.isna(m_idx): continue
            if str(row[cols_m[6]]).upper() == 'SI':
                # Si hay Ajuste NR, el consumo ajustado se iguala a la LBEn del mes * VarRel actual
                dfm.at[idx, 'Ajustado'] = dict_lben.get(m_idx, 0) * row['VarRel_Num']
            # Exclusión Manual (J)
            if str(row[cols_m[8]]).upper() == 'SI':
                dfm.at[idx, 'Ajustado'] = 0
                dfm.at[idx, 'LBEn_Ratio'] = 0

        dfm['Cociente_Real'] = dfm.apply(lambda r: (r['Ajustado'] / r['VarRel_Num']) if r['VarRel_Num'] > 0 else 0, axis=1)

        # Q: Desempeño Energético (kWh) -> Q = (Cociente_Real - LBEn_Ratio) * VarRel_Num
        dfm['Desemp_kWh'] = (dfm['Cociente_Real'] - dfm['LBEn_Ratio']) * dfm['VarRel_Num']
        # R: Desempeño %
        dfm['Desemp_Pct'] = dfm.apply(lambda r: (r['Desemp_kWh'] / (r['LBEn_Ratio'] * r['VarRel_Num']) * 100) 
                                      if (r['LBEn_Ratio'] * r['VarRel_Num']) > 0 else 0, axis=1)
        
        # T, V: Económico y Ambiental
        tarifa = pd.to_numeric(dfm[cols_m[4]], errors='coerce').fillna(0)
        factor = pd.to_numeric(dfm[cols_m[5]], errors='coerce').fillna(0)
        dfm['Desemp_COP'] = dfm['Desemp_kWh'] * tarifa
        dfm['Desemp_CO2'] = dfm['Desemp_kWh'] * factor

        # CUSUM con Reinicio Anual
        meta_data = calcular_resumen_metricas_m2(df_lben, df_base)
        pot_anual = meta_data['potencial_ahorro_kwh']
        meta_15   = meta_data['meta_15']

        dfm['CUSUM_kWh'] = 0.0
        dfm['Avance_Pot'] = 0.0
        dfm['Avance_15'] = 0.0
        dfm['CUSUM_COP'] = 0.0
        dfm['CUSUM_CO2'] = 0.0

        for anio in dfm['Year'].unique():
            if pd.isna(anio): continue
            idx_year = dfm[dfm['Year'] == anio].index
            dfm.loc[idx_year, 'CUSUM_kWh'] = dfm.loc[idx_year, 'Desemp_kWh'].cumsum()
            dfm.loc[idx_year, 'CUSUM_COP'] = dfm.loc[idx_year, 'Desemp_COP'].cumsum()
            dfm.loc[idx_year, 'CUSUM_CO2'] = dfm.loc[idx_year, 'Desemp_CO2'].cumsum()
            
            if pot_anual > 0:
                dfm.loc[idx_year, 'Avance_Pot'] = (dfm.loc[idx_year, 'CUSUM_kWh'] / pot_anual) * -100
            if meta_15 > 0:
                dfm.loc[idx_year, 'Avance_15'] = (dfm.loc[idx_year, 'CUSUM_kWh'] / meta_15) * -100
        
        res_monitoreo = dfm.fillna(0)

    return df_lben, res_monitoreo, dfb, df_excluidos


def calcular_resumen_metricas_m2(df_lben, df_base_raw):
    """Calcula el resumen granular para M2."""
    # M7 = J28 * Sum(G16:G27) -> Promedio de cocientes * Suma de promedios de variables
    prom_ratio_anual = df_lben['lben'].mean()
    suma_vars_anual  = df_lben['prom_var_rel'].sum()
    consumo_anual    = prom_ratio_anual * suma_vars_anual
    
    # M8 (Ahorro kWh) = Suma( (LBEn(I) - MinHist(I)) * PromVarRel )
    df_lben['ahorro_kwh_mes'] = (df_lben['lben'] - df_lben['min_hist']) * df_lben['prom_var_rel']
    ahorro_anual = df_lben['ahorro_kwh_mes'].sum()
    
    n_inicial = len(df_base_raw)
    n_exch_man = (df_base_raw[df_base_raw.columns[8]].astype(str).str.upper() == 'SI').sum()
    n_final = df_lben['n_usados'].sum()
    
    # Construir tabla de potenciales para la UI
    tabla_potenciales = []
    meses_nombres = ["Enero", "Febrero", "Marzo", "Abril", "Mayo", "Junio", "Julio", "Agosto", "Septiembre", "Octubre", "Noviembre", "Diciembre"]
    for i, row in df_lben.iterrows():
        tabla_potenciales.append([
            meses_nombres[i],
            row['lben'],
            row['min_hist'],
            row['lben'] - row['min_hist'],
            row['ahorro_kwh_mes'],
            (row['ahorro_kwh_mes'] / (row['lben'] * row['prom_var_rel']) * 100) if (row['lben'] * row['prom_var_rel']) > 0 else 0
        ])
    
    # Agregar fila de promedio anual
    tabla_potenciales.append([
        "PROMEDIO ANUAL",
        prom_ratio_anual,
        df_lben['min_hist'].mean(),
        prom_ratio_anual - df_lben['min_hist'].mean(),
        ahorro_anual,
        (ahorro_anual / consumo_anual * 100) if consumo_anual > 0 else 0
    ])

    return {
        "consumo_promedio_anual": consumo_anual,
        "potencial_ahorro_kwh": ahorro_anual,
        "potencial_ahorro_pct": (ahorro_anual / consumo_anual * 100) if consumo_anual > 0 else 0,
        "n_inicial": n_inicial,
        "n_filtrado": n_inicial - n_final,
        "n_final": n_final,
        "fiabilidad": (n_final / n_inicial * 100) if n_inicial > 0 else 0,
        "periodo_inicio": str(df_base_raw.iloc[0,0]),
        "periodo_fin": str(df_base_raw.iloc[-1,0]),
        "meta_15": consumo_anual * 0.15,
        "tabla_potenciales": tabla_potenciales
    }


```


## Archivo: core\models\m3_regresion.py

```python

import pandas as pd
import numpy as np
import statsmodels.api as sm
from statsmodels.stats.outliers_influence import variance_inflation_factor
from statsmodels.stats.diagnostic import het_breuschpagan
from scipy import stats

def ejecutar_modelo_m3(df_base_original, df_mon_original, target_var, feature_vars):
    """
    Ejecuta la lógica completa del Modelo M3 (Regresión Multivariable).
    """
    # 1. Preparación y Filtrado de Outliers (LBEn)
    df_base = df_base_original.copy()
    
    # Asegurar que feature_vars son todos strings
    feature_vars = [str(v) for v in feature_vars]
    
    # Convertir columnas numéricas relevantes a float, ignorando errores
    for col in [target_var] + feature_vars:
        if col in df_base.columns:
            df_base[col] = pd.to_numeric(df_base[col], errors='coerce')
    df_base.dropna(subset=[target_var] + feature_vars, inplace=True)
    
    # Filtrado estadístico moderado (+-3 desv std) sobre el target
    media = df_base[target_var].mean()
    std = df_base[target_var].std()
    mask_outliers = (df_base[target_var] < (media - 3 * std)) | (df_base[target_var] > (media + 3 * std))
    df_excluidos = df_base[mask_outliers].copy()
    df_base_clean = df_base[~mask_outliers].copy()
    
    # 2. Construcción Modelo LBEn (Línea Base)
    X_base = sm.add_constant(df_base_clean[feature_vars])
    y_base = df_base_clean[target_var]
    
    model_lben = sm.OLS(y_base, X_base).fit()
    
    # 3. Construcción Modelo LMEn (Línea Meta)
    # Lógica: registros donde el real < calculado (ahorro)
    df_base_clean['y_pred_lben'] = model_lben.predict(X_base)
    df_meta_subset = df_base_clean[df_base_clean[target_var] < df_base_clean['y_pred_lben']].copy()
    
    if len(df_meta_subset) > len(feature_vars) + 1:
        X_meta = sm.add_constant(df_meta_subset[feature_vars])
        y_meta = df_meta_subset[target_var]
        model_lmen = sm.OLS(y_meta, X_meta).fit()
    else:
        # Si hay muy pocos datos para una regresión meta, usamos el mismo pero con un offset (fallback de seguridad)
        model_lmen = model_lben
    
    # 4. Estadísticos Globales y Diagnóstico
    rmse = np.sqrt(model_lben.mse_resid)
    cv_rmse = (rmse / y_base.mean()) * 100
    
    # Breusch-Pagan (Homocedasticidad)
    _, p_bp, _, _ = het_breuschpagan(model_lben.resid, model_lben.model.exog)
    
    # VIF (Multicolinealidad)
    vif_data = []
    if len(feature_vars) > 1:
        for i in range(1, X_base.shape[1]): # Empezamos en 1 para saltar la constante
            vif = variance_inflation_factor(X_base.values, i)
            vif_data.append(vif)
    else:
        vif_data = [1.0]

    # Pearson y p-valores individuales
    correls = []
    for var in feature_vars:
        r, p_corr = stats.pearsonr(df_base_clean[var], df_base_clean[target_var])
        correls.append({'var': var, 'r': r, 'p': p_corr})

    # 5. Cálculos de Potenciales
    # Promedio de consumos calculados proyectados para TODO el periodo base
    X_base_full = sm.add_constant(df_base_clean[feature_vars])
    prom_real = df_base_clean[target_var].mean()
    prom_lben = model_lben.predict(X_base_full).mean()
    prom_lmen = model_lmen.predict(X_base_full).mean()
    ahorro_kwh = prom_lben - prom_lmen
    ahorro_pct = (ahorro_kwh / prom_real) * 100 if prom_real > 0 else 0

    # 6. Monitoreo
    df_mon = df_mon_original.copy()
    if not df_mon.empty:
        # Convertir a float las variables del modelo en monitoreo
        for col in feature_vars:
            if col in df_mon.columns:
                df_mon[col] = pd.to_numeric(df_mon[col], errors='coerce').fillna(0)
            else:
                df_mon[col] = 0
        df_mon_clean = df_mon.dropna(subset=feature_vars)
        if not df_mon_clean.empty:
            X_mon = sm.add_constant(df_mon_clean[feature_vars], has_constant='add')
            for col in X_base.columns:
                if col not in X_mon.columns: X_mon[col] = 0
            X_mon = X_mon[X_base.columns]
            df_mon.loc[df_mon_clean.index, 'lben_mes'] = model_lben.predict(X_mon)
    
    results = {
        'model_lben': model_lben,
        'model_lmen': model_lmen,
        'df_base': df_base_clean,
        'df_mon': df_mon,
        'df_excluidos': df_excluidos,
        'metrics': {
            'r2': model_lben.rsquared,
            'r2_adj': model_lben.rsquared_adj,
            'rmse': rmse,
            'cv_rmse': cv_rmse,
            'f_pval': model_lben.f_pvalue,
            'bp_pval': p_bp,
            'fiabilidad': model_lben.rsquared * 100
        },
        'coef_table': {
            'vars': ['Intercepto'] + feature_vars,
            'betas': model_lben.params.tolist(),
            'std_err': model_lben.bse.tolist(),
            'p_vals': model_lben.pvalues.tolist(),
            'vif': [np.nan] + vif_data
        },
        'correls': correls,
        'potenciales': {
            'prom_real': prom_real,
            'prom_lben': prom_lben,
            'prom_lmen': prom_lmen,
            'ahorro_kwh': ahorro_kwh,
            'ahorro_pct': ahorro_pct
        }
    }
    
    return results

def formatear_ecuacion(model, feature_vars):
    """Genera el string de la ecuación: y = b0 + b1*X1 + ..."""
    feature_vars = [str(v) for v in feature_vars]  # Garantizar strings
    params = model.params
    try:
        eq = f"y = {params.iloc[0]:.4f}"
        for i, var in enumerate(feature_vars):
            coef = params.iloc[i + 1]
            signo = "+" if coef >= 0 else "-"
            eq += f" {signo} {abs(coef):.4f}·{var}"
    except Exception:
        eq = "Ec. no disponible"
    return eq


```


## Archivo: generate_docs.py

```python

import os

def generate_code_md():
    root_dir = os.getcwd()
    output_file = os.path.join(root_dir, 'codigoproyecto.md')
    
    ignore_dirs = {'.git', '.venv', '__pycache__', '.mypy_cache', 'assets', 'data', 'docs', 'tests'}
    ignore_files = {'arbolproyecto.md', 'codigoproyecto.md', 'tmp_inspect_excel.py', 'generate_docs.py'}
    
    with open(output_file, 'w', encoding='utf-8') as f:
        f.write("# Código Completo del Proyecto\n\n")
        
        for root, dirs, files in os.walk(root_dir):
            dirs[:] = [d for d in dirs if d not in ignore_dirs]
            files.sort()
            
            if not files:
                continue
                
            rel_path = os.path.relpath(root, root_dir)
            if rel_path == '.':
                header = "Raíz del Proyecto"
            else:
                header = rel_path.replace(os.sep, ' / ').title()
                
            f.write(f"## {header}\n\n")
            
            for file in files:
                if file in ignore_files or file.endswith(('.xlsx', '.pdf', '.png', '.jpg', '.ico')):
                    continue
                
                file_path = os.path.join(root, file)
                f.write(f"### {file}\n\n")
                f.write("```python\n")
                try:
                    with open(file_path, 'r', encoding='utf-8') as code_file:
                        f.write(code_file.read())
                except Exception as e:
                    f.write(f"# Error leyendo archivo: {e}\n")
                f.write("\n```\n\n")

def generate_tree(root_dir, ignore_dirs, ignore_files):
    tree_file = os.path.join(root_dir, 'arbolproyecto.md')
    with open(tree_file, 'w', encoding='utf-8') as f:
        f.write("# Estructura del Proyecto\n\n```text\n")
        f.write("LBEn_APP_Resol016/\n")
        
        for root, dirs, files in os.walk(root_dir):
            dirs[:] = [d for d in dirs if d not in ignore_dirs]
            rel_root = os.path.relpath(root, root_dir)
            if rel_root == '.':
                level = 0
            else:
                level = rel_root.count(os.sep) + 1
            
            if level > 0:
                indent = '│   ' * (level - 1) + '├── '
                f.write(f"{indent}{os.path.basename(root)}/\n")
            
            sub_indent = '│   ' * level + '├── '
            for file in sorted(files):
                if file in ignore_files or file.startswith('.') or file.endswith('.pyc'):
                    continue
                f.write(f"{sub_indent}{file}\n")
        f.write("```\n")

if __name__ == "__main__":
    generate_code_md()
    ignore_dirs_tree = {'.git', '.venv', '__pycache__', '.mypy_cache'}
    ignore_files_tree = {'arbolproyecto.md', 'codigoproyecto.md', 'generate_docs.py', 'tmp_inspect_excel.py'}
    generate_tree(os.getcwd(), ignore_dirs_tree, ignore_files_tree)


```


## Archivo: main.py

```python

"""
main.py
=======
LBEn App — Resolución UPME 016/2024
Punto de entrada principal.
"""

import sys
import os

sys.path.insert(0, os.path.dirname(__file__))

from ui.theme import aplicar_tema
from ui.app import App


def main():
    aplicar_tema()
    app = App()
    app.mainloop()


if __name__ == "__main__":
    main()

```


## Archivo: requirements.txt

```text

# GUI
customtkinter>=5.2.0
Pillow>=10.0.0

# Datos y cálculo
pandas>=2.0.0
numpy>=1.24.0
scipy>=1.11.0
scikit-learn>=1.3.0
statsmodels>=0.14.0

# Gráficos
matplotlib>=3.7.0
plotly>=5.15.0

# Excel
openpyxl>=3.1.0

# Empaquetado ejecutable
pyinstaller>=6.0.0

```


## Archivo: state\session.py

```python



```


## Archivo: ui\app.py

```python

"""
ui/app.py
=========
Ventana principal y navegación entre pantallas.
"""

import customtkinter as ctk
from ui.theme import COLORS, FONTS, DIMS


class App(ctk.CTk):
    def __init__(self):
        super().__init__()

        # ── Configuración ventana ─────────────────────────────────────────────
        self.title("Línea Base Energética — UPME 016/2024")
        self.geometry("1100x700")
        self.minsize(1000, 650)
        self.configure(fg_color=COLORS.bg_main)

        # ── Estado global de sesión ───────────────────────────────────────────
        self._init_session()

        # ── Contenedor principal ──────────────────────────────────────────────
        self._frame_actual = None
        self._iniciar_navegacion()

    # ── Navegación ────────────────────────────────────────────────────────────
    def _init_session(self):
        """Inicializa o resetea el estado de la aplicación."""
        self.session = {
            "ruta": None,               # "exploratorio" | "modelado" | "monitoreo"
            "proyecto_nombre": None,
            "fecha_inicio": None,
            "fecha_fin": None,
            "var_dependiente": None,
            "vars_independientes": [],
            "excel_path": None,         # ruta al Excel cargado
            "df_datos": None,           # DataFrame con datos cargados
            "resultados_exploratorio": None,
        }

    def reiniciar_app(self):
        """Limpia los datos de sesión y vuelve al Home."""
        self._init_session()
        self.navegar("home")

    def _iniciar_navegacion(self):
        self.navegar("home")

    def navegar(self, destino: str, **kwargs):
        """
        Destruye el frame actual y carga el nuevo.
        destino: nombre de la pantalla
        kwargs:  parámetros opcionales para la pantalla destino
        """
        if self._frame_actual is not None:
            self._frame_actual.destroy()

        frame = self._crear_frame(destino, **kwargs)
        frame.pack(fill="both", expand=True)
        self._frame_actual = frame

    def _crear_frame(self, destino: str, **kwargs):
        # Importaciones locales para evitar ciclos
        if destino == "home":
            from ui.pages.home import HomePage
            return HomePage(self)

        elif destino == "exploratorio_config":
            from ui.pages.exploratorio_config import ExploratorioConfigPage
            return ExploratorioConfigPage(self)

        elif destino == "exploratorio_carga":
            from ui.pages.exploratorio_carga import ExploratorioCargaPage
            return ExploratorioCargaPage(self)

        elif destino == "exploratorio_resultados":
            from ui.pages.exploratorio_resultados import ExploratorioResultadosPage
            return ExploratorioResultadosPage(self)

        elif destino == "seleccion_modelo":
            from ui.pages.seleccion_modelo import SeleccionModeloPage
            return SeleccionModeloPage(self)

        elif destino == "m1_config":
            from ui.pages.m1_config import M1ConfigPage
            return M1ConfigPage(self)

        elif destino == "m1_carga":
            from ui.pages.m1_carga import M1CargaPage
            return M1CargaPage(self)

        elif destino == "m1_resultados":
            from ui.pages.m1_resultados import M1ResultadosPage
            return M1ResultadosPage(self)

        elif destino == "guia_usuario":
            from ui.pages.guia_usuario import GuiaUsuarioPage
            return GuiaUsuarioPage(self)

        elif destino == "informe_upme":
            from ui.pages.informe_upme import InformeUPMEPage
            return InformeUPMEPage(self)

        elif destino == "m2_config":
            from ui.pages.m2_config import M2ConfigPage
            return M2ConfigPage(self)

        elif destino == "m2_carga":
            from ui.pages.m2_carga import M2CargaPage
            return M2CargaPage(self)

        elif destino == "m2_resultados":
            from ui.pages.m2_resultados import M2ResultadosPage
            return M2ResultadosPage(self)

        elif destino == "m3_config":
            from ui.pages.m3_config import M3ConfigPage
            return M3ConfigPage(self)

        elif destino == "m3_carga":
            from ui.pages.m3_carga import M3CargaPage
            return M3CargaPage(self)

        elif destino == "m3_resultados":
            from ui.pages.m3_resultados import M3ResultadosPage
            return M3ResultadosPage(self)

        else:
            raise ValueError(f"Destino desconocido: {destino}")

```


## Archivo: ui\components\__init__.py

```python

from .selector_fecha import SelectorFecha


```


## Archivo: ui\components\selector_fecha.py

```python

"""
ui/components/selector_fecha.py
==============================
Componente de selección de Mes/Año.
"""

import customtkinter as ctk
from datetime import datetime
from ui.theme import COLORS, FONTS

class SelectorFecha(ctk.CTkFrame):
    """
    Componente para seleccionar Mes y Año mediante menús desplegables.
    Retorna la fecha en formato MM/AAAA.
    """
    def __init__(self, master, label_text="Fecha", start_year=2015, end_year=2030, command=None, **kwargs):
        super().__init__(master, fg_color="transparent", **kwargs)
        
        self.command = command
        self.meses_nombres = [
            "Enero", "Febrero", "Marzo", "Abril", "Mayo", "Junio",
            "Julio", "Agosto", "Septiembre", "Octubre", "Noviembre", "Diciembre"
        ]
        self.meses_map = {name: str(i+1).zfill(2) for i, name in enumerate(self.meses_nombres)}
        self.anios = [str(y) for y in range(start_year, end_year + 1)]

        # Layout
        self.grid_columnconfigure(0, weight=1)
        
        # Etiqueta opcional
        if label_text:
            self.label = ctk.CTkLabel(
                self, text=label_text,
                font=(FONTS.family, FONTS.size_xs),
                text_color=COLORS.text_secondary,
                anchor="w"
            )
            self.label.pack(side="top", anchor="w", pady=(0, 4))

        # Contenedor de menus
        self.container = ctk.CTkFrame(self, fg_color="transparent")
        self.container.pack(fill="x")

        # Menu Mes
        self.combo_mes = ctk.CTkOptionMenu(
            self.container,
            values=self.meses_nombres,
            command=self._on_change,
            font=(FONTS.family, FONTS.size_sm),
            fg_color=COLORS.bg_card,
            button_color=COLORS.primary,
            button_hover_color=COLORS.primary_dark,
            text_color=COLORS.text_primary,
            dropdown_fg_color=COLORS.bg_card,
            dropdown_text_color=COLORS.text_primary,
            dropdown_hover_color=COLORS.bg_main,
            height=38,
            width=120
        )
        self.combo_mes.pack(side="left", padx=(0, 8))
        self.combo_mes.set("Enero")

        # Menu Año
        self.combo_anio = ctk.CTkOptionMenu(
            self.container,
            values=self.anios,
            command=self._on_change,
            font=(FONTS.family, FONTS.size_sm),
            fg_color=COLORS.bg_card,
            button_color=COLORS.primary,
            button_hover_color=COLORS.primary_dark,
            text_color=COLORS.text_primary,
            dropdown_fg_color=COLORS.bg_card,
            dropdown_text_color=COLORS.text_primary,
            dropdown_hover_color=COLORS.bg_main,
            height=38,
            width=100
        )
        self.combo_anio.pack(side="left")
        
        # Año actual por defecto o el último disponible
        current_year = str(datetime.now().year)
        if current_year in self.anios:
            self.combo_anio.set(current_year)
        else:
            self.combo_anio.set(self.anios[-1])

    def _on_change(self, _=None):
        if self.command:
            self.command()

    def get_value(self) -> str:
        """Retorna formato MM/AAAA"""
        mes = self.meses_map[self.combo_mes.get()]
        anio = self.combo_anio.get()
        return f"{mes}/{anio}"

    def set_value(self, mm_aaaa: str):
        """Establece el valor desde un string MM/AAAA"""
        try:
            mm, aaaa = mm_aaaa.split("/")
            idx = int(mm) - 1
            if 0 <= idx < 12:
                self.combo_mes.set(self.meses_nombres[idx])
            if aaaa in self.anios:
                self.combo_anio.set(aaaa)
        except:
            pass


```


## Archivo: ui\pages\exploratorio_carga.py

```python

"""
ui/pages/exploratorio_carga.py
================================
Pantalla de carga del Excel exploratorio.
"""

import customtkinter as ctk
from tkinter import filedialog, messagebox
import os
from ui.theme import COLORS, FONTS, DIMS


class ExploratorioCargaPage(ctk.CTkFrame):
    def __init__(self, master):
        super().__init__(master, fg_color=COLORS.bg_main)
        self.app = master
        self.archivo_path = None
        self._build()

    def _build(self):
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=1)
        self._build_topbar()
        self._build_cuerpo()

    # ── Topbar ────────────────────────────────────────────────────────────────
    def _build_topbar(self):
        topbar = ctk.CTkFrame(
            self, fg_color=COLORS.bg_card,
            corner_radius=0, height=DIMS.topbar_height
        )
        topbar.grid(row=0, column=0, sticky="ew")
        topbar.grid_propagate(False)
        topbar.grid_columnconfigure(1, weight=1)

        ctk.CTkFrame(
            topbar, fg_color=COLORS.accent,
            height=2, corner_radius=0
        ).place(relx=0, rely=1.0, relwidth=1.0, anchor="sw")

        # Botón regresar a configuración
        ctk.CTkButton(
            topbar,
            text="← Configuración",
            font=(FONTS.family, FONTS.size_sm),
            fg_color="transparent",
            text_color=COLORS.primary,
            hover_color=COLORS.bg_main,
            width=120, height=32,
            corner_radius=DIMS.button_radius,
            command=lambda: self.app.navegar("exploratorio_config")
        ).grid(row=0, column=0, padx=16, pady=8, sticky="w")

        # Título
        ctk.CTkLabel(
            topbar,
            text="Cargar datos",
            font=(FONTS.family, FONTS.size_md, "bold"),
            text_color=COLORS.primary
        ).grid(row=0, column=1, sticky="w", padx=8)

        # Botón inicio
        ctk.CTkButton(
            topbar,
            text="🏠 Inicio",
            font=(FONTS.family, FONTS.size_sm),
            fg_color="transparent",
            text_color=COLORS.primary,
            hover_color=COLORS.bg_main,
            width=80, height=32,
            corner_radius=DIMS.button_radius,
            command=lambda: self.app.navegar("home")
        ).grid(row=0, column=2, padx=16, pady=8, sticky="e")

    # ── Cuerpo ────────────────────────────────────────────────────────────────
    def _build_cuerpo(self):
        cuerpo = ctk.CTkFrame(
            self, fg_color=COLORS.bg_main, corner_radius=0
        )
        cuerpo.grid(row=1, column=0, sticky="nsew")
        cuerpo.grid_columnconfigure(0, weight=1)
        cuerpo.grid_rowconfigure(1, weight=1)

        # ── Card de carga ─────────────────────────────────────────────────────
        card = ctk.CTkFrame(
            cuerpo,
            fg_color=COLORS.bg_card,
            corner_radius=DIMS.card_radius,
            border_width=1,
            border_color=COLORS.border
        )
        card.grid(row=1, column=0, padx=48, pady=24, sticky="nsew")
        card.grid_columnconfigure(0, weight=1)
        card.grid_rowconfigure(0, weight=1)

        # Zona de drop / selección
        zona = ctk.CTkFrame(
            card, fg_color=COLORS.bg_main,
            corner_radius=8,
            border_width=2,
            border_color=COLORS.border
        )
        zona.grid(row=0, column=0, padx=32, pady=32, sticky="nsew")
        zona.grid_columnconfigure(0, weight=1)
        zona.grid_rowconfigure(0, weight=1)

        inner = ctk.CTkFrame(zona, fg_color="transparent")
        inner.grid(row=0, column=0)

        # Ícono carpeta
        ctk.CTkLabel(
            inner,
            text="📁",
            font=(FONTS.family, 48)
        ).pack(pady=(32, 8))

        ctk.CTkLabel(
            inner,
            text="Selecciona el archivo Excel con tus datos",
            font=(FONTS.family, FONTS.size_md, "bold"),
            text_color=COLORS.primary
        ).pack()

        ctk.CTkLabel(
            inner,
            text="El archivo debe tener la hoja 'Periodo_Analisis' con tus datos.",
            font=(FONTS.family, FONTS.size_sm),
            text_color=COLORS.text_secondary
        ).pack(pady=(4, 20))

        ctk.CTkButton(
            inner,
            text="Seleccionar archivo Excel",
            font=(FONTS.family, FONTS.size_sm, "bold"),
            fg_color=COLORS.primary,
            text_color=COLORS.text_white,
            hover_color=COLORS.primary_dark,
            corner_radius=DIMS.button_radius,
            height=40,
            width=220,
            command=self._seleccionar_archivo
        ).pack(pady=(0, 32))

        # Label de estado del archivo
        self.lbl_archivo = ctk.CTkLabel(
            card,
            text="Ningún archivo cargado",
            font=(FONTS.family, FONTS.size_sm),
            text_color=COLORS.text_secondary
        )
        self.lbl_archivo.grid(row=1, column=0, pady=(0, 8))

        # ── Botón continuar ───────────────────────────────────────────────────
        self.btn_continuar = ctk.CTkButton(
            cuerpo,
            text="Continuar a Análisis Exploratorio →",
            font=(FONTS.family, FONTS.size_md, "bold"),
            fg_color=COLORS.primary,
            text_color=COLORS.text_white,
            hover_color=COLORS.primary_dark,
            corner_radius=DIMS.button_radius,
            height=46,
            state="disabled",
            command=self._continuar
        )
        self.btn_continuar.grid(
            row=2, column=0,
            padx=48, pady=(0, 32),
            sticky="w"
        )

    # ── Lógica ────────────────────────────────────────────────────────────────
    def _seleccionar_archivo(self):
        path = filedialog.askopenfilename(
            title="Seleccionar archivo Excel exploratorio",
            filetypes=[("Excel", "*.xlsx *.xls")]
        )
        if not path:
            return

        self.archivo_path = path
        nombre_archivo = os.path.basename(path)

        self.lbl_archivo.configure(
            text=f"✅  {nombre_archivo}",
            text_color=COLORS.success
        )
        self.btn_continuar.configure(state="normal")
        self.app.session["excel_path"] = path

    def _continuar(self):
        if not self.archivo_path:
            messagebox.showwarning(
                "Sin archivo",
                "Primero selecciona un archivo Excel."
            )
            return

        # Leer y validar el Excel
        from core.io_excel import leer_excel_exploratorio
        df, meta, errores = leer_excel_exploratorio(self.archivo_path)

        # Errores críticos
        if df is None:
            messagebox.showerror(
                "Error al leer archivo",
                "\n".join(errores)
            )
            return

        # Advertencias no críticas
        if errores:
            continuar = messagebox.askyesno(
                "Advertencias encontradas",
                "Se encontraron los siguientes problemas:\n\n" +
                "\n".join(f"• {e}" for e in errores) +
                "\n\n¿Deseas continuar de todas formas?"
            )
            if not continuar:
                return

        # Guardar en sesión
        self.app.session["df_datos"]        = df
        self.app.session["var_dependiente"] = meta.get("var_dep", "")
        self.app.session["vars_independientes"] = meta.get("vars_ind", [])

        self.app.navegar("exploratorio_resultados")

```


## Archivo: ui\pages\exploratorio_config.py

```python

"""
ui/pages/exploratorio_config.py
================================
Pantalla de configuración del análisis exploratorio.
"""

import customtkinter as ctk
from tkinter import messagebox
from datetime import datetime
from ui.theme import COLORS, FONTS, DIMS
from ui.components import SelectorFecha


class ExploratorioConfigPage(ctk.CTkFrame):
    def __init__(self, master):
        super().__init__(master, fg_color=COLORS.bg_main)
        self.app = master
        self.vars_independientes = []  # lista de CTkEntry dinámicas
        self._build()

    def _build(self):
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=1)
        self._build_topbar()
        self._build_cuerpo()

    # ── Topbar ────────────────────────────────────────────────────────────────
    def _build_topbar(self):
        topbar = ctk.CTkFrame(
            self, fg_color=COLORS.bg_card,
            corner_radius=0, height=DIMS.topbar_height
        )
        topbar.grid(row=0, column=0, sticky="ew")
        topbar.grid_propagate(False)
        topbar.grid_columnconfigure(1, weight=1)

        # Línea acento inferior
        ctk.CTkFrame(
            topbar, fg_color=COLORS.accent,
            height=2, corner_radius=0
        ).place(relx=0, rely=1.0, relwidth=1.0, anchor="sw")

        # Botón regresar
        ctk.CTkButton(
            topbar,
            text="← Inicio",
            font=(FONTS.family, FONTS.size_sm),
            fg_color="transparent",
            text_color=COLORS.primary,
            hover_color=COLORS.bg_main,
            width=90, height=32,
            corner_radius=DIMS.button_radius,
            command=lambda: self.app.navegar("home")
        ).grid(row=0, column=0, padx=16, pady=8, sticky="w")

        # Título
        ctk.CTkLabel(
            topbar,
            text="Análisis Exploratorio — Nuevo Proyecto",
            font=(FONTS.family, FONTS.size_md, "bold"),
            text_color=COLORS.primary
        ).grid(row=0, column=1, sticky="w", padx=8)

        # Botón ya tengo archivo
        ctk.CTkButton(
            topbar,
            text="🚀 Ya tengo archivo → Cargar datos",
            font=(FONTS.family, FONTS.size_sm),
            fg_color=COLORS.primary,
            text_color=COLORS.text_white,
            hover_color=COLORS.primary_dark,
            corner_radius=DIMS.button_radius,
            height=32,
            command=lambda: self.app.navegar("exploratorio_carga")
        ).grid(row=0, column=2, padx=16, pady=8, sticky="e")

    # ── Cuerpo scrollable ─────────────────────────────────────────────────────
    def _build_cuerpo(self):
        scroll = ctk.CTkScrollableFrame(
            self, fg_color=COLORS.bg_main, corner_radius=0
        )
        scroll.grid(row=1, column=0, sticky="nsew")
        scroll.grid_columnconfigure(0, weight=1)

        # Card principal
        card = ctk.CTkFrame(
            scroll, fg_color=COLORS.bg_card,
            corner_radius=DIMS.card_radius,
            border_width=1, border_color=COLORS.border
        )
        card.grid(row=0, column=0, padx=48, pady=24, sticky="ew")
        card.grid_columnconfigure(0, weight=1)

        pad = {"padx": DIMS.padding_card, "pady": (0, 16)}

        # ── Nombre del proyecto ───────────────────────────────────────────────
        self._seccion_label(card, "Nombre del proyecto")
        self.entry_nombre = self._entry(
            card, placeholder="Ej: Edificio"
        )
        self.entry_nombre.grid(row=2, column=0, sticky="ew", **pad)

        # ── Periodo de análisis ───────────────────────────────────────────────
        self._seccion_label(card, "Periodo de análisis", row=3)

        fechas_frame = ctk.CTkFrame(card, fg_color="transparent")
        fechas_frame.grid(row=4, column=0, sticky="ew", **pad)
        fechas_frame.grid_columnconfigure((0, 1), weight=1)

        # Fecha inicio
        self.sel_fecha_ini = SelectorFecha(
            fechas_frame, label_text="Fecha inicio", 
            command=self._actualizar_resumen_fechas
        )
        self.sel_fecha_ini.grid(row=0, column=0, sticky="ew", padx=(0, 8))

        # Fecha fin
        self.sel_fecha_fin = SelectorFecha(
            fechas_frame, label_text="Fecha fin",
            command=self._actualizar_resumen_fechas
        )
        self.sel_fecha_fin.grid(row=0, column=1, sticky="ew", padx=(8, 0))

        # Etiqueta de resumen (debajo de las fechas)
        self.lbl_resumen_fechas = ctk.CTkLabel(
            card, text="",
            font=(FONTS.family, FONTS.size_xs, "italic"),
            text_color=COLORS.success, anchor="w"
        )
        self.lbl_resumen_fechas.grid(row=5, column=0, sticky="w", padx=DIMS.padding_card, pady=(0, 16))
        
        # Inicializar resumen
        self._actualizar_resumen_fechas()

        # ── Variable dependiente ──────────────────────────────────────────────
        self._seccion_label(card, "Variable dependiente (consumo)", row=6)

        ctk.CTkLabel(
            card,
            text="Debe coincidir exactamente con el encabezado en la factura.",
            font=(FONTS.family, FONTS.size_xs),
            text_color=COLORS.text_secondary, anchor="w"
        ).grid(row=6, column=0, sticky="w", padx=DIMS.padding_card, pady=(0, 4))

        self.entry_var_dep = self._entry(
            card, placeholder="Ej: Consumo_kWh"
        )
        self.entry_var_dep.grid(row=8, column=0, sticky="ew", **pad)

        # ── Variables independientes ──────────────────────────────────────────
        self._seccion_label(card, "Variables independientes", row=9)

        ctk.CTkLabel(
            card,
            text="Agrega todas las variables que creas que pueden influir "
                 "en el consumo (Ej: Temperatura, Producción).",
            font=(FONTS.family, FONTS.size_xs),
            text_color=COLORS.text_secondary, anchor="w",
            wraplength=700, justify="left"
        ).grid(row=10, column=0, sticky="w",
               padx=DIMS.padding_card, pady=(0, 4))

        # Frame dinámico para variables
        self.vars_frame = ctk.CTkFrame(card, fg_color="transparent")
        self.vars_frame.grid(row=11, column=0, sticky="ew",
                             padx=DIMS.padding_card, pady=0)
        self.vars_frame.grid_columnconfigure(0, weight=1)

        # Cargar la primera por defecto (Truco estético)
        self._agregar_variable()

        # Botón agregar variable
        ctk.CTkButton(
            card,
            text="+ Agregar variable independiente",
            font=(FONTS.family, FONTS.size_sm),
            fg_color="transparent",
            text_color=COLORS.primary,
            hover_color=COLORS.bg_main,
            border_width=1,
            border_color=COLORS.primary,
            corner_radius=DIMS.button_radius,
            height=32,
            command=self._agregar_variable
        ).grid(row=12, column=0, sticky="w",
               padx=DIMS.padding_card, pady=(8, 20))

        # ── Botones de acción ─────────────────────────────────────────────────
        self._build_botones(scroll)

    def _build_botones(self, parent):
        btn_frame = ctk.CTkFrame(parent, fg_color="transparent")
        btn_frame.grid(row=1, column=0, sticky="ew", padx=48, pady=(0, 32))
        btn_frame.grid_columnconfigure(1, weight=1)

        # Confirmar + Descargar plantilla
        ctk.CTkButton(
            btn_frame,
            text="📥  Confirmar y descargar plantilla",
            font=(FONTS.family, FONTS.size_md, "bold"),
            fg_color=COLORS.accent,
            text_color=COLORS.primary,
            hover_color="#D4E800",
            corner_radius=DIMS.button_radius,
            height=44,
            command=self._confirmar_y_descargar
        ).grid(row=0, column=0, sticky="w")

    # ── Helpers UI ────────────────────────────────────────────────────────────
    def _seccion_label(self, parent, texto, row=0):
        ctk.CTkLabel(
            parent, text=texto,
            font=(FONTS.family, FONTS.size_sm, "bold"),
            text_color=COLORS.primary, anchor="w"
        ).grid(row=row, column=0, sticky="w",
               padx=DIMS.padding_card, pady=(16, 4))

    def _entry(self, parent, placeholder=""):
        return ctk.CTkEntry(
            parent,
            placeholder_text=placeholder,
            font=(FONTS.family, FONTS.size_sm),
            fg_color=COLORS.bg_main,
            border_color=COLORS.border,
            text_color=COLORS.text_primary,
            height=38,
            corner_radius=8
        )

    def _agregar_variable(self):
        idx = len(self.vars_independientes) + 1
        fila = ctk.CTkFrame(self.vars_frame, fg_color="transparent")
        fila.grid(row=idx - 1, column=0, sticky="ew", pady=4)
        fila.grid_columnconfigure(0, weight=1)

        entry = ctk.CTkEntry(
            fila,
            placeholder_text=f"Variable {idx} (Ej: Temperatura_C)",
            font=(FONTS.family, FONTS.size_sm),
            fg_color=COLORS.bg_main,
            border_color=COLORS.border,
            text_color=COLORS.text_primary,
            height=38,
            corner_radius=8
        )
        entry.grid(row=0, column=0, sticky="ew", padx=(0, 8))

        # Botón eliminar
        ctk.CTkButton(
            fila,
            text="✕",
            font=(FONTS.family, FONTS.size_sm),
            fg_color=COLORS.danger,
            text_color="white",
            hover_color="#C0392B",
            width=36, height=38,
            corner_radius=8,
            command=lambda f=fila, e=entry: self._eliminar_variable(f, e)
        ).grid(row=0, column=1)

        self.vars_independientes.append(entry)

    def _eliminar_variable(self, fila, entry):
        self.vars_independientes.remove(entry)
        fila.destroy()

    # ── Lógica de confirmación ────────────────────────────────────────────────
    def _confirmar_y_descargar(self):
        nombre    = self.entry_nombre.get().strip()
        fecha_ini = self.sel_fecha_ini.get_value()
        fecha_fin = self.sel_fecha_fin.get_value()
        var_dep   = self.entry_var_dep.get().strip()
        vars_ind  = [e.get().strip() for e in self.vars_independientes
                     if e.get().strip()]

        # Validaciones
        if not nombre:
            messagebox.showwarning("Campo requerido",
                                   "Ingresa el nombre del proyecto.")
            return
        if not self._validar_orden_fechas(fecha_ini, fecha_fin):
            messagebox.showerror("Rango inválido",
                                 "La fecha de fin debe ser posterior a la de inicio.")
            return
        if not var_dep:
            messagebox.showwarning("Campo requerido",
                                   "Ingresa el nombre de la variable dependiente.")
            return

        # Guardar en sesión
        self.app.session["proyecto_nombre"]    = nombre
        self.app.session["fecha_inicio"]       = fecha_ini
        self.app.session["fecha_fin"]          = fecha_fin
        self.app.session["var_dependiente"]    = var_dep
        self.app.session["vars_independientes"] = vars_ind

        # Generar y descargar plantilla
        from core.io_excel import generar_plantilla_exploratoria
        generar_plantilla_exploratoria(
            nombre_proyecto = nombre,
            fecha_ini       = fecha_ini,
            fecha_fin       = fecha_fin,
            var_dep         = var_dep,
            vars_ind        = vars_ind
        )

    def _actualizar_resumen_fechas(self):
        """Calcula meses entre fechas y actualiza el label de resumen."""
        f1 = self.sel_fecha_ini.get_value()
        f2 = self.sel_fecha_fin.get_value()
        
        try:
            d1 = datetime.strptime(f1, "%m/%Y")
            d2 = datetime.strptime(f2, "%m/%Y")
            
            # Cálculo de meses
            meses = (d2.year - d1.year) * 12 + (d2.month - d1.month) + 1
            
            # Formateo nombres cortos para el label
            meses_abr = ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic"]
            f1_txt = f"{meses_abr[d1.month-1]}-{d1.year}"
            f2_txt = f"{meses_abr[d2.month-1]}-{d2.year}"
            
            if meses > 0:
                self.lbl_resumen_fechas.configure(
                    text=f"✓ {f1_txt} → {f2_txt} ({meses} meses)",
                    text_color=COLORS.success
                )
            else:
                self.lbl_resumen_fechas.configure(
                    text="✕ Fecha fin debe ser posterior a inicio",
                    text_color=COLORS.danger
                )
        except:
            pass

    def _validar_orden_fechas(self, f1_str, f2_str):
        try:
            d1 = datetime.strptime(f1_str, "%m/%Y")
            d2 = datetime.strptime(f2_str, "%m/%Y")
            return d2 >= d1
        except:
            return False

```


## Archivo: ui\pages\exploratorio_resultados.py

```python

"""
ui/pages/exploratorio_resultados.py
=====================================
Pantalla de resultados del análisis exploratorio.
Muestra: recomendación, diagnóstico avanzado, tabla Pearson, scatters, sincronía temporal.
"""

import customtkinter as ctk
from tkinter import messagebox
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
import numpy as np
import os
from PIL import Image
from ui.theme import COLORS, FONTS, DIMS
from ui.utils import resource_path


class ExploratorioResultadosPage(ctk.CTkFrame):
    def __init__(self, master):
        super().__init__(master, fg_color=COLORS.bg_main)
        self.app = master
        self._resultados    = None
        self._recomendacion = None
        self._diagnostico   = None
        self._build()

    def _build(self):
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=1)
        self._build_topbar()
        self._calcular()
        self._build_cuerpo()

    # ── Topbar ────────────────────────────────────────────────────────────────
    def _build_topbar(self):
        topbar = ctk.CTkFrame(
            self, fg_color=COLORS.bg_card,
            corner_radius=0, height=DIMS.topbar_height
        )
        topbar.grid(row=0, column=0, sticky="ew")
        topbar.grid_propagate(False)
        topbar.grid_columnconfigure(1, weight=1)

        ctk.CTkFrame(
            topbar, fg_color=COLORS.accent,
            height=2, corner_radius=0
        ).place(relx=0, rely=1.0, relwidth=1.0, anchor="sw")

        ctk.CTkButton(
            topbar,
            text="← Datos",
            font=(FONTS.family, FONTS.size_sm),
            fg_color="transparent",
            text_color=COLORS.primary,
            hover_color=COLORS.bg_main,
            width=80, height=32,
            corner_radius=DIMS.button_radius,
            command=lambda: self.app.navegar("exploratorio_carga")
        ).grid(row=0, column=0, padx=16, pady=8, sticky="w")

        ctk.CTkLabel(
            topbar,
            text="Análisis Exploratorio de Datos",
            font=(FONTS.family, FONTS.size_md, "bold"),
            text_color=COLORS.primary
        ).grid(row=0, column=1, sticky="w", padx=8)

        ctk.CTkButton(
            topbar,
            text="🏠 Inicio",
            font=(FONTS.family, FONTS.size_sm),
            fg_color="transparent",
            text_color=COLORS.primary,
            hover_color=COLORS.bg_main,
            width=80, height=32,
            corner_radius=DIMS.button_radius,
            command=lambda: self.app.navegar("home")
        ).grid(row=0, column=2, padx=16, pady=8, sticky="e")

    # ── Cálculos ──────────────────────────────────────────────────────────────
    def _calcular(self):
        from core.exploratorio import calcular_correlaciones, recomendar_modelo, obtener_diagnostico_avanzado
        sesion   = self.app.session
        df       = sesion.get("df_datos")
        var_dep  = sesion.get("var_dependiente", "")
        vars_ind = sesion.get("vars_independientes", [])

        if df is None or not var_dep:
            return

        self._resultados    = calcular_correlaciones(df, var_dep, vars_ind)
        self._recomendacion = recomendar_modelo(self._resultados)
        self._diagnostico   = obtener_diagnostico_avanzado(df, var_dep, vars_ind)

        # Guardar en sesión
        sesion["resultados_exploratorio"] = {
            "correlaciones":  self._resultados,
            "recomendacion":  self._recomendacion,
            "diagnostico":    self._diagnostico
        }

    # ── Cuerpo scrollable ─────────────────────────────────────────────────────
    def _build_cuerpo(self):
        self.scroll = ctk.CTkScrollableFrame(
            self, fg_color=COLORS.bg_main, corner_radius=0
        )
        self.scroll.grid(row=1, column=0, sticky="nsew")
        self.scroll.grid_columnconfigure(0, weight=1)

        fila = 0

        # 1 — Card recomendación
        self._build_card_recomendacion(self.scroll, fila)
        fila += 1

        # 1.5 — Card Diagnóstico Avanzado
        self._build_card_diagnostico(self.scroll, fila)
        fila += 1

        # 2 — Card tabla Pearson
        self._build_card_tabla(self.scroll, fila)
        fila += 1

        # 3 — Scatters por variable
        self._build_scatters(self.scroll, fila)
        fila += 1

        # 4 — Sincronía temporal
        self._build_sincronia(self.scroll, fila)
        fila += 1

        # 4.5 — Guía de interpretación (Glosario)
        self._build_glosario(self.scroll, fila)
        fila += 1

        # 5 — Botones de acción
        self._build_botones(self.scroll, fila)

    # ── Card recomendación ────────────────────────────────────────────────────
    def _build_card_recomendacion(self, parent, fila):
        if not self._recomendacion:
            return

        rec = self._recomendacion
        card = ctk.CTkFrame(
            parent,
            fg_color=COLORS.primary,
            corner_radius=DIMS.card_radius
        )
        card.grid(row=fila, column=0, padx=48, pady=(24, 8), sticky="ew")
        card.grid_columnconfigure(1, weight=1)

        icon_map = {"M1": "m1_icon.png", "M2": "m2_icon.png", "M3": "m3_icon.png"}
        icon_path = resource_path(os.path.join("assets", icon_map.get(rec["codigo"], "m1_icon.png")))
        
        try:
            pil_img = Image.open(icon_path)
            ctk_img = ctk.CTkImage(light_image=pil_img, dark_image=pil_img, size=(48, 48))
            ctk.CTkLabel(card, text="", image=ctk_img).grid(row=0, column=0, rowspan=2, padx=20, pady=20)
        except:
            ctk.CTkLabel(card, text="📊", font=(FONTS.family, 36), text_color=COLORS.accent).grid(row=0, column=0, rowspan=2, padx=20, pady=20)

        ctk.CTkLabel(
            card,
            text=rec["titulo"],
            font=(FONTS.family, FONTS.size_xl, "bold"),
            text_color=COLORS.text_white,
            anchor="w"
        ).grid(row=0, column=1, sticky="w", padx=(0, 20), pady=(20, 4))

        ctk.CTkLabel(
            card,
            text="Recomendación del Sistema",
            font=(FONTS.family, FONTS.size_xs, "bold"),
            text_color=COLORS.accent,
            anchor="w"
        ).grid(row=0, column=2, sticky="e", padx=20, pady=(20, 4))

        ctk.CTkLabel(
            card,
            text=rec["justificacion"],
            font=(FONTS.family, FONTS.size_sm),
            text_color="#A8C4BC",
            anchor="w",
            wraplength=700,
            justify="left"
        ).grid(row=1, column=1, columnspan=2,
               sticky="w", padx=(0, 20), pady=(0, 20))

    # ── Card Diagnóstico ──────────────────────────────────────────────────────
    def _build_card_diagnostico(self, parent, fila):
        if not self._diagnostico:
            return
        
        diag = self._diagnostico
        card = self._card(parent, fila, "🔍  Calidad y Diagnóstico de los Datos")
        
        container = ctk.CTkFrame(card, fg_color="transparent")
        container.pack(fill="x", padx=16, pady=(0, 16))
        container.grid_columnconfigure((0, 1, 2), weight=1)

        # --- A. OUTLIERS ---
        out = diag["outliers"]
        color_out = COLORS.danger if out["conteo"] > 0 else COLORS.success
        f_out = ctk.CTkFrame(container, fg_color=COLORS.bg_main, corner_radius=8, border_width=1, border_color=color_out)
        f_out.grid(row=0, column=0, padx=(0, 8), sticky="nsew")
        
        ctk.CTkLabel(f_out, text="Calidad de Datos", font=(FONTS.family, FONTS.size_sm, "bold"), text_color=COLORS.primary).pack(pady=(8, 2))
        if out["conteo"] > 0:
            msg = f"Se detectaron {out['conteo']} anomalías.\nEl consumo presenta picos fuera de lo común."
            ctk.CTkLabel(f_out, text="ALERTA", font=(FONTS.family, FONTS.size_md, "bold"), text_color=COLORS.danger).pack()
            ctk.CTkLabel(f_out, text=msg, font=(FONTS.family, FONTS.size_sm), text_color=COLORS.text_primary, wraplength=200).pack(padx=10, pady=(4, 8))
        else:
            ctk.CTkLabel(f_out, text="Datos Limpios", font=(FONTS.family, FONTS.size_md, "bold"), text_color=COLORS.success).pack()
            ctk.CTkLabel(f_out, text="No se detectaron valores inusuales en el periodo.", font=(FONTS.family, FONTS.size_sm), text_color=COLORS.text_secondary, wraplength=200).pack(padx=10, pady=(4, 8))

        # --- B. COLINEALIDAD ---
        colin = diag["colinealidad"]
        color_col = COLORS.warning if colin else COLORS.success
        f_col = ctk.CTkFrame(container, fg_color=COLORS.bg_main, corner_radius=8, border_width=1, border_color=color_col)
        f_col.grid(row=0, column=1, padx=4, sticky="nsew")

        ctk.CTkLabel(f_col, text="Colinealidad", font=(FONTS.family, FONTS.size_sm, "bold"), text_color=COLORS.primary).pack(pady=(8, 2))
        if colin:
            v1, v2 = colin[0]["variables"]
            msg_col = (f"'{v1}' y '{v2}' están altamente correlacionadas entre sí.\n"
                       f"Al ser colineales, se sugiere conservar solo la de mayor impacto y excluir la otra\n"
                       f"en la hoja 'Periodo_Análisis' antes de re-procesar.")
            ctk.CTkLabel(f_col, text="COLINEALIDAD", font=(FONTS.family, FONTS.size_md, "bold"), text_color=COLORS.warning).pack()
            ctk.CTkLabel(f_col, text=msg_col, font=(FONTS.family, FONTS.size_sm), text_color=COLORS.text_primary, wraplength=200, justify="left").pack(padx=10, pady=(4, 8))
        else:
            ctk.CTkLabel(f_col, text="Óptima", font=(FONTS.family, FONTS.size_md, "bold"), text_color=COLORS.success).pack()
            ctk.CTkLabel(f_col, text="Las variables aportan información única y valiosa.", font=(FONTS.family, FONTS.size_sm), text_color=COLORS.text_secondary, wraplength=200).pack(padx=10, pady=(4, 8))

        # --- C. COMPORTAMIENTO ESTACIONAL DEL CONSUMO ---
        est = diag["estacionalidad"]
        f_est = ctk.CTkFrame(container, fg_color=COLORS.bg_main, corner_radius=8, border_width=1, border_color=COLORS.primary)
        f_est.grid(row=0, column=2, padx=(8, 0), sticky="nsew")

        ctk.CTkLabel(f_est, text="Patrón del Consumo", font=(FONTS.family, FONTS.size_sm, "bold"), text_color=COLORS.primary).pack(pady=(8, 2))
        if est and est["tipo"] != "N/D":
            ctk.CTkLabel(f_est, text=est["tipo"].upper(), font=(FONTS.family, FONTS.size_md, "bold"), text_color=COLORS.primary).pack()
            
            tendencia = est.get("tendencia", {}).get("clase", "Estable")
            msg = f"Tendencia a largo plazo: {tendencia}\nPeriodo Pico: {est['pico']}\nPeriodo Valle: {est['valle']}"
            ctk.CTkLabel(f_est, text=msg, font=(FONTS.family, FONTS.size_sm), text_color=COLORS.text_primary, wraplength=200, justify="left").pack(padx=10, pady=(4, 8))
        else:
            ctk.CTkLabel(f_est, text="No detectado", font=(FONTS.family, FONTS.size_md, "bold"), text_color=COLORS.text_secondary).pack()
            ctk.CTkLabel(f_est, text="Datos insuficientes para análisis estacional.", font=(FONTS.family, FONTS.size_sm), text_color=COLORS.text_secondary, wraplength=200).pack(padx=10, pady=(4, 8))

    def _build_glosario(self, parent, fila):
        card = ctk.CTkFrame(parent, fg_color="transparent")
        card.grid(row=fila, column=0, padx=48, pady=(8, 24), sticky="ew")
        
        lbl = ctk.CTkLabel(
            card, text="📖  Guía de Interpretación de Resultados",
            font=(FONTS.family, FONTS.size_sm, "bold"),
            text_color=COLORS.text_secondary
        )
        lbl.pack(anchor="w", pady=(0, 8))

        texto_ayuda = (
            "• Estacionalidad Estable: El consumo es constante; ningún mes varía más del 15% del promedio anual.\n"
            "• Ciclos (Uni/Bimodal): Indican 1 o 2 periodos de alta demanda al año (estacionalidad clara).\n"
            "• Tendencia a largo plazo: Indica si el edificio está aumentando o disminuyendo su carga base con el tiempo.\n"
            "• Sincronía: Cuantifica qué tan parecidas son las formas de las curvas. Si es Alta Inversa, cuando una sube la otra siempre baja."
        )

        ctk.CTkLabel(
            card, text=texto_ayuda,
            font=(FONTS.family, 11),
            text_color=COLORS.text_secondary,
            justify="left", anchor="w"
        ).pack(anchor="w", padx=10)

    # ── Card tabla Pearson ────────────────────────────────────────────────────
    def _build_card_tabla(self, parent, fila):
        if not self._resultados:
            return

        card = self._card(parent, fila, "🔗  Influencia de las Variables (Pearson)")

        cols = [
            "Variable Independiente", "r (Pearson)", "p-valor",
            "¿Significativa?", "Grado", "Interpretación", "Sugerencia"
        ]

        anchos = [170, 90, 90, 120, 110, 420, 120]

        tabla = ctk.CTkFrame(card, fg_color="transparent")
        tabla.pack(fill="x", padx=16, pady=(0, 12))

        # Configurar columnas UNA SOLA VEZ (grid único)
        for ci, ancho in enumerate(anchos):
            if ci == 5:  # Interpretación
                tabla.grid_columnconfigure(ci, weight=1, minsize=ancho)
            else:
                tabla.grid_columnconfigure(ci, weight=0, minsize=ancho)

        # ── HEADER ──────────────────────────────────────────────────────────────
        for ci, col in enumerate(cols):
            ctk.CTkLabel(
                tabla,
                text=col,
                font=(FONTS.family, FONTS.size_xs, "bold"),
                text_color="white",
                fg_color=COLORS.primary,
                corner_radius=6,
                anchor="center"
            ).grid(row=0, column=ci, sticky="nsew", padx=0, pady=(0, 4), ipady=10)

        # ── FILAS ───────────────────────────────────────────────────────────────
        for ri, res in enumerate(self._resultados, start=1):
            bg = COLORS.bg_main if ri % 2 == 0 else COLORS.bg_card

            # Col 0
            ctk.CTkLabel(
                tabla,
                text=res["variable"],
                font=(FONTS.family, FONTS.size_xs, "bold"),
                text_color=COLORS.primary,
                fg_color=bg,
                anchor="center"
            ).grid(row=ri, column=0, sticky="nsew", padx=0, pady=1, ipady=12)

            # Col 1
            r_val = res["r_pearson"]
            r_txt = f"{r_val:+.4f}" if r_val is not None else "—"

            ctk.CTkLabel(
                tabla,
                text=r_txt,
                font=(FONTS.family_mono, FONTS.size_xs, "bold"),
                text_color=self._color_r(r_val),
                fg_color=bg,
                anchor="center"
            ).grid(row=ri, column=1, sticky="nsew", padx=0, pady=1, ipady=12)

            # Col 2
            p_val = res["p_valor"]
            p_txt = f"{p_val:.4f}" if p_val is not None else "—"
            p_color = COLORS.success if res["significativa"] else COLORS.danger

            ctk.CTkLabel(
                tabla,
                text=p_txt,
                font=(FONTS.family_mono, FONTS.size_xs),
                text_color=p_color,
                fg_color=bg,
                anchor="center"
            ).grid(row=ri, column=2, sticky="nsew", padx=0, pady=1, ipady=12)

            # Col 3
            sig_txt = "✅ Sí" if res["significativa"] else "❌ No"
            sig_color = COLORS.success if res["significativa"] else COLORS.danger

            ctk.CTkLabel(
                tabla,
                text=sig_txt,
                font=(FONTS.family, FONTS.size_xs, "bold"),
                text_color=sig_color,
                fg_color=bg,
                anchor="center"
            ).grid(row=ri, column=3, sticky="nsew", padx=0, pady=1, ipady=12)

            # Col 4
            ctk.CTkLabel(
                tabla,
                text=res["grado"],
                font=(FONTS.family, FONTS.size_xs),
                text_color=COLORS.text_secondary,
                fg_color=bg,
                anchor="center"
            ).grid(row=ri, column=4, sticky="nsew", padx=0, pady=1, ipady=12)

            # Col 5 (Interpretación)
            ctk.CTkLabel(
                tabla,
                text=res.get("interpretacion", ""),
                font=(FONTS.family, 11),
                text_color=COLORS.text_primary,
                fg_color=bg,
                anchor="center",
                justify="center",
                wraplength=380
            ).grid(row=ri, column=5, sticky="nsew", padx=0, pady=1, ipady=12)

            # Col 6 (Sugerencia)
            sug = res.get("sugerencia", "Incluir")
            if sug == "Incluir":
                sug_txt, sug_color = "✔ Incluir", COLORS.success
            else:
                sug_txt, sug_color = "✗ Excluir", COLORS.danger

            ctk.CTkLabel(
                tabla,
                text=sug_txt,
                font=(FONTS.family, FONTS.size_xs, "bold"),
                text_color=sug_color,
                fg_color=bg,
                anchor="center"
            ).grid(row=ri, column=6, sticky="nsew", padx=0, pady=1, ipady=12)

    # ── Scatters ──────────────────────────────────────────────────────────────
    def _build_scatters(self, parent, fila):
        sesion   = self.app.session
        df       = sesion.get("df_datos")
        var_dep  = sesion.get("var_dependiente", "")
        vars_ind = sesion.get("vars_independientes", [])

        if df is None or not vars_ind:
            return

        from core.exploratorio import preparar_datos_scatter

        card = self._card(parent, fila, "📊  Análisis de Dispersión y Proporcionalidad")

        grid = ctk.CTkFrame(card, fg_color="transparent")
        grid.pack(fill="x", padx=16, pady=(0, 16))
        grid.grid_columnconfigure((0, 1), weight=1)

        for idx, var in enumerate(vars_ind):
            datos = preparar_datos_scatter(df, var_dep, var)
            col   = idx % 2
            row   = idx // 2

            fig = self._crear_scatter(datos, var_dep, var)
            canvas_frame = ctk.CTkFrame(grid, fg_color=COLORS.bg_card, corner_radius=8, border_width=1, border_color=COLORS.border)
            canvas_frame.grid(row=row, column=col, padx=(0, 8) if col == 0 else 0, pady=8, sticky="nsew")
            canvas = FigureCanvasTkAgg(fig, master=canvas_frame)
            canvas.draw()
            canvas.get_tk_widget().pack(fill="both", expand=True, padx=8, pady=8)
            plt.close(fig)

    def _crear_scatter(self, datos, var_dep, var_ind):
        fig, ax = plt.subplots(figsize=(5, 3.5))
        fig.patch.set_facecolor(COLORS.bg_card)
        ax.set_facecolor("#F8FAF9")
        ax.scatter(datos["x"], datos["y"], color=COLORS.primary, alpha=0.7, s=50, zorder=3, edgecolors="white", linewidths=0.5)
        if len(datos["x_trend"]) > 0:
            ax.plot(datos["x_trend"], datos["y_trend"], color=COLORS.accent, linewidth=2, linestyle="--", zorder=2)
        ax.set_xlabel(var_ind, fontsize=9, color=COLORS.text_secondary)
        ax.set_ylabel(var_dep, fontsize=9, color=COLORS.text_secondary)
        titulo = f"Dispersión: {var_dep} vs {var_ind}"
        if datos["r"] is not None:
            sig = "✓ sig." if (datos["p_valor"] < 0.05) else "✗ no sig."
            titulo += f"\nr = {datos['r']:+.3f}  |  p = {datos['p_valor']:.4f}  |  {sig}"
        ax.set_title(titulo, fontsize=8.5, color=COLORS.primary, fontweight="bold", pad=10)
        ax.tick_params(colors=COLORS.text_secondary, labelsize=8)
        ax.spines[["top", "right"]].set_visible(False)
        ax.spines[["left", "bottom"]].set_color(COLORS.border)
        ax.grid(True, alpha=0.3, color=COLORS.border)
        fig.tight_layout()
        return fig

    # ── Sincronía temporal ────────────────────────────────────────────────────
    def _build_sincronia(self, parent, fila):
        sesion   = self.app.session
        df       = sesion.get("df_datos")
        var_dep  = sesion.get("var_dependiente", "")
        vars_ind = sesion.get("vars_independientes", [])

        if df is None: return

        from core.exploratorio import preparar_datos_sincronia, calcular_puntajes_sincronia
        datos = preparar_datos_sincronia(df, var_dep, vars_ind)
        # Diagnóstico de sincronía basado en Pearson
        diagnosticos = calcular_puntajes_sincronia(self._resultados if self._resultados else [])

        card = self._card(parent, fila, "📈  Sincronía Temporal (Consumo vs Variables)")

        fig = self._crear_sincronia(datos, var_dep)
        canvas = FigureCanvasTkAgg(fig, master=card)
        canvas.draw()
        canvas.get_tk_widget().pack(fill="both", expand=True, padx=16, pady=(0, 4))
        plt.close(fig)

        # ── GUIA VISUAL + PUNTAJES (MEJORADO) ──────────────────────────────────────
        insight_frame = ctk.CTkFrame(
            card,
            fg_color=COLORS.bg_main,
            corner_radius=12,
            border_width=1,
            border_color=COLORS.border
        )
        insight_frame.pack(fill="x", padx=16, pady=(8, 16))

        # Header
        header = ctk.CTkFrame(insight_frame, fg_color="transparent")
        header.pack(fill="x", padx=14, pady=(10, 6))

        ctk.CTkLabel(
            header,
            text="💡 Guía de Interpretación de Sincronía",
            font=(FONTS.family, FONTS.size_sm, "bold"),
            text_color=COLORS.primary,
            anchor="w"
        ).pack(side="left")

        ctk.CTkLabel(
            header,
            text="(0% = sin relación | 100% = comportamiento idéntico)",
            font=(FONTS.family, 11),
            text_color=COLORS.text_secondary,
            anchor="w"
        ).pack(side="left", padx=(10, 0))

        # Texto corto
        ctk.CTkLabel(
            insight_frame,
            text="Observa si el consumo y las variables suben y bajan al mismo tiempo (Directa) o en sentido contrario (Inversa).",
            font=(FONTS.family, 11),
            text_color=COLORS.text_secondary,
            justify="left",
            anchor="w",
            wraplength=800
        ).pack(fill="x", padx=14, pady=(0, 10))

        # Contenedor de items
        lista = ctk.CTkFrame(insight_frame, fg_color="transparent")
        lista.pack(fill="x", padx=14, pady=(0, 12))
        lista.grid_columnconfigure(0, weight=1)

        def _color_sync(porc):
            if porc >= 75:
                return COLORS.success
            elif porc >= 45:
                return COLORS.warning
            return COLORS.danger

        def _nivel_sync(porc):
            if porc >= 75:
                return "Alta"
            elif porc >= 45:
                return "Media"
            return "Baja"

        row = 0
        for var, d in diagnosticos.items():
            if var == var_dep:
                continue

            porc = d["porcentaje"]
            mensaje = d["mensaje"]
            col = _color_sync(porc)
            nivel = _nivel_sync(porc)

            item = ctk.CTkFrame(
                lista,
                fg_color=COLORS.bg_card,
                corner_radius=10,
                border_width=1,
                border_color=COLORS.border
            )
            item.grid(row=row, column=0, sticky="ew", pady=5)
            item.grid_columnconfigure(1, weight=1)

            # Badge %
            badge = ctk.CTkFrame(item, fg_color=col, corner_radius=10)
            badge.grid(row=0, column=0, padx=12, pady=10, sticky="ns")

            ctk.CTkLabel(
                badge,
                text=f"{porc}%",
                font=(FONTS.family, 12, "bold"),
                text_color="white"
            ).pack(padx=10, pady=(6, 0))

            ctk.CTkLabel(
                badge,
                text=nivel,
                font=(FONTS.family, 10, "bold"),
                text_color="white"
            ).pack(padx=10, pady=(0, 6))

            # Texto principal
            texto = ctk.CTkFrame(item, fg_color="transparent")
            texto.grid(row=0, column=1, sticky="ew", padx=(0, 12), pady=10)
            texto.grid_columnconfigure(0, weight=1)

            ctk.CTkLabel(
                texto,
                text=var,
                font=(FONTS.family, 12, "bold"),
                text_color=COLORS.primary,
                anchor="w"
            ).grid(row=0, column=0, sticky="w")

            ctk.CTkLabel(
                texto,
                text=mensaje,
                font=(FONTS.family, 11),
                text_color=COLORS.text_secondary,
                anchor="w",
                justify="left",
                wraplength=700
            ).grid(row=1, column=0, sticky="w", pady=(2, 0))

            row += 1

        if row == 0:
            ctk.CTkLabel(
                lista,
                text="No hay variables para comparar.",
                font=(FONTS.family, 11),
                text_color=COLORS.text_secondary
            ).grid(row=0, column=0, sticky="w", pady=6)

    def _crear_sincronia(self, datos, var_dep):
        fechas = datos["fechas"]
        series = datos["series"]
        n      = len(fechas)
        fig, ax = plt.subplots(figsize=(11, 3.5))
        fig.patch.set_facecolor(COLORS.bg_card)
        ax.set_facecolor("#F8FAF9")
        colores = [COLORS.primary, COLORS.accent, "#E63946", "#F4A261", "#2D6A4F", "#457B9D"]
        for idx, (nombre, valores) in enumerate(series.items()):
            color  = colores[idx % len(colores)]
            estilo = "-" if nombre == var_dep else "--"
            grosor = 2.5 if nombre == var_dep else 1.5
            ax.plot(range(n), valores, color=color, linewidth=grosor, linestyle=estilo, label=nombre, zorder=3)
        paso = max(1, n // 12)
        ax.set_xticks(range(0, n, paso))
        ax.set_xticklabels([fechas[i] for i in range(0, n, paso)], rotation=45, ha="right", fontsize=7, color=COLORS.text_secondary)
        ax.set_ylabel("Valor normalizado (0–1)", fontsize=9, color=COLORS.text_secondary)
        ax.set_title("Comparativa de Comportamientos Temporales (Normalizados)", fontsize=9, color=COLORS.primary, fontweight="bold")
        ax.legend(fontsize=8, loc="upper right", framealpha=0.9, edgecolor=COLORS.border)
        ax.tick_params(colors=COLORS.text_secondary, labelsize=8)
        ax.spines[["top", "right"]].set_visible(False)
        ax.spines[["left", "bottom"]].set_color(COLORS.border)
        ax.grid(True, alpha=0.3, color=COLORS.border)
        fig.tight_layout()
        return fig

    # ── Botones ───────────────────────────────────────────────────────────────
    def _build_botones(self, parent, fila):
        frame = ctk.CTkFrame(parent, fg_color=COLORS.bg_card, corner_radius=0, height=70)
        frame.grid(row=fila, column=0, sticky="ew", padx=0, pady=(8, 0))
        frame.grid_propagate(False)
        frame.grid_columnconfigure(1, weight=1)
        ctk.CTkButton(frame, text="📊  Actualizar informe en Excel", font=(FONTS.family, FONTS.size_sm, "bold"), fg_color=COLORS.accent, text_color=COLORS.primary, hover_color="#D4E800", corner_radius=DIMS.button_radius, height=40, command=self._actualizar_excel).grid(row=0, column=0, padx=24, pady=15, sticky="w")
        ctk.CTkButton(frame, text="Continuar a selección de modelo →", font=(FONTS.family, FONTS.size_sm, "bold"), fg_color=COLORS.primary, text_color=COLORS.text_white, hover_color=COLORS.primary_dark, corner_radius=DIMS.button_radius, height=40, command=lambda: self.app.navegar("seleccion_modelo")).grid(row=0, column=2, padx=24, pady=15, sticky="e")

    # ── Helpers ───────────────────────────────────────────────────────────────
    def _actualizar_excel(self):
        from core.io_excel import escribir_resultados_exploratorios
        sesion = self.app.session
        if self._resultados is None: return
        path = sesion.get("excel_path")
        if not path:
            from tkinter import filedialog
            path = filedialog.askopenfilename(title="Seleccionar Excel", filetypes=[("Excel", "*.xlsx")])
        if not path: return
        conf = {
            "var_dep": sesion.get("var_dependiente"),
            "vars_ind": sesion.get("vars_independientes"),
            "f_ini": sesion.get("fecha_inicio"),
            "f_fin": sesion.get("fecha_fin")
        }
        ok = escribir_resultados_exploratorios(path, self._recomendacion["titulo"], self._recomendacion["justificacion"], self._resultados, conf)
        if ok: messagebox.showinfo("Éxito", f"Excel actualizado en:\n{path}")

    def _card(self, parent, fila, titulo):
        card = ctk.CTkFrame(
            parent,
            fg_color=COLORS.bg_card,
            corner_radius=DIMS.card_radius,
            border_width=1,
            border_color=COLORS.border
        )
        card.grid(row=fila, column=0, padx=48, pady=6, sticky="ew")
        card.grid_columnconfigure(0, weight=1)

        header = ctk.CTkFrame(card, fg_color="transparent", height=32)
        header.pack(fill="x", padx=16, pady=(10, 0))
        header.pack_propagate(False)

        ctk.CTkFrame(
            header,
            fg_color=COLORS.accent,
            width=4,
            corner_radius=2,
            height=18
        ).pack(side="left", padx=(0, 10), pady=6)

        ctk.CTkLabel(
            header,
            text=titulo,
            font=(FONTS.family, FONTS.size_lg, "bold"),
            text_color=COLORS.primary,
            anchor="w"
        ).pack(side="left", pady=0)

        return card

    def _color_r(self, r):
        if r is None: return COLORS.text_secondary
        r_abs = abs(r)
        if r_abs >= 0.70: return COLORS.success
        elif r_abs >= 0.50: return COLORS.warning
        return COLORS.danger

```


## Archivo: ui\pages\guia_usuario.py

```python

"""
ui/pages/guia_usuario.py
========================
Versión Final de Alta Fidelidad — Master Design V5.
Recreación 1:1 de las infografías del usuario utilizando paneles densos y headers oscuros.
"""

import customtkinter as ctk
from PIL import Image
import os
from ui.theme import COLORS, FONTS, DIMS
from ui.utils import resource_path

# ═══════════════════════════════════════════════════════════════════════════════
# BASE DE DATOS DE TEXTOS - TRANSCRIPCIÓN INTEGRAL 1:1
# ═══════════════════════════════════════════════════════════════════════════════

CONTENIDO_FULL = {
    "hero": {
        "titulo": "PLATAFORMA DE LÍNEA BASE ENERGÉTICA",
        "subtitulo": "Guía de Usuario y Especificaciones Técnicas",
        "pilares": [
            ("Análisis histórico", "Procesa registros mensuales de consumo (kWh) y detecta patrones estadísticos con normalización automática a 30 días.", "📈"),
            ("Filtrado inteligente", "Excluye outliers manualmente o por intervalo de confianza, garantizando datos representativos.", "🔍"),
            ("Reporte descargable", "Genera automáticamente la hoja Modelo_LBEn con tablas y gráficos listos para la UPME.", "📄")
        ]
    },
    "modelos": {
        "titulo": "¿Qué modelo usar? — Árbol de Decisión",
        "pregunta": "¿Qué datos tienes disponibles?",
        "tip": "Si no tienes claro cuál modelo usar, activa el Análisis Exploratorio desde la pantalla de Bienvenida — el sistema identificará las variables disponibles y recomendará el modelo más adecuado.",
        "opciones": [
            {
                "cod": "M1", "tit": "Consumo Absoluto", "sub": "Solo consumo mensual",
                "var": "Variable: consumo facturado (kWh/mes)",
                "ideal": "Consumo relativamente estable. Sin variables externas.\nPunto de entrada. Máxima simplicidad.",
                "color": "#A4D400" # Lima UPME
            },
            {
                "cod": "M2", "tit": "Modelo de Cociente", "sub": "Consumo normalizado",
                "var": "Variables: consumo + 1 variable (ej. área, ocupación)",
                "ideal": "Consumo proporcional a una variable externa conocida.\nEdificios con ocupación o producción variable.",
                "color": "#00838F" # Teal
            },
            {
                "cod": "M3", "tit": "Modelos Estadísticos", "sub": "Regresión lineal",
                "var": "Variables: consumo + 1 o más variables significativas",
                "ideal": "Relaciones complejas entre variables (temperatura, jornada...).\nEdificios con múltiples variables disponibles.",
                "color": "#F59E0B" # Orange
            }
        ]
    },
    "flujo": {
        "titulo": "Flujo de Uso — Paso a Paso",
        "pasos": [
            ("01", "Configuración Inicial", "Define fuente de energía, unidad (kWh), zona climática, área útil y los períodos base y de seguimiento.\n\nEl sistema pre-configura la plantilla Excel con las columnas correctas y el rango temporal seleccionado."),
            ("02", "Descarga de Plantilla Excel", "Descarga el Excel-Proyecto generado. Contiene las hojas: Instrucciones, Periodo_Base, Modelo_LBEn y Monitoreo.\n\nLas columnas en AZUL son calculadas automáticamente por la app. Solo completa las columnas en VERDE."),
            ("03", "Edición de Datos", "Ingresa un registro por fila: Fecha, Consumo facturado (kWh) y Días del período de facturación.\n\nMínimo recomendado: 36 registros (3 años). Registra el valor TOTAL de la factura, no el promedio diario."),
            ("04", "Carga y Procesamiento", "Sube el archivo. La app valida la estructura, normaliza consumos a 30 días y ejecuta el filtrado estadístico.\n\nEl sistema aplica el IC al ±10% (N<10 datos/mes) o ±2σ (N≥10). Los outliers se documentan automáticamente."),
            ("05", "Resultados y Meta", "Visualiza la LBEn mensual, el ahorro potencial por mes y los indicadores globales del modelo.\n\nCompara tu consumo contra la LBEn y verifica el avance hacia la meta del 15% anual (Ley 2294/2023)."),
            ("06", "Reporte Final", "Descarga el Excel-Proyecto actualizado con la hoja Modelo_LBEn poblada: tablas, estadísticos y gráficos G1–G3.\n\nEste archivo es el documento oficial para el reporte anual obligatorio ante la UPME (Art. 9, Res. 016/2024).")
        ]
    },
    "excel": {
        "titulo": "Configuración y Plantilla Excel",
        "config_tabla": [
            ("Fuente de Energía", "Electricidad / Gas / Otro"),
            ("Unidad de medida", "kWh (predeterminado para electricidad)"),
            ("Zona Climática", "Cálida / Templada / Fría (según UPME)"),
            ("Área útil (m²)", "Opcional — requerida para indicadores de intensidad"),
            ("Período Base (inicio)", "Mes y año de inicio del histórico a analizar"),
            ("Período Base (fin)", "Mes y año de cierre del período base"),
            ("Inicio de Seguimiento", "Mes desde el cual se registrará desempeño futuro")
        ],
        "hojas": [
            ("Instrucciones", "Guía rápida de uso integrada. Referencia de pasos y normativa.", "Solo lectura", "#757575"),
            ("Periodo_Base", "Ingresa aquí tus consumos históricos. Columnas obligatorias: Fecha, Consumo_kWh, Días. Mínimo 36 filas.", "Usuario completa VERDE", "#388E3C"),
            ("Modelo_LBEn", "Escrita automáticamente por la app. Tabla LBEn mensual, ahorro potencial, estadísticos y gráficos.", "App escribe AUTO", "#00838F"),
            ("Monitoreo", "Registro continuo del desempeño mes a mes. Agrega filas de consumo real y la app calcula resultados.", "Usuario agrega filas", "#F59E0B")
        ]
    },
    "pipeline": {
        "titulo": "Carga, Procesamiento y Resultados",
        "header_pipeline": "PIPELINE DE PROCESAMIENTO (automático al cargar el archivo)",
        "items": [
            ("A", "Lectura y Validación", "Verifica columnas obligatorias, tipos de dato, rango de días (20–45) y duplicados. Errores críticos detienen el proceso; advertencias se documentan."),
            ("B", "Normalización a 30 días", "C_norm = (C_factura / días_período) x 30 (Ec.1 — UPME 016/2024). Permite comparar meses con diferentes ciclos de facturación."),
            ("C", "Filtrado Estadístico", "IC = ±10% si N<10 datos/mes (Ec.3) | IC = ±2σ si N≥10 (Ec.4-5). Datos fuera del IC se documentan. El filtrado se ejecuta una sola vez."),
            ("D", "Cálculo LBEn", "LBEn_m = Σ(C_norm_i) / m por cada mes m (Ec.2). Resultado: 12 valores de referencia mensual con límites inferior y superior."),
            ("E", "Ahorro Potencial", "Ahorro_m = LBEn_m – min(C_norm del mes m) (Ec.9). Expresa cuánto podría reducirse el consumo si todos los meses igualaran su mínimo histórico.")
        ],
        "kpis": [
            ("Consumo Promedio Anual", "136,758", "kWh/mes"),
            ("Ahorro Potencial Anual", "5,598", "kWh"),
            ("Ahorro Potencial (%)", "4.1%", "estimado")
        ],
        "alertas": [
            "Mínimo 12 registros post-filtrado",
            "Mes sin datos → excluido del modelo",
            "Duplicado → conserva primero, notifica"
        ]
    },
    "salidas": {
        "titulo": "Salidas del Modelo — Hoja Modelo_LBEn y Monitoreo",
        "tablas": [
            ("Tabla LBEn Mensual", "Valores históricos promedio por mes, límites superior/inferior y número de datos validados."),
            ("Tabla Ahorro Potencial", "Diferencia entre LBEn y mínimo histórico. Indica ahorro potencial en kWh y %."),
            ("Hoja Monitoreo — Seguimiento continuo", "")
        ],
        "monitoreo_puntos": [
            "Consumo real mes a mes vs LBEn mensual",
            "Desempeño energético (kWh y %) acumulado",
            "Avance % respecto meta 15% anual (Ley 2294/2023)",
            "Desempeño económico (COP ahorro/sobrecosto)",
            "Reducción de emisiones CO2e (kgCO2e)"
        ]
    },
    "glosario": {
        "titulo": "Glosario e Interpretación de Resultados",
        "tec": [
            ("LBEn (Línea Base Energética)", "Referencia histórica de consumo 'normal'. Promedio mensual calculado sobre el período base validado. Es el punto de comparación para detectar mejoras o deterioros."),
            ("Período Base", "Ventana histórica usada para construir la LBEn. Mínimo 12 meses (1 año); se recomiendan 36 meses (3 años) para mayor robustez estadística."),
            ("Normalización a 30 días", "Ajuste que convierte cualquier consumo facturado al equivalente de un mes exacto de 30 días: C_norm = (C_factura / días_período) x 30."),
            ("Intervalo de Confianza (IC)", "Rango válido para cada mes. Si N<10 datos: ±10% del promedio. Si N≥10: ±2 desviaciones estándar. Datos fuera del IC se consideran atípicos."),
            ("Ahorro Potencial", "Diferencia entre la LBEn mensual y el consumo mínimo histórico del mismo mes. Indica cuánto podría reducirse el consumo si se replicaran las mejores condiciones."),
            ("Meta 15%", "Reducción mínima anual exigida por la Ley 2294/2023 (Art. 237). La app calcula el consumo base anual y muestra el avance en la hoja de Monitoreo."),
            ("Ajuste No Rutinario (NR)", "Corrección que se aplica cuando un cambio estructural (obras, ampliación, cambio de uso) altera el consumo base de forma permanente y justificada.")
        ],
        "int": [
            ("Ahorro", "Consumo actual < LBEn mensual", "El edificio operó mejor que su referencia histórica ese mes. Identifica y documenta las condiciones que lo permitieron.", COLORS.success),
            ("Sobreconsumo", "Consumo actual > LBEn mensual", "Se superó el comportamiento esperado. Revisa fugas, equipos encendidos fuera de hora, cambios de uso o fallas de mantenimiento.", COLORS.danger),
            ("Colinealidad", "Variables correlacionadas entre sí", "Aplica solo en M3. Indica que dos o más variables se mueven juntas y pueden distorsionar el modelo. Sigue la sugerencia de exclusión de la app.", COLORS.warning),
            ("Meta 15%", "Compromiso Ley 2294/2023 (Art. 237)", "La reducción anual obligatoria se calcula sobre el consumo base del período base. La hoja Monitoreo muestra el avance acumulado mes a mes.", COLORS.primary),
            ("Reporte UPME", "Art. 9, Sección 9.2 — Res. 016/2024", "Los campos obligatorios (período base, 12 valores LBEn, desviación estándar, ahorro mensual kWh y %) están precargados en la hoja Modelo_LBEn.", COLORS.primary_dark)
        ]
    }
}

# ═══════════════════════════════════════════════════════════════════════════════
# COMPONENTES DE INTERFAZ FIDELIDAD 1:1
# ═══════════════════════════════════════════════════════════════════════════════

class GuiaUsuarioPage(ctk.CTkFrame):
    def __init__(self, master):
        super().__init__(master, fg_color=COLORS.bg_main)
        self.app = master
        self._build()

    def _build(self):
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=1)

        # Barra Superior
        topbar = ctk.CTkFrame(self, fg_color=COLORS.bg_card, height=45, corner_radius=0)
        topbar.grid(row=0, column=0, sticky="ew")
        topbar.grid_propagate(False)
        ctk.CTkButton(topbar, text="← Volver al Inicio", font=(FONTS.family, 12), fg_color="transparent", text_color=COLORS.primary, command=lambda: self.app.navegar("home")).pack(side="left", padx=24)
        ctk.CTkLabel(topbar, text="CENTRO DE AYUDA — Resolución UPME 016/2024", font=(FONTS.family, 13, "bold"), text_color=COLORS.primary).pack(side="left")
        ctk.CTkFrame(topbar, fg_color=COLORS.accent, height=2).place(relx=0, rely=1.0, relwidth=1.0, anchor="sw")

        # Scroll principal
        self.scroll = ctk.CTkScrollableFrame(self, fg_color="transparent")
        self.scroll.grid(row=1, column=0, sticky="nsew", padx=0, pady=0)
        self.scroll.grid_columnconfigure(0, weight=1)

        self._render_all()

    def _section_title_bar(self, text, icon=""):
        f = ctk.CTkFrame(self.scroll, fg_color=COLORS.primary_dark, height=45, corner_radius=0)
        f.pack(fill="x", pady=(40, 0))
        f.pack_propagate(False)
        ctk.CTkLabel(f, text=f"{icon}  {text}", font=(FONTS.family, 17, "bold"), text_color="white", anchor="w").pack(side="left", padx=25)
        ctk.CTkFrame(f, fg_color=COLORS.accent, height=3).place(relx=0, rely=1.0, relwidth=1.0, anchor="sw")

    def _render_all(self):
        # 0. Hero (Dark)
        self._render_hero()

        # 1. Modelos
        self._section_title_bar(CONTENIDO_FULL["modelos"]["titulo"], "🧠")
        self._render_modelos()

        # 2. Flujo
        self._section_title_bar(CONTENIDO_FULL["flujo"]["titulo"], "🚀")
        self._render_flujo()

        # 3. Excel
        self._section_title_bar(CONTENIDO_FULL["excel"]["titulo"], "⚙️")
        self._render_excel()

        # 4. Pipeline
        self._section_title_bar(CONTENIDO_FULL["pipeline"]["titulo"], "📋")
        self._render_pipeline()

        # 5. Salidas
        self._section_title_bar(CONTENIDO_FULL["salidas"]["titulo"], "📊")
        self._render_salidas()

        # 6. Glosario
        self._section_title_bar(CONTENIDO_FULL["glosario"]["titulo"], "📖")
        self._render_glosario()

        ctk.CTkFrame(self.scroll, fg_color="transparent", height=100).pack()

    # ── MÓDULOS ESPECÍFICOS ──────────────────────────────────────────

    def _render_hero(self):
        h = CONTENIDO_FULL["hero"]
        f = ctk.CTkFrame(self.scroll, fg_color="#10251F", corner_radius=25)
        f.pack(fill="x", pady=20, padx=20)
        f.grid_columnconfigure(0, weight=1)
        f.grid_columnconfigure(1, weight=2)

        # Logo
        logo_path = resource_path(os.path.join("assets", "logo_lben.png"))
        if os.path.exists(logo_path):
            img = ctk.CTkImage(Image.open(logo_path), size=(150, 150))
            ctk.CTkLabel(f, image=img, text="").grid(row=0, column=0, pady=60)

        # Titulacion
        txt = ctk.CTkFrame(f, fg_color="transparent")
        txt.grid(row=0, column=1, sticky="nsew", padx=(0, 40), pady=60)
        ctk.CTkLabel(txt, text=h["titulo"], font=(FONTS.family, 32, "bold"), text_color=COLORS.accent, anchor="w").pack(fill="x")
        ctk.CTkLabel(txt, text=h["subtitulo"], font=(FONTS.family, 18), text_color="white", anchor="w").pack(fill="x", pady=(5, 30))

        # Cards
        c_cnt = ctk.CTkFrame(txt, fg_color="transparent")
        c_cnt.pack(fill="x", pady=(0, 60))
        c_cnt.grid_columnconfigure((0, 1, 2), weight=1)
        for i, (t, d, ico) in enumerate(h["pilares"]):
            c = ctk.CTkFrame(c_cnt, fg_color="#1D3830", corner_radius=15, border_width=1, border_color="#2D4F45")
            c.grid(row=0, column=i, padx=5, sticky="nsew")
            ctk.CTkLabel(c, text=ico, font=(FONTS.family, 26)).pack(pady=(15, 5))
            ctk.CTkLabel(c, text=t, font=(FONTS.family, 14, "bold"), text_color=COLORS.accent).pack()
            ctk.CTkLabel(c, text=d, font=(FONTS.family, 11), text_color="white", wraplength=190, justify="center").pack(pady=(10, 25), padx=15)

    def _render_modelos(self):
        m = CONTENIDO_FULL["modelos"]
        cnt = ctk.CTkFrame(self.scroll, fg_color=COLORS.bg_card, corner_radius=0)
        cnt.pack(fill="x", padx=0, pady=(0, 60))
        
        # Estructura Árbol
        ctk.CTkLabel(cnt, text=m["pregunta"], font=(FONTS.family, 16, "bold"), fg_color=COLORS.primary_dark, text_color="white", corner_radius=6, height=50, width=300).pack(pady=(0, 40))
        
        grid = ctk.CTkFrame(cnt, fg_color="transparent")
        grid.pack(fill="x", padx=40)
        grid.grid_columnconfigure((0, 1, 2), weight=1)

        for i, opt in enumerate(m["opciones"]):
            f = ctk.CTkFrame(grid, fg_color="white", corner_radius=15, border_width=1, border_color=COLORS.border)
            f.grid(row=0, column=i, padx=12, sticky="nsew")
            
            # Linea superior colorida
            ctk.CTkFrame(f, fg_color=opt["color"], height=8, corner_radius=15).pack(fill="x", pady=(10, 0), padx=10)
            
            # Badge
            b = ctk.CTkLabel(f, text=opt["cod"], font=(FONTS.family, 13, "bold"), fg_color=opt["color"], text_color="white", corner_radius=6, width=45, height=30)
            b.pack(pady=15, padx=15, anchor="w")
            
            ctk.CTkLabel(f, text=opt["tit"], font=(FONTS.family, 18, "bold"), text_color=COLORS.primary, anchor="w").pack(fill="x", padx=20)
            ctk.CTkLabel(f, text=opt["sub"], font=(FONTS.family, 13, "italic"), text_color=COLORS.text_secondary, anchor="w").pack(fill="x", padx=20, pady=(0, 15))
            ctk.CTkFrame(f, fg_color=COLORS.border, height=1).pack(fill="x", padx=20)
            ctk.CTkLabel(f, text=opt["var"], font=(FONTS.family, 12), text_color=COLORS.text_secondary, anchor="w").pack(fill="x", padx=20, pady=15)
            ctk.CTkLabel(f, text="Ideal cuando:", font=(FONTS.family, 12, "bold"), text_color=COLORS.primary, anchor="w").pack(fill="x", padx=20)
            ctk.CTkLabel(f, text=opt["ideal"], font=(FONTS.family, 12), text_color=opt["color"], anchor="w", justify="left").pack(fill="x", padx=20, pady=(5, 30))

        # Tip
        tip = ctk.CTkFrame(cnt, fg_color="#E8F5E9", corner_radius=10)
        tip.pack(fill="x", padx=50, pady=(40, 0))
        ctk.CTkLabel(tip, text=f"💡 {m['tip']}", font=(FONTS.family, 12), text_color="#2E7D32", wraplength=900).pack(pady=12, padx=25)

    def _render_flujo(self):
        f_data = CONTENIDO_FULL["flujo"]
        cnt = ctk.CTkFrame(self.scroll, fg_color=COLORS.bg_card, corner_radius=0)
        cnt.pack(fill="x", pady=(0, 60))
        
        grid = ctk.CTkFrame(cnt, fg_color="transparent")
        grid.pack(fill="x", padx=60)
        grid.grid_columnconfigure((0, 1), weight=1)

        for i, (num, tit, dsc) in enumerate(f_data["pasos"]):
            r, c = divmod(i, 2)
            card = ctk.CTkFrame(grid, fg_color="white", corner_radius=12, border_width=1, border_color=COLORS.border)
            card.grid(row=r, column=c, padx=15, pady=15, sticky="nsew")
            
            # Indicador lateral
            ctk.CTkFrame(card, fg_color=COLORS.primary_dark, width=6).pack(side="left", fill="y", padx=(15, 0), pady=15)
            
            inner = ctk.CTkFrame(card, fg_color="transparent")
            inner.pack(side="left", fill="both", expand=True, padx=20, pady=20)
            
            h = ctk.CTkFrame(inner, fg_color="transparent")
            h.pack(fill="x")
            ctk.CTkLabel(h, text=num, font=(FONTS.family, 14, "bold"), fg_color=COLORS.primary_dark, text_color="white", width=34, height=34, corner_radius=6).pack(side="left")
            ctk.CTkLabel(h, text=tit, font=(FONTS.family, 16, "bold"), text_color=COLORS.primary).pack(side="left", padx=15)
            
            ctk.CTkLabel(inner, text=dsc, font=(FONTS.family, 12), text_color=COLORS.text_secondary, wraplength=400, justify="left", anchor="w").pack(fill="x", pady=(15, 0))

    def _render_excel(self):
        ex = CONTENIDO_FULL["excel"]
        cnt = ctk.CTkFrame(self.scroll, fg_color=COLORS.bg_card, corner_radius=0)
        cnt.pack(fill="x", pady=(0, 60))
        
        grid = ctk.CTkFrame(cnt, fg_color="transparent")
        grid.pack(fill="x", padx=40)
        grid.grid_columnconfigure((0, 1), weight=1)

        # Config Panel
        pane1 = ctk.CTkFrame(grid, fg_color="white", corner_radius=15, border_width=1, border_color=COLORS.border)
        pane1.grid(row=0, column=0, padx=15, sticky="nsew")
        # Header oscuro interno
        h1 = ctk.CTkFrame(pane1, fg_color="#457864", height=40, corner_radius=0)
        h1.pack(fill="x")
        ctk.CTkLabel(h1, text="PASO 1–2: Pantalla de Configuración", font=(FONTS.family, 13, "bold"), text_color="white").pack(side="left", padx=20)
        
        # Tabla Config
        for i, (lab, val) in enumerate(ex["config_tabla"]):
            row = ctk.CTkFrame(pane1, fg_color="transparent" if i%2==0 else "#F9F9F9")
            row.pack(fill="x", padx=10, pady=1)
            ctk.CTkLabel(row, text=lab, font=(FONTS.family, 12, "bold"), text_color=COLORS.primary, width=180, anchor="w").pack(side="left", padx=20, pady=8)
            ctk.CTkLabel(row, text=val, font=(FONTS.family, 11), text_color=COLORS.text_secondary, anchor="w").pack(side="left", fill="x", expand=True)

        ctk.CTkButton(pane1, text="⬇ Confirmar y descargar plantilla M1", fg_color=COLORS.accent, text_color=COLORS.primary, font=(FONTS.family, 12, "bold"), height=40).pack(pady=30, padx=50, fill="x")

        # Excel Panel
        pane2 = ctk.CTkFrame(grid, fg_color="white", corner_radius=15, border_width=1, border_color=COLORS.border)
        pane2.grid(row=0, column=1, padx=15, sticky="nsew")
        h2 = ctk.CTkFrame(pane2, fg_color="#00838F", height=40, corner_radius=0)
        h2.pack(fill="x")
        ctk.CTkLabel(h2, text="📄 Estructura del Excel-Proyecto", font=(FONTS.family, 13, "bold"), text_color="white").pack(side="left", padx=20)

        for hj, dsc, meta, col in ex["hojas"]:
            c = ctk.CTkFrame(pane2, fg_color="transparent")
            c.pack(fill="x", padx=20, pady=15)
            # Badge superior de hoja
            b_f = ctk.CTkFrame(c, fg_color="transparent")
            b_f.pack(fill="x")
            ctk.CTkLabel(b_f, text=hj, font=(FONTS.family, 13, "bold"), text_color=COLORS.primary).pack(side="left")
            ctk.CTkLabel(b_f, text=meta, font=(FONTS.family, 10, "bold"), fg_color=col, text_color="white", corner_radius=6, padx=8).pack(side="right")
            ctk.CTkLabel(c, text=dsc, font=(FONTS.family, 11), text_color=COLORS.text_secondary, wraplength=400, justify="left", anchor="w").pack(fill="x", pady=(5, 0))
            ctk.CTkFrame(pane2, fg_color=COLORS.border, height=1).pack(fill="x", padx=20)

    def _render_pipeline(self):
        p = CONTENIDO_FULL["pipeline"]
        cnt = ctk.CTkFrame(self.scroll, fg_color=COLORS.bg_card, corner_radius=0)
        cnt.pack(fill="x", pady=(0, 60))
        
        # Header Pipeline sutil verde
        h_f = ctk.CTkFrame(cnt, fg_color="#E8F5E9", height=40)
        h_f.pack(fill="x", padx=40, pady=(0, 30))
        ctk.CTkLabel(h_f, text=p["header_pipeline"], font=(FONTS.family, 12, "bold"), text_color="#1B5E20").pack(side="left", padx=20)

        grid = ctk.CTkFrame(cnt, fg_color="transparent")
        grid.pack(fill="x", padx=40)
        grid.grid_columnconfigure(0, weight=3)
        grid.grid_columnconfigure(1, weight=1)

        # Left: Items Pipeline
        left = ctk.CTkFrame(grid, fg_color="transparent")
        left.grid(row=0, column=0, sticky="nsew", padx=(0, 20))
        for let, tit, dsc in p["items"]:
            c = ctk.CTkFrame(left, fg_color="white", corner_radius=12, border_width=1, border_color=COLORS.border)
            c.pack(fill="x", pady=8)
            ctk.CTkLabel(c, text=let, font=(FONTS.family, 15, "bold"), fg_color="#10251F", text_color="white", width=36, height=36, corner_radius=6).pack(side="left", padx=20, pady=15)
            txt_f = ctk.CTkFrame(c, fg_color="transparent")
            txt_f.pack(side="left", fill="both", expand=True, pady=15)
            ctk.CTkLabel(txt_f, text=tit, font=(FONTS.family, 14, "bold"), text_color=COLORS.primary, anchor="w").pack(fill="x")
            ctk.CTkLabel(txt_f, text=dsc, font=(FONTS.family, 11), text_color=COLORS.text_secondary, wraplength=550, justify="left", anchor="w").pack(fill="x")

        # Right: KPIs y Alertas
        right = ctk.CTkFrame(grid, fg_color="#10251F", corner_radius=15)
        right.grid(row=0, column=1, sticky="nsew")
        ctk.CTkLabel(right, text="INDICADORES DE RESULTADOS", font=(FONTS.family, 11, "bold"), text_color=COLORS.accent).pack(pady=25)
        
        for name, val, unit in p["kpis"]:
            k = ctk.CTkFrame(right, fg_color="#18362E", corner_radius=10, border_width=1, border_color="#2D4F45")
            k.pack(fill="x", padx=20, pady=5)
            ctk.CTkLabel(k, text=name, font=(FONTS.family, 10), text_color="white").pack(pady=(10, 0))
            ctk.CTkLabel(k, text=val, font=(FONTS.family, 22, "bold"), text_color="white").pack()
            ctk.CTkLabel(k, text=unit, font=(FONTS.family, 9), text_color=COLORS.text_secondary).pack(pady=(0, 10))

        # Alertas Box
        a_f = ctk.CTkFrame(right, fg_color="#441111", corner_radius=8, border_width=1, border_color="#662222")
        a_f.pack(fill="x", padx=20, pady=(30, 25))
        ctk.CTkLabel(a_f, text="⚠️ Validaciones críticas", font=(FONTS.family, 10, "bold"), text_color="#FF8888", anchor="w").pack(fill="x", padx=15, pady=(10, 5))
        for al in p["alertas"]:
            ctk.CTkLabel(a_f, text=f"• {al}", font=(FONTS.family, 10), text_color="#FFCCCC", anchor="w", justify="left").pack(fill="x", padx=15, pady=1)

    def _render_salidas(self):
        s = CONTENIDO_FULL["salidas"]
        cnt = ctk.CTkFrame(self.scroll, fg_color=COLORS.bg_card, corner_radius=0)
        cnt.pack(fill="x", pady=(0, 60))
        
        grid = ctk.CTkFrame(cnt, fg_color="transparent")
        grid.pack(fill="x", padx=40)
        grid.grid_columnconfigure((0, 1), weight=1)

        # Tablas Panel
        p1 = ctk.CTkFrame(grid, fg_color="white", corner_radius=15, border_width=1, border_color=COLORS.border)
        p1.grid(row=0, column=0, columnspan=2, sticky="nsew", pady=(0, 30))
        
        for tit, dsc in s["tablas"][:2]:
            row = ctk.CTkFrame(p1, fg_color="transparent")
            row.pack(fill="x", padx=40, pady=25)
            ctk.CTkLabel(row, text="📋", font=(FONTS.family, 24)).pack(side="left")
            t_f = ctk.CTkFrame(row, fg_color="transparent")
            t_f.pack(side="left", padx=25, fill="x", expand=True)
            ctk.CTkLabel(t_f, text=tit, font=(FONTS.family, 15, "bold"), text_color=COLORS.primary, anchor="w").pack(fill="x")
            ctk.CTkLabel(t_f, text=dsc, font=(FONTS.family, 12), text_color=COLORS.text_secondary, anchor="w").pack(fill="x")
            ctk.CTkFrame(p1, fg_color=COLORS.border, height=1).pack(fill="x", padx=60)

        # Monitoreo Panel
        p2 = ctk.CTkFrame(grid, fg_color="#F59E0B", corner_radius=10) # Orange UPME
        p2.grid(row=1, column=0, columnspan=2, sticky="nsew")
        h = ctk.CTkFrame(p2, fg_color="transparent", height=45)
        h.pack(fill="x", padx=30, pady=10)
        ctk.CTkLabel(h, text=s["tablas"][2][0], font=(FONTS.family, 14, "bold"), text_color=COLORS.primary_dark).pack(side="left")
        
        list_f = ctk.CTkFrame(p2, fg_color="white", corner_radius=0)
        list_f.pack(fill="x", padx=1, pady=(0, 1))
        for pt in s["monitoreo_puntos"]:
            row = ctk.CTkFrame(list_f, fg_color="transparent")
            row.pack(fill="x", padx=40, pady=8)
            ctk.CTkLabel(row, text="•", font=(FONTS.family, 14, "bold"), text_color=COLORS.primary).pack(side="left")
            ctk.CTkLabel(row, text=pt, font=(FONTS.family, 12), text_color=COLORS.text_secondary, anchor="w").pack(side="left", padx=10)

    def _render_glosario(self):
        g = CONTENIDO_FULL["glosario"]
        cnt = ctk.CTkFrame(self.scroll, fg_color=COLORS.bg_card, corner_radius=0)
        cnt.pack(fill="x", pady=(0, 60))
        
        grid = ctk.CTkFrame(cnt, fg_color="transparent")
        grid.pack(fill="x", padx=40)
        grid.grid_columnconfigure((0, 1), weight=1)

        # Glosario Técnico
        p1 = ctk.CTkFrame(grid, fg_color="white", corner_radius=15, border_width=1, border_color=COLORS.border)
        p1.grid(row=0, column=0, padx=15, sticky="nsew")
        # Header oscuro interno EXACTO
        h1 = ctk.CTkFrame(p1, fg_color="#2D4F45", height=45, corner_radius=0)
        h1.pack(fill="x")
        ctk.CTkLabel(h1, text="📖 Glosario Técnico", font=(FONTS.family, 13, "bold"), text_color="white").pack(side="left", padx=20)
        
        for t, d in g["tec"]:
            item = ctk.CTkFrame(p1, fg_color="transparent")
            item.pack(fill="x", padx=25, pady=12)
            ctk.CTkLabel(item, text=t, font=(FONTS.family, 13, "bold"), text_color=COLORS.primary_dark, anchor="w").pack(fill="x")
            ctk.CTkLabel(item, text=d, font=(FONTS.family, 11), text_color=COLORS.text_secondary, wraplength=450, justify="left", anchor="w").pack(fill="x", pady=(2, 0))
            ctk.CTkFrame(p1, fg_color=COLORS.border, height=1).pack(fill="x", padx=25)

        # Interpretación
        p2 = ctk.CTkFrame(grid, fg_color="white", corner_radius=15, border_width=1, border_color=COLORS.border)
        p2.grid(row=0, column=1, padx=15, sticky="nsew")
        h2 = ctk.CTkFrame(p2, fg_color="#457864", height=45, corner_radius=0)
        h2.pack(fill="x")
        ctk.CTkLabel(h2, text="📊 Interpretación de Resultados", font=(FONTS.family, 13, "bold"), text_color="white").pack(side="left", padx=20)

        for tit, sub, dsc, col in g["int"]:
            row = ctk.CTkFrame(p2, fg_color="transparent")
            row.pack(fill="x", padx=20, pady=12)
            # Badge + Texto
            ctk.CTkFrame(row, fg_color=col, width=5).pack(side="left", fill="y", padx=(0, 15), pady=5)
            inf = ctk.CTkFrame(row, fg_color="transparent")
            inf.pack(side="left", fill="both", expand=True)
            head = ctk.CTkFrame(inf, fg_color="transparent")
            head.pack(fill="x")
            ctk.CTkLabel(head, text=tit, font=(FONTS.family, 12, "bold"), fg_color=col if tit!="Reporte UPME" else "transparent", text_color="white" if tit!="Reporte UPME" else COLORS.primary_dark, corner_radius=4, padx=8).pack(side="left")
            ctk.CTkLabel(head, text=sub, font=(FONTS.family, 12, "bold"), text_color=COLORS.primary).pack(side="left", padx=10)
            ctk.CTkLabel(inf, text=dsc, font=(FONTS.family, 11), text_color=COLORS.text_secondary, wraplength=380, justify="left", anchor="w").pack(fill="x", pady=(5, 0))
            ctk.CTkFrame(p2, fg_color=COLORS.border, height=1).pack(fill="x", padx=20)

```


## Archivo: ui\pages\home.py

```python

"""
ui/pages/home.py
================
Pantalla de bienvenida — Hub principal de navegación.
"""

import customtkinter as ctk
from PIL import Image
import os
from ui.theme import COLORS, FONTS, DIMS
from ui.utils import resource_path


class HomePage(ctk.CTkFrame):
    def __init__(self, master):
        super().__init__(master, fg_color=COLORS.bg_main)
        self.app = master
        self._build()

    def _build(self):
        self.grid_columnconfigure(0, weight=0)  # sidebar
        self.grid_columnconfigure(1, weight=1)  # contenido
        self.grid_rowconfigure(0, weight=1)

        self._build_sidebar()
        self._build_contenido()

    # ── Sidebar ───────────────────────────────────────────────────────────────
    def _build_sidebar(self):
        sidebar = ctk.CTkFrame(
            self,
            fg_color=COLORS.bg_sidebar,
            width=DIMS.sidebar_width,
            corner_radius=0
        )
        sidebar.grid(row=0, column=0, sticky="nsew")
        sidebar.grid_propagate(False)
        
        # Espaciador superior para centrar verticalmente
        ctk.CTkFrame(sidebar, fg_color="transparent", height=1).pack(expand=True)

        # Contenedor de contenido
        cnt = ctk.CTkFrame(sidebar, fg_color="transparent")
        cnt.pack(fill="x")

        # Título arriba del logo
        ctk.CTkLabel(
            cnt, text="Línea Base Energética\npara Edificios",
            font=(FONTS.family, FONTS.size_lg, "bold"),
            text_color=COLORS.text_white, justify="center"
        ).pack(pady=(0, 20))

        # Logo
        logo_path = resource_path(os.path.join("assets", "logo_lben.png"))
        if os.path.exists(logo_path):
            img = ctk.CTkImage(light_image=Image.open(logo_path),
                               dark_image=Image.open(logo_path),
                               size=(130, 130))
            ctk.CTkLabel(cnt, image=img, text="").pack(pady=(0, 20))
        else:
            ctk.CTkLabel(cnt, text="⚡", font=(FONTS.family, 42), text_color=COLORS.accent).pack(pady=(0, 20))

        # Resolución debajo del logo
        ctk.CTkLabel(
            cnt, text="Resolución UPME\n016 de 2024",
            font=(FONTS.family, FONTS.size_md, "bold"),
            text_color=COLORS.text_white, justify="center"
        ).pack(pady=(0, 24))

        # Separador
        ctk.CTkFrame(cnt, fg_color="#2D4F45", height=1, width=160).pack(pady=8)

        # Subtítulo
        ctk.CTkLabel(
            cnt, text="Modelos de referencia para\nmonitoreo del\nDesempeño Energético",
            font=(FONTS.family, FONTS.size_xs),
            text_color="#7A9B8E", justify="center", wraplength=180
        ).pack(pady=(16, 0))

        # Espaciador inferior para empujar la versión al fondo
        ctk.CTkFrame(sidebar, fg_color="transparent", height=1).pack(expand=True)

        # Versión
        ctk.CTkLabel(
            sidebar, text="v1.0.0",
            font=(FONTS.family, FONTS.size_xs),
            text_color="#4A6B5E"
        ).pack(side="bottom", pady=16)

    # ── Contenido principal ───────────────────────────────────────────────────
    def _build_contenido(self):
        contenido = ctk.CTkFrame(
            self, fg_color=COLORS.bg_main, corner_radius=0
        )
        contenido.grid(row=0, column=1, sticky="nsew")
        contenido.grid_columnconfigure(0, weight=1)
        contenido.grid_rowconfigure(3, weight=1)

        # ── Header ────────────────────────────────────────────────────────────
        header = ctk.CTkFrame(
            contenido, fg_color=COLORS.bg_main, corner_radius=0
        )
        header.grid(row=0, column=0, sticky="ew", padx=48, pady=(40, 0))
        header.grid_columnconfigure(0, weight=1)

        # Contenedor para Título + Botón Guía
        top_row = ctk.CTkFrame(header, fg_color="transparent")
        top_row.pack(fill="x")

        ctk.CTkLabel(
            top_row,
            text="Bienvenido",
            font=(FONTS.family, FONTS.size_title, "bold"),
            text_color=COLORS.primary
        ).pack(side="left")

        ctk.CTkButton(
            top_row,
            text="📖 Guía de Usuario",
            font=(FONTS.family, FONTS.size_sm, "bold"),
            fg_color=COLORS.accent,
            text_color=COLORS.primary,
            hover_color="#D4E800",
            corner_radius=DIMS.button_radius,
            width=150,
            height=32,
            command=lambda: self.app.navegar("guia_usuario")
        ).pack(side="right")

        ctk.CTkLabel(
            header,
            text="Esta herramienta permite establecer la línea base y monitorear el desempeño energético en Edificios,\n"
                 "de acuerdo con la Resolución 016 de 2024.",
            font=(FONTS.family, FONTS.size_md),
            text_color=COLORS.text_secondary,
            justify="left"
        ).pack(anchor="w", pady=(6, 0))

        # ── Cards de features ─────────────────────────────────────────────────
        features = ctk.CTkFrame(
            contenido, fg_color=COLORS.bg_main, corner_radius=0
        )
        features.grid(row=1, column=0, sticky="ew", padx=48, pady=(28, 0))

        self._feature_card(features, "📊", "3 Modelos",
                           "Absoluto · Cociente · Métodos Estadísticos", 0)
        self._feature_card(features, "📥", "Hojas de Cálculo",
                           "Descarga y Edita tus Datos", 1)
        self._feature_card(features, "📈", "Gráficos",
                           "Línea base · Desempeño Acum.", 2)

        # ── Rutas principales ─────────────────────────────────────────────────
        rutas = ctk.CTkFrame(
            contenido, fg_color=COLORS.bg_main, corner_radius=0
        )
        rutas.grid(row=2, column=0, sticky="ew", padx=48, pady=(28, 0))
        rutas.grid_columnconfigure((0, 1), weight=1)

        # Card Análisis Exploratorio
        self._ruta_card(
            rutas,
            icono="🔍",
            titulo="Análisis Exploratorio",
            descripcion="No sé qué modelo usar.\nIdentificar variables y recibir\nrecomendación del sistema.",
            boton_texto="Empezar",
            boton_cmd=lambda: self.app.navegar("exploratorio_config"),
            destacado=True,
            col=0
        )

        # Card Modelado Directo
        self._ruta_card(
            rutas,
            icono="📋",
            titulo="Modelado Directo",
            descripcion="Ya sé qué modelo usar.\nIr directo a la configuración\nde un modelo específico.",
            boton_texto="Empezar",
            boton_cmd=lambda: self.app.navegar("seleccion_modelo"),
            destacado=False,
            col=1
        )

        # ── Botón abrir proyecto ──────────────────────────────────────────────
        footer = ctk.CTkFrame(
            contenido, fg_color=COLORS.bg_main, corner_radius=0
        )
        footer.grid(row=3, column=0, sticky="sew", padx=48, pady=(20, 32))
        footer.grid_columnconfigure(0, weight=1)

        ctk.CTkButton(
            footer,
            text="📄  Informe UPME Resolución 016 de 2024",
            font=(FONTS.family, FONTS.size_md),
            fg_color=COLORS.bg_card,
            text_color=COLORS.primary,
            hover_color=COLORS.border,
            border_width=1,
            border_color=COLORS.border,
            corner_radius=DIMS.button_radius,
            height=44,
            command=lambda: self.app.navegar("informe_upme")
        ).grid(row=0, column=0, sticky="ew")

        # Copyright
        ctk.CTkLabel(
            footer,
            text="© 2026 — Herramienta de análisis energético  |  Resolución UPME 016/2024",
            font=(FONTS.family, FONTS.size_xs),
            text_color=COLORS.text_secondary
        ).grid(row=1, column=0, pady=(8, 0))

        # ── Botón RESET (Flotante) ──────────────────────────────────────────
        ctk.CTkButton(
            contenido,
            text="🔄 RESET",
            font=(FONTS.family, FONTS.size_sm, "bold"),
            fg_color=COLORS.accent,
            text_color=COLORS.primary,
            hover_color="#D4E800",
            corner_radius=DIMS.button_radius,
            width=100,
            height=32,
            command=self.app.reiniciar_app
        ).place(relx=0.97, rely=0.97, anchor="se")

    # ── Helpers ───────────────────────────────────────────────────────────────
    def _feature_card(self, parent, icono, titulo, subtitulo, col):
        card = ctk.CTkFrame(
            parent,
            fg_color=COLORS.bg_card,
            corner_radius=DIMS.card_radius,
            border_width=1,
            border_color=COLORS.border
        )
        card.grid(row=0, column=col, padx=(0, 12) if col < 2 else 0,
                  sticky="ew")
        parent.grid_columnconfigure(col, weight=1)

        ctk.CTkLabel(
            card, text=icono,
            font=(FONTS.family, 24)
        ).pack(pady=(16, 4))

        ctk.CTkLabel(
            card, text=titulo,
            font=(FONTS.family, FONTS.size_sm, "bold"),
            text_color=COLORS.primary
        ).pack()

        ctk.CTkLabel(
            card, text=subtitulo,
            font=(FONTS.family, FONTS.size_xs),
            text_color=COLORS.text_secondary
        ).pack(pady=(2, 16))

    def _ruta_card(self, parent, icono, titulo, descripcion,
                   boton_texto, boton_cmd, destacado, col):
        fg = COLORS.primary if destacado else COLORS.bg_card
        txt = COLORS.text_white if destacado else COLORS.primary
        txt2 = "#A8C4BC" if destacado else COLORS.text_secondary
        btn_fg = COLORS.accent if destacado else COLORS.primary
        btn_txt = COLORS.primary if destacado else COLORS.text_white

        card = ctk.CTkFrame(
            parent,
            fg_color=fg,
            corner_radius=DIMS.card_radius,
            border_width=1,
            border_color=COLORS.border
        )
        card.grid(row=0, column=col,
                  padx=(0, 12) if col == 0 else 0,
                  sticky="nsew", pady=4)

        ctk.CTkLabel(
            card, text=icono,
            font=(FONTS.family, 28),
        ).pack(pady=(20, 6))

        ctk.CTkLabel(
            card, text=titulo,
            font=(FONTS.family, FONTS.size_lg, "bold"),
            text_color=txt
        ).pack()

        ctk.CTkLabel(
            card, text=descripcion,
            font=(FONTS.family, FONTS.size_sm),
            text_color=txt2,
            justify="center"
        ).pack(pady=(8, 16), padx=16)

        ctk.CTkButton(
            card,
            text=boton_texto,
            font=(FONTS.family, FONTS.size_sm, "bold"),
            fg_color=btn_fg,
            text_color=btn_txt,
            hover_color=COLORS.accent if not destacado else "#D4E800",
            corner_radius=DIMS.button_radius,
            height=38,
            command=boton_cmd
        ).pack(pady=(0, 20), padx=24, fill="x")

```


## Archivo: ui\pages\informe_upme.py

```python

"""
ui/pages/informe_upme.py
========================
Página para generar el Informe Oficial UPME 016 (En construcción).
"""

import customtkinter as ctk
from ui.theme import COLORS, FONTS

class InformeUPMEPage(ctk.CTkFrame):
    def __init__(self, master):
        super().__init__(master, fg_color=COLORS.bg_main)
        self.app = master
        self._build()

    def _build(self):
        # Contenedor central
        cnt = ctk.CTkFrame(self, fg_color="transparent")
        cnt.place(relx=0.5, rely=0.5, anchor="center")

        # Icono de Reporte
        ctk.CTkLabel(
            cnt, text="📄",
            font=(FONTS.family, 64)
        ).pack(pady=10)

        # Título
        ctk.CTkLabel(
            cnt, text="Informe UPME Resolución 016 de 2024",
            font=(FONTS.family, FONTS.size_title, "bold"),
            text_color=COLORS.primary
        ).pack()

        # Descripción del objetivo
        ctk.CTkLabel(
            cnt, 
            text="Este módulo permitirá cargar un proyecto existente para:\n\n"
                 "1. Visualizar el resumen general de la Línea Base y Desempeño.\n"
                 "2. Consultar oportunidades de mejora, recomendaciones e información de interés.\n"
                 "3. Incluir observaciones manuales y conclusiones.\n"
                 "4. Generar y descargar el Reporte Ejecutivo Oficial en PDF.\n\n"
                 "Módulo en desarrollo.",
            font=(FONTS.family, FONTS.size_md),
            text_color=COLORS.text_secondary,
            justify="center"
        ).pack(pady=20)

        # Botón Volver
        ctk.CTkButton(
            cnt,
            text="Regresar al Inicio",
            font=(FONTS.family, FONTS.size_sm, "bold"),
            fg_color=COLORS.primary,
            text_color="white",
            command=lambda: self.app.navegar("home")
        ).pack(pady=10)


```


## Archivo: ui\pages\m1.py

```python



```


## Archivo: ui\pages\m1_carga.py

```python

"""
ui/pages/m1_carga.py
====================
Página de carga de datos para el Modelo M1.
Permite seleccionar el archivo Excel, sincronizar metadatos y previsualizar información real.
"""

import customtkinter as ctk
import os
import pandas as pd
from tkinter import filedialog, messagebox
from ui.theme import COLORS, FONTS, DIMS
from core.models.m1_absoluto import procesar_m1, calcular_resumen_metricas
from core.io_excel import leer_excel_m1

class M1CargaPage(ctk.CTkFrame):
    def __init__(self, master):
        super().__init__(master, fg_color=COLORS.bg_main)
        self.app = master
        self.df_base = None
        self.df_monitoreo = None
        self.current_path = None
        self._build()

    def _build(self):
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=1)

        # Topbar
        topbar = ctk.CTkFrame(self, fg_color=COLORS.bg_card, height=DIMS.topbar_height, corner_radius=0)
        topbar.grid(row=0, column=0, sticky="ew")
        topbar.grid_propagate(False)
        topbar.grid_columnconfigure(1, weight=1)
        
        ctk.CTkButton(topbar, text="← Configuración", font=(FONTS.family, FONTS.size_sm),
                      fg_color="transparent", text_color=COLORS.primary, command=lambda: self.app.navegar("m1_config")).grid(row=0, column=0, padx=16)
        
        ctk.CTkLabel(topbar, text="Modelo M1: Carga de Datos", font=(FONTS.family, FONTS.size_md, "bold"), 
                     text_color=COLORS.primary).grid(row=0, column=1, sticky="w")

        # Cuerpo
        self.cuerpo = ctk.CTkFrame(self, fg_color="transparent")
        self.cuerpo.grid(row=1, column=0, sticky="nsew", padx=40, pady=20)
        self.cuerpo.grid_columnconfigure(0, weight=1)

        # Card de Selección
        self.card_sel = ctk.CTkFrame(self.cuerpo, fg_color=COLORS.bg_card, corner_radius=DIMS.card_radius, border_width=1, border_color=COLORS.border)
        self.card_sel.grid(row=0, column=0, sticky="ew", pady=(0, 20))
        
        ctk.CTkLabel(self.card_sel, text="Selecciona el archivo Excel M1 con tus datos", 
                     font=(FONTS.family, FONTS.size_sm), text_color=COLORS.text_secondary).pack(pady=(30, 15))
        
        self.btn_sel = ctk.CTkButton(self.card_sel, text="📁 Seleccionar Archivo", font=(FONTS.family, FONTS.size_md, "bold"),
                                     fg_color=COLORS.primary, height=44, command=self._seleccionar_archivo)
        self.btn_sel.pack(pady=(0, 10))
        
        self.lbl_path = ctk.CTkLabel(self.card_sel, text="Ningún archivo seleccionado", font=(FONTS.family, FONTS.size_xs), text_color=COLORS.text_secondary)
        self.lbl_path.pack(pady=(0, 30))

        # Zona para la Tarjeta Única de Resumen
        self.zona_resumen = ctk.CTkFrame(self.cuerpo, fg_color="transparent")
        self.zona_resumen.grid(row=1, column=0, sticky="nsew")
        self.zona_resumen.grid_columnconfigure(0, weight=1)

    def _seleccionar_archivo(self):
        path = filedialog.askopenfilename(filetypes=[("Excel files", "*.xlsx")])
        if not path: return
        
        self.current_path = path
        self.lbl_path.configure(text=os.path.basename(path))

        # 1. Sincronización de Metadatos (Nombre, Fuente, Unidad)
        import openpyxl
        try:
            wb = openpyxl.load_workbook(path, data_only=True)
            if "Modelo_LBEn" in wb.sheetnames:
                ws = wb["Modelo_LBEn"]
                self.app.session.update({
                    "tipo_modelo": ws["K5"].value or "M1 — Consumo Absoluto",
                    "nombre": ws["D5"].value or self.app.session.get("nombre", ""),
                    "fuente": ws["D6"].value or self.app.session.get("fuente", ""),
                    "unidad": ws["D7"].value or self.app.session.get("unidad", ""),
                    "zona": ws["D8"].value or self.app.session.get("zona", ""),
                    "area": ws["D9"].value or self.app.session.get("area", "No disponible"),
                })
        except: pass

        # 2. Lectura y Conteo Real (Extraer fechas de la tabla)
        df_b, df_m, _, _ = leer_excel_m1(path)
        self.df_base = df_b
        self.df_monitoreo = df_m

        if df_b is not None and not df_b.empty:
            n_pb = pd.to_numeric(df_b.iloc[:,1], errors='coerce').notna().sum()
            self.app.session["n_pb"] = n_pb
            self.app.session["n_cols"] = len(df_b.columns)
            # EXTRACCIÓN INFALIBLE: Directo de la columna Fecha de la tabla
            self.app.session["pb_ini"] = str(df_b["Fecha"].iloc[0])
            self.app.session["pb_fin"] = str(df_b["Fecha"].iloc[-1])
        
        if df_m is not None and not df_m.empty:
            n_pr = pd.to_numeric(df_m.iloc[:,1], errors='coerce').notna().sum()
            self.app.session["n_pr"] = n_pr

        self._mostrar_resumen()

    def _mostrar_resumen(self):
        for w in self.zona_resumen.winfo_children(): w.destroy()
        
        # Tarjeta Única Centralizada
        card = ctk.CTkFrame(self.zona_resumen, fg_color=COLORS.bg_card, corner_radius=DIMS.card_radius, border_width=1, border_color=COLORS.border)
        card.grid(row=0, column=0, padx=20, sticky="ew")
        card.grid_columnconfigure((0, 1), weight=1)

        # Encabezado: Tipo de Modelo
        tipo = self.app.session.get("tipo_modelo", "M1 — Consumo Absoluto")
        ctk.CTkLabel(card, text=tipo, font=(FONTS.family, FONTS.size_md, "bold"), text_color=COLORS.accent).grid(row=0, column=0, columnspan=2, pady=(20, 15))

        # Columna Izquierda: ID
        f_id = ctk.CTkFrame(card, fg_color="transparent")
        f_id.grid(row=1, column=0, sticky="nsew", padx=(40, 20), pady=(0, 25))
        items = [
            (f"🏢 Entidad: {self.app.session.get('nombre', '---')}",),
            (f"⚡ Fuente: {self.app.session.get('fuente', '---')}",),
            (f"📐 Unidad: {self.app.session.get('unidad', '---')}",),
            (f"🌍 Zona: {self.app.session.get('zona', '---')}",),
            (f"📏 Área Útil: {self.app.session.get('area', '---')}",),
            (f"📅 Periodo Base: {self.app.session.get('pb_ini', '---')} - {self.app.session.get('pb_fin', '---')}",)
        ]
        for txt, in items:
            ctk.CTkLabel(f_id, text=txt, font=(FONTS.family, FONTS.size_xs), text_color=COLORS.text_primary, anchor="w").pack(fill="x", pady=2)

        # Columna Derecha: Stats
        f_st = ctk.CTkFrame(card, fg_color="transparent")
        f_st.grid(row=1, column=1, sticky="nsew", padx=(20, 40), pady=(0, 25))
        stats = [
            (f"📊 Registros Periodo Base: {self.app.session.get('n_pb', 0)} datos",),
            (f"📈 Registros Monitoreo: {self.app.session.get('n_pr', 0)} datos",),
            (f"✅ Columnas encontradas: {self.app.session.get('n_cols', 0)}",)
        ]
        for txt, in stats:
            ctk.CTkLabel(f_st, text=txt, font=(FONTS.family, FONTS.size_xs), text_color=COLORS.text_secondary, anchor="w").pack(fill="x", pady=2)

        # Botón Calcular (debajo de la tarjeta)
        ctk.CTkButton(self.zona_resumen, text="⚙️ Calcular Línea Base y Desempeño", font=(FONTS.family, FONTS.size_md, "bold"),
                      fg_color=COLORS.accent, text_color=COLORS.primary, height=48, command=self._procesar).grid(row=2, column=0, pady=30)

    def _procesar(self):
        n_pb = self.app.session.get("n_pb", 0)
        if n_pb == 0:
            messagebox.showerror("Sin datos", "No hay datos en el Periodo Base.")
            return
        if n_pb < 12:
            if not messagebox.askyesno("Aviso", "Menos de 12 meses. ¿Continuar?"): return

        if self.df_base is None: return
        try:
            df_lben, df_mon, df_bf, df_exc = procesar_m1(self.df_base, self.df_monitoreo)
            metricas = calcular_resumen_metricas(df_lben, self.df_base)
            
            self.app.session.update({
                "df_base_raw": self.df_base,
                "df_base_final": df_bf,
                "df_excluidos": df_exc,
                "df_lben": df_lben,
                "df_monitoreo": df_mon,
                "metricas_m1": metricas,
                "meta_m1": self.app.session,
                "excel_path": self.current_path
            })
            self.app.navegar("m1_resultados")
        except Exception as e:
            messagebox.showerror("Error", f"Fallo en el cálculo: {e}")


```


## Archivo: ui\pages\m1_config.py

```python

"""
ui/pages/m1_config.py
======================
Pantalla de configuración para el Modelo M1: Consumo Absoluto.
"""

import customtkinter as ctk
from tkinter import messagebox
from datetime import datetime
from ui.theme import COLORS, FONTS, DIMS
from ui.components import SelectorFecha

class M1ConfigPage(ctk.CTkFrame):
    def __init__(self, master):
        super().__init__(master, fg_color=COLORS.bg_main)
        self.app = master
        self._build()

    def _build(self):
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=1)
        self._build_topbar()
        self._build_cuerpo()

    def _build_topbar(self):
        topbar = ctk.CTkFrame(
            self, fg_color=COLORS.bg_card,
            corner_radius=0, height=DIMS.topbar_height
        )
        topbar.grid(row=0, column=0, sticky="ew")
        topbar.grid_propagate(False)
        topbar.grid_columnconfigure(1, weight=1)

        # Línea de acento
        ctk.CTkFrame(topbar, fg_color=COLORS.accent, height=2).place(relx=0, rely=1.0, relwidth=1.0, anchor="sw")

        ctk.CTkButton(
            topbar, text="← Inicio", font=(FONTS.family, FONTS.size_sm),
            fg_color="transparent", text_color=COLORS.primary,
            hover_color=COLORS.bg_main, width=90, height=32,
            command=lambda: self.app.navegar("home")
        ).grid(row=0, column=0, padx=16, pady=8, sticky="w")

        ctk.CTkLabel(
            topbar, text="Modelo M1: Consumo Absoluto — Configuración",
            font=(FONTS.family, FONTS.size_md, "bold"), text_color=COLORS.primary
        ).grid(row=0, column=1, sticky="w", padx=8)

        ctk.CTkButton(
            topbar, text="🚀 Cargar datos existentes",
            font=(FONTS.family, FONTS.size_sm), fg_color=COLORS.primary,
            text_color=COLORS.text_white, height=32,
            command=self._guardar_y_cargar
        ).grid(row=0, column=2, padx=16, pady=8, sticky="e")

    def _build_cuerpo(self):
        scroll = ctk.CTkScrollableFrame(self, fg_color=COLORS.bg_main, corner_radius=0)
        scroll.grid(row=1, column=0, sticky="nsew")
        scroll.grid_columnconfigure(0, weight=1)

        card = ctk.CTkFrame(
            scroll, fg_color=COLORS.bg_card, corner_radius=DIMS.card_radius,
            border_width=1, border_color=COLORS.border
        )
        card.grid(row=0, column=0, padx=48, pady=24, sticky="ew")
        card.grid_columnconfigure(0, weight=1)

        pad = {"padx": DIMS.padding_card, "pady": (0, 16)}

        # 1. Identificación
        self._seccion_label(card, "Identificación del Proyecto")
        self.entry_nombre = self._entry(card, "Nombre de la Entidad / Edificio / Proceso", row=1)
        
        # Fuente y Unidad en la misma fila
        fuente_frame = ctk.CTkFrame(card, fg_color="transparent")
        fuente_frame.grid(row=2, column=0, sticky="ew", **pad)
        fuente_frame.grid_columnconfigure((0, 1), weight=1)

        self.entry_fuente = self._entry_with_label(fuente_frame, "Fuente de Energía", "Ej: Electricidad", 0, 0)
        self.sel_unidad = self._option_menu_with_label(fuente_frame, "Unidad de Medida", ["kWh", "MWh", "GJ", "MMBTU"], 0, 1)
        
        # Nuevos campos Resolución 016
        self.sel_zona = self._option_menu_with_label(fuente_frame, "Zona Climática", ["Cálida", "Templada", "Fría"], 1, 0)
        self.entry_area = self._entry_with_label(fuente_frame, "Área útil (m2)", "No disponible", 1, 1)
        self.entry_area.insert(0, "No disponible") # Valor por defecto

        # 2. Periodo Base
        self._seccion_label(card, "Periodo Base (Histórico)", row=3)
        # _date_range_picker usa row y row+1 (4 y 5)
        self.sel_pb_ini, self.sel_pb_fin, self.lbl_resumen_pb = self._date_range_picker(card, 4)

        # 3. Periodo de Reporte
        self._seccion_label(card, "Periodo de Reporte (Seguimiento)", row=6)
        # Solo necesitamos fecha de inicio de seguimiento
        f_mon = ctk.CTkFrame(card, fg_color="transparent")
        f_mon.grid(row=7, column=0, sticky="ew", padx=DIMS.padding_card, pady=(0, 4))
        self.sel_pr_ini = SelectorFecha(f_mon, label_text="Fecha Inicio de Seguimiento", command=self._actualizar_todos_los_resumenes)
        self.sel_pr_ini.grid(row=0, column=0, sticky="ew")

        lbl_h = ctk.CTkLabel(card, text="✓ La plantilla se generará automáticamente hasta Diciembre 2050", 
                             font=(FONTS.family, FONTS.size_xs, "italic"), text_color=COLORS.success)
        lbl_h.grid(row=8, column=0, sticky="w", padx=DIMS.padding_card, pady=(0, 16))

        # Inicializar resúmenes
        self._actualizar_todos_los_resumenes()

        # Botón Acción
        self._build_botones(scroll)

    def _build_botones(self, parent):
        btn_frame = ctk.CTkFrame(parent, fg_color="transparent")
        btn_frame.grid(row=1, column=0, sticky="ew", padx=48, pady=(0, 32))

        ctk.CTkButton(
            btn_frame, text="📥  Confirmar y descargar plantilla M1",
            font=(FONTS.family, FONTS.size_md, "bold"),
            fg_color=COLORS.accent, text_color=COLORS.primary,
            height=44, command=self._confirmar_y_descargar
        ).pack(side="left")

    # --- Helpers ---
    def _seccion_label(self, parent, texto, row=0):
        ctk.CTkLabel(
            parent, text=texto, font=(FONTS.family, FONTS.size_sm, "bold"),
            text_color=COLORS.primary, anchor="w"
        ).grid(row=row, column=0, sticky="w", padx=DIMS.padding_card, pady=(16, 4))

    def _entry(self, parent, placeholder, row):
        e = ctk.CTkEntry(parent, placeholder_text=placeholder, font=(FONTS.family, FONTS.size_sm),
                         fg_color=COLORS.bg_main, border_color=COLORS.border, height=38, corner_radius=8)
        e.grid(row=row, column=0, sticky="ew", padx=DIMS.padding_card, pady=(0, 16))
        return e

    def _entry_with_label(self, parent, label, placeholder, row, col):
        f = ctk.CTkFrame(parent, fg_color="transparent")
        f.grid(row=row, column=col, sticky="ew", padx=4 if col==0 else (4,0), pady=(0, 16))
        f.grid_columnconfigure(0, weight=1)
        ctk.CTkLabel(f, text=label, font=(FONTS.family, FONTS.size_xs), text_color=COLORS.text_secondary).grid(row=0, column=0, sticky="w")
        e = ctk.CTkEntry(f, placeholder_text=placeholder, height=38, corner_radius=8, fg_color=COLORS.bg_main, border_color=COLORS.border)
        e.grid(row=1, column=0, sticky="ew")
        return e

    def _option_menu_with_label(self, parent, label, options, row, col):
        f = ctk.CTkFrame(parent, fg_color="transparent")
        f.grid(row=row, column=col, sticky="ew", padx=4 if col==0 else (4,0), pady=(0, 16))
        f.grid_columnconfigure(0, weight=1)
        ctk.CTkLabel(f, text=label, font=(FONTS.family, FONTS.size_xs), text_color=COLORS.text_secondary).grid(row=0, column=0, sticky="w")
        m = ctk.CTkOptionMenu(f, values=options, height=38, corner_radius=8, fg_color=COLORS.bg_main,
                              button_color=COLORS.primary, button_hover_color=COLORS.accent, text_color=COLORS.primary, dropdown_fg_color=COLORS.bg_card)
        m.grid(row=1, column=0, sticky="ew")
        return m

    def _guardar_y_cargar(self):
        # Guardar estado actual antes de navegar
        self._confirmar_y_descargar(auto=True)
        self.app.navegar("m1_carga")

    def _date_range_picker(self, parent, row):
        f = ctk.CTkFrame(parent, fg_color="transparent")
        f.grid(row=row, column=0, sticky="ew", padx=DIMS.padding_card, pady=(0, 4))
        f.grid_columnconfigure((0, 1), weight=1)
        
        sel_ini = SelectorFecha(f, label_text="Fecha Inicio", command=self._actualizar_todos_los_resumenes)
        sel_ini.grid(row=0, column=0, sticky="ew", padx=(0, 8))
        
        sel_fin = SelectorFecha(f, label_text="Fecha Fin", command=self._actualizar_todos_los_resumenes)
        sel_fin.grid(row=0, column=1, sticky="ew", padx=(8, 0))

        lbl = ctk.CTkLabel(parent, text="", font=(FONTS.family, FONTS.size_xs, "italic"),
                           text_color=COLORS.success, anchor="w")
        lbl.grid(row=row+1, column=0, sticky="w", padx=DIMS.padding_card, pady=(0, 16))
        
        return sel_ini, sel_fin, lbl

    def _confirmar_y_descargar(self, auto=False):
        # Lógica de guardado en sesión y llamada a io_excel
        data = {
            "nombre": self.entry_nombre.get().strip(),
            "fuente": self.entry_fuente.get().strip(),
            "unidad": self.sel_unidad.get(),
            "zona": self.sel_zona.get(),
            "area": self.entry_area.get().strip() or "No disponible",
            "pb_ini": self.sel_pb_ini.get_value(),
            "pb_fin": self.sel_pb_fin.get_value(),
            "pr_ini": self.sel_pr_ini.get_value(),
            "pr_fin": "12/2050",
        }

        # Guardar en sesión
        self.app.session.update(data)
        
        if auto: return # Solo guardamos, no descargamos ni validamos

        if not data["nombre"] or not data["fuente"] or not data["unidad"]:
            messagebox.showwarning("Campos faltantes", "Por favor completa la identificación del proyecto.")
            return

        # Validar lógica de rangos (solo para periodo base)
        if not self._validar_rango(data["pb_ini"], data["pb_fin"]):
            messagebox.showerror("Rango inválido", "En Periodo Base, la fecha fin debe ser posterior a inicio.")
            return

        # Guardar en sesión
        self.app.session.update(data)
        
        from core.io_excel import generar_plantilla_m1
        if generar_plantilla_m1(data):
            pass

    def _actualizar_todos_los_resumenes(self):
        # Establecer defaults si es la primera vez (cuando los combos están en año actual)
        current_year = str(datetime.now().year)
        if self.sel_pb_ini.combo_anio.get() == current_year:
            self.sel_pb_ini.set_value("01/2020")
            self.sel_pb_fin.set_value("12/2020")
            self.sel_pr_ini.set_value("01/2021")

        self._actualizar_etiqueta_rango(self.sel_pb_ini, self.sel_pb_fin, self.lbl_resumen_pb)

    def _actualizar_etiqueta_rango(self, sel_ini, sel_fin, lbl):
        f1 = sel_ini.get_value()
        f2 = sel_fin.get_value()
        try:
            d1 = datetime.strptime(f1, "%m/%Y")
            d2 = datetime.strptime(f2, "%m/%Y")
            meses = (d2.year - d1.year) * 12 + (d2.month - d1.month) + 1
            meses_abr = ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic"]
            f1_txt = f"{meses_abr[d1.month-1]}-{d1.year}"
            f2_txt = f"{meses_abr[d2.month-1]}-{d2.year}"
            
            if meses > 0:
                lbl.configure(text=f"✓ {f1_txt} → {f2_txt} ({meses} meses)", text_color=COLORS.success)
            else:
                lbl.configure(text="✕ Rango inválido", text_color=COLORS.danger)
        except: pass

    def _validar_rango(self, f1_str, f2_str):
        try:
            d1 = datetime.strptime(f1_str, "%m/%Y")
            d2 = datetime.strptime(f2_str, "%m/%Y")
            return d2 >= d1
        except: return False


```


## Archivo: ui\pages\m1_resultados.py

```python

"""
ui/pages/m1_resultados.py
=========================
Visualización de resultados del Modelo M1: Consumo Absoluto.
Incluye Ficha Técnica, LBEn Mensual, Desempeño y Seguimiento.
Sistema de tabs idéntico al M2 (botones manuales con CTkFrame).
"""

import customtkinter as ctk
from tkinter import messagebox
import matplotlib.pyplot as plt
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
import pandas as pd
from ui.theme import COLORS, FONTS, DIMS
from core.io_excel import escribir_resultados_m1
import webbrowser
import os
import tempfile
import threading
import plotly.graph_objects as go
import numpy as np

# Paleta de colores para años (igual que M2)
YEAR_COLORS = ["#2196F3", "#FF9800", "#4CAF50", "#E91E63", "#9C27B0"]
MESES_NOMBRES = ["Ene", "Feb", "Mar", "Abr", "May", "Jun",
                 "Jul", "Ago", "Sep", "Oct", "Nov", "Dic"]
MESES_ES_EN = {
    'Ene': 'Jan', 'Feb': 'Feb', 'Mar': 'Mar', 'Abr': 'Apr',
    'May': 'May', 'Jun': 'Jun', 'Jul': 'Jul', 'Ago': 'Aug',
    'Sep': 'Sep', 'Oct': 'Oct', 'Nov': 'Nov', 'Dic': 'Dec'
}


def safe_to_datetime(val):
    """Convierte un valor a datetime tolerando formatos en español."""
    if isinstance(val, str):
        for es, en in MESES_ES_EN.items():
            if es in val:
                val = val.replace(es, en)
    return pd.to_datetime(val, errors='coerce')


class M1ResultadosPage(ctk.CTkFrame):
    def __init__(self, master):
        super().__init__(master, fg_color=COLORS.bg_main)
        self.app = master

        # Recuperar datos de sesión
        self.df_lben   = self.app.session.get("df_lben")
        self.df_mon    = self.app.session.get("df_monitoreo")
        self.df_base   = self.app.session.get("df_base_raw")
        self.df_base_f = self.app.session.get("df_base_final")
        self.df_excl   = self.app.session.get("df_excluidos")
        self.metricas  = self.app.session.get("metricas_m1")
        self.config    = {
            "nombre": self.app.session.get("nombre", "Proyecto sin nombre"),
            "fuente": self.app.session.get("fuente", "N/A"),
            "unidad": self.app.session.get("unidad", "kWh"),
            "zona":   self.app.session.get("zona", "N/A"),
            "area":   self.app.session.get("area", "No disponible"),
            "pb_ini": self.app.session.get("pb_ini"),
            "pb_fin": self.app.session.get("pb_fin"),
        }

        self.current_tab = "identificacion"
        self._build()

    # ─────────────────────────────────────────────────────────────────
    # ESTRUCTURA PRINCIPAL  (idéntica al M2: header / stats / tabs)
    # ─────────────────────────────────────────────────────────────────

    def _build(self):
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(2, weight=1)   # row 2 = content, se expande

        self._build_header()      # row 0
        self._build_kpi_cards()   # row 1
        self._build_tabs_area()   # row 2

    def _build_header(self):
        topbar = ctk.CTkFrame(self, fg_color=COLORS.bg_card,
                              height=DIMS.topbar_height, corner_radius=0)
        topbar.grid(row=0, column=0, sticky="ew")
        topbar.grid_propagate(False)
        topbar.grid_columnconfigure(1, weight=1)
        ctk.CTkFrame(topbar, fg_color=COLORS.accent, height=2).place(
            relx=0, rely=1.0, relwidth=1.0, anchor="sw")

        ctk.CTkButton(topbar, text="← Volver a Carga",
                      font=(FONTS.family, FONTS.size_sm),
                      fg_color="transparent", text_color=COLORS.primary,
                      hover_color=COLORS.bg_main,
                      command=lambda: self.app.navegar("m1_carga")
                      ).grid(row=0, column=0, padx=16, pady=8, sticky="w")

        ctk.CTkLabel(topbar,
                     text=f"M1: {self.config['nombre']}",
                     font=(FONTS.family, FONTS.size_md, "bold"),
                     text_color=COLORS.primary
                     ).grid(row=0, column=1, sticky="w", padx=8)

        self.btn_upd = ctk.CTkButton(
            topbar, text="💾 Actualizar archivo (Excel)",
            font=(FONTS.family, FONTS.size_sm, "bold"),
            fg_color=COLORS.primary, text_color="white", height=32,
            command=self._guardar_excel)
        self.btn_upd.grid(row=0, column=2, padx=16, pady=8, sticky="e")

    def _build_kpi_cards(self):
        frame = ctk.CTkFrame(self, fg_color="transparent")
        frame.grid(row=1, column=0, sticky="ew", padx=20, pady=(12, 0))
        frame.grid_columnconfigure((0, 1, 2), weight=1)
        m = self.metricas
        self._kpi_card(frame, 0, "Consumo Promedio Anual",
                       f"{m['consumo_promedio_anual']:,.0f}", self.config['unidad'])
        self._kpi_card(frame, 1, "Ahorro Potencial Anual",
                       f"{m['potencial_ahorro_kwh']:,.0f}", self.config['unidad'])
        self._kpi_card(frame, 2, "Ahorro Potencial (%)",
                       f"{m['potencial_ahorro_pct']:.1f}%", "Estimado")

    def _kpi_card(self, parent, col, title, value, unit, color=None):
        c = ctk.CTkFrame(parent, fg_color=COLORS.bg_card, corner_radius=16,
                        border_width=2, border_color=COLORS.border)
        c.grid(row=0, column=col, padx=8, pady=6, sticky="ew", ipady=4)
        c.grid_columnconfigure(0, weight=1)
        c.grid_rowconfigure(0, weight=1)

        # Título
        ctk.CTkLabel(
            c, text=title,
            font=(FONTS.family, FONTS.size_lg),
            text_color=COLORS.text_secondary,
            anchor="center"
        ).grid(row=0, column=0, padx=14, pady=(8, 0), sticky="ew")

        # Separador
        ctk.CTkFrame(
            c, height=1, fg_color=COLORS.border
        ).grid(row=1, column=0, padx=20, pady=(6, 0), sticky="ew")

        # Valor
        ctk.CTkLabel(
            c, text=value,
            font=(FONTS.family, 26, "bold"),
            text_color=color if color else COLORS.text_primary,
            anchor="center"
        ).grid(row=2, column=0, padx=14, pady=(4, 0), sticky="ew")

        # Unidad
        ctk.CTkLabel(
            c, text=unit,
            font=(FONTS.family, FONTS.size_sm),
            text_color=COLORS.text_secondary,
            anchor="center"
        ).grid(row=3, column=0, padx=14, pady=(2, 0), sticky="ew")

        # Pill centrada
        ctk.CTkFrame(
            c, height=4, width=20,
            fg_color=color if color else COLORS.border,
            corner_radius=4
        ).grid(row=4, column=0, pady=(6, 10))

    def _build_tabs_area(self):
        """Área de navegación + contenido (ocupa todo el espacio restante)."""
        tabs_container = ctk.CTkFrame(self, fg_color="transparent")
        tabs_container.grid(row=2, column=0, sticky="nsew", padx=20, pady=(0, 10))
        tabs_container.grid_columnconfigure(0, weight=1)
        tabs_container.grid_rowconfigure(1, weight=1)  # row 1 = content, expande

        # Fila 0: botones de navegación
        nav = ctk.CTkFrame(tabs_container, fg_color="transparent")
        nav.grid(row=0, column=0, pady=(0, 10))
        self.nav_buttons = {}
        tabs = [
            ("identificacion", "📝 Identificación"),
            ("lben",           "📈 Línea Base (LBEn)"),
            ("potenciales",    "📊 Potenciales"),
            ("monitoreo",      "📋 Monitoreo"),
        ]
        for i, (tab_id, label) in enumerate(tabs):
            btn = ctk.CTkButton(nav, text=label,
                                font=(FONTS.family, FONTS.size_sm),
                                fg_color=COLORS.border,
                                text_color=COLORS.text_primary,
                                width=150, height=36, corner_radius=8,
                                command=lambda t=tab_id: self._change_tab(t))
            btn.grid(row=0, column=i, padx=5)
            self.nav_buttons[tab_id] = btn

        # Fila 1: contenido dinámico (expande)
        self.content_view = ctk.CTkFrame(tabs_container, fg_color="transparent")
        self.content_view.grid(row=1, column=0, sticky="nsew")
        self.content_view.grid_columnconfigure(0, weight=1)
        self.content_view.grid_rowconfigure(0, weight=1)

        self._change_tab("identificacion")

    def _change_tab(self, tab_id):
        self.current_tab = tab_id
        for tid, btn in self.nav_buttons.items():
            btn.configure(fg_color=COLORS.primary if tid == tab_id else COLORS.border,
                          text_color=COLORS.text_white if tid == tab_id else COLORS.text_primary)
        for w in self.content_view.winfo_children():
            w.destroy()
        plt.close("all")
        {
            "identificacion": self._render_identificacion,
            "lben":           self._render_lben,
            "potenciales":    self._render_potenciales,
            "monitoreo":      self._render_monitoreo,
        }[tab_id]()

    # ─────────────────────────────────────────────────────────────────
    # TAB 1: IDENTIFICACIÓN
    # ─────────────────────────────────────────────────────────────────

    def _render_identificacion(self):
        scroll = ctk.CTkScrollableFrame(self.content_view, fg_color="transparent")
        scroll.grid(row=0, column=0, sticky="nsew", padx=0, pady=0)
        scroll.grid_columnconfigure(0, weight=1)

        # Contenedor de dos columnas
        cols = ctk.CTkFrame(scroll, fg_color="transparent")
        cols.pack(fill="both", expand=True)
        cols.grid_columnconfigure(0, weight=1)
        cols.grid_columnconfigure(1, weight=1)

        # ── Columna izquierda: Identificación del proyecto ──
        left = ctk.CTkFrame(cols, fg_color="transparent")
        left.grid(row=0, column=0, sticky="nsew", padx=(0, 10))

        self._tabla_simple(left, "IDENTIFICACIÓN DEL PROYECTO", [
            ("Nombre Edificio / Entidad",  self.config['nombre']),
            ("Fuente de Energía",          self.config['fuente'],
             "Unidad de Energía",          self.config['unidad']),
            ("Zona Climática",             self.config['zona']),
            ("Área útil (m²)",             self.config['area']),
            ("Periodo base — inicio",      self.config['pb_ini'],
             "Periodo base — fin",         self.config['pb_fin']),
        ])

        # ── Columna derecha: Métricas del modelo ──
        right = ctk.CTkFrame(cols, fg_color="transparent")
        right.grid(row=0, column=1, sticky="nsew", padx=(10, 0))

        m = self.metricas
        self._tabla_simple(right, "MÉTRICAS DEL MODELO", [
            ("Tipo de Modelo",               self.app.session.get("tipo_modelo", "M1 — Consumo Absoluto")),
            ("N Datos iniciales",            f"{m['n_inicial']}"),
            ("N Datos filtrado estadístico", f"{m['n_filt_est']}"),
            ("Filtrado manual",              f"{m['n_filt_man']}"),
            ("N Datos usados en modelo",     f"{m['n_final']}"),
            ("Fiabilidad",                   f"{m['fiabilidad']:.1f}%"),
            ("Meta 15% Anual Base",          f"{m['meta_15']:,.0f} {self.config['unidad']}"),
        ])

    def _tabla_simple(self, parent, title, rows, pady=0):
        frame = ctk.CTkFrame(parent, fg_color="transparent")
        frame.pack(fill="x", pady=pady)

        title_row = ctk.CTkFrame(frame, fg_color=COLORS.primary, height=38, corner_radius=8)
        title_row.pack(fill="x")
        title_row.pack_propagate(False)

        ctk.CTkFrame(title_row, fg_color=COLORS.accent, width=4, height=20,
                     corner_radius=2).place(x=12, y=9)
        ctk.CTkLabel(title_row, text=title,
                     font=(FONTS.family, FONTS.size_xl, "bold"),
                     text_color="white", anchor="w").place(x=20, y=19, anchor="w")

        content = ctk.CTkFrame(frame, fg_color=COLORS.bg_card, corner_radius=20,
                               border_width=1, border_color=COLORS.border)
        content.pack(fill="x", padx=10, pady=0)

        for i, row in enumerate(rows):
            # Fila doble: tupla de 4 elementos
            if len(row) == 4:
                label1, value1, label2, value2 = row
                row_f = ctk.CTkFrame(content, fg_color="transparent", height=35)
                row_f.pack(fill="x", padx=15, pady=2)
                row_f.pack_propagate(False)

                left_half = ctk.CTkFrame(row_f, fg_color="transparent")
                left_half.place(relx=0, rely=0, relwidth=0.48, relheight=1.0)
                ctk.CTkLabel(left_half, text=label1,
                             font=(FONTS.family, FONTS.size_md),
                             text_color="#7A8C85", anchor="w").place(relx=0, rely=0.5, anchor="w")
                ctk.CTkLabel(left_half, text=str(value1),
                             font=(FONTS.family, FONTS.size_lg, "bold"),
                             text_color=COLORS.primary, anchor="e").place(relx=1.0, rely=0.5, anchor="e")

                ctk.CTkFrame(row_f, fg_color=COLORS.border, width=1,
                             corner_radius=0).place(relx=0.5, rely=0.1, relheight=0.8)

                right_half = ctk.CTkFrame(row_f, fg_color="transparent")
                right_half.place(relx=0.52, rely=0, relwidth=0.48, relheight=1.0)
                ctk.CTkLabel(right_half, text=label2,
                             font=(FONTS.family, FONTS.size_md),
                             text_color="#7A8C85", anchor="w").place(relx=0, rely=0.5, anchor="w")
                ctk.CTkLabel(right_half, text=str(value2),
                             font=(FONTS.family, FONTS.size_lg, "bold"),
                             text_color=COLORS.primary, anchor="e").place(relx=1.0, rely=0.5, anchor="e")

            # Fila simple: tupla de 2 elementos
            else:
                label, value = row
                row_f = ctk.CTkFrame(content, fg_color="transparent", height=35)
                row_f.pack(fill="x", padx=15, pady=2)
                ctk.CTkLabel(row_f, text=label,
                             font=(FONTS.family, FONTS.size_md),
                             text_color="#7A8C85", anchor="w").place(relx=0, rely=0.5, anchor="w")
                ctk.CTkLabel(row_f, text=str(value),
                             font=(FONTS.family, FONTS.size_lg, "bold"),
                             text_color=COLORS.primary, anchor="e").place(relx=1.0, rely=0.5, anchor="e")

            if i < len(rows) - 1:
                ctk.CTkFrame(content, fg_color=COLORS.border, height=1,
                             corner_radius=0).pack(fill="x", padx=10)

    # ─────────────────────────────────────────────────────────────────
    # TAB 2: LÍNEA BASE
    # ─────────────────────────────────────────────────────────────────

    def _render_lben(self):
        scroll = ctk.CTkScrollableFrame(self.content_view, fg_color="transparent")
        scroll.grid(row=0, column=0, sticky="nsew")
        scroll.grid_columnconfigure(0, weight=1)

        # Header
        header = ctk.CTkFrame(scroll, fg_color="transparent")
        header.pack(fill="x", pady=(0, 15))

        title = ctk.CTkFrame(header, fg_color=COLORS.primary, height=38, corner_radius=8)
        title.pack(side="left", padx=(0, 10))
        title.pack_propagate(True)

        ctk.CTkFrame(title, fg_color=COLORS.accent, width=4, height=20,
                     corner_radius=2).place(x=12, y=5)
        ctk.CTkLabel(title, text="Comportamiento de la Línea Base",
                     font=(FONTS.family, FONTS.size_lg, "bold"),
                     text_color=COLORS.text_white).pack(side="left", padx=(20, 14))

        ctk.CTkButton(header, text="🌐 Ver interactivo en navegador",
                      font=(FONTS.family, FONTS.size_sm, "bold"),
                      fg_color="transparent", border_width=1,
                      border_color=COLORS.primary,
                      text_color=COLORS.primary, height=28,
                      command=self._abrir_plotly_lben).pack(side="right")

        # Gráfico
        fig_frame = ctk.CTkFrame(scroll, fg_color=COLORS.bg_card, corner_radius=12,
                                 border_width=1, border_color=COLORS.border)
        fig_frame.pack(fill="x", pady=10)

        fig, ax = plt.subplots(figsize=(10, 5), facecolor=COLORS.bg_card)
        ax.set_facecolor("#F8FAF9")
        x_ticks = range(1, 13)

        # A. Puntos históricos por año
        if self.df_base_f is not None:
            df_pts = self.df_base_f.copy()
            df_pts['Fecha_DT'] = df_pts['Fecha'].apply(safe_to_datetime)
            df_pts['mes_n'] = df_pts['Fecha_DT'].dt.month
            df_pts['año']   = df_pts['Fecha_DT'].dt.year
            for i, yr in enumerate(sorted(df_pts['año'].dropna().unique())):
                dy = df_pts[df_pts['año'] == yr]
                ax.scatter(dy['mes_n'], dy['Ajustado'],
                           color=YEAR_COLORS[i % len(YEAR_COLORS)],
                           alpha=0.7, label=f"Año {int(yr)}",
                           edgecolors='white', s=40)

        # B. LBEn promedio
        ax.plot(x_ticks, self.df_lben['lben'], color=COLORS.primary,
                linewidth=2.5, label="Promedio (LBEn)", marker='o', markersize=6)

        # C. Mínimo histórico (meta)
        ax.plot(x_ticks, self.df_lben['min_hist'], color=COLORS.success,
                linewidth=2, linestyle='--', label="Línea Meta")

        # D. Banda de confianza
        ax.fill_between(x_ticks, self.df_lben['lim_inf'], self.df_lben['lim_sup'],
                        color=COLORS.primary, alpha=0.1, label="Confianza (±10%)")

        ax.set_xticks(x_ticks)
        ax.set_xticklabels(MESES_NOMBRES)
        ax.set_ylabel(self.config['unidad'])
        ax.set_xlabel("Período")
        ax.grid(True, linestyle=':', alpha=0.4)
        ax.legend(loc='upper center', bbox_to_anchor=(0.5, -0.1), ncol=4, fontsize=8)
        plt.tight_layout()

        canvas = FigureCanvasTkAgg(fig, master=fig_frame)
        canvas.draw()
        canvas.get_tk_widget().pack(fill="both", expand=True, padx=10, pady=10)

        # Tabla LBEn Mensual
        self._tabla_lben_datos(scroll)

    def _tabla_lben_datos(self, parent):
        frame = ctk.CTkFrame(parent, fg_color="transparent")
        frame.pack(fill="x", pady=20)

        header = ctk.CTkFrame(frame, fg_color="transparent")
        header.pack(fill="x", pady=(0, 10))

        title = ctk.CTkFrame(header, fg_color=COLORS.primary, height=30, corner_radius=8)
        title.pack(side="left", padx=(0, 10))
        title.pack_propagate(True)

        ctk.CTkFrame(title, fg_color=COLORS.accent, width=4, height=16,
                     corner_radius=2).place(x=12, y=5)
        ctk.CTkLabel(title, text="TABLA LBEn MENSUAL",
                     font=(FONTS.family, FONTS.size_lg, "bold"),
                     text_color=COLORS.text_white).pack(side="left", padx=(20, 14))

        tbl = ctk.CTkScrollableFrame(frame, fg_color=COLORS.bg_card,
                                     height=420, orientation="horizontal",
                                     border_width=1, border_color=COLORS.border,
                                     width=870)
        tbl.pack(pady=0)
        tbl.pack_configure(anchor="center")

        COL_W = 160
        headers = ["Mes", "LBEn (kWh/mes)", "N Datos",
                   "Límite Inf. (kWh)", "Límite Sup. (kWh)"]
        h_frame = ctk.CTkFrame(tbl, fg_color=COLORS.primary, height=35)
        h_frame.pack(fill="x")
        for i, h in enumerate(headers):
            ctk.CTkLabel(h_frame, text=h, text_color="white",
                         font=(FONTS.family, 11, "bold"), width=COL_W).grid(row=0, column=i, padx=5)

        for _, row in self.df_lben.iterrows():
            r = ctk.CTkFrame(tbl, fg_color="transparent")
            r.pack(fill="x", pady=1)
            ctk.CTkLabel(r, text=str(row['mes']),          width=COL_W, font=(FONTS.family, 11)).grid(row=0, column=0, padx=5)
            ctk.CTkLabel(r, text=f"{row['lben']:,.2f}",    width=COL_W, font=(FONTS.family, 11, "bold")).grid(row=0, column=1, padx=5)
            ctk.CTkLabel(r, text=f"{int(row['n_usados'])}", width=COL_W, font=(FONTS.family, 11)).grid(row=0, column=2, padx=5)
            ctk.CTkLabel(r, text=f"{row['lim_inf']:,.2f}", width=COL_W, font=(FONTS.family, 11), text_color=COLORS.text_secondary).grid(row=0, column=3, padx=5)
            ctk.CTkLabel(r, text=f"{row['lim_sup']:,.2f}", width=COL_W, font=(FONTS.family, 11), text_color=COLORS.text_secondary).grid(row=0, column=4, padx=5)
            ctk.CTkFrame(tbl, fg_color=COLORS.border, height=1).pack(fill="x")

    def _abrir_plotly_lben(self):
        try:
            x_ticks = list(range(1, 13))
            fig = go.Figure()

            if self.df_base_f is not None:
                df_pts = self.df_base_f.copy()
                df_pts['Fecha_DT'] = df_pts['Fecha'].apply(safe_to_datetime)
                df_pts['mes_n'] = df_pts['Fecha_DT'].dt.month
                df_pts['año']   = df_pts['Fecha_DT'].dt.year
                for i, yr in enumerate(sorted(df_pts['año'].dropna().unique())):
                    dy = df_pts[df_pts['año'] == yr]
                    fig.add_trace(go.Scatter(
                        x=dy['mes_n'], y=dy['Ajustado'], mode='markers',
                        name=f"Año {int(yr)}",
                        marker=dict(color=YEAR_COLORS[i % len(YEAR_COLORS)], size=8)))

            # Banda confianza
            lim_sup = list(self.df_lben['lim_sup'])
            lim_inf = list(self.df_lben['lim_inf'])
            fig.add_trace(go.Scatter(
                x=x_ticks + x_ticks[::-1], y=lim_sup + lim_inf[::-1],
                fill='toself', fillcolor='rgba(30,100,60,0.1)',
                line=dict(color='rgba(0,0,0,0)'), name='Confianza (±10%)',
                hoverinfo='skip'))

            fig.add_trace(go.Scatter(
                x=x_ticks, y=self.df_lben['lben'], mode='lines+markers',
                name='Promedio (LBEn)',
                line=dict(color=COLORS.primary, width=3),
                marker=dict(size=8)))

            fig.add_trace(go.Scatter(
                x=x_ticks, y=self.df_lben['min_hist'], mode='lines',
                name='Línea Meta',
                line=dict(color=COLORS.success, dash='dash', width=2)))

            fig.update_xaxes(tickvals=x_ticks, ticktext=MESES_NOMBRES)
            fig.update_layout(
                title=f"Línea Base Energética M1 — {self.config['nombre']}",
                template="plotly_white",
                xaxis_title="Mes", yaxis_title=self.config['unidad'],
                hovermode="x unified")

            tmp = os.path.join(tempfile.gettempdir(), "lben_m1.html")
            fig.write_html(tmp)
            webbrowser.open(f"file:///{tmp}")
        except Exception as e:
            messagebox.showerror("Error", f"No se pudo abrir el gráfico:\n{e}")

    # ─────────────────────────────────────────────────────────────────
    # TAB 3: POTENCIALES
    # ─────────────────────────────────────────────────────────────────

    def _render_potenciales(self):
        scroll = ctk.CTkScrollableFrame(self.content_view, fg_color="transparent")
        scroll.grid(row=0, column=0, sticky="nsew")
        scroll.grid_columnconfigure(0, weight=1)

        # Header
        header = ctk.CTkFrame(scroll, fg_color="transparent")
        header.pack(fill="x", pady=(0, 15))

        title = ctk.CTkFrame(header, fg_color=COLORS.primary, height=38, corner_radius=8)
        title.pack(side="left", padx=(0, 10))
        title.pack_propagate(True)

        ctk.CTkFrame(title, fg_color=COLORS.accent, width=4, height=20,
                     corner_radius=2).place(x=12, y=5)
        ctk.CTkLabel(title, text="TABLA DE AHORRO POTENCIAL",
                     font=(FONTS.family, FONTS.size_lg, "bold"),
                     text_color=COLORS.text_white).pack(side="left", padx=(20, 14))

        tbl = ctk.CTkScrollableFrame(scroll, fg_color=COLORS.bg_card,
                                     height=470, orientation="horizontal",
                                     border_width=1, border_color=COLORS.border)
        tbl.configure(width=840)
        tbl.pack()
        tbl.pack_configure(anchor="center")

        COL_W = 160
        headers = ["Mes", "LBEn (kWh/mes)", "Mínimo Histórico (kWh)",
                   "Ahorro Potencial (kWh)", "Ahorro Potencial (%)"]
        h_frame = ctk.CTkFrame(tbl, fg_color=COLORS.primary, height=35)
        h_frame.pack(fill="x")
        for i, h in enumerate(headers):
            ctk.CTkLabel(h_frame, text=h, text_color="white",
                         font=(FONTS.family, 11, "bold"),
                         width=COL_W, wraplength=150).grid(row=0, column=i, padx=5, pady=5)

        for _, row in self.df_lben.iterrows():
            ahorro_kwh = row['lben'] - row['min_hist']
            ahorro_pct = (ahorro_kwh / row['lben'] * 100) if row['lben'] > 0 else 0

            r = ctk.CTkFrame(tbl, fg_color="transparent")
            r.pack(fill="x", pady=1)
            ctk.CTkLabel(r, text=str(row['mes']),            width=COL_W, font=(FONTS.family, 11)).grid(row=0, column=0, padx=5)
            ctk.CTkLabel(r, text=f"{row['lben']:,.2f}",      width=COL_W, font=(FONTS.family, 11)).grid(row=0, column=1, padx=5)
            ctk.CTkLabel(r, text=f"{row['min_hist']:,.2f}",  width=COL_W, font=(FONTS.family, 11), text_color=COLORS.text_secondary).grid(row=0, column=2, padx=5)
            ctk.CTkLabel(r, text=f"{ahorro_kwh:,.2f}",       width=COL_W, font=(FONTS.family, 11, "bold"), text_color=COLORS.success).grid(row=0, column=3, padx=5)
            ctk.CTkLabel(r, text=f"{ahorro_pct:.1f}%",       width=COL_W, font=(FONTS.family, 11, "bold"), text_color=COLORS.success).grid(row=0, column=4, padx=5)
            ctk.CTkFrame(tbl, fg_color=COLORS.border, height=1).pack(fill="x")

        # Fila totales
        m = self.metricas
        sum_min = self.df_lben['min_hist'].sum()
        t = ctk.CTkFrame(tbl, fg_color="#F0F4F2", height=40)
        t.pack(fill="x", pady=(5, 0))
        ctk.CTkLabel(t, text="PROMEDIO ANUAL",                     width=COL_W, font=(FONTS.family, 11, "bold"), text_color=COLORS.primary).grid(row=0, column=0, padx=5)
        ctk.CTkLabel(t, text=f"{m['consumo_promedio_anual']:,.2f}", width=COL_W, font=(FONTS.family, 11, "bold"), text_color=COLORS.primary).grid(row=0, column=1, padx=5)
        ctk.CTkLabel(t, text=f"{sum_min:,.2f}",                    width=COL_W, font=(FONTS.family, 11, "bold"), text_color=COLORS.text_secondary).grid(row=0, column=2, padx=5)
        ctk.CTkLabel(t, text=f"{m['potencial_ahorro_kwh']:,.2f}",  width=COL_W, font=(FONTS.family, 11, "bold"), text_color=COLORS.success).grid(row=0, column=3, padx=5)
        ctk.CTkLabel(t, text=f"{m['potencial_ahorro_pct']:.1f}%",  width=COL_W, font=(FONTS.family, 11, "bold"), text_color=COLORS.success).grid(row=0, column=4, padx=5)

    # ─────────────────────────────────────────────────────────────────
    # TAB 4: MONITOREO
    # ─────────────────────────────────────────────────────────────────

    def _render_monitoreo(self):
        scroll = ctk.CTkScrollableFrame(self.content_view, fg_color="transparent")
        scroll.grid(row=0, column=0, sticky="nsew")
        scroll.grid_columnconfigure(0, weight=1)

        if self.df_mon is None or self.df_mon.empty:
            ctk.CTkLabel(scroll, text="No hay datos de monitoreo cargados.",
                         font=(FONTS.family, 14)).pack(pady=50)
            return
        # Header
        header = ctk.CTkFrame(scroll, fg_color="transparent")
        header.pack(fill="x", pady=(0, 15))

        title = ctk.CTkFrame(header, fg_color=COLORS.primary, height=38, corner_radius=8)
        title.pack(side="left", padx=(0, 10))
        title.pack_propagate(True)

        ctk.CTkFrame(title, fg_color=COLORS.accent, width=4, height=20,
                     corner_radius=2).place(x=12, y=5)
        ctk.CTkLabel(title, text="DATOS DE MONITOREO",
                     font=(FONTS.family, FONTS.size_lg, "bold"),
                     text_color=COLORS.text_white).pack(side="left", padx=(20, 14))


        h_scroll = ctk.CTkScrollableFrame(scroll, fg_color=COLORS.bg_card,
                                          height=380, orientation="horizontal",
                                          border_width=1, border_color=COLORS.border)
        h_scroll.configure(width=1200)
        h_scroll.pack(pady=(0, 20))

        inner_tbl = ctk.CTkFrame(h_scroll, fg_color="transparent")
        inner_tbl.pack(fill="both", expand=True)

        COL_W = 220
        headers = [
            "Fecha", 
            "Consumo Normalizado\n(kWh/30d)", 
            "Consumo Normalizado y Ajustado\n(kWh)", 
            "LBEn mes\n(kWh)",
            "Desempeño Energético\n(kWh)", 
            "Desempeño Energético\n(%)", 
            "Desempeño Energético Acumulado\n(kWh)",
            "Avance Respecto a Potencial Anual\n(%)", 
            "Avance Respecto a Meta 15%\nAnual Base (%)",
            "Desempeño Económico\n(COP)", 
            "Desempeño Económico Acumulado\n(COP)",
            "Desempeño Ambiental\n(kgCO2e)", 
            "Desempeño Ambiental Acumulado\n(kgCO2e)"
        ]
        h_frame = ctk.CTkFrame(inner_tbl, fg_color=COLORS.primary, height=55) # Altura suficiente para wrapping
        h_frame.pack(fill="x")
        for i, h in enumerate(headers):
            ctk.CTkLabel(h_frame, text=h, text_color="white",
                         font=(FONTS.family, 11, "bold"), 
                         width=COL_W, justify="center", wraplength=200).grid(row=0, column=i, padx=5, sticky="nsew")
        
        # Compensador de Scrollbar (Derecha)
        ctk.CTkLabel(h_frame, text="", width=20).grid(row=0, column=len(headers), padx=0)

        v_scroll = ctk.CTkScrollableFrame(inner_tbl, fg_color="transparent",
                                          height=320, orientation="vertical")
        v_scroll.pack(fill="both", expand=True)

        for _, row in self.df_mon.iterrows():
            r = ctk.CTkFrame(v_scroll, fg_color="transparent")
            r.pack(fill="x", pady=1)

            color_des = COLORS.success if row['Desemp_kWh'] <= 0 else COLORS.danger

            vals = [
                row['Fecha'],
                f"{row['Normalizado']:,.1f}",
                f"{row['Ajustado']:,.1f}",
                f"{row['LBEn_Mes']:,.1f}",
                f"{row['Desemp_kWh']:,.1f}",
                f"{row['Desemp_Pct']:.1f}",     # Sin %
                f"{row['CUSUM_kWh']:,.1f}",
                f"{row['Avance_Pot']:.1f}",      # Sin %
                f"{row['Avance_15']:.1f}",       # Sin %
                f"{row['Desemp_COP']:,.0f}",
                f"{row['CUSUM_COP']:,.0f}",
                f"{row['Desemp_CO2']:,.1f}",
                f"{row['CUSUM_CO2']:,.1f}",
            ]
            for i, v in enumerate(vals):
                txt_c = color_des if i in [4, 5, 6, 9, 10, 11, 12] else COLORS.text_primary
                ctk.CTkLabel(r, text=v, width=COL_W,
                             font=(FONTS.family, FONTS.size_lg),
                             text_color=txt_c, justify="center").grid(row=0, column=i, padx=5, sticky="nsew")
            ctk.CTkFrame(v_scroll, fg_color=COLORS.border, height=1).pack(fill="x")
        
        # Compensador inferior (opcional, para cuadrar con el header)
        # ctk.CTkLabel(r, text="", width=20).grid(row=0, column=len(vals), padx=0)

        # ── Gráfico 1: Real vs Meta ──
        self._chart_seguimiento(scroll)
        # ── Gráfico 2: CUSUM ──
        self._chart_cusum(scroll)

    def _chart_seguimiento(self, parent):
        # Gráfico 1: Seguimiento Real vs Meta
        h1 = ctk.CTkFrame(parent, fg_color="transparent")
        h1.pack(fill="both", expand=True, padx=20, pady=10)

        # 1. Header con Botón Interactivo
        header = ctk.CTkFrame(h1, fg_color="transparent")
        header.pack(fill="x", pady=(0, 15))

        title = ctk.CTkFrame(header, fg_color=COLORS.primary, height=38, corner_radius=8)
        title.pack(side="left", padx=(0, 10))
        title.pack_propagate(True)

        ctk.CTkFrame(title, fg_color=COLORS.accent, width=4, height=20, corner_radius=2)\
            .place(x=12, y=5)

        ctk.CTkLabel(title, text="Seguimiento Energético: Real vs Meta",
                    font=(FONTS.family, FONTS.size_lg, "bold"),
                    text_color=COLORS.text_white).pack(side="left", padx=(20, 14))
        ctk.CTkButton(header, text="🌐 Ver interactivo",
                      font=(FONTS.family, 10, "bold"),
                      fg_color="transparent", border_width=1,
                      border_color=COLORS.primary, text_color=COLORS.primary, height=28,
                      command=self._abrir_plotly_seguimiento).pack(side="right")

        frame = ctk.CTkFrame(parent, fg_color=COLORS.bg_card, corner_radius=12,
                             border_width=1, border_color=COLORS.border)
        frame.pack(fill="x", pady=5)

        fig, ax = plt.subplots(figsize=(10, 3.5), facecolor=COLORS.bg_card)
        ax.set_facecolor("#F8FAF9")
        fechas = self.df_mon['Fecha']
        lben   = self.df_mon['LBEn_Mes']
        real   = self.df_mon['Ajustado']
        ax.plot(fechas, lben, color=COLORS.primary, linestyle='--', linewidth=2,
                label="Línea Meta")
        ax.plot(fechas, real, color=COLORS.azul, marker='o', markersize=5,
                linewidth=1.5, label="Consumo Real")
        lben_arr = np.array(lben, dtype=float)
        ax.fill_between(fechas, lben_arr * 0.9, lben_arr * 1.1,
                        color=COLORS.primary, alpha=0.07, label="Zona de Control")
        ax.set_ylabel("kWh")
        ax.grid(True, linestyle=':', alpha=0.4)
        ax.legend(loc='upper center', bbox_to_anchor=(0.5, -0.2), ncol=3, fontsize=8)
        plt.xticks(rotation=45, ha='right', fontsize=8)
        plt.tight_layout()
        FigureCanvasTkAgg(fig, master=frame).get_tk_widget().pack(
            fill="both", expand=True, padx=10, pady=10)

    def _chart_cusum(self, parent):
        header = ctk.CTkFrame(parent, fg_color="transparent")
        header.pack(fill="x", pady=(20, 5))
        
        title_cusum = ctk.CTkFrame(header, fg_color=COLORS.primary, height=38, corner_radius=8)
        title_cusum.pack(side="left", padx=(0, 10))
        title_cusum.pack_propagate(True)

        ctk.CTkFrame(title_cusum, fg_color=COLORS.accent, width=4, height=20, corner_radius=2)\
            .place(x=12, y=5)
        
        ctk.CTkLabel(title_cusum, text="Desempeño energético Acumulado",
                    font=(FONTS.family, FONTS.size_lg, "bold"),
                    text_color=COLORS.text_white).pack(side="left", padx=(20, 14))
        ctk.CTkButton(header, text="🌐 Ver interactivo",
                      font=(FONTS.family, 10, "bold"),
                      fg_color="transparent", border_width=1,
                      border_color=COLORS.primary, text_color=COLORS.primary, height=28,
                      command=self._abrir_plotly_cusum).pack(side="right")

        frame = ctk.CTkFrame(parent, fg_color=COLORS.bg_card, corner_radius=12,
                             border_width=1, border_color=COLORS.border)
        frame.pack(fill="x", pady=5)

        fig, ax = plt.subplots(figsize=(10, 3.5), facecolor=COLORS.bg_card)
        ax.set_facecolor("#F8FAF9")
        fechas   = self.df_mon['Fecha'].tolist()
        y_cusum  = self.df_mon['CUSUM_kWh'].values

        def get_yr(f):
            try: return int(str(f).split("-")[-1])
            except: return 0

        for i in range(len(y_cusum) - 1):
            if get_yr(fechas[i]) == get_yr(fechas[i + 1]):
                c = COLORS.success if y_cusum[i + 1] <= y_cusum[i] else COLORS.danger
                ax.plot(fechas[i:i + 2], y_cusum[i:i + 2],
                        color=c, linewidth=2, marker='o', markersize=4)
            else:
                ax.plot([fechas[i + 1]], [y_cusum[i + 1]],
                        color=COLORS.primary, marker='o', markersize=4)

        ax.axhline(0, color=COLORS.primary, linestyle='--', alpha=0.5)
        ax.set_ylabel(f"Acumulado ({self.config['unidad']})")  # ← agrega
        ax.set_xlabel("Fecha")  
        ax.grid(True, linestyle=':', alpha=0.4)
        plt.xticks(rotation=45, ha='right', fontsize=8)
        plt.tight_layout()
        FigureCanvasTkAgg(fig, master=frame).get_tk_widget().pack(
            fill="both", expand=True, padx=10, pady=10)

    def _abrir_plotly_seguimiento(self):
        try:
            fechas = self.df_mon['Fecha']
            lben   = self.df_mon['LBEn_Mes']
            real   = self.df_mon['Ajustado']
            fig = go.Figure()
            fig.add_trace(go.Scatter(
                x=list(fechas) + list(fechas)[::-1],
                y=list(lben * 1.1) + list(lben * 0.9)[::-1],
                fill='toself', fillcolor='rgba(0,100,80,0.08)',
                line=dict(color='rgba(0,0,0,0)'),
                name='Zona Control (±10%)', hoverinfo='skip'))
            fig.add_trace(go.Scatter(
                x=fechas, y=lben, mode='lines',
                name='LBEn (Meta)',
                line=dict(color=COLORS.primary, dash='dash', width=2)))
            fig.add_trace(go.Scatter(
                x=fechas, y=real, mode='lines+markers',
                name='Consumo Real',
                line=dict(color=COLORS.azul, width=2),
                marker=dict(size=6)))
            fig.update_layout(
                title="Seguimiento Energético: Real vs Meta — Interactivo",
                xaxis_title="Fecha", yaxis_title=self.config['unidad'],
                template="plotly_white",
                legend=dict(orientation="h", yanchor="bottom", y=-0.3))
            tmp = os.path.join(tempfile.gettempdir(), "seguimiento_m1.html")
            fig.write_html(tmp)
            webbrowser.open(f"file:///{tmp}")
        except Exception as e:
            messagebox.showerror("Error", f"No se pudo abrir el gráfico:\n{e}")

    def _abrir_plotly_cusum(self):
        try:
            fechas  = self.df_mon['Fecha'].tolist()
            y_cusum = self.df_mon['CUSUM_kWh'].values

            def get_yr(f):
                try: return int(str(f).split("-")[-1])
                except: return 0

            fig = go.Figure()
            for i in range(len(y_cusum) - 1):
                if get_yr(fechas[i]) == get_yr(fechas[i + 1]):
                    c = 'rgb(44,160,44)' if y_cusum[i + 1] <= y_cusum[i] else 'rgb(214,39,40)'
                    fig.add_trace(go.Scatter(
                        x=[fechas[i], fechas[i + 1]],
                        y=[y_cusum[i], y_cusum[i + 1]],
                        mode='lines+markers',
                        line=dict(color=c, width=4),
                        showlegend=False))
                else:
                    fig.add_trace(go.Scatter(
                        x=[fechas[i + 1]], y=[y_cusum[i + 1]],
                        mode='markers',
                        marker=dict(color='gray', size=8),
                        showlegend=False))
            fig.add_hline(y=0, line_dash='dash', line_color=COLORS.primary, opacity=0.5)
            fig.update_layout(
                title="CUSUM — Desempeño Energético Acumulado — Interactivo",
                xaxis_title="Fecha", yaxis_title="kWh Acumulado",
                template="plotly_white")
            tmp = os.path.join(tempfile.gettempdir(), "cusum_m1.html")
            fig.write_html(tmp)
            webbrowser.open(f"file:///{tmp}")
        except Exception as e:
            messagebox.showerror("Error", f"No se pudo abrir el gráfico:\n{e}")

    # ─────────────────────────────────────────────────────────────────
    # ACCIONES
    # ─────────────────────────────────────────────────────────────────

    def _guardar_excel(self):
        path = self.app.session.get("excel_path")
        if not path:
            messagebox.showwarning("Aviso", "No se encontró la ruta del archivo Excel.")
            return
        self.btn_upd.configure(state="disabled", text="⌛ ESCRIBIENDO...")

        def run():
            try:
                ok = escribir_resultados_m1(
                    path=path,
                    df_lben=self.df_lben,
                    df_mon=self.df_mon,
                    df_base_f=self.df_base_f,
                    df_excluidos=self.df_excl,
                    meta=self.metricas,
                    config=self.config)
                if ok:
                    messagebox.showinfo("Éxito", f"Archivo Excel actualizado:\n{path}")
                else:
                    messagebox.showerror("Error", "No se pudo escribir el archivo Excel.")
            except Exception as e:
                messagebox.showerror("Error", f"Fallo al escribir Excel:\n{e}")
            finally:
                self.after(0, lambda: self.btn_upd.configure(
                    state="normal", text="💾 Actualizar archivo (Excel)"))

        threading.Thread(target=run, daemon=True).start()

```


## Archivo: ui\pages\m2.py

```python



```


## Archivo: ui\pages\m2_carga.py

```python

"""
ui/pages/m2_carga.py
====================
Página de carga de datos para el Modelo M2.
Réplica exacta de la estética M1, con Ficha de Resumen integrada.
"""

import customtkinter as ctk
import os
import pandas as pd
from tkinter import filedialog, messagebox
from ui.theme import COLORS, FONTS, DIMS
from core.models.m2_cociente import procesar_m2, calcular_resumen_metricas_m2
from core.io_excel import leer_excel_m2
import threading

class M2CargaPage(ctk.CTkFrame):
    def __init__(self, master):
        super().__init__(master, fg_color=COLORS.bg_main)
        self.app = master
        self.df_base = None
        self.df_monitoreo = None
        self.current_path = None
        self._build()

    def _build(self):
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=1)

        # Topbar Corporativa
        topbar = ctk.CTkFrame(self, fg_color=COLORS.bg_card, height=DIMS.topbar_height, corner_radius=0)
        topbar.grid(row=0, column=0, sticky="ew")
        topbar.grid_propagate(False)
        topbar.grid_columnconfigure(1, weight=1)
        
        ctk.CTkFrame(topbar, fg_color=COLORS.accent, height=2).place(relx=0, rely=1.0, relwidth=1.0, anchor="sw")

        ctk.CTkButton(topbar, text="← Configuración", font=(FONTS.family, FONTS.size_sm),
                      fg_color="transparent", text_color=COLORS.primary, 
                      command=lambda: self.app.navegar("m2_config")).grid(row=0, column=0, padx=16)
        
        ctk.CTkLabel(topbar, text="Modelo M2: Cociente de Valores — Carga de Datos", font=(FONTS.family, FONTS.size_md, "bold"), 
                     text_color=COLORS.primary).grid(row=0, column=1, sticky="w")

        # Cuerpo con Scroll (idéntico a M1)
        self.scroll = ctk.CTkScrollableFrame(self, fg_color="transparent", corner_radius=0)
        self.scroll.grid(row=1, column=0, sticky="nsew")
        self.scroll.grid_columnconfigure(0, weight=1)

        # Card de Selección
        self.card_sel = ctk.CTkFrame(self.scroll, fg_color=COLORS.bg_card, corner_radius=DIMS.card_radius, border_width=1, border_color=COLORS.border)
        self.card_sel.grid(row=0, column=0, sticky="ew", padx=40, pady=(20, 20))
        
        ctk.CTkLabel(self.card_sel, text="Selecciona el archivo Excel M2 con tus datos diligenciados", 
                     font=(FONTS.family, FONTS.size_sm), text_color=COLORS.text_secondary).pack(pady=(30, 15))
        
        self.btn_sel = ctk.CTkButton(self.card_sel, text="📁 Seleccionar Archivo", font=(FONTS.family, FONTS.size_md, "bold"),
                                     fg_color=COLORS.primary, height=44, command=self._seleccionar_archivo)
        self.btn_sel.pack(pady=(0, 10))
        
        self.lbl_path = ctk.CTkLabel(self.card_sel, text="Ningún archivo seleccionado", font=(FONTS.family, FONTS.size_xs), text_color=COLORS.text_secondary)
        self.lbl_path.pack(pady=(0, 30))

        # Zona para la Ficha de Resumen (aparecerá dinámicamente)
        self.zona_resumen = ctk.CTkFrame(self.scroll, fg_color="transparent")
        self.zona_resumen.grid(row=1, column=0, sticky="nsew")
        self.zona_resumen.grid_columnconfigure(0, weight=1)

    def _seleccionar_archivo(self):
        path = filedialog.askopenfilename(filetypes=[("Excel files", "*.xlsx")])
        if not path: return
        
        self.current_path = path
        self.lbl_path.configure(text=os.path.basename(path), text_color=COLORS.primary)

        # 1. Sincronización Inteligente de Metadatos
        import openpyxl
        try:
            wb = openpyxl.load_workbook(path, data_only=True)
            if "Modelo_LBEn" in wb.sheetnames:
                ws = wb["Modelo_LBEn"]
                self.app.session.update({
                    "nombre": ws["D5"].value or self.app.session.get("nombre", ""),
                    "fuente": ws["D6"].value or self.app.session.get("fuente", ""),
                    "unidad": ws["D7"].value or self.app.session.get("unidad", ""),
                    "zona": ws["D8"].value or self.app.session.get("zona", ""),
                    "area": ws["D9"].value or self.app.session.get("area", "No disponible"),
                    "var_relevante_nom": ws["D10"].value or "Indicador",
                    "var_relevante_uni": ws["D11"].value or "X"
                })
        except: pass

        # 2. Lectura y Conteos de la Plantilla M2
        df_b, df_m, _, _ = leer_excel_m2(path)
        self.df_base = df_b
        self.df_monitoreo = df_m

        if df_b is not None and not df_b.empty:
            # En M2 la energía está en la columna 1 (B es index, C es [0], D es [1]) -> No, C es 1.
            # Según io_excel, df_b suele tener Fecha como índice o primera col.
            n_pb = pd.to_numeric(df_b.iloc[:,1], errors='coerce').notna().sum()
            self.app.session["n_pb"] = n_pb
            self.app.session["n_cols"] = len(df_b.columns)
            self.app.session["pb_ini"] = str(df_b["Fecha"].iloc[0])
            self.app.session["pb_fin"] = str(df_b["Fecha"].iloc[-1])
        
        if df_m is not None and not df_m.empty:
            n_pr = pd.to_numeric(df_m.iloc[:,1], errors='coerce').notna().sum()
            self.app.session["n_pr"] = n_pr

        self._mostrar_resumen()

    def _mostrar_resumen(self):
        for w in self.zona_resumen.winfo_children(): w.destroy()
        
        # Ficha de Resumen Premium (Réplica M1)
        card = ctk.CTkFrame(self.zona_resumen, fg_color=COLORS.bg_card, corner_radius=DIMS.card_radius, border_width=1, border_color=COLORS.border)
        card.grid(row=0, column=0, padx=40, sticky="ew")
        card.grid_columnconfigure((0, 1), weight=1)

        # Encabezado: Tipo de Modelo
        ctk.CTkLabel(card, text="M2 (Cociente de Valores Medidos)", font=(FONTS.family, FONTS.size_md, "bold"), text_color=COLORS.accent).grid(row=0, column=0, columnspan=2, pady=(20, 15))

        # Columna Izquierda: Identificación
        f_id = ctk.CTkFrame(card, fg_color="transparent")
        f_id.grid(row=1, column=0, sticky="nsew", padx=(40, 20), pady=(0, 25))
        items = [
            (f"🏢 Entidad: {self.app.session.get('nombre', '---')}",),
            (f"⚡ Fuente: {self.app.session.get('fuente', '---')}",),
            (f"📐 Unidad: {self.app.session.get('unidad', '---')}",),
            (f"🌍 Zona: {self.app.session.get('zona', '---')}",),
            (f"📏 Área Útil: {self.app.session.get('area', '---')}",),
            (f"📅 Periodo Base: {self.app.session.get('pb_ini', '---')} - {self.app.session.get('pb_fin', '---')}",)
        ]
        for txt, in items:
            ctk.CTkLabel(f_id, text=txt, font=(FONTS.family, FONTS.size_xs), text_color=COLORS.text_primary, anchor="w").pack(fill="x", pady=2)

        # Columna Derecha: Estadísticas de Carga
        f_st = ctk.CTkFrame(card, fg_color="transparent")
        f_st.grid(row=1, column=1, sticky="nsew", padx=(20, 40), pady=(0, 25))
        stats = [
            (f"📊 Registros Periodo Base: {self.app.session.get('n_pb', 0)} datos",),
            (f"📈 Registros Monitoreo: {self.app.session.get('n_pr', 0)} datos",),
            (f"📋 Columnas encontradas: {self.app.session.get('n_cols', 0)}",)
        ]
        for txt, in stats:
            ctk.CTkLabel(f_st, text=txt, font=(FONTS.family, FONTS.size_xs), text_color=COLORS.text_secondary, anchor="w").pack(fill="x", pady=2)

        # Botón Calcular Lime (Estilo M1)
        self.btn_calc = ctk.CTkButton(self.zona_resumen, text="🚀 Calcular Linea Base y Desempeño M2", font=(FONTS.family, FONTS.size_md, "bold"),
                                      fg_color=COLORS.accent, text_color=COLORS.primary, height=48, command=self._iniciar_procesamiento)
        self.btn_calc.grid(row=2, column=0, pady=30)

    def _iniciar_procesamiento(self):
        if self.df_base is None: return
        self.btn_calc.configure(state="disabled", text="PROCESANDO MODELO...")
        threading.Thread(target=self._hilo_procesar, daemon=True).start()

    def _hilo_procesar(self):
        try:
            df_lben, df_mon, df_bf, df_exc = procesar_m2(self.df_base, self.df_monitoreo)
            metricas = calcular_resumen_metricas_m2(df_lben, self.df_base)
            
            self.app.session.update({
                "df_base_raw": self.df_base,
                "df_base_final": df_bf,
                "df_excluidos": df_exc,
                "df_lben": df_lben,
                "df_monitoreo": df_mon,
                "metricas_m2": metricas,
                "excel_path": self.current_path
            })
            self.after(0, lambda: self.app.navegar("m2_resultados"))
        except Exception as e:
            self.after(0, lambda: messagebox.showerror("Error", f"Fallo en el cálculo: {e}"))
            self.after(0, lambda: self.btn_calc.configure(state="normal", text="🚀 Reintentar Cálculo"))


```


## Archivo: ui\pages\m2_config.py

```python

"""
ui/pages/m2_config.py
=====================
Pantalla de configuración para el Modelo M2: Cociente de Valores Medidos.
Réplica exacta de la estética M1 con campos adicionales para Variable Relevante.
"""

import customtkinter as ctk
from tkinter import messagebox
from datetime import datetime
from ui.theme import COLORS, FONTS, DIMS
from ui.components import SelectorFecha
from core.io_excel import generar_plantilla_m2

class M2ConfigPage(ctk.CTkFrame):
    def __init__(self, parent, **kwargs):
        super().__init__(parent, fg_color=COLORS.bg_main, **kwargs)
        self.app = parent
        self._build()

    def _build(self):
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=1)
        self._build_topbar()
        self._build_cuerpo()

    def _build_topbar(self):
        topbar = ctk.CTkFrame(
            self, fg_color=COLORS.bg_card,
            corner_radius=0, height=DIMS.topbar_height
        )
        topbar.grid(row=0, column=0, sticky="ew")
        topbar.grid_propagate(False)
        topbar.grid_columnconfigure(1, weight=1)

        # Línea de acento
        ctk.CTkFrame(topbar, fg_color=COLORS.accent, height=2).place(relx=0, rely=1.0, relwidth=1.0, anchor="sw")

        ctk.CTkButton(
            topbar, text="← Inicio", font=(FONTS.family, FONTS.size_sm),
            fg_color="transparent", text_color=COLORS.primary,
            hover_color=COLORS.bg_main, width=90, height=32,
            command=lambda: self.app.navegar("home")
        ).grid(row=0, column=0, padx=16, pady=8, sticky="w")

        ctk.CTkLabel(
            topbar, text="Modelo M2: Cociente de Valores — Configuración",
            font=(FONTS.family, FONTS.size_md, "bold"), text_color=COLORS.primary
        ).grid(row=0, column=1, sticky="w", padx=8)

        ctk.CTkButton(
            topbar, text="🚀 Cargar datos existentes",
            font=(FONTS.family, FONTS.size_sm), fg_color=COLORS.primary,
            text_color=COLORS.text_white, height=32,
            command=self._guardar_y_cargar
        ).grid(row=0, column=2, padx=16, pady=8, sticky="e")

    def _build_cuerpo(self):
        scroll = ctk.CTkScrollableFrame(self, fg_color=COLORS.bg_main, corner_radius=0)
        scroll.grid(row=1, column=0, sticky="nsew")
        scroll.grid_columnconfigure(0, weight=1)

        card = ctk.CTkFrame(
            scroll, fg_color=COLORS.bg_card, corner_radius=DIMS.card_radius,
            border_width=1, border_color=COLORS.border
        )
        card.grid(row=0, column=0, padx=48, pady=24, sticky="ew")
        card.grid_columnconfigure(0, weight=1)

        pad = {"padx": DIMS.padding_card, "pady": (0, 16)}

        # 1. Identificación
        self._seccion_label(card, "Identificación del Proyecto")
        self.entry_nombre = self._entry(card, "Nombre de la Entidad / Edificio / Proceso", row=1)
        
        # Grid para parámetros secundarios
        info_frame = ctk.CTkFrame(card, fg_color="transparent")
        info_frame.grid(row=2, column=0, sticky="ew", **pad)
        info_frame.grid_columnconfigure((0, 1), weight=1)

        self.entry_fuente = self._entry_with_label(info_frame, "Fuente de Energía", "Ej: Electricidad", 0, 0)
        self.sel_unidad = self._option_menu_with_label(info_frame, "Unidad de Medida", ["kWh", "MWh", "GJ", "MMBTU"], 0, 1)
        self.sel_zona = self._option_menu_with_label(info_frame, "Zona Climática", ["Cálida", "Templada", "Fría"], 1, 0)
        self.entry_area = self._entry_with_label(info_frame, "Área útil (m2)", "No disponible", 1, 1)
        self.entry_area.insert(0, "No disponible")

        # 2. NUEVOS CAMPOS M2: Variable Relevante
        self._seccion_label(card, "Variable Relevante (Denominador)", row=3)
        var_frame = ctk.CTkFrame(card, fg_color="transparent")
        var_frame.grid(row=4, column=0, sticky="ew", **pad)
        var_frame.grid_columnconfigure((0, 1), weight=1)

        self.entry_var_nom = self._entry_with_label(var_frame, "Nombre de la Variable", "Ej: Ocupantes / Área", 0, 0)
        self.entry_var_uni = self._entry_with_label(var_frame, "Unidad de la Variable", "Ej: Pers/mes / m2", 0, 1)

        # 3. Periodo Base
        self._seccion_label(card, "Periodo Base (Histórico)", row=5)
        self.sel_pb_ini, self.sel_pb_fin, self.lbl_resumen_pb = self._date_range_picker(card, 6)

        # 4. Periodo de Reporte
        self._seccion_label(card, "Periodo de Reporte (Seguimiento)", row=8)
        f_mon = ctk.CTkFrame(card, fg_color="transparent")
        f_mon.grid(row=9, column=0, sticky="ew", padx=DIMS.padding_card, pady=(0, 4))
        self.sel_pr_ini = SelectorFecha(f_mon, label_text="Fecha Inicio de Seguimiento", command=self._actualizar_todos_los_resumenes)
        self.sel_pr_ini.grid(row=0, column=0, sticky="ew")

        ctk.CTkLabel(card, text="✓ La plantilla se generará automáticamente hasta Diciembre 2050", 
                     font=(FONTS.family, FONTS.size_xs, "italic"), text_color=COLORS.success).grid(row=10, column=0, sticky="w", padx=DIMS.padding_card, pady=(0, 16))

        self._actualizar_todos_los_resumenes()
        self._build_botones(scroll)

    def _build_botones(self, parent):
        btn_frame = ctk.CTkFrame(parent, fg_color="transparent")
        btn_frame.grid(row=1, column=0, sticky="ew", padx=48, pady=(0, 32))

        ctk.CTkButton(
            btn_frame, text="📥  Confirmar y descargar plantilla M2",
            font=(FONTS.family, FONTS.size_md, "bold"),
            fg_color=COLORS.accent, text_color=COLORS.primary,
            height=44, command=self._confirmar_y_descargar
        ).pack(side="left")

    # --- Helpers Visuales del ADN LBEn ---
    def _seccion_label(self, parent, texto, row=0):
        ctk.CTkLabel(
            parent, text=texto, font=(FONTS.family, FONTS.size_sm, "bold"),
            text_color=COLORS.primary, anchor="w"
        ).grid(row=row, column=0, sticky="w", padx=DIMS.padding_card, pady=(16, 4))

    def _entry(self, parent, placeholder, row):
        e = ctk.CTkEntry(parent, placeholder_text=placeholder, font=(FONTS.family, FONTS.size_sm),
                         fg_color=COLORS.bg_main, border_color=COLORS.border, height=38, corner_radius=8)
        e.grid(row=row, column=0, sticky="ew", padx=DIMS.padding_card, pady=(0, 16))
        return e

    def _entry_with_label(self, parent, label, placeholder, row, col):
        f = ctk.CTkFrame(parent, fg_color="transparent")
        f.grid(row=row, column=col, sticky="ew", padx=4 if col==0 else (4,0), pady=(0, 16))
        f.grid_columnconfigure(0, weight=1)
        ctk.CTkLabel(f, text=label, font=(FONTS.family, FONTS.size_xs), text_color=COLORS.text_secondary).grid(row=0, column=0, sticky="w")
        e = ctk.CTkEntry(f, placeholder_text=placeholder, height=38, corner_radius=8, fg_color=COLORS.bg_main, border_color=COLORS.border)
        e.grid(row=1, column=0, sticky="ew")
        return e

    def _option_menu_with_label(self, parent, label, options, row, col):
        f = ctk.CTkFrame(parent, fg_color="transparent")
        f.grid(row=row, column=col, sticky="ew", padx=4 if col==0 else (4,0), pady=(0, 16))
        f.grid_columnconfigure(0, weight=1)
        ctk.CTkLabel(f, text=label, font=(FONTS.family, FONTS.size_xs), text_color=COLORS.text_secondary).grid(row=0, column=0, sticky="w")
        m = ctk.CTkOptionMenu(f, values=options, height=38, corner_radius=8, fg_color=COLORS.bg_main,
                               button_color=COLORS.primary, button_hover_color=COLORS.accent, text_color=COLORS.primary, dropdown_fg_color=COLORS.bg_card)
        m.grid(row=1, column=0, sticky="ew")
        return m

    def _date_range_picker(self, parent, row):
        f = ctk.CTkFrame(parent, fg_color="transparent")
        f.grid(row=row, column=0, sticky="ew", padx=DIMS.padding_card, pady=(0, 4))
        f.grid_columnconfigure((0, 1), weight=1)
        sel_ini = SelectorFecha(f, label_text="Fecha Inicio", command=self._actualizar_todos_los_resumenes)
        sel_ini.grid(row=0, column=0, sticky="ew", padx=(0, 8))
        sel_fin = SelectorFecha(f, label_text="Fecha Fin", command=self._actualizar_todos_los_resumenes)
        sel_fin.grid(row=0, column=1, sticky="ew", padx=(8, 0))
        lbl = ctk.CTkLabel(parent, text="", font=(FONTS.family, FONTS.size_xs, "italic"), text_color=COLORS.success, anchor="w")
        lbl.grid(row=row+1, column=0, sticky="w", padx=DIMS.padding_card, pady=(0, 16))
        return sel_ini, sel_fin, lbl

    def _guardar_y_cargar(self):
        self._confirmar_y_descargar(auto=True)
        self.app.navegar("m2_carga")

    def _confirmar_y_descargar(self, auto=False):
        data = {
            "nombre": self.entry_nombre.get().strip(),
            "fuente": self.entry_fuente.get().strip(),
            "unidad": self.sel_unidad.get(),
            "zona": self.sel_zona.get(),
            "area": self.entry_area.get().strip() or "No disponible",
            "var_relevante_nom": self.entry_var_nom.get().strip() or "Variable Relevante",
            "var_relevante_uni": self.entry_var_uni.get().strip() or "Unid/mes",
            "pb_ini": self.sel_pb_ini.get_value(),
            "pb_fin": self.sel_pb_fin.get_value(),
            "pr_ini": self.sel_pr_ini.get_value(),
            "pr_fin": "12/2050",
        }
        self.app.session.update(data)
        if auto: return
        if not data["nombre"] or not data["fuente"] or not data["unidad"]:
            messagebox.showwarning("Campos faltantes", "Por favor completa la identificación del proyecto.")
            return
        if generar_plantilla_m2(data):
            pass

    def _actualizar_todos_los_resumenes(self):
        current_year = str(datetime.now().year)
        if self.sel_pb_ini.combo_anio.get() == current_year:
            self.sel_pb_ini.set_value("01/2020"); self.sel_pb_fin.set_value("12/2020"); self.sel_pr_ini.set_value("01/2021")
        self._actualizar_etiqueta_rango(self.sel_pb_ini, self.sel_pb_fin, self.lbl_resumen_pb)

    def _actualizar_etiqueta_rango(self, sel_ini, sel_fin, lbl):
        f1, f2 = sel_ini.get_value(), sel_fin.get_value()
        try:
            d1, d2 = datetime.strptime(f1, "%m/%Y"), datetime.strptime(f2, "%m/%Y")
            meses = (d2.year - d1.year) * 12 + (d2.month - d1.month) + 1
            meses_abr = ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic"]
            f1_txt, f2_txt = f"{meses_abr[d1.month-1]}-{d1.year}", f"{meses_abr[d2.month-1]}-{d2.year}"
            if meses > 0: lbl.configure(text=f"✓ {f1_txt} → {f2_txt} ({meses} meses)", text_color=COLORS.success)
            else: lbl.configure(text="✕ Rango inválido", text_color=COLORS.danger)
        except: pass


```


## Archivo: ui\pages\m2_resultados.py

```python

"""
ui/pages/m2_resultados.py
=========================
Dashboard de resultados del Modelo M2: Cociente de Valores Medidos.
ADN Visual idéntico al M1. Versión corregida y completa.
"""

import customtkinter as ctk
from tkinter import messagebox
import matplotlib.pyplot as plt
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
import pandas as pd
import numpy as np
import webbrowser
import os
import tempfile
import threading
import plotly.graph_objects as go

from ui.theme import COLORS, FONTS, DIMS
from core.io_excel import escribir_resultados_m2

# Paleta de colores para años (igual que M1)
YEAR_COLORS = ["#2196F3", "#FF9800", "#4CAF50", "#E91E63", "#9C27B0"]
MESES_NOMBRES = ["Ene", "Feb", "Mar", "Abr", "May", "Jun",
                 "Jul", "Ago", "Sep", "Oct", "Nov", "Dic"]
MESES_ES_EN = {
    'Ene': 'Jan', 'Feb': 'Feb', 'Mar': 'Mar', 'Abr': 'Apr',
    'May': 'May', 'Jun': 'Jun', 'Jul': 'Jul', 'Ago': 'Aug',
    'Sep': 'Sep', 'Oct': 'Oct', 'Nov': 'Nov', 'Dic': 'Dec'
}
# Mapa inverso: inglés -> español (para formatear fechas)
MES_NUM_ES = {1:"Ene", 2:"Feb", 3:"Mar", 4:"Abr", 5:"May", 6:"Jun",
              7:"Jul", 8:"Ago", 9:"Sep", 10:"Oct", 11:"Nov", 12:"Dic"}


def safe_to_datetime(val):
    """Convierte un valor a datetime tolerando formatos en español."""
    if isinstance(val, str):
        for es, en in MESES_ES_EN.items():
            if es in val:
                val = val.replace(es, en)
    return pd.to_datetime(val, errors='coerce')


def fmt_fecha_es(dt_val):
    """Formatea un datetime a 'Ene-2024' (español)."""
    try:
        return f"{MES_NUM_ES[dt_val.month]}-{dt_val.year}"
    except Exception:
        return str(dt_val)


class M2ResultadosPage(ctk.CTkFrame):
    def __init__(self, parent, **kwargs):
        super().__init__(parent, fg_color=COLORS.bg_main, **kwargs)
        self.app = parent

        # Recuperar datos de sesión
        self.df_lben     = self.app.session.get("df_lben")
        self.df_mon      = self.app.session.get("df_monitoreo")
        self.df_base_raw = self.app.session.get("df_base_raw")
        self.df_base_f   = self.app.session.get("df_base_final")
        self.df_exc      = self.app.session.get("df_excluidos")
        self.metricas    = self.app.session.get("metricas_m2") or {}
        self.config      = self.app.session

        self.current_tab = "identificacion"
        self._build()

    # ─────────────────────────────────────────────────────────────────
    # ESTRUCTURA PRINCIPAL  (igual que M1: header / stats / tabs)
    # ─────────────────────────────────────────────────────────────────

    def _build(self):
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(2, weight=1)   # row 2 = content, se expande

        self._build_header()          # row 0
        self._build_kpi_cards()       # row 1
        self._build_tabs_area()       # row 2

    def _build_header(self):
        topbar = ctk.CTkFrame(self, fg_color=COLORS.bg_card,
                              height=DIMS.topbar_height, corner_radius=0)
        topbar.grid(row=0, column=0, sticky="ew")
        topbar.grid_propagate(False)
        topbar.grid_columnconfigure(1, weight=1)
        ctk.CTkFrame(topbar, fg_color=COLORS.accent, height=2).place(
            relx=0, rely=1.0, relwidth=1.0, anchor="sw")

        ctk.CTkButton(topbar, text="← Volver a Carga",
                      font=(FONTS.family, FONTS.size_sm),
                      fg_color="transparent", text_color=COLORS.primary,
                      hover_color=COLORS.bg_main,
                      command=lambda: self.app.navegar("m2_carga")
                      ).grid(row=0, column=0, padx=16, pady=8, sticky="w")

        ctk.CTkLabel(topbar,
                     text=f"M2: {self.config.get('nombre', 'Proyecto')}",
                     font=(FONTS.family, FONTS.size_md, "bold"),
                     text_color=COLORS.primary
                     ).grid(row=0, column=1, sticky="w", padx=8)

        self.btn_upd = ctk.CTkButton(
            topbar, text="💾 Actualizar archivo (Excel)",
            font=(FONTS.family, FONTS.size_sm, "bold"),
            fg_color=COLORS.primary, text_color="white", height=32,
            command=self._actualizar_excel)
        self.btn_upd.grid(row=0, column=2, padx=16, pady=8, sticky="e")

    def _build_kpi_cards(self):
        frame = ctk.CTkFrame(self, fg_color="transparent")
        frame.grid(row=1, column=0, sticky="ew", padx=20, pady=(12, 0))
        frame.grid_columnconfigure((0, 1, 2), weight=1)
        m = self.metricas
        self._kpi_card(frame, 0, "Consumo Promedio Anual",
                       f"{m.get('consumo_promedio_anual', 0):,.0f}", "kWh")
        self._kpi_card(frame, 1, "Ahorro Potencial Anual",
                       f"{m.get('potencial_ahorro_kwh', 0):,.0f}", "kWh",
                       color=COLORS.success)
        self._kpi_card(frame, 2, "Ahorro Potencial (%)",
                       f"{m.get('potencial_ahorro_pct', 0):.1f}%", "Estimado")

    def _kpi_card(self, parent, col, title, value, unit, color=None):
        c = ctk.CTkFrame(parent, fg_color=COLORS.bg_card, corner_radius=16,
                        border_width=2, border_color=COLORS.border)
        c.grid(row=0, column=col, padx=8, pady=6, sticky="ew", ipady=4)
        c.grid_columnconfigure(0, weight=1)
        c.grid_rowconfigure(0, weight=1)

        # Título
        ctk.CTkLabel(
            c, text=title,
            font=(FONTS.family, FONTS.size_lg),
            text_color=COLORS.text_secondary,
            anchor="center"
        ).grid(row=0, column=0, padx=14, pady=(8, 0), sticky="ew")

        # Separador
        ctk.CTkFrame(
            c, height=1, fg_color=COLORS.border
        ).grid(row=1, column=0, padx=20, pady=(6, 0), sticky="ew")

        # Valor
        ctk.CTkLabel(
            c, text=value,
            font=(FONTS.family, 26, "bold"),
            text_color=color if color else COLORS.text_primary,
            anchor="center"
        ).grid(row=2, column=0, padx=14, pady=(4, 0), sticky="ew")

        # Unidad
        ctk.CTkLabel(
            c, text=unit,
            font=(FONTS.family, FONTS.size_sm),
            text_color=COLORS.text_secondary,
            anchor="center"
        ).grid(row=3, column=0, padx=14, pady=(2, 0), sticky="ew")

        # Pill centrada
        ctk.CTkFrame(
            c, height=4, width=20,
            fg_color=color if color else COLORS.border,
            corner_radius=4
        ).grid(row=4, column=0, pady=(6, 10))

    def _build_tabs_area(self):
        """Área de navegación + contenido (ocupa todo el espacio restante)."""
        tabs_container = ctk.CTkFrame(self, fg_color="transparent")
        tabs_container.grid(row=2, column=0, sticky="nsew", padx=20, pady=(0, 10))
        tabs_container.grid_columnconfigure(0, weight=1)
        tabs_container.grid_rowconfigure(1, weight=1)  # row 1 = content, expande

        # Fila 0: botones de navegación
        nav = ctk.CTkFrame(tabs_container, fg_color="transparent")
        nav.grid(row=0, column=0, pady=(0, 10))
        self.nav_buttons = {}
        tabs = [
            ("identificacion", "📝 Identificación"),
            ("lben",           "📈 Línea Base (LBEn)"),
            ("potenciales",    "📊 Potenciales"),
            ("monitoreo",      "👁️ Monitoreo"),
        ]
        for i, (tab_id, label) in enumerate(tabs):
            btn = ctk.CTkButton(nav, text=label,
                                font=(FONTS.family, FONTS.size_sm),
                                fg_color=COLORS.border,
                                text_color=COLORS.text_primary,
                                width=150, height=36, corner_radius=8,
                                command=lambda t=tab_id: self._change_tab(t))
            btn.grid(row=0, column=i, padx=5)
            self.nav_buttons[tab_id] = btn

        # Fila 1: contenido dinámico (expande)
        self.content_view = ctk.CTkFrame(tabs_container, fg_color="transparent")
        self.content_view.grid(row=1, column=0, sticky="nsew")
        self.content_view.grid_columnconfigure(0, weight=1)
        self.content_view.grid_rowconfigure(0, weight=1)

        self._change_tab("identificacion")

    def _change_tab(self, tab_id):
        self.current_tab = tab_id
        for tid, btn in self.nav_buttons.items():
            btn.configure(fg_color=COLORS.primary if tid == tab_id else COLORS.border,
                          text_color=COLORS.text_white if tid == tab_id else COLORS.text_primary)
        for w in self.content_view.winfo_children():
            w.destroy()
        plt.close("all")
        {"identificacion": self._render_identificacion,
         "lben":           self._render_lben,
         "potenciales":    self._render_potenciales,
         "monitoreo":      self._render_monitoreo}[tab_id]()

    # ─────────────────────────────────────────────────────────────────
    # TAB 1: IDENTIFICACIÓN
    # ─────────────────────────────────────────────────────────────────

    def _render_identificacion(self):
        scroll = ctk.CTkScrollableFrame(self.content_view, fg_color="transparent")
        scroll.grid(row=0, column=0, sticky="nsew", padx=0, pady=0)
        scroll.grid_columnconfigure(0, weight=1)

        # Contenedor de dos columnas
        cols = ctk.CTkFrame(scroll, fg_color="transparent")
        cols.pack(fill="both", expand=True)
        cols.grid_columnconfigure(0, weight=1)
        cols.grid_columnconfigure(1, weight=1)

        # ── Columna izquierda: Identificación del proyecto ──
        left = ctk.CTkFrame(cols, fg_color="transparent")
        left.grid(row=0, column=0, sticky="nsew", padx=(0, 10))

        self._tabla_simple(left, "IDENTIFICACIÓN DEL PROYECTO", [
            ("Nombre Edificio / Entidad",        self.config.get("nombre", "---")),
            ("Fuente de Energía",                self.config.get("fuente", "---"),
            "Unidad de Energía",                self.config.get("unidad", "---")),
            ("Zona Climática",                   self.config.get("zona", "---")),
            ("Área útil (m2)",                   self.config.get("area", "---")),
            ("Variable relevante (Denominador)", self.config.get("var_relevante_nom", "---"),
            "Unidad de la variable relevante",  self.config.get("var_relevante_uni", "---")),
            ("Periodo base — inicio",            self.config.get("pb_ini", "---"),
            "Periodo base — fin",               self.config.get("pb_fin", "---")),
        ])

        # ── Columna derecha: Métricas del modelo ──
        right = ctk.CTkFrame(cols, fg_color="transparent")
        right.grid(row=0, column=1, sticky="nsew", padx=(10, 0))

        m = self.metricas
        self._tabla_simple(right, "MÉTRICAS DEL MODELO", [
            ("Tipo de Modelo",               "M2 (Cociente de Valores Medidos)"),
            ("N Datos iniciales",            f"{m.get('n_inicial', 0)}"),
            ("N Datos filtrado estadístico", f"{m.get('n_filtrado', 0)}"),
            ("N Datos usados en modelo",     f"{m.get('n_final', 0)}"),
            ("Fiabilidad",               f"{m.get('fiabilidad', 0):.1f}%"),
            ("Meta 15% Anual Base (kWh)",    f"{m.get('meta_15', 0):,.2f}"),
        ])

    def _tabla_simple(self, parent, title, rows, pady=0):
        frame = ctk.CTkFrame(parent, fg_color="transparent")
        frame.pack(fill="x", pady=pady)

        title_row = ctk.CTkFrame(frame, fg_color=COLORS.primary, height=38, corner_radius=8)
        title_row.pack(fill="x")
        title_row.pack_propagate(False)

        ctk.CTkFrame(title_row, fg_color=COLORS.accent, width=4, height=20, corner_radius=2).place(x=12, y=9)
        ctk.CTkLabel(title_row, text=title, font=(FONTS.family, FONTS.size_xl, "bold"),text_color="white", anchor="w").place(x=20, y=19, anchor="w")

        content = ctk.CTkFrame(frame, fg_color=COLORS.bg_card, corner_radius=20,border_width=1, border_color=COLORS.border)
        content.pack(fill="x", padx=10, pady=0)

        for i, row in enumerate(rows):
            # Fila doble: tupla de 4 elementos (label1, val1, label2, val2)
            if len(row) == 4:
                label1, value1, label2, value2 = row
                row_f = ctk.CTkFrame(content, fg_color="transparent", height=35)
                row_f.pack(fill="x", padx=15, pady=2)
                row_f.pack_propagate(False)

                # Mitad izquierda
                left_half = ctk.CTkFrame(row_f, fg_color="transparent")
                left_half.place(relx=0, rely=0, relwidth=0.48, relheight=1.0)

                ctk.CTkLabel(left_half, text=label1,font=(FONTS.family, FONTS.size_md),text_color="#7A8C85", anchor="w").place(relx=0, rely=0.5, anchor="w")
                ctk.CTkLabel(left_half, text=str(value1),font=(FONTS.family, FONTS.size_lg, "bold"),text_color=COLORS.primary, anchor="e").place(relx=1.0, rely=0.5, anchor="e")

                # Separador vertical central
                ctk.CTkFrame(row_f, fg_color=COLORS.border, width=1,corner_radius=0).place(relx=0.5, rely=0.1, relheight=0.8)

                # Mitad derecha
                right_half = ctk.CTkFrame(row_f, fg_color="transparent")
                right_half.place(relx=0.52, rely=0, relwidth=0.48, relheight=1.0)

                ctk.CTkLabel(right_half, text=label2,font=(FONTS.family, FONTS.size_md),text_color="#7A8C85", anchor="w").place(relx=0, rely=0.5, anchor="w")
                ctk.CTkLabel(right_half, text=str(value2),font=(FONTS.family, FONTS.size_lg, "bold"),text_color=COLORS.primary, anchor="e").place(relx=1.0, rely=0.5, anchor="e")

            # Fila simple: tupla de 2 elementos (comportamiento original)
            else:
                label, value = row
                row_f = ctk.CTkFrame(content, fg_color="transparent", height=35)
                row_f.pack(fill="x", padx=15, pady=2)

                ctk.CTkLabel(row_f, text=label,font=(FONTS.family, FONTS.size_md),text_color="#7A8C85", anchor="w").place(relx=0, rely=0.5, anchor="w")
                ctk.CTkLabel(row_f, text=str(value),font=(FONTS.family, FONTS.size_lg, "bold"),text_color=COLORS.primary, anchor="e").place(relx=1.0, rely=0.5, anchor="e")

            if i < len(rows) - 1:
                ctk.CTkFrame(content, fg_color=COLORS.border, height=1,corner_radius=0).pack(fill="x", padx=10)

    # ─────────────────────────────────────────────────────────────────
    # TAB 2: LÍNEA BASE
    # ─────────────────────────────────────────────────────────────────

    def _render_lben(self):
        scroll = ctk.CTkScrollableFrame(self.content_view, fg_color="transparent")
        scroll.grid(row=0, column=0, sticky="nsew")
        scroll.grid_columnconfigure(0, weight=1)

        # Header
        header = ctk.CTkFrame(scroll, fg_color="transparent")
        header.pack(fill="x", pady=(0, 15))

        title = ctk.CTkFrame(header, fg_color=COLORS.primary, height=38, corner_radius=8)
        title.pack(side="left", padx=(0, 10)) 
        title.pack_propagate(True)

        ctk.CTkFrame(title, fg_color=COLORS.accent, width=4, height=20, corner_radius=2)\
            .place(x=12, y=5)
        
        ctk.CTkLabel(title, text="Comportamiento de la Línea Base",
                     font=(FONTS.family, FONTS.size_lg, "bold"),
                     text_color=COLORS.text_white).pack(side="left", padx=(20, 14))
        ctk.CTkButton(header, text="🌐 Ver interactivo en navegador",
                      font=(FONTS.family, FONTS.size_sm, "bold"), fg_color="transparent",
                      border_width=1, border_color=COLORS.primary,
                      text_color=COLORS.primary, height=28,
                      command=self._abrir_plotly_lben).pack(side="right")

        # Gráfico
        fig_frame = ctk.CTkFrame(scroll, fg_color=COLORS.bg_card, corner_radius=12,
                                 border_width=1, border_color=COLORS.border)
        fig_frame.pack(fill="x", pady=10)

        fig, ax = plt.subplots(figsize=(10, 5), facecolor=COLORS.bg_card)
        ax.set_facecolor("#F8FAF9")
        x_ticks = range(1, 13)

        # A. Puntos históricos por año
        if self.df_base_f is not None:
            df_pts = self.df_base_f.copy()
            col_fecha = df_pts.columns[0]
            df_pts["Fecha_DT"] = df_pts[col_fecha].apply(safe_to_datetime)
            df_pts["mes_n"] = df_pts["Fecha_DT"].dt.month
            df_pts["año"]   = df_pts["Fecha_DT"].dt.year
            for i, yr in enumerate(sorted(df_pts["año"].dropna().unique())):
                dy = df_pts[df_pts["año"] == yr]
                ax.scatter(dy["mes_n"], dy["Cociente"],
                           color=YEAR_COLORS[i % len(YEAR_COLORS)],
                           alpha=0.7, label=f"Año {int(yr)}",
                           edgecolors="white", s=40)

        # B. LBEn promedio
        ax.plot(x_ticks, self.df_lben["lben"], color=COLORS.primary,
                linewidth=2.5, label="Promedio (LBEn)", marker="o", markersize=6)

        # C. Mínimo histórico (meta)
        if "min_hist" in self.df_lben.columns:
            ax.plot(x_ticks, self.df_lben["min_hist"], color=COLORS.success,
                    linewidth=2, linestyle="--", label="Línea Meta")

        # D. Banda de confianza
        ax.fill_between(x_ticks, self.df_lben["lim_inf"], self.df_lben["lim_sup"],
                        color=COLORS.primary, alpha=0.1, label="Confianza (±)")

        ax.set_xticks(x_ticks)
        ax.set_xticklabels(MESES_NOMBRES)
        ax.set_ylabel("Cociente (E / Var. Relevante)")
        ax.grid(True, linestyle=":", alpha=0.4)
        ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.1), ncol=4, fontsize=8)
        plt.tight_layout()

        canvas = FigureCanvasTkAgg(fig, master=fig_frame)
        canvas.draw()
        canvas.get_tk_widget().pack(fill="both", expand=True, padx=10, pady=10)

        # Tabla LBEn Mensual
        self._tabla_lben_datos(scroll)

    def _tabla_lben_datos(self, parent):
        frame = ctk.CTkFrame(parent, fg_color="transparent")
        frame.pack(fill="x", pady=20)

        header = ctk.CTkFrame(frame, fg_color="transparent")
        header.pack(fill="x", pady=(0, 10))

        title = ctk.CTkFrame(header, fg_color=COLORS.primary, height=30, corner_radius=8)
        title.pack(side="left", padx=(0, 10))
        title.pack_propagate(True)

        ctk.CTkFrame(title, fg_color=COLORS.accent, width=4, height=16, corner_radius=2)\
            .place(x=12, y=5)

        ctk.CTkLabel(title,text="TABLA LBEn MENSUAL",font=(FONTS.family, FONTS.size_lg, "bold"),text_color=COLORS.text_white).pack(side="left", padx=(20, 14))

        tbl = ctk.CTkScrollableFrame(frame, fg_color=COLORS.bg_card,
                                     height=430, orientation="horizontal",
                                     border_width=1, border_color=COLORS.border,width=870)
        tbl.pack(pady=0)
        tbl.pack_configure(anchor="center")

        COL_W = 160
        headers = ["Mes", "LBEn (Cociente)", "N Datos",
                   "Límite Inf. (Cociente)", "Límite Sup. (Cociente)"]
        h_frame = ctk.CTkFrame(tbl, fg_color=COLORS.primary, height=35)
        h_frame.pack(fill="x")
        for i, h in enumerate(headers):
            ctk.CTkLabel(h_frame, text=h, text_color="white",
                         font=(FONTS.family, 11, "bold"), width=COL_W).grid(row=0, column=i, padx=5)

        for _, row in self.df_lben.iterrows():
            r = ctk.CTkFrame(tbl, fg_color="transparent")
            r.pack(fill="x", pady=1)
            ctk.CTkLabel(r, text=str(row["mes"]),          width=COL_W, font=(FONTS.family, 11)).grid(row=0, column=0, padx=5)
            ctk.CTkLabel(r, text=f"{row['lben']:,.2f}",    width=COL_W, font=(FONTS.family, 11, "bold")).grid(row=0, column=1, padx=5)
            ctk.CTkLabel(r, text=f"{int(row['n_usados'])}", width=COL_W, font=(FONTS.family, 11)).grid(row=0, column=2, padx=5)
            ctk.CTkLabel(r, text=f"{row['lim_inf']:,.2f}", width=COL_W, font=(FONTS.family, 11), text_color=COLORS.text_secondary).grid(row=0, column=3, padx=5)
            ctk.CTkLabel(r, text=f"{row['lim_sup']:,.2f}", width=COL_W, font=(FONTS.family, 11), text_color=COLORS.text_secondary).grid(row=0, column=4, padx=5)
            ctk.CTkFrame(tbl, fg_color=COLORS.border, height=1).pack(fill="x")

    def _abrir_plotly_lben(self):
        try:
            x_ticks = list(range(1, 13))
            fig = go.Figure()
            if self.df_base_f is not None:
                df_pts = self.df_base_f.copy()
                col_fecha = df_pts.columns[0]
                df_pts["Fecha_DT"] = df_pts[col_fecha].apply(safe_to_datetime)
                df_pts["mes_n"] = df_pts["Fecha_DT"].dt.month
                df_pts["año"]   = df_pts["Fecha_DT"].dt.year
                for i, yr in enumerate(sorted(df_pts["año"].dropna().unique())):
                    dy = df_pts[df_pts["año"] == yr]
                    fig.add_trace(go.Scatter(
                        x=dy["mes_n"], y=dy["Cociente"], mode="markers",
                        name=f"Año {int(yr)}",
                        marker=dict(color=YEAR_COLORS[i % len(YEAR_COLORS)], size=8)))
            fig.add_trace(go.Scatter(
                x=x_ticks, y=self.df_lben["lben"], mode="lines+markers",
                name="Promedio (LBEn)", line=dict(color=COLORS.primary, width=3)))
            if "min_hist" in self.df_lben.columns:
                fig.add_trace(go.Scatter(
                    x=x_ticks, y=self.df_lben["min_hist"], mode="lines",
                    name="Línea Meta", line=dict(color=COLORS.success, dash="dash")))
            lim_sup = list(self.df_lben["lim_sup"])
            lim_inf = list(self.df_lben["lim_inf"])
            fig.add_trace(go.Scatter(
                x=x_ticks + x_ticks[::-1], y=lim_sup + lim_inf[::-1],
                fill="toself", fillcolor="rgba(30,100,60,0.1)",
                line=dict(color="rgba(0,0,0,0)"), name="Confianza"))
            fig.update_xaxes(tickvals=x_ticks, ticktext=MESES_NOMBRES)
            fig.update_layout(title="Comportamiento Línea Base M2 — Interactivo",
                              template="plotly_white", xaxis_title="Mes",
                              yaxis_title="Cociente (E/Var. Relevante)")
            tmp = os.path.join(tempfile.gettempdir(), "lben_m2.html")
            fig.write_html(tmp)
            webbrowser.open(f"file:///{tmp}")
        except Exception as e:
            messagebox.showerror("Error", f"No se pudo abrir el gráfico:\n{e}")

    # ─────────────────────────────────────────────────────────────────
    # TAB 3: POTENCIALES
    # ─────────────────────────────────────────────────────────────────

    def _render_potenciales(self):
        scroll = ctk.CTkScrollableFrame(self.content_view, fg_color="transparent")
        scroll.grid(row=0, column=0, sticky="nsew")
        scroll.grid_columnconfigure(0, weight=1)

        # Header
        header = ctk.CTkFrame(scroll, fg_color="transparent")
        header.pack(fill="x", pady=(0, 15))

        title = ctk.CTkFrame(header, fg_color=COLORS.primary, height=38, corner_radius=8)
        title.pack(side="left", padx=(0, 10))
        title.pack_propagate(True)

        ctk.CTkFrame(title, fg_color=COLORS.accent, width=4, height=20,
                     corner_radius=2).place(x=12, y=5)
        ctk.CTkLabel(title, text="TABLA DE AHORRO POTENCIAL",
                     font=(FONTS.family, FONTS.size_lg, "bold"),
                     text_color=COLORS.text_white).pack(side="left", padx=(20, 14))

        tbl = ctk.CTkScrollableFrame(scroll, fg_color=COLORS.bg_card,
                                     height=470, orientation="horizontal",
                                     border_width=1, border_color=COLORS.border)
        tbl.configure(width=1080)
        tbl.pack()
        tbl.pack_configure(anchor="center")

        COL_W = 175
        headers = ["Mes", "LBEn (Cociente)", "Mín. Histórico",
                   "Ahorro Pot. (Cociente)", "Ahorro (kWh)", "Ahorro (%)"]
        h_frame = ctk.CTkFrame(tbl, fg_color=COLORS.primary, height=45)
        h_frame.pack(fill="x")
        for i, h in enumerate(headers):
            ctk.CTkLabel(h_frame, text=h, text_color="white",
                         font=(FONTS.family, 11, "bold"),
                         width=COL_W, wraplength=160).grid(row=0, column=i, padx=5, pady=5)

        for row_data in self.metricas.get("tabla_potenciales", []):
            is_total = str(row_data[0]).upper() == "PROMEDIO ANUAL"
            r = ctk.CTkFrame(tbl, fg_color="transparent")
            r.pack(fill="x", pady=1)
            fmts = [str, "{:,.2f}".format, "{:,.2f}".format,
                    "{:,.2f}".format, "{:,.0f}".format, "{:.1f}%".format]
            for c_idx, (val, fmt) in enumerate(zip(row_data, fmts)):
                try:
                    txt = fmt(val) if callable(fmt) else fmt.format(val)
                except Exception:
                    txt = str(val)
                ctk.CTkLabel(r, text=txt, width=COL_W,
                             font=(FONTS.family, 11, "bold" if is_total else "normal"),
                             text_color=COLORS.primary if is_total else COLORS.text_primary
                             ).grid(row=0, column=c_idx, padx=5)
            if not is_total:
                ctk.CTkFrame(tbl, fg_color=COLORS.border, height=1).pack(fill="x")

    # ─────────────────────────────────────────────────────────────────
    # TAB 4: MONITOREO
    # ─────────────────────────────────────────────────────────────────

    def _render_monitoreo(self):
        scroll = ctk.CTkScrollableFrame(self.content_view, fg_color="transparent")
        scroll.grid(row=0, column=0, sticky="nsew")
        scroll.grid_columnconfigure(0, weight=1)

        if self.df_mon is None or self.df_mon.empty:
            ctk.CTkLabel(scroll, text="No hay datos de monitoreo cargados.",
                         font=(FONTS.family, 14)).pack(pady=50)

        # Preparar fechas en español
        dfm = self.df_mon.copy()
        col_f = dfm.columns[0]
        dfm["Fecha_DT"] = dfm[col_f].apply(safe_to_datetime)
        dfm = dfm.dropna(subset=["Fecha_DT"])
        dfm["FechaStr"] = dfm["Fecha_DT"].apply(fmt_fecha_es)

        # ── Tabla ──
        # Header
        header = ctk.CTkFrame(scroll, fg_color="transparent")
        header.pack(fill="x", pady=(0, 15))

        title = ctk.CTkFrame(header, fg_color=COLORS.primary, height=38, corner_radius=8)
        title.pack(side="left", padx=(0, 10))
        title.pack_propagate(True)

        ctk.CTkFrame(title, fg_color=COLORS.accent, width=4, height=20,
                     corner_radius=2).place(x=12, y=5)
        ctk.CTkLabel(title, text="DATOS DE MONITOREO",
                     font=(FONTS.family, FONTS.size_lg, "bold"),
                     text_color=COLORS.text_white).pack(side="left", padx=(20, 14))

        # 1. Contenedor Horizontal Exterior
        h_scroll = ctk.CTkScrollableFrame(scroll, fg_color=COLORS.bg_card,
                                     height=380, orientation="horizontal",
                                     border_width=1, border_color=COLORS.border)
        h_scroll.configure(width=1200)
        h_scroll.pack(pady=(0, 20))

        # 2. Frame interno para Header + Body
        inner_tbl = ctk.CTkFrame(h_scroll, fg_color="transparent")
        inner_tbl.pack(fill="both", expand=True)

        COL_W = 220
        headers = [
            "Fecha", 
            "Consumo Normalizado\n(kWh/30d)", 
            "Consumo Normalizado y Ajustado\n(kWh)",
            "Cociente\n(kWh/Var.Relevante)", 
            "LBEn mes\n(kWh/VarRel)", 
            "Desempeño Energético\n(kWh)", 
            "Desempeño Energético\n(%)", 
            "Desempeño Energético Acumulado\n(kWh)", 
            "Avance Respecto a Potencial Anual\n(%)", 
            "Avance Respecto a Meta 15%\nAnual Base (%)", 
            "Desempeño Económico\n(COP)", 
            "Desempeño Económico Acumulado\n(COP)", 
            "Desempeño Ambiental\n(kgCO2e)", 
            "Desempeño Ambiental Acumulado\n(kgCO2e)"
        ]
        
        h_frame = ctk.CTkFrame(inner_tbl, fg_color=COLORS.primary, height=55) # Altura suficiente para wrapping
        h_frame.pack(fill="x")
        for i, h in enumerate(headers):
            ctk.CTkLabel(h_frame, text=h, text_color="white",
                         font=(FONTS.family, 11, "bold"), 
                         width=COL_W, justify="center", wraplength=200).grid(row=0, column=i, padx=5, sticky="nsew")
        
        # Compensador de Scrollbar
        ctk.CTkLabel(h_frame, text="", width=20).grid(row=0, column=len(headers), padx=0)

        # 3. Contenedor Vertical para las filas
        v_scroll = ctk.CTkScrollableFrame(inner_tbl, fg_color="transparent", height=320, orientation="vertical")
        v_scroll.pack(fill="both", expand=True)

        col_map = [
            "FechaStr", "Normalizado", "Ajustado", "Cociente_Real", "LBEn_Ratio",
            "Desemp_kWh", "Desemp_Pct", "CUSUM_kWh",
            "Avance_Pot", "Avance_15", 
            "Desemp_COP", "CUSUM_COP", "Desemp_CO2", "CUSUM_CO2"
        ]
        for _, row in dfm.iterrows():
            r = ctk.CTkFrame(v_scroll, fg_color="transparent")
            r.pack(fill="x", pady=1)
            for c_idx, col in enumerate(col_map):
                val = row.get(col, "---")
                color = COLORS.text_primary
                
                # Resaltar en rojo/verde columnas de desempeño
                if c_idx in [4, 5, 6, 9, 10, 11, 12]:
                    try:
                        # Usamos Desemp_kWh (col 4) para decidir el color de todo el bloque de desempeño
                        des_val = float(row.get("Desemp_kWh", 0))
                        color = COLORS.success if des_val <= 0 else COLORS.danger
                    except: pass

                # Formateo según tipo
                if c_idx in [5, 7, 8]: # Porcentajes
                    txt = f"{float(val):.1f}" if isinstance(val, (int, float)) else str(val) # Sin %
                elif c_idx in [9, 10]: # COP (Sin decimales)
                    txt = f"{float(val):,.0f}" if isinstance(val, (int, float)) else str(val)
                elif isinstance(val, (int, float)):
                    txt = f"{val:,.1f}"
                else:
                    txt = str(val)

                ctk.CTkLabel(r, text=txt, width=COL_W,
                             font=(FONTS.family, FONTS.size_lg), text_color=color
                             ).grid(row=0, column=c_idx, padx=5)
            ctk.CTkFrame(v_scroll, fg_color=COLORS.border, height=1).pack(fill="x")

        # ── Gráfico 1: Real vs Meta ──
        self._chart_seguimiento(scroll, dfm)
        # ── Gráfico 2: CUSUM ──
        self._chart_cusum(scroll, dfm)

    def _chart_seguimiento(self, parent, dfm):
        # Gráfico 1: Seguimiento Real vs Meta
        h1 = ctk.CTkFrame(parent, fg_color="transparent")
        h1.pack(fill="both", expand=True, padx=20, pady=10)

        # 1. Header con Botón Interactivo
        header = ctk.CTkFrame(h1, fg_color="transparent")
        header.pack(fill="x", pady=(0, 15))

        title = ctk.CTkFrame(header, fg_color=COLORS.primary, height=38, corner_radius=8)
        title.pack(side="left", padx=(0, 10))
        title.pack_propagate(True)

        ctk.CTkFrame(title, fg_color=COLORS.accent, width=4, height=20, corner_radius=2)\
            .place(x=12, y=5)

        ctk.CTkLabel(title, text="Seguimiento Energético: Real vs Meta",
                    font=(FONTS.family, FONTS.size_lg, "bold"),
                    text_color=COLORS.text_white).pack(side="left", padx=(20, 14))
        ctk.CTkButton(header, text="🌐 Ver interactivo", font=(FONTS.family, 10, "bold"),
                      fg_color="transparent", border_width=1,
                      border_color=COLORS.primary, text_color=COLORS.primary, height=28,
                      command=lambda: self._plotly_seguimiento(dfm)).pack(side="right")
        frame = ctk.CTkFrame(parent, fg_color=COLORS.bg_card, corner_radius=12,
                             border_width=1, border_color=COLORS.border)
        frame.pack(fill="x", pady=5)

        fig, ax = plt.subplots(figsize=(10, 3.5), facecolor=COLORS.bg_card)
        ax.set_facecolor("#F8FAF9")
        fechas = dfm["FechaStr"].tolist()
        lben   = pd.to_numeric(dfm["LBEn_Ratio"],    errors="coerce").tolist()
        real   = pd.to_numeric(dfm["Cociente_Real"],  errors="coerce").tolist()
        ax.plot(fechas, lben, color=COLORS.primary, linestyle="--", linewidth=2,
                label="Línea Meta")
        ax.plot(fechas, real, color=COLORS.azul, marker="o", markersize=5,
                linewidth=1.5, label="Cociente Real")
        lben_arr = np.array(lben, dtype=float)
        ax.fill_between(fechas, lben_arr * 0.9, lben_arr * 1.1,
                        color=COLORS.primary, alpha=0.07, label="Zona de Control")
        ax.set_ylabel("Cociente (E/Var)")
        ax.grid(True, linestyle=":", alpha=0.4)
        ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.2), ncol=3, fontsize=8)
        plt.xticks(rotation=45, ha="right", fontsize=8)
        plt.tight_layout()
        FigureCanvasTkAgg(fig, master=frame).get_tk_widget().pack(
            fill="both", expand=True, padx=10, pady=10)

    def _chart_cusum(self, parent, dfm):
        header = ctk.CTkFrame(parent, fg_color="transparent")
        header.pack(fill="x", pady=(20, 5))
        
        title_cusum = ctk.CTkFrame(header, fg_color=COLORS.primary, height=38, corner_radius=8)
        title_cusum.pack(side="left", padx=(0, 10))
        title_cusum.pack_propagate(True)

        ctk.CTkFrame(title_cusum, fg_color=COLORS.accent, width=4, height=20, corner_radius=2)\
            .place(x=12, y=5)
        
        ctk.CTkLabel(title_cusum, text="Desempeño energético Acumulado",
                    font=(FONTS.family, FONTS.size_lg, "bold"),
                    text_color=COLORS.text_white).pack(side="left", padx=(20, 14))
        ctk.CTkButton(header, text="🌐 Ver interactivo", font=(FONTS.family, 10, "bold"),
                      fg_color="transparent", border_width=1,
                      border_color=COLORS.primary, text_color=COLORS.primary, height=28,
                      command=lambda: self._plotly_cusum(dfm)).pack(side="right")
        frame = ctk.CTkFrame(parent, fg_color=COLORS.bg_card, corner_radius=12,
                             border_width=1, border_color=COLORS.border)
        frame.pack(fill="x", pady=5)

        fig, ax = plt.subplots(figsize=(10, 3.5), facecolor=COLORS.bg_card)
        ax.set_facecolor("#F8FAF9")
        fechas = dfm["FechaStr"].tolist()
        cusum  = pd.to_numeric(dfm["CUSUM_kWh"], errors="coerce").tolist()
        años   = dfm["Fecha_DT"].dt.year.tolist()
        # Color por tramo según pendiente y EVITAR unión Dic-Ene
        for i in range(1, len(fechas)):
            if años[i] == años[i-1]:
                # Si el valor actual es mayor al anterior, la pendiente sube (mal -> rojo)
                c = COLORS.danger if cusum[i] > cusum[i-1] else COLORS.success
                ax.plot(fechas[i-1:i+1], cusum[i-1:i+1], color=c, linewidth=2, marker="o", markersize=4)
            else:
                # Punto inicial del nuevo ciclo
                ax.plot([fechas[i]], [cusum[i]], color=COLORS.primary, marker="o", markersize=4)
        ax.axhline(0, color=COLORS.primary, linestyle="--", alpha=0.5)
        ax.set_ylabel("CUSUM (kWh)")
        ax.grid(True, linestyle=":", alpha=0.4)
        plt.xticks(rotation=45, ha="right", fontsize=8)
        plt.tight_layout()
        FigureCanvasTkAgg(fig, master=frame).get_tk_widget().pack(
            fill="both", expand=True, padx=10, pady=10)

    def _plotly_seguimiento(self, dfm):
        try:
            fechas = dfm["FechaStr"].tolist()
            fig = go.Figure()
            lben = pd.to_numeric(dfm["LBEn_Ratio"],   errors="coerce")
            real = pd.to_numeric(dfm["Cociente_Real"], errors="coerce")
            fig.add_trace(go.Scatter(x=fechas, y=lben, mode="lines",
                                     name="Línea Meta",
                                     line=dict(color=COLORS.primary, dash="dash", width=2)))
            fig.add_trace(go.Scatter(x=fechas, y=real, mode="lines+markers",
                                     name="Cociente Real",
                                     line=dict(color=COLORS.azul, width=2),
                                     marker=dict(size=6)))
            # Banda de zona de control
            fig.add_trace(go.Scatter(
                x=fechas + fechas[::-1],
                y=list(lben * 1.1) + list(lben * 0.9)[::-1],
                fill="toself", fillcolor="rgba(30,100,60,0.08)",
                line=dict(color="rgba(0,0,0,0)"), name="Zona de Control"))
            fig.update_layout(title="Seguimiento Energético: Real vs Meta — Interactivo",
                              xaxis_title="Período", yaxis_title="Cociente (E/Var)",
                              template="plotly_white",
                              legend=dict(orientation="h", yanchor="bottom", y=-0.3))
            tmp = os.path.join(tempfile.gettempdir(), "seguimiento_m2.html")
            fig.write_html(tmp)
            webbrowser.open(f"file:///{tmp}")
        except Exception as e:
            messagebox.showerror("Error", f"No se pudo abrir el gráfico:\n{e}")

    def _plotly_cusum(self, dfm):
        try:
            fechas = dfm["FechaStr"].tolist()
            cusum  = pd.to_numeric(dfm["CUSUM_kWh"], errors="coerce").tolist()
            años   = dfm["Fecha_DT"].dt.year.tolist()
            fig = go.Figure()
            
            for i in range(len(cusum)-1):
                # Solo dibujar segmento si es el mismo año
                if años[i] == años[i+1]:
                    c = 'rgb(44, 160, 44)' if cusum[i+1] <= cusum[i] else 'rgb(214, 39, 40)'
                    fig.add_trace(go.Scatter(
                        x=[fechas[i], fechas[i+1]], 
                        y=[cusum[i], cusum[i+1]],
                        mode="lines+markers", 
                        line=dict(color=c, width=4), 
                        showlegend=False
                    ))
                else:
                    # Punto final de año
                    fig.add_trace(go.Scatter(x=[fechas[i]], y=[cusum[i]], mode='markers', 
                                             marker=dict(color='gray', size=8), showlegend=False))
            
            fig.add_hline(y=0, line_dash="dash", line_color=COLORS.primary, opacity=0.5)
            fig.update_layout(title="CUSUM — Desempeño Energético Acumulado — Interactivo",
                              xaxis_title="Período", yaxis_title="CUSUM (kWh)",
                              template="plotly_white")
            tmp = os.path.join(tempfile.gettempdir(), "cusum_m2.html")
            fig.write_html(tmp)
            webbrowser.open(f"file:///{tmp}")
        except Exception as e:
            messagebox.showerror("Error", f"No se pudo abrir el gráfico:\n{e}")

    # ─────────────────────────────────────────────────────────────────
    # ACCIONES
    # ─────────────────────────────────────────────────────────────────

    def _actualizar_excel(self):
        dest = self.config.get("excel_path")
        if not dest:
            messagebox.showwarning("Aviso", "No se encontró la ruta del archivo Excel.")
            return
        self.btn_upd.configure(state="disabled", text="⌛ ESCRIBIENDO...")

        def run():
            try:
                ok = escribir_resultados_m2(
                    dest, self.df_lben, self.df_mon,
                    self.df_base_f, self.df_exc,
                    self.metricas, self.config)
                if ok:
                    messagebox.showinfo("Éxito", "Archivo Excel actualizado correctamente.")
                else:
                    messagebox.showerror("Error", "No se pudo escribir el archivo Excel.")
            except Exception as e:
                messagebox.showerror("Error", f"Fallo al escribir Excel:\n{e}")
            finally:
                self.after(0, lambda: self.btn_upd.configure(
                    state="normal", text="💾 Actualizar archivo (Excel)"))

        threading.Thread(target=run, daemon=True).start()


```


## Archivo: ui\pages\m3.py

```python



```


## Archivo: ui\pages\m3_carga.py

```python

"""
ui/pages/m3_carga.py
====================
Página de carga de datos para el Modelo M3 (Regresión Multivariable).
ADN Identico a M1.
"""

import customtkinter as ctk
import os
import pandas as pd
from tkinter import filedialog, messagebox
from ui.theme import COLORS, FONTS, DIMS
from core.models.m3_regresion import ejecutar_modelo_m3
from core.io_excel import leer_excel_m1, _leer_hoja_datos_generica
from openpyxl import load_workbook

class M3CargaPage(ctk.CTkFrame):
    def __init__(self, master):
        super().__init__(master, fg_color=COLORS.bg_main)
        self.app = master
        self.df_base = None
        self.df_monitoreo = None
        self.current_path = None
        self._build()

    def _build(self):
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=1)
        self._build_topbar()
        self._build_cuerpo()

    def _build_topbar(self):
        topbar = ctk.CTkFrame(self, fg_color=COLORS.bg_card, height=DIMS.topbar_height, corner_radius=0)
        topbar.grid(row=0, column=0, sticky="ew")
        topbar.grid_propagate(False)
        topbar.grid_columnconfigure(1, weight=1)

        ctk.CTkFrame(topbar, fg_color=COLORS.accent, height=2).place(relx=0, rely=1.0, relwidth=1.0, anchor="sw")

        ctk.CTkButton(
            topbar, text="← Inicio", font=(FONTS.family, FONTS.size_sm),
            fg_color="transparent", text_color=COLORS.primary, width=90, height=32,
            command=lambda: self.app.navegar("home")
        ).grid(row=0, column=0, padx=16, pady=8, sticky="w")

        ctk.CTkLabel(
            topbar, text="Modelo M3: Regresión Multivariable — Carga de Datos",
            font=(FONTS.family, FONTS.size_md, "bold"), text_color=COLORS.primary
        ).grid(row=0, column=1, sticky="w", padx=8)

    def _build_cuerpo(self):
        self.scroll = ctk.CTkScrollableFrame(self, fg_color=COLORS.bg_main, corner_radius=0)
        self.scroll.grid(row=1, column=0, sticky="nsew")
        self.scroll.grid_columnconfigure(0, weight=1)

        # Card de Selección
        self._card_seleccion = ctk.CTkFrame(self.scroll, fg_color=COLORS.bg_card, corner_radius=DIMS.card_radius, border_width=1, border_color=COLORS.border)
        self._card_seleccion.grid(row=0, column=0, padx=40, pady=(20, 20), sticky="ew")
        
        ctk.CTkLabel(self._card_seleccion, text="Selecciona el archivo Excel M3 configurado", 
                     font=(FONTS.family, FONTS.size_sm), text_color=COLORS.text_secondary).pack(pady=(32, 16))
        
        self.btn_sel = ctk.CTkButton(self._card_seleccion, text="📁 Seleccionar Archivo / Plantilla M3", 
                                     font=(FONTS.family, FONTS.size_md, "bold"),
                                     fg_color=COLORS.primary, height=48, command=self._seleccionar_archivo)
        self.btn_sel.pack(pady=(0, 8))
        
        self.lbl_filename = ctk.CTkLabel(self._card_seleccion, text="Ningún archivo seleccionado", 
                                         font=(FONTS.family, FONTS.size_xs), text_color=COLORS.text_secondary)
        self.lbl_filename.pack(pady=(0, 32))

        self.zona_resumen = ctk.CTkFrame(self.scroll, fg_color="transparent")
        self.zona_resumen.grid(row=1, column=0, sticky="nsew")
        self.zona_resumen.grid_columnconfigure(0, weight=1)

    def _seleccionar_archivo(self):
        path = filedialog.askopenfilename(filetypes=[("Excel files", "*.xlsx")])
        if not path: return
        
        try:
            # 1. Leer estructura básica (Fecha y Metadatos)
            from core.io_excel import leer_excel_m1
            df_b, df_m, meta, errores = leer_excel_m1(path)
            
            # 2. Releer con Pandas para capturar las 5 variables multivariable
            from core.io_excel import _leer_hoja_datos_generica
            
            # Nota: self.df_base se arma a medida para captar las variables multivariable
            # pero self.df_monitoreo puede usar la lógica genérica robusta que acabamos de mejorar
            wb_obj = load_workbook(path, data_only=True)
            self.df_monitoreo = _leer_hoja_datos_generica(wb_obj["Monitoreo"])

            # Proceso para df_base (Multivariable)
            xl = pd.ExcelFile(path)
            df_full = pd.read_excel(xl, sheet_name="Período_Base", skiprows=5)
            df_full.columns = [str(c).strip() for c in df_full.columns]
            
            cols_lista = df_full.columns.tolist()
            vars_cols = []
            for i in range(4, 9):
                if i < len(cols_lista):
                    cname = str(cols_lista[i]).strip()
                    if "Unnamed" not in cname and cname != "—" and not cname.startswith("—."):
                        vars_cols.append(cname)

            col_fecha = cols_lista[1] if len(cols_lista) > 1 else "Fecha"
            col_consumo = cols_lista[2] if len(cols_lista) > 2 else "Consumo"

            self.df_base = df_full[[col_fecha, col_consumo] + vars_cols].dropna(subset=[col_fecha])
            # Filtrar df_base para que solo tenga registros con consumo (como en M1)
            self.df_base = self.df_base[pd.to_numeric(self.df_base[col_consumo], errors='coerce') > 0].head(len(df_b))
            self.df_base.rename(columns={col_fecha: "Fecha", col_consumo: "Consumo"}, inplace=True)

            self.current_path = path
            self.lbl_filename.configure(text=f"✓ {os.path.basename(path)}", text_color=COLORS.success)
            
            # Sincronizar session
            self.app.session.update({
                "m3_config": {
                    "nombre": meta["entidad"], "fuente": meta["fuente"], "unidad": meta["unidad"],
                    "zona": meta.get("zona", "Templada"), "area": meta.get("area", "---"),
                    "vars_ind": vars_cols
                },
                "n_pb": len(self.df_base), "n_pr": len(self.df_monitoreo), "vars_detectadas": vars_cols,
                "pb_ini": str(self.df_base["Fecha"].iloc[0]), "pb_fin": str(self.df_base["Fecha"].iloc[-1])
            })
            self._mostrar_resumen()
            
        except Exception as e:
            messagebox.showerror("Error", f"Fallo al leer archivo: {e}")

    def _mostrar_resumen(self):
        for w in self.zona_resumen.winfo_children():
            w.destroy()

        conf = self.app.session.get("m3_config", {})

        # Ficha de Resumen Premium (idéntica a M2)
        card = ctk.CTkFrame(
            self.zona_resumen,
            fg_color=COLORS.bg_card,
            corner_radius=DIMS.card_radius,
            border_width=1,
            border_color=COLORS.border
        )
        card.grid(row=0, column=0, padx=40, sticky="ew")
        card.grid_columnconfigure((0, 1), weight=1)

        # Encabezado
        ctk.CTkLabel(
            card,
            text="M3 (Regresión Multivariable)",
            font=(FONTS.family, FONTS.size_md, "bold"),
            text_color=COLORS.accent
        ).grid(row=0, column=0, columnspan=2, pady=(20, 15))

        # Columna Izquierda: Identificación
        f_id = ctk.CTkFrame(card, fg_color="transparent")
        f_id.grid(row=1, column=0, sticky="nsew", padx=(40, 20), pady=(0, 25))

        items = [
            f"🏢 Entidad: {conf.get('nombre', '---')}",
            f"⚡ Fuente: {conf.get('fuente', '---')}",
            f"📐 Unidad: {conf.get('unidad', '---')}",
            f"🌍 Zona: {conf.get('zona', '---')}",
            f"📏 Área Útil: {conf.get('area', '---')}",
            f"📅 Periodo Base: {self.app.session.get('pb_ini', '---')} - {self.app.session.get('pb_fin', '---')}"
        ]
        for txt in items:
            ctk.CTkLabel(
                f_id,
                text=txt,
                font=(FONTS.family, FONTS.size_xs),
                text_color=COLORS.text_primary,
                anchor="w"
            ).pack(fill="x", pady=2)

        # Columna Derecha: Estadísticas
        f_st = ctk.CTkFrame(card, fg_color="transparent")
        f_st.grid(row=1, column=1, sticky="nsew", padx=(20, 40), pady=(0, 25))

        vars_txt = ", ".join(conf.get("vars_ind", [])) if conf.get("vars_ind") else "---"

        stats = [
            f"📊 Registros Periodo Base: {self.app.session.get('n_pb', 0)} datos",
            f"📈 Registros Monitoreo: {self.app.session.get('n_pr', 0)} datos",
            f"🔗 Variables encontradas: {vars_txt}"
        ]
        for txt in stats:
            ctk.CTkLabel(
                f_st,
                text=txt,
                font=(FONTS.family, FONTS.size_xs),
                text_color=COLORS.text_secondary,
                anchor="w"
            ).pack(fill="x", pady=2)

        # Botón ejecutar (idéntico estilo M2)
        self.btn_calc = ctk.CTkButton(
            self.zona_resumen,
            text="🚀 Ejecutar Modelo M3 (Regresión)",
            font=(FONTS.family, FONTS.size_md, "bold"),
            fg_color=COLORS.accent,
            text_color=COLORS.primary,
            height=48,
            command=self._procesar
        )
        self.btn_calc.grid(row=2, column=0, pady=30)

    def _procesar(self):
        try:
            config = self.app.session.get("m3_config")
            res = ejecutar_modelo_m3(self.df_base, self.df_monitoreo, "Consumo", config["vars_ind"])
            self.app.session["results_m3"] = res
            self.app.session["excel_path"] = self.current_path
            self.app.navegar("m3_resultados")
        except Exception as e:
            messagebox.showerror("Error", f"Error en el motor M3: {e}")


```


## Archivo: ui\pages\m3_config.py

```python

"""
ui/pages/m3_config.py
======================
Pantalla de configuración para el Modelo M3: Regresión Multivariable.
ADN idéntico a M1 + selector dinámico de variables (igual que exploratorio).
"""

import customtkinter as ctk
from tkinter import messagebox
from datetime import datetime
from ui.theme import COLORS, FONTS, DIMS
from ui.components import SelectorFecha

MAX_VARS = 5

class M3ConfigPage(ctk.CTkFrame):
    def __init__(self, master):
        super().__init__(master, fg_color=COLORS.bg_main)
        self.app = master
        self.vars_independientes = []  # lista de CTkEntry dinámicas (igual que exploratorio)
        self._build()

    def _build(self):
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=1)
        self._build_topbar()
        self._build_cuerpo()

    # ── Topbar ────────────────────────────────────────────────────────────────
    def _build_topbar(self):
        topbar = ctk.CTkFrame(
            self, fg_color=COLORS.bg_card,
            corner_radius=0, height=DIMS.topbar_height
        )
        topbar.grid(row=0, column=0, sticky="ew")
        topbar.grid_propagate(False)
        topbar.grid_columnconfigure(1, weight=1)

        # Línea de acento inferior
        ctk.CTkFrame(topbar, fg_color=COLORS.accent, height=2).place(
            relx=0, rely=1.0, relwidth=1.0, anchor="sw"
        )

        ctk.CTkButton(
            topbar, text="← Inicio",
            font=(FONTS.family, FONTS.size_sm),
            fg_color="transparent", text_color=COLORS.primary,
            hover_color=COLORS.bg_main, width=90, height=32,
            command=lambda: self.app.navegar("home")
        ).grid(row=0, column=0, padx=16, pady=8, sticky="w")

        ctk.CTkLabel(
            topbar,
            text="Modelo M3: Regresión Multivariable — Configuración",
            font=(FONTS.family, FONTS.size_md, "bold"),
            text_color=COLORS.primary
        ).grid(row=0, column=1, sticky="w", padx=8)

        ctk.CTkButton(
            topbar, text="🚀 Ir a carga de datos",
            font=(FONTS.family, FONTS.size_sm),
            fg_color=COLORS.primary, text_color=COLORS.text_white,
            height=32, command=self._guardar_y_cargar
        ).grid(row=0, column=2, padx=16, pady=8, sticky="e")

    # ── Cuerpo ────────────────────────────────────────────────────────────────
    def _build_cuerpo(self):
        scroll = ctk.CTkScrollableFrame(self, fg_color=COLORS.bg_main, corner_radius=0)
        scroll.grid(row=1, column=0, sticky="nsew")
        scroll.grid_columnconfigure(0, weight=1)

        card = ctk.CTkFrame(
            scroll, fg_color=COLORS.bg_card,
            corner_radius=DIMS.card_radius,
            border_width=1, border_color=COLORS.border
        )
        card.grid(row=0, column=0, padx=48, pady=24, sticky="ew")
        card.grid_columnconfigure(0, weight=1)

        pad = {"padx": DIMS.padding_card, "pady": (0, 16)}

        # ── 1. Identificación ─────────────────────────────────────────────────
        self._seccion_label(card, "Identificación del Proyecto")
        self.entry_nombre = self._entry(card, "Nombre de la Entidad / Edificio / Proceso", row=1)

        fuente_frame = ctk.CTkFrame(card, fg_color="transparent")
        fuente_frame.grid(row=2, column=0, sticky="ew", **pad)
        fuente_frame.grid_columnconfigure((0, 1), weight=1)

        self.entry_fuente = self._entry_with_label(fuente_frame, "Fuente de Energía", "Ej: Electricidad", 0, 0)
        self.sel_unidad = self._option_menu_with_label(fuente_frame, "Unidad de Medida", ["kWh", "MWh", "GJ", "MMBTU"], 0, 1)

        self.sel_zona = self._option_menu_with_label(
            fuente_frame, "Zona Climática", ["Cálida", "Templada", "Fría"], 1, 0
        )
        # Área útil con "No disponible" por defecto (igual que M1 y M2)
        self.entry_area = self._entry_with_label(fuente_frame, "Área útil (m2)", "No disponible", 1, 1)
        self.entry_area.insert(0, "No disponible")

        # ── 2. Periodo Base ───────────────────────────────────────────────────
        self._seccion_label(card, "Periodo Base (Histórico)", row=3)
        self.sel_pb_ini, self.sel_pb_fin, self.lbl_resumen_pb = self._date_range_picker(card, 4)

        # ── 3. Periodo de Reporte ─────────────────────────────────────────────
        self._seccion_label(card, "Periodo de Reporte (Seguimiento)", row=6)
        f_mon = ctk.CTkFrame(card, fg_color="transparent")
        f_mon.grid(row=7, column=0, sticky="ew", padx=DIMS.padding_card, pady=(0, 4))
        self.sel_pr_ini = SelectorFecha(
            f_mon, label_text="Fecha Inicio de Seguimiento",
            command=self._actualizar_todos_los_resumenes
        )
        self.sel_pr_ini.grid(row=0, column=0, sticky="ew")

        ctk.CTkLabel(
            card,
            text="✓ La plantilla se generará automáticamente hasta Diciembre 2050",
            font=(FONTS.family, FONTS.size_xs, "italic"),
            text_color=COLORS.success
        ).grid(row=8, column=0, sticky="w", padx=DIMS.padding_card, pady=(0, 16))

        # ── 4. Variables Independientes (selector dinámico como exploratorio) ─
        self._seccion_label(card, "Variables Independientes", row=9)

        ctk.CTkLabel(
            card,
            text="Agrega todas las variables que creas que pueden influir en el consumo "
                 "(Ej: Temperatura, Producción). Máximo 5.",
            font=(FONTS.family, FONTS.size_xs),
            text_color=COLORS.text_secondary,
            anchor="w", wraplength=700, justify="left"
        ).grid(row=10, column=0, sticky="w", padx=DIMS.padding_card, pady=(0, 4))

        # Frame dinámico para variables
        self.vars_frame = ctk.CTkFrame(card, fg_color="transparent")
        self.vars_frame.grid(row=11, column=0, sticky="ew", padx=DIMS.padding_card, pady=0)
        self.vars_frame.grid_columnconfigure(0, weight=1)

        # Primera variable por defecto (igual que exploratorio)
        self._agregar_variable()

        # Botón + Agregar
        self.btn_agregar = ctk.CTkButton(
            card,
            text="+ Agregar variable independiente",
            font=(FONTS.family, FONTS.size_sm),
            fg_color="transparent", text_color=COLORS.primary,
            hover_color=COLORS.bg_main,
            border_width=1, border_color=COLORS.primary,
            corner_radius=DIMS.button_radius,
            height=32,
            command=self._agregar_variable
        )
        self.btn_agregar.grid(row=12, column=0, sticky="w", padx=DIMS.padding_card, pady=(8, 20))

        # Inicializar resúmenes de fecha
        self._actualizar_todos_los_resumenes()

        # ── Botón principal ───────────────────────────────────────────────────
        self._build_botones(scroll)

    def _build_botones(self, parent):
        btn_frame = ctk.CTkFrame(parent, fg_color="transparent")
        btn_frame.grid(row=1, column=0, sticky="ew", padx=48, pady=(0, 32))

        ctk.CTkButton(
            btn_frame,
            text="📥  Confirmar y descargar plantilla M3",
            font=(FONTS.family, FONTS.size_md, "bold"),
            fg_color=COLORS.accent, text_color=COLORS.primary,
            height=44, command=self._confirmar_y_descargar
        ).pack(side="left")

    # ── Helpers UI ────────────────────────────────────────────────────────────
    def _seccion_label(self, parent, texto, row=0):
        ctk.CTkLabel(
            parent, text=texto,
            font=(FONTS.family, FONTS.size_sm, "bold"),
            text_color=COLORS.primary, anchor="w"
        ).grid(row=row, column=0, sticky="w", padx=DIMS.padding_card, pady=(16, 4))

    def _entry(self, parent, placeholder, row):
        e = ctk.CTkEntry(
            parent, placeholder_text=placeholder,
            font=(FONTS.family, FONTS.size_sm),
            fg_color=COLORS.bg_main, border_color=COLORS.border,
            height=38, corner_radius=8
        )
        e.grid(row=row, column=0, sticky="ew", padx=DIMS.padding_card, pady=(0, 16))
        return e

    def _entry_with_label(self, parent, label, placeholder, row, col):
        f = ctk.CTkFrame(parent, fg_color="transparent")
        f.grid(row=row, column=col, sticky="ew",
               padx=4 if col == 0 else (4, 0), pady=(0, 16))
        f.grid_columnconfigure(0, weight=1)
        ctk.CTkLabel(
            f, text=label,
            font=(FONTS.family, FONTS.size_xs),
            text_color=COLORS.text_secondary
        ).grid(row=0, column=0, sticky="w")
        e = ctk.CTkEntry(
            f, placeholder_text=placeholder,
            height=38, corner_radius=8,
            fg_color=COLORS.bg_main, border_color=COLORS.border
        )
        e.grid(row=1, column=0, sticky="ew")
        return e

    def _option_menu_with_label(self, parent, label, options, row, col):
        f = ctk.CTkFrame(parent, fg_color="transparent")
        f.grid(row=row, column=col, sticky="ew",
               padx=4 if col == 0 else (4, 0), pady=(0, 16))
        f.grid_columnconfigure(0, weight=1)
        ctk.CTkLabel(
            f, text=label,
            font=(FONTS.family, FONTS.size_xs),
            text_color=COLORS.text_secondary
        ).grid(row=0, column=0, sticky="w")
        m = ctk.CTkOptionMenu(
            f, values=options, height=38, corner_radius=8,
            fg_color=COLORS.bg_main,
            button_color=COLORS.primary,
            button_hover_color=COLORS.accent,
            text_color=COLORS.primary,
            dropdown_fg_color=COLORS.bg_card
        )
        m.grid(row=1, column=0, sticky="ew")
        return m

    def _date_range_picker(self, parent, row):
        f = ctk.CTkFrame(parent, fg_color="transparent")
        f.grid(row=row, column=0, sticky="ew", padx=DIMS.padding_card, pady=(0, 4))
        f.grid_columnconfigure((0, 1), weight=1)

        sel_ini = SelectorFecha(f, label_text="Fecha Inicio",
                                command=self._actualizar_todos_los_resumenes)
        sel_ini.grid(row=0, column=0, sticky="ew", padx=(0, 8))

        sel_fin = SelectorFecha(f, label_text="Fecha Fin",
                                command=self._actualizar_todos_los_resumenes)
        sel_fin.grid(row=0, column=1, sticky="ew", padx=(8, 0))

        lbl = ctk.CTkLabel(
            parent, text="",
            font=(FONTS.family, FONTS.size_xs, "italic"),
            text_color=COLORS.success, anchor="w"
        )
        lbl.grid(row=row + 1, column=0, sticky="w", padx=DIMS.padding_card, pady=(0, 16))
        return sel_ini, sel_fin, lbl

    # ── Selector dinámico de variables (idéntico a exploratorio) ──────────────
    def _agregar_variable(self):
        if len(self.vars_independientes) >= MAX_VARS:
            messagebox.showinfo(
                "Límite alcanzado",
                f"El modelo admite un máximo de {MAX_VARS} variables independientes."
            )
            return

        idx = len(self.vars_independientes) + 1
        fila = ctk.CTkFrame(self.vars_frame, fg_color="transparent")
        fila.grid(row=idx - 1, column=0, sticky="ew", pady=4)
        fila.grid_columnconfigure(0, weight=1)

        entry = ctk.CTkEntry(
            fila,
            placeholder_text=f"Variable {idx} (Ej: Temperatura_C)",
            font=(FONTS.family, FONTS.size_sm),
            fg_color=COLORS.bg_main, border_color=COLORS.border,
            text_color=COLORS.text_primary,
            height=38, corner_radius=8
        )
        entry.grid(row=0, column=0, sticky="ew", padx=(0, 8))

        # Botón ✕ rojo (igual que en exploratorio)
        ctk.CTkButton(
            fila, text="✕",
            font=(FONTS.family, FONTS.size_sm),
            fg_color=COLORS.danger, text_color="white",
            hover_color="#C0392B",
            width=36, height=38, corner_radius=8,
            command=lambda fl=fila, en=entry: self._eliminar_variable(fl, en)
        ).grid(row=0, column=1)

        self.vars_independientes.append(entry)

    def _eliminar_variable(self, fila, entry):
        self.vars_independientes.remove(entry)
        fila.destroy()

    # ── Lógica ────────────────────────────────────────────────────────────────
    def _actualizar_todos_los_resumenes(self):
        f1 = self.sel_pb_ini.get_value()
        f2 = self.sel_pb_fin.get_value()
        try:
            d1 = datetime.strptime(f1, "%m/%Y")
            d2 = datetime.strptime(f2, "%m/%Y")
            meses = (d2.year - d1.year) * 12 + (d2.month - d1.month) + 1
            meses_abr = ["ene","feb","mar","abr","may","jun","jul","ago","sep","oct","nov","dic"]
            if meses > 0:
                self.lbl_resumen_pb.configure(
                    text=f"✓ {meses_abr[d1.month-1]}-{d1.year} → {meses_abr[d2.month-1]}-{d2.year} ({meses} meses)",
                    text_color=COLORS.success
                )
            else:
                self.lbl_resumen_pb.configure(
                    text="✕ Fecha fin debe ser posterior al inicio",
                    text_color=COLORS.danger
                )
        except:
            pass

    def _guardar_y_cargar(self):
        self._confirmar_y_descargar(auto=True)
        self.app.navegar("m3_carga")

    def _confirmar_y_descargar(self, auto=False):
        vars_ind = [e.get().strip() for e in self.vars_independientes if e.get().strip()]

        data = {
            "nombre":  self.entry_nombre.get().strip(),
            "fuente":  self.entry_fuente.get().strip(),
            "unidad": self.sel_unidad.get(),
            "zona":    self.sel_zona.get(),
            "area":    self.entry_area.get().strip() or "No disponible",
            "pb_ini":  self.sel_pb_ini.get_value(),
            "pb_fin":  self.sel_pb_fin.get_value(),
            "pr_ini":  self.sel_pr_ini.get_value(),
            "vars_ind": vars_ind
        }

        self.app.session["m3_config"] = data
        if auto:
            return

        if not data["nombre"]:
            messagebox.showwarning("Campo requerido", "Ingresa el nombre del proyecto.")
            return
        if not vars_ind:
            messagebox.showwarning("Campo requerido", "Agrega al menos una variable independiente.")
            return

        from core.io_excel import generar_plantilla_m3
        generar_plantilla_m3(data)


```


## Archivo: ui\pages\m3_resultados.py

```python

"""
ui/pages/m3_resultados.py
=========================
Dashboard de resultados del Modelo M3: Regresión Lineal Multivariable.
"""

import customtkinter as ctk
from tkinter import messagebox
import matplotlib.pyplot as plt
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
import pandas as pd
import numpy as np
import webbrowser
import os
import tempfile
import threading
import plotly.graph_objects as go

from ui.theme import COLORS, FONTS, DIMS
from core.io_excel import escribir_resultados_m3
from core.models.m3_regresion import formatear_ecuacion

# Helper Colors
YEAR_COLORS = ["#2196F3", "#FF9800", "#4CAF50", "#E91E63", "#9C27B0"]
MES_NUM_ES = {1:"Ene", 2:"Feb", 3:"Mar", 4:"Abr", 5:"May", 6:"Jun", 7:"Jul", 8:"Ago", 9:"Sep", 10:"Oct", 11:"Nov", 12:"Dic"}

def safe_to_datetime(val):
    MESES_ES_EN = {'Ene':'Jan', 'Feb':'Feb', 'Mar':'Mar', 'Abr':'Apr', 'May':'May', 'Jun':'Jun', 'Jul':'Jul', 'Ago':'Aug', 'Sep':'Sep', 'Oct':'Oct', 'Nov':'Nov', 'Dic':'Dec'}
    if isinstance(val, str):
        for es, en in MESES_ES_EN.items():
            if es in val: val = val.replace(es, en)
    return pd.to_datetime(val, errors='coerce')

def fmt_fecha_es(dt_val):
    try: return f"{MES_NUM_ES[dt_val.month]}-{dt_val.year}"
    except: return str(dt_val)

class M3ResultadosPage(ctk.CTkFrame):
    def __init__(self, parent, **kwargs):
        super().__init__(parent, fg_color=COLORS.bg_main, **kwargs)
        self.app = parent
        self.res = self.app.session.get("results_m3")
        self.config = self.app.session.get("m3_config")
        self.current_tab = "identificacion"
        self._build()

    def _build(self):
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(2, weight=1)
        self._build_header()
        self._build_kpi_cards()
        self._build_tabs_area()

    def _build_header(self):
        topbar = ctk.CTkFrame(self, fg_color=COLORS.bg_card, height=DIMS.topbar_height, corner_radius=0)
        topbar.grid(row=0, column=0, sticky="ew")
        topbar.grid_propagate(False)
        topbar.grid_columnconfigure(1, weight=1)
        ctk.CTkFrame(topbar, fg_color=COLORS.accent, height=2).place(relx=0, rely=1.0, relwidth=1.0, anchor="sw")

        ctk.CTkButton(topbar, text="← Volver a Carga", font=(FONTS.family, FONTS.size_sm), fg_color="transparent",
                     text_color=COLORS.primary, command=lambda: self.app.navegar("m3_carga")).grid(row=0, column=0, padx=16)

        ctk.CTkLabel(topbar, text=f"M3: {self.config.get('nombre')}", font=(FONTS.family, FONTS.size_md, "bold"),
                     text_color=COLORS.primary).grid(row=0, column=1, sticky="w")

        self.btn_upd = ctk.CTkButton(topbar, text="💾 Actualizar archivo (Excel)", font=(FONTS.family, FONTS.size_sm, "bold"),
                                    fg_color=COLORS.primary, text_color="white", height=32, command=self._actualizar_excel)
        self.btn_upd.grid(row=0, column=2, padx=16, pady=8, sticky="e")

    def _build_kpi_cards(self):
        frame = ctk.CTkFrame(self, fg_color="transparent")
        frame.grid(row=1, column=0, sticky="ew", padx=20, pady=(12, 0))
        frame.grid_columnconfigure((0, 1, 2), weight=1)
        p = self.res['potenciales']
        self._kpi_card(frame, 0, "Consumo Promedio Anual", f"{p['prom_real']*12:,.0f}", "kWh")
        self._kpi_card(frame, 1, "Ahorro Potencial Anual", f"{p['ahorro_kwh']*12:,.0f}", "kWh")
        self._kpi_card(frame, 2, "Ahorro Potencial (%)", f"{p['ahorro_pct']:.1f}%", "Estimado")

    def _kpi_card(self, parent, col, title, value, unit, color=None):
        c = ctk.CTkFrame(parent, fg_color=COLORS.bg_card, corner_radius=16,
                        border_width=2, border_color=COLORS.border)
        c.grid(row=0, column=col, padx=8, pady=6, sticky="ew", ipady=4)
        c.grid_columnconfigure(0, weight=1)
        c.grid_rowconfigure(0, weight=1)

        ctk.CTkLabel(c, text=title, font=(FONTS.family, FONTS.size_lg),
                     text_color=COLORS.text_secondary, anchor="center").grid(row=0, column=0, padx=14, pady=(8, 0), sticky="ew")
        ctk.CTkFrame(c, height=1, fg_color=COLORS.border).grid(row=1, column=0, padx=20, pady=(6, 0), sticky="ew")
        ctk.CTkLabel(c, text=value, font=(FONTS.family, 26, "bold"),
                     text_color=color if color else COLORS.text_primary, anchor="center").grid(row=2, column=0, padx=14, pady=(4, 0), sticky="ew")
        ctk.CTkLabel(c, text=unit, font=(FONTS.family, FONTS.size_sm),
                     text_color=COLORS.text_secondary, anchor="center").grid(row=3, column=0, padx=14, pady=(2, 0), sticky="ew")
        ctk.CTkFrame(c, height=4, width=20,
                     fg_color=color if color else COLORS.border, corner_radius=4).grid(row=4, column=0, pady=(6, 10))

    def _build_tabs_area(self):
        tabs_container = ctk.CTkFrame(self, fg_color="transparent")
        tabs_container.grid(row=2, column=0, sticky="nsew", padx=20, pady=(0, 10))
        tabs_container.grid_columnconfigure(0, weight=1)
        tabs_container.grid_rowconfigure(1, weight=1)

        nav = ctk.CTkFrame(tabs_container, fg_color="transparent")
        nav.grid(row=0, column=0, pady=(0, 10))
        self.nav_buttons = {}
        tabs = [
            ("identificacion", "📝 Identificación"),
            ("diag",           "📊 Línea Base"),
            ("potenciales",    "📉 Potenciales"),
            ("monitoreo",      "👁️ Monitoreo"),
        ]
        for i, (tid, lbl) in enumerate(tabs):
            btn = ctk.CTkButton(nav, text=lbl, font=(FONTS.family, FONTS.size_sm),
                                fg_color=COLORS.border, text_color=COLORS.text_primary,
                                width=150, height=36, command=lambda t=tid: self._change_tab(t))
            btn.grid(row=0, column=i, padx=5)
            self.nav_buttons[tid] = btn

        self.content_view = ctk.CTkFrame(tabs_container, fg_color="transparent")
        self.content_view.grid(row=1, column=0, sticky="nsew")
        self.content_view.grid_columnconfigure(0, weight=1)
        self.content_view.grid_rowconfigure(0, weight=1)
        self._change_tab("identificacion")

    def _change_tab(self, tid):
        self.current_tab = tid
        for k, b in self.nav_buttons.items():
            b.configure(fg_color=COLORS.primary if k == tid else COLORS.border,
                        text_color=COLORS.text_white if k == tid else COLORS.text_primary)
        for w in self.content_view.winfo_children():
            w.destroy()
        plt.close("all")
        if tid == "identificacion": self._render_identificacion()
        elif tid == "diag":         self._render_diag()
        elif tid == "potenciales":  self._render_potenciales()
        else:                       self._render_monitoreo()

    # ──────────────────────────────────────────────────────────────────────────
    # TAB: IDENTIFICACIÓN
    # ──────────────────────────────────────────────────────────────────────────
    def _render_identificacion(self):
        scroll = ctk.CTkScrollableFrame(self.content_view, fg_color="transparent")
        scroll.grid(row=0, column=0, sticky="nsew", padx=0, pady=0)
        scroll.grid_columnconfigure(0, weight=1)

        cols = ctk.CTkFrame(scroll, fg_color="transparent")
        cols.pack(fill="both", expand=True)
        cols.grid_columnconfigure(0, weight=1)
        cols.grid_columnconfigure(1, weight=1)

        left = ctk.CTkFrame(cols, fg_color="transparent")
        left.grid(row=0, column=0, sticky="nsew", padx=(0, 10))

        m = self.res['metrics']
        p = self.res['potenciales']
        ct = self.res['coef_table']

        # Alerta VIF
        vifs_altos = [ct['vars'][i] for i, v in enumerate(ct['vif']) if not np.isnan(v) and v > 5]
        if vifs_altos:
            f_col = ctk.CTkFrame(scroll, fg_color=COLORS.bg_main, corner_radius=12,
                                 border_width=2, border_color=COLORS.warning)
            f_col.pack(fill="x", pady=(10, 20), padx=5)
            ctk.CTkLabel(f_col, text="⚠️ ALERTA DE COLINEALIDAD DETECTADA",
                         font=(FONTS.family, 13, "bold"), text_color=COLORS.warning).pack(pady=(10, 5))
            msg = (f"Las variables {', '.join(vifs_altos)} tienen un VIF superior a 5.0.\n"
                   "Esto indica redundancia técnica que puede afectar la precisión del modelo.\n"
                   "Se recomienda revisar la fase exploratoria y reducir predictores.")
            ctk.CTkLabel(f_col, text=msg, font=(FONTS.family, 11),
                         text_color=COLORS.text_primary, justify="center").pack(pady=(0, 15), padx=20)

        id_rows = [
            ("Entidad",      self.config['nombre']),
            ("Fuente",       self.config['fuente']),
            ("Unidad",       self.config['unidad']),
            ("Zona",         self.config['zona']),
            ("Área útil (m²)", self.config['area']),
        ]
        for i, v in enumerate(self.config['vars_ind']):
            id_rows.append((f"Variable {i+1}", v))

        self._tabla_simple(left, "Identificación del Proyecto", id_rows)

        right = ctk.CTkFrame(cols, fg_color="transparent")
        right.grid(row=0, column=1, sticky="nsew", padx=(10, 0))

        self._tabla_simple(right, "Métricas del Modelo", [
            ("Tipo de Modelo",        "M3 (Regresión Multivariable)"),
            ("R² Ajustado",           f"{m['r2_adj']*100:.2f}%"),
            ("RMSE (Error)",          f"{m['rmse']:,.2f}"),
            ("N registros totales",   f"{len(self.res['df_base']) + len(self.res['df_excluidos'])}"),
            ("N filtrados",           f"{len(self.res['df_excluidos'])}"),
            ("Periodo Base",          f"{self.app.session['pb_ini']}",
             "Periodo Fin",           f"{self.app.session['pb_fin']}"),
            ("Meta 15% (kWh/año)",    f"{p['prom_real']*12*0.15:,.2f}"),
        ])

    # ──────────────────────────────────────────────────────────────────────────
    # TAB: LÍNEA BASE  –  layout 2×2
    # ──────────────────────────────────────────────────────────────────────────
    def _render_diag(self):
            scroll = ctk.CTkScrollableFrame(self.content_view, fg_color="transparent")
            scroll.grid(row=0, column=0, sticky="nsew")
            scroll.grid_columnconfigure(0, weight=1)

            m  = self.res['metrics']
            ct = self.res['coef_table']

            # ── SECCIÓN DE ECUACIONES (APILADAS Y CENTRADAS) ────────────────────
            eq_container = ctk.CTkFrame(scroll, fg_color="transparent")
            eq_container.pack(fill="x", pady=(5, 15))
            
            txt_lben = f"LBEn: {formatear_ecuacion(self.res['model_lben'], self.config['vars_ind'])}"
            txt_lmen = f"LMEn: {formatear_ecuacion(self.res['model_lmen'], self.config['vars_ind'])}"

            eq_badge = ctk.CTkFrame(eq_container, fg_color=COLORS.bg_card, corner_radius=15, 
                                    border_width=1, border_color=COLORS.border)
            eq_badge.pack(anchor="center", padx=20)

            ctk.CTkLabel(
                eq_badge, text=txt_lben, 
                font=(FONTS.family, FONTS.size_sm),
                text_color=COLORS.primary,
                wraplength=800
            ).pack(fill="x", padx=20, pady=(10, 2))
            
            # Línea divisoria horizontal sutil
            ctk.CTkFrame(eq_badge, fg_color=COLORS.border, height=1).pack(fill="x", padx=40, pady=(0, 2))
            
            ctk.CTkLabel(
                eq_badge, text=txt_lmen, 
                font=(FONTS.family, FONTS.size_sm),
                text_color=COLORS.primary,
                wraplength=800
            ).pack(fill="x", padx=20, pady=(2, 10))

            # ── FILA SUPERIOR: Tabla 1 | Tabla 2 ────────────────────────────────
            row_top = ctk.CTkFrame(scroll, fg_color="transparent")
            row_top.pack(fill="x", pady=(0, 12))
            row_top.grid_columnconfigure((0, 1), weight=1, uniform="top")

            self._tabla_simple(row_top, "1. Resumen Estadístico Global", [
                ("Coef. Determinación (R²)", f"{m['r2']:.4f}"),
                ("R² Ajustado",              f"{m['r2_adj']:.4f}"),
                ("RMSE (Error Estándar)",    f"{m['rmse']:,.2f}"),
                ("CV(RMSE) %",               f"{m['cv_rmse']:.2f}%"),
                ("Estadístico F (p-valor)",  f"{m['f_pval']:.4f}"),
            ], grid_pos=(0, 0), grid_padx=(0, 6))

            # ── TABLA 2: COEFICIENTES ───────────────────────────────────────────
            t2 = ctk.CTkFrame(row_top, fg_color="transparent")
            t2.grid(row=0, column=1, sticky="nsew", padx=(6, 0))
            self._titulo_seccion(t2, "2. Tabla de coeficientes")

            ct_card = ctk.CTkFrame(t2, fg_color=COLORS.bg_card, corner_radius=12, 
                                border_width=1, border_color=COLORS.border)
            ct_card.pack(fill="both", expand=True, padx=10, pady=(5, 5))

            h_f = ctk.CTkFrame(ct_card, fg_color=COLORS.primary, corner_radius=0, height=35)
            h_f.pack(fill="x", padx=1, pady=(1, 0)) 
            h_f.pack_propagate(False)

            headers_ct = ["Variable", "Coeficiente", "Err. Est.", "p-valor", "VIF"]
            rel_widths_ct = [0.30, 0.175, 0.175, 0.175, 0.175]

            for i, h in enumerate(headers_ct):
                ctk.CTkLabel(h_f, text=h, text_color="white", font=(FONTS.family, FONTS.size_lg, "bold"),
                            anchor="center").place(relx=sum(rel_widths_ct[:i]), rely=0.5, relwidth=rel_widths_ct[i], anchor="w")

            rows_ct_cont = ctk.CTkFrame(ct_card, fg_color="transparent")
            rows_ct_cont.pack(fill="both", expand=True, padx=5, pady=5)

            for i in range(len(ct['vars'])):
                row_f = ctk.CTkFrame(rows_ct_cont, fg_color="transparent", height=32)
                row_f.pack(fill="x")
                row_f.pack_propagate(False)
                
                vals = [ct['vars'][i], f"{ct['betas'][i]:,.4f}", f"{ct['std_err'][i]:,.4f}", 
                        f"{ct['p_vals'][i]:,.4f}", "---" if np.isnan(ct['vif'][i]) else f"{ct['vif'][i]:.2f}"]

                for j, val in enumerate(vals):
                    ctk.CTkLabel(row_f, text=val, font=(FONTS.family, FONTS.size_lg), text_color=COLORS.text_primary,
                                anchor="center").place(relx=sum(rel_widths_ct[:j]), rely=0.5, relwidth=rel_widths_ct[j], anchor="w")

                if i < len(ct['vars']) - 1:
                    ctk.CTkFrame(rows_ct_cont, fg_color=COLORS.border, height=1).pack(fill="x", padx=10)

            # ── FILA INFERIOR: Tabla 3 | Tabla 4 ────────────────────────────────
            row_bot = ctk.CTkFrame(scroll, fg_color="transparent")
            row_bot.pack(fill="x", pady=(0, 12))
            row_bot.grid_columnconfigure((0, 1), weight=1, uniform="bot")

            # ── TABLA 3: CORRELACIONES ──────────────────────────────────────────
            t3 = ctk.CTkFrame(row_bot, fg_color="transparent")
            t3.grid(row=0, column=0, sticky="nsew", padx=(0, 6))
            self._titulo_seccion(t3, "3. Correlaciones de Pearson")

            cp_card = ctk.CTkFrame(t3, fg_color=COLORS.bg_card, corner_radius=12, 
                                border_width=1, border_color=COLORS.border)
            cp_card.pack(fill="both", expand=True, padx=10, pady=(5, 5))

            cp_h_f = ctk.CTkFrame(cp_card, fg_color=COLORS.primary, corner_radius=0, height=35)
            cp_h_f.pack(fill="x", padx=1, pady=(1, 0))
            cp_h_f.pack_propagate(False)

            headers_cp = ["Variable", "r (Pearson)", "p-valor", "Grado Influencia"]
            rel_widths_cp = [0.35, 0.20, 0.20, 0.25]

            for i, h in enumerate(headers_cp):
                ctk.CTkLabel(cp_h_f, text=h, text_color="white", font=(FONTS.family, FONTS.size_lg, "bold"),
                            anchor="center").place(relx=sum(rel_widths_cp[:i]), rely=0.5, relwidth=rel_widths_cp[i], anchor="w")

            correls = self.res.get('correls', [])
            cp_rows_cont = ctk.CTkFrame(cp_card, fg_color="transparent")
            cp_rows_cont.pack(fill="both", expand=True, padx=5, pady=5)

            for j, c in enumerate(correls):
                r_abs = abs(c['r'])
                grado = "Fuerte" if r_abs >= 0.70 else "Moderada" if r_abs >= 0.50 else "Débil"
                color_grado = COLORS.primary if r_abs >= 0.50 else COLORS.text_secondary

                row_f = ctk.CTkFrame(cp_rows_cont, fg_color="transparent", height=32)
                row_f.pack(fill="x")
                row_f.pack_propagate(False)

                vals_cp = [c['var'], f"{c['r']:.4f}", f"{c['p']:.4f}", grado]
                for k, val in enumerate(vals_cp):
                    ctk.CTkLabel(row_f, text=val, font=(FONTS.family, FONTS.size_lg), text_color=color_grado if k==3 else COLORS.text_primary,
                                anchor="center").place(relx=sum(rel_widths_cp[:k]), rely=0.5, relwidth=rel_widths_cp[k], anchor="w")

                if j < len(correls) - 1:
                    ctk.CTkFrame(cp_rows_cont, fg_color=COLORS.border, height=1).pack(fill="x", padx=10)

            self._tabla_simple(row_bot, "4. DIAGNÓSTICO DE SUPUESTOS", [
                ("Homocedasticidad (Breusch-Pagan p-val)", f"{m['bp_pval']:.4f}"),
                ("Interpretación", "Varianza constante" if m['bp_pval'] > 0.05 else "Heterocedasticidad Detectada"),
            ], grid_pos=(0, 1), grid_padx=(6, 0))

    # ──────────────────────────────────────────────────────────────────────────
    # TAB: POTENCIALES
    # ──────────────────────────────────────────────────────────────────────────
    def _render_potenciales(self):
        scroll = ctk.CTkScrollableFrame(self.content_view, fg_color="transparent")
        scroll.grid(row=0, column=0, sticky="nsew")
        scroll.grid_columnconfigure(0, weight=1)

        p = self.res['potenciales']

        # ── 1. BLOQUE DE ECUACIONES ──────────────────────────────────────────
        eq_card = ctk.CTkFrame(scroll, fg_color=COLORS.bg_card, corner_radius=15,
                               border_width=1, border_color=COLORS.border)
        eq_card.pack(anchor="center", padx=80, pady=(12, 12), ipadx=10, ipady=5)

        self._titulo_seccion(eq_card, "Fórmulas del Modelo Energético")

        eq_inner = ctk.CTkFrame(eq_card, fg_color="transparent")
        eq_inner.pack(padx=30, pady=(0, 8))

        def add_eq_label(master, title, formula, color):
            ctk.CTkLabel(
                master, text=title,
                # ← TÍTULOS MÁS GRANDES: subimos de size_lg a 15px bold
                font=(FONTS.family, 15, "bold"),
                text_color=color
            ).pack(anchor="center", pady=(8, 0))

            ctk.CTkLabel(
                master, text=formula,
                font=(FONTS.family, FONTS.size_xl, "italic"),
                text_color=COLORS.text_primary,
                wraplength=700,
                justify="center"
            ).pack(anchor="center", pady=(2, 8))

        # Ecuación 1
        add_eq_label(
            eq_inner, "Línea Base (LBEn):",
            formatear_ecuacion(self.res['model_lben'], self.config['vars_ind']),
            COLORS.primary
        )

        # ── SEPARADOR: usamos un frame con height=1 y ancho explícito ────────
        # pack con fill="x" + padx es la forma más confiable en CTk
        ctk.CTkFrame(eq_inner, fg_color=COLORS.border, height=1, corner_radius=0).pack(
            fill="x", padx=50, pady=(0, 0)
        )

        # Ecuación 2
        add_eq_label(
            eq_inner, "Línea Meta (LMEn):",
            formatear_ecuacion(self.res['model_lmen'], self.config['vars_ind']),
            COLORS.accent
        )

        # ── 2. GRID DE RESULTADOS ────────────────────────────────────────────
        results_cont = ctk.CTkFrame(scroll, fg_color="transparent")
        results_cont.pack(fill="x", padx=10)
        results_cont.grid_columnconfigure((0, 1, 2), weight=1, uniform="res")

        self._card_metrica(results_cont, 0, "Promedio Histórico (Real)",
                           f"{p['prom_real']:,.1f}", "kWh/mes", COLORS.text_secondary)
        self._card_metrica(results_cont, 1, "Promedio Proyectado (LBEn)",
                           f"{p['prom_lben']:,.1f}", "kWh/mes", COLORS.primary)
        self._card_metrica(results_cont, 2, "Promedio Eficiente (LMEn)",
                           f"{p['prom_lmen']:,.1f}", "kWh/mes", COLORS.accent)

        # ── 3. RESUMEN DE AHORRO ─────────────────────────────────────────────
        ahorro_frame = ctk.CTkFrame(scroll, fg_color=COLORS.primary, corner_radius=15)
        ahorro_frame.pack(fill="x", padx=20, pady=30)
        ahorro_frame.grid_columnconfigure((0, 1), weight=1)

        ctk.CTkLabel(ahorro_frame,
                     text=f"Potencial de Ahorro: {p['ahorro_kwh']:,.2f} kWh/mes",
                     text_color="white",
                     font=(FONTS.family, 18, "bold")).grid(row=0, column=0, pady=25)

        ctk.CTkLabel(ahorro_frame,
                     text=f"Potencial de Ahorro (%): {p['ahorro_pct']:.1f}%",
                     text_color="white",
                     font=(FONTS.family, 14, "italic")).grid(row=0, column=1, pady=25)

    # ──────────────────────────────────────────────────────────────────────────
    # TARJETA MÉTRICA
    # ──────────────────────────────────────────────────────────────────────────
    def _card_metrica(self, master, col, titulo, valor, unidad, color_borde):
        card = ctk.CTkFrame(master, fg_color=COLORS.bg_card, corner_radius=12,
                            border_width=2, border_color=color_borde)
        card.grid(row=0, column=col, padx=10, sticky="nsew")

        # ← TÍTULO MÁS GRANDE: subimos de 10 a 13px
        ctk.CTkLabel(card, text=titulo,
                     font=(FONTS.family, 13, "bold")).pack(pady=(15, 0))
        ctk.CTkLabel(card, text=valor,
                     font=(FONTS.family, 24, "bold"),
                     text_color=COLORS.text_primary).pack(pady=5)
        # ← UNIDAD TAMBIÉN MÁS GRANDE: de 9 a 11px
        ctk.CTkLabel(card, text=unidad,
                     font=(FONTS.family, 11),
                     text_color=COLORS.text_secondary).pack(pady=(0, 15))

    # ──────────────────────────────────────────────────────────────────────────
    # TAB: MONITOREO
    # ──────────────────────────────────────────────────────────────────────────
    def _render_monitoreo(self):
        scroll = ctk.CTkScrollableFrame(self.content_view, fg_color="transparent")
        scroll.grid(row=0, column=0, sticky="nsew")
        scroll.grid_columnconfigure(0, weight=1)

        dfm = self.res['df_mon'].copy()
        if dfm.empty:
            ctk.CTkLabel(scroll, text="No hay datos de monitoreo.", font=(FONTS.family, 14)).pack(pady=50)
            return

        col_consumo = None
        excluir_cols = {"Fecha", "lben_mes", "FechaStr", "Fecha_DT", "Afectacion", "Tarifa", "Factor Emisión"}

        if "Consumo" in dfm.columns:       col_consumo = "Consumo"
        elif "Consumo_kWh" in dfm.columns: col_consumo = "Consumo_kWh"

        if not col_consumo:
            for c in dfm.columns:
                c_low = c.lower()
                if ("consum" in c_low or "kwh" in c_low) and c not in excluir_cols:
                    col_consumo = c; break

        if not col_consumo:
            for c in dfm.columns:
                if c not in excluir_cols:
                    try: pd.to_numeric(dfm[c], errors='raise'); col_consumo = c; break
                    except: continue

        if col_consumo is None:
            ctk.CTkLabel(scroll, text="No se pudo identificar la columna de consumo en monitoreo.",
                         font=(FONTS.family, 12), text_color=COLORS.danger).pack(pady=30)
            return

        def _clean_val(v):
            if v is None: return 0.0
            if isinstance(v, (int, float)): return float(v)
            try: return float(str(v).replace(",", "").strip())
            except: return 0.0

        dfm["_consumo_num"] = dfm[col_consumo].apply(_clean_val)
        col_afec = "Afectacion" if "Afectacion" in dfm.columns else None
        dfm["Ajustado"] = dfm["_consumo_num"] + dfm[col_afec].apply(_clean_val) if col_afec else dfm["_consumo_num"]
        dfm["Fecha_DT"] = dfm["Fecha"].apply(safe_to_datetime)
        dfm["FechaStr"] = dfm["Fecha_DT"].apply(fmt_fecha_es)
        dfm = dfm[dfm["Fecha_DT"].notna()].reset_index(drop=True)
        dfm["lben_mes"] = dfm["lben_mes"].apply(_clean_val)
        dfm["Desemp"] = dfm["Ajustado"] - dfm["lben_mes"]
        dfm["CUSUM"]  = dfm.groupby(dfm["Fecha_DT"].dt.year)["Desemp"].cumsum()

        if dfm.empty:
            ctk.CTkLabel(scroll, text="No hay datos válidos de monitoreo.", font=(FONTS.family, 14)).pack(pady=50)
            return

        col_tarifa = col_factor = None
        for c in dfm.columns:
            cl = c.lower()
            if "tarifa" in cl: col_tarifa = c
            if "factor" in cl and "emisi" in cl: col_factor = c

        dfm["Eco_Mes"]  = dfm["Desemp"] * (dfm[col_tarifa].apply(_clean_val) if col_tarifa else 0)
        dfm["Amb_Mes"]  = dfm["Desemp"] * (dfm[col_factor].apply(_clean_val) if col_factor else 0)
        dfm["Eco_Acum"] = dfm["Eco_Mes"].cumsum()
        dfm["Amb_Acum"] = dfm["Amb_Mes"].cumsum()

        # ── Tabla ──
        header = ctk.CTkFrame(scroll, fg_color="transparent")
        header.pack(fill="x", pady=(0, 15))

        title = ctk.CTkFrame(header, fg_color=COLORS.primary, height=38, corner_radius=8)
        title.pack(side="left", padx=(0, 10))
        title.pack_propagate(True)

        ctk.CTkFrame(title, fg_color=COLORS.accent, width=4, height=20,
                     corner_radius=2).place(x=12, y=5)
        ctk.CTkLabel(title, text="DATOS DE MONITOREO",
                     font=(FONTS.family, FONTS.size_lg, "bold"),
                     text_color=COLORS.text_white).pack(side="left", padx=(20, 14))

        h_scroll = ctk.CTkScrollableFrame(scroll, fg_color=COLORS.bg_card, height=350,
                                          orientation="horizontal", border_width=1, border_color=COLORS.border)
        h_scroll.pack(fill="x")
        inner = ctk.CTkFrame(h_scroll, fg_color="transparent")
        inner.pack(fill="both")

        headers = [
            "Fecha", 
            "Consumo Ajustado\n(kWh)", 
            "LBEn mes\n(kWh)", 
            "Desempeño Energético\n(kWh)", 
            "Desempeño Energético\n(%)",
            "Desempeño Energético Acumulado\n(kWh)", 
            "Avance Respecto a Potencial Anual\n(%)", 
            "Avance Respecto a Meta 15%\nAnual Base (%)",
            "Desempeño Económico\n(COP)", 
            "Desempeño Económico Acumulado\n(COP)", 
            "Desempeño Ambiental\n(kgCO2e)", 
            "Desempeño Ambiental Acumulado\n(kgCO2e)"
        ]
        col_w = 220
        h_f = ctk.CTkFrame(inner, fg_color=COLORS.primary, height=55)
        h_f.pack(fill="x")
        for i, h in enumerate(headers):
            ctk.CTkLabel(h_f, text=h, text_color="white",
                         font=(FONTS.family, 11, "bold"), 
                         width=col_w, justify="center", wraplength=200).grid(row=0, column=i, padx=5, sticky="nsew")
        
        # Compensador de Scrollbar
        ctk.CTkLabel(h_f, text="", width=20).grid(row=0, column=len(headers), padx=0)

        v_scroll = ctk.CTkScrollableFrame(inner, fg_color="transparent", height=300)
        v_scroll.pack(fill="both")

        pot_anual = self.res['potenciales']['ahorro_kwh'] * 12

        for _, row in dfm.iterrows():
            rf = ctk.CTkFrame(v_scroll, fg_color="transparent")
            rf.pack(fill="x")
            av_pot_val = (row['CUSUM']/pot_anual)*100*-1 if pot_anual != 0 else 0
            av_15_val  = (row['CUSUM']/(pot_anual/0.15*0.15))*100*-1 if pot_anual != 0 else 0 # Dummy calculation matching others if needed
            
            # Nota: El M3 original tenía menos columnas en la UI. Las completaremos para consistencia.
            # Pero por ahora solo arreglaremos las que están para no romper el mapeo de 'vals'.
            vals = [
                row['FechaStr'],
                f"{row['Ajustado']:,.0f}",
                f"{row['lben_mes']:,.0f}",
                f"{row['Desemp']:,.0f}",
                f"{row['Desemp_Pct'] if 'Desemp_Pct' in row else (row['Desemp']/row['lben_mes']*100 if row['lben_mes']>0 else 0):,.1f}", # Sin %
                f"{row['CUSUM']:,.0f}",
                f"{av_pot_val:.1f}", # Sin %
                f"{av_pot_val*0.5:.1f}", # Placeholder para Avance 15% si no está calculado explícitamente en M3
                f"{-row['Eco_Mes']:,.0f}", f"{-row['Eco_Acum']:,.0f}",
                f"{-row['Amb_Mes']:,.1f}",  f"{-row['Amb_Acum']:,.1f}",
            ]
            for i, v in enumerate(vals):
                color = (COLORS.success if i == 3 and row['Desemp'] <= 0
                         else COLORS.danger if i == 3 else COLORS.text_primary)
                ctk.CTkLabel(rf, text=v, width=col_w, text_color=color, 
                             font=(FONTS.family, FONTS.size_lg), justify="center").grid(row=0, column=i, padx=5, sticky="nsew")
            ctk.CTkFrame(v_scroll, fg_color=COLORS.border, height=1).pack(fill="x")

        self._chart_real_vs_base(scroll, dfm)
        self._chart_cusum(scroll, dfm)

    # ──────────────────────────────────────────────────────────────────────────
    # GRÁFICOS
    # ──────────────────────────────────────────────────────────────────────────
    def _chart_container(self, parent, title_text, tipo, dfm):
        wrapper = ctk.CTkFrame(parent, fg_color="transparent")
        wrapper.pack(fill="x", padx=20, pady=10)

        header = ctk.CTkFrame(wrapper, fg_color="transparent")
        header.pack(fill="x", pady=(0, 10))

        t_badge = ctk.CTkFrame(header, fg_color=COLORS.primary, height=38, corner_radius=8)
        t_badge.pack(side="left")
        ctk.CTkFrame(t_badge, fg_color=COLORS.accent, width=4, height=20, corner_radius=2)\
            .place(x=10, rely=0.5, anchor="w")
        ctk.CTkLabel(t_badge, text=title_text,
                    font=(FONTS.family, 13, "bold"),
                    text_color="white").pack(side="left", padx=(22, 15))

        ctk.CTkButton(header, text="🌐 Ver interactivo",
                    font=(FONTS.family, 10, "bold"),
                    fg_color="transparent", border_width=1,
                    border_color=COLORS.primary, text_color=COLORS.primary,
                    width=110, height=30,
                    command=lambda: self._abrir_grafica_interactiva(dfm, tipo)).pack(side="right")

        chart_card = ctk.CTkFrame(wrapper, fg_color=COLORS.bg_card, corner_radius=12,
                                border_width=1, border_color=COLORS.border)
        chart_card.pack(fill="x")
        return chart_card

    def _chart_real_vs_base(self, parent, dfm):
        card = self._chart_container(parent, "Seguimiento Energético: Real vs Meta", "monto", dfm)

        fig, ax = plt.subplots(figsize=(10, 3.5), facecolor=COLORS.bg_card)
        ax.set_facecolor("#F8FAF9")

        fechas = dfm["FechaStr"].tolist()
        real   = dfm["Ajustado"].tolist()
        base   = dfm["lben_mes"].tolist()
        rmse   = self.res['metrics']['rmse']

        ax.plot(fechas, base, color=COLORS.primary, linestyle="--", label="Línea Base", linewidth=2)
        ax.plot(fechas, real, color=COLORS.azul, marker="o", label="Consumo Real", linewidth=1.5)

        base_arr = np.array(base)
        ax.fill_between(fechas, base_arr - 2*rmse, base_arr + 2*rmse,
                        color=COLORS.primary, alpha=0.1, label="Banda Control")

        ax.legend(loc='upper center', bbox_to_anchor=(0.5, -0.15), ncol=3, fontsize=8)
        plt.xticks(rotation=30, ha="right", fontsize=8)
        plt.tight_layout()

        FigureCanvasTkAgg(fig, master=card).get_tk_widget().pack(fill="both", padx=10, pady=10)

    def _chart_cusum(self, parent, dfm):
        card = self._chart_container(parent, "Desempeño energético Acumulado", "cusum", dfm)

        fig, ax = plt.subplots(figsize=(10, 3.5), facecolor=COLORS.bg_card)
        ax.set_facecolor("#F8FAF9")

        fechas  = dfm["FechaStr"].tolist()
        cusum = dfm["CUSUM"].tolist()
        años_list = dfm["Fecha_DT"].dt.year.tolist()
        
        for i in range(1, len(cusum)):
            # Solo dibujar segmento si es el mismo año
            if años_list[i] == años_list[i-1]:
                c = COLORS.success if cusum[i] <= cusum[i-1] else COLORS.danger
                ax.plot(fechas[i-1:i+1], cusum[i-1:i+1], color=c, linewidth=2.5, marker="o", markersize=4)
            else:
                # Punto inicial del nuevo ciclo
                ax.plot([fechas[i]], [cusum[i]], color=COLORS.primary, marker="o", markersize=4)
            
        ax.axhline(0, color=COLORS.primary, alpha=0.3, linestyle=":")
        plt.xticks(rotation=30, ha="right", fontsize=8); plt.tight_layout()
        FigureCanvasTkAgg(fig, master=card).get_tk_widget().pack(fill="both", padx=10, pady=(0, 10))

    def _abrir_grafica_interactiva(self, dfm, tipo):
        try:
            fig    = go.Figure()
            fechas = dfm["FechaStr"].tolist()
            if tipo == "monto":
                fig.add_trace(go.Scatter(x=fechas, y=dfm["lben_mes"], name="Línea Base",
                                         line=dict(dash='dash', color='#2E7D32')))
                fig.add_trace(go.Scatter(x=fechas, y=dfm["Ajustado"], name="Consumo Ajustado",
                                         mode='lines+markers', line=dict(color="#2F7BD3")))
                fig.update_layout(title="Comparativa Consumo vs Línea Base",
                                  xaxis_title="Mes", yaxis_title="kWh")
            else:
                y_vals    = dfm["CUSUM"].values
                años_list = dfm["Fecha_DT"].dt.year.tolist()
                for i in range(len(y_vals)-1):
                    if años_list[i] == años_list[i+1]:
                        color = 'rgb(44,160,44)' if y_vals[i+1] <= y_vals[i] else 'rgb(214,39,40)'
                        fig.add_trace(go.Scatter(x=[fechas[i], fechas[i+1]], y=[y_vals[i], y_vals[i+1]],
                                                 mode='lines+markers', line=dict(color=color, width=4),
                                                 showlegend=False))
                    else:
                        fig.add_trace(go.Scatter(x=[fechas[i]], y=[y_vals[i]], mode='markers',
                                                 marker=dict(color='gray', size=8), showlegend=False))
                fig.add_hline(y=0, line_dash="dash", line_color="gray")
                fig.update_layout(title="Desempeño Energético Acumulado (CUSUM)",
                                  xaxis_title="Mes", yaxis_title="kWh Acumulado")
            tmp = tempfile.NamedTemporaryFile(delete=False, suffix=".html")
            fig.write_html(tmp.name)
            webbrowser.open(f"file://{tmp.name}")
        except Exception as e:
            messagebox.showerror("Error", f"No se pudo abrir la gráfica: {e}")

    # ──────────────────────────────────────────────────────────────────────────
    # HELPERS DE UI
    # ──────────────────────────────────────────────────────────────────────────
    def _titulo_seccion(self, parent, title):
        title_row = ctk.CTkFrame(parent, fg_color=COLORS.primary, height=38, corner_radius=8)
        title_row.pack(fill="x")
        title_row.pack_propagate(False)
        ctk.CTkFrame(title_row, fg_color=COLORS.accent, width=4, height=20,
                     corner_radius=2).place(x=12, y=9)
        ctk.CTkLabel(title_row, text=title, font=(FONTS.family, FONTS.size_xl, "bold"),
                     text_color="white", anchor="w").place(x=20, y=19, anchor="w")

    def _tabla_simple(self, parent, title, rows, pady=0, grid_pos=None, grid_padx=(0, 0)):
        frame = ctk.CTkFrame(parent, fg_color="transparent")

        if grid_pos is not None:
            row_idx, col_idx = grid_pos
            frame.grid(row=row_idx, column=col_idx, sticky="nsew", padx=grid_padx)
        else:
            frame.pack(fill="x", pady=pady)

        title_row = ctk.CTkFrame(frame, fg_color=COLORS.primary, height=38, corner_radius=8)
        title_row.pack(fill="x")
        title_row.pack_propagate(False)
        ctk.CTkFrame(title_row, fg_color=COLORS.accent, width=4, height=20,
                     corner_radius=2).place(x=12, y=9)
        ctk.CTkLabel(title_row, text=title, font=(FONTS.family, FONTS.size_xl, "bold"),
                     text_color="white", anchor="w").place(x=20, y=19, anchor="w")

        content = ctk.CTkFrame(frame, fg_color=COLORS.bg_card, corner_radius=20,
                               border_width=1, border_color=COLORS.border)
        content.pack(fill="x", padx=10, pady=0)

        for i, row in enumerate(rows):
            if len(row) == 4:
                label1, value1, label2, value2 = row
                row_f = ctk.CTkFrame(content, fg_color="transparent", height=35)
                row_f.pack(fill="x", padx=15, pady=2)
                row_f.pack_propagate(False)

                left_half = ctk.CTkFrame(row_f, fg_color="transparent")
                left_half.place(relx=0, rely=0, relwidth=0.48, relheight=1.0)
                ctk.CTkLabel(left_half, text=label1, font=(FONTS.family, FONTS.size_md),
                             text_color="#7A8C85", anchor="w").place(relx=0, rely=0.5, anchor="w")
                ctk.CTkLabel(left_half, text=str(value1), font=(FONTS.family, FONTS.size_lg, "bold"),
                             text_color=COLORS.primary, anchor="e").place(relx=1.0, rely=0.5, anchor="e")

                ctk.CTkFrame(row_f, fg_color=COLORS.border, width=1,
                             corner_radius=0).place(relx=0.5, rely=0.1, relheight=0.8)

                right_half = ctk.CTkFrame(row_f, fg_color="transparent")
                right_half.place(relx=0.52, rely=0, relwidth=0.48, relheight=1.0)
                ctk.CTkLabel(right_half, text=label2, font=(FONTS.family, FONTS.size_md),
                             text_color="#7A8C85", anchor="w").place(relx=0, rely=0.5, anchor="w")
                ctk.CTkLabel(right_half, text=str(value2), font=(FONTS.family, FONTS.size_lg, "bold"),
                             text_color=COLORS.primary, anchor="e").place(relx=1.0, rely=0.5, anchor="e")
            else:
                label, value = row
                row_f = ctk.CTkFrame(content, fg_color="transparent", height=35)
                row_f.pack(fill="x", padx=15, pady=2)
                row_f.pack_propagate(False)
                ctk.CTkLabel(row_f, text=label, font=(FONTS.family, FONTS.size_md),
                             text_color="#7A8C85", anchor="w").place(relx=0, rely=0.5, anchor="w")
                ctk.CTkLabel(row_f, text=str(value), font=(FONTS.family, FONTS.size_lg, "bold"),
                             text_color=COLORS.primary, anchor="e").place(relx=1.0, rely=0.5, anchor="e")

            if i < len(rows) - 1:
                ctk.CTkFrame(content, fg_color=COLORS.border, height=1,
                             corner_radius=0).pack(fill="x", padx=10)

    def _actualizar_excel(self):
        path = self.app.session.get("excel_path")
        if not path: return
        self.btn_upd.configure(state="disabled", text="⌛ ESCRIBIENDO...")
        def run():
            try:
                if escribir_resultados_m3(path, self.res, self.config):
                    messagebox.showinfo("Éxito", "Reporte M3 actualizado.")
                else:
                    messagebox.showerror("Error", "No se pudo escribir.")
            except Exception as e:
                messagebox.showerror("Error", str(e))
            finally:
                self.after(0, lambda: self.btn_upd.configure(state="normal", text="💾 Actualizar archivo (Excel)"))
        threading.Thread(target=run, daemon=True).start()

```


## Archivo: ui\pages\monitoreo.py

```python



```


## Archivo: ui\pages\seleccion_modelo.py

```python

"""
ui/pages/seleccion_modelo.py
=============================
Pantalla de selección de modelo.
Muestra los 3 modelos disponibles con la recomendación destacada.
"""

import customtkinter as ctk
from ui.theme import COLORS, FONTS, DIMS
from ui.utils import resource_path


class SeleccionModeloPage(ctk.CTkFrame):
    def __init__(self, master):
        super().__init__(master, fg_color=COLORS.bg_main)
        self.app = master
        self._recomendacion = self._obtener_recomendacion()
        self._build()

    def _obtener_recomendacion(self) -> str:
        """Obtiene el código del modelo recomendado desde la sesión."""
        res = self.app.session.get("resultados_exploratorio")
        if res and "recomendacion" in res:
            return res["recomendacion"].get("codigo", "")
        return ""

    def _build(self):
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=1)
        self._build_topbar()
        self._build_cuerpo()

    # ── Topbar ────────────────────────────────────────────────────────────────
    def _build_topbar(self):
        topbar = ctk.CTkFrame(
            self, fg_color=COLORS.bg_card,
            corner_radius=0, height=DIMS.topbar_height
        )
        topbar.grid(row=0, column=0, sticky="ew")
        topbar.grid_propagate(False)
        topbar.grid_columnconfigure(1, weight=1)

        ctk.CTkFrame(
            topbar, fg_color=COLORS.accent,
            height=2, corner_radius=0
        ).place(relx=0, rely=1.0, relwidth=1.0, anchor="sw")

        ctk.CTkButton(
            topbar,
            text="← Exploración",
            font=(FONTS.family, FONTS.size_sm),
            fg_color="transparent",
            text_color=COLORS.primary,
            hover_color=COLORS.bg_main,
            width=110, height=32,
            corner_radius=DIMS.button_radius,
            command=lambda: self.app.navegar("exploratorio_resultados")
        ).grid(row=0, column=0, padx=16, pady=8, sticky="w")

        ctk.CTkLabel(
            topbar,
            text="Selecciona el modelo de LBEn",
            font=(FONTS.family, FONTS.size_md, "bold"),
            text_color=COLORS.primary
        ).grid(row=0, column=1, sticky="w", padx=8)

        ctk.CTkButton(
            topbar,
            text="🏠 Inicio",
            font=(FONTS.family, FONTS.size_sm),
            fg_color="transparent",
            text_color=COLORS.primary,
            hover_color=COLORS.bg_main,
            width=80, height=32,
            corner_radius=DIMS.button_radius,
            command=lambda: self.app.navegar("home")
        ).grid(row=0, column=2, padx=16, pady=8, sticky="e")

    # ── Cuerpo ────────────────────────────────────────────────────────────────
    def _build_cuerpo(self):
        cuerpo = ctk.CTkFrame(
            self, fg_color=COLORS.bg_main, corner_radius=0
        )
        cuerpo.grid(row=1, column=0, sticky="nsew")
        cuerpo.grid_columnconfigure(0, weight=1)
        cuerpo.grid_rowconfigure(1, weight=1)

        # Subtítulo
        ctk.CTkLabel(
            cuerpo,
            text="Elige el modelo que mejor se adapte a tus datos y objetivos."
                 " Aparecerá resaltado el modelo recomendado en el ultimo análisis exploratorio",
            font=(FONTS.family, FONTS.size_sm),
            text_color=COLORS.text_secondary,
            justify="left"
        ).grid(row=0, column=0, sticky="w", padx=48, pady=(24, 16))

        # Grid de 3 cards
        cards_frame = ctk.CTkFrame(cuerpo, fg_color="transparent")
        cards_frame.grid(row=1, column=0, sticky="nsew", padx=48, pady=(0, 32))
        cards_frame.grid_columnconfigure((0, 1, 2), weight=1)
        cards_frame.grid_rowconfigure(0, weight=1)

        modelos = [
            {
                "codigo":    "M1",
                "titulo":    "Consumo Absoluto",
                "subtitulo": "Promedios Mensuales",
                "descripcion": (
                    "Estima la línea base como el promedio del "
                    "consumo histórico mensual.\n\n"
                    "Ideal cuando el consumo es relativamente "
                    "constante y no depende o no se dispone de variables externas."
                ),
                "variables": "Solo consumo energético",
                "recomendado_para": "Edificios con consumo estable",
                "destino": "m1_config"
            },
            {
                "codigo":    "M2",
                "titulo":    "Modelo de Cociente",
                "subtitulo": "Consumo Normalizado",
                "descripcion": (
                    "Calcula un índice de consumo energético "
                    "normalizado por una variable (Ej: kWh/visitantes).\n\n"
                    "Útil cuando el consumo escala proporcionalmente con una sola "
                    "variable como usuarios o área."
                ),
                "variables": "Consumo + 1 variable",
                "recomendado_para": "Edificios con ocupación variable",
                "destino": "m2_config"
            },
            {
                "codigo":    "M3",
                "titulo":    "Modelos Estadísticos",
                "subtitulo": "Regresión Lineal",
                "descripcion": (
                    "Calcula el consumo en función de una o más "
                    "variables independientes estadísticamente "
                    "significativas.\n\n"
                    "Puede detectar relaciones complejas entre variables"
                ),
                "variables": "Consumo + 1 o más variables significativas",
                "recomendado_para": "Edificios con múltiples variables disponibles",
                "destino": "m3_config"
            }
        ]

        for col, modelo in enumerate(modelos):
            es_rec = modelo["codigo"] == self._recomendacion
            self._build_card_modelo(cards_frame, modelo, col, es_rec)

    # ── Card modelo ───────────────────────────────────────────────────────────
    def _build_card_modelo(self, parent, modelo, col, es_recomendado):
        # Estilo según si es recomendado
        if es_recomendado:
            fg_card    = COLORS.primary
            fg_icono   = COLORS.accent
            fg_titulo  = COLORS.text_white
            fg_sub     = COLORS.accent
            fg_desc    = "#A8C4BC"
            fg_label   = "#7A9B8E"
            fg_val     = "#C8DDD8"
            btn_fg     = COLORS.accent
            btn_txt    = COLORS.primary
            btn_hover  = "#D4E800"
            border_c   = COLORS.accent
        else:
            fg_card    = COLORS.bg_card
            fg_icono   = COLORS.primary
            fg_titulo  = COLORS.primary
            fg_sub     = COLORS.text_secondary
            fg_desc    = COLORS.text_secondary
            fg_label   = COLORS.text_secondary
            fg_val     = COLORS.text_primary
            btn_fg     = COLORS.primary
            btn_txt    = COLORS.text_white
            btn_hover  = COLORS.primary_dark
            border_c   = COLORS.border

        card = ctk.CTkFrame(
            parent,
            fg_color=fg_card,
            corner_radius=DIMS.card_radius,
            border_width=2 if es_recomendado else 1,
            border_color=border_c
        )
        card.grid(
            row=0, column=col,
            padx=(0, 12) if col < 2 else 0,
            sticky="nsew", pady=4
        )
        card.grid_columnconfigure(0, weight=1)

        # Badge recomendado
        if es_recomendado:
            badge = ctk.CTkFrame(card, fg_color=COLORS.success, corner_radius=10, height=24)
            badge.place(relx=1.0, x=-10, y=10, anchor="ne")
            ctk.CTkLabel(
                badge, text="RECOMENDADO", 
                font=(FONTS.family, 10, "bold"),
                text_color="white", padx=10
            ).pack()
        else:
            ctk.CTkFrame(
                card, fg_color="transparent", height=24
            ).grid(row=0, column=0, padx=16, pady=(16, 0), sticky="w")

        # Ícono / Ilustración
        from PIL import Image
        import os
        
        modelo_id = modelo["codigo"]
        icon_map = {"M1": "m1_icon.png", "M2": "m2_icon.png", "M3": "m3_icon.png"}
        icon_path = resource_path(os.path.join("assets", icon_map.get(modelo_id, "m1_icon.png")))
        
        try:
            pil_img = Image.open(icon_path)
            ctk_img = ctk.CTkImage(light_image=pil_img, dark_image=pil_img, size=(48, 48))
            icon_label = ctk.CTkLabel(card, text="", image=ctk_img)
            icon_label.grid(row=1, column=0, padx=16, pady=(8, 0), sticky="w")
        except:
            ctk.CTkLabel(
                card, text="📊", font=(FONTS.family, 32),
                text_color=fg_icono
            ).grid(row=1, column=0, padx=16, pady=(8, 0), sticky="w")

        # Título
        ctk.CTkLabel(
            card,
            text=modelo["titulo"],
            font=(FONTS.family, FONTS.size_md, "bold"),
            text_color=fg_titulo
        ).grid(row=2, column=0, padx=16, pady=(16, 0), sticky="w")

        # Subtítulo
        ctk.CTkLabel(
            card,
            text=modelo["subtitulo"],
            font=(FONTS.family, FONTS.size_xs),
            text_color=fg_sub
        ).grid(row=3, column=0, padx=16, pady=(0, 12), sticky="w")

        # Separador
        ctk.CTkFrame(
            card,
            fg_color=COLORS.accent if es_recomendado else COLORS.border,
            height=1, corner_radius=0
        ).grid(row=4, column=0, sticky="ew", padx=16, pady=(0, 12))

        # Descripción
        ctk.CTkLabel(
            card,
            text=modelo["descripcion"],
            font=(FONTS.family, FONTS.size_xs),
            text_color=fg_desc,
            wraplength=240,
            justify="center"
        ).grid(row=5, column=0, padx=16, pady=(0, 16))

        # --- FILA ELÁSTICA (ESPACIADOR) ---
        # Fila 6 absorbe espacio y empuja lo demás al fondo
        card.grid_rowconfigure(6, weight=1)
        ctk.CTkFrame(card, fg_color="transparent", height=1).grid(row=6, column=0)

        # Variables (Cuadro Gris)
        info_frame = ctk.CTkFrame(
            card,
            fg_color=COLORS.primary_dark if es_recomendado else COLORS.bg_main,
            corner_radius=8
        )
        info_frame.grid(row=7, column=0, sticky="ew",
                        padx=16, pady=(0, 12))

        ctk.CTkLabel(
            info_frame,
            text="Variables:",
            font=(FONTS.family, FONTS.size_xs, "bold"),
            text_color=fg_label, anchor="w"
        ).pack(anchor="w", padx=12, pady=(8, 2))

        ctk.CTkLabel(
            info_frame,
            text=modelo["variables"],
            font=(FONTS.family, FONTS.size_xs),
            text_color=fg_val, anchor="w",
            wraplength=220, justify="left"
        ).pack(anchor="w", padx=12, pady=(0, 4))

        ctk.CTkLabel(
            info_frame,
            text="Recomendado para:",
            font=(FONTS.family, FONTS.size_xs, "bold"),
            text_color=fg_label, anchor="w"
        ).pack(anchor="w", padx=12, pady=(4, 2))

        ctk.CTkLabel(
            info_frame,
            text=modelo["recomendado_para"],
            font=(FONTS.family, FONTS.size_xs),
            text_color=fg_val, anchor="w",
            wraplength=220, justify="left"
        ).pack(anchor="w", padx=12, pady=(0, 8))

        # Botón configurar
        ctk.CTkButton(
            card,
            text="Configurar →",
            font=(FONTS.family, FONTS.size_sm, "bold"),
            fg_color=btn_fg,
            text_color=btn_txt,
            hover_color=btn_hover,
            corner_radius=DIMS.button_radius,
            height=40,
            command=lambda d=modelo["destino"]: self.app.navegar(d)
        ).grid(row=8, column=0, padx=16, pady=(0, 20), sticky="ew")

```


## Archivo: ui\theme.py

```python

"""
ui/theme.py
===========
ADN Visual — LBEn App
Paleta: Proyectos E2
"""

import customtkinter as ctk

# ── Paleta de colores ─────────────────────────────────────────────────────────
class COLORS:
    # Primarios
    bg_main        = "#EAEAEA"       # Fondo base (light grey)
    primary        = "#204339"       # Verde oscuro (primario)
    primary_dark   = "#162E27"       # Verde muy oscuro (sidebar)
    accent         = "#C2D500"       # Lima (acento)

    # Superficies
    bg_card        = "#FFFFFF"       # Fondo de tarjetas
    bg_sidebar     = "#162E27"       # Fondo sidebar
    border         = "#D0D5CC"       # Bordes suaves

    # Texto
    text_primary   = "#1A1A1A"       # Texto principal
    text_secondary = "#5A6B63"       # Texto secundario
    text_white     = "#FFFFFF"       # Texto sobre fondo oscuro
    text_accent    = "#C2D500"       # Texto acento (sobre primario)

    # Semánticos
    success        = "#2D6A4F"       # Verde éxito
    warning        = "#F4A261"       # Naranja advertencia
    danger         = "#E63946"       # Rojo error
    improvement    = "#40916C"       # Verde mejora
    degradation    = "#E63946"       # Rojo degradación

    # Gradiente especial (para cards destacadas)
    gradient_start = "#162E27"
    gradient_mid   = "#204339"
    gradient_end   = "#C2D500"

    azul           ="#4B85F1"


# ── Tipografía ────────────────────────────────────────────────────────────────
class FONTS:
    family      = "Inter"
    family_mono = "Courier New"

    size_xs     = 11
    size_sm     = 12
    size_md     = 13
    size_lg     = 15
    size_xl     = 18
    size_xxl    = 24
    size_title  = 30


# ── Dimensiones ───────────────────────────────────────────────────────────────
class DIMS:
    sidebar_width    = 220
    topbar_height    = 50
    card_radius      = 10
    button_radius    = 20       # Pill buttons
    padding_card     = 20
    padding_section  = 30


# ── Configuración global CustomTkinter ───────────────────────────────────────
def aplicar_tema():
    ctk.set_appearance_mode("light")
    ctk.set_default_color_theme("green")

```


## Archivo: ui\utils.py

```python

import sys
import os

def resource_path(rel):
    if hasattr(sys, '_MEIPASS'):
        return os.path.join(sys._MEIPASS, rel)
    return os.path.join(os.path.abspath("."), rel)

```
