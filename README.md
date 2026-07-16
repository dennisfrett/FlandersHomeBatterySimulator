# Wat?
Simpele simulator voor een thuisbatterij gegeven kwartiertotalen van Fluvius. 
Houdt rekening met importkost, exportkost (beiden vast) en capaciteitstarief.
Ondersteunt enkel nul-op-de-meter.

# Hoe gebruiken
- Download de gebruikershistoriek op detailniveau "kwartiertotalen" als CSV
- Configureer de batterij die je wilt simuleren in `simulator.py`
- Voer uit als `python3 simulator.py Verbruikshistoriek_elektriciteit_54XXXXXXXX_20250429_20260201_kwartiertotalen.csv`

Voorbeeldoutput:
```
========== OVERALL ==========

Total      Imp: 1053.6 →  476.6 kWh | Exp: 2027.1 → 1411.3 kWh | Peak:  3.0 →  2.7 kW | Save: €147.62

========== MONTHLY ==========

2025-04    Imp:    6.1 →    0.0 kWh | Exp:   25.9 →   18.6 kWh | Peak:  2.5 →  2.5 kW | Save: €  1.37
2025-05    Imp:   88.6 →    1.0 kWh | Exp:  395.7 →  302.8 kWh | Peak:  4.9 →  2.5 kW | Save: € 32.05
2025-06    Imp:   67.7 →    0.0 kWh | Exp:  407.8 →  335.4 kWh | Peak:  2.8 →  2.5 kW | Save: € 16.90
2025-07    Imp:   74.0 →    0.0 kWh | Exp:  367.9 →  289.8 kWh | Peak:  2.5 →  2.5 kW | Save: € 17.18
2025-08    Imp:   73.5 →    1.1 kWh | Exp:  370.4 →  292.3 kWh | Peak:  2.5 →  2.5 kW | Save: € 16.64
2025-09    Imp:   87.0 →    2.9 kWh | Exp:  241.7 →  150.0 kWh | Peak:  2.5 →  2.5 kW | Save: € 19.31
2025-10    Imp:  126.1 →   53.2 kWh | Exp:   92.9 →   17.0 kWh | Peak:  2.8 →  2.5 kW | Save: € 18.31
2025-11    Imp:  165.0 →  114.0 kWh | Exp:   58.7 →    5.5 kWh | Peak:  2.5 →  2.5 kW | Save: € 11.77
2025-12    Imp:  173.9 →  141.4 kWh | Exp:   35.1 →    0.0 kWh | Peak:  3.6 →  3.6 kW | Save: €  7.48
2026-01    Imp:  191.8 →  163.0 kWh | Exp:   31.0 →    0.0 kWh | Peak:  3.8 →  3.8 kW | Save: €  6.61
-------------------------------------------------------------------------------------------------------------------
Average    Imp:  105.4 →   47.7 kWh | Exp:  202.7 →  141.1 kWh | Peak:  3.0 →  2.7 kW | Save: € 14.76
Time to recoup investement: €1300.00 / €14.76 = 88.1 months = 7.3 years

========== YEARLY ==========

2025       Imp:  861.8 →  313.5 kWh | Exp: 1996.1 → 1411.3 kWh | Peak:  3.0 →  2.6 kW | Save: €141.01
2026       Imp:  191.8 →  163.0 kWh | Exp:   31.0 →    0.0 kWh | Peak:  3.8 →  3.8 kW | Save: €  6.61
```
