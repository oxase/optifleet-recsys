import pandas as pd
import pytest

from src.comparison_chart import COMPARISON_METRICS, build_comparison_chart


def table():
    return pd.DataFrame({
        "Wariant": ["A", "B", "C"], "Koszt [PLN]": [300, 100, 200],
        "ETA [h]": [1, 3, 2], "CO2e [kg]": [20, 10, 30],
        "Ryzyko opóźnienia [%]": [10, 30, 20], "TOPSIS": [70, 50, 90],
    })


@pytest.mark.parametrize("index,labels", [
    (0, ["B", "C", "A"]), (1, ["A", "C", "B"]), (2, ["B", "A", "C"]),
    (3, ["A", "C", "B"]), (4, ["C", "A", "B"]),
])
def test_each_metric_updates_sorted_values_and_category_order(index, labels):
    figure = build_comparison_chart(table())
    assert list(figure.data[index].y) == labels
    update = figure.layout.updatemenus[0].buttons[index].args
    assert update[1]["yaxis.categoryarray"] == labels
    assert update[0]["visible"] == [number == index for number in range(5)]
    assert update[1]["xaxis.title.text"] == COMPARISON_METRICS[index]


def test_limit_is_applied_after_sorting_every_metric():
    figure = build_comparison_chart(table(), limit=1)
    assert list(figure.data[0].y) == ["B"]
    assert list(figure.data[4].y) == ["C"]


def test_menu_uses_explicit_contrasting_colors_with_dark_theme():
    figure = build_comparison_chart(table())
    figure.update_layout(template="plotly_dark")
    menu = figure.layout.updatemenus[0]
    assert menu.bgcolor == "#f8fafc"
    assert menu.font.color == "#0f172a"
    assert list(figure.layout.yaxis.categoryarray) == ["B", "C", "A"]
