"""Готовим учебный Superset: подключение, dataset, общие метрики и дашборд.

Запуск: docker compose exec superset python /app/course_scripts/setup_bi.py
Скрипт использует модели закреплённого Superset 6.0.0. Чужие объекты не удаляет.
"""
import json
import os
from urllib.parse import quote_plus

from superset.app import create_app
from superset import db, security_manager

TITLE = "Продажи — базовый дашборд"
SLUG = "lesson5-sales"
METRICS = [
    ("revenue", "Выручка, ₽", "SUM(revenue)", ",.2f"),
    ("paid_orders", "Оплаченные заказы", "SUM(paid_orders)", ",.0f"),
    ("average_check", "Средний чек, ₽", "SUM(revenue) / NULLIF(SUM(paid_orders), 0)", ",.2f"),
]


def main():
    app = create_app()
    with app.app_context():
        from superset.models.core import Database
        from superset.connectors.sqla.models import SqlaTable, SqlMetric
        from superset.models.slice import Slice
        from superset.models.dashboard import Dashboard
        admin = security_manager.find_user(username=os.environ.get("SUPERSET_ADMIN_USERNAME", "teacher"))
        if not admin:
            raise RuntimeError("Сначала выполните docker compose run --rm superset-init")
        existing = db.session.query(Dashboard).filter_by(slug=SLUG).one_or_none()
        if existing:
            print(f"Дашборд уже существует: /superset/dashboard/{SLUG}/ (id={existing.id})")
            return

        # Регистрируем подключение только на чтение к аналитической базе.
        database = db.session.query(Database).filter_by(database_name="Курс — витрины").one_or_none()
        if database is None:
            database = Database(database_name="Курс — витрины", expose_in_sqllab=True)
            database.sqlalchemy_uri = (
                "postgresql+psycopg2://bi_reader:bi_password@postgres:5432/"
                + quote_plus(os.environ.get("POSTGRES_DB", "marketing"))
            )
            db.session.add(database)
            db.session.flush()

        # Dataset хранит описание таблицы; сами строки остаются в PostgreSQL.
        dataset = db.session.query(SqlaTable).filter_by(database_id=database.id,
            schema="dm", table_name="sales_daily").one_or_none()
        if dataset is None:
            dataset = SqlaTable(database=database, schema="dm", table_name="sales_daily",
                owners=[admin], main_dttm_col="order_date")
            db.session.add(dataset)
            db.session.flush()
        dataset.fetch_metadata()
        dataset.main_dttm_col = "order_date"
        dataset.description = "Гранулярность: дата × канал. Только paid-заказы. Суммы в рублях."
        for name, label, expression, fmt in METRICS:
            metric = next((m for m in dataset.metrics if m.metric_name == name), None)
            if metric is None:
                metric = SqlMetric(metric_name=name, table=dataset)
                db.session.add(metric)
            metric.verbose_name = label
            metric.expression = expression
            metric.d3format = fmt
        db.session.flush()

        # Все графики используют одни и те же сохранённые метрики dataset.
        common = {"datasource": f"{dataset.id}__table", "time_range": "No filter",
            "granularity_sqla": "order_date", "adhoc_filters": [], "row_limit": 1000}
        specs = [
            ("Выручка", "big_number_total", {"metric": "revenue", "y_axis_format": ",.2f"}),
            ("Оплаченные заказы", "big_number_total", {"metric": "paid_orders", "y_axis_format": ",.0f"}),
            ("Средний чек", "big_number_total", {"metric": "average_check", "y_axis_format": ",.2f"}),
            ("Выручка по дням", "echarts_timeseries_line", {"metrics": ["revenue"],
                "x_axis": "order_date", "time_grain_sqla": "P1D", "groupby": [],
                "y_axis_format": ",.0f", "x_axis_title": "Дата заказа", "y_axis_title": "Выручка, ₽"}),
            ("Выручка по каналам", "echarts_timeseries_bar", {"metrics": ["revenue"],
                "x_axis": "channel", "groupby": [], "order_desc": True,
                "y_axis_format": ",.0f", "x_axis_title": "Канал", "y_axis_title": "Выручка, ₽"}),
        ]
        charts = []
        for name, kind, options in specs:
            chart = db.session.query(Slice).filter_by(slice_name=name,
                datasource_id=dataset.id, datasource_type="table").first()
            if chart is None:
                chart = Slice(slice_name=name, datasource_id=dataset.id,
                    datasource_type="table", owners=[admin])
                db.session.add(chart)
            chart.viz_type = kind
            chart.description = "Учебный график занятия 5. Источник: dm.sales_daily."
            chart.params = json.dumps({**common, "viz_type": kind, **options}, ensure_ascii=False)
            db.session.flush()
            charts.append(chart)

        # Формируем редактируемое расположение: три KPI и два графика ниже.
        positions = {
            "DASHBOARD_VERSION_KEY": "v2",
            "ROOT_ID": {"id": "ROOT_ID", "type": "ROOT", "children": ["GRID_ID"]},
            "GRID_ID": {"id": "GRID_ID", "type": "GRID", "children": ["ROW-1", "ROW-2"], "parents": ["ROOT_ID"]},
            "HEADER_ID": {"id": "HEADER_ID", "type": "HEADER", "meta": {"text": TITLE}},
        }
        for row, row_charts in [(1, charts[:3]), (2, charts[3:])]:
            row_id = f"ROW-{row}"
            ids = [f"CHART-{c.id}" for c in row_charts]
            positions[row_id] = {"id": row_id, "type": "ROW", "children": ids,
                "parents": ["ROOT_ID", "GRID_ID"], "meta": {"background": "BACKGROUND_TRANSPARENT"}}
            for chart, chart_id in zip(row_charts, ids):
                positions[chart_id] = {"id": chart_id, "type": "CHART", "children": [],
                    "parents": ["ROOT_ID", "GRID_ID", row_id], "meta": {
                        "chartId": chart.id, "sliceName": chart.slice_name,
                        "uuid": str(chart.uuid), "width": 4 if row == 1 else 6,
                        "height": 22 if row == 1 else 50}}
        scope = {"rootPath": ["ROOT_ID"], "excluded": []}
        period = "2026-11-01 : 2026-12-01"
        filters = [
            {"id": "NATIVE_FILTER-period", "name": "Период", "filterType": "filter_time",
                "targets": [{}], "scope": scope, "cascadeParentIds": [], "controlValues": {},
                "defaultDataMask": {"extraFormData": {"time_range": period},
                    "filterState": {"value": period}, "ownState": {}}, "type": "NATIVE_FILTER"},
            {"id": "NATIVE_FILTER-channel", "name": "Канал", "filterType": "filter_select",
                "targets": [{"datasetId": dataset.id, "column": {"name": "channel"}}],
                "scope": scope, "cascadeParentIds": [], "controlValues": {
                    "multiSelect": False, "enableEmptyFilter": False,
                    "defaultToFirstItem": False, "searchAllOptions": False},
                "defaultDataMask": {"extraFormData": {}, "filterState": {}, "ownState": {}},
                "type": "NATIVE_FILTER"},
        ]
        dashboard = Dashboard(dashboard_title=TITLE, slug=SLUG, published=True,
            owners=[admin], slices=charts, position_json=json.dumps(positions, ensure_ascii=False),
            json_metadata=json.dumps({"native_filter_configuration": filters,
                "color_scheme": "supersetColors", "refresh_frequency": 0}, ensure_ascii=False))
        db.session.add(dashboard)
        db.session.commit()
        print(f"ГОТОВО: /superset/dashboard/{SLUG}/; dataset={dataset.id}; 5 графиков и 2 фильтра")


if __name__ == "__main__":
    main()
