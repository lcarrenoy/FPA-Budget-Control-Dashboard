"""
budget_engine.py
Motor de analisis presupuestal para FPA-Budget-Control-Dashboard
Calcula desviaciones, semaforos, forecast y KPIs ejecutivos

Uso:
    uv run python etl/budget_engine.py
"""

import pandas as pd
import numpy as np
from pathlib import Path

DATA  = Path("data/sample")
OUTPUT = Path("data/output")


def cargar_datos():
    ppto_vs_real = pd.read_csv(DATA / "presupuesto_vs_real.csv")
    detalle_cc   = pd.read_csv(DATA / "detalle_centros_costo.csv")
    forecast     = pd.read_csv(DATA / "forecast.csv")
    alertas      = pd.read_csv(DATA / "alertas.csv")
    dim_areas    = pd.read_csv(DATA / "dim_areas.csv")
    dim_cc       = pd.read_csv(DATA / "dim_centros_costo.csv")
    return ppto_vs_real, detalle_cc, forecast, alertas, dim_areas, dim_cc


def semaforo(desv_pct):
    """Asigna semaforo segun desviacion"""
    if abs(desv_pct) <= 5:
        return "VERDE"
    elif abs(desv_pct) <= 10:
        return "AMARILLO"
    else:
        return "ROJO"


def kpis_ejecutivos(df):
    """KPIs del dashboard ejecutivo"""
    total_ppto = df["presupuesto"].sum()
    total_real = df["real"].sum()
    desv       = total_real - total_ppto
    desv_pct   = desv / total_ppto * 100

    areas_rojo    = df.groupby("area").apply(
        lambda x: abs((x["real"].sum() - x["presupuesto"].sum()) / x["presupuesto"].sum() * 100)
    )
    n_rojo    = (areas_rojo > 10).sum()
    n_amarillo = ((areas_rojo > 5) & (areas_rojo <= 10)).sum()
    n_verde   = (areas_rojo <= 5).sum()

    return {
        "presupuesto_total": round(total_ppto, 0),
        "real_total":        round(total_real, 0),
        "desviacion":        round(desv, 0),
        "desviacion_pct":    round(desv_pct, 2),
        "semaforo_global":   semaforo(desv_pct),
        "areas_rojo":        int(n_rojo),
        "areas_amarillo":    int(n_amarillo),
        "areas_verde":       int(n_verde),
    }


def resumen_por_area(df):
    """Resumen acumulado por area con semaforo"""
    grp = df.groupby(["area_id", "area", "tipo"]).agg(
        presupuesto=("presupuesto", "sum"),
        real=("real", "sum"),
        desviacion=("desviacion", "sum"),
    ).reset_index()
    grp["desviacion_pct"] = (grp["desviacion"] / grp["presupuesto"] * 100).round(2)
    grp["semaforo"]       = grp["desviacion_pct"].apply(semaforo)
    grp["ejecucion_pct"]  = (grp["real"] / grp["presupuesto"] * 100).round(2)
    return grp.sort_values("desviacion_pct", key=abs, ascending=False)


def evolucion_mensual(df):
    """Evolucion mensual acumulada real vs presupuesto"""
    grp = df.groupby("mes").agg(
        presupuesto=("presupuesto", "sum"),
        real=("real", "sum"),
    ).reset_index()
    grp["desviacion"]     = grp["real"] - grp["presupuesto"]
    grp["desviacion_pct"] = (grp["desviacion"] / grp["presupuesto"] * 100).round(2)
    grp["semaforo"]       = grp["desviacion_pct"].apply(semaforo)
    grp["ppto_acumulado"] = grp["presupuesto"].cumsum().round(0)
    grp["real_acumulado"] = grp["real"].cumsum().round(0)
    return grp


