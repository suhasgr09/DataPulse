from jasus_pulse.connectors.databricks import DatabricksConnector


def main():
    connector = DatabricksConnector(pipeline_name="databricks_demo")
    connector.on_pipeline_start()
    # Databricks pipeline logic would go here
    connector.on_pipeline_end(output=None)


if __name__ == "__main__":
    main()
