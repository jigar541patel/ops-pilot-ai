from __future__ import annotations

import inspect
from collections.abc import Callable
from typing import Any, get_type_hints

from backend.analytics.service import AnalyticsService


def get_analytics_operations(
    analytics: AnalyticsService,
) -> dict[str, Callable[..., Any]]:
    return {
        "revenue_summary": analytics.get_revenue_summary,
        "monthly_sales": analytics.get_monthly_sales_trends,
        "top_products_revenue": analytics.get_top_products_by_revenue,
        "top_products_quantity": analytics.get_top_products_by_quantity,
        "top_countries_revenue": analytics.get_top_countries_by_revenue,
        "top_customers_revenue": analytics.get_top_customers_by_revenue,
        "cancellation_summary": analytics.get_cancellation_summary,
    }


def execute_analytics_operation(
    analytic_service: AnalyticsService,
    operation_name: str,
    arguments: dict[str, object] | None = None,
) -> Any:
    if not isinstance(operation_name, str):
        return {"error": "Operation name must be a string"}

    operations = get_analytics_operations(analytics=analytic_service)
    if operation_name not in operations:
        return {"error": f"Unknown analytics operation: {operation_name}"}

    operation = operations[operation_name]

    if arguments is not None and not isinstance(arguments, dict):
        return {"error": "Arguments must be a dictionary"}

    if arguments is None:
        arguments = {}

    allowed_arguments = inspect.signature(operation).parameters
    unknown_arguments = set(arguments) - set(allowed_arguments)
    if unknown_arguments:
        return {"error": f"Unsupported arguments: {list(unknown_arguments)}"}

    annotations = get_type_hints(operation)
    for arg_name, arg_value in arguments.items():
        expected_type = annotations.get(
            arg_name, allowed_arguments[arg_name].annotation
        )
        if expected_type is not inspect.Parameter.empty:
            if not isinstance(arg_value, expected_type):
                return {
                    "error": (
                        f"Argument '{arg_name}' must be of type "
                        f"{expected_type.__name__}"
                    )
                }

    return operation(**arguments)
