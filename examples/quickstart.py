from jasus_pulse import JasusPulse
import pandas as pd
import numpy as np

sg = JasusPulse(pipeline_name="quickstart_demo")

@sg.monitor(stage="full")
def run_example_pipeline():
    df = pd.DataFrame({
        "transaction_id": range(1000),
        "amount": np.random.lognormal(4, 1, 1000),
        "category": np.random.choice(["payment", "refund", "transfer"], 1000),
        "status": np.random.choice(["success", "failed"], 1000, p=[0.97, 0.03]),
    })
    return df

if __name__ == "__main__":
    print("Running pipeline 25 times to build baseline...")
    for i in range(25):
        result = run_example_pipeline()
        print(f"Run {i+1}: {result.severity} (score: {result.composite_score:.2f})")
