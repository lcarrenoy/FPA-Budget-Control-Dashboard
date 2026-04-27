"""
generate_synthetic_data.py
Genera datos sinteticos para FPA-Budget-Control-Dashboard
con desviaciones mas dramaticas y realistas para demo

Uso:
    uv run python generate_synthetic_data.py
"""

import pandas as pd
import numpy as np
import random
import os

np.random.seed(42)
random.seed(42)

ANIO = 2024

AREAS = [
    {"id": "A01", "nombre": "Comercial",       "tipo": "Revenue", "factor_desv": 1.08},
    {"id": "A02", "nombre": "Operaciones",      "tipo": "Costo",   "factor_desv": 1.18},
    {"id": "A03", "nombre": "Marketing",        "tipo": "Gasto",   "factor_desv": 1.22},
    {"id": "A04", "nombre": "Tecnologia",       "tipo": "Gasto",   "factor_desv": 0.82},
    {"id": "A05", "nombre": "Finanzas",         "tipo": "Gasto",   "factor_desv": 0.96},
    {"id": "A06", "nombre": "Recursos Humanos", "tipo": "Gasto",   "factor_desv": 1.03},
    {"id": "A07", "nombre": "Supply Chain",     "tipo": "Costo",   "factor_desv": 1.15},
    {"id": "A08", "nombre": "Logistica",        "tipo": "Costo",   "factor_desv": 1.28},
]

CENTROS_COSTO = [
    {"id": "CC01", "nombre": "Personal",          "area_id": None,  "pct_base": 0.40},
    {"id": "CC02", "nombre": "Servicios",         "area_id": None,  "pct_base": 0.15},
    {"id": "CC03", "nombre": "Materiales",        "area_id": None,  "pct_base": 0.20},
    {"id": "CC04", "nombre": "Marketing Digital", "area_id": "A03", "pct_base": 0.30},
    {"id": "CC05", "nombre": "Infraestructura",   "area_id": "A04", "pct_base": 0.25},
    {"id": "CC06", "nombre": "Capacitacion",      "area_id": "A06", "pct_base": 0.10},
    {"id": "CC07", "nombre": "Transporte",        "area_id": "A08", "pct_base": 0.35},
    {"id": "CC08", "nombre": "Otros",             "area_id": None,  "pct_base": 0.05},
]

ESTACIONALIDAD = {
    1: 0.82, 2: 0.78, 3: 0.88, 4: 0.90,
    5: 0.95, 6: 0.97, 7: 1.00, 8: 0.98,
    9: 0.96, 10: 1.02, 11: 1.12, 12: 1.35
}


def generar_presupuesto():
    registros = []
    for area in AREAS:
        presupuesto_anual = random.uniform(1_500_000, 4_500_000)
        if area["tipo"] == "Revenue":
            presupuesto_anual *= 3.0
        for mes in range(1, 13):
            presupuesto_mes = (presupuesto_anual / 12) * ESTACIONALIDAD[mes]
            registros.append({
                "anio": ANIO, "mes": mes,
                "area_id": area["id"], "area": area["nombre"],
                "tipo": area["tipo"],
                "presupuesto": round(presupuesto_mes, 2),
            })
    return pd.DataFrame(registros)


def generar_real(df_presupuesto):
    registros = []
    for _, row in df_presupuesto.iterrows():
        area = next(a for a in AREAS if a["id"] == row["area_id"])
        factor_base = area["factor_desv"]
        ruido = random.uniform(-0.05, 0.05)
        factor = factor_base + ruido
        real = row["presupuesto"] * factor
        registros.append({
            "anio": row["anio"], "mes": row["mes"],
            "area_id": row["area_id"], "area": row["area"], "tipo": row["tipo"],
            "presupuesto": row["presupuesto"],
            "real": round(real, 2),
            "desviacion": round(real - row["presupuesto"], 2),
            "desviacion_pct": round((real - row["presupuesto"]) / row["presupuesto"] * 100, 2),
        })
    return pd.DataFrame(registros)


