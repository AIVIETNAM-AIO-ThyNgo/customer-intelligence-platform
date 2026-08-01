import json

from cip.config import PROCESSED_DIR
from cip.pipeline import run

if __name__ == "__main__":
    evaluation = run(PROCESSED_DIR)
    print(f"Artifacts written to: {PROCESSED_DIR}")
    print(json.dumps(evaluation, indent=2))