def analisis_forecast(df_real, df_forecast):
    """Combina real + forecast para proyeccion anual"""
    mes_corte = 9

    real_ytd = df_real[df_real["mes"] <= mes_corte].groupby("area").agg(
        real_ytd=("real", "sum"),
        ppto_ytd=("presupuesto", "sum"),
    ).reset_index()

    fc_q4 = df_forecast.groupby("area").agg(
        forecast_q4=("forecast", "sum"),
        ppto_q4=("presupuesto", "sum"),
    ).reset_index()

    proyeccion = real_ytd.merge(fc_q4, on="area")
    proyeccion["proyeccion_anual"] = proyeccion["real_ytd"] + proyeccion["forecast_q4"]
    proyeccion["ppto_anual"]       = proyeccion["ppto_ytd"] + proyeccion["ppto_q4"]
    proyeccion["desv_proyeccion_pct"] = (
        (proyeccion["proyeccion_anual"] - proyeccion["ppto_anual"]) /
        proyeccion["ppto_anual"] * 100
    ).round(2)
    proyeccion["semaforo"] = proyeccion["desv_proyeccion_pct"].apply(semaforo)
    return proyeccion


def top_alertas(df_alertas, n=10):
    """Top N alertas mas criticas"""
    return df_alertas.head(n)[
        ["mes", "area", "tipo", "presupuesto", "real",
         "desviacion", "desviacion_pct", "severidad", "tipo_alerta"]
    ]


def exportar_resultados():
    OUTPUT.mkdir(parents=True, exist_ok=True)

    print("Cargando datos...")
    ppto_vs_real, detalle_cc, forecast, alertas, dim_areas, dim_cc = cargar_datos()

    print("Calculando KPIs ejecutivos...")
    kpis = kpis_ejecutivos(ppto_vs_real)

    print("Calculando resumen por area...")
    df_areas = resumen_por_area(ppto_vs_real)
    df_areas.to_csv(OUTPUT / "resumen_por_area.csv", index=False)

    print("Calculando evolucion mensual...")
    df_evolucion = evolucion_mensual(ppto_vs_real)
    df_evolucion.to_csv(OUTPUT / "evolucion_mensual.csv", index=False)

    print("Calculando proyeccion anual con forecast...")
    df_proyeccion = analisis_forecast(ppto_vs_real, forecast)
    df_proyeccion.to_csv(OUTPUT / "proyeccion_anual.csv", index=False)

    print("Obteniendo top alertas...")
    df_top_alertas = top_alertas(alertas)
    df_top_alertas.to_csv(OUTPUT / "top_alertas.csv", index=False)

    detalle_cc.to_csv(OUTPUT / "detalle_centros_costo.csv", index=False)

    # Imprimir hallazgos
    print("\n" + "="*55)
    print("HALLAZGOS CLAVE — FPA Budget Control 2024")
    print("="*55)
    print(f"\nPresupuesto total:  S/. {kpis['presupuesto_total']:,.0f}")
    print(f"Ejecucion real:     S/. {kpis['real_total']:,.0f}")
    print(f"Desviacion:         S/. {kpis['desviacion']:+,.0f} ({kpis['desviacion_pct']:+.1f}%)")
    print(f"Semaforo global:    {kpis['semaforo_global']}")
    print(f"\nAreas en ROJO:      {kpis['areas_rojo']}")
    print(f"Areas en AMARILLO:  {kpis['areas_amarillo']}")
    print(f"Areas en VERDE:     {kpis['areas_verde']}")
    print(f"\nTop 3 desviaciones:")
    for _, row in df_areas.head(3).iterrows():
        print(f"  {row['semaforo']} {row['area']}: {row['desviacion_pct']:+.1f}%")
    print(f"\nArchivos exportados en {OUTPUT}/")

    return {
        "kpis":       kpis,
        "areas":      df_areas,
        "evolucion":  df_evolucion,
        "proyeccion": df_proyeccion,
        "alertas":    df_top_alertas,
    }


if __name__ == "__main__":
    exportar_resultados()
