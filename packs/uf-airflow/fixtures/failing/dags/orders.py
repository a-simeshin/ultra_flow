from airflow.sdk import DAG
from schedule_config import SCHEDULE

orders = DAG("orders", schedule=SCHEDULE)
