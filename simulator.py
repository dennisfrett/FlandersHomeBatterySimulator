#!/usr/bin/env python3

from __future__ import annotations

from dataclasses import dataclass
from math import sqrt
from pathlib import Path
import sys

import pandas as pd

###############################################################################
# Configuration
###############################################################################

# Battery
BATTERY_CAPACITY_KWH = 5.2
BATTERY_MAX_CHARGE_KW = 2.5
BATTERY_MAX_DISCHARGE_KW = 2.5
BATTERY_ROUNDTRIP_EFFICIENCY = 0.92
BATTERY_INITIAL_SOC = 0.50  # 50%

# Electricity prices
IMPORT_PRICE = 0.26  # €/kWh
EXPORT_PRICE = 0.028  # €/kWh

# Capaciteitstarief (Flanders)
CAPACITY_TARIFF_PRICE_PER_KW = 59.49  # €/kW/year
CAPACITY_TARIFF_MIN_PEAK = 2.5  # Statutory minimum floor of 2.5 kW

# Investement cost (for ROI calculation)
INVESTEMENT_COST = 1300  # €

# Constant for Fluvius CSV import: 15-minute intervals
INTERVAL_HOURS = 0.25  # 15 minutes


###############################################################################
# Data classes
###############################################################################


@dataclass
class Battery:
    capacity_kwh: float
    max_charge_kw: float
    max_discharge_kw: float
    charge_efficiency: float
    discharge_efficiency: float
    soc_kwh: float


###############################################################################
# CSV handling
###############################################################################


def load_fluvius_csv(path: str) -> pd.DataFrame:
    df = pd.read_csv(path, sep=";", decimal=",")

    df["Volume"] = (
        df["Volume"]
        .fillna("0")
        .astype(str)
        .str.replace(",", ".", regex=False)
        .astype(float)
    )

    df["timestamp"] = pd.to_datetime(
        df["Van (datum)"] + " " + df["Van (tijdstip)"], dayfirst=True
    )

    import_df = (
        df[df["Register"].str.contains("Afname")].groupby("timestamp")["Volume"].sum()
    )

    export_df = (
        df[df["Register"].str.contains("Injectie")].groupby("timestamp")["Volume"].sum()
    )

    result = pd.DataFrame(
        {
            "grid_import": import_df,
            "grid_export": export_df,
        }
    ).fillna(0)

    result.sort_index(inplace=True)

    return result


###############################################################################
# Battery simulation
###############################################################################


def create_battery() -> Battery:
    eff = sqrt(BATTERY_ROUNDTRIP_EFFICIENCY)

    return Battery(
        capacity_kwh=BATTERY_CAPACITY_KWH,
        max_charge_kw=BATTERY_MAX_CHARGE_KW,
        max_discharge_kw=BATTERY_MAX_DISCHARGE_KW,
        charge_efficiency=eff,
        discharge_efficiency=eff,
        soc_kwh=BATTERY_INITIAL_SOC * BATTERY_CAPACITY_KWH,
    )


def simulate(df: pd.DataFrame) -> pd.DataFrame:
    battery = create_battery()

    max_charge_ac_per_interval = battery.max_charge_kw * INTERVAL_HOURS
    max_discharge_ac_per_interval = battery.max_discharge_kw * INTERVAL_HOURS

    rows = []

    for row in df.itertuples():
        # Netting within the 15m window
        net_flow = row.grid_import - row.grid_export
        grid_import = max(0, net_flow)
        grid_export = max(0, -net_flow)

        #######################################################################
        # Charge from excess PV
        #######################################################################
        if grid_export > 0:
            ac_charge_energy = min(grid_export, max_charge_ac_per_interval)
            dc_charge_energy = ac_charge_energy * battery.charge_efficiency
            available_capacity = battery.capacity_kwh - battery.soc_kwh

            if dc_charge_energy > available_capacity:
                dc_charge_energy = available_capacity
                ac_charge_energy = dc_charge_energy / battery.charge_efficiency

            battery.soc_kwh += dc_charge_energy
            grid_export -= ac_charge_energy

        #######################################################################
        # Discharge to satisfy consumption
        #######################################################################
        if grid_import > 0:
            ac_discharge_energy = min(grid_import, max_discharge_ac_per_interval)
            dc_discharge_energy = ac_discharge_energy / battery.discharge_efficiency

            if dc_discharge_energy > battery.soc_kwh:
                dc_discharge_energy = battery.soc_kwh
                ac_discharge_energy = dc_discharge_energy * battery.discharge_efficiency

            battery.soc_kwh -= dc_discharge_energy
            grid_import -= ac_discharge_energy

        rows.append(
            {
                "grid_import": grid_import,
                "grid_export": grid_export,
                "soc": battery.soc_kwh,
            }
        )

    return pd.DataFrame(rows, index=df.index)


###############################################################################
# Statistics
###############################################################################


