"""Generate the reproducible synthetic data set used by OptiFleet's ML demo."""

from pathlib import Path

from src.delay_model import generate_synthetic_deliveries


ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "data" / "synthetic_deliveries.csv"


if __name__ == "__main__":
    data = generate_synthetic_deliveries(rows=2_500, random_state=42)
    data.to_csv(OUTPUT, index=False)
    print(f"Zapisano {len(data)} syntetycznych rekordów do: {OUTPUT}")
