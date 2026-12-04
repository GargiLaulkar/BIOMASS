# Transportation Cost Assumptions & Logistics Parameters

BioPlan AI uses a linear deterministic cost formula (`backend/app/logistics/cost.py`) for indicative transport cost estimation.

## Formula
```
transport_cost = round(distance_km * COST_PER_KM * quantity_tons, 2)
```

## Configuration & Scope Limits
- **`COST_PER_KM`**: Default value is **`5.0`** INR per tonne-km, configurable via the `COST_PER_KM` environment variable (`.env.example`).
- **Project assumption**: The `5.0` INR/km/tonne default is an unsourced project assumption, not a surveyed commercial freight tariff.
- **Straight-line distance**: `distance_km` is computed via the spherical Haversine formula (`R = 6371.0` km) in `database/db.py`, which represents straight-line geodesic distance rather than actual road network distance.
- **No vehicle or handling model**: The calculation includes no vehicle capacity constraints, trip splitting, loading/unloading charges, or regional fuel adjustments.