def calculate_period_stats(df: pd.DataFrame) -> dict:
    """Calculates energy totals, peak power, and costs for a given period."""
    if df.empty:
        return {
            "import": 0.0,
            "export": 0.0,
            "peak": 0.0,
            "energy_cost": 0.0,
            "cap_cost": 0.0,
            "total_cost": 0.0,
        }

    import_energy = df["grid_import"].sum()
    export_energy = df["grid_export"].sum()
    energy_cost = (import_energy * IMPORT_PRICE) - (export_energy * EXPORT_PRICE)

    # 1. Convert 15-min kWh intervals to average kW power
    power_kw = df["grid_import"] / INTERVAL_HOURS

    # 2. Extract the monthly max peaks, applying the 2.5 kW statutory floor
    monthly_peaks = (
        power_kw.groupby(power_kw.index.to_period("M"))
        .max()
        .clip(lower=CAPACITY_TARIFF_MIN_PEAK)
    )

    # 3. Calculate average peak and pro-rated cost
    avg_peak = monthly_peaks.mean() if not monthly_peaks.empty else 0.0
    months_count = len(monthly_peaks)

    cap_cost = avg_peak * CAPACITY_TARIFF_PRICE_PER_KW * (months_count / 12)

    return {
        "import": import_energy,
        "export": export_energy,
        "peak": avg_peak,
        "energy_cost": energy_cost,
        "cap_cost": cap_cost,
        "total_cost": energy_cost + cap_cost,
    }


def print_summary(original: pd.DataFrame, simulated: pd.DataFrame) -> None:
    print("\n========== OVERALL ==========\n")
    print_period_summary("Total", original, simulated)

    print("\n========== MONTHLY ==========\n")

    monthly_stats = []

    for month in original.index.to_period("M").unique():
        mask = original.index.to_period("M") == month
        original_month = original.loc[mask]
        simulated_month = simulated.loc[mask]

        stats_before = calculate_period_stats(original_month)
        stats_after = calculate_period_stats(simulated_month)

        monthly_stats.append(
            {
                "import_before": stats_before["import"],
                "import_after": stats_after["import"],
                "export_before": stats_before["export"],
                "export_after": stats_after["export"],
                "peak_before": stats_before["peak"],
                "peak_after": stats_after["peak"],
                "saving": stats_before["total_cost"] - stats_after["total_cost"],
            }
        )

        print_period_summary(str(month), original_month, simulated_month)

    if monthly_stats:
        df_stats = pd.DataFrame(monthly_stats)
        avg_import_before = df_stats["import_before"].mean()
        avg_import_after = df_stats["import_after"].mean()
        avg_export_before = df_stats["export_before"].mean()
        avg_export_after = df_stats["export_after"].mean()
        avg_peak_before = df_stats["peak_before"].mean()
        avg_peak_after = df_stats["peak_after"].mean()
        avg_saving = df_stats["saving"].mean()

        print("-" * 115)
        print(
            f"{'Average':<10} "
            f"Imp: {avg_import_before:6.1f} → {avg_import_after:6.1f} kWh | "
            f"Exp: {avg_export_before:6.1f} → {avg_export_after:6.1f} kWh | "
            f"Peak: {avg_peak_before:4.1f} → {avg_peak_after:4.1f} kW | "
            f"Save: €{avg_saving:6.2f}"
        )

        print(
            "Time to recoup investement: €{:.2f} / €{:.2f} = {:.1f} months = {:.1f} years".format(
                INVESTEMENT_COST,
                avg_saving,
                INVESTEMENT_COST / avg_saving if avg_saving > 0 else float("inf"),
                INVESTEMENT_COST / avg_saving / 12 if avg_saving > 0 else float("inf"),
            )
        )

    print("\n========== YEARLY ==========\n")

    for year in original.index.to_period("Y").unique():
        mask = original.index.to_period("Y") == year
        print_period_summary(
            str(year),
            original.loc[mask],
            simulated.loc[mask],
        )


def print_period_summary(
    label: str, original: pd.DataFrame, simulated: pd.DataFrame
) -> None:
    before = calculate_period_stats(original)
    after = calculate_period_stats(simulated)
    savings = before["total_cost"] - after["total_cost"]

    print(
        f"{label:<10} "
        f"Imp: {before['import']:6.1f} → {after['import']:6.1f} kWh | "
        f"Exp: {before['export']:6.1f} → {after['export']:6.1f} kWh | "
        f"Peak: {before['peak']:4.1f} → {after['peak']:4.1f} kW | "
        f"Save: €{savings:6.2f}"
    )


###############################################################################
# Main
###############################################################################


def main() -> None:
    if len(sys.argv) < 2:
        print(f"Usage: python {sys.argv[0]} <path_to_csv_file>")
        sys.exit(1)

    csv_path = sys.argv[1]

    if not Path(csv_path).exists():
        print(f"Error: File '{csv_path}' not found.")
        sys.exit(1)

    df = load_fluvius_csv(csv_path)
    simulated = simulate(df)
    print_summary(df, simulated)


if __name__ == "__main__":
    main()
