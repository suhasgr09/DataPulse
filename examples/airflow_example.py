from jasus_pulse.connectors.airflow import AirflowConnector


def main():
    connector = AirflowConnector(pipeline_name="airflow_demo")
    connector.on_pipeline_start()
    # Airflow task logic would go here
    connector.on_pipeline_end(output=None)


if __name__ == "__main__":
    main()
