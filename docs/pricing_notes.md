# Pricing Estimation Model & Market Assumptions

BioPlan AI uses a deterministic, explainable pricing formula (`backend/app/pricing/estimate.py`) rather than live market feeds.

## Base Prices (Project Assumptions)
All base prices are **project assumptions** for agricultural crop residue in INR per tonne (not live mandi quotes or contracted market prices):
1. **Rice (Paddy) Straw**: `2800.0`
2. **Wheat Straw**: `2400.0`
3. **Sugarcane Trash/Tops**: `1800.0`
4. **Cotton Stalks**: `3200.0`
5. **Maize Stover**: `2100.0`
6. **Fallback for unrecognised crops**: `2000.0`

## Deterministic Price Adjustment Formula
```
estimated_price = round(base_price * (1.0 + adjustment), 2)
```

### Supply & Demand Ratio Calculation
1. **Total Demand**: Sum of `required_quantity` from all `BuyerDemand` rows matching `biomass_type`.
2. **Total Supply**: Sum of `biomass_quantity` from existing `BiomassPrediction` rows for farms cultivating that crop. If no predictions exist (`total_supply <= 0`), `estimate_price` estimates supply from `FarmCrop` rows using a fallback yield of `4.0` t/ha (`4.0 * cultivated_area * residue_ratio * recovery_factor`). If `total_supply <= 0` still holds, `base_price` is returned directly.
3. **Ratio**: `total_demand / total_supply`.

### Adjustment Rules (Design Choices)
- **High Demand (`ratio > 1.2`)**: `adjustment = min(0.20, (ratio - 1.0) * 0.10)` (up to a `+20%` cap).
- **Low Demand (`ratio < 0.8`)**: `adjustment = -min(0.20, (1.0 - ratio) * 0.10)` (down to a `-20%` floor).
- **Balanced Demand (`0.8 <= ratio <= 1.2`)**: `adjustment = 0.0` (returns `base_price`).

Every constant in this pricing model is a project assumption or design choice; see `docs/DATA_INVENTORY.md` Section 4.
