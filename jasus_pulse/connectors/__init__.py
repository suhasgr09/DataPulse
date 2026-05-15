from .generic import GenericConnector
from .databricks import DatabricksConnector
from .airflow import AirflowConnector
from .dbt import DbtConnector

__all__ = [
    "GenericConnector",
    "DatabricksConnector",
    "AirflowConnector",
    "DbtConnector",
]


def get_connector(etl_type: str):
    mapping = {
        "generic": GenericConnector,
        "databricks": DatabricksConnector,
        "airflow": AirflowConnector,
        "dbt": DbtConnector,
    }
    return mapping.get(etl_type.lower())
