from __future__ import annotations

from dataclasses import dataclass


EPAL_LENGTH_M = 1.2
EPAL_WIDTH_M = 0.8
STANDARD_LDM_WIDTH_M = 2.4


@dataclass(frozen=True)
class Cargo:
    weight_kg: float
    pallets: int
    unit_length_m: float
    unit_width_m: float
    unit_height_m: float
    units: int
    stackable: bool
    cargo_value_pln: float
    temperature_controlled: bool
    pallet_height_m: float = 1.2

    @property
    def floor_units(self) -> int:
        """Number of units occupying the floor after a conservative 2-layer rule."""
        if self.stackable and self.unit_height_m * 2 <= 2.6:
            return (self.units + 1) // 2
        return self.units

    @property
    def custom_ldm(self) -> float:
        return round(self.unit_length_m * self.unit_width_m * self.floor_units / STANDARD_LDM_WIDTH_M, 6)

    @property
    def pallet_ldm(self) -> float:
        return round(self.pallets * EPAL_LENGTH_M * EPAL_WIDTH_M / STANDARD_LDM_WIDTH_M, 6)

    @property
    def required_ldm(self) -> float:
        return self.custom_ldm + self.pallet_ldm

    @property
    def custom_volume_m3(self) -> float:
        return self.unit_length_m * self.unit_width_m * self.unit_height_m * self.units

    @property
    def pallet_volume_m3(self) -> float:
        # 1.2 m is a declared conservative default height for an EPAL unit load.
        return self.pallets * EPAL_LENGTH_M * EPAL_WIDTH_M * self.pallet_height_m

    @property
    def required_volume_m3(self) -> float:
        return self.custom_volume_m3 + self.pallet_volume_m3

    @property
    def max_unit_dimensions(self) -> tuple[float, float, float]:
        if self.units > 0:
            return self.unit_length_m, self.unit_width_m, self.unit_height_m
        return EPAL_LENGTH_M, EPAL_WIDTH_M, self.pallet_height_m


def vehicle_accepts_single_unit(vehicle: dict, cargo: Cargo) -> bool:
    """Checks one custom unit. Rotation on the loading floor is allowed."""
    length, width, height = cargo.max_unit_dimensions
    if cargo.units > 1 and cargo.floor_units < cargo.units:
        height *= 2
    if cargo.pallets:
        height = max(height, cargo.pallet_height_m)
    floor_fits = (
        (length <= vehicle["interior_length_m"] and width <= vehicle["interior_width_m"])
        or (width <= vehicle["interior_length_m"] and length <= vehicle["interior_width_m"])
    )
    return floor_fits and height <= vehicle["interior_height_m"]

