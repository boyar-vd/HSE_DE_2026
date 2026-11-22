"""Добавляет учебные Connections и Variable, не перезаписывая правки в UI."""

import json
import os
from airflow.models import Connection, Variable
from airflow.utils.session import create_session

connections = [
    Connection(conn_id="minio_s3", 
               conn_type="aws",
               login=os.environ["MINIO_ROOT_USER"], 
               password=os.environ["MINIO_ROOT_PASSWORD"],
               extra=json.dumps({
                    "endpoint_url": "http://minio:9000", 
                    "region_name": "us-east-1",
                    "config_kwargs": {"s3":
                                      {"addressing_style": "path"},
                                      "connect_timeout": 5, 
                                      "read_timeout": 30,
                                      "retries": 
                                        {"mode": "standard", "max_attempts": 2}
                                    }
                    })
                ),
    Connection(conn_id="orders_postgres", 
               conn_type="postgres", 
               host="postgres", 
               port=5432,
               schema=os.environ["POSTGRES_DB"], 
               login=os.environ["POSTGRES_USER"],
               password=os.environ["POSTGRES_PASSWORD"],
               extra=json.dumps({"connect_timeout": 10})),
]
with create_session() as session:
    for connection in connections:
        if session.query(Connection).filter(Connection.conn_id == connection.conn_id).first() is None:
            session.add(connection)
        print(f"Connection ready: {connection.conn_id}")
    if session.query(Variable).filter(Variable.key == "orders_bucket").first() is None:
        Variable.set("orders_bucket", "landing-zone", session=session)
print("Airflow classroom configuration ready")