def generar_detalle_cc(df_real):
    registros = []
    for _, row in df_real.iterrows():
        ccs = [cc for cc in CENTROS_COSTO
               if cc["area_id"] is None or cc["area_id"] == row["area_id"]]
        if not ccs:
            ccs = [cc for cc in CENTROS_COSTO if cc["area_id"] is None]
        total_pct = sum(cc["pct_base"] for cc in ccs)
        for cc in ccs:
            pct = cc["pct_base"] / total_pct
            ppto_cc = row["presupuesto"] * pct * random.uniform(0.90, 1.10)
            real_cc = row["real"] * pct * random.uniform(0.88, 1.12)
            registros.append({
                "anio": row["anio"], "mes": row["mes"],
                "area_id": row["area_id"], "area": row["area"],
                "cc_id": cc["id"], "centro_costo": cc["nombre"],
                "presupuesto": round(ppto_cc, 2),
                "real": round(real_cc, 2),
                "desviacion": round(real_cc - ppto_cc, 2),
                "desviacion_pct": round((real_cc - ppto_cc) / ppto_cc * 100, 2),
            })
    return pd.DataFrame(registros)


def generar_forecast(df_real):
    registros = []
    mes_corte = 9
    for area in AREAS:
        df_area = df_real[df_real["area_id"] == area["id"]]
        reales = df_area[df_area["mes"] <= mes_corte]["real"].values
        tendencia = reales[-3:].mean() / reales[-6:-3].mean() if len(reales) >= 6 else 1.0
        for mes in range(mes_corte + 1, 13):
            ppto_mes = df_area[df_area["mes"] == mes]["presupuesto"].values[0]
            promedio = reales[-3:].mean() if len(reales) >= 3 else ppto_mes
            forecast = promedio * tendencia * ESTACIONALIDAD[mes] / ESTACIONALIDAD[mes_corte]
            forecast *= random.uniform(0.97, 1.03)
            registros.append({
                "anio": ANIO, "mes": mes,
                "area_id": area["id"], "area": area["nombre"], "tipo": area["tipo"],
                "presupuesto": ppto_mes,
                "forecast": round(forecast, 2),
                "desviacion_forecast_pct": round((forecast - ppto_mes) / ppto_mes * 100, 2),
            })
    return pd.DataFrame(registros)


def detectar_alertas(df_real, umbral_pct=5.0):
    alertas = df_real[abs(df_real["desviacion_pct"]) > umbral_pct].copy()
    alertas["severidad"] = alertas["desviacion_pct"].apply(
        lambda x: "CRITICA" if abs(x) > 20 else "ALTA" if abs(x) > 10 else "MEDIA"
    )
    alertas["tipo_alerta"] = alertas["desviacion_pct"].apply(
        lambda x: "SOBRE_PRESUPUESTO" if x > 0 else "BAJO_PRESUPUESTO"
    )
    return alertas.sort_values("desviacion_pct", key=abs, ascending=False)


def main():
    print("Generando datos sinteticos para FPA Budget Control Dashboard...")
    os.makedirs("data/sample", exist_ok=True)

    print("  [1/5] Presupuesto anual...")
    df_ppto = generar_presupuesto()

    print("  [2/5] Ejecucion real con desviaciones...")
    df_real = generar_real(df_ppto)
    df_real.to_csv("data/sample/presupuesto_vs_real.csv", index=False)
    print(f"        {len(df_real):,} registros")

    print("  [3/5] Detalle por centro de costo...")
    df_cc = generar_detalle_cc(df_real)
    df_cc.to_csv("data/sample/detalle_centros_costo.csv", index=False)
    print(f"        {len(df_cc):,} registros")

    print("  [4/5] Forecast rolling Q4...")
    df_fc = generar_forecast(df_real)
    df_fc.to_csv("data/sample/forecast.csv", index=False)
    print(f"        {len(df_fc):,} registros")

    print("  [5/5] Alertas (desviacion > 5%)...")
    df_alertas = detectar_alertas(df_real)
    df_alertas.to_csv("data/sample/alertas.csv", index=False)

    pd.DataFrame(AREAS).to_csv("data/sample/dim_areas.csv", index=False)
    pd.DataFrame(CENTROS_COSTO).to_csv("data/sample/dim_centros_costo.csv", index=False)

    total_ppto = df_real["presupuesto"].sum()
    total_real = df_real["real"].sum()
    desv = total_real - total_ppto

    print(f"\n  RESUMEN {ANIO}:")
    print(f"  Areas:             {len(AREAS)}")
    print(f"  Presupuesto total: S/. {total_ppto:,.0f}")
    print(f"  Real total:        S/. {total_real:,.0f}")
    print(f"  Desviacion:        S/. {desv:+,.0f} ({desv/total_ppto*100:+.1f}%)")
    print(f"  Alertas detectadas: {len(df_alertas)}")
    print("\n  Archivos en data/sample/")


if __name__ == "__main__":
    main()
